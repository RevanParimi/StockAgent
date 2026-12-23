"""
core/ops/readiness.py
=====================
SA-029: can this worker serve, and does the background work go on? Answered by
GET /ready (services/api/server.py); `GET /health` says only that the process
answers.

    503 starting            the storage has not been looked at yet
    503 stopping            this worker was asked to stop
    503 storage_unusable    `data/` cannot be written and read back, or
                            production runs without its volume
    200 ready

`background` tells of the scheduled jobs in one word (core/ops/background_owner.py)
and never changes the code: a platform that restarts what is not ready would cut
a running job.

The disk is never touched by a request. A thread looks, one at a time and at
most every EVERY_SECONDS, so a disk that hangs holds up one thread and not the
app. The request that started the look waits for it, at most WAIT_SECONDS; the
others get the last answer at once. A look that has not come back after
HUNG_SECONDS means the storage is unusable.
"""
from __future__ import annotations

import asyncio
import logging
import os
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from core.ops import background_owner

logger = logging.getLogger(__name__)

DATA = Path("data")
EVERY_SECONDS = 10.0
WAIT_SECONDS = 2.0
HUNG_SECONDS = 60.0

READY, STARTING, STOPPING, UNUSABLE = "ready", "starting", "stopping", "storage_unusable"


def storage_fault(needs_volume: bool) -> str | None:
    """What is wrong with `data/`, or None. Writes a small unnamed file there,
    reads it back and leaves nothing."""
    if needs_volume and not os.path.ismount(DATA.resolve()):
        return "production runs without its volume"
    word = os.urandom(16)
    try:
        with tempfile.TemporaryFile(dir=DATA) as probe:
            probe.write(word)
            probe.flush()
            os.fsync(probe.fileno())
            probe.seek(0)
            if probe.read() != word:
                return "what was written did not come back"
    except OSError as exc:
        return f"it cannot be written ({type(exc).__name__}, errno {exc.errno})"
    return None


class Readiness:
    """One worker's answer to GET /ready.

        stopping()      was this worker asked to stop?
        needs_volume()  must `data/` be a mounted volume (production)?
    """

    def __init__(self, *, stopping: Callable[[], bool], needs_volume: Callable[[], bool],
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._stopping, self._needs_volume, self._clock = stopping, needs_volume, clock
        self._lock = threading.Lock()           # the fields below; never held during a look
        self._looking_since: float | None = None
        self._looked_at: float | None = None
        self._fault: str | None = None
        self._record: dict | None = None

    def look_if_due(self) -> bool:
        """Start a look when none runs and the last is old enough. True when
        this call started one."""
        now = self._clock()
        with self._lock:
            if self._looking_since is not None or (
                    self._looked_at is not None and now - self._looked_at < EVERY_SECONDS):
                return False
            threading.Thread(target=self._look, name="readiness", daemon=True).start()
            self._looking_since = now
            return True

    def _look(self) -> None:
        try:
            fault = storage_fault(self._needs_volume())
            record = background_owner.read_record()
        except Exception as exc:
            fault, record = f"the look failed ({type(exc).__name__})", None
        with self._lock:
            before, self._fault, self._record = self._fault, fault, record
            self._looking_since, self._looked_at = None, self._clock()
        if fault and not before:
            logger.error("[ready] the storage in data/ is unusable: %s", fault)
        elif before and not fault:
            logger.warning("[ready] the storage in data/ can be used again")

    def looking(self) -> bool:
        with self._lock:
            return self._looking_since is not None

    def answer(self) -> tuple[int, dict]:
        """(HTTP code, body) from what is known now. Words only: no path, no
        process, no machine, no stock."""
        with self._lock:
            hung = (self._looking_since is not None
                    and self._clock() - self._looking_since > HUNG_SECONDS)
            looked, fault, record = self._looked_at is not None, self._fault, self._record
        if self._stopping():
            status = STOPPING
        elif hung or fault:
            status = UNUSABLE
        else:
            status = READY if looked else STARTING
        background = background_owner.state_of(record, datetime.now(timezone.utc),
                                               young=background_owner.booting())
        return (200 if status == READY else 503), {"status": status, "background": background}

    async def ask(self) -> tuple[int, dict]:
        """The answer, after a look when one is due."""
        if self.look_if_due():
            until = self._clock() + WAIT_SECONDS
            while self.looking() and self._clock() < until:
                await asyncio.sleep(0.02)
        return self.answer()


__all__ = ["DATA", "EVERY_SECONDS", "HUNG_SECONDS", "Readiness", "WAIT_SECONDS", "storage_fault"]
