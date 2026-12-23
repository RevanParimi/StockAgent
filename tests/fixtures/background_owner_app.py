"""A small web app whose workers share one piece of background work, the way
services/api/server.py's do (the process tests of SA-029 and SA-037).

Run under real `uvicorn --workers 2`. The background work is a real APScheduler
that is due every second and writes one line per due time to a file:
`<due time> <pid>`. Two owners at once, or one due time run twice, show there.

With SA037_REVIEW_SECONDS set (a cron field, "*/6") there is a second job, named
as the daily review and wired as the product's: through run_recorded, on a
scheduler that catch_up.prepare readies. It works for SA037_REVIEW_WORK seconds
and leaves three kinds of line in reviews.txt: `due <due time> <pid>` when the
scheduler hands it over, `start <time> <pid>` and `end <time> <pid>`.

    GET /who    {"pid": ..., "owner": true|false}
    GET /hold   a standby worker answers after HOLD_SECONDS, the owner at once
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from apscheduler.events import EVENT_JOB_SUBMITTED
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from core.ops import background_owner
from core.ops.background_owner import BackgroundOwner, bind_lock

TICKS, REVIEWS = Path("ticks.txt"), Path("reviews.txt")
REVIEW, REVIEW_SECONDS = "rl_daily_review", os.environ.get("SA037_REVIEW_SECONDS", "")
REVIEW_GRACE = 300
if REVIEW_SECONDS:          # now, not at the takeover: loading them takes seconds
    from services.scheduler.python import catch_up, job_runs
HOLD_SECONDS = 3.0

_held = None                # the lock's socket, kept as long as the process lives
_scheduler: BackgroundScheduler | None = None


def _acquire() -> bool:
    global _held
    _held = bind_lock(int(os.environ["SINGLETON_LOCK_PORT"]))
    return _held is not None


def _write_due(event) -> None:
    path, word = (REVIEWS, "due ") if event.job_id == REVIEW else (TICKS, "")
    lines = "".join(f"{word}{due.isoformat()} {os.getpid()}\n" for due in event.scheduled_run_times)
    with path.open("a", encoding="utf-8") as out:
        out.write(lines)


def _review() -> dict:
    def say(word: str) -> None:
        with REVIEWS.open("a", encoding="utf-8") as out:
            out.write(f"{word} {datetime.now(timezone.utc).isoformat()} {os.getpid()}\n")
    say("start")
    time.sleep(float(os.environ["SA037_REVIEW_WORK"]))
    say("end")
    return {"status": "ok"}


def _add_review() -> None:
    job_runs.BEFORE_RUN_HOOKS.clear()       # no witness, no watchdog: only the runs
    job_runs.AFTER_RUN_HOOKS.clear()
    trigger = CronTrigger(second=REVIEW_SECONDS, timezone="Asia/Kolkata")
    _scheduler.add_job(job_runs.RecordedJob(REVIEW, _review, trigger, REVIEW_GRACE), trigger, id=REVIEW,
                       misfire_grace_time=REVIEW_GRACE, coalesce=True)
    if (gap := background_owner.gap()) is not None:
        catch_up.prepare(_scheduler, gap)


def _start_work(self_heal: bool) -> None:
    global _scheduler
    _scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    _scheduler.add_listener(_write_due, EVENT_JOB_SUBMITTED)
    _scheduler.add_job(lambda: None, CronTrigger(second="*", timezone="Asia/Kolkata"), id="tick")
    if REVIEW_SECONDS:
        _add_review()
    _scheduler.start()


def _stop_work() -> None:
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)


owner = BackgroundOwner(
    acquire=_acquire, start_work=_start_work, stop_work=_stop_work,
    scheduler_state=lambda: "running" if _scheduler and _scheduler.running else "stopped",
    restart_scheduler=lambda: _start_work(False),
    check_seconds=float(os.environ["SA029_CHECK_SECONDS"]))


async def _answer(send, status: int, body: dict) -> None:
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"connection", b"close")]})
    await send({"type": "http.response.body", "body": json.dumps(body).encode()})


async def app(scope, receive, send) -> None:
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                owner.start()
                await send({"type": "lifespan.startup.complete"})
            else:
                owner.stop()
                await send({"type": "lifespan.shutdown.complete"})
                return
    if scope["path"] == "/hold" and not owner.is_owner:
        await asyncio.sleep(HOLD_SECONDS)
    await _answer(send, 200, {"pid": os.getpid(), "owner": owner.is_owner})
