"""
services/data/stores/log_store.py
==================================
Permanent log + telemetry archive in SQLite, on the persistent volume.

Why: Railway console logs rotate per-deployment — every redeploy loses the
runtime history (that's why the 3-week investigation of 2026-07 could only
see one day of logs). The JSONL telemetry under outputs/llm_log/ lived on the
ephemeral container filesystem and died with each deploy too. This store puts
both on data/ (the Railway volume, mounted at /app/data), so history survives
deploys indefinitely. Since LOG-1 the JSONL is under data/logs/llm_log/, and
the whole console is kept in files (console_archive.py); app_logs below holds
WARNING and above only.

Tables
------
request_attempts : one row per model, search or market-data request sent,
                   retries included (SA-025); 90 days here, older months in
                   the backup's bucket (history.py, DATA-3)
llm_calls : one row per LLM call (caller, model, tokens, latency, success)
            → permanent cost/reliability analytics across model swaps. A
            failed call also stores error_class (auth / credits / rate_limit /
            network / invalid_output / other) and status_code (SA-035 step
            B); both are NULL on a success and on rows written before it.
run_summaries : one row per completed analysis run (ticker, verdict, score,
            tokens, cost, errors) — mirrors data/logs/run_summaries.jsonl so the
            history is queryable and survives a redeploy.
data_health : one row per run describing what that run actually received —
            per-section fetch outcomes, dimensions scored vs expected, and a
            derived ok/degraded/hollow verdict. Mirrors
            data/logs/data_health.jsonl. Write-only until B5's hollow-run gate.
job_runs  : one row per scheduled job run (SA-036): when it was due, started
            and finished, its status (ok / partial / failed / skipped_by_gate),
            expected and produced counts, the error class and the deploy.
source_health_day, error_signatures : SA-040, written by source_health.py.
page_times : one row per request for a page's data (DATA-2), by route.
budget_readings : one row per read of a provider's balance (SA-035): what
            is left under the key's limit and what it has used; a failed
            read is `dark`, with nothing left recorded as unknown, never 0.
app_logs  : one row per WARNING/ERROR log record from any module (attached
            via configure_logging() — the API server and every standalone
            script entry point). Carries run_id/ticker when the record was
            emitted inside an analysis run, so an error can be traced to the
            verdict it damaged → permanent incident history, queryable long
            after Railway's console has rotated.

Design rules
------------
- Never raises: telemetry failures must not break the pipeline (same
  philosophy as llm_client.record_llm_call).
- WAL mode + busy_timeout: safe under multiple uvicorn workers writing
  concurrently.
- No retention cap: rows are tiny text; the 4.9 GB volume holds years. Only
  request_attempts grows fast enough to move, and it is moved, not purged.

Querying (examples)
-------------------
    sqlite3 data/telemetry.db "SELECT model, COUNT(*), SUM(success=0)
        FROM llm_calls WHERE ts > datetime('now','-7 days') GROUP BY model"
    sqlite3 data/telemetry.db "SELECT * FROM app_logs
        WHERE level='ERROR' ORDER BY id DESC LIMIT 20"
"""

from __future__ import annotations

import functools
import logging
import sqlite3
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core.config import settings
from services.data.stores import console_archive

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None

# Atlas C8 / Blueprint 4 — telemetry user attribution. The auth dependency sets
# this per request (only when ATLAS_ENABLED); log_llm_call reads it so the
# user_id need not be threaded through ~20 call sites. Default None = the shared
# brain (scheduled analysis / self-heal have no request context, so they read
# None and stay NULL — the correct "cost belongs to everyone" bucket).
current_user_id: ContextVar[str | None] = ContextVar("current_user_id", default=None)

# E1 (Three Loops PI) — run correlation. `app_logs` had no way to say WHICH run
# an error came from, so a degradation could not be tied to the verdict it
# damaged. The orchestrator opens `run_context(run_id)` for the whole of
# analyse()/analyse_async() and names the ticker once resolution succeeds;
# every WARNING+ record emitted underneath is stamped without threading an
# argument through ~200 call sites. ContextVars are copied by
# asyncio.to_thread, which is how the async path fans out, so offloaded work
# stays correlated. Default None = no run in flight (scheduler, startup, API
# request handling) — NULL is the honest answer there, not a guess.
current_run_id: ContextVar[str | None] = ContextVar("current_run_id", default=None)
current_ticker: ContextVar[str | None] = ContextVar("current_ticker", default=None)
# SA-025: why the requests made now are a repeat or a stand-in ("app_retry:…",
# "model_fallback:…", "fallback:…"); None for a first request.
request_cause: ContextVar[str | None] = ContextVar("request_cause", default=None)
# DATA-4: the stock, and the analysis run, that calls made outside a run are
# about (`calls_about`). They stamp the call logs only, never app_logs: the
# error backlog takes a row's run id and ticker out of its message, so stamping
# more warnings would regroup the errors it already knows.
_about_run: ContextVar[str | None] = ContextVar("about_run", default=None)
_about_ticker: ContextVar[str | None] = ContextVar("about_ticker", default=None)


def retry_of(last_error: BaseException | None) -> str | None:
    """The cause of a request made again after `last_error`; None for a first."""
    return None if last_error is None else f"app_retry:{type(last_error).__name__}"


@contextmanager
def because(cause: str | None):
    """Stamp `cause` on every request sent inside. None changes nothing."""
    if cause is None:
        yield
        return
    token = request_cause.set(cause)
    try:
        yield
    finally:
        request_cause.reset(token)


