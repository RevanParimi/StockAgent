"""SA-037: a scheduled job that fell due while no scheduler ran
(services/scheduler/python/catch_up.py).

Invariants, from the card, written out by hand:

- a critical job whose time passed inside its grace, and that nothing shows to
  have started, runs once; one outside it is told, not run;
- a job that started is never run again, whether it finished or was cut;
- a brief is not sent twice, also when the app was killed between the send and
  the record of it. The outbox does not prevent that; this must;
- whatever cannot be read or decided ends in "not run", and never keeps the
  scheduler from starting;
- every other job keeps the times it would have had.

The record it rests on: tests/unit/ops/test_background_owner_gap_sa037.py.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

import core.delivery.brief as brief_mod
import core.delivery.channels as channels
import services.data.stores.atlas_store as atlas_store
from core.config import settings
from core.delivery import alerts, ops_alerts
from core.discovery import screen as screen_mod
from core.ops import background_owner as bo
from core.portfolio.store import PortfolioStore
from services.data.stores import log_store
from services.scheduler.python import catch_up, job_runs
from services.scheduler.python.scheduler import AutomobileScheduler
from tests.unit.ops.test_background_owner_sa029 import Machine, Worker

IST = ZoneInfo("Asia/Kolkata")
HOUR = 3600
REVIEW, BRIEF, WEEKLY, SHELF = "rl_daily_review", "morning_brief", "weekly_review", "discovery_weekly"


def ist(hour: int, minute: int = 0, second: int = 0, day: int = 23) -> datetime:
    """A moment of December 2026; the 23rd is a Wednesday."""
    return datetime(2026, 12, day, hour, minute, second, tzinfo=IST)


def job(job_id: str, hour: int, minute: int = 0, grace: int = HOUR, **when) -> SimpleNamespace:
    return SimpleNamespace(id=job_id, misfire_grace_time=grace,
                           trigger=CronTrigger(hour=hour, minute=minute, timezone="Asia/Kolkata", **when))


def gap(since: datetime, started: dict | None = None, cut: dict | None = None) -> bo.Gap:
    return bo.Gap(since, started or {}, cut or {})


def decided(missed: list) -> list[tuple]:
    return [(m.job_id, m.due, m.run) for m in missed]


@pytest.fixture(autouse=True)
def _this_process_owns_nothing(monkeypatch):
    monkeypatch.setattr(bo, "_here", None)


@pytest.fixture(autouse=True)
def telemetry(tmp_path, monkeypatch):
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(tmp_path / "telemetry.db"),
                        raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    yield
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


@pytest.fixture(autouse=True)
def _one_user(monkeypatch):
    monkeypatch.setattr(catch_up, "active_user_ids", lambda: ["u_1"])


@pytest.fixture
def told(monkeypatch):
    events: list = []
    monkeypatch.setattr(ops_alerts, "_dispatch", lambda send, name="": send())
    monkeypatch.setattr(alerts, "emit_owner_alerts",
                        lambda batch, title: events.extend(batch) or {"emitted": len(batch)})
    return events


# ---------------------------------------------------------------------------
# The decision
# ---------------------------------------------------------------------------

DUE = ist(16, 30)
AT_REVIEW = job(REVIEW, 16, 30, day_of_week="mon-fri")


@pytest.mark.parametrize("since, now, started, expected", [
    # the deploy of 22 Sep: due inside it, back two minutes later
    (ist(16, 20), ist(16, 32), None, True),
    # nothing shows it started, and the grace (1 h, less the last minute) is over
    (ist(16, 20), ist(17, 28, 59), None, True),
    (ist(16, 20), ist(17, 29), None, True),
    (ist(16, 20), ist(17, 29, 1), None, False),
    (ist(16, 20), ist(19, 0), None, False),
    # it started: it ran to its end, or was cut; the record does not say which
    (ist(16, 29), ist(16, 32), ist(16, 30, 0), None),
    (ist(16, 29), ist(16, 32), ist(16, 30, 2), None),
    (ist(16, 29), ist(19, 0), ist(16, 30, 2), None),
    # yesterday's start says nothing about today's run
    (ist(16, 20), ist(16, 32), ist(16, 30, 2, day=22), True),
    # the scheduler was well when it fell due
    (ist(16, 30), ist(16, 32), None, None),
    (ist(16, 31), ist(16, 32), None, None),
    # the gap ends before it is due
    (ist(16, 20), ist(16, 29, 59), None, None),
])
def test_a_critical_job(since, now, started, expected):
    found = catch_up.plan([AT_REVIEW], gap(since, {REVIEW: started} if started else {}), now)
    assert decided(found) == ([] if expected is None else [(REVIEW, DUE, expected)])
    if expected is False:
        assert found[0].told and "too late" in found[0].why


def test_only_the_last_of_several_missed_runs_is_looked_at():
    """Three days away: Monday's and Tuesday's reviews are the self-heal's."""
    (found,) = catch_up.plan([AT_REVIEW], gap(ist(12, day=21)), ist(16, 45))
    assert (found.due, found.run) == (DUE, True)


