"""ALERT-1 items 3, 4 and 6 (and B-300): ordinary events are not warnings, so
they neither fill the error backlog nor read as new kinds of warning."""
import logging
from datetime import date, datetime, timedelta

import pytest


def _records(caplog, text):
    return [r for r in caplog.records if text in r.getMessage()]


# -- item 3: the learning steps ------------------------------------------------

def test_a_bias_penalty_is_an_ordinary_learning_step(monkeypatch, caplog):
    from core.intelligence.rl.agents.weight_adapter import WeightAdapter
    from core.schemas.feedback import AgentAccuracy, DailyFeedbackLog

    monkeypatch.setattr(WeightAdapter, "_compute_bias_score", lambda self, *a: 1.0)
    log = DailyFeedbackLog(ticker="TESTZERO", sector="automobile",
                           cycle_id="TESTZERO_2026-08", entries=[])
    with caplog.at_level(logging.DEBUG):
        deltas = WeightAdapter()._compute_deltas(
            accuracy={"risk_macro": AgentAccuracy(direction_hits=1, total=7,
                                                  calibration_hits=1,
                                                  calibration_total=7)},
            feedback_log=log, todays_primary_miss="risk_macro",
            todays_miss_type="direction_miss",
            agents=["pattern_analysis", "risk_macro"],
            current_weights={"pattern_analysis": 0.5, "risk_macro": 0.5})
    assert deltas["risk_macro"] < 0
    [line] = _records(caplog, "bias_score=1.00")
    assert line.levelno == logging.INFO


