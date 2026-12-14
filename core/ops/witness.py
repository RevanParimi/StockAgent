"""
core/ops/witness.py
===================
The outside witness for missed jobs (SA-042).

Nothing inside the container can report that the container, its scheduler
or its alert path is gone. So each critical job checks in with a service
outside it, Healthchecks.io (owner decision D1), which messages the owner on
Telegram (D2) when a check-in is missing or says the run failed.

The job wrapper (services/scheduler/python/job_runs.py) calls `job_started`
before a run and `job_finished` with the run's record after it. For a job
named in config.yaml `ops.witness.checks`, each queues one ping:

    start     <ping_url>/<HC_PING_KEY>/<slug>/start   body "start"
    success   <ping_url>/<HC_PING_KEY>/<slug>         body "ok" or "skipped:gate"
    fail      <ping_url>/<HC_PING_KEY>/<slug>/fail    body "partial:ladders 0/5",
                                                      "failed:TimeoutError"

The body is the status word alone, at most 100 characters, built only from
the run's status, its error's class name and its counts, whose unit names are
code constants. Never the job's note, a ticker, user data or a secret.

One daemon thread sends the pings, oldest first, so a fast job's success
never overtakes its start (Healthchecks.io would then wait for a success that
already came, and page). A ping is one try with a 3 s timeout; a failure is
logged by its class and HTTP status, never by its URL (which holds the key),
and dropped, never retried. Queuing never blocks: while the service is
unreachable the queue fills, and a new ping is dropped. A slow or dead
witness therefore never delays or fails a job.

With HC_PING_KEY unset (tests, local runs, and production until the owner
sets it) the witness is off: nothing is queued, no thread starts and no
connection is attempted.

Runs that send no ping: a job not named in `checks`, and a manual rerun of
the daily review (review_runs records the run itself, outside the wrapper).
A late run of a missed job, APScheduler's misfire grace or SA-037's catch-up,
goes through the wrapper like any run: its late start and result bring the
check UP again after Healthchecks.io has said it is DOWN, so the owner reads
two messages for one late run, the miss and its recovery.
"""
from __future__ import annotations

import logging
import queue
import re
import threading
import time
from typing import Any, Callable

logger = logging.getLogger(__name__)

START, SUCCESS, FAIL = "start", "success", "fail"
WORD_LIMIT = 100                  # characters in a ping's status word (SA-042 card)
QUEUE_LIMIT = 64                  # pings waiting to be sent; past it a new one is dropped

# Healthchecks.io's slug alphabet; the ping key is a URL-safe random string.
_SLUG = re.compile(r"[a-z0-9_-]{1,100}")
_KEY = re.compile(r"[A-Za-z0-9_-]{1,100}")
# What a status word may carry from the record: a count's unit (a code
# constant such as "ladders") and an exception's class name.
_UNIT = re.compile(r"[a-z][a-z0-9_]{0,31}")
_ERROR = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,59}")

_queue: "queue.Queue[tuple[str, str, str]]" = queue.Queue(maxsize=QUEUE_LIMIT)
_worker: threading.Thread | None = None
_worker_lock = threading.Lock()
_warned: set[str] = set()


def _settings() -> Any:
    from core.config import settings
    return settings


def ping_key() -> str:
    """The ping key, or "" when the witness is off (unset or malformed)."""
    key = str(getattr(_settings(), "HC_PING_KEY", "") or "").strip()
    if key and not _KEY.fullmatch(key):
        _warn_once("key", "[witness] HC_PING_KEY is not a ping key; the witness is off")
        return ""
    return key


def slug_for(job_id: str) -> str | None:
    """The Healthchecks.io check this job pings, or None when it pings none."""
    checks = getattr(_settings(), "WITNESS_CHECKS", None)
    slug = checks.get(job_id) if isinstance(checks, dict) else None
    if slug is None:
        return None
    if not (isinstance(slug, str) and _SLUG.fullmatch(slug)):
        _warn_once(f"slug:{job_id}",
                   "[witness] ops.witness.checks: %s has no valid slug; it pings nothing", job_id)
        return None
    return slug


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _shortfall(expected: object, produced: object) -> str:
    """'ladders 0/5' for each counted unit that fell short; '' when none did
    or the counts are not plain counts of code-named units."""
    if not isinstance(expected, dict):
        return ""
    got_by_unit = produced if isinstance(produced, dict) else {}
    parts = []
    for unit in sorted(k for k in expected if isinstance(k, str)):
        due, got = expected[unit], got_by_unit.get(unit, 0)
        if _UNIT.fullmatch(unit) and _is_count(due) and _is_count(got) and got < due:
            parts.append(f"{unit} {got}/{due}")
    return ", ".join(parts)


