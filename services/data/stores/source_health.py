"""
services/data/stores/source_health.py
=====================================
SA-040: is each outside source working today, and has a new kind of warning
appeared?

Every outside failure in September left WARNING lines and nothing counted
them: the IPO bid ladder failed for ten issues in one refresh and the run
still said it was fine; SMTP failed on every send for two months. Two tables
in telemetry.db answer those questions; SA-034 alerts on them and SA-041 shows
them. Nothing here alerts, and nothing here makes a network call.

source_health_day : one row per (IST day, source): how many live calls
        worked and failed, when the last of each was, and the last failure's
        type. The sources are the fixed list `ops.source_health.sources`.
        Only a live call is recorded: a cached or carried-forward value is
        never a success, because no call was made.
error_signatures : one row per (logger, shape of a WARNING+ message), with
        numbers, dates, URLs, addresses, secrets, user ids and ticker symbols
        masked. The first time anyone asks for the new ones, the 30 days of
        app_logs before the first row are loaded as already known (`seeded`),
        so today's routine noise is never "new".

Nothing here raises: telemetry must not change what a fetch returns.
Never log while holding log_store._lock (LOG-1: the record comes back here).
ROLLBACK LINE: `ops.source_health_enabled: false`.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone

from core.config import settings
from core.ops import error_backlog
from services.data.stores import log_store

logger = logging.getLogger(__name__)

_IST = timezone(timedelta(hours=5, minutes=30))
_ERROR_TYPE_RE = re.compile(r"\b[A-Za-z_]\w*(?:Error|Exception|Timeout|Warning)\b")
_PLAIN_TYPE_RE = re.compile(r"[A-Za-z_][\w.]{0,59}")

_unknown_logged: set[str] = set()


def _enabled() -> bool:
    return bool(settings.SOURCE_HEALTH_ENABLED)


# ---------------------------------------------------------------------------
# Source results
# ---------------------------------------------------------------------------

def error_type_of(error: object) -> str | None:
    """A short type for a failure: `http_429` when the exception carries an
    HTTP answer, else the exception's class name. A string is taken only if it
    looks like a type name, so a message (with a key or an address in it) can
    never be stored."""
    if error is None:
        return None
    if isinstance(error, BaseException):
        status = getattr(getattr(error, "response", None), "status_code", None)
        if isinstance(status, int):
            return f"http_{status}"
        return type(error).__name__
    text = str(error)
    return text if _PLAIN_TYPE_RE.fullmatch(text) else "other"


def record_source_result(source: str, ok: bool, error_type: object = None) -> None:
    """Count one live call to `source` for today. Never raises.

    `error_type` is the exception itself or a short type name; it is kept for a
    failure only. A source that is not in the configured list is logged once
    and not stored."""
    try:
        if not _enabled():
            return
        if source not in settings.SOURCE_HEALTH_SOURCES:
            if source not in _unknown_logged:
                _unknown_logged.add(source)
                logger.warning("[source_health] unknown source %r, not recorded", source)
            return
        conn = log_store._get_conn()
        if conn is None:
            return
        now = datetime.now(timezone.utc)
        stamp = now.isoformat()
        failure = None if ok else (error_type_of(error_type) or "other")
        with log_store._lock:
            with conn:
                conn.execute(
                    "INSERT INTO source_health_day "
                    "(day, source, ok, fail, last_ok_at, last_fail_at, last_error_type) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(day, source) DO UPDATE SET "
                    "ok = ok + excluded.ok, fail = fail + excluded.fail, "
                    "last_ok_at = COALESCE(excluded.last_ok_at, last_ok_at), "
                    "last_fail_at = COALESCE(excluded.last_fail_at, last_fail_at), "
                    "last_error_type = COALESCE(excluded.last_error_type, last_error_type)",
                    (now.astimezone(_IST).date().isoformat(), source,
                     1 if ok else 0, 0 if ok else 1,
                     stamp if ok else None, None if ok else stamp, failure))
    except Exception as exc:  # swallow-ok: telemetry never changes a fetch's result
        logger.debug("[source_health] result not recorded (non-fatal): %s",
                     type(exc).__name__)


def observed_download(download, *args, **kwargs):
    """`yf.download` with its outcome recorded under `yfinance`. What it
    returns or raises is passed on unchanged. An empty table is a failure:
    yfinance reports most errors that way instead of raising."""
    try:
        frame = download(*args, **kwargs)
    except Exception as exc:
        record_source_result("yfinance", False, exc)
        raise
    empty = frame is None or getattr(frame, "empty", False) is True
    record_source_result("yfinance", not empty, "empty" if empty else None)
    return frame


def source_health(days: int = 7) -> list[dict]:
    """The rows of the last `days` IST days, newest day first. [] when
    unavailable; never raises."""
    columns = ("day", "source", "ok", "fail", "last_ok_at", "last_fail_at",
               "last_error_type")
    try:
        conn = log_store._get_conn()
        if conn is None:
            return []
        since = (datetime.now(_IST).date() - timedelta(days=max(int(days), 1) - 1)).isoformat()
        with log_store._lock:
            rows = conn.execute(
                f"SELECT {', '.join(columns)} FROM source_health_day WHERE day >= ? "
                "ORDER BY day DESC, source", (since,)).fetchall()
        return [dict(zip(columns, r)) for r in rows]
    except Exception as exc:
        logger.warning("[source_health] read failed (non-fatal): %s", exc)
        return []


# ---------------------------------------------------------------------------
# Error signatures
# ---------------------------------------------------------------------------

# A URL goes whole (userinfo, path and query carry tokens); the host stays,
# since which provider failed is the cause.
_URL_RE = re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://(?:[^\s/@'\"<>]*@)?"
                     r"([^\s/:'\"<>?#]+)[^\s'\"<>]*")
# An account: its name or id after the words that introduce one, and an Atlas
# id (u_ and hex, which can be all letters) wherever it is.
_USER_RE = re.compile(r"(?i)\b(user(?:[_ ]?(?:id|name))?\s*[=:]\s*|for user\s+)"
                      r"['\"]?[^\s,;()'\"<>]+['\"]?")
_USER_ID_RE = re.compile(r"\bu_[0-9a-fA-F]{6,}\b")
# The path and query urllib3 prints after a failed connection: a new one per search.
_URL_PATH_RE = re.compile(r"(?<=url: )/[^\s)'\"]*")
_INDEX_RE = re.compile(r"\^[A-Z][A-Z0-9]{1,15}\b")
# The cause urllib3 buries inside a quoted string, which the template masks.
_CODE_RE = re.compile(r"\[Errno -?\d+\]|\[SSL: [A-Z0-9_]+\]")
# What the shared template would mask but this one must keep, because it tells
# one failure from another: quoted code names where Python's own wording says
# they are code, and index symbols (^NSEI failing is not ^CNXAUTO's routine
# noise; `yf.download` quotes them). A name with no lowercase letter is a stock
# symbol, so it is masked.
_KEEP_RES = (
    re.compile(r"'[A-Za-z_][\w.]{0,60}'(?= object\b)"),
    re.compile(r"(?:(?<=has no attribute )|(?<=No module named )|(?<=keyword argument )"
               r"|(?<=cannot import name )|(?<=KeyError: )|(?<=KeyError\())"
               r"'(?=[^'\n]*[a-z])_{0,2}[A-Za-z][A-Za-z_.]{0,60}_{0,2}'"),
    re.compile(r"'_(?=[^'\n]*[a-z])[A-Za-z_]{1,60}'"),
    # a message that ends in a quoted name: how "%s" prints a KeyError
    re.compile(r"(?<=: )'(?=[^'\n]*[a-z])[A-Za-z_][A-Za-z_ .]{0,40}'(?=[ \t]*(?:\n|$))"),
    re.compile(r"'?\^[A-Z][A-Z0-9]{1,15}\b'?"),
)


def signature_of(message: str, *, ticker: str | None = None,
                 run_id: str | None = None) -> str:
    """The shape of one warning: SA-011's template, with the distinguishing
    code names and error numbers kept, and URLs and user ids masked."""
    held: dict[str, str] = {}

    def _hold(value: str) -> str:
        """A stand-in the template rules leave alone: no digit, no capital."""
        n, tag = len(held), ""
        while True:
            n, r = divmod(n, 26)
            tag += chr(ord("a") + r)
            if not n:
                break
        held[f"qkeep{tag}qz"] = value
        return f"qkeep{tag}qz"

    text = (message or "")[:4000]
    text = _URL_RE.sub(lambda m: _hold(f"<url {m.group(1)}>"), text)
    text = _URL_PATH_RE.sub(lambda m: _hold("<path>"), text)
    text = _USER_RE.sub(lambda m: m.group(1) + _hold("<user>"), text)
    text = _USER_ID_RE.sub(lambda m: _hold("<user>"), text)
    for pattern in _KEEP_RES:
        text = pattern.sub(lambda m: _hold(m.group(0)), text)
    template = error_backlog.normalize(text, ticker=ticker, run_id=run_id)
    for placeholder, value in reversed(list(held.items())):   # one may hold another
        template = template.replace(placeholder, value)
    codes = [c for c in dict.fromkeys(_CODE_RE.findall((message or "")[:4000]))
             if c not in template]
    return " ".join([template, *codes])


def _watched(logger_name: str) -> bool:
    return any(logger_name == p or logger_name.startswith(p + ".")
               for p in settings.SOURCE_HEALTH_LOGGERS)


def _known_noise(message: str) -> bool:
    """Every part of one configured line is in the message, and it names no
    other index."""
    indices = set(_INDEX_RE.findall(message))
    return any(parts and all(p in message for p in parts) and indices <= set(parts)
               for parts in settings.SOURCE_HEALTH_KNOWN_NOISE)


def _error_type_in(message: str) -> str | None:
    found = _ERROR_TYPE_RE.findall(message)
    return found[-1] if found else None


_HISTORY_LOADED = ("", "(history loaded)")     # the marker row: no logger is ""


def _seed(conn) -> None:
    """Load the app_logs history as already-known signatures, once.

    Only a reader calls this: it reads a month of rows, which takes seconds on
    a big table, and a log call must not wait for it. History is the
    `seed_days` before the first signature ever recorded (the handler records a
    signature before its app_logs row, so that row is never part of it). Safe
    from two workers at once: whoever writes the marker writes the history."""
    with log_store._lock:
        if conn.execute("SELECT 1 FROM error_signatures WHERE logger = ? AND sig = ?",
                        _HISTORY_LOADED).fetchone():
            return
        first = conn.execute("SELECT MIN(first_seen) FROM error_signatures").fetchone()[0]
    cutoff = datetime.fromisoformat(first) if first else datetime.now(timezone.utc)
    since = cutoff - timedelta(days=settings.SOURCE_HEALTH_SEED_DAYS)
    with log_store._lock:
        rows = conn.execute(
            "SELECT logger, message, ticker, MIN(run_id), MIN(ts), MAX(ts), COUNT(*) "
            "FROM app_logs WHERE ts >= ? AND ts < ? GROUP BY logger, message, ticker",
            (since.isoformat(), cutoff.isoformat())).fetchall()
    known: dict[tuple[str, str], list] = {}    # key: [error_type, first, last, count]
    for name, message, ticker, run_id, first_ts, last_ts, count in rows:
        if not _watched(name):
            continue
        key = (name, signature_of(message, ticker=ticker, run_id=run_id))
        entry = known.setdefault(key, [_error_type_in(message[:4000]), first_ts, last_ts, 0])
        entry[1] = min(entry[1], first_ts)
        entry[2] = max(entry[2], last_ts)
        entry[3] += count
    with log_store._lock:
        with conn:
            claimed = conn.execute(
                "INSERT OR IGNORE INTO error_signatures "
                "(logger, sig, first_seen, last_seen, count, seeded) VALUES (?, ?, ?, ?, 0, 1)",
                _HISTORY_LOADED + (cutoff.isoformat(), cutoff.isoformat()))
            if claimed.rowcount != 1:
                return                          # the other worker got there first
            conn.executemany(
                "INSERT INTO error_signatures "
                "(logger, sig, error_type, first_seen, last_seen, count, seeded) "
                "VALUES (?, ?, ?, ?, ?, ?, 1) "
                "ON CONFLICT(logger, sig) DO UPDATE SET seeded = 1, "
                "first_seen = MIN(first_seen, excluded.first_seen), "
                "count = count + excluded.count",
                [key + tuple(entry) for key, entry in known.items()])


def record_signature(record: logging.LogRecord, message: str) -> None:
    """Upsert the signature of one log record. Never raises, never logs.

    Called by SQLiteLogHandler BEFORE it writes the record to app_logs, so the
    history load never counts the record in hand as already known."""
    try:
        if not _enabled() or record.levelno < logging.WARNING or not _watched(record.name):
            return
        if record.name == __name__:
            return
        conn = log_store._get_conn()
        if conn is None:
            return
        sig = signature_of(message, ticker=log_store.current_ticker.get(),
                           run_id=log_store.current_run_id.get())
        error_type = (record.exc_info[0].__name__
                      if record.exc_info and record.exc_info[0] else
                      _error_type_in(message[:4000]))
        stamp = datetime.now(timezone.utc).isoformat()
        with log_store._lock:
            with conn:
                conn.execute(
                    "INSERT INTO error_signatures "
                    "(logger, sig, error_type, first_seen, last_seen, count, seeded) "
                    "VALUES (?, ?, ?, ?, ?, 1, ?) "
                    "ON CONFLICT(logger, sig) DO UPDATE SET "
                    "last_seen = excluded.last_seen, count = count + 1",
                    (record.name, sig, error_type, stamp, stamp,
                     1 if _known_noise(message) else 0))
    except Exception:  # swallow-ok: called from a log handler; logging would recurse
        pass


def new_signatures(since: datetime | str, *, strict: bool = False) -> list[dict]:
    """Signatures first seen at or after `since` (a datetime or an ISO time with
    its offset), oldest first; seeded and known-noise ones never. [] when
    switched off (the history load writes) or unavailable; never raises, unless
    `strict`, for a caller that must not read "could not look" as "none"."""
    columns = ("logger", "sig", "error_type", "first_seen", "last_seen", "count")
    try:
        if not _enabled():
            return []
        conn = log_store._get_conn()
        if conn is None:
            if strict:
                raise RuntimeError("the warning signatures could not be read")
            return []
        if isinstance(since, str):
            since = datetime.fromisoformat(since)
        stamp = since.astimezone(timezone.utc).isoformat()
        _seed(conn)
        with log_store._lock:
            rows = conn.execute(
                f"SELECT {', '.join(columns)} FROM error_signatures "
                "WHERE seeded = 0 AND first_seen >= ? ORDER BY first_seen", (stamp,)).fetchall()
        return [dict(zip(columns, r)) for r in rows]
    except Exception as exc:
        if strict:
            raise
        logger.warning("[source_health] signature read failed (non-fatal): %s", exc)
        return []
