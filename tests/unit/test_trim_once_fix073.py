"""
tests/unit/test_trim_once_fix073.py
===================================
FIX-073: a TRIM happens once, and a new forecast is not falling confidence.

The two rules, checked apart from the code that applies them:

  1. A TRIM sells 25% of a position once. The next TRIM of that position waits
     for a review at which the TRIM rule had no reason to fire. A review that
     could not judge the rule (no forecast read, the price not this holding's,
     a sale of the whole position due) is not such a review.
  2. "Confidence fell" compares the forecast rows still ahead with what the
     same rows said when they were issued. Every forecast is issued with later
     days less sure than earlier ones; that slope is not a fall.

Every expected share count and confidence is worked by hand from the fixture's
numbers. Calendar: Mon 13 to Fri 24 Jul 2026, all trading days (checked below).
"""
from __future__ import annotations

import random
from datetime import date, datetime

import pytest

import core.intelligence.rl.workflows.daily_review as dr
import core.portfolio.autopilot as ap
from backend.shared.schemas.feedback import (ConfidenceRevision, ConvictionStreak,
                                             DailyForecast, PredictionEnvelope, RevisedContext,
                                             ThesisReview)
from backend.shared.schemas.portfolio import AdviceRecord, Holding
from core.config import settings
from core.intelligence.rl.algorithms.price_interpolator import (ForecastProfile,
                                                                PriceInterpolator)
from core.intelligence.rl.nse_calendar import IST, is_trading_day
from core.intelligence.rl.stores.prediction_store import PredictionStore
from core.portfolio import plain_words as words
from core.portfolio.advisor import build_signals, decide
from core.portfolio.store import PortfolioStore
from services.data.verdict_store import VerdictStore

TICKER, SECTOR, CYCLE = "MARUTI", "automobile", "MARUTI_2026-07"
DAYS = [date(2026, 7, d) for d in (13, 14, 15, 16, 17, 20, 21, 22, 23, 24)]
MON, TUE, WED, THU, FRI = DAYS[:5]
ALL_JULY = [date(2026, 7, d) for d in range(1, 32) if is_trading_day(date(2026, 7, d))]


def test_the_fixture_calendar():
    assert all(is_trading_day(d) for d in DAYS)


@pytest.fixture(autouse=True)
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_ENABLED", "false")
    for name, value in {
        "PREDICTION_DATA_DIR": str(tmp_path / "predictions"), "AUTOPILOT_ENABLED": True,
        "AUTOPILOT_TRIM_PCT": 25.0, "ADVISOR_TRIM_PROFIT_PCT": 25.0,
        "ADVISOR_CONFIDENCE_DECLINE_THRESHOLD": 0.05, "ADVISOR_REVERSION_PRIOR_ELEVATED": 0.20,
        "AUTOPILOT_DEPLOY_IDLE_CASH": False, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX": False,
        "PORTFOLIO_OVERRIDES": {}, "ADVISOR_CASE_WRITE": False,
    }.items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(ap, "_today_ist", lambda: date(2026, 7, 31))
    # The managed list is FIX-028's; these tests hold and sell one stock only.
    monkeypatch.setattr(ap, "_follow_holdings",
                        lambda p, t: {"released": [], "to_watchlist": [], "not_reviewed": []})


# ---------------------------------------------------------------------------
# One review day, through the real forecast store, advisor and executor
# ---------------------------------------------------------------------------

def _book(tmp_path, qty: float = 100.0, cost: float = 100.0, name: str = "t1") -> PortfolioStore:
    s = PortfolioStore(user_id=name, base_dir=str(tmp_path / "pf"))
    p = s.load()
    p.holdings = [Holding(symbol=TICKER, sector=SECTOR, qty=qty, avg_buy_price=cost,
                          adj_avg_price=cost, adj_qty=qty, buy_date="2026-06-01")]
    p.cash_deployable, p.capital_in, p.autopilot = 50_000.0, 100_000.0, True
    s.save(p)
    return s


def _forecast(tmp_path, *, prior: float = 0.0, conf=0.70, rows=None) -> PredictionStore:
    """July's stored forecast: a flat path at 130 on every trading day, each row
    issued at `conf` and never revised, with the streak's reversion prior."""
    ps = PredictionStore(TICKER, sector=SECTOR, base_dir=str(tmp_path / "predictions"))
    rows = rows if rows is not None else [
        DailyForecast(day=i + 1, date=d.isoformat(), predicted_close=130.0,
                      predicted_verdict="BUY", confidence=conf)
        for i, d in enumerate(ALL_JULY)]
    ps.save_envelope(PredictionEnvelope(
        ticker=TICKER, sector=SECTOR, cycle_id=CYCLE, generated_at="2026-07-01T09:00:00",
        base_close=130.0, daily_forecasts=rows,
        conviction_streak=ConvictionStreak(reversion_prior=prior)))
    return ps


