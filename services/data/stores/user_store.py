"""
services/data/stores/user_store.py
==================================
M0 identity store (spec 2026-07-26 §4.1): users, sessions, invites, chat quota
counters. SQLite on the Railway volume (data/users.db) — same WAL +
process-wide-connection pattern as chat_session_store. Portable SQL only
(the M1 Postgres move is a dump/load).

Security notes: passwords are scrypt-hashed (stdlib, per-user salt); session
tokens are stored SHA-256-hashed so a DB leak does not leak live sessions;
verification uses constant-time comparison.

FIX-066: the owner account is made only with a one-time token the operator
mints (scripts/ops/owner_token.py), stored hashed like a session; and a
sign-in limit counts wrong passwords per account and per address, under
hashed keys, for a window that ends by itself.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import math
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

_DB_PATH = Path("data/users.db")
_conn_holder: dict = {"conn": None}
_lock = threading.Lock()
_IST = ZoneInfo("Asia/Kolkata")

_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 16384, 8, 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  user_id      TEXT PRIMARY KEY,
  email        TEXT NOT NULL UNIQUE,
  pw_hash      TEXT NOT NULL,
  display_name TEXT NOT NULL DEFAULT '',
  role         TEXT NOT NULL DEFAULT 'member',
  created_at   TEXT NOT NULL,
  consent_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash  TEXT PRIMARY KEY,
  user_id     TEXT NOT NULL,
  created_at  REAL NOT NULL,
  expires_at  REAL NOT NULL,
  last_seen   REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions (user_id);
CREATE TABLE IF NOT EXISTS invites (
  code        TEXT PRIMARY KEY,
  created_by  TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  used_by     TEXT,
  used_at     TEXT
);
CREATE TABLE IF NOT EXISTS chat_usage (
  user_id   TEXT NOT NULL,
  day       TEXT NOT NULL,
  llm_turns INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (user_id, day)
);
CREATE TABLE IF NOT EXISTS analyse_usage (
  user_id   TEXT NOT NULL,
  day       TEXT NOT NULL,
  runs      INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (user_id, day)
);
CREATE TABLE IF NOT EXISTS owner_tokens (
  token_hash  TEXT PRIMARY KEY,
  created_at  REAL NOT NULL,
  expires_at  REAL NOT NULL,
  used_by     TEXT,
  used_at     REAL
);
CREATE TABLE IF NOT EXISTS login_failures (
  scope  TEXT NOT NULL,
  key    TEXT NOT NULL,
  at     REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_login_failures ON login_failures (scope, key, at);
"""

# FIX-066: the owner's one-time token, and the sign-in limit.
OWNER_TOKEN_PREFIX = "own_"
OWNER_TOKEN_TTL_S = 60 * 60
LOGIN_WINDOW_S = 15 * 60
LOGIN_MAX_FAILS_ACCOUNT = 5       # wrong passwords for one account, from anywhere
LOGIN_MAX_FAILS_ADDRESS = 20      # wrong passwords from one address, for any account


class OwnerTokenRefused(Exception):
    """The owner token is unknown, used or expired, or an owner exists."""


def _now_epoch() -> float:
    return time.time()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ist_today() -> str:
    return datetime.now(_IST).strftime("%Y-%m-%d")


def _get_conn() -> sqlite3.Connection:
    conn = _conn_holder.get("conn")
    if conn is None:
        _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(_SCHEMA)
        conn.row_factory = sqlite3.Row
        _conn_holder["conn"] = conn
    return conn


def db_path() -> Path:
    """Where users.db actually lives, read at call time so it follows the
    module global (tests repoint it). Callers that need to read this DB from
    another store — the Atlas user mirror — must ask rather than re-derive the
    literal, or they silently read a different file than the one just written.
    """
    return _DB_PATH


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt,
                        n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)
    return "scrypt$n={},r={},p={}${}${}".format(
        _SCRYPT_N, _SCRYPT_R, _SCRYPT_P,
        base64.b64encode(salt).decode(), base64.b64encode(dk).decode())


def _check_password(password: str, stored: str) -> bool:
    try:
        _, params, salt_b64, hash_b64 = stored.split("$")
        kv = dict(p.split("=") for p in params.split(","))
        dk = hashlib.scrypt(password.encode(),
                            salt=base64.b64decode(salt_b64),
                            n=int(kv["n"]), r=int(kv["r"]), p=int(kv["p"]),
                            dklen=32)
        return hmac.compare_digest(dk, base64.b64decode(hash_b64))
    except Exception:
        return False


