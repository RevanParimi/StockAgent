"""tests/unit/test_tavily_limit_fix096.py — FIX-096 (B-271).

The counter's Tavily limit was 1,000 while it counts searches, and every search
the app makes is "advanced", 2 credits: the free plan is 500 searches. At 406
searches the logs said 594 were left when 94 were. The limit is now the
watchdog's own setting, `watchdog.degradation.monthly_budget.tavily`.
"""
from __future__ import annotations

import importlib
import json
import logging

import pytest

import backend.shared.config.settings.loader as loader_mod
import services.data.stores.api_usage as au
from core.ops.watchdog import checks as C


@pytest.fixture
def start(tmp_path, monkeypatch):
    """Start the counter as the app does: the settings and the variables are read
    once, at import. The month's file holds 406 Tavily searches."""
    monkeypatch.delenv("TAVILY_MONTHLY_LIMIT", raising=False)
    monkeypatch.delenv("SERPER_MONTHLY_LIMIT", raising=False)

    def _start(budget: dict | None = None, **env: str):
        if budget is not None:
            monkeypatch.setitem(loader_mod._YAML["watchdog"]["degradation"],
                                "monthly_budget", budget)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        importlib.reload(au)
        monkeypatch.setattr(au, "_USAGE_FILE", tmp_path / "api_usage.json")
        monkeypatch.setattr(au, "_EVENTS_FILE", tmp_path / "api_usage_events.jsonl")
        (tmp_path / "api_usage.json").write_text(json.dumps(
            {"month": au._current_month(), "tavily": {"calls": 406}, "serper": {"calls": 10}}),
            encoding="utf-8")
        return au

    yield _start
    monkeypatch.undo()
    importlib.reload(au)


def test_at_406_searches_94_are_left(start):
    tavily = start().get_usage()["tavily"]
    assert (tavily["limit"], tavily["remaining"], tavily["pct_used"]) == (500, 94, 81.2)


@pytest.mark.parametrize("budget,left,watchdog", [(1000, 594, "satisfied"),
                                                  (450, 44, "pending")])
def test_the_setting_moves_the_counter_and_the_watchdog_together(start, budget, left, watchdog):
    tavily = start({"tavily": budget, "serper": 0}).get_usage()["tavily"]
    assert (tavily["limit"], tavily["remaining"]) == (budget, left)
    assert C.run_check("api_budget_within").state == watchdog


def test_the_environment_still_wins(start):
    assert start(TAVILY_MONTHLY_LIMIT="2000").get_usage()["tavily"]["limit"] == 2000


def test_no_budget_set_is_the_free_plans_500(start):
    assert start({"serper": 0}).get_usage()["tavily"]["limit"] == 500


def test_serpers_limit_is_its_own(start):
    """Serper is a prepaid pack: the watchdog's 0 for it is not the counter's limit."""
    assert start().get_usage()["serper"]["limit"] == 2500
    assert start(SERPER_MONTHLY_LIMIT="40000").get_usage()["serper"]["limit"] == 40000


def test_the_log_lines_say_500(start, caplog):
    counter = start()
    with caplog.at_level(logging.INFO, logger=counter.logger.name):
        counter.log_boot_state()
        counter.log_run_api_usage(run_id="r1", ticker="MARUTI", before={})
    assert "tavily=406/500" in caplog.text
    assert "Tavily: 406/500 (81.2%)" in caplog.text