def _advise(store: PortfolioStore, day: date, close: float, *, identity: str = "",
            **over) -> AdviceRecord:
    p = store.load()
    h = p.holdings[0]
    sig = build_signals(h, p, day, VerdictStore(TICKER, sector=SECTOR), {}, close)
    sig = sig.model_copy(update=over)
    rec = decide(sig, h, "balanced", identity_hold=identity or None)
    rec.user_id, rec.date = p.user_id, day.isoformat()
    return rec


def _review(store: PortfolioStore, day: date, close: float = 130.0, **kw):
    """The day's advice, traded. (verdict, shares sold)"""
    rec = _advise(store, day, close, **kw)
    txns = ap.execute_advice(store, store.load(), [rec], {TICKER: close}, day)
    return rec.verdict, sum(t.qty for t in txns if t.side == "SELL")


def _shares(store: PortfolioStore) -> float:
    return sum(h.adj_qty for h in store.load().holdings)


# ---------------------------------------------------------------------------
# 1. One TRIM until its reason has been away at a review
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("trigger", ["trim_profit_reversion_elevated",
                                     "trim_profit_confidence_decline"])
def test_the_same_trim_on_two_review_days_is_one_sale(tmp_path, trigger):
    """The card's first "done when": the executor given a TRIM on Monday and
    again on Tuesday, for the same reason. 100 shares: 25 sold on Monday,
    none on Tuesday (it used to sell floor(75 x 25%) = 18 more)."""
    s = _book(tmp_path)
    for day in (MON, TUE):
        rec = AdviceRecord(date=day.isoformat(), user_id="t1", symbol=TICKER, verdict="TRIM",
                           close=130.0, unrealised_pnl_pct=30.0, stop_pct=12.0,
                           triggers=[trigger], rationale_hash="feedbeef")
        ap.execute_advice(s, s.load(), [rec], {TICKER: 130.0}, day)
    assert [(t.date, t.qty) for t in s.load_transactions()] == [("2026-07-13", 25.0)]
    assert _shares(s) == 75.0


def test_a_streak_that_lasts_two_weeks_trims_once(tmp_path):
    """Bought at 100, at 130 for ten sessions, the verdict streak keeping the
    reversion prior at 0.25 throughout. It used to go 100, 75, 57, 43, 33 ..."""
    s = _book(tmp_path)
    _forecast(tmp_path, prior=0.25)
    got = [_review(s, d) for d in DAYS]
    assert got == [("TRIM", 25.0)] + [("HOLD", 0)] * 9
    assert _shares(s) == 75.0


@pytest.mark.parametrize("away", ["the streak ended", "the profit fell under 25%"])
def test_the_reason_goes_and_comes_back_and_it_trims_again(tmp_path, away):
    """Mon TRIM 25 of 100. Tue the reason stays: nothing. Wed it is away.
    Thu it is back: floor(75 x 25%) = 18 of 75. Fri it stays: nothing. 57 left."""
    s = _book(tmp_path)
    _forecast(tmp_path, prior=0.25)
    assert _review(s, MON) == ("TRIM", 25.0)
    assert _review(s, TUE) == ("HOLD", 0)
    if away == "the streak ended":
        _forecast(tmp_path, prior=0.10)
        assert _review(s, WED) == ("HOLD", 0)
        _forecast(tmp_path, prior=0.25)
    else:
        assert _review(s, WED, close=124.9) == ("HOLD", 0)
    assert _review(s, THU) == ("TRIM", 18.0)
    assert _review(s, FRI) == ("HOLD", 0)
    assert _shares(s) == 57.0