def test_a_job_of_yesterday_is_not_run_after_midnight():
    """It would ask for "today" and work on the wrong day."""
    late = job("data_backup_nightly", 23, 50)
    (found,) = catch_up.plan([late], gap(ist(23, 45)), ist(0, 5, day=24))
    assert (found.run, found.told) == (False, True)
    assert "day is over" in found.why


def test_the_jobs_that_decide_buys_are_caught_up_too_and_the_rest_are_not():
    guest, shelf = job("guest_book_daily", 17), job(SHELF, 17)
    other = job("event_ingest_weekly", 17)
    found = catch_up.plan([guest, shelf, other], gap(ist(16, 55)), ist(17, 5))
    assert decided(found) == [("guest_book_daily", ist(17), True), (SHELF, ist(17), True),
                              ("event_ingest_weekly", ist(17), False)]
    assert [m.told for m in found] == [True, True, False]


def test_every_critical_job_may_be_caught_up():
    jobs = [job(name, 17) for name in settings.WITNESS_CHECKS]
    found = catch_up.plan(jobs, gap(ist(16, 55)), ist(17, 5))
    assert len(found) == 10 and all(m.run for m in found)


def test_a_job_the_deploy_moved_is_judged_by_its_new_time():
    """Old 16:30, ran; new 16:40, not yet run today."""
    moved = job(REVIEW, 16, 40)
    ran = {REVIEW: ist(16, 30, 1)}
    assert decided(catch_up.plan([moved], gap(ist(16, 35), ran), ist(16, 45))) == [
        (REVIEW, ist(16, 40), True)]


def test_a_trigger_that_fails_misses_nothing(caplog):
    class Broken:
        def get_next_fire_time(self, *_):
            raise ValueError("no such day")
    odd = SimpleNamespace(id=REVIEW, misfire_grace_time=HOUR, trigger=Broken())
    assert catch_up.plan([odd], gap(ist(16, 20)), ist(16, 32)) == []


# ---------------------------------------------------------------------------
# A run by hand
# ---------------------------------------------------------------------------

def ran(job_id: str, started: datetime) -> None:
    at = started.astimezone(timezone.utc).isoformat()
    assert log_store.log_job_run(job_id=job_id, status="ok", started_at=at, finished_at=at,
                                 scheduled_for=None, expected=None, produced=None, error_type=None,
                                 note="by hand", deploy_id=None, git_sha=None)


@pytest.mark.parametrize("started, run", [(ist(16, 30), False), (ist(16, 31), False),
                                          (ist(16, 29, 59), True), (ist(16, 31, day=22), True)])