@contextmanager
def run_context(run_id: str, ticker: str | None = None):
    """Stamp every WARNING+ record emitted inside this block with `run_id`.

    The ticker is usually unknown at the top of a run (resolution is the first
    LLM call and can itself fail), so it is optional here and named later via
    `set_run_ticker`. Both are restored on exit — including on a raise, so a
    failed run cannot leak its id into the next one on a reused thread.
    """
    run_token = current_run_id.set(run_id)
    ticker_token = current_ticker.set(ticker)
    try:
        yield
    finally:
        current_ticker.reset(ticker_token)
        current_run_id.reset(run_token)


def set_run_ticker(ticker: str | None) -> None:
    """Name the ticker of the run in flight, once resolution has produced one."""
    current_ticker.set(ticker)


@contextmanager
def calls_about(ticker: str | None, run_id: str | None = None):
    """DATA-4: stamp the model calls and outside requests made inside with the
    stock they are about, and with the analysis `run_id` they follow, where no
    run is open. Example: the daily review of MARUTI asks for its thesis check
    here; the analysis it makes in between opens its own run, which wins."""
    run_token = _about_run.set(run_id or None)
    ticker_token = _about_ticker.set(ticker or None)
    try:
        yield
    finally:
        _about_ticker.reset(ticker_token)
        _about_run.reset(run_token)


def about_its_ticker(fn):
    """`calls_about` for a whole function whose first argument is `ticker`."""
    @functools.wraps(fn)
    def run(ticker, *args, **kwargs):
        with calls_about(ticker):
            return fn(ticker, *args, **kwargs)
    return run


def _call_run() -> str | None:
    return current_run_id.get() or _about_run.get()


def _call_ticker() -> str | None:
    return current_ticker.get() or _about_ticker.get()


def _listed_ticker() -> str | None:
    """The call's stock, when NSE lists it; else None. A run that could not name
    its stock has what the user typed there, and so have the shadows that measure
    it. request_attempts goes to the backup's bucket, where nothing is deleted
    (DATA-3), and typed text can name a person."""
    ticker = _call_ticker()
    if not ticker:
        return None
    from services.data.fetchers.bhavcopy import is_listed       # not at the top: it imports this module
    return ticker if is_listed(ticker) else None


