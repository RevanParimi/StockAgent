"""SA-029, one worker's part in the background work (core/ops/background_owner.py),
on a machine whose lock, clock and scheduler the test holds.

Invariants, from the card and the design, written out by hand:

- at any moment one worker at most runs the background work, whatever the order
  in which workers start, die and look;
- a worker that dies is followed by the next one that looks; one that was asked
  to stop is not followed by a worker of the app that is stopping;
- a scheduler that is not running is built again in the same process, in waits
  that grow, and never when the switch is off;
- a loss is told once, with the job it cut; a deploy is no loss;
- nothing that goes wrong with the record, a message or the work itself stops
  the jobs.

Real processes: test_background_owner_process_sa029.py. The real app:
test_background_owner_server_sa029.py.
"""
from __future__ import annotations

import json
import logging
import signal
import socket
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from core.ops import background_owner as bo
from services.scheduler.python import job_runs

NEVER = 3600.0                  # the watcher thread sleeps; the test looks itself
REVIEW, REVIEW_START = "rl_daily_review", "2026-12-23T11:00:00+00:00"


class Machine:
    """One container: a lock that one living process can hold, and a clock."""

    def __init__(self) -> None:
        self.now, self.holder = 1000.0, None

    def clock(self) -> float:
        return self.now


class Worker:
    """One process. Its scheduler does what the test says."""

    def __init__(self, machine: Machine, deploy: str | None = "d1", host: str = "box",
                 scheduler_starts: bool = True, off: bool = False, **changes) -> None:
        self.machine, self.scheduler_starts, self.off = machine, scheduler_starts, off
        self.scheduler_runs = False
        self.heals: list[bool] = []             # one entry each time the work was started
        self.restarts: list[float] = []         # when a new scheduler was tried
        self.told: list[dict] = []
        self.work_stopped = 0
        duties = dict(acquire=self._acquire, start_work=self._start_work, stop_work=self._stop_work,
                      scheduler_state=self._state, restart_scheduler=self._restart,
                      tell=self.told.append, deploy=deploy, check_seconds=NEVER, clock=machine.clock)
        self.owner = bo.BackgroundOwner(**{**duties, **changes})
        self.owner._host = host

    def _acquire(self) -> bool:
        if self.machine.holder is None:
            self.machine.holder = self
            return True
        return False                            # also when this process holds it: one port, one bind

    def _start_work(self, self_heal: bool) -> None:
        self.heals.append(self_heal)
        self.scheduler_runs = self.scheduler_starts and not self.off

    def _stop_work(self) -> None:
        self.work_stopped += 1
        self.scheduler_runs = False

    def _state(self) -> str:
        return "off" if self.off else "running" if self.scheduler_runs else "stopped"

    def _restart(self) -> None:
        self.restarts.append(self.machine.now)
        self.scheduler_runs = self.scheduler_starts

    def starts(self) -> "Worker":
        self.owner.start()
        return self

    def looks(self, after: float = 5.0) -> None:
        self.machine.now += after
        self.owner.check()

    def dies(self) -> None:
        """Killed: the system frees its lock, and it writes nothing more."""
        if self.machine.holder is self:
            self.machine.holder = None
        self.scheduler_runs = False


def record() -> dict:
    return json.loads(bo.RECORD_PATH.read_text(encoding="utf-8"))


def lines(caplog, level: int) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == level]


@pytest.fixture(autouse=True)
def _this_process_owns_nothing(monkeypatch):
    monkeypatch.setattr(bo, "_here", None)


@pytest.fixture
def machine():
    return Machine()


# ---------------------------------------------------------------------------
# One owner
# ---------------------------------------------------------------------------

