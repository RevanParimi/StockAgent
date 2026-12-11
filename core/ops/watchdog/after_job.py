"""The watchdog's checks, run as soon as a job has finished (SA-034, step B).

At 06:30 a fault of the 17:45 IPO refresh is twelve hours old, and an open
issue's bids may have closed. So config.yaml `watchdog.degradation.after_job`
names, per job, the entries of config/milestones.yaml that are also evaluated
when it ends. Only what is new is told, and it shares the morning run's record,
so the morning does not tell it again (runner.run_after_job).

The job wrapper (services/scheduler/python/job_runs.py) calls `job_finished`
after every run. It only queues the job's id: one daemon thread runs the
checks and sends the notice, so a job never waits for either. A run lost to a
restart is not retried; the 06:30 run evaluates everything.

ROLLBACK: watchdog.degradation.after_job_enabled: false.
"""
from __future__ import annotations

import logging
import queue
import threading
import time

logger = logging.getLogger(__name__)

QUEUE_LIMIT = 32          # jobs waiting for their checks; past it one is dropped

_queue: "queue.Queue[str]" = queue.Queue(maxsize=QUEUE_LIMIT)
_worker: threading.Thread | None = None
_worker_lock = threading.Lock()


def _enabled() -> bool:
    from backend.shared.config.settings.loader import cfg
    return (bool(cfg("watchdog.enabled", fallback=True))
            and bool(cfg("watchdog.degradation.after_job_enabled", fallback=True)))


def checks_for(job_id: str) -> list[str]:
    """The registry entries evaluated after this job; [] while switched off."""
    if not _enabled():
        return []
    from backend.shared.config.settings.loader import cfg
    mapping = cfg("watchdog.degradation.after_job", fallback={}) or {}
    return [str(entry_id) for entry_id in mapping.get(job_id) or []]


def job_finished(record: dict) -> None:
    """After-run hook: queue the job's checks. Never raises, never blocks."""
    try:
        job_id = str(record.get("job_id"))
        if not checks_for(job_id):
            return
        try:
            _queue.put_nowait(job_id)
        except queue.Full:
            logger.warning("[watchdog] %d jobs waiting; the checks after %s are left "
                           "to the morning run", QUEUE_LIMIT, job_id)
            return
        _ensure_worker()
    except Exception as exc:          # swallow-ok: logged; a check never breaks a job
        logger.error("[watchdog] checks after a job not queued: %s", exc, exc_info=True)


def _ensure_worker() -> None:
    global _worker
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_drain, name="watchdog-after-job", daemon=True)
            _worker.start()


def _drain() -> None:
    while True:
        job_id = _queue.get()
        try:
            from core.ops.watchdog import runner
            runner.run_after_job(job_id)
        except Exception as exc:      # swallow-ok: logged; the next job's checks still run
            logger.error("[watchdog] checks after %s failed: %s", job_id, exc, exc_info=True)
        finally:
            _queue.task_done()


def wait_idle(timeout: float) -> bool:
    """True once every queued job's checks have finished, False after
    `timeout` seconds."""
    until = time.monotonic() + timeout
    with _queue.all_tasks_done:
        while _queue.unfinished_tasks:
            left = until - time.monotonic()
            if left <= 0:
                return False
            _queue.all_tasks_done.wait(left)
    return True