_SCHEMA = """
CREATE TABLE IF NOT EXISTS llm_calls (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            TEXT NOT NULL,
    caller        TEXT NOT NULL,
    model         TEXT NOT NULL,
    input_tokens  INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    latency_ms    INTEGER NOT NULL DEFAULT 0,
    success       INTEGER NOT NULL DEFAULT 1,
    user_id       TEXT,
    -- SA-035 step B, for a fresh database; an existing one gets them from
    -- _migrate. NULL on a success.
    error_class   TEXT,
    status_code   INTEGER,
    -- DATA-4: the analysis run and the stock the call was for; NULL = not
    -- known, or a row from before. An existing database gets them, and the
    -- index over run_id, from _migrate.
    run_id        TEXT,
    ticker        TEXT
);
CREATE INDEX IF NOT EXISTS idx_llm_calls_ts ON llm_calls (ts);
CREATE INDEX IF NOT EXISTS idx_llm_calls_model ON llm_calls (model);

-- E1 adds run_id/ticker. They are declared here for a FRESH database only;
-- an existing one (prod holds 4,357 rows) is migrated by _add_column below,
-- and the index over run_id is created there too — putting it in this script
-- would abort the whole executescript on a pre-E1 DB and take telemetry down.
CREATE TABLE IF NOT EXISTS app_logs (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL,
    level   TEXT NOT NULL,
    logger  TEXT NOT NULL,
    message TEXT NOT NULL,
    run_id  TEXT,
    ticker  TEXT
);
CREATE INDEX IF NOT EXISTS idx_app_logs_ts ON app_logs (ts);
CREATE INDEX IF NOT EXISTS idx_app_logs_level ON app_logs (level);

-- B1 (Three Loops PI) — one row per completed analysis run, mirroring
-- data/logs/run_summaries.jsonl. The JSONL is the human/UI copy; this is the
-- queryable one that survives a redeploy.
CREATE TABLE IF NOT EXISTS run_summaries (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts                      TEXT NOT NULL,
    run_id                  TEXT NOT NULL,
    ticker                  TEXT NOT NULL,
    company_name            TEXT,
    started_at              TEXT,
    duration_seconds        REAL NOT NULL DEFAULT 0,
    final_score             REAL,
    verdict                 TEXT,
    total_prompt_tokens     INTEGER NOT NULL DEFAULT 0,
    total_completion_tokens INTEGER NOT NULL DEFAULT 0,
    total_cost_usd          REAL NOT NULL DEFAULT 0,
    agent_scores            TEXT,
    error_count             INTEGER NOT NULL DEFAULT 0,
    errors                  TEXT
);
CREATE INDEX IF NOT EXISTS idx_run_summaries_ts ON run_summaries (ts);
CREATE INDEX IF NOT EXISTS idx_run_summaries_ticker ON run_summaries (ticker);

-- B2 (Three Loops PI) — one row per run describing what that run actually
-- received: per-section fetch outcomes and which dimensions the analyst
-- produced. Mirrors data/logs/data_health.jsonl. Write-only until B5.
CREATE TABLE IF NOT EXISTS data_health (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ts                  TEXT NOT NULL,
    run_id              TEXT NOT NULL,
    ticker              TEXT NOT NULL,
    sector              TEXT,
    sections            TEXT,
    live                INTEGER NOT NULL DEFAULT 0,
    degraded            INTEGER NOT NULL DEFAULT 0,
    empty               INTEGER NOT NULL DEFAULT 0,
    not_applicable      INTEGER NOT NULL DEFAULT 0,
    dimensions_expected INTEGER NOT NULL DEFAULT 0,
    dimensions_scored   INTEGER NOT NULL DEFAULT 0,
    dimensions_missing  TEXT,
    api_calls           TEXT,
    health              TEXT,
    -- SA-002 (contract v2). NULL on every v1 row, which is how readers tell
    -- a row whose section statuses meant "did not raise" from one whose
    -- statuses are its producers' verdicts. Also added by _migrate.
    contract_version    INTEGER,
    section_provenance  TEXT,
    stale               INTEGER,
    fallback            INTEGER,
    unverified          INTEGER,
    essential_unusable  TEXT,
    health_reasons      TEXT
);
CREATE INDEX IF NOT EXISTS idx_data_health_ts ON data_health (ts);
CREATE INDEX IF NOT EXISTS idx_data_health_health ON data_health (health);

-- Atlas C8 (BP4) — nightly cost rollup. user_id NULL = the shared-brain bucket.
CREATE TABLE IF NOT EXISTS cost_by_user_day (
    day           TEXT NOT NULL,
    user_id       TEXT,
    calls         INTEGER NOT NULL DEFAULT 0,
    input_tokens  INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_cost_by_user_day ON cost_by_user_day (day);

-- SA-036 — one row per scheduled job run: the history behind the last-run
-- view in data/scheduler_job_outcomes.json. expected and produced are small
-- JSON objects of counts ({"reviews": 16}); deploy_id and git_sha are
-- Railway's, NULL off Railway.
CREATE TABLE IF NOT EXISTS job_runs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id        TEXT NOT NULL,
    scheduled_for TEXT,
    started_at    TEXT NOT NULL,
    finished_at   TEXT NOT NULL,
    status        TEXT NOT NULL,
    expected      TEXT,
    produced      TEXT,
    error_type    TEXT,
    note          TEXT,
    deploy_id     TEXT,
    git_sha       TEXT
);
CREATE INDEX IF NOT EXISTS idx_job_runs_job ON job_runs (job_id, started_at);

-- SA-035 step A — one row per read of a provider's balance (the daily
-- provider_budget_read job). status ok | dark: a dark read (failed, malformed,
-- timed out, no key) has remaining NULL, never 0. An ok read of a key with no
-- limit has remaining and limit_amount NULL too: unknown, not empty. Money is
-- in `unit` (usd for OpenRouter). usage_total is the key's all-time usage, the
-- source of spend per day. `limit_amount`, not `limit`: an SQL keyword.
CREATE TABLE IF NOT EXISTS budget_readings (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    provider      TEXT NOT NULL,
    ts            TEXT NOT NULL,
    status        TEXT NOT NULL,
    remaining     REAL,
    limit_amount  REAL,
    unit          TEXT,
    usage_daily   REAL,
    usage_weekly  REAL,
    usage_monthly REAL,
    usage_total   REAL,
    limit_reset   TEXT,
    error_type    TEXT
);
CREATE INDEX IF NOT EXISTS idx_budget_readings ON budget_readings (provider, ts);

-- DATA-1 — per (IST day, store under data/), its size after the nightly backup.
-- `rows` is NULL when the store has no database and no .jsonl file, or could
-- not be counted: unknown, not empty.
CREATE TABLE IF NOT EXISTS store_sizes (
    day    TEXT NOT NULL,
    store  TEXT NOT NULL,
    bytes  INTEGER NOT NULL,
    files  INTEGER NOT NULL,
    rows   INTEGER,
    PRIMARY KEY (day, store)
);

-- DATA-2 — one row per request for a page's data (services/api/page_timing.py):
-- the route as written in the code, never the path. No user id.
CREATE TABLE IF NOT EXISTS page_times (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL,
    route   TEXT NOT NULL,
    method  TEXT NOT NULL,
    status  INTEGER NOT NULL,
    ms      REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_page_times_ts ON page_times (ts);

-- SA-040 — per (IST day, source), the live calls that worked and failed.
CREATE TABLE IF NOT EXISTS source_health_day (
    day             TEXT NOT NULL,
    source          TEXT NOT NULL,
    ok              INTEGER NOT NULL DEFAULT 0,
    fail            INTEGER NOT NULL DEFAULT 0,
    last_ok_at      TEXT,
    last_fail_at    TEXT,
    last_error_type TEXT,
    PRIMARY KEY (day, source)
);

-- SA-040 — one row per shape of WARNING+ message. seeded = 1: already known
-- (loaded from app_logs on the first run, or configured noise), never "new".
CREATE TABLE IF NOT EXISTS error_signatures (
    logger     TEXT NOT NULL,
    sig        TEXT NOT NULL,
    error_type TEXT,
    first_seen TEXT NOT NULL,
    last_seen  TEXT NOT NULL,
    count      INTEGER NOT NULL DEFAULT 0,
    seeded     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (logger, sig)
);

-- SA-025 — one row per request that actually left the process, retries
-- included: model (services/clients/llm_attempts.py), search and market data
-- (services/clients/request_attempts.py). NULL = the provider did not say: no
-- token count, credit or price is assumed. No user id, header, prompt, search
-- text or answer.
CREATE TABLE IF NOT EXISTS request_attempts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            TEXT NOT NULL,
    kind          TEXT NOT NULL,
    provider      TEXT NOT NULL,
    model         TEXT,
    served_by     TEXT,
    run_id        TEXT,
    attempt       INTEGER NOT NULL DEFAULT 0,
    retry_cause   TEXT,
    outcome       TEXT NOT NULL,
    status_code   INTEGER,
    latency_ms    INTEGER NOT NULL DEFAULT 0,
    streamed      INTEGER NOT NULL DEFAULT 0,
    input_tokens  INTEGER,
    output_tokens INTEGER,
    cost_usd      REAL,
    credits       REAL,
    ticker        TEXT          -- DATA-4: as in llm_calls
);
CREATE INDEX IF NOT EXISTS idx_request_attempts_ts ON request_attempts (ts);
CREATE INDEX IF NOT EXISTS idx_request_attempts_run ON request_attempts (run_id);
"""


