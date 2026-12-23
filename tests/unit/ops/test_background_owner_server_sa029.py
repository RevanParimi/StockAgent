"""SA-029, the real application's start and stop (services/api/server.py):

- a worker that did not get the lock serves, watches, and starts no scheduler;
- the worker that got it runs a real scheduler and says so in its record; a
  stop closes the record and the scheduler;
- a takeover runs the same duties as a start-up, on the holidays of today;
- a scheduler whose thread died in a living worker is replaced by a new one;
- production without its volume is an ERROR; the start-up calendar check looks
  at the file the calendar reads, wherever the app was started.

The process test beside this one kills a worker; here the duties are the app's.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.delivery import ops_alerts, outbox
from core.intelligence.rl import calendar_updater, nse_calendar
from core.ops import background_owner, readiness
from services.api import server
from services.data.stores import chat_session_store, user_store

RECORD = Path("data") / "ops" / "background_owner.json"


@pytest.fixture(autouse=True)
def _fresh_worker(monkeypatch):
    monkeypatch.setattr(background_owner, "_here", None)
    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS", nse_calendar._NSE_HOLIDAYS)
    monkeypatch.setattr(server, "_background", None)
    monkeypatch.setattr(server, "_scheduler_instance", None)
    monkeypatch.setattr(server, "_readiness", readiness.Readiness(
        stopping=server._is_stopping, needs_volume=lambda: False))
    Path("data").mkdir(exist_ok=True)


def test_a_worker_without_the_lock_serves_and_starts_nothing(api_worker_app):
    with TestClient(api_worker_app) as client:
        answer = client.get("/ready")
        assert (answer.status_code, answer.json()["status"]) == (200, "ready")
        assert server._background.is_owner is False
        assert server._scheduler_instance is None
    assert server._background.stopping and not RECORD.exists()


def test_the_worker_with_the_lock_runs_the_scheduler_until_the_app_stops(monkeypatch):
    for name in ("_ensure_calendar_file", "_self_heal_rl"):
        monkeypatch.setattr(server, name, lambda: None)
    monkeypatch.setattr(server, "_acquire_singleton_lock", lambda: True)
    monkeypatch.setattr(settings, "SCHEDULER_ENABLED", True)
    with TestClient(server.app) as client:
        record = json.loads(RECORD.read_text(encoding="utf-8"))
        assert (record["scheduler"], record["stopped_at"]) == ("running", None)
        assert server._scheduler_instance.alive()
        assert client.get("/ready").json() == {"status": "ready", "background": "running"}
    assert json.loads(RECORD.read_text(encoding="utf-8"))["stopped_at"]
    assert not server._scheduler_instance.alive()


# ---------------------------------------------------------------------------
# The takeover
# ---------------------------------------------------------------------------

DUTIES = ["chat sweep", "holidays", "outbox sender", "scheduler", "self-heal", "session sweep"]


@pytest.fixture
def duties(monkeypatch):
    """Each duty only notes that it ran. The scheduler's note makes it "run"."""
    done: list[str] = []

    def note(name: str, answer=None):
        return lambda *_a, **_kw: (done.append(name), answer)[1]
    monkeypatch.setattr(nse_calendar, "reload_holidays", note("holidays"))
    monkeypatch.setattr(server, "_self_heal_rl", note("self-heal"))
    monkeypatch.setattr(server, "_start_scheduler", note("scheduler"))
    monkeypatch.setattr(server, "_scheduler_state",
                        lambda: "running" if "scheduler" in done else "stopped")
    monkeypatch.setattr(chat_session_store, "sweep_expired", note("chat sweep"))
    monkeypatch.setattr(user_store, "sweep_expired_sessions", note("session sweep", 0))
    monkeypatch.setattr(outbox, "start_outbox_drainer", note("outbox sender"))
    monkeypatch.setattr(server, "_ensure_calendar_file", lambda: None)
    return done


def _heal_thread_is_done() -> None:
    for thread in server.threading.enumerate():
        if thread.name == "rl-self-heal":
            thread.join(5)


def test_a_takeover_runs_the_same_duties_as_a_start_up(duties, monkeypatch):
    lock = {"free": True}
    monkeypatch.setattr(server, "_acquire_singleton_lock", lambda: lock["free"])
    told = []
    monkeypatch.setattr(ops_alerts, "alert_background_lost", told.append)
    with TestClient(server.app):
        _heal_thread_is_done()
        assert sorted(duties) == DUTIES, "at start-up"
    duties.clear()
    left = json.loads(RECORD.read_text(encoding="utf-8"))
    RECORD.write_text(json.dumps({**left, "stopped_at": None}), encoding="utf-8")   # it was killed

    lock["free"] = False
    with TestClient(server.app):
        assert duties == []
        lock["free"] = True
        server._background.check()
        _heal_thread_is_done()
        assert sorted(duties) == DUTIES, "at the takeover"
    assert [n["kind"] for n in told] == ["owner_died"]


def test_a_takeover_without_the_self_heal_runs_the_other_duties(duties):
    server._start_background_work(False)
    assert sorted(duties) == [d for d in DUTIES if d != "self-heal"]