@pytest.mark.parametrize("why", ["no forecast", "identity", "whole sale due"])
def test_a_review_that_could_not_judge_the_rule_does_not_end_the_wait(tmp_path, why):
    """Mon TRIM. Tue the rule is not judged, which is not "its reason was
    away". Wed the reason is still there: nothing is sold."""
    s = _book(tmp_path)
    ps = _forecast(tmp_path, prior=0.25)
    assert _review(s, MON) == ("TRIM", 25.0)
    if why == "no forecast":
        path = ps._envelope_path(CYCLE)
        kept = path.read_bytes()
        path.unlink()
        assert _review(s, TUE) == ("HOLD", 0)
        path.write_bytes(kept)
    elif why == "identity":
        assert _review(s, TUE, identity="its listing changed") == ("HOLD", 0)
    else:
        # An EXIT whose price is missing sells nothing and leaves the holding.
        rec = _advise(s, TUE, 130.0, bought_on_other="bought on X's analysis, not MARUTI's")
        assert rec.verdict == "EXIT"
        ap.execute_advice(s, s.load(), [rec.model_copy(update={"close": 0.0})], {}, TUE)
    assert _review(s, WED) == ("HOLD", 0)
    assert _shares(s) == 75.0


def test_a_low_profit_ends_the_wait_with_or_without_a_forecast(tmp_path):
    """Under 25% profit the rule has no reason to fire, whatever the forecast
    says, so a missing one does not matter."""
    s = _book(tmp_path)
    ps = _forecast(tmp_path, prior=0.25)
    assert _review(s, MON) == ("TRIM", 25.0)
    path = ps._envelope_path(CYCLE)
    kept = path.read_bytes()
    path.unlink()
    assert _review(s, TUE, close=110.0) == ("HOLD", 0)
    path.write_bytes(kept)
    assert _review(s, WED) == ("TRIM", 18.0)


def test_a_new_position_in_the_same_stock_starts_afresh(tmp_path):
    """Trimmed on Monday, sold whole on Tuesday, bought again: its first TRIM
    is its own."""
    s = _book(tmp_path)
    _forecast(tmp_path, prior=0.25)
    assert _review(s, MON) == ("TRIM", 25.0)
    assert _review(s, TUE, bought_on_other="bought on X's analysis, not MARUTI's") \
        == ("EXIT", 75.0)
    p = s.load()
    assert p.holdings == []
    ap._buy_into_holding(p, TICKER, SECTOR, 40.0, 100.0, WED.isoformat())
    s.save(p)
    assert _review(s, THU) == ("TRIM", 10.0)


def test_the_same_day_again_repeats_its_advice_and_sells_nothing(tmp_path):
    """A re-run of Monday says TRIM again, as Monday did (the row must not say
    "kept unchanged" on the day it was sold), and the run marker stops the
    sale. A re-run of an earlier day says what that day would have."""
    s = _book(tmp_path)
    _forecast(tmp_path, prior=0.25)
    assert _review(s, TUE) == ("TRIM", 25.0)
    assert _review(s, TUE) == ("TRIM", 0)
    assert _review(s, MON) == ("TRIM", 0)
    assert _review(s, WED) == ("HOLD", 0)
    assert _shares(s) == 75.0


def test_an_exit_is_never_held_back_by_an_earlier_trim(tmp_path):
    s = _book(tmp_path)
    _forecast(tmp_path, prior=0.25)
    assert _review(s, MON) == ("TRIM", 25.0)
    assert _review(s, TUE, close=80.0) == ("EXIT", 75.0)          # 20% under cost: the stop


def test_no_top_up_while_the_reason_to_trim_lasts(tmp_path):
    """Everything an ADD needs is there (path up, 70% of calls right, a small
    position, a BUY). While the reason to trim lasts the stock is held, neither
    sold nor topped up."""
    s = _book(tmp_path)
    _forecast(tmp_path, prior=0.25)
    assert _review(s, MON) == ("TRIM", 25.0)
    add = dict(envelope_direction="UP", direction_accuracy_7d=0.7, position_weight_pct=5.0,
               top_up_wait="", regime_unavailable="", regime_label="NORMAL")
    assert _advise(s, TUE, 130.0, **add).verdict == "HOLD"
    assert _advise(s, TUE, 130.0, **add, reversion_prior=0.0).verdict == "ADD"