_DATA_HEALTH_V2_COLUMNS = (
    ("contract_version", "INTEGER"),
    ("section_provenance", "TEXT"),
    ("stale", "INTEGER"),
    ("fallback", "INTEGER"),
    ("unverified", "INTEGER"),
    ("essential_unusable", "TEXT"),
    ("health_reasons", "TEXT"),
)


def _add_column(conn: sqlite3.Connection, table: str, column: str, decl: str) -> None:
    """Add a nullable column to an existing table; a no-op once it is there.

    SQLite has no `ADD COLUMN IF NOT EXISTS`, so the duplicate-column error is
    the check. Anything else is left for _migrate to decide about.
    """
    try:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
        conn.commit()
    except sqlite3.OperationalError as exc:
        if "duplicate column" not in str(exc).lower():
            raise


def _migrate(conn: sqlite3.Connection) -> str | None:
    """Bring an older database up to the current schema. Never raises: returns
    what went wrong, or None, for the caller to log once it holds no lock.

    Every added column is nullable: old rows keep NULL and stay readable, which
    is why no history is ever rewritten here.

    Non-fatal by design. Two uvicorn workers boot together and both ALTER the
    same table, so one can meet `database is locked`. If that escaped, the
    outer guard in _get_conn would return None and the worker would archive
    NOTHING — llm_calls, run_summaries and data_health included — until the
    next restart. Degrading to the one column we could not add is far cheaper,
    and the next boot retries.
    """
    try:
        _add_column(conn, "llm_calls", "user_id", "TEXT")   # Atlas C8
        _add_column(conn, "llm_calls", "error_class", "TEXT")      # SA-035 B
        _add_column(conn, "llm_calls", "status_code", "INTEGER")   # SA-035 B
        _add_column(conn, "request_attempts", "credits", "REAL")   # SA-025 B
        _add_column(conn, "app_logs", "run_id", "TEXT")     # E1
        _add_column(conn, "app_logs", "ticker", "TEXT")     # E1
        for column, decl in _DATA_HEALTH_V2_COLUMNS:        # SA-002
            _add_column(conn, "data_health", column, decl)
        _add_column(conn, "llm_calls", "run_id", "TEXT")            # DATA-4
        _add_column(conn, "llm_calls", "ticker", "TEXT")            # DATA-4
        _add_column(conn, "request_attempts", "ticker", "TEXT")     # DATA-4
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_llm_calls_run_id ON llm_calls (run_id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_app_logs_run_id ON app_logs (run_id)"
        )
        conn.commit()
    except Exception as exc:  # swallow-ok: _get_conn logs it after letting go of _lock
        return f"{exc}"
    return None


def _get_conn() -> sqlite3.Connection | None:
    """Lazily open (and initialize) the shared connection. None on failure.

    Double-checked locking: the fast path stays lock-free once the connection
    exists, but first touch is serialised. Without that, two threads reaching
    an untouched telemetry.db both ran `PRAGMA journal_mode=WAL` and the DDL,
    one lost with `database is locked`, and its record was dropped — silently,
    because every writer here is non-fatal by design. E1's parallel-run test
    reproduces it; the analysis path fans out through asyncio.to_thread, so
    concurrent first touch is normal, not exotic.

    Callers must never hold `_lock` when calling this (they don't: every writer
    takes it only around its INSERT), or this would deadlock on a plain Lock.

    ⚠ Serialises threads, NOT processes. Prod runs two uvicorn workers and they
    still race each other on first touch; `busy_timeout=5000` covers that, and
    the DDL is all `IF NOT EXISTS`, so the loser retries on its next write.
    """
    global _conn
    if _conn is not None:
        return _conn
    failed = incomplete = None
    with _lock:
        if _conn is not None:      # another thread initialised while we waited
            return _conn
        try:
            db_path = Path(getattr(settings, "TELEMETRY_DB_PATH", "data/telemetry.db"))
            db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(db_path), check_same_thread=False, timeout=5.0)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA busy_timeout=5000")
            conn.executescript(_SCHEMA)
            incomplete = _migrate(conn)
            _conn = conn
        except Exception as exc:  # swallow-ok: logged below, once _lock is free
            failed = exc
    # Never log while holding _lock (LOG-1): the record runs every handler on
    # this thread, and anything there that logs a warning of its own comes back
    # here for the same lock and waits on it forever.
    if failed is not None:
        logger.warning("[log_store] init failed (non-fatal, telemetry off): %s", failed)
        return None
    if incomplete is not None:
        logger.warning(
            "[log_store] schema migration incomplete (non-fatal, telemetry stays "
            "up; retried on next boot): %s", incomplete,
        )
    return _conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _insert(conn: sqlite3.Connection, table: str, values: dict, optional: tuple) -> None:
    """INSERT `values`. A column named in `optional` that this database does
    not have, because its migration met another worker's lock at boot, is left
    out, so the row is still written. The caller holds `_lock`."""
    while True:
        try:
            conn.execute(f"INSERT INTO {table} ({', '.join(values)}) "
                         f"VALUES ({', '.join('?' * len(values))})", tuple(values.values()))
            return
        except sqlite3.OperationalError as exc:
            missing = next((c for c in optional if c in values
                            and str(exc).endswith(f"no column named {c}")), None)
            if missing is None:
                raise
            values = {k: v for k, v in values.items() if k != missing}