def _token_hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def _row_to_user(row: sqlite3.Row) -> dict:
    return {"user_id": row["user_id"], "email": row["email"],
            "display_name": row["display_name"], "role": row["role"],
            "created_at": row["created_at"]}


# -- users -------------------------------------------------------------------

def create_user(email: str, password: str, display_name: str, *,
                role: str = "member", user_id: str | None = None,
                consent: bool = True) -> dict:
    email = email.strip().lower()
    uid = user_id or ("u_" + secrets.token_hex(4))
    conn = _get_conn()
    with _lock:
        try:
            conn.execute(
                "INSERT INTO users (user_id, email, pw_hash, display_name,"
                " role, created_at, consent_at) VALUES (?,?,?,?,?,?,?)",
                (uid, email, _hash_password(password), display_name, role,
                 _now_iso(), _now_iso() if consent else ""))
            conn.commit()
        except sqlite3.IntegrityError as exc:
            # Close the failed INSERT's transaction: left open on the shared
            # connection, it would make the next BEGIN IMMEDIATE fail.
            conn.rollback()
            raise ValueError("email or user_id already registered") from exc
    row = conn.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
    return _row_to_user(row)


def verify_password(email: str, password: str) -> dict | None:
    conn = _get_conn()
    row = conn.execute("SELECT * FROM users WHERE email=?",
                       (email.strip().lower(),)).fetchone()
    # Constant-time-ish: always run one scrypt even for unknown emails.
    stored = row["pw_hash"] if row else _hash_password("x" * 12)
    if _check_password(password, stored) and row:
        return _row_to_user(row)
    return None


def password_matches(user_id: str, password: str) -> bool:
    row = _get_conn().execute("SELECT pw_hash FROM users WHERE user_id=?",
                              (user_id,)).fetchone()
    return row is not None and _check_password(password, row["pw_hash"])


def set_password(user_id: str, password: str, *, keep_token: str | None) -> None:
    """Replace the password and end every other session of the account: a
    changed password signs the other devices out. `keep_token` is the raw
    token of the session that asked, which stays signed in."""
    pw_hash = _hash_password(password)
    keep = _token_hash(keep_token) if keep_token else ""
    conn = _get_conn()
    with _lock:
        conn.execute("UPDATE users SET pw_hash=? WHERE user_id=?", (pw_hash, user_id))
        conn.execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?",
                     (user_id, keep))
        conn.commit()


def count_users() -> int:
    return _get_conn().execute("SELECT COUNT(*) FROM users").fetchone()[0]


def get_user(user_id: str) -> dict | None:
    row = _get_conn().execute("SELECT * FROM users WHERE user_id=?",
                              (user_id,)).fetchone()
    return _row_to_user(row) if row else None


def owner_ids() -> list[str]:
    """Every account whose role is 'owner', sorted. Operator notices go to
    these accounts alone (core/delivery/alerts.owner_audience)."""
    rows = _get_conn().execute(
        "SELECT user_id FROM users WHERE role='owner' ORDER BY user_id").fetchall()
    return [r["user_id"] for r in rows]


def delete_user(user_id: str) -> None:
    conn = _get_conn()
    with _lock:
        conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM chat_usage WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM users WHERE user_id=?", (user_id,))
        conn.commit()


# -- sessions ----------------------------------------------------------------

def create_session(user_id: str, remember_me: bool) -> str:
    raw = secrets.token_urlsafe(32)
    ttl = timedelta(days=30) if remember_me else timedelta(hours=24)
    now = _now_epoch()
    conn = _get_conn()
    with _lock:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at,"
            " expires_at, last_seen) VALUES (?,?,?,?,?)",
            (_token_hash(raw), user_id, now, now + ttl.total_seconds(), now))
        conn.commit()
    return raw


def resolve_session(raw_token: str) -> dict | None:
    if not raw_token:
        return None
    conn = _get_conn()
    row = conn.execute("SELECT * FROM sessions WHERE token_hash=?",
                       (_token_hash(raw_token),)).fetchone()
    if row is None or row["expires_at"] < _now_epoch():
        return None
    with _lock:
        conn.execute("UPDATE sessions SET last_seen=? WHERE token_hash=?",
                     (_now_epoch(), row["token_hash"]))
        conn.commit()
    return get_user(row["user_id"])


