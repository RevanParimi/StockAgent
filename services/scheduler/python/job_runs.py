"""
services/scheduler/python/job_runs.py
=====================================
The one wrapper every scheduled job runs through (SA-036).

The scheduler registers each job as `RecordedJob(job_id, func, trigger,
grace)`. A run then:

1. notes when it started and the cron time it was due (`scheduled_for`);
2. calls the job, which returns its outcome (`outcome(...)` below): status,
   expected and produced counts, a short note and its own detail;
3. records the run with `record_job_run` (the telemetry.db history row and
   the last-run view GET /scheduler/status serves);
4. calls the after-run hooks: SA-042's outside witness (core/ops/witness.py)
   pings the run's result, and SA-034 queues the watchdog's checks for that
   job (core/ops/watchdog/after_job.py).

Before step 2 the before-run hooks get the job id: the witness queues its
start ping there. From before the hooks until the run is recorded, the
background owner's record names the job (SA-029), so that a run cut by the
death of its process is known.

A job that raises is recorded `failed` with its error class and the
exception is raised again, so the scheduler's EVENT_JOB_ERROR listener still
pages (AUD-084 rider). Recording and the hooks never raise: a failed write
must not break the job it describes, and no hook may wait on the network
(both hooks only queue).

JOB_IDS is the inventory: every job id the scheduler can register, whatever
its switches. tests/unit/test_job_runs_sa036.py fails when a registered job
is missing from it or is not wrapped.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from core.ops import background_owner, witness
from core.ops.watchdog import after_job
from services.data.stores.job_outcomes import (
    FAILED,
    OK,
    PARTIAL,
    SKIPPED_BY_GATE,
    STATUSES,
    record_job_run,
)

logger = logging.getLogger(__name__)

JOB_IDS: tuple[str, ...] = (
    "rl_daily_review",
    "rl_monthly_forecast",
    "rl_calendar_update",
    "macro_market_news",
    "macro_daily_news",
    "ledger_cleanup_weekly",
    "scorecard_monthly",
    "event_ingest_weekly",
    "research_loop_weekly",
    "preopen_shock_check",
    "company_events_am",
    "company_events_pm",
    "bhavcopy_daily_sync",
    "discovery_weekly",
    "morning_brief",
    "weekly_review",
    "data_backup_nightly",
    "atlas_universe_recompute",
    "atlas_cost_rollup",
    "atlas_retention",
    "audit_nightly",
    "ipo_refresh_am",
    "ipo_refresh_pm",
    "ipo_deep_dive",
    "ops_watchdog",
    "watch_report",
    "provider_budget_read",
    "guest_book_daily",
)

# Called with the job id before the job runs (SA-042's start ping).
BEFORE_RUN_HOOKS: list[Callable[[str], None]] = [witness.job_started]
# Called with the run's record (job_id, status, counts, times, deploy) after
# it is written: SA-042's result ping, and SA-034's checks for that job.
AFTER_RUN_HOOKS: list[Callable[[dict], None]] = [witness.job_finished,
                                                 after_job.job_finished]


def outcome(status: str, *, expected: dict | None = None, produced: dict | None = None,
            error_type: str | None = None, note: str | None = None,
            detail: dict | None = None, **fields: Any) -> dict:
    """What a job returns: its status, counts, error class, a short note and
    its own fields (`detail`, then keyword fields; the view keeps them, the
    history does not). A job whose own record has fields named like the
    contract's (the daily review's legacy produced/expected) passes it as
    `detail`."""
    return {"status": status, "expected": expected, "produced": produced,
            "error_type": error_type, "note": note, "detail": {**(detail or {}), **fields}}


def failed(exc: BaseException, **detail: Any) -> dict:
    """The outcome of a job that caught its own exception."""
    return outcome(FAILED, error_type=type(exc).__name__, note=str(exc), **detail)


def skipped(reason: str, **detail: Any) -> dict:
    """The outcome of a job its switch, calendar or empty list stopped."""
    return outcome(SKIPPED_BY_GATE, note=reason, **detail)


def by_count(expected: int, produced: int) -> str:
    """ok when everything due was produced, failed when nothing was, partial
    in between. Nothing due is ok: the caller decides whether an empty list
    is a gate."""
    if produced >= expected:
        return OK
    return FAILED if produced <= 0 else PARTIAL


def latest_fire_time(trigger: Any, now: datetime, lookback: timedelta) -> datetime | None:
    """The trigger's last fire time at or before `now`, no further back than
    `lookback` (the job's misfire grace): the run a late start belongs to.
    None for a run no fire time explains (a manual run). Never raises."""
    try:
        t = trigger.get_next_fire_time(None, now - lookback)
        last = None
        for _ in range(10_000):
            if t is None or t > now:
                break
            last = t
            t = trigger.get_next_fire_time(t, t + timedelta(microseconds=1))
        return last
    except Exception as exc:
        logger.warning("[job_runs] scheduled time unknown (non-fatal): %s", exc)
        return None


def _normalise(job_id: str, result: object) -> dict:
    """The job's returned outcome, or what its return value proves."""
    if result is None:
        return outcome(OK, note="the job returned no outcome")
    if not isinstance(result, dict) or result.get("status") not in STATUSES:
        return outcome(FAILED, error_type="InvalidOutcome",
                       note=f"{job_id} returned {str(result)[:200]}")
    detail = result.get("detail")
    return {**outcome(result["status"]), **{k: result.get(k) for k in
            ("expected", "produced", "error_type", "note")},
            "detail": detail if isinstance(detail, dict) else {}}


def _start(job_id: str) -> None:
    for hook in list(BEFORE_RUN_HOOKS):
        try:
            hook(job_id)
        except Exception as exc:
            logger.warning("[job_runs] before-run hook %r failed for %s (non-fatal): %s",
                           getattr(hook, "__name__", hook), job_id, exc)


def _finish(job_id: str, started_at: str, scheduled_for: str | None, result: dict) -> None:
    try:
        record = record_job_run(
            job_id, status=result["status"], started_at=started_at,
            scheduled_for=scheduled_for, expected=result.get("expected"),
            produced=result.get("produced"), error_type=result.get("error_type"),
            note=result.get("note"), detail=result.get("detail"))
    except Exception as exc:          # record_job_run never raises; defence in depth
        logger.warning("[job_runs] %s not recorded (non-fatal): %s", job_id, exc)
        return
    for hook in list(AFTER_RUN_HOOKS):
        try:
            hook(record)
        except Exception as exc:
            logger.warning("[job_runs] after-run hook %r failed for %s (non-fatal): %s",
                           getattr(hook, "__name__", hook), job_id, exc)


def run_recorded(job_id: str, func: Callable, *args: Any, trigger: Any = None,
                 grace_seconds: int | None = None, **kwargs: Any) -> Any:
    """Run one job and record its outcome. Returns what the job returned;
    raises what the job raised, after recording it as failed. A run whose due
    time has started before, or that comes while the app stops, is refused: no
    hook, no row, None (SA-037, core/ops/background_owner.py)."""
    now = datetime.now(timezone.utc)
    started_at = now.isoformat()
    scheduled_for = None
    if trigger is not None:
        due = latest_fire_time(trigger, now, timedelta(seconds=(grace_seconds or 0) + 60))
        scheduled_for = due.isoformat() if due is not None else None
    if not background_owner.job_started(job_id, started_at, scheduled_for):
        return None
    try:
        _start(job_id)
        try:
            result = func(*args, **kwargs)
        except Exception as exc:
            _finish(job_id, started_at, scheduled_for, failed(exc))
            raise
        try:
            normalised = _normalise(job_id, result)
        except Exception as exc:
            normalised = outcome(FAILED, error_type="InvalidOutcome", note=str(exc))
        _finish(job_id, started_at, scheduled_for, normalised)
        return result
    finally:
        background_owner.job_ended(job_id)


class RecordedJob:
    """The callable the scheduler runs for one job id."""

    def __init__(self, job_id: str, func: Callable, trigger: Any = None,
                 grace_seconds: int | None = None) -> None:
        self.job_id = job_id
        self.func = func
        self.trigger = trigger
        self.grace_seconds = grace_seconds
        self.__name__ = f"recorded_{job_id}"
        self.__qualname__ = self.__name__

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return run_recorded(self.job_id, self.func, *args, trigger=self.trigger,
                            grace_seconds=self.grace_seconds, **kwargs)

    def __repr__(self) -> str:
        return f"RecordedJob({self.job_id!r}, {getattr(self.func, '__name__', self.func)!r})"


__all__ = ["AFTER_RUN_HOOKS", "BEFORE_RUN_HOOKS", "FAILED", "JOB_IDS", "OK", "PARTIAL",
           "RecordedJob", "SKIPPED_BY_GATE", "by_count", "failed", "latest_fire_time",
           "outcome", "run_recorded", "skipped"]