def log_llm_call(
    caller: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    latency_ms: int,
    success: bool,
    user_id: str | None = None,
    error_class: str | None = None,
    status_code: int | None = None,
    run_id: str | None = None,
    ticker: str | None = None,
) -> None:
    """Persist one LLM call. Never raises.

    Atlas C8 (BP4): `user_id` attributes the cost to a user; when omitted it
    falls back to the `current_user_id` ContextVar (set by the auth dependency
    for chat / on-demand analyse / narrator). It stays NULL for scheduled work
    (no request context) — NULL = the shared brain.

    SA-035 step B: `error_class` and `status_code` are stored for a failed
    call only; a success stores NULL whatever is passed.

    DATA-4: `run_id` and `ticker` name the analysis run and the stock the call
    was for; when omitted, those of the run in flight, else of `calls_about`.
    NULL = not known.

    When the migration could not add a later column (another worker held the
    lock at boot), the row is still written without it.
    """
    try:
        uid = user_id if user_id is not None else current_user_id.get()
        if success:
            error_class, status_code = None, None
        conn = _get_conn()
        if conn is None:
            return
        row = {
            "ts": _now(), "caller": caller, "model": model, "input_tokens": input_tokens,
            "output_tokens": output_tokens, "latency_ms": latency_ms,
            "success": 1 if success else 0, "user_id": uid,
            "error_class": error_class, "status_code": status_code,
            "run_id": run_id or _call_run(), "ticker": ticker or _call_ticker(),
        }
        with _lock:
            _insert(conn, "llm_calls", row,
                    optional=("error_class", "status_code", "run_id", "ticker"))
            conn.commit()
    except Exception as exc:
        logger.warning("[log_store] llm_call write failed (non-fatal): %s", exc)


def log_request_attempt(
    *,
    kind: str,
    provider: str,
    outcome: str,
    model: str | None = None,
    served_by: str | None = None,
    attempt: int = 0,
    retry_cause: str | None = None,
    status_code: int | None = None,
    latency_ms: int = 0,
    streamed: bool = False,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    cost_usd: float | None = None,
    credits: float | None = None,
) -> None:
    """SA-025: one request that left the process, stamped with the run in
    flight and, when `retry_cause` is not given, the cause in force
    (`because`). DATA-4: and with its stock, when NSE lists it; outside a run,
    the run and the stock are those of `calls_about`. Never raises."""
    try:
        conn = _get_conn()
        if conn is None:
            return
        row = {
            "ts": _now(), "kind": kind, "provider": provider, "model": model,
            "served_by": served_by, "run_id": _call_run(), "attempt": attempt,
            "retry_cause": retry_cause or request_cause.get(), "outcome": outcome,
            "status_code": status_code, "latency_ms": latency_ms,
            "streamed": 1 if streamed else 0, "input_tokens": input_tokens,
            "output_tokens": output_tokens, "cost_usd": cost_usd, "credits": credits,
            "ticker": _listed_ticker(),
        }
        with _lock:
            _insert(conn, "request_attempts", row, optional=("ticker",))
            conn.commit()
    except Exception as exc:
        logger.warning("[log_store] request_attempt write failed (non-fatal): %s", exc)


def log_run_summary(
    *,
    run_id: str,
    ticker: str,
    company_name: str | None,
    started_at: str | None,
    duration_seconds: float,
    final_score: float | None,
    verdict: str | None,
    total_prompt_tokens: int,
    total_completion_tokens: int,
    total_cost_usd: float,
    agent_scores: str | None,
    error_count: int,
    errors: str | None,
) -> None:
    """Persist one completed analysis run. Never raises.

    B1: the JSONL copy lived on ephemeral container storage and held 13 rows
    after 53 days of prod traffic. `agent_scores` and `errors` arrive
    pre-serialised as JSON text — this store does no shaping.
    """
    try:
        conn = _get_conn()
        if conn is None:
            return
        with _lock:
            conn.execute(
                "INSERT INTO run_summaries "
                "(ts, run_id, ticker, company_name, started_at, duration_seconds, "
                "final_score, verdict, total_prompt_tokens, total_completion_tokens, "
                "total_cost_usd, agent_scores, error_count, errors) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (_now(), run_id, ticker, company_name, started_at, duration_seconds,
                 final_score, verdict, total_prompt_tokens, total_completion_tokens,
                 total_cost_usd, agent_scores, error_count, errors),
            )
            conn.commit()
    except Exception as exc:
        logger.warning("[log_store] run_summary write failed (non-fatal): %s", exc)


def run_summary_count() -> int:
    """How many runs the durable archive holds. 0 when unavailable; never raises."""
    try:
        conn = _get_conn()
        if conn is None:
            return 0
        with _lock:
            row = conn.execute("SELECT COUNT(*) FROM run_summaries").fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("[log_store] run_summary count failed (non-fatal): %s", exc)
        return 0