def test_the_real_lock_goes_to_one_of_many_and_comes_free_with_its_holder():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    together, got = threading.Barrier(8), []

    def race() -> None:
        together.wait(10)
        got.append(bo.bind_lock(port))

    racers = [threading.Thread(target=race) for _ in range(8)]
    for racer in racers:
        racer.start()
    for racer in racers:
        racer.join(10)
    held = [s for s in got if s is not None]
    assert (len(got), len(held)) == (8, 1)
    assert bo.bind_lock(port) is None
    held[0].close()
    again = bo.bind_lock(port)
    assert again is not None
    again.close()


def test_workers_that_start_together_have_one_owner_for_as_long_as_it_lives(machine):
    workers = [Worker(machine).starts() for _ in range(3)]
    for _ in range(200):
        for worker in workers:
            worker.looks()
    assert [w.heals for w in workers] == [[True], [], []]
    assert [w.owner.is_owner for w in workers] == [True, False, False]
    assert [w.told for w in workers] == [[], [], []]


def test_a_dead_owner_is_followed_once_and_the_cut_job_is_told(machine, caplog):
    first, second, third = (Worker(machine).starts() for _ in range(3))
    bo.job_started(REVIEW, REVIEW_START)
    seen = record()["beat_at"]
    first.dies()
    second.looks()
    third.looks()
    assert (first.heals, second.heals, third.heals) == ([True], [True], [])
    (notice,) = second.told
    assert {k: notice[k] for k in ("kind", "jobs", "last_seen", "count")} == {
        "kind": "owner_died", "jobs": {REVIEW: REVIEW_START}, "last_seen": seen, "count": 1}
    now = record()
    assert (now["scheduler"], now["jobs"], now["stopped_at"]) == ("running", {}, None)
    assert [(x["kind"], x["jobs"]) for x in now["losses"]] == [("owner_died", [REVIEW])]
    assert any(REVIEW in line for line in lines(caplog, logging.ERROR))
    second.looks()
    assert len(second.told) == 1


def test_the_work_is_started_before_the_loss_is_told(machine):
    order: list[str] = []
    first = Worker(machine).starts()
    second = Worker(machine, start_work=lambda heal: order.append("work"),
                    tell=lambda notice: order.append("told")).starts()
    first.dies()
    second.looks()
    assert order == ["work", "told"]


def test_from_the_second_death_the_self_heal_is_left_out_until_the_next_deploy(machine):
    heals, counts = [], []
    worker = Worker(machine).starts()
    for _ in range(3):
        after = Worker(machine).starts()
        worker.dies()
        after.looks()
        heals += after.heals
        counts += [n["count"] for n in after.told]
        worker = after
    assert (heals, counts) == ([True, False, False], [1, 2, 3])
    worker.dies()
    assert Worker(machine, deploy="d2").starts().heals == [True]


def test_a_worker_whose_work_does_not_start_stays_the_owner(machine):
    """It never gives the lock back: threads of a half-started one may be working."""
    def breaks(_heal: bool) -> None:
        raise RuntimeError("no such table")
    first = Worker(machine, start_work=breaks).starts()
    second = Worker(machine).starts()
    first.looks()
    second.looks()
    assert first.owner.is_owner and first.scheduler_runs, "its scheduler was built again"
    assert machine.holder is first and second.heals == []


# ---------------------------------------------------------------------------
# What is a loss, and what is not
# ---------------------------------------------------------------------------

def test_a_clean_stop_is_no_loss(machine, caplog):
    first = Worker(machine).starts()
    first.owner.stop()
    assert first.work_stopped == 1 and record()["stopped_at"]
    first.dies()
    after = Worker(machine).starts()
    assert (after.heals, after.told, record()["losses"]) == ([True], [], [])
    assert lines(caplog, logging.ERROR) == []


def test_a_stop_is_on_record_at_the_first_look_and_not_only_when_the_app_closes(machine):
    """Open connections can hold up the app's own shutdown until it is killed."""
    first = Worker(machine).starts()
    first.owner.stopping = True
    first.looks()
    assert record()["stopped_at"] and first.work_stopped == 0
    first.dies()
    assert Worker(machine).starts().told == []