def test_a_run_on_record_since_the_due_time_stands_for_it(started, run):
    ran(REVIEW, started)
    (found,) = catch_up.plan([AT_REVIEW], gap(ist(16, 20)), ist(16, 40))
    assert (found.run, found.told) == (run, True)
    assert run or "by hand" in found.why


def test_another_jobs_run_says_nothing():
    ran("audit_nightly", ist(16, 31))
    (found,) = catch_up.plan([AT_REVIEW], gap(ist(16, 20)), ist(16, 40))
    assert found.run


@pytest.mark.parametrize("job_id, save", [(BRIEF, "save_brief"), (WEEKLY, "save_weekly")])
@pytest.mark.parametrize("stored, run", [("2026-12-23", False), ("2026-12-22", True)])
def test_a_stored_brief_or_weekly_review_of_that_day_stands_for_it(job_id, save, stored, run):
    getattr(PortfolioStore(user_id="u_1"), save)({"date": stored})
    (found,) = catch_up.plan([job(job_id, 8)], gap(ist(7, 55)), ist(8, 5))
    assert found.run is run


def test_a_brief_that_is_stored_but_unreadable_still_stands_for_it():
    path = PortfolioStore(user_id="u_1").save_brief({"date": "2026-12-23"})
    path.write_text("{", encoding="utf-8")
    (found,) = catch_up.plan([job(BRIEF, 8)], gap(ist(7, 55)), ist(8, 5))
    assert not found.run


@pytest.fixture
def screens(tmp_path, monkeypatch):
    """The folder of stored screens, with last week's in it."""
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path / "discovery"))
    folder = screen_mod._screens_dir()

    def store(screen_date: str, text: str) -> None:
        (folder / f"{screen_date}_screen.json").write_text(text, encoding="utf-8")
    store("2026-12-18", '{"screen_date": "2026-12-18", "run_date": "2026-12-19"}')
    return store


def test_a_discovery_run_by_hand_that_day_stands_for_it(screens):
    """The screen is dated by its session, the day before; its run_date counts."""
    at_five = [job(SHELF, 17)], gap(ist(16, 55)), ist(17, 5)
    assert catch_up.plan(*at_five)[0].run is True, "last week's says nothing"
    screens("2026-12-22", '{"screen_date": "2026-12-22", "run_date": "2026-12-23"}')
    assert catch_up.plan(*at_five)[0].run is False


@pytest.mark.parametrize("text", ["{", "[]", '"2026-12-19"'])
def test_a_discovery_screen_that_cannot_be_read_is_no_proof_of_no_run(screens, text):
    screens("2026-12-22", text)
    (found,) = catch_up.plan([job(SHELF, 17)], gap(ist(16, 55)), ist(17, 5))
    assert (found.run, found.told) == (False, True)
    assert "could not be checked" in found.why


def test_when_a_run_by_hand_cannot_be_ruled_out_the_job_is_not_run(monkeypatch):
    def broken(*_a):
        raise OSError("disk I/O error")
    monkeypatch.setattr(log_store, "job_ran_since", broken)
    (found,) = catch_up.plan([AT_REVIEW], gap(ist(16, 20)), ist(16, 40))
    assert (found.run, found.told) == (False, True)
    assert "could not be checked" in found.why


def test_no_run_is_told_from_no_answer(monkeypatch):
    assert log_store.job_ran_since(REVIEW, ist(16, 30)) is False
    monkeypatch.setattr(log_store, "_get_conn", lambda: None)
    with pytest.raises(RuntimeError):
        log_store.job_ran_since(REVIEW, ist(16, 30))


# ---------------------------------------------------------------------------
# The real scheduler
# ---------------------------------------------------------------------------

def a_moment_ago(seconds: int = 3) -> datetime:
    """A due time just passed, on the same IST day as now."""
    while (now := datetime.now(IST)).time().replace(microsecond=0).isoformat() < "00:00:10":
        time.sleep(1)
    return now.replace(microsecond=0) - timedelta(seconds=seconds)