def log_data_health(
    *,
    run_id: str,
    ticker: str,
    sector: str | None,
    sections: str | None,
    live: int,
    degraded: int,
    empty: int,
    not_applicable: int,
    dimensions_expected: int,
    dimensions_scored: int,
    dimensions_missing: str | None,
    api_calls: str | None,
    health: str | None,
    contract_version: int | None = None,
    section_provenance: str | None = None,
    stale: int | None = None,
    fallback: int | None = None,
    unverified: int | None = None,
    essential_unusable: str | None = None,
    health_reasons: str | None = None,
) -> None:
    """Persist one run's data-health row. Never raises.

    B2: `sections`, `dimensions_missing` and `api_calls` arrive pre-serialised
    as JSON text — this store does no shaping. SA-002's fields arrive the
    same way and default to NULL, which is what a v1 row holds.
    """
    try:
        conn = _get_conn()
        if conn is None:
            return
        with _lock:
            conn.execute(
                "INSERT INTO data_health "
                "(ts, run_id, ticker, sector, sections, live, degraded, empty, "
                "not_applicable, dimensions_expected, dimensions_scored, "
                "dimensions_missing, api_calls, health, contract_version, "
                "section_provenance, stale, fallback, unverified, "
                "essential_unusable, health_reasons) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (_now(), run_id, ticker, sector, sections, live, degraded, empty,
                 not_applicable, dimensions_expected, dimensions_scored,
                 dimensions_missing, api_calls, health, contract_version,
                 section_provenance, stale, fallback, unverified,
                 essential_unusable, health_reasons),
            )
            conn.commit()
    except Exception as exc:
        logger.warning("[log_store] data_health write failed (non-fatal): %s", exc)


def data_health_count(health: str | None = None, contract_version: int | None = None) -> int:
    """How many health rows the durable archive holds, optionally by verdict.

    SA-002: `contract_version` narrows to one contract — 1 counts the v1 rows
    (NULL in the column), 2 the rows whose sections are producer verdicts. A
    v1 `ok` and a v2 `ok` are different claims, so a rate over both mixes
    them; None keeps the old all-rows count.

    0 when unavailable; never raises. B3's watchdog check reads the trailing
    degraded+hollow rate off this table.
    """
    try:
        conn = _get_conn()
        if conn is None:
            return 0
        clauses: list[str] = []
        params: list = []
        if health is not None:
            clauses.append("health = ?")
            params.append(health)
        if contract_version == 1:
            clauses.append("contract_version IS NULL")
        elif contract_version is not None:
            clauses.append("contract_version = ?")
            params.append(contract_version)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with _lock:
            row = conn.execute(f"SELECT COUNT(*) FROM data_health{where}", params).fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("[log_store] data_health count failed (non-fatal): %s", exc)
        return 0


def data_health_rows(limit: int = 100) -> list[dict]:
    """The newest `limit` data-health rows as plain dicts, JSON columns still text.
    Shape them with `data_health.normalize_health_row`. [] when unavailable;
    never raises."""
    try:
        conn = _get_conn()
        if conn is None:
            return []
        with _lock:
            cur = conn.execute(
                "SELECT * FROM data_health ORDER BY id DESC LIMIT ?", (int(limit),))
            names = [d[0] for d in cur.description]
            rows = cur.fetchall()
        return [dict(zip(names, r)) for r in rows]
    except Exception as exc:
        logger.warning("[log_store] data_health read failed (non-fatal): %s", exc)
        return []


def rollup_cost_by_user_day(day: str | None = None) -> dict:
    """Atlas C8 (BP4): rebuild the `cost_by_user_day` rows for one UTC day from
    `llm_calls`, grouped by user_id (NULL = shared brain). Idempotent — a day is
    fully replaced on each run. Returns a summary; never raises."""
    summary = {"day": day, "buckets": 0}
    try:
        conn = _get_conn()
        if conn is None:
            return summary
        day = day or _now()[:10]
        summary["day"] = day
        with _lock:
            conn.execute("DELETE FROM cost_by_user_day WHERE day = ?", (day,))
            cur = conn.execute(
                "INSERT INTO cost_by_user_day (day, user_id, calls, input_tokens,"
                " output_tokens) SELECT ?, user_id, COUNT(*), "
                " COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0)"
                " FROM llm_calls WHERE substr(ts,1,10) = ? GROUP BY user_id",
                (day, day))
            conn.commit()
            summary["buckets"] = cur.rowcount
        return summary
    except Exception as exc:
        logger.warning("[log_store] cost rollup failed (non-fatal): %s", exc)
        return summary


_JOB_RUN_COLUMNS = ("job_id", "scheduled_for", "started_at", "finished_at", "status",
                    "expected", "produced", "error_type", "note", "deploy_id", "git_sha")


def log_job_run(**row) -> bool:
    """Persist one scheduled job run (SA-036). Never raises; False when the
    row could not be written. `expected` and `produced` arrive pre-serialised
    as JSON text, like the other stores' JSON columns."""
    try:
        conn = _get_conn()
        if conn is None:
            return False
        values = tuple(row.get(column) for column in _JOB_RUN_COLUMNS)
        with _lock:
            conn.execute(
                f"INSERT INTO job_runs ({', '.join(_JOB_RUN_COLUMNS)}) "
                f"VALUES ({', '.join('?' for _ in _JOB_RUN_COLUMNS)})", values)
            conn.commit()
        return True
    except Exception as exc:
        logger.warning("[log_store] job_run write failed (non-fatal): %s", exc)
        return False


