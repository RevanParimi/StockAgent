"""
services/scheduler/python/catch_up.py
=====================================
SA-037: what to do with a scheduled job that fell due while no scheduler ran:
in a deploy, before another worker took over, or before a stopped scheduler
was built again.

The job list lives in memory, so a new scheduler plans from now and knows
nothing of such a job. `prepare` looks once, before the new scheduler starts:

    due in the gap, never started    run it, when it may be caught up and is not
                                     too late; otherwise say why not
    started, whatever became of it   nothing: it may have sent or traded
    not due in the gap               nothing

It runs no job itself. It gives the scheduler the missed time as the job's next
one, and the scheduler starts it as it starts any late run: through the same
wrapper, pool, alerts and outside witness.

A second brief or a second trading run is worse than a missed one, so every
doubt ends in "not run, told". Three things stand between a job and a second
run, each enough by itself where it applies:

1. `background_owner.gap()`: which jobs started, on record before each did
   anything. No sure record: no gap, nothing is caught up.
2. `background_owner.job_started()`: one due time starts once, asked again by
   the job's wrapper when the run begins.
3. A run by hand since the due time, which the record does not hold (`_by_hand`).
   One that is still going on cannot be seen.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from core.config import settings
from core.ops.background_owner import Gap
from core.portfolio.store import PortfolioStore, active_user_ids
from services.scheduler.python.job_runs import latest_fire_time

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
# The scheduler drops a run later than its grace; this is left for it to start.
MARGIN = timedelta(seconds=60)
# How far back a missed run is looked for: past the monthly jobs' interval.
LOOK_BACK = timedelta(days=40)

# The files a job leaves for each user, whoever ran it: portfolio/<user>/<folder>/<day>.json
_LEAVES = {"morning_brief": "briefs", "weekly_review": "weekly"}


@dataclass(frozen=True)
class Missed:
    """A job's last due time in the gap, at which it did not start."""
    job_id: str
    due: datetime
    run: bool               # run it now
    why: str = ""           # else: why not
    told: bool = True       # a job that may be caught up: the owner is told when it is not run


def _now() -> datetime:
    return datetime.now(timezone.utc)


def may_catch_up() -> set[str]:
    """The critical jobs (`ops.witness.checks`), and those that decide buys."""
    return {*settings.WITNESS_CHECKS, *settings.SCHEDULER_CATCH_UP_ALSO}


def _by_hand(job_id: str, due: datetime) -> str:
    """What shows that someone ran the job since it was due; "" for nothing.
    Raises when it cannot look."""
    from services.data.stores import log_store
    if log_store.job_ran_since(job_id, due):
        return "a run by hand since then is on record"
    day = due.astimezone(IST).date()
    if job_id in _LEAVES:
        users = active_user_ids() or [settings.PORTFOLIO_DEFAULT_USER_ID]
        if any(PortfolioStore(user_id=user).saved_on(_LEAVES[job_id], day) for user in users):
            return "one of that day is stored already, made by hand"
    if job_id == "discovery_weekly":
        from core.discovery import screen
        latest = screen.load_latest_screen()
        if latest is not None and latest.run_date == day.isoformat():
            return "a discovery run by hand of that day is stored"
    return ""


def _judge(job: Any, gap: Gap, now: datetime) -> Missed | None:
    due = latest_fire_time(job.trigger, now, min(now - gap.since, LOOK_BACK))
    if due is None or due <= gap.since:
        return None
    started = gap.started.get(job.id)
    if started is not None and started >= due:
        return None
    if job.id not in may_catch_up():
        return Missed(job.id, due, run=False, why="it is not a job that is caught up", told=False)
    try:
        why = _by_hand(job.id, due)
    except Exception as exc:
        logger.warning("[catch_up] %s: a run by hand cannot be ruled out: %s", job.id, exc)
        why = "whether it was run by hand since could not be checked"
    grace = timedelta(seconds=job.misfire_grace_time or 0)
    if not why and now - due > grace - MARGIN:
        why = f"it is too late: it may start up to {_length(grace)} after its time"
    if not why and due.astimezone(IST).date() != now.astimezone(IST).date():
        why = "its day is over, and it works on the day it runs"
    return Missed(job.id, due, run=not why, why=why)


def _length(grace: timedelta) -> str:
    minutes = int(grace.total_seconds() // 60)
    return f"{minutes // 60} h" if minutes >= 60 and minutes % 60 == 0 else f"{minutes} min"


def plan(jobs: list, gap: Gap, now: datetime) -> list[Missed]:
    """Every job that fell due in the gap and did not start. Changes nothing."""
    return [missed for job in jobs if (missed := _judge(job, gap, now)) is not None]


def prepare(scheduler: Any, gap: Gap) -> list[Missed]:
    """Give a scheduler that has not started yet each job's next time: the
    missed one for a job to run now, else the next after this moment. All of
    them, so that a job that falls due while the scheduler starts is not lost."""
    now = _now()
    jobs = scheduler.get_jobs()
    missed = plan(jobs, gap, now)
    at_once = {m.job_id: m.due for m in missed if m.run}
    times = {job.id: at_once.get(job.id) or job.trigger.get_next_fire_time(None, now) for job in jobs}
    for job in jobs:
        job.modify(next_run_time=times[job.id])
    return missed


def tell(missed: list[Missed], gap: Gap) -> None:
    """After the scheduler started: a log line for each missed job, and one
    message to the owner for those not run and those a stop had cut."""
    for m in missed:
        if m.run:
            logger.info("[catch_up] %s was due at %s and did not start; it runs now", m.job_id, m.due)
        else:
            logger.warning("[catch_up] %s was due at %s and is not run: %s", m.job_id, m.due, m.why)
    not_run = [{"job": m.job_id, "due": m.due.isoformat(), "why": m.why}
               for m in missed if m.told and not m.run]
    cut = {job: at.isoformat() for job, at in gap.cut.items() if job in may_catch_up()}
    if not_run or cut:
        from core.delivery.ops_alerts import alert_jobs_not_run
        alert_jobs_not_run(not_run, cut)


__all__ = ["Missed", "may_catch_up", "plan", "prepare", "tell"]