def daily(at: datetime) -> CronTrigger:
    return CronTrigger(hour=at.hour, minute=at.minute, second=at.second, timezone="Asia/Kolkata")


class Running:
    """The product's scheduler with the test's own jobs."""

    def __init__(self) -> None:
        self.scheduler = AutomobileScheduler.__new__(AutomobileScheduler)
        self.scheduler._scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
        self.ran: list[tuple[str, str | None]] = []
        self.first_run = threading.Event()

    def add(self, job_id: str, at: datetime, grace: int = HOUR) -> None:
        def work() -> None:
            self.ran.append((job_id, threading.current_thread().name))
            self.first_run.set()
        self.scheduler._add_job(self.scheduler._scheduler, func=work, trigger=daily(at), id=job_id,
                                misfire_grace_time=grace, coalesce=True)

    def next_run(self, job_id: str) -> datetime:
        return self.scheduler._scheduler.get_job(job_id).next_run_time


@pytest.fixture
def running(monkeypatch):
    monkeypatch.setattr(settings, "SCHEDULER_ENABLED", True)
    made = Running()
    yield made
    if made.scheduler._scheduler.running:       # a job may still be writing its row, and the
        made.scheduler._scheduler.shutdown(wait=True)       # telemetry fixture closes the database


def test_a_missed_job_runs_once_and_every_other_time_stays(running, told):
    due = a_moment_ago()
    later = due + timedelta(minutes=7)
    running.add(REVIEW, due)
    running.add("audit_nightly", later)
    running.add("ledger_cleanup_weekly", due)               # missed, not one that is caught up
    running.scheduler.start(gap(due - timedelta(minutes=5)))
    assert running.first_run.wait(10)
    time.sleep(1.5)
    assert [name for name, _ in running.ran] == [REVIEW]
    (row,) = log_store.job_run_rows(REVIEW)
    assert datetime.fromisoformat(row["scheduled_for"]) == due
    tomorrow = due + timedelta(days=1)
    assert running.next_run(REVIEW) == running.next_run("ledger_cleanup_weekly") == tomorrow
    assert running.next_run("audit_nightly") == later
    assert told == []


def test_a_job_due_while_the_scheduler_starts_is_not_lost(running, monkeypatch):
    """Decided at 16:29:59, started at 16:30:01: the times are the decision's."""
    due = a_moment_ago(1)
    running.add("ledger_cleanup_weekly", due)
    monkeypatch.setattr(catch_up, "_now", lambda: due - timedelta(seconds=1))
    running.scheduler.start(gap(due - timedelta(minutes=5)))
    assert running.first_run.wait(10)


@pytest.mark.parametrize("why", ["no gap", "switched off"])
def test_without_a_gap_or_with_the_switch_off_nothing_is_caught_up(running, told, monkeypatch, why):
    due = a_moment_ago()
    running.add(REVIEW, due)
    if why == "switched off":
        monkeypatch.setattr(settings, "SCHEDULER_CATCH_UP_ENABLED", False)
    running.scheduler.start(None if why == "no gap" else gap(due - timedelta(minutes=5)))
    assert running.scheduler.alive()
    assert running.next_run(REVIEW) == due + timedelta(days=1)
    assert (running.ran, told) == ([], [])


def test_the_scheduler_starts_when_the_catch_up_breaks(running, monkeypatch, caplog):
    due = a_moment_ago()
    running.add(REVIEW, due)
    monkeypatch.setattr(catch_up, "plan", lambda *_a: 1 / 0)
    running.scheduler.start(gap(due - timedelta(minutes=5)))
    assert running.scheduler.alive()
    assert running.next_run(REVIEW) == due + timedelta(days=1)
    assert any(r.levelno == logging.ERROR and "catch" in r.getMessage() for r in caplog.records)