def job_run_rows(job_id: str | None = None, limit: int = 100) -> list[dict]:
    """The newest job runs first, optionally for one job. [] when unavailable;
    never raises."""
    try:
        conn = _get_conn()
        if conn is None:
            return []
        sql = f"SELECT {', '.join(_JOB_RUN_COLUMNS)} FROM job_runs"
        args: tuple = ()
        if job_id is not None:
            sql += " WHERE job_id = ?"
            args = (job_id,)
        sql += " ORDER BY id DESC LIMIT ?"
        with _lock:
            rows = conn.execute(sql, args + (int(limit),)).fetchall()
        return [dict(zip(_JOB_RUN_COLUMNS, r)) for r in rows]
    except Exception as exc:
        logger.warning("[log_store] job_run read failed (non-fatal): %s", exc)
        return []


def job_ran_since(job_id: str, since: datetime) -> bool:
    """Is a run of this job on record that started at `since` or later? Raises
    when it cannot look, so "no answer" is never read as "no run" (SA-037)."""
    conn = _get_conn()
    if conn is None:
        raise RuntimeError("telemetry.db is not available")
    with _lock:
        rows = conn.execute("SELECT started_at FROM job_runs WHERE job_id = ? "
                            "ORDER BY id DESC LIMIT 200", (job_id,)).fetchall()
    return any(datetime.fromisoformat(started_at) >= since for (started_at,) in rows)


BUDGET_READING_COLUMNS = ("provider", "ts", "status", "remaining", "limit_amount", "unit",
                          "usage_daily", "usage_weekly", "usage_monthly", "usage_total",
                          "limit_reset", "error_type")


def log_budget_reading(**row) -> bool:
    """Persist one provider balance reading (SA-035 step A). Never raises;
    False when the row could not be written."""
    try:
        conn = _get_conn()
        if conn is None:
            return False
        values = tuple(row.get(column) for column in BUDGET_READING_COLUMNS)
        with _lock:
            conn.execute(
                f"INSERT INTO budget_readings ({', '.join(BUDGET_READING_COLUMNS)}) "
                f"VALUES ({', '.join('?' for _ in BUDGET_READING_COLUMNS)})", values)
            conn.commit()
        return True
    except Exception as exc:
        logger.warning("[log_store] budget reading write failed (non-fatal): %s", exc)
        return False


def budget_reading_rows(provider: str, since: str | None = None,
                        limit: int = 50) -> list[dict]:
    """One provider's readings, newest first, optionally only those at or
    after the ISO time `since`. [] when unavailable; never raises."""
    try:
        conn = _get_conn()
        if conn is None:
            return []
        sql = (f"SELECT {', '.join(BUDGET_READING_COLUMNS)} FROM budget_readings"
               " WHERE provider = ?")
        args: tuple = (provider,)
        if since is not None:
            sql += " AND ts >= ?"
            args += (since,)
        sql += " ORDER BY ts DESC, id DESC LIMIT ?"
        with _lock:
            rows = conn.execute(sql, args + (int(limit),)).fetchall()
        return [dict(zip(BUDGET_READING_COLUMNS, r)) for r in rows]
    except Exception as exc:
        logger.warning("[log_store] budget reading read failed (non-fatal): %s", exc)
        return []


def log_store_sizes(day: str, sizes: list[dict]) -> bool:
    """Persist one night's size of every store (DATA-1); a second run that
    day updates its rows. Never raises; False when they could not be written."""
    try:
        conn = _get_conn()
        if conn is None:
            return False
        values = [(day, s["store"], int(s["bytes"]), int(s["files"]), s.get("rows"))
                  for s in sizes]
        with _lock:
            conn.executemany("INSERT INTO store_sizes (day, store, bytes, files, rows) "
                             "VALUES (?, ?, ?, ?, ?) ON CONFLICT (day, store) DO UPDATE SET "
                             "bytes = excluded.bytes, files = excluded.files, rows = excluded.rows",
                             values)
            conn.commit()
        return True
    except Exception as exc:
        logger.warning("[log_store] store sizes write failed (non-fatal): %s", exc)
        return False


def log_page_times(rows: list[dict]) -> bool:
    """Persist a batch of request times (DATA-2). Never raises; False when
    they could not be written."""
    try:
        conn = _get_conn()
        if conn is None:
            return False
        with _lock:
            conn.executemany("INSERT INTO page_times (ts, route, method, status, ms) "
                             "VALUES (:ts, :route, :method, :status, :ms)", rows)
            conn.commit()
        return True
    except Exception as exc:
        logger.warning("[log_store] page times write failed (non-fatal): %s", exc)
        return False


def store_size_rows(since: str) -> list[dict]:
    """The nightly sizes from IST day `since` on, oldest first. [] when
    unavailable; never raises."""
    try:
        conn = _get_conn()
        if conn is None:
            return []
        with _lock:
            rows = conn.execute("SELECT day, store, bytes, files, rows FROM store_sizes "
                                "WHERE day >= ? ORDER BY day, store", (since,)).fetchall()
        return [dict(zip(("day", "store", "bytes", "files", "rows"), r)) for r in rows]
    except Exception as exc:
        logger.warning("[log_store] store sizes read failed (non-fatal): %s", exc)
        return []


def log_app_record(
    level: str,
    logger_name: str,
    message: str,
    run_id: str | None = None,
    ticker: str | None = None,
) -> None:
    """Persist one application log record. Never raises.

    E1: `run_id`/`ticker` default to the `run_context` in flight, so the
    handler passes nothing and an error logged anywhere under a run is tied to
    it. Both stay NULL outside a run — that is the honest answer, not a gap.
    """
    try:
        rid = run_id if run_id is not None else current_run_id.get()
        tkr = ticker if ticker is not None else current_ticker.get()
        conn = _get_conn()
        if conn is None:
            return
        with _lock:
            conn.execute(
                "INSERT INTO app_logs (ts, level, logger, message, run_id, ticker) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (_now(), level, logger_name, message[:4000], rid, tkr),
            )
            conn.commit()
    except Exception:
        pass  # never let telemetry recurse into logging