def test_random_two_week_histories_sell_once_per_spell(tmp_path):
    """60 random fortnights. The expected sales are worked by a separate loop
    from the rule's words: a TRIM when the reason is there and none was made
    since the reason was last away; an unjudged day changes nothing."""
    rnd = random.Random(73)
    for case in range(60):
        qty = float(rnd.randint(2, 400))
        s = _book(tmp_path / str(case), qty=qty)
        left, may_trim, expected, got = qty, True, [], []
        for day in DAYS:
            state = rnd.choice(["there", "there", "there", "away", "cheap", "unjudged"])
            if state == "there" and may_trim:
                sale = float(max(1, int(left * 0.25)))
                if left - sale < 1:
                    sale = left
                expected.append((day.isoformat(), sale))
                left, may_trim = left - sale, False
            elif state in ("away", "cheap"):
                may_trim = True
            _forecast(tmp_path, prior=0.0 if state == "away" else 0.25)
            _review(s, day, close=120.0 if state == "cheap" else 130.0,
                    identity="its listing changed" if state == "unjudged" else "")
            if not s.load().holdings:
                break
        got = [(t.date, t.qty) for t in s.load_transactions()]
        assert got == expected, f"case {case}: {qty} shares"
        assert _shares(s) == left


def test_a_renamed_holding_keeps_its_trim(tmp_path):
    """The operator's identity reconciliation makes a new holding of the same
    position: it was already trimmed."""
    from core.portfolio.identity_reconcile import _successor_holding
    s = _book(tmp_path)
    _forecast(tmp_path, prior=0.25)
    assert _review(s, MON) == ("TRIM", 25.0)
    old = s.load().holdings[0]
    new = _successor_holding(old, {"effective": "2026-07-14", "kind": "rename"}, {
        "ticker": TICKER, "ratio": 1.0, "cost_fraction": 1.0, "adj_qty": old.adj_qty,
        "adj_avg_price": old.adj_avg_price, "dividends_received": 0.0}, "2026-07-14")
    p = s.load()
    p.holdings = [new]
    s.save(p)
    assert _review(s, TUE) == ("HOLD", 0)


# ---------------------------------------------------------------------------
# 2. "Confidence fell" is against the same rows at issue
# ---------------------------------------------------------------------------

def _issued_path(tmp_path) -> tuple[PredictionStore, list[float]]:
    """A forecast as the product issues it: score 0.70, a 1.5% daily band."""
    profile = ForecastProfile(monthly_return_pct=2.0, path_shape="linear",
                              confidence_band_daily_pct=1.5, reasoning="", source="static")
    path = PriceInterpolator().build_monte_carlo_paths(130.0, profile, len(ALL_JULY), 0.70)
    confs = [c for *_, c in path]
    rows = [DailyForecast(day=i + 1, date=d.isoformat(), predicted_close=path[i][0],
                          predicted_verdict="BUY", confidence=confs[i],
                          predicted_agent_scores={"a": 0.5})
            for i, d in enumerate(ALL_JULY)]
    return _forecast(tmp_path, rows=rows), confs


def test_a_forecast_as_issued_is_not_falling_confidence(tmp_path):
    """The card's second "done when". The issued path is itself less sure of
    its last day than of its first by far more than 0.05, on every day of the
    month's first weeks; no review has changed a row, so nothing fell and a
    30% gain is not trimmed."""
    _, confs = _issued_path(tmp_path)
    s = _book(tmp_path)
    first = ALL_JULY.index(MON)
    assert confs[first] - confs[-1] > 0.05 and confs[0] - confs[-1] > 0.10
    for day in DAYS:
        rec = _advise(s, day, 130.0)
        assert (rec.verdict, rec.triggers) == ("HOLD", []), day


def _cut(ps, monkeypatch, at: datetime, reviewed: date, multiplier: float) -> None:
    """The real daily review's revision: 0.7 x confidence + 0.3 x 0.5, times
    the thesis multiplier, on every row after `reviewed`."""
    monkeypatch.setattr(dr, "now_ist", lambda: at)
    dr._revise_remaining_forecasts(
        ticker=TICKER, store=ps, reviewed_date=reviewed.isoformat(), new_weights={"a": 1.0},
        revised_context=RevisedContext(), cycle_id=CYCLE,
        thesis_review=ThesisReview(thesis_intact=False,
                                   horizon_confidence_multiplier=multiplier))


