"""SA-029, GET /ready's answer (core/ops/readiness.py).

Invariants, from the card and the design:

- 200 only when `data/` was written and read back a moment ago, by a worker that
  was not asked to stop; in production `data/` must also be the volume;
- a disk that hangs holds up one thread, and no request for longer than the
  short wait; after a minute the storage is unusable;
- the state of the scheduled jobs is told and never changes the code;
- words only, and nothing is left on the disk.
"""
from __future__ import annotations

import asyncio
import errno
import json
import logging
import os
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core.ops import background_owner, readiness
from core.ops.readiness import Readiness

STATUS = {"ready", "starting", "stopping", "storage_unusable"}
BACKGROUND = {"running", "starting", "failed", "stale", "off"}


class Asked:
    """A worker's /ready with a clock the test moves."""

    def __init__(self, *, stopping: bool = False, needs_volume: bool = False) -> None:
        self.now, self.is_stopping, self.volume = 0.0, stopping, needs_volume
        self.ready = Readiness(stopping=lambda: self.is_stopping,
                               needs_volume=lambda: self.volume, clock=lambda: self.now)

    def looks(self) -> bool:
        """A look when one is due, to its end (its log line comes last)."""
        started = self.ready.look_if_due()
        for thread in threading.enumerate():
            if thread.name == "readiness":
                thread.join(5)
        assert not self.ready.looking()
        return started

    def says(self) -> tuple[int, str]:
        code, body = self.ready.answer()
        return code, body["status"]


def _until(check) -> None:
    deadline = time.monotonic() + 5
    while not check():
        assert time.monotonic() < deadline, "not within 5 s"
        time.sleep(0.005)


def _record(**changes) -> None:
    now = datetime.now(timezone.utc)
    background_owner.RECORD_PATH.parent.mkdir(parents=True, exist_ok=True)
    background_owner.RECORD_PATH.write_text(json.dumps({
        "pid": 4711, "host": "box-9f2", "deploy": "dep-77", "beat_at": now.isoformat(),
        "scheduler": "running", "jobs": {"rl_daily_review": now.isoformat()}, "losses": [],
        "stopped_at": None, **changes}), encoding="utf-8")


@pytest.fixture(autouse=True)
def _data(monkeypatch):
    Path("data").mkdir(exist_ok=True)
    monkeypatch.setattr(background_owner, "booting", lambda: False)


# ---------------------------------------------------------------------------
# The storage
# ---------------------------------------------------------------------------

def test_storage_that_works_has_no_fault_and_keeps_no_file():
    before = sorted(Path("data").rglob("*"))
    assert readiness.storage_fault(needs_volume=False) is None
    assert sorted(Path("data").rglob("*")) == before


def test_production_must_have_the_volume(monkeypatch):
    asked = []
    monkeypatch.setattr(os.path, "ismount", lambda path: asked.append(str(path)) or False)
    assert "volume" in readiness.storage_fault(needs_volume=True)
    assert asked == [str(Path("data").resolve())]
    assert readiness.storage_fault(needs_volume=False) is None
    monkeypatch.setattr(os.path, "ismount", lambda path: True)
    assert readiness.storage_fault(needs_volume=True) is None


@pytest.mark.parametrize("code", [errno.EROFS, errno.ENOSPC, errno.EIO])
def test_a_disk_that_refuses_a_write_is_a_fault(monkeypatch, code):
    def refuses(**_kw):
        raise OSError(code, "refused", "/app/data/tmpx")
    monkeypatch.setattr(tempfile, "TemporaryFile", refuses)
    fault = readiness.storage_fault(needs_volume=False)
    assert str(code) in fault and "/app" not in fault


def test_a_folder_that_is_not_there_is_a_fault(monkeypatch, tmp_path):
    monkeypatch.setattr(readiness, "DATA", tmp_path / "gone")
    assert readiness.storage_fault(needs_volume=False)


def test_a_disk_that_gives_back_something_else_is_a_fault(monkeypatch):
    real = tempfile.TemporaryFile

    def forgets(**kw):
        file = real(**kw)
        os.write(file.fileno(), b"old")                     # what we wrote is not what is there
        return file
    monkeypatch.setattr(tempfile, "TemporaryFile", forgets)
    assert "did not come back" in readiness.storage_fault(needs_volume=False)


# ---------------------------------------------------------------------------
# The answer
# ---------------------------------------------------------------------------

def test_starting_until_the_first_look_then_ready():
    worker = Asked()
    assert worker.says() == (503, "starting")
    worker.looks()
    assert worker.says() == (200, "ready")


def test_stopping_goes_before_everything_else(monkeypatch):
    worker = Asked()
    worker.looks()
    worker.is_stopping = True
    assert worker.says() == (503, "stopping")
    monkeypatch.setattr(readiness, "storage_fault", lambda needs_volume: "no")
    worker.now = 100
    worker.looks()
    assert worker.says() == (503, "stopping")