def anonymize_user(user_id: str) -> int:
    """DPDP erasure (Atlas C6): detach a deleted user's LLM-cost rows from their
    identity (user_id → NULL) while *preserving the rows* — cost/telemetry is a
    shared-brain signal, so B4 Q3 chose ANONYMIZE over delete. Returns the number
    of rows anonymized; never raises.

    The `user_id` column on llm_calls is added by Atlas C8; until then the table
    has no such column, so a missing-column error is a benign no-op (there is
    nothing yet to anonymize). Idempotent — a second call anonymizes 0.
    """
    try:
        conn = _get_conn()
        if conn is None:
            return 0
        with _lock:
            try:
                cur = conn.execute(
                    "UPDATE llm_calls SET user_id=NULL WHERE user_id=?", (user_id,))
                conn.commit()
                return cur.rowcount or 0
            except sqlite3.OperationalError as exc:
                if "no such column" in str(exc).lower():
                    return 0            # pre-C8: llm_calls has no user_id yet
                raise
    except Exception as exc:
        logger.warning("[log_store] anonymize_user failed (non-fatal): %s", exc)
        return 0


class SQLiteLogHandler(logging.Handler):
    """logging.Handler that mirrors WARNING+ records into app_logs.

    Attach once to the root logger (services/api/server.py). Guarded against
    recursion: records emitted by this module itself are dropped.
    """

    def emit(self, record: logging.LogRecord) -> None:
        if record.name == __name__:
            return  # never log our own warnings back into ourselves
        try:
            message = self.format(record)
        except Exception:  # swallow-ok: a log handler; logging the failure would recurse
            return
        try:
            # SA-040, first: its history load reads the app_logs rows older
            # than the first signature, and this record is not one of them.
            from services.data.stores import source_health
            source_health.record_signature(record, message)
        except Exception:  # swallow-ok: the app_logs row below is still written
            pass
        try:
            log_app_record(record.levelname, record.name, message)
        except Exception:  # swallow-ok: a log handler; logging the failure would recurse
            pass


# ---------------------------------------------------------------------------
# One logging setup for every entry point (E1)
# ---------------------------------------------------------------------------
# Before E1 the archive handler was attached in exactly one place —
# services/api/server.py — so the APScheduler jobs (in-process with the API)
# were covered but anything run as `railway ssh python -m ...` archived
# nothing. This lives beside the handler rather than in a new module so that
# `core` never has to import from `services` to configure its own logging.

_IST = timezone(timedelta(hours=5, minutes=30))

_CONSOLE_FORMAT = "%(asctime)s %(levelname)-8s [%(name)s] %(message)s"


class _ISTFormatter(logging.Formatter):
    """Console timestamps in IST (UTC+5:30) with the full date.

    The market, the schedule and the person reading the console are all on IST;
    UTC console lines cost a mental conversion on every incident.
    """

    def formatTime(self, record, datefmt=None):
        return datetime.fromtimestamp(record.created, tz=_IST).strftime(
            "%Y-%m-%d %H:%M:%S IST"
        )


def configure_logging(
    level: int | str = logging.INFO,
    *,
    stream=None,
    ist_time: bool = True,
) -> None:
    """Configure console logging and attach the permanent archives: WARNING+
    rows in telemetry.db, and the whole console in files (LOG-1,
    console_archive.py).

    Idempotent: safe to call from a module imported by an already-configured
    process. That matters because the RL workflow modules configure at import
    time and the API server imports them — a second archive handler would
    double every row.

    E1 also fixes a duplication measured in prod on 2026-08-26: the archive
    handler was given a `%(message)s` formatter and then had it overwritten two
    lines later by the loop that re-formats every root handler, so all 4,357
    stored messages carried a redundant `"<IST ts> LEVEL [logger] "` prefix.
    `ts`, `level` and `logger` are already columns, and a per-record timestamp
    inside the message body would make E2's fingerprints unique-by-construction.
    The console keeps the prefix; the archive stores the message alone.
    """
    if stream is not None:
        logging.basicConfig(level=level, stream=stream)
    else:
        logging.basicConfig(level=level)
    root = logging.getLogger()
    root.setLevel(level)   # basicConfig is a no-op once root has any handler

    try:
        if not any(isinstance(h, SQLiteLogHandler) for h in root.handlers):
            archive = SQLiteLogHandler(level=logging.WARNING)
            archive.setFormatter(logging.Formatter("%(message)s"))
            root.addHandler(archive)
    except Exception as exc:   # telemetry must never block a process from booting
        logging.getLogger(__name__).warning(
            "[log_store] SQLite log handler unavailable (non-fatal): %s", exc
        )

    console_fmt = (
        _ISTFormatter(_CONSOLE_FORMAT) if ist_time else logging.Formatter(_CONSOLE_FORMAT)
    )
    for handler in root.handlers:
        if not isinstance(handler, (SQLiteLogHandler, console_archive.ConsoleArchiveHandler)):
            handler.setFormatter(console_fmt)

    # LOG-1: the console on the volume. Last, so its own formatter stands and a
    # re-run never puts the console format on it.
    if settings.CONSOLE_ARCHIVE_ENABLED:
        try:
            console_archive.attach(root)
        except Exception as exc:   # telemetry must never block a process from booting
            logging.getLogger(__name__).warning(
                "[log_store] console archive unavailable (non-fatal): %s", exc
            )