def test_the_stop_is_on_record_before_the_work_is_stopped_and_whatever_that_does(machine):
    def breaks() -> None:
        assert record()["stopped_at"]
        raise RuntimeError("the executor hangs")
    first = Worker(machine, stop_work=breaks).starts()
    first.owner.stop()                                      # does not raise
    assert record()["stopped_at"]


def test_a_job_cut_by_a_stop_is_a_warning_and_no_message(machine, caplog):
    first = Worker(machine).starts()
    bo.job_started("discovery_weekly", REVIEW_START)
    first.owner.stop()
    first.dies()
    after = Worker(machine).starts()
    assert (after.told, record()["losses"]) == ([], [])
    assert any("discovery_weekly" in line for line in lines(caplog, logging.WARNING))


def test_another_deployments_owner_is_no_loss_but_its_cut_job_is_a_warning(machine, caplog):
    """Railway ends the old container without a word when a new one is deployed."""
    first = Worker(machine, deploy="d1").starts()
    first.dies()
    Worker(machine, deploy="d2").starts().dies()
    assert lines(caplog, logging.WARNING) == lines(caplog, logging.ERROR) == []
    third = Worker(machine, deploy="d3").starts()
    bo.job_started(REVIEW, REVIEW_START)
    third.dies()
    fourth = Worker(machine, deploy="d4").starts()
    assert (fourth.told, record()["losses"], lines(caplog, logging.ERROR)) == ([], [], [])
    assert any(REVIEW in line for line in lines(caplog, logging.WARNING))


def test_a_container_that_comes_back_in_the_same_deployment_was_lost(machine):
    """A crash gives the container a new name; the deployment is the same."""
    Worker(machine, host="box-1").starts().dies()
    after = Worker(machine, host="box-2").starts()
    assert [n["kind"] for n in after.told] == ["owner_died"]


def test_off_railway_the_machines_name_stands_for_the_deployment(machine):
    Worker(machine, deploy=None).starts().dies()
    second = Worker(machine, deploy=None).starts()
    assert [n["kind"] for n in second.told] == ["owner_died"]
    second.dies()
    assert Worker(machine, deploy=None, host="laptop").starts().told == []


# ---------------------------------------------------------------------------
# Stopping: nothing is taken over
# ---------------------------------------------------------------------------

def test_a_worker_that_was_asked_to_stop_takes_nothing_over(machine):
    first, second = Worker(machine).starts(), Worker(machine).starts()
    second.owner.stopping = True
    first.dies()
    for _ in range(5):
        second.looks()
    assert second.heals == [] and machine.holder is None
    late = Worker(machine)
    late.owner.stopping = True
    late.starts()
    assert late.heals == [] and not late.owner.is_owner, "the lock was free, and the app stops"


def test_a_stop_signal_is_noted_before_the_servers_own_handler_runs(machine):
    heard = []
    old = signal.signal(signal.SIGTERM, lambda *_: heard.append(worker.owner.stopping))
    ours = signal.getsignal(signal.SIGTERM)
    try:
        worker = Worker(machine).starts()
        assert worker.owner.stopping is False
        signal.raise_signal(signal.SIGTERM)
        assert heard == [True]
        worker.owner.stop()
        assert signal.getsignal(signal.SIGTERM) is ours, "the server's handler is back"
    finally:
        signal.signal(signal.SIGTERM, old)


def test_a_signal_nobody_handles_is_left_alone(machine):
    old = signal.signal(signal.SIGTERM, signal.SIG_DFL)
    try:
        worker = Worker(machine).starts()
        assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL
        worker.owner.stop()
        assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL
    finally:
        signal.signal(signal.SIGTERM, old)


# ---------------------------------------------------------------------------
# The owner's own scheduler
# ---------------------------------------------------------------------------