def test_nothing_is_told_when_the_scheduler_did_not_start(running, told, monkeypatch):
    """It is tried again in 5 seconds, with the same gap."""
    due = a_moment_ago()
    running.add(REVIEW, due, grace=61)
    monkeypatch.setattr(running.scheduler._scheduler, "start", lambda: 1 / 0)
    running.scheduler.start(gap(due - timedelta(minutes=5)))
    assert told == []


def test_the_owner_is_told_of_what_was_not_run_and_of_what_was_cut(running, told):
    due = a_moment_ago(5)
    running.add(REVIEW, due, grace=62)                      # more than 2 s late: too late
    running.add("ledger_cleanup_weekly", due, grace=62)     # missed too, and only logged
    cut = {BRIEF: due - timedelta(minutes=9), "ledger_cleanup_weekly": due}
    running.scheduler.start(gap(due - timedelta(minutes=5), cut, cut))
    assert running.ran == []
    assert [(e.kind, e.severity) for e in told] == [
        (f"job_missed_{REVIEW}", "critical"), (f"job_cut_{BRIEF}", "critical")]


def test_no_job_can_be_late_for_one_run_and_early_for_the_next():
    """One start per due time rests on it: over a year, each job's grace and the
    wrapper's minute end before its next run."""
    jobs = AutomobileScheduler()._scheduler.get_jobs()
    assert len(jobs) >= 25
    for each in jobs:
        fire = each.trigger.get_next_fire_time(None, ist(0, day=1))
        for _ in range(60):
            following = each.trigger.get_next_fire_time(fire, fire + timedelta(microseconds=1))
            if following is None:
                break
            assert timedelta(seconds=each.misfire_grace_time + 60) < following - fire, each.id
            fire = following


# ---------------------------------------------------------------------------
# The brief is sent once
# ---------------------------------------------------------------------------

DAY = date(2026, 12, 23)


@pytest.fixture
def briefs(tmp_path, monkeypatch):
    """The real run, the real deliver() and the real outbox. Each build has
    other words, as a real one has. Returns the messages that wait there."""
    monkeypatch.setattr(atlas_store, "_DB_PATH", tmp_path / "atlas.db")
    monkeypatch.setattr(atlas_store, "_conn_holder", {"conn": None})
    atlas_store._reset_for_tests()
    monkeypatch.setenv("ATLAS_ENABLED", "true")
    for name in ("DELIVERY_ENABLED", "DELIVERY_PUSH_ENABLED"):
        monkeypatch.setattr(settings, name, True)
    for name in ("send_push_result", "send_email_result"):
        monkeypatch.setattr(channels, name, lambda *a, **k: pytest.fail("a real transport"))
    conn = atlas_store._get_conn()
    conn.execute("INSERT INTO users (user_id, email, pw_hash, created_at, consent_at)"
                 " VALUES ('u_1','u1@example.invalid','h','2026-01-01','2026-01-01')")
    conn.commit()
    built = iter(range(1, 100))
    monkeypatch.setattr(brief_mod, "active_user_ids", lambda: ["u_1"])
    monkeypatch.setattr(brief_mod, "_before_the_open", lambda on: {})
    monkeypatch.setattr(brief_mod, "is_trading_day", lambda on: True)
    monkeypatch.setattr(settings, "DELIVERY_BRIEF_HTML_ENABLED", False)
    monkeypatch.setattr(brief_mod, "build_morning_brief", lambda user, on, **_k: {
        "date": on.isoformat(), "lockin_flags": [], "words": f"Nifty 24,{next(built)}00"})
    monkeypatch.setattr(brief_mod, "render_brief_text", lambda brief: brief["words"])
    yield lambda: [r["payload_ref"] for r in conn.execute("SELECT payload_ref FROM outbox")]
    atlas_store._reset_for_tests()


def test_the_outbox_alone_would_send_a_second_brief(briefs):
    """Why the catch-up may not lean on it: its key holds the message's words."""
    for _ in range(2):
        brief_mod.run_morning_brief(DAY)
    assert len(briefs()) == 2


