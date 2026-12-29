"""SA-037, on real processes: two uvicorn workers, one of which runs the
background work, and a job named and wired as the daily review, due every six
seconds. What must hold when the worker that runs it is killed (SIGKILL):

- a review that falls due while no worker runs the work is run once, late, by
  the worker that takes over;
- a review that the kill cut is never run again: it may have traded;
- the reviews that ran before are not run again either way, and the next one
  runs at its own time.

The app is tests/fixtures/background_owner_app.py. At most 4 processes (the
supervisor, two workers and one replacement).
"""
from __future__ import annotations

import os
import signal
import sqlite3
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

import pytest

from tests.unit.ops.test_background_owner_process_sa029 import (
    BOUND_SECONDS, REPO, _kill_the_owner, _no_due_time_twice, _running, _until)

EVERY = 6
AT_WORK = 2.0               # how long a review works

pytestmark = pytest.mark.skipif(os.name == "nt", reason="POSIX signals")


class Line(NamedTuple):
    word: str               # due, start or end
    at: datetime
    pid: int


def _reviews(app) -> list[Line]:
    path = app.folder / "reviews.txt"
    rows = [row.split() for row in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    return [Line(word, datetime.fromisoformat(at), int(pid)) for word, at, pid in rows]


def _of(app, word: str) -> list[Line]:
    return [line for line in _reviews(app) if line.word == word]


def _reviewing(folder):
    return _running(folder, SA037_REVIEW_SECONDS=f"*/{EVERY}", SA037_REVIEW_WORK=str(AT_WORK),
                    PYTHONPATH=str(REPO / "src"))


def _owner_and_standby(app) -> tuple[int, int]:
    owners = {owns: pid for pid, owns in app.workers().items()}
    return owners[True], owners[False]


def _next_due() -> datetime:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    return now + timedelta(seconds=EVERY - now.second % EVERY)


def _sleep_until(moment: datetime) -> None:
    time.sleep(max(0.0, (moment - datetime.now(timezone.utc)).total_seconds()))


def _each_due_time_once(app) -> None:
    twice = {due: n for due, n in Counter(line.at for line in _of(app, "due")).items() if n > 1}
    assert not twice, f"handed over more than once: {twice}"
    assert len(_of(app, "start")) <= len(_of(app, "due")), "a review started that was not due"


def test_a_review_due_while_no_worker_ran_the_work_runs_once_in_the_next_owner(tmp_path):
    with _reviewing(tmp_path) as app:
        owner, standby = _owner_and_standby(app)
        _until(lambda: _of(app, "end"), 2 * EVERY + 5, "a review ran to its end")
        missed = _next_due()
        if (missed - datetime.now(timezone.utc)).total_seconds() < 3:
            missed += timedelta(seconds=EVERY)      # not in the middle of the last one
        _sleep_until(missed - timedelta(seconds=1.5))
        ran = _of(app, "due")
        # Nobody may take over before the review is due: not the standby, and
        # not a replacement, which only the supervisor starts.
        os.kill(app.process.pid, signal.SIGSTOP)
        os.kill(standby, signal.SIGSTOP)
        os.kill(owner, signal.SIGKILL)
        _sleep_until(missed + timedelta(seconds=1))
        assert _of(app, "due") == ran, "no scheduler ran when it fell due"
        os.kill(standby, signal.SIGCONT)
        # The supervisor stays held until the standby has the work (_kill_the_owner).
        _until(lambda: any(pid == standby for _, pid in app.ticks()), BOUND_SECONDS,
               "the worker that was left takes the work over")
        os.kill(app.process.pid, signal.SIGCONT)

        _until(lambda: any(line.pid == standby for line in _of(app, "end")), EVERY - 2,
               "the worker that is left runs the review")
        late = [line for line in _of(app, "start") if line.pid == standby]
        assert [line.at for line in _of(app, "due") if line.pid == standby] == [missed]
        assert len(late) == 1 and late[0].at > missed + timedelta(seconds=1)

        _until(lambda: len(_of(app, "end")) == len(ran) + 2, EVERY + 5, "and the next one at its time")
        assert _of(app, "due")[-1].at == missed + timedelta(seconds=EVERY)
        _each_due_time_once(app)
        _no_due_time_twice(app.ticks())
        # The history says the same: the late run under the time it was due.
        # A row is written after its review ends, and the reviews go on while
        # this reads: the rows are the first of the due times, in order.
        def recorded():
            return [datetime.fromisoformat(due) for (due,) in sqlite3.connect(
                tmp_path / "data" / "telemetry.db").execute(
                    "SELECT scheduled_for FROM job_runs ORDER BY id")]

        _until(lambda: len(recorded()) >= len(ran) + 2, EVERY, "both rows are written")
        rows = recorded()
        assert rows == [line.at for line in _of(app, "due")][:len(rows)]


def test_a_review_that_the_kill_cut_is_never_run_again(tmp_path):
    with _reviewing(tmp_path) as app:
        owner, standby = _owner_and_standby(app)
        begun = len(_of(app, "start"))
        # Its "due" line is the scheduler's own and may come after the job's "start".
        _until(lambda: begun < len(_of(app, "start")) == len(_of(app, "due")), EVERY + 5,
               "the next review begins")
        _kill_the_owner(app, owner, standby)
        def owners(word: str) -> list[Line]:     # the standby's own reviews go on beside these
            return [line for line in _of(app, word) if line.pid == owner]

        cut = owners("due")[-1]
        assert len(owners("end")) == len(owners("start")) - 1, "it was cut"

        _until(lambda: any(line.pid == standby for line in _of(app, "end")), EVERY + 5,
               "the worker that is left runs the next review")
        assert [line.at for line in _of(app, "due") if line.pid == standby] == [
            cut.at + timedelta(seconds=EVERY)]
        assert len(owners("end")) == len(owners("start")) - 1, "the cut one never ended"
        _each_due_time_once(app)
        _no_due_time_twice(app.ticks())