def test_a_scheduler_that_did_not_start_is_built_again_in_growing_waits(machine):
    worker = Worker(machine, scheduler_starts=False).starts()
    assert record()["scheduler"] == "failed"
    for _ in range(4):
        worker.looks(after=1)
    assert len(worker.restarts) == 1 and worker.told == [], "one failed try is not yet news"
    for _ in range(696):
        worker.looks(after=1)
    first = worker.restarts[0]
    assert [t - first for t in worker.restarts] == [0, 5, 35, 95, 395, 695]
    assert [(n["kind"], n["back"]) for n in worker.told] == [("scheduler_stopped", False)]
    assert record()["scheduler"] == "failed"

    worker.scheduler_starts = True
    for _ in range(300):
        worker.looks(after=1)
    assert record()["scheduler"] == "running"
    assert [(n["back"], n["told_down"]) for n in worker.told] == [(False, False), (True, True)]
    assert len(record()["losses"]) == 1, "one outage is one loss"


def test_a_scheduler_that_dies_is_back_at_the_next_look_and_told_once(machine):
    worker = Worker(machine).starts()
    worker.looks()
    bo.job_started(REVIEW, REVIEW_START)
    worker.scheduler_runs = False
    worker.looks()
    assert worker.scheduler_runs and len(worker.restarts) == 1
    (notice,) = worker.told
    assert (notice["kind"], notice["back"], notice["told_down"], notice["jobs"]) == (
        "scheduler_stopped", True, False, {REVIEW: REVIEW_START})
    now = record()
    assert now["scheduler"] == "running"
    assert [(x["kind"], x["jobs"]) for x in now["losses"]] == [("scheduler_stopped", [REVIEW])]
    assert worker.heals == [True], "only the scheduler is built again"


@pytest.mark.parametrize("ran_for, next_wait", [(290, 30), (310, 5)])
def test_the_waits_start_over_only_after_five_minutes_of_running(machine, ran_for, next_wait):
    worker = Worker(machine).starts()
    worker.scheduler_runs = False
    worker.looks(after=1)                                   # down, and back at once
    for _ in range(ran_for):
        worker.looks(after=1)
    worker.scheduler_runs = worker.scheduler_starts = False
    for _ in range(60):
        worker.looks(after=1)
    assert worker.restarts[2] - worker.restarts[1] == next_wait


def test_a_restart_that_raises_is_tried_again(machine):
    tries = []

    def breaks() -> None:
        tries.append(1)
        raise RuntimeError("can't start new thread")
    worker = Worker(machine, scheduler_starts=False, restart_scheduler=breaks).starts()
    for _ in range(10):
        worker.looks(after=1)
    assert len(tries) == 2 and record()["scheduler"] == "failed"


def test_a_scheduler_that_is_switched_off_is_not_lost(machine):
    worker = Worker(machine, off=True).starts()
    for _ in range(100):
        worker.looks()
    assert (worker.restarts, worker.told, record()["losses"]) == ([], [], [])
    assert record()["scheduler"] == "off"


def test_an_owner_that_is_stopping_does_not_build_a_scheduler(machine):
    worker = Worker(machine).starts()
    worker.owner.stopping = True
    worker.scheduler_runs = False
    worker.looks()
    assert (worker.restarts, worker.told) == ([], [])


# ---------------------------------------------------------------------------
# The record
# ---------------------------------------------------------------------------

def test_the_owner_gives_a_sign_of_life_every_half_minute_and_a_standby_none(machine):
    first, second = Worker(machine).starts(), Worker(machine).starts()
    signs = set()
    for _ in range(24):                                     # two minutes of looks
        first.looks()
        signs.add(record()["beat_at"])
    assert 4 <= len(signs) <= 5
    before = bo.RECORD_PATH.read_bytes()
    for _ in range(24):
        second.looks()
    assert bo.RECORD_PATH.read_bytes() == before