def status_word(record: dict) -> tuple[str, str]:
    """The ping a finished run sends: (SUCCESS or FAIL, its status word).

    ok sends success "ok"; skipped_by_gate sends success "skipped:gate", so a
    job its switch or calendar stopped does not page; partial and failed send
    fail with their reason. Anything else is a fail: a run that cannot say
    what it did is not a success."""
    status = record.get("status") if isinstance(record, dict) else None
    if status == "ok":
        return SUCCESS, "ok"
    if status == "skipped_by_gate":
        return SUCCESS, "skipped:gate"
    shortfall = _shortfall(record.get("expected"), record.get("produced")) \
        if isinstance(record, dict) else ""
    if status == "partial":
        return FAIL, (f"partial:{shortfall}" if shortfall else "partial")[:WORD_LIMIT]
    error = record.get("error_type") if isinstance(record, dict) else None
    reason = error if isinstance(error, str) and _ERROR.fullmatch(error) else shortfall
    return FAIL, (f"failed:{reason}" if reason else "failed")[:WORD_LIMIT]


def job_started(job_id: str) -> None:
    """Before-run hook: queue the start ping. Never raises, never blocks."""
    try:
        _queue_ping(job_id, START, "start")
    except Exception as exc:          # swallow-ok: logged; the witness never breaks a job
        logger.warning("[witness] start ping for %s not queued: %s", job_id, type(exc).__name__)


def job_finished(record: dict) -> None:
    """After-run hook: queue the success or fail ping for the run's record.
    Never raises, never blocks."""
    try:
        kind, word = status_word(record)
        _queue_ping(str(record.get("job_id")), kind, word)
    except Exception as exc:          # swallow-ok: logged; the witness never breaks a job
        logger.warning("[witness] result ping not queued: %s", type(exc).__name__)


def status_not_red(verdict: str) -> None:
    """SA-041: ping the status check (`ops.witness.status_green`) with the
    verdict. The caller calls it only when the verdict is not RED; silence is
    what makes Healthchecks.io speak. Never raises, never blocks."""
    try:
        slug = str(getattr(_settings(), "WITNESS_STATUS_GREEN", "") or "")
        if not slug or not ping_key():
            return
        if not _SLUG.fullmatch(slug):
            _warn_once("slug:status_green",
                       "[witness] ops.witness.status_green is not a valid slug; it pings nothing")
            return
        _enqueue(slug, SUCCESS, verdict)
    except Exception as exc:          # swallow-ok: logged; the witness never breaks a job
        logger.warning("[witness] status ping not queued: %s", type(exc).__name__)


def _queue_ping(job_id: str, kind: str, word: str) -> None:
    if not ping_key():
        return                        # the witness is off: no queue, no thread, no network
    slug = slug_for(job_id)
    if slug is not None:
        _enqueue(slug, kind, word)


def _enqueue(slug: str, kind: str, word: str) -> None:
    try:
        _queue.put_nowait((slug, kind, word[:WORD_LIMIT]))
    except queue.Full:
        logger.warning("[witness] %d pings waiting; the %s ping for %s is dropped",
                       QUEUE_LIMIT, kind, slug)
        return
    _ensure_worker()


def _ensure_worker() -> None:
    global _worker
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_drain, name="witness-ping", daemon=True)
            _worker.start()


def _drain() -> None:
    while True:
        slug, kind, word = _queue.get()
        try:
            _send(slug, kind, word)
        except Exception as exc:      # swallow-ok: logged; one try, never retried
            logger.warning("[witness] %s ping for %s failed: %s", kind, slug, type(exc).__name__)
        finally:
            _queue.task_done()


def _send(slug: str, kind: str, word: str) -> None:
    key = ping_key()
    if not key:
        return                        # switched off after the ping was queued
    s = _settings()
    base = str(getattr(s, "WITNESS_PING_URL", "") or "https://hc-ping.com").rstrip("/")
    url = f"{base}/{key}/{slug}" + ("" if kind == SUCCESS else f"/{kind}")
    timeout = float(getattr(s, "WITNESS_TIMEOUT_SECONDS", 3) or 3)
    code = _transport(url, word.encode("utf-8"), timeout)
    if not 200 <= int(code) < 300:
        logger.warning("[witness] %s ping for %s answered HTTP %s", kind, slug, code)


def _post(url: str, body: bytes, timeout: float) -> int:
    """One POST of the status word; returns the HTTP status."""
    import requests
    return requests.post(url, data=body, timeout=timeout,
                         headers={"Content-Type": "text/plain; charset=utf-8"}).status_code


# What sends a ping: (url, body, timeout) -> HTTP status. Tests replace it.
_transport: Callable[[str, bytes, float], int] = _post


def flush(timeout: float = 5.0) -> bool:
    """Wait until every queued ping has been tried; False when `timeout`
    seconds pass first. For tests and an orderly shutdown."""
    deadline = time.monotonic() + timeout
    with _queue.all_tasks_done:
        while _queue.unfinished_tasks:
            left = deadline - time.monotonic()
            if left <= 0:
                return False
            _queue.all_tasks_done.wait(left)
    return True


def _warn_once(tag: str, message: str, *args: Any) -> None:
    if tag not in _warned:
        _warned.add(tag)
        logger.warning(message, *args)


__all__ = ["FAIL", "QUEUE_LIMIT", "START", "SUCCESS", "WORD_LIMIT", "flush", "job_finished",
           "job_started", "ping_key", "slug_for", "status_not_red", "status_word"]
