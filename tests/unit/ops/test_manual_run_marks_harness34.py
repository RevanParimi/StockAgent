"""A run started by hand holds a push (HARNESS-34).

The job runs of the scheduler are in the background owner's record. A run a person starts over the API,
and the start-up self-heal, are in no record, so each leaves a mark while it goes
(core/ops/background_owner.py `manual_run`) that the push check's probe reads in the running app. What
must hold: the mark is there while the work runs and gone after it, however it ends; a mark that cannot
be written stops nothing; and every hand-started run leaves one.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import socket
import subprocess
import sys
import threading
from datetime import date
from pathlib import Path

import pytest
from fastapi import BackgroundTasks

from core.ops import background_owner as bo

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("push_window", ROOT / "scripts" / "ci" / "push_window.py")
window = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(window)


def _marks() -> list[dict]:
    folder = bo.RECORD_PATH.parent / "manual_runs"
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


def _kinds() -> list[str]:
    return sorted(m["kind"] for m in _marks())


@pytest.fixture(autouse=True)
def own_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(bo, "RECORD_PATH", tmp_path / "data" / "ops" / "background_owner.json")
    return tmp_path


def test_the_mark_is_there_while_the_work_runs_and_gone_after():
    with bo.manual_run("review"):
        [mark] = _marks()
        assert mark["kind"] == "review" and mark["pid"] == os.getpid() and mark["host"] == socket.gethostname()
        assert mark["started_at"].endswith("+00:00")
        if os.path.exists("/proc"):         # it tells this process from a later one with its number
            stat = Path("/proc/self/stat").read_text()
            assert mark["born"] == int(stat.rsplit(")", 1)[1].split()[19])
    assert _marks() == []


def test_two_runs_at_once_keep_two_marks():
    with bo.manual_run("review"):
        with bo.manual_run("review"):
            assert _kinds() == ["review", "review"]
        assert _kinds() == ["review"]
    assert _marks() == []


def test_the_mark_goes_when_the_work_fails_and_the_error_comes_through():
    with pytest.raises(ValueError):
        with bo.manual_run("forecast"):
            raise ValueError("boom")
    assert _marks() == []


def test_a_mark_that_cannot_be_written_stops_nothing(monkeypatch, caplog):
    def full_disk(*args, **kwargs):
        raise OSError("no space")
    monkeypatch.setattr(bo, "atomic_write_json", full_disk)
    done = []
    with bo.manual_run("review"):
        done.append(1)
    assert done == [1] and "review" in caplog.text


def test_as_a_decorator_it_marks_every_call():
    seen = []

    @bo.manual_run("discovery")
    def work(x):
        seen.append(_kinds())
        return x

    assert work(1) == 1 and work(2) == 2
    assert seen == [["discovery"], ["discovery"]] and _marks() == []


def test_the_push_check_sees_the_mark_the_app_writes(tmp_path):
    """The writer and the reader together: the probe runs in the folder the app writes to."""
    with bo.manual_run("advisor"):
        done = subprocess.run([sys.executable, "-I", "-c", window.PROBE], cwd=tmp_path, capture_output=True,
                              text=True, timeout=60, env={**os.environ, "PORT": "1"})
    assert done.returncode == 0, done.stderr
    line = next(l for l in done.stdout.splitlines() if l.startswith("PUSH_JSON "))
    assert json.loads(line[len("PUSH_JSON "):])["manual"] == ["advisor"]


# --- every hand-started run leaves a mark -------------------------------------------------------------

@pytest.fixture
def seen():
    return []


def _spy(seen, result=None):
    def work(*args, **kwargs):
        seen.append(_kinds())
        return result
    return work


def _run(tasks: BackgroundTasks) -> None:
    asyncio.run(tasks())


def test_a_review_started_by_hand(seen, monkeypatch):
    """The reviews and the portfolio pipeline after them are one marked run."""
    from services.api.routes import scheduler_api
    from services.scheduler.python import review_runs
    monkeypatch.setattr(scheduler_api, "_run_reviews", _spy(seen, []))
    monkeypatch.setattr(scheduler_api, "run_post_review_pipeline", _spy(seen, {}))
    monkeypatch.setattr(review_runs, "record_manual_reviews", _spy(seen))
    asyncio.run(scheduler_api._review_task([], [date(2026, 12, 1)]))
    assert seen == [["review"]] * 3 and _marks() == []


def test_a_forecast_started_by_hand(seen, monkeypatch):
    from services.api.routes import scheduler_api
    monkeypatch.setattr(scheduler_api, "_run_forecasts", _spy(seen, []))
    asyncio.run(scheduler_api._forecast_task([]))
    assert seen == [["forecast"]] and _marks() == []


def test_the_advisor_run_started_by_hand(seen, monkeypatch):
    from services.api.routes import portfolio_api
    monkeypatch.setattr(portfolio_api, "run_post_review_pipeline", _spy(seen, {}))
    tasks = BackgroundTasks()
    asyncio.run(portfolio_api.run_advisor(tasks, review_date="2026-12-01", _owner={}))
    _run(tasks)
    assert seen == [["advisor"]] and _marks() == []


def test_a_discovery_cycle_started_by_hand(seen, monkeypatch):
    from services.api.routes import discovery_api
    monkeypatch.setattr(discovery_api, "run_discovery_cycle", _spy(seen))
    tasks = BackgroundTasks()
    asyncio.run(discovery_api.trigger_run(tasks, _owner={}))
    _run(tasks)
    assert seen == [["discovery"]] and _marks() == []


@pytest.mark.parametrize("route, target, kind", [
    ("run_brief_now", "run_morning_brief", "brief"),
    ("run_weekly_now", "run_weekly_review", "weekly review"),
])
def test_a_delivery_started_by_hand(route, target, kind, seen, monkeypatch):
    from services.api.routes import delivery_api
    monkeypatch.setattr(delivery_api, target, _spy(seen))
    tasks = BackgroundTasks()
    asyncio.run(getattr(delivery_api, route)(tasks, on="2026-12-01", _owner={}))
    _run(tasks)
    assert seen == [[kind]] and _marks() == []


def test_an_audit_backfill(seen, monkeypatch):
    from services.api.routes import audit_api
    monkeypatch.setattr(audit_api, "grade_due", _spy(seen, {}))
    asyncio.run(audit_api.audit_backfill(user={"user_id": "u"}))
    assert seen == [["audit backfill"]] and _marks() == []


def test_an_envelope_made_for_a_new_stock(seen, monkeypatch):
    from core.intelligence.rl.workflows import generate_forecast as module
    from services.api.routes import ui_data
    monkeypatch.setattr(module, "generate_forecast", _spy(seen))
    asyncio.run(ui_data._generate_envelope_for_new_ticker("MARUTI", "automobile"))
    assert seen == [["envelope"]] and _marks() == []


def test_the_self_heal(seen, monkeypatch):
    from services.api import log_buffer, server
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    monkeypatch.setattr(log_buffer, "get_active_tickers_with_sector", _spy(seen, []))
    thread = threading.Thread(target=server._self_heal_rl)
    thread.start()
    thread.join(timeout=60)
    assert seen == [["self-heal"]] and _marks() == []
