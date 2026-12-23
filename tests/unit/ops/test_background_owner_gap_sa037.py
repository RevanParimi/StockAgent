"""SA-037, what the owner's record must know so that a missed job can be caught
up and never run twice (core/ops/background_owner.py).

Invariants, from the card and the design, written out by hand:

- the gap runs from the last moment the scheduler was seen well (less a minute:
  what was due then may not have started) or was switched off on purpose;
- one due time starts once, whoever asks and however often: in one process, in
  two threads, and in the next owner's process;
- a start is on record before the job does anything; one that cannot be put on
  record leaves no record at all, and no record means nothing is caught up;
- nothing starts once the app was asked to stop, so what falls due then is
  missed and not cut;
- a gap that is not known for sure is no gap.

The decision built on it: tests/unit/test_catch_up_sa037.py.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone

import pytest

from core.ops import background_owner as bo
from services.scheduler.python import job_runs
from tests.unit.ops.test_background_owner_sa029 import Machine, Worker, record

T0 = datetime(2026, 12, 23, 10, 0, 0, tzinfo=timezone.utc)          # 15:30 IST
REVIEW = "rl_daily_review"
MINUTE = timedelta(minutes=1)


@pytest.fixture(autouse=True)
def _this_process_owns_nothing(monkeypatch):
    monkeypatch.setattr(bo, "_here", None)


@pytest.fixture
def machine(monkeypatch):
    """The wall clock follows the machine's: T0 when the test begins."""
    box = Machine()
    monkeypatch.setattr(bo, "_utc_now", lambda: T0 + timedelta(seconds=box.now - 1000.0))
    return box


def at(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)


def starts(job: str, due: datetime | None, now: datetime) -> bool:
    return bo.job_started(job, now.isoformat(), due.isoformat() if due else None)


def well_for(worker: Worker, looks: int) -> None:
    for _ in range(looks):
        worker.looks(after=5)


# ---------------------------------------------------------------------------
# The gap
# ---------------------------------------------------------------------------

def test_the_first_owner_ever_knows_of_no_gap(machine):
    Worker(machine).starts()
    assert bo.gap() is None


def test_the_gap_after_a_stop_begins_a_minute_before_the_last_good_look(machine):
    first = Worker(machine).starts()
    well_for(first, 60)                                     # 15:35:00 IST
    first.owner.stop()
    first.dies()
    machine.now += 480                                      # the deploy
    Worker(machine, deploy="d2").starts()
    assert bo.gap().since == at(300) - MINUTE


def test_the_gap_after_a_death_begins_no_later_than_the_last_good_look(machine):
    """Killed: only what the last beat wrote is left."""
    first, second = Worker(machine).starts(), Worker(machine).starts()
    well_for(first, 60)
    first.dies()
    second.looks()
    assert at(300) - MINUTE - timedelta(seconds=bo.BEAT_SECONDS) <= bo.gap().since <= at(300) - MINUTE


def test_the_gap_is_there_when_the_work_is_started(machine):
    first = Worker(machine).starts()
    well_for(first, 60)
    first.owner.stop()
    first.dies()
    seen = []
    Worker(machine, start_work=lambda _heal: seen.append(bo.gap())).starts()
    assert seen[0].since == at(300) - MINUTE


def test_a_scheduler_that_stopped_in_a_living_worker_leaves_a_gap_too(machine):
    gaps = []
    worker = Worker(machine, scheduler_starts=False,
                    restart_scheduler=lambda: gaps.append(bo.gap()))
    worker.starts()
    worker.scheduler_runs = True
    well_for(worker, 60)
    worker.scheduler_runs = False
    for _ in range(130):                                    # tries at once, after 5, 35 and 95 s
        worker.looks(after=1)
    assert len(gaps) == 4
    assert {gap.since for gap in gaps} == {at(300) - MINUTE}, "it does not move while it is down"


def test_a_scheduler_switched_off_leaves_no_minute_open(machine):
    """What was due while the switch was off was not missed."""
    off = Worker(machine, off=True).starts()
    well_for(off, 60)
    off.owner.stop()
    off.dies()
    machine.now += 120
    on = Worker(machine, deploy="d2").starts()
    assert bo.gap().since == at(300)
    machine.now += 1
    on.owner.check()
    assert bo.gap().since >= at(300), "it never goes back into the time it was off"