def test_a_second_container_is_seen_and_said_once(machine, caplog):
    """Its own lock, the same volume. Seen, not prevented: both run."""
    here = Worker(machine).starts()
    other = Worker(Machine(), deploy="d1", host="box-2")
    other.owner.start()
    caplog.clear()
    for _ in range(5):
        here.looks(after=30)
        other.looks(after=30)
    said = [line for line in lines(caplog, logging.ERROR) if "second container" in line]
    assert len(said) == 2, "each container once"
    assert record()["second_owner_at"]


def test_a_stopped_owner_does_not_write_over_the_next_ones_record(machine):
    first = Worker(machine, deploy="d1", host="box-1").starts()
    bo.job_started(REVIEW, REVIEW_START)
    first.owner.stop()
    first.dies()
    Worker(machine, deploy="d2", host="box-2").starts()
    first.owner._job(REVIEW, None)                          # its last job ends late
    now = record()
    assert (now["deploy"], now["stopped_at"], now["second_owner_at"]) == ("d2", None, None)


def test_a_record_that_cannot_be_written_is_said_once_and_stops_nothing(machine, monkeypatch,
                                                                        caplog):
    worker = Worker(machine).starts()
    real, full = bo.atomic_write_json, [True]

    def write(path, value) -> None:
        if full[0]:
            raise OSError(28, "No space left on device")
        real(path, value)
    monkeypatch.setattr(bo, "atomic_write_json", write)
    for _ in range(4):
        worker.looks(after=30)
        bo.job_started(REVIEW, REVIEW_START)
        bo.job_ended(REVIEW)
    assert len(lines(caplog, logging.ERROR)) == 1 and worker.scheduler_runs
    full[0] = False
    worker.looks(after=30)
    full[0] = True
    worker.looks(after=30)
    assert len(lines(caplog, logging.ERROR)) == 2, "a new outage is said again"


@pytest.mark.parametrize("fail", [1, 2])
def test_a_first_write_that_failed_makes_no_second_container(machine, monkeypatch, caplog, fail):
    """The record still names the dead owner then. That is not another container."""
    Worker(machine, host="box-1").starts().dies()
    after, real, tries = Worker(machine, host="box-2"), bo.atomic_write_json, []

    def write(path, value) -> None:
        tries.append(1)
        if len(tries) <= fail:
            raise OSError(28, "No space left on device")
        real(path, value)
    monkeypatch.setattr(bo, "atomic_write_json", write)
    after.starts()
    after.looks(after=30)
    now = record()
    assert (now["host"], now["second_owner_at"]) == ("box-2", None)
    assert not any("second container" in line for line in lines(caplog, logging.ERROR))


@pytest.mark.parametrize("left", [
    "", "{not json", "[]", "7", '{"jobs": "x", "losses": 5, "beat_at": 7, "stopped_at": []}',
    '{"jobs": {"a": null}, "losses": [1, {"at": "x"}], "deploy": "d1"}'])
def test_no_record_keeps_a_worker_from_taking_over(machine, left):
    bo.RECORD_PATH.parent.mkdir(parents=True, exist_ok=True)
    bo.RECORD_PATH.write_text(left, encoding="utf-8")
    worker = Worker(machine).starts()
    assert (worker.heals, record()["scheduler"]) == ([True], "running")
    worker.looks()


def test_a_message_that_fails_stops_nothing(machine):
    def breaks(_notice: dict) -> None:
        raise RuntimeError("no mail")
    first, second = Worker(machine).starts(), Worker(machine, tell=breaks).starts()
    first.dies()
    second.looks()
    assert second.owner.is_owner and second.scheduler_runs


def test_the_watcher_goes_on_after_a_look_that_failed(machine, caplog):
    looks = []

    def acquire() -> bool:
        looks.append(1)
        if len(looks) in (2, 3):
            raise OSError("too many open files")
        return len(looks) > 3
    worker = Worker(machine, acquire=acquire, check_seconds=0.01).starts()
    deadline = time.monotonic() + 5
    while not worker.heals and time.monotonic() < deadline:
        time.sleep(0.01)
    worker.owner.stop()
    assert worker.heals == [True]
    assert len(lines(caplog, logging.ERROR)) == 1, "said at once, then every 60th time"