def revoke_session(raw_token: str) -> None:
    conn = _get_conn()
    with _lock:
        conn.execute("DELETE FROM sessions WHERE token_hash=?",
                     (_token_hash(raw_token),))
        conn.commit()


def sweep_expired_sessions() -> int:
    """Expired sessions go; so do sign-in failures older than their window
    (not counted: they are not sessions)."""
    conn = _get_conn()
    with _lock:
        cur = conn.execute("DELETE FROM sessions WHERE expires_at < ?",
                           (_now_epoch(),))
        conn.execute("DELETE FROM login_failures WHERE at <= ?",
                     (_now_epoch() - LOGIN_WINDOW_S,))
        conn.commit()
    return cur.rowcount


# -- invites -----------------------------------------------------------------

def create_invite(created_by: str) -> str:
    code = "inv_" + secrets.token_urlsafe(8)
    conn = _get_conn()
    with _lock:
        conn.execute("INSERT INTO invites (code, created_by, created_at)"
                     " VALUES (?,?,?)", (code, created_by, _now_iso()))
        conn.commit()
    return code


def list_invites() -> list[dict]:
    rows = _get_conn().execute(
        "SELECT * FROM invites ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def consume_invite(code: str, used_by: str) -> bool:
    conn = _get_conn()
    with _lock:
        cur = conn.execute(
            "UPDATE invites SET used_by=?, used_at=?"
            " WHERE code=? AND used_by IS NULL", (used_by, _now_iso(), code))
        conn.commit()
    return cur.rowcount == 1


# -- the owner's one-time token (FIX-066) -------------------------------------
# The owner account is never made by being the first signup: an empty or lost
# users.db would otherwise hand the owner's id, and the book under it, to the
# first visitor. The operator mints a token on the machine; it works once,
# before it expires, and only while no owner exists.

def _has_owner(conn: sqlite3.Connection) -> bool:
    return conn.execute(
        "SELECT 1 FROM users WHERE role='owner' LIMIT 1").fetchone() is not None


def create_owner_token(ttl_s: float = OWNER_TOKEN_TTL_S) -> str:
    """Mint a one-time owner token and return it; only its hash is stored.
    Raises ValueError when an owner account exists."""
    conn = _get_conn()
    raw = OWNER_TOKEN_PREFIX + secrets.token_urlsafe(24)
    now = _now_epoch()
    with _lock:
        if _has_owner(conn):
            raise ValueError("an owner account exists")
        conn.execute("INSERT INTO owner_tokens (token_hash, created_at, expires_at)"
                     " VALUES (?,?,?)", (_token_hash(raw), now, now + ttl_s))
        conn.commit()
    return raw


def redeem_owner_token(raw_token: str, email: str, password: str,
                       display_name: str, *, user_id: str) -> dict:
    """Make the owner account with a token, in one transaction: the token is
    spent, no owner may exist, and the account is written, or nothing is.
    Raises OwnerTokenRefused, or ValueError when the email or id is taken
    (the token is then not spent)."""
    email = email.strip().lower()
    pw_hash = _hash_password(password)          # scrypt is slow: not under the lock
    now = _now_epoch()
    conn = _get_conn()
    with _lock:
        try:
            # The UPDATE opens the write transaction, so a second process
            # waits here until this one commits or rolls back.
            spent = conn.execute(
                "UPDATE owner_tokens SET used_by=?, used_at=? WHERE token_hash=?"
                " AND used_by IS NULL AND expires_at > ?",
                (user_id, now, _token_hash(raw_token or ""), now)).rowcount
            if spent != 1:
                raise OwnerTokenRefused("unknown, used or expired token")
            if _has_owner(conn):
                raise OwnerTokenRefused("an owner account exists")
            conn.execute(
                "INSERT INTO users (user_id, email, pw_hash, display_name,"
                " role, created_at, consent_at) VALUES (?,?,?,?,?,?,?)",
                (user_id, email, pw_hash, display_name, "owner",
                 _now_iso(), _now_iso()))
            conn.commit()
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            raise ValueError("email or user_id already registered") from exc
        except BaseException:
            conn.rollback()
            raise
    return get_user(user_id)


# -- the sign-in limit (FIX-066) ----------------------------------------------
# Wrong passwords are counted per account and per address over a sliding
# window. At the cap the next try waits, the right password too, until the
# oldest counted failure leaves the window: nobody is locked out for good.
# Each attempt is counted as a failure before its password is checked and
# released when it is right, so tries sent together cannot pass the cap
# together. Keys are hashed: the table holds neither emails nor addresses.

def _limit_key(scope: str, value: str) -> str:
    return hashlib.sha256(f"{scope}:{value}".encode()).hexdigest()


def reserve_login_attempt(email: str, address: str | None) -> tuple[int, list[int]]:
    """Count one sign-in attempt for `email` (and `address`, when known).

    Returns (wait_s, held): wait_s > 0 means the attempt is refused for that
    many seconds and nothing was counted; otherwise `held` names the rows
    counted, which release_login_attempt drops when the password is right."""
    keys = [("account", _limit_key("account", email.strip().lower()),
             LOGIN_MAX_FAILS_ACCOUNT)]
    if address:
        keys.append(("address", _limit_key("address", address), LOGIN_MAX_FAILS_ADDRESS))
    now = _now_epoch()
    conn = _get_conn()
    with _lock:
        if conn.in_transaction:              # never left open by this module; defensive
            conn.commit()
        conn.execute("BEGIN IMMEDIATE")      # one counter across both workers
        try:
            wait = 0.0
            for scope, key, cap in keys:
                ats = [r["at"] for r in conn.execute(
                    "SELECT at FROM login_failures WHERE scope=? AND key=? AND at>?"
                    " ORDER BY at", (scope, key, now - LOGIN_WINDOW_S))]
                if len(ats) >= cap:
                    wait = max(wait, ats[len(ats) - cap] + LOGIN_WINDOW_S - now)
            if wait > 0:
                conn.rollback()
                return max(1, math.ceil(wait)), []
            held = [conn.execute(
                "INSERT INTO login_failures (scope, key, at) VALUES (?,?,?)",
                (scope, key, now)).lastrowid for scope, key, _ in keys]
            conn.execute("DELETE FROM login_failures WHERE at <= ?",
                         (now - LOGIN_WINDOW_S,))
            conn.commit()
            return 0, held
        except BaseException:
            conn.rollback()
            raise


def release_login_attempt(email: str, held: list[int]) -> None:
    """The password was right: the account's count starts again, and the
    address loses only this attempt."""
    conn = _get_conn()
    with _lock:
        conn.execute("DELETE FROM login_failures WHERE scope='account' AND key=?",
                     (_limit_key("account", email.strip().lower()),))
        conn.executemany("DELETE FROM login_failures WHERE rowid=?",
                         [(rowid,) for rowid in held])
        conn.commit()


# -- chat quota --------------------------------------------------------------

def bump_chat_usage(user_id: str) -> int:
    day = _ist_today()
    conn = _get_conn()
    with _lock:
        conn.execute(
            "INSERT INTO chat_usage (user_id, day, llm_turns) VALUES (?,?,1)"
            " ON CONFLICT(user_id, day) DO UPDATE SET llm_turns=llm_turns+1",
            (user_id, day))
        conn.commit()
    return get_chat_usage(user_id)


def get_chat_usage(user_id: str) -> int:
    row = _get_conn().execute(
        "SELECT llm_turns FROM chat_usage WHERE user_id=? AND day=?",
        (user_id, _ist_today())).fetchone()
    return int(row["llm_turns"]) if row else 0


# -- on-demand analysis quota -------------------------------------------------
# Separate counter from chat: one /analyse run is a full 8-agent pipeline
# (~8 LLM calls), so it is metered far more tightly than a single chat turn.

def bump_analyse_usage(user_id: str) -> int:
    day = _ist_today()
    conn = _get_conn()
    with _lock:
        conn.execute(
            "INSERT INTO analyse_usage (user_id, day, runs) VALUES (?,?,1)"
            " ON CONFLICT(user_id, day) DO UPDATE SET runs=runs+1",
            (user_id, day))
        conn.commit()
    return get_analyse_usage(user_id)


def get_analyse_usage(user_id: str) -> int:
    row = _get_conn().execute(
        "SELECT runs FROM analyse_usage WHERE user_id=? AND day=?",
        (user_id, _ist_today())).fetchone()
    return int(row["runs"]) if row else 0