def test_a_worker_that_is_stopping_does_not_say_it_is_well(machine):
    first = Worker(machine).starts()
    well_for(first, 60)
    first.owner.stopping = True
    well_for(first, 60)
    first.dies()
    Worker(machine, deploy="d2").starts()
    assert bo.gap().since == at(300) - MINUTE


BAD = {
    "from before this story": {"well_until": None, "started": None},
    "no moment": {"well_until": "yesterday"},
    "no list of starts": {"started": ["rl_daily_review"]},
    "a start with no time": {"started": {REVIEW: "soon"}},
}


@pytest.mark.parametrize("damage", BAD.values(), ids=BAD.keys())
def test_a_record_that_cannot_be_read_whole_is_no_gap(machine, damage):
    first = Worker(machine).starts()
    well_for(first, 60)
    assert starts(REVIEW, at(290), at(291))
    first.dies()
    left = {**record(), **damage}
    bo.RECORD_PATH.write_text(json.dumps({k: v for k, v in left.items() if v is not None}),
                              encoding="utf-8")
    second = Worker(machine).starts()
    assert bo.gap() is None

    # What the lost list held must not look missed to the owner after this one.
    taken_over = at(machine.now - 1000.0)
    well_for(second, 1)
    second.dies()
    Worker(machine).starts()
    assert bo.gap().since >= taken_over