# ---------------------------------------------------------------------------
# The words its readers get
# ---------------------------------------------------------------------------

NOW = datetime(2026, 12, 23, 11, 5, tzinfo=timezone.utc)


def _record(age: float, **changes) -> dict:
    return {"beat_at": (NOW - timedelta(seconds=age)).isoformat(), "scheduler": "running",
            "stopped_at": None, **changes}


@pytest.mark.parametrize("left, young, word", [
    (_record(20), False, "running"),
    (_record(119), False, "running"),
    (_record(121), False, "stale"),
    (_record(121), True, "starting"),
    (None, False, "stale"),
    (None, True, "starting"),
    ({"beat_at": "yesterday"}, False, "stale"),
    (_record(20, scheduler="failed"), False, "failed"),
    (_record(20, scheduler="off"), False, "off"),
    (_record(20, scheduler="starting"), False, "starting"),
    (_record(20, scheduler="u_1 <b>"), False, "failed"),
    (_record(20, scheduler=["running"]), False, "failed"),
    (_record(20, stopped_at=NOW.isoformat()), False, "starting"),
    (_record(121, stopped_at=NOW.isoformat()), False, "stale"),
])
def test_one_word_for_the_background_work(left, young, word):
    assert bo.state_of(left, NOW, young=young) == word


def test_recent_losses_newest_first_and_only_recent_ones():
    def lost(hours: float) -> dict:
        return {"at": (NOW - timedelta(hours=hours)).isoformat(), "kind": "owner_died", "jobs": []}
    left = {"losses": [lost(30), lost(5), lost(1), "x", {"at": "never"}, {}]}
    assert bo.recent_losses(left, NOW, timedelta(hours=24)) == [lost(1), lost(5)]
    assert bo.recent_losses({"losses": "x"}, NOW, timedelta(hours=24)) == []
    assert bo.recent_losses(None, NOW, timedelta(hours=24)) == []


# ---------------------------------------------------------------------------
# The jobs tell what runs (services/scheduler/python/job_runs.py)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ends", [None, ValueError("403"), SystemExit(1)])
def test_a_job_is_on_record_while_it_runs_and_gone_however_it_ends(machine, ends):
    Worker(machine).starts()
    during = []

    def job() -> None:
        during.append(record()["jobs"])
        if ends:
            raise ends
    if ends:
        with pytest.raises(type(ends)):
            job_runs.run_recorded("bhavcopy_daily_sync", job)
    else:
        job_runs.run_recorded("bhavcopy_daily_sync", job)
    ((name, started),) = during[0].items()
    assert name == "bhavcopy_daily_sync" and datetime.fromisoformat(started).tzinfo
    assert record()["jobs"] == {}


def test_a_job_is_on_record_from_before_its_hooks_until_its_run_is_written(machine, monkeypatch):
    """A process killed while a hook asks the network still leaves the name."""
    Worker(machine).starts()
    seen = []
    monkeypatch.setattr(job_runs, "_start", lambda job_id: seen.append(dict(record()["jobs"])))
    monkeypatch.setattr(job_runs, "_finish", lambda *a: seen.append(dict(record()["jobs"])))
    job_runs.run_recorded("audit_nightly", lambda: None)
    assert [list(jobs) for jobs in seen] == [["audit_nightly"], ["audit_nightly"]]


def test_two_jobs_at_once_are_both_on_record(machine):
    Worker(machine).starts()
    during = []
    job_runs.run_recorded("audit_nightly", lambda: job_runs.run_recorded(
        "watch_report", lambda: during.append(sorted(record()["jobs"]))))
    assert during == [["audit_nightly", "watch_report"]] and record()["jobs"] == {}


def test_a_job_in_a_process_that_owns_nothing_writes_nothing(machine):
    job_runs.run_recorded("audit_nightly", lambda: None)
    assert not bo.RECORD_PATH.exists()
