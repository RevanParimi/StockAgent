"""A small web app whose workers share one piece of background work, the way
services/api/server.py's do (SA-029's process test).

Run under real `uvicorn --workers 2`. The background work is a real APScheduler
that is due every second and writes one line per due time to a file:
`<due time> <pid>`. Two owners at once, or one due time run twice, show there.

    GET /who    {"pid": ..., "owner": true|false}
    GET /hold   a standby worker answers after HOLD_SECONDS, the owner at once
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from apscheduler.events import EVENT_JOB_SUBMITTED
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from core.ops.background_owner import BackgroundOwner, bind_lock

TICKS = Path("ticks.txt")
HOLD_SECONDS = 3.0

_held = None                # the lock's socket, kept as long as the process lives
_scheduler: BackgroundScheduler | None = None


def _acquire() -> bool:
    global _held
    _held = bind_lock(int(os.environ["SINGLETON_LOCK_PORT"]))
    return _held is not None


def _write_due(event) -> None:
    lines = "".join(f"{due.isoformat()} {os.getpid()}\n" for due in event.scheduled_run_times)
    with TICKS.open("a", encoding="utf-8") as out:
        out.write(lines)


def _start_work(self_heal: bool) -> None:
    global _scheduler
    _scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    _scheduler.add_listener(_write_due, EVENT_JOB_SUBMITTED)
    _scheduler.add_job(lambda: None, CronTrigger(second="*", timezone="Asia/Kolkata"), id="tick")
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
