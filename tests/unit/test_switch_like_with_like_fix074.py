"""
tests/unit/test_switch_like_with_like_fix074.py
===============================================
FIX-074: a SWITCH compares like with like.

The rule, checked apart from the code that applies it: when a holding is sold,
its money moves into an idea only if the idea's analysis score beats the
holding's own analysis score by 0.15. The holding's forecast confidence is
another figure: each forecast is issued less sure of later days, and the daily
reviews cut it further, so a holding and an idea of the same score differ by
0.15 and more there.

The holding's score is that of its latest usable analysis made before the
review session's close. With a forecast but no such analysis, nothing can be
called stronger and the sale stays in cash. With no forecast at all the old
default (0.5) stands: that choice is PR-048's.

Every gap is worked by hand from the fixture's two scores. The day is Monday
13 July 2026; its close is 15:30 IST, 10:00 UTC.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date

import pytest

import tests.unit.test_sizing_rule_sa050 as sa050
from backend.shared.schemas.discovery import ShelfIdea
from backend.shared.schemas.feedback import DailyForecast, PredictionEnvelope
from core.config import settings
from core.intelligence.rl.algorithms.price_interpolator import (ForecastProfile,
                                                                PriceInterpolator)
from core.intelligence.rl.nse_calendar import is_trading_day
from core.intelligence.rl.stores.prediction_store import PredictionStore
from core.portfolio import exit_shadow
from core.portfolio.advisor import AdvisorSignals, evaluate_switch_candidates
from core.portfolio.guest_reads import GuestReads
from core.portfolio.store import PortfolioStore
from services.data.stores import guest_lane
from services.data.stores.score_store import ScoreStore
from services.data.verdict_store import VerdictStore
from tests.unit.shared.test_decision_gate_sa003 import gate_mode  # noqa: F401 — fixture

MON = sa050.D
HELD, IDEA, IDEA_SCORE = "ACMESOLAR", "NEWPHARMA", 0.9     # the fixture's idea
FRIDAY = "2026-07-10T11:05:00"                 # 16:35 IST, the daily re-analysis
BEFORE_CLOSE, AT_CLOSE = "2026-07-13T09:59:00", "2026-07-13T10:00:00"
JULY = [date(2026, 7, d) for d in range(1, 32) if is_trading_day(date(2026, 7, d))]


@pytest.fixture(autouse=True)
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "SCORE_DB_PATH", str(tmp_path / "scores.db"))
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path / "predictions"))
    monkeypatch.setattr(settings, "ADVISOR_SWITCH_CONVICTION_GAP", 0.15)


def _analysed(score, at=FRIDAY, *, gate="actionable", symbol=HELD, db=None):
    """One analysis in the score history, as the product stores it."""
    ScoreStore(db)
    with sqlite3.connect(db or settings.SCORE_DB_PATH) as conn:
        conn.execute(
            "INSERT INTO score_history (ticker, company_name, run_at, final_score, verdict, "
            "agent_scores, investment_thesis, conviction_drivers, top_risks, report_json) "
            "VALUES (?, ?, ?, ?, 'BUY', '{}', '', '[]', '[]', ?)",
            (symbol, symbol, at, score, json.dumps({"decision_gate": {"status": gate}})))


def _fresh(score):
    """July's forecast as the product issues it from an analysis of `score`,
    at a 2% daily band: the confidence of each day, never revised."""
    path = PriceInterpolator().build_monte_carlo_paths(
        base_close=227.0, n_days=len(JULY), base_confidence=score, n_simulations=500,
        profile=ForecastProfile(monthly_return_pct=1.0, path_shape="linear",
                                confidence_band_daily_pct=2.0, reasoning="", source="static"))
    return [confidence for *_prices, confidence in path]


def _forecast(tmp_path, confidences):
    PredictionStore(HELD, sector="power", base_dir=str(tmp_path / "predictions")).save_envelope(
        PredictionEnvelope(
            ticker=HELD, sector="power", cycle_id=f"{HELD}_2026-07",
            generated_at="2026-07-01T09:00:00", base_close=227.0,
            daily_forecasts=[DailyForecast(day=i + 1, date=d.isoformat(), predicted_close=227.0,
                                           predicted_verdict="BUY", confidence=c,
                                           data_gate="actionable", source_run_id="july")
                             for i, (d, c) in enumerate(zip(JULY, confidences))]))


def _review(tmp_path, monkeypatch, gate_mode, confidences):
    """Monday's review through the real forecast store, score history, advisor,
    pipeline and autopilot. ACMESOLAR is past its 12% stop, so it is sold.
    (its advice, what was bought, its recorded comparison with the idea)"""
    gate_mode("enforce")
    if confidences is not None:
        _forecast(tmp_path, confidences)
    monkeypatch.setattr(sa050, "_NoArtifacts", VerdictStore)
    advice, txns, _ = sa050._pipeline_day(tmp_path, monkeypatch, cand_price=530.0)
    assert ("SELL", HELD, 1000.0) in sa050._sides(txns)      # sold whole, whatever comes next
    book = PortfolioStore(user_id="u", base_dir=str(tmp_path / "pf"))
    [row] = [r for r in book.load_switch_evaluations() if r.origin == HELD]
    return advice[HELD], [t.symbol for t in txns if t.side == "BUY"], row


# ---------------------------------------------------------------------------
# The day's review, from the stored analysis to the trades
# ---------------------------------------------------------------------------

def test_an_idea_of_the_same_score_is_not_stronger_than_a_fresh_forecast(
        tmp_path, monkeypatch, gate_mode):
    """Both scored 0.90. The new forecast's own confidence for the days ahead is
    over 0.15 lower, by its design: that gap moved the money before."""
    confidences = _fresh(IDEA_SCORE)
    ahead = [c for d, c in zip(JULY, confidences) if d >= MON]
    assert IDEA_SCORE - sum(ahead) / len(ahead) >= 0.15      # the trap is set

    _analysed(IDEA_SCORE)
    advice, bought, row = _review(tmp_path, monkeypatch, gate_mode, confidences)

    assert (advice.verdict, advice.switch_candidate, bought) == ("EXIT", "", [])
    assert (row.decision, row.reason) == ("rejected", "conviction_gap_too_small")
    assert row.origin_score == 0.9
    assert row.origin_confidence == advice.confidence == pytest.approx(sum(ahead) / len(ahead),
                                                                      abs=1e-4)


@pytest.mark.parametrize("score, moves", [
    (0.76, False),                       # 0.14 below the idea
    (0.75, True),                        # 0.15 below
    (0.60, True),
])
@pytest.mark.parametrize("confidence", [0.49, 0.88])         # late in a month; hardly cut
def test_the_gap_is_between_the_two_scores_whatever_the_forecast_says(
        tmp_path, monkeypatch, gate_mode, score, moves, confidence):
    _analysed(score)
    advice, bought, row = _review(tmp_path, monkeypatch, gate_mode, [confidence] * len(JULY))
    assert (advice.verdict, bought) == (("SWITCH", [IDEA]) if moves else ("EXIT", []))
    assert row.reason == ("" if moves else "conviction_gap_too_small")
    assert (row.origin_score, row.origin_confidence) == (score, confidence)


@pytest.mark.parametrize("stored", [
    [],                                                      # never analysed
    [dict(score=0.6, gate="abstain")],                       # its data was not good enough
    [dict(score=0.6, at=AT_CLOSE)],                          # after the price it trades at
    [dict(score=0.6, at="2026-05-04T11:05:00")],             # ten weeks old
    [dict(score=0.6, symbol="OTHER")],
])
def test_with_no_usable_score_the_sale_stays_in_cash(tmp_path, monkeypatch, gate_mode, stored):
    """The forecast's low confidence (0.40, 0.50 under the idea) is no substitute."""
    for row in stored:
        _analysed(**row)
    advice, bought, row = _review(tmp_path, monkeypatch, gate_mode, [0.40] * len(JULY))
    assert (advice.verdict, bought) == ("EXIT", [])
    assert (row.reason, row.origin_score) == ("holding_score_unknown", None)