def test_a_fault_and_its_end_are_each_said_once(monkeypatch, caplog):
    worker, fault = Asked(), [None, "it cannot be written", "it cannot be written", None, None]
    monkeypatch.setattr(readiness, "storage_fault", lambda needs_volume: fault.pop(0))
    said = []
    for _ in range(5):
        worker.now += 11
        worker.looks()
        said.append(worker.says())
    assert said == [(200, "ready"), (503, "storage_unusable"), (503, "storage_unusable"),
                    (200, "ready"), (200, "ready")]
    assert [r.levelno for r in caplog.records if r.name == readiness.__name__] == [
        logging.ERROR, logging.WARNING]


def test_the_volume_is_asked_for_at_every_look():
    worker = Asked(needs_volume=True)
    worker.looks()
    assert worker.says() == (503, "storage_unusable")       # this folder is no mount


def test_a_look_that_breaks_is_unusable_storage(monkeypatch):
    def breaks(needs_volume):
        raise RuntimeError("no")
    monkeypatch.setattr(readiness, "storage_fault", breaks)
    worker = Asked()
    worker.looks()
    assert worker.says() == (503, "storage_unusable")


@pytest.mark.parametrize("changes, word", [
    ({}, "running"), ({"scheduler": "failed"}, "failed"), ({"scheduler": "off"}, "off"),
    ({"stopped_at": "2026-12-23T11:00:00+00:00"}, "starting"),
    ({"beat_at": (datetime.now(timezone.utc) - timedelta(minutes=9)).isoformat()}, "stale")])
def test_the_jobs_state_is_told_and_never_changes_the_code(changes, word):
    """A platform that restarts what is not ready would cut a running job."""
    _record(**changes)
    worker = Asked()
    worker.looks()
    assert worker.ready.answer() == (200, {"status": "ready", "background": word})


def test_words_only(monkeypatch):
    """Anyone may ask: no path, process, machine, deployment or job."""
    _record(scheduler="u_7f3a9c", second_owner_at="box-1")
    monkeypatch.setattr(readiness, "storage_fault",
                        lambda needs_volume: "/app/data on box-9f2 of dep-77")
    worker = Asked()
    worker.looks()
    _code, body = worker.ready.answer()
    assert set(body) == {"status", "background"}
    assert body["status"] in STATUS and body["background"] in BACKGROUND


# ---------------------------------------------------------------------------
# One look at a time, and no request waits for a disk
# ---------------------------------------------------------------------------

def test_one_look_in_ten_seconds():
    worker, looked = Asked(), []
    for second in range(31):
        worker.now = float(second)
        if worker.looks():
            looked.append(second)
    assert looked == [0, 10, 20, 30]


@pytest.fixture
def hanging(monkeypatch):
    """A disk that answers when the test says so. Counts the looks it holds."""
    released, held = threading.Event(), []

    def waits(needs_volume):
        held.append(threading.current_thread())
        released.wait(20)
        return None
    monkeypatch.setattr(readiness, "storage_fault", waits)
    monkeypatch.setattr(readiness, "WAIT_SECONDS", 0.2)
    yield released, held
    released.set()
    for thread in held:
        thread.join(5)


def test_a_hanging_disk_holds_one_thread_and_no_request(hanging):
    released, held = hanging
    ready = Readiness(stopping=lambda: False, needs_volume=lambda: False)

    async def many() -> tuple[list, float]:
        started = time.monotonic()
        first = asyncio.create_task(ready.ask())
        await asyncio.sleep(0)                              # it has started the look
        others = await asyncio.gather(*(ready.ask() for _ in range(40)))
        others_took = time.monotonic() - started
        return [await first, *others], others_took
    answers, others_took = asyncio.run(many())
    assert {(code, body["status"]) for code, body in answers} == {(503, "starting")}
    assert len(held) == 1, "one thread at the disk, however many ask"
    assert others_took < 0.15, "only the request that started the look waits"
    released.set()
    _until(lambda: not ready.looking())
    assert ready.answer()[0] == 200


def test_the_last_answer_stands_for_a_minute_then_the_storage_is_unusable(monkeypatch):
    released = threading.Event()
    worker = Asked()
    worker.looks()
    assert worker.says() == (200, "ready")
    monkeypatch.setattr(readiness, "storage_fault", lambda needs_volume: released.wait(20) and None)
    worker.now = 100.0
    assert worker.ready.look_if_due() is True
    try:
        for now, says in ((101.0, (200, "ready")), (160.0, (200, "ready")),
                          (161.0, (503, "storage_unusable")), (500.0, (503, "storage_unusable"))):
            worker.now = now
            assert worker.ready.look_if_due() is False, "the one that hangs is still out"
            assert worker.says() == says, now
    finally:
        released.set()
    _until(lambda: not worker.ready.looking())
    assert worker.says() == (200, "ready")
