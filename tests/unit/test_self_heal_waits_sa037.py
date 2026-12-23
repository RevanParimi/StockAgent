"""SA-037: the self-heal and a caught-up review do not work on one stock at the
same time (services/api/server.py, _self_heal_rl).

A review that is caught up starts with the app, as the self-heal does. Both
review missing sessions, so side by side they would review one stock twice
(B-138). The self-heal waits before each stock while the daily review or the
monthly forecast runs, and reads the stock's log only after that.
"""
from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from core.intelligence.rl.stores import prediction_store
from core.ops import background_owner
from services.api import log_buffer, server


@pytest.fixture
def heal(monkeypatch):
    """The real loop over two stocks whose log is up to date; what it did, in
    order. `busy`: how many times each question is answered "it runs"."""
    done: list[str] = []
    busy = {"left": 0}

    class Store:
        def __init__(self, ticker, sector):
            self.ticker = ticker

        def current_cycle_id(self):
            return "2026-12"

        def load_envelope(self, _cycle):
            return SimpleNamespace(daily_forecasts=[], base_close=1.0)

        def load_feedback_log(self, _cycle):
            done.append(f"log {self.ticker}")
            return SimpleNamespace(entries=[])

    def running(*jobs):
        assert set(jobs) == {"rl_daily_review", "rl_monthly_forecast"}
        busy["left"] -= 1
        return busy["left"] >= 0
    monkeypatch.setattr(prediction_store, "PredictionStore", Store)
    monkeypatch.setattr("core.intelligence.rl.nse_calendar.is_trading_day", lambda _d: False)
    monkeypatch.setattr(log_buffer, "get_active_tickers_with_sector", lambda: [
        {"sym": "AAA", "sector": "automobile"}, {"sym": "BBB", "sector": "banking"}])
    monkeypatch.setattr(background_owner, "job_running", running)
    monkeypatch.setattr(time, "sleep", lambda seconds: done.append(f"wait {seconds:g}"))
    return done, busy


def test_it_waits_while_the_review_runs_and_then_reads_the_log(heal):
    done, busy = heal
    busy["left"] = 3
    server._self_heal_rl()
    assert done == ["wait 10", "wait 30", "wait 30", "wait 30", "log AAA", "log BBB"]


def test_it_asks_before_every_stock(heal, monkeypatch):
    """The 16:30 review may begin while the first stock is healed."""
    done, _busy = heal
    answers = iter([False, True, False])
    monkeypatch.setattr(background_owner, "job_running", lambda *_jobs: next(answers))
    server._self_heal_rl()
    assert done == ["wait 10", "log AAA", "wait 30", "log BBB"]


def test_the_scheduler_is_started_before_the_self_heal(monkeypatch):
    """So that a caught-up review is on record when the self-heal first asks."""
    order: list[str] = []
    monkeypatch.setattr(server, "_start_scheduler",
                        lambda: (time.sleep(0.2), order.append("scheduler")))
    monkeypatch.setattr(server, "_self_heal_rl", lambda: order.append("self-heal"))
    monkeypatch.setattr("core.intelligence.rl.nse_calendar.reload_holidays", lambda: None)
    monkeypatch.setattr("core.delivery.outbox.start_outbox_drainer", lambda: None)
    server._start_background_work(True)
    for thread in server.threading.enumerate():
        if thread.name == "rl-self-heal":
            thread.join(5)
    assert order == ["scheduler", "self-heal"]


def test_a_new_scheduler_is_given_the_gap(monkeypatch):
    given = []
    gap = object()
    monkeypatch.setattr(background_owner, "gap", lambda: gap)
    monkeypatch.setattr(server, "_scheduler_instance", None)
    monkeypatch.setattr(server, "_get_scheduler", lambda: SimpleNamespace(start=given.append))
    server._start_scheduler()
    assert given == [gap]