def test_an_owner_that_cannot_write_its_record_catches_nothing_up(machine, monkeypatch):
    first = Worker(machine).starts()
    well_for(first, 60)
    first.dies()

    def full(*_a, **_k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(bo, "atomic_write_json", full)
    Worker(machine).starts()
    assert bo.gap() is None


# ---------------------------------------------------------------------------
# One due time starts once
# ---------------------------------------------------------------------------

def test_one_due_time_starts_once_and_the_next_one_starts(machine, caplog):
    Worker(machine).starts()
    due = at(60)
    assert starts(REVIEW, due, at(61)) is True
    bo.job_ended(REVIEW)
    assert starts(REVIEW, due, at(600)) is False
    assert any(REVIEW in r.getMessage() for r in caplog.records)
    assert starts("morning_brief", due, at(600)) is True, "another job's start is its own"
    assert starts(REVIEW, due + timedelta(days=1), at(86_461)) is True


def test_the_due_time_is_compared_as_a_moment_and_not_as_text(machine):
    """A trigger's times are IST, a start is UTC."""
    Worker(machine).starts()
    ist = timezone(timedelta(hours=5, minutes=30))
    due = at(60).astimezone(ist)
    assert starts(REVIEW, due, at(61)) is True
    assert starts(REVIEW, due, at(62)) is False
    assert starts(REVIEW, due + timedelta(hours=2), at(7261)) is True


def test_a_start_is_known_to_every_later_owner(machine):
    first = Worker(machine).starts()
    due = at(1)
    assert starts(REVIEW, due, at(2))
    worker = first
    for number in range(3):
        worker.dies()
        machine.now += 30
        worker = Worker(machine, deploy=f"d{number}").starts()
        assert bo.gap() is None or bo.gap().started[REVIEW] == at(2)
        assert starts(REVIEW, due, at(100)) is False
        well_for(worker, 2)
    assert record()["started"][REVIEW] == at(2).isoformat()


def test_of_many_that_ask_at_once_one_starts(machine):
    Worker(machine).starts()
    together, answers = threading.Barrier(8), []

    def race() -> None:
        together.wait(10)
        answers.append(starts(REVIEW, at(60), at(61)))
    racers = [threading.Thread(target=race) for _ in range(8)]
    for racer in racers:
        racer.start()
    for racer in racers:
        racer.join(10)
    assert sorted(answers) == [False] * 7 + [True]


def test_a_run_no_due_time_explains_is_not_refused_but_noted(machine):
    Worker(machine).starts()
    assert starts(REVIEW, None, at(10)) is True
    assert starts(REVIEW, None, at(20)) is True
    assert record()["started"][REVIEW] == at(20).isoformat()


def test_nothing_starts_once_the_app_was_asked_to_stop(machine):
    worker = Worker(machine).starts()
    worker.owner.stopping = True
    assert starts(REVIEW, at(60), at(61)) is False
    worker.looks()
    left = record()
    assert (left["jobs"], left["started"]) == ({}, {}), "it was missed, not cut"


def test_a_process_that_owns_nothing_refuses_nothing():
    assert starts(REVIEW, at(60), at(61)) is True
    assert starts(REVIEW, at(60), at(62)) is True
    assert bo.gap() is None and not bo.RECORD_PATH.exists()


def test_a_start_that_cannot_be_written_leaves_no_record(machine, monkeypatch):
    first = Worker(machine).starts()
    well_for(first, 60)
    good = bo.atomic_write_json

    def full(*_a, **_k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(bo, "atomic_write_json", full)
    assert starts(REVIEW, at(299), at(300)) is True, "the job runs all the same"
    assert not bo.RECORD_PATH.exists()
    first.dies()
    monkeypatch.setattr(bo, "atomic_write_json", good)
    Worker(machine).starts()
    assert bo.gap() is None


def test_the_next_beat_brings_the_record_and_the_start_back(machine, monkeypatch):
    worker = Worker(machine).starts()
    good = bo.atomic_write_json
    monkeypatch.setattr(bo, "atomic_write_json", lambda *_a, **_k: 1 / 0)
    assert starts(REVIEW, at(1), at(2))
    monkeypatch.setattr(bo, "atomic_write_json", good)
    worker.looks(after=60)
    assert record()["started"] == {REVIEW: at(2).isoformat()}
    assert record()["second_owner_at"] is None


# ---------------------------------------------------------------------------
# What was cut
# ---------------------------------------------------------------------------

def test_a_run_a_stop_cut_is_named_until_the_scheduler_was_seen_well(machine):
    first = Worker(machine).starts()
    well_for(first, 60)
    assert starts(REVIEW, at(290), at(291))
    first.owner.stop()
    first.dies()
    second = Worker(machine, deploy="d2").starts()
    assert bo.gap().cut == {REVIEW: at(291)}
    assert bo.gap().started == {REVIEW: at(291)}, "so it is never run again"
    second.looks()
    assert bo.gap().cut == {}


def test_a_run_a_death_cut_is_left_to_the_deaths_own_message(machine):
    first, second = Worker(machine).starts(), Worker(machine).starts()
    well_for(first, 60)
    assert starts(REVIEW, at(290), at(291))
    first.dies()
    second.looks()
    assert [n["jobs"] for n in second.told] == [{REVIEW: at(291).isoformat()}]
    assert (bo.gap().cut, bo.gap().started) == ({}, {REVIEW: at(291)})


def test_what_runs_now_can_be_asked(machine):
    assert bo.job_running(REVIEW) is False
    Worker(machine).starts()
    assert starts("rl_monthly_forecast", at(1), at(2))
    assert bo.job_running(REVIEW) is False
    assert bo.job_running(REVIEW, "rl_monthly_forecast") is True
    bo.job_ended("rl_monthly_forecast")
    assert bo.job_running(REVIEW, "rl_monthly_forecast") is False


# ---------------------------------------------------------------------------
# The wrapper every job runs through
# ---------------------------------------------------------------------------

class DueAt:
    """A trigger that fired once."""

    def __init__(self, due: datetime) -> None:
        self.due = due

    def get_next_fire_time(self, _previous, now):
        return self.due if now <= self.due else None


def test_a_refused_run_does_nothing_at_all(machine, monkeypatch):
    Worker(machine).starts()
    done, hooks, rows = [], [], []
    monkeypatch.setattr(job_runs, "BEFORE_RUN_HOOKS", [hooks.append])
    monkeypatch.setattr(job_runs, "AFTER_RUN_HOOKS", [hooks.append])
    monkeypatch.setattr(job_runs, "record_job_run", lambda *a, **k: rows.append(a) or {})
    due = datetime.now(timezone.utc) - timedelta(seconds=30)
    job = job_runs.RecordedJob(REVIEW, lambda: done.append("ran"), DueAt(due), 3600)
    job()
    assert (len(done), len(hooks), len(rows)) == (1, 2, 1)
    job()
    assert (len(done), len(hooks), len(rows)) == (1, 2, 1)


def test_a_refused_run_does_not_end_the_one_that_is_going_on(machine):
    """The old scheduler's queued run meets the caught-up one."""
    Worker(machine).starts()
    due = datetime.now(timezone.utc) - timedelta(seconds=30)
    seen = []

    def review() -> None:
        job_runs.RecordedJob(REVIEW, lambda: seen.append("twice"), DueAt(due), 3600)()
        seen.append(bo.job_running(REVIEW))
    job_runs.RecordedJob(REVIEW, review, DueAt(due), 3600)()
    assert seen == [True]