def test_no_duty_that_fails_keeps_the_next_ones_from_running(duties, monkeypatch):
    def breaks(*_a, **_kw):
        raise RuntimeError("no")
    monkeypatch.setattr(nse_calendar, "reload_holidays", breaks)
    monkeypatch.setattr(chat_session_store, "sweep_expired", breaks)
    monkeypatch.setattr(user_store, "sweep_expired_sessions", breaks)
    server._start_background_work(True)
    _heal_thread_is_done()
    assert sorted(duties) == ["outbox sender", "scheduler", "self-heal"]


def test_a_worker_that_waited_over_new_year_takes_over_with_the_new_holidays(duties, monkeypatch):
    """The 31 December job reloads the calendar in the owner's memory only."""
    monkeypatch.undo()                                      # the real reload
    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS", set())
    for name in ("_self_heal_rl", "_start_scheduler"):
        monkeypatch.setattr(server, name, lambda: None)
    monkeypatch.setattr(outbox, "start_outbox_drainer", lambda: None)
    nse_calendar._HOLIDAY_FILE.parent.mkdir(exist_ok=True)
    nse_calendar._HOLIDAY_FILE.write_text(json.dumps({"2027": ["2027-01-26"]}), encoding="utf-8")
    assert nse_calendar.is_trading_day(date(2027, 1, 26))
    server._start_background_work(False)
    assert not nse_calendar.is_trading_day(date(2027, 1, 26))


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_a_scheduler_whose_thread_died_is_replaced_in_the_same_worker(monkeypatch):
    """APScheduler itself goes on saying "running" then, and no job starts."""
    for name in ("_ensure_calendar_file", "_self_heal_rl"):
        monkeypatch.setattr(server, name, lambda: None)
    monkeypatch.setattr(server, "_acquire_singleton_lock", lambda: True)
    monkeypatch.setattr(settings, "SCHEDULER_ENABLED", True)
    told = []
    monkeypatch.setattr(ops_alerts, "alert_background_lost", told.append)

    def ends() -> None:
        raise SystemExit
    with TestClient(server.app):
        first = server._scheduler_instance
        thread = first._scheduler._thread
        monkeypatch.setattr(first._scheduler, "_process_jobs", ends)
        first._scheduler.wakeup()
        thread.join(5)
        assert first._scheduler.running and not first.alive()
        server._background.check()
        second = server._scheduler_instance
        assert second is not first and second.alive() and not first._scheduler.running
        assert len(second._scheduler.get_jobs()) > 10
    assert [(n["kind"], n["back"]) for n in told] == [("scheduler_stopped", True)]


def test_a_scheduler_that_is_switched_off_is_said_to_be_off(monkeypatch):
    monkeypatch.setattr(settings, "SCHEDULER_ENABLED", False)
    assert server._scheduler_state() == "off"
    monkeypatch.setattr(settings, "SCHEDULER_ENABLED", True)
    assert server._scheduler_state() == "stopped"


# ---------------------------------------------------------------------------
# GET /ready
# ---------------------------------------------------------------------------

def test_a_worker_that_was_asked_to_stop_is_not_ready(api_worker_app):
    with TestClient(api_worker_app) as client:
        assert client.get("/ready").status_code == 200
        server._background.stopping = True
        answer = client.get("/ready")
        assert (answer.status_code, answer.json()["status"]) == (503, "stopping")
        assert answer.headers["cache-control"] == "no-store"
        assert client.get("/health").json()["status"] == "ok", "the process still answers"


def test_production_needs_its_volume_to_be_ready(api_worker_app, monkeypatch):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    assert server._needs_volume() is True
    monkeypatch.setattr(server, "_readiness", readiness.Readiness(
        stopping=server._is_stopping, needs_volume=server._needs_volume))
    # Not entered: production's start-up checks are not what is asked here.
    answer = TestClient(api_worker_app).get("/ready")
    assert (answer.status_code, answer.json()["status"]) == (503, "storage_unusable")
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "staging")
    assert server._needs_volume() is False


# ---------------------------------------------------------------------------
# Start-up checks
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("environment, mounted, errors", [
    ("production", False, 1), ("production", True, 0), ("", False, 0)])
def test_production_without_its_volume_is_an_error(environment, mounted, errors, monkeypatch,
                                                   caplog):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", environment)
    monkeypatch.setattr(os.path, "ismount", lambda _path: mounted)
    server._log_volume_check()
    said = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(said) == errors and all("volume" in r.getMessage() for r in said)


def test_the_calendar_check_looks_at_the_file_the_calendar_reads(monkeypatch, tmp_path):
    """It looked beside the code, while the updater wrote where the app runs."""
    asked = []
    monkeypatch.setattr(calendar_updater, "update_calendar", lambda: asked.append(1) or {})
    monkeypatch.chdir(tmp_path)
    server._ensure_calendar_file()
    assert asked == [1], "no file here: fetched"
    Path("data").mkdir(exist_ok=True)
    Path("data/nse_holidays.json").write_text(json.dumps({str(date.today().year): []}),
                                              encoding="utf-8")
    server._ensure_calendar_file()
    assert asked == [1], "this year's file is here: nothing to fetch"