def test_a_brief_sent_just_before_the_app_was_killed_is_not_sent_again(briefs, monkeypatch):
    box = Machine()
    monkeypatch.setattr(bo, "_utc_now", lambda: ist(7, 58) + timedelta(seconds=box.now - 1000))
    first = Worker(box).starts()
    first.looks()
    left = {}

    def the_job() -> dict:
        done = brief_mod.run_morning_brief(DAY)
        left["record"] = bo.RECORD_PATH.read_text(encoding="utf-8")     # the disk at the kill
        return done
    at_eight = job(BRIEF, 8, grace=1800)
    assert bo.job_started(BRIEF, ist(8, 0, 1).isoformat(), ist(8).isoformat())
    the_job()
    assert len(briefs()) == 1
    first.dies()
    bo.RECORD_PATH.write_text(left["record"], encoding="utf-8")
    assert log_store.job_run_rows(BRIEF) == [], "no row says that it ran"

    box.now += 480
    Worker(box, deploy="d2").starts()
    assert catch_up.plan([at_eight], bo.gap(), ist(8, 6)) == []
    again = job_runs.RecordedJob(BRIEF, the_job, at_eight.trigger, 1800)
    monkeypatch.setattr(job_runs, "latest_fire_time", lambda *_a: ist(8))
    again()                                                             # and were it started anyway
    assert len(briefs()) == 1


def test_a_brief_sent_by_hand_is_not_sent_again(briefs):
    """The app was away at 08:00; at 08:04 the owner sent it by hand; the
    scheduler came back at 08:05. No start is on record."""
    brief_mod.run_morning_brief(DAY)
    (found,) = catch_up.plan([job(BRIEF, 8, grace=1800)], gap(ist(7, 55)), ist(8, 5))
    assert (found.run, len(briefs())) == (False, 1)


# ---------------------------------------------------------------------------
# What the owner reads
# ---------------------------------------------------------------------------

def test_the_messages_say_what_when_and_why(told):
    ops_alerts.alert_jobs_not_run(
        [{"job": REVIEW, "due": DUE.isoformat(), "why": "it is too late"}],
        {BRIEF: ist(8, 0, 2).isoformat()})
    missed, cut = told
    assert "rl_daily_review was due at 16:30 IST 23 Dec" in missed.headline
    assert "it is too late" in missed.headline
    assert "morning_brief started at 08:00 IST 23 Dec and was cut" in cut.headline
    assert "not repeated" in cut.headline
    assert missed.next_step and cut.next_step
    for event in told:
        assert event.headline in event.message and event.next_step in event.message


def test_a_message_that_cannot_be_sent_is_a_log_line(monkeypatch, caplog):
    monkeypatch.setattr(ops_alerts, "_dispatch", lambda send, name="": send())
    monkeypatch.setattr(alerts, "emit_owner_alerts", lambda *_a, **_k: 1 / 0)
    ops_alerts.alert_jobs_not_run([{"job": REVIEW, "due": DUE.isoformat(), "why": "x"}], {})
    assert any(r.levelno == logging.WARNING for r in caplog.records)


def test_the_loss_messages_promise_what_the_catch_up_does(told, monkeypatch):
    died = {"kind": "owner_died", "count": 1, "jobs": {}, "last_seen": None, "at": DUE.isoformat()}
    back = {"kind": "scheduler_stopped", "back": True, "told_down": False, "jobs": {},
            "last_seen": None, "at": DUE.isoformat()}
    for notice in (died, back):
        ops_alerts.alert_background_lost(notice)
    monkeypatch.setattr(settings, "SCHEDULER_CATCH_UP_ENABLED", False)
    for notice in (died, back):
        ops_alerts.alert_background_lost(notice)
    on, off = told[:2], told[2:]
    assert all("runs now or you are told" in e.next_step for e in on)
    assert "A run that was cut is not repeated" in on[0].next_step
    assert all("due in between" in e.next_step and "not repeated" in e.next_step for e in off)