def test_a_reforecast_at_the_monthly_cap_is_not_a_warning(tmp_path, monkeypatch, caplog):
    from core.intelligence.rl.workflows import generate_forecast as gf
    from tests.unit.intelligence.rl.test_decision_gate_learning_sa003 import _seed_envelope
    from tests.unit.intelligence.rl.test_shock_path import SECTOR, TICKER

    today = date.today()
    store = _seed_envelope(tmp_path, today)
    cycle = store.cycle_id_for(today)
    env = store.load_envelope(cycle)
    env.reforecast_count = 2
    store.save_envelope(env)
    monkeypatch.setattr(gf.settings, "PREDICTION_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(gf.settings, "RL_REFORECAST_ENABLED", True)
    monkeypatch.setattr(gf.settings, "RL_REFORECAST_MAX_PER_MONTH", 2)

    with caplog.at_level(logging.DEBUG):
        assert gf.regenerate_envelope(ticker=TICKER, sector=SECTOR, review_date=today,
                                      reason="t", trigger="external_shock") is None
    [line] = _records(caplog, "reforecast cap reached")
    assert line.levelno == logging.INFO


# -- item 4: data health -------------------------------------------------------

@pytest.mark.parametrize("health,level", [("degraded", logging.INFO),
                                          ("hollow", logging.WARNING),
                                          ("ok", logging.INFO)])
def test_only_a_hollow_run_warns(monkeypatch, caplog, health, level):
    from services.data.stores import data_health as dh

    row = {"run_id": "r", "ticker": "T", "sector": "s", "sections": {}, "live": 1,
           "degraded": 0, "empty": 0, "not_applicable": 0, "dimensions_expected": 1,
           "dimensions_scored": 1, "dimensions_missing": [], "api_calls": {},
           "health": health, "contract_version": 2, "section_provenance": {},
           "stale": 0, "fallback": 0, "unverified": 0, "essential_unusable": {},
           "health_reasons": []}
    monkeypatch.setattr(dh, "build_record", lambda **kw: dict(row))
    monkeypatch.setattr(dh, "_append", lambda record: None)
    with caplog.at_level(logging.DEBUG, logger=dh.logger.name):
        dh.record_data_health(run_id="r", ticker="T", sector="s", section_status={},
                              api_calls={}, dimensions_expected=[], dimensions_missing=[])
    [line] = _records(caplog, f"s/T {health}")
    assert line.levelno == level


# -- item 4: one NSE timeout ---------------------------------------------------

class _ScriptedNse:
    """The client; each prefetch's first call raises the next scripted error."""

    def __init__(self, errors):
        self.errors = errors

    def __call__(self, download_folder=None, **kw):
        return self

    def announcements(self, **kw):
        error = self.errors.pop(0)
        if error is not None:
            raise error
        return []

    def boardMeetings(self, **kw):
        return []

    def actions(self, **kw):
        return []

    def exit(self):
        pass


class ReadTimeout(Exception):
    """requests' class is named this; it is not a TimeoutError."""


def test_one_nse_timeout_is_not_a_warning_and_a_second_in_a_row_is(monkeypatch, caplog):
    import nse

    from services.data.fetchers import nse_announcements as na

    monkeypatch.setattr(na, "_timeouts_in_a_row", 0)
    monkeypatch.setattr(na.time, "sleep", lambda s: None)
    monkeypatch.setattr(nse, "NSE", _ScriptedNse(
        [ReadTimeout("t"), ReadTimeout("t"), None, ReadTimeout("t"), ValueError("bad")]))
    levels = []
    with caplog.at_level(logging.DEBUG, logger=na.logger.name):
        for _ in range(5):
            caplog.clear()
            na.prefetch_nse_data("MARUTI")
            levels += [r.levelno for r in _records(caplog, "prefetch failed")]
    assert levels == [logging.INFO, logging.WARNING, logging.INFO, logging.WARNING]


def test_the_timeout_the_nse_library_raises_is_one_too(monkeypatch, caplog):
    """nse/NSE.py turns its request's timeout into a plain TimeoutError."""
    import nse

    from services.data.fetchers import nse_announcements as na

    monkeypatch.setattr(na, "_timeouts_in_a_row", 0)
    monkeypatch.setattr(na.time, "sleep", lambda s: None)
    monkeypatch.setattr(nse, "NSE", _ScriptedNse([TimeoutError("t"), TimeoutError("t")]))
    levels = []
    with caplog.at_level(logging.DEBUG, logger=na.logger.name):
        for _ in range(2):
            caplog.clear()
            na.prefetch_nse_data("MARUTI")
            levels += [r.levelno for r in _records(caplog, "prefetch failed")]
    assert levels == [logging.INFO, logging.WARNING]


# -- item 6: malformed miss factors --------------------------------------------

def test_a_dropped_miss_factor_is_counted_not_warned(tmp_path, monkeypatch, caplog):
    from core.intelligence.rl.agents import feedback_agent as fa
    from core.schemas.feedback import FeedbackAgentOutput, LearningLedger

    monkeypatch.setattr(fa, "_MISS_FACTOR_LOG", tmp_path / "miss_factors.jsonl")
    ledger = LearningLedger(ticker="T", sector="automobile", last_updated="2026-12-01")
    output = FeedbackAgentOutput(primary_miss_agent="risk_macro",
                                 missed_factors=["crude oil spike", "Error: 429!", "rupee"])
    with caplog.at_level(logging.DEBUG, logger=fa.logger.name):
        object.__new__(fa.FeedbackAgent).merge_lessons_into_ledger(output, ledger)
    [line] = _records(caplog, "Dropping malformed miss factor")
    assert line.levelno == logging.INFO
    assert fa.miss_factor_counts(date.today()) == {"kept": 2, "dropped": 1}
    assert fa.miss_factor_counts(date.today() + timedelta(days=8)) == {"kept": 0, "dropped": 0}


def test_the_sunday_report_gives_the_drop_rate():
    from core.ops.watchdog import report as wr

    base = {"headline": "H", "counts": {"failed": 0, "past_deadline": 0}, "watches": []}
    text = wr._message(base | {"miss_factors": {"kept": 243, "dropped": 57}},
                       date(2026, 12, 20)).status
    assert "Miss factors dropped in 7 days: 57 of 300 (19%)" in text
    assert "Miss factors" not in wr._message(base, date(2026, 12, 20)).status
    quiet = base | {"miss_factors": {"kept": 0, "dropped": 0}}
    assert "Miss factors" not in wr._message(quiet, date(2026, 12, 20)).status


def test_an_unreadable_miss_factor_log_counts_nothing(tmp_path, monkeypatch):
    from core.intelligence.rl.agents import feedback_agent as fa

    path = tmp_path / "miss_factors.jsonl"
    path.write_text('not json\n{"date": "2026-12-20", "kept": 1, "dropped": 2}\n[]\n',
                    encoding="utf-8")
    monkeypatch.setattr(fa, "_MISS_FACTOR_LOG", path)
    assert fa.miss_factor_counts(date(2026, 12, 20)) == {"kept": 1, "dropped": 2}


# -- B-300: an IPO's first morning ---------------------------------------------

def _issue(symbol, start):
    return {"symbol": symbol, "issue_start": start, "issue_end": "2026-12-30",
            "listing_date": "", "qib_x": None, "retail_x": None, "total_x": None,
            "total_x_nse_only": False}


@pytest.mark.parametrize("now,asked", [
    ("2026-12-21T08:00", ["SECOND_DAY"]),
    ("2026-12-21T09:59", ["SECOND_DAY"]),
    ("2026-12-21T10:00", ["FIRST_DAY", "SECOND_DAY"]),
])
def test_the_book_is_not_asked_before_it_opens(monkeypatch, now, asked):
    from services.data.fetchers import ipo as ipo_mod

    seen = []
    monkeypatch.setattr(ipo_mod, "fetch_bid_ladder", lambda s, *_: seen.append(s))
    monkeypatch.setattr(ipo_mod, "_ist_now", lambda: datetime.fromisoformat(now))
    counts = ipo_mod._enrich_open_issues(
        [_issue("FIRST_DAY", "2026-12-21"), _issue("SECOND_DAY", "2026-12-18")],
        date(2026, 12, 21))
    assert seen == asked and counts["attempted"] == len(asked)