def test_rows_the_daily_review_cut_are_falling_confidence(tmp_path, monkeypatch):
    """Monday's session is reviewed on Tuesday at 16:30 and every later row is
    cut to three quarters. Tuesday's decision is booked at Tuesday's close,
    before the cut: nothing fell. Wednesday's reads it: 0.75 x (0.7c + 0.15) is
    more than 0.05 below c on average for c between 0.48 and 0.69, so it trims,
    once: Thursday, with the same rows still cut, sells nothing."""
    ps, confs = _issued_path(tmp_path)
    s = _book(tmp_path)
    _cut(ps, monkeypatch, datetime(2026, 7, 14, 16, 30, tzinfo=IST), MON, 0.75)
    ahead = confs[ALL_JULY.index(WED):]
    fell = sum(0.75 * (0.7 * c + 0.15) - c for c in ahead) / len(ahead)
    assert fell < -0.05
    p = s.load()
    sig = build_signals(p.holdings[0], p, WED, VerdictStore(TICKER, sector=SECTOR), {}, 130.0)
    assert sig.confidence_trend == pytest.approx(fell, abs=2e-4)
    assert _review(s, TUE) == ("HOLD", 0)
    rec = _advise(s, WED, 130.0)
    assert rec.triggers == ["trim_profit_confidence_decline"]
    assert _review(s, WED) == ("TRIM", 25.0)
    assert _review(s, THU) == ("HOLD", 0)


@pytest.mark.parametrize("now, fires", [
    ((0.60, 0.56, 0.50), False),       # -0.10, -0.04, 0.00: 0.0467 on average
    ((0.60, 0.55, 0.50), True),        # -0.10, -0.05, 0.00: exactly 0.05
    ((0.70, 0.60, 0.55), False),       # nothing fell, one rose
    ((0.55, 0.60, 0.65), False),       # -0.15, 0.00, +0.15: as sure as at issue
])
def test_the_fall_is_the_average_over_the_rows_ahead(tmp_path, now, fires):
    """Three rows ahead, issued at 0.70, 0.60 and 0.50 and revised twice on
    Tuesday morning (the first revision's `before` is the issue)."""
    at = datetime(2026, 7, 14, 9, 0, tzinfo=IST).isoformat()
    rows = [DailyForecast(day=i + 1, date=d.isoformat(), predicted_close=130.0,
                          predicted_verdict="BUY", confidence=c,
                          confidence_revisions=[ConfidenceRevision(at=at, before=issued),
                                                ConfidenceRevision(at=at, before=0.01)])
            for i, (d, c, issued) in enumerate(zip((TUE, WED, THU), now, (0.70, 0.60, 0.50)))]
    _forecast(tmp_path, rows=rows)
    rec = _advise(_book(tmp_path), TUE, 130.0)
    assert (rec.verdict == "TRIM") is fires


# ---------------------------------------------------------------------------
# What the owner is told: the daily pipeline over two days
# ---------------------------------------------------------------------------

def test_two_days_through_the_pipeline_one_alert_and_plain_words(tmp_path, monkeypatch):
    """The real pipeline on Monday and Tuesday with the reason lasting. Monday
    sells 25 of 100 and says so once. Tuesday sells nothing, alerts nobody,
    and the row says why in words a reader who knows no codes can follow."""
    import core.portfolio.pipeline as pipeline
    import tests.unit.test_deploy_idle_cash_sa049 as story
    from tests.unit.test_plain_reasons_pr007 import _world
    store, emitted = _world(tmp_path, monkeypatch, [story._h(TICKER, 100, 100.0, SECTOR)],
                            100_000.0, [], {TICKER: 130.0})
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", False)
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path / "predictions"))
    monkeypatch.setattr(pipeline, "VerdictStore", VerdictStore)
    _forecast(tmp_path, prior=0.25)

    pipeline.run_post_review_pipeline(MON)
    assert [(t.verdict, t.qty) for t in store.load_transactions()] == [("TRIM", 25.0)]
    assert [e.symbol for e in emitted if e.kind == "advisor_trim"] == [TICKER]
    emitted.clear()

    pipeline.run_post_review_pipeline(TUE)
    assert len(store.load_transactions()) == 1 and _shares(store) == 75.0
    assert [e for e in emitted if e.symbol == TICKER] == []
    [row] = store.load_latest_digest()["holdings"]
    assert row["verdict"] == "HOLD" and store.load_latest_digest()["escalations"] == []
    why = row["plain"]["why"]
    assert row["plain"]["did"] == f"We kept {TICKER} unchanged."
    assert "13 Jul 2026" in why and "already sold part of it" in why
    assert "none of our selling rules" not in why
    assert words.check_parts({k: v for k, v in row["plain"].items() if k != "source"}) == ""
    # The ledger keeps what the rule found each day.
    assert [(a.verdict, a.trim_rule, a.trimmed_on) for a in store.load_advice()] == [
        ("TRIM", "fired", ""), ("HOLD", "fired", "2026-07-13")]