def test_an_unreadable_history_costs_the_buy_and_never_the_sale(
        tmp_path, monkeypatch, gate_mode):
    def locked(self, ticker, limit=90):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(ScoreStore, "get_records", locked)
    advice, bought, row = _review(tmp_path, monkeypatch, gate_mode, [0.40] * len(JULY))
    assert (advice.verdict, bought, row.reason) == ("EXIT", [], "holding_score_unknown")


def test_with_no_forecast_the_old_default_stands(tmp_path, monkeypatch, gate_mode):
    """PR-048's choice 4, not this rule's: 0.5 is compared, although the
    analysis says 0.90."""
    _analysed(0.90)
    advice, bought, row = _review(tmp_path, monkeypatch, gate_mode, None)
    assert (advice.verdict, bought, row.origin_score) == ("SWITCH", [IDEA], 0.5)


# ---------------------------------------------------------------------------
# Which analysis is the holding's score
# ---------------------------------------------------------------------------

def test_the_latest_usable_analysis_before_the_close_is_read():
    _analysed(0.55, "2026-07-08T11:05:00")
    _analysed(0.61, FRIDAY)
    assert exit_shadow.holding_score(HELD, MON) == (0.61, "")
    _analysed(0.67, BEFORE_CLOSE)                            # Monday 15:29 IST
    assert exit_shadow.holding_score(HELD, MON) == (0.67, "")
    _analysed(0.30, AT_CLOSE)                                # 15:30: Tuesday's
    _analysed(0.20, BEFORE_CLOSE, gate="abstain")
    assert exit_shadow.holding_score(HELD, MON) == (0.67, "")
    assert exit_shadow.holding_score(HELD, date(2026, 7, 14)) == (0.30, "")
    assert exit_shadow.holding_score(HELD.lower(), MON) == (0.67, "")


@pytest.mark.parametrize("score", [None, "n/a", float("nan"), float("inf")])
def test_a_score_that_is_not_a_number_is_no_score(score):
    record = {"ticker": HELD, "run_at": FRIDAY, "final_score": score,
              "report_json": json.dumps({"decision_gate": {"status": "actionable"}})}
    value, why = exit_shadow.holding_score(HELD, MON, lambda symbol: [record])
    assert value is None and why


def test_a_guest_books_own_analysis_counts():
    """A guest's stock is analysed into the guest's own history."""
    with guest_lane.guest_lane():
        own = guest_lane.scores_path()
    assert own != settings.SCORE_DB_PATH
    _analysed(0.55, "2026-07-08T11:05:00")
    _analysed(0.63, FRIDAY, db=own)
    assert exit_shadow.holding_score(HELD, MON, GuestReads().records) == (0.63, "")
    assert exit_shadow.holding_score(HELD, MON) == (0.55, "")


# ---------------------------------------------------------------------------
# The comparison itself
# ---------------------------------------------------------------------------

def _judge(idea_score, own_score, **over):
    signals = AdvisorSignals(**{**dict(
        symbol=HELD, sector="power", close=80.0, atr_stop_pct=12.0, unrealised_pnl_pct=-15.0,
        holding_age_days=100, confidence=0.30, forecast_gate="actionable",
        analysis_score=own_score), **over})
    best, [row] = evaluate_switch_candidates(
        signals, [ShelfIdea(symbol=IDEA, sector="pharma", added="2026-07-01",
                            conviction=idea_score)], {"power": 60.0, "pharma": 5.0})
    return best is not None, row["reason"]


@pytest.mark.parametrize("idea_score, own_score", [
    (0.70, 0.55), (0.75, 0.60), (0.83, 0.68), (0.72, 0.57)])
def test_a_gap_of_exactly_015_is_enough(idea_score, own_score):
    """0.70 - 0.55 is 0.1499999999999999 in floating point."""
    assert _judge(idea_score, own_score) == (True, "")
    assert _judge(idea_score, own_score + 0.0001) == (False, "conviction_gap_too_small")


def test_a_score_of_zero_is_a_score():
    assert _judge(0.70, 0.0) == (True, "")


def test_the_other_reasons_come_first_and_the_data_gate_last():
    """An unknown score is not named where the idea could not have won anyway."""
    assert _judge(0.70, None) == (False, "holding_score_unknown")
    assert _judge(0.70, None, sector="metals") == (False, "sector_not_underweight")
    assert _judge(0.70, None, symbol=IDEA) == (False, "already_held")
