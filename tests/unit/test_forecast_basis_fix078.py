"""FIX-078: a forecast is read in the share basis of the session it is compared with.

A 1:1 bonus halves the price and leaves the company's value alone. A forecast issued at ₹1,000
that ends at ₹980 says "down 2%" before the bonus and after it: against a close of ₹500 the end
of the path is ₹490. Read as stored it says "+96%, UP", so no crisis or shock exit can fire
(both need DOWN), a flat path can top up, and the daily review books a -49% miss.

Every figure is worked by hand from that rule, never asked of the code under test. The action
rows go through the real parser (`corp_actions.action_record`), the forecasts through the real
store, the advisor's cases through `build_signals` and `decide`, the review's through
`run_daily_review`.
"""
from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta

import pytest

from backend.shared.schemas.feedback import DailyForecast, PredictionEnvelope, ReforecastEvent
from backend.shared.schemas.portfolio import AppliedCorpAction, Holding, Portfolio
from core.config import settings
from core.intelligence.rl.algorithms import forecast_basis
from core.intelligence.rl.nse_calendar import IST, is_trading_day
from core.intelligence.rl.stores.prediction_store import PredictionStore
from core.portfolio.advisor import build_signals, decide
from core.portfolio.corp_actions import action_record
from core.portfolio.narrator import fallback_narrative
from core.portfolio.plain_words import NOTE_ORDER, note_sentence
from services.data.verdict_store import VerdictStore

# The suite's conftest answers "NSE lists nothing" for the review; the reader's own tests use this.
REAL_LISTED = forecast_basis.listed_actions

SYMBOL, SECTOR, CYCLE = "MARUTI", "automobile", "MARUTI_2026-06"
ISSUED = date(2026, 6, 1)                       # Monday 1 June, 09:00: drawn from Friday's close
BONUS = "Bonus 1:1"
SPLIT_10_TO_1 = "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Re 1/- Per Share"
SPLIT_10_TO_2 = "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share"


def d(day: int, month: int = 6) -> date:
    return date(2026, month, day)


def sessions(first: date, last: date) -> list[str]:
    out, day = [], first
    while day <= last:
        if is_trading_day(day):
            out.append(day.isoformat())
        day += timedelta(days=1)
    return out


DAYS = sessions(d(2), d(19))                    # the forecast's rows


def rows(start: float, end: float, days=None, verdict: str = "BUY") -> list[DailyForecast]:
    """A straight path from `start` whose last row is `end`."""
    days = days or DAYS
    step = (end - start) / len(days)
    return [DailyForecast(day=i + 1, date=x, predicted_close=round(start + step * (i + 1), 4),
                          price_lower=round((start + step * (i + 1)) * 0.9, 4),
                          price_upper=round((start + step * (i + 1)) * 1.1, 4),
                          predicted_verdict=verdict, confidence=0.7, data_gate="actionable")
            for i, x in enumerate(days)]


def envelope(end: float, start: float = 1000.0, verdict: str = "BUY") -> PredictionEnvelope:
    return PredictionEnvelope(ticker=SYMBOL, sector=SECTOR, cycle_id=CYCLE,
                              generated_at=ISSUED.isoformat(), base_close=start,
                              daily_forecasts=rows(start, end, verdict=verdict))


def reforecast(env: PredictionEnvelope, of: date, at: datetime | None, start: float,
               end: float, trigger: str = "external_shock") -> PredictionEnvelope:
    """What `regenerate_envelope` leaves: the rows of sessions still open at `at` are drawn again."""
    open_days = [x for x in DAYS if x > of.isoformat()
                 and (at is None or datetime.fromisoformat(f"{x}T15:30:00+05:30") > at)]
    kept = [f for f in env.daily_forecasts if f.date not in open_days]
    return env.model_copy(update={
        "daily_forecasts": kept + rows(start, end, open_days),
        "reforecast_count": env.reforecast_count + 1,
        "reforecast_history": env.reforecast_history + [ReforecastEvent(
            date=of.isoformat(), reason="r", trigger=trigger, at=at.isoformat() if at else "")]})


def at(day: date, hh: int, mm: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=IST)


def nse(*listed: tuple[date, str]):
    """NSE's list for the stock, read by the product's own parser."""
    return action_record([{"symbol": SYMBOL, "exDate": x.strftime("%d-%b-%Y"), "subject": what}
                          for x, what in listed], SYMBOL)


def applied(ex: date, kind: str, ratio: float) -> AppliedCorpAction:
    return AppliedCorpAction(key=f"{SYMBOL}|{ex}|{kind}", ex_date=ex.isoformat(), kind=kind,
                             desc=kind, ratio=ratio, applied_on=ex.isoformat())


@pytest.fixture
def signals(tmp_path, monkeypatch):
    """`signals(env, on, close, record, ...)`: the real build_signals over the real stores."""
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path / "predictions"))

    def _signals(env, on: date, close: float, record=None, actions=(), cost=None, **over):
        PredictionStore(SYMBOL, sector=SECTOR,
                        base_dir=str(tmp_path / "predictions")).save_envelope(env)
        cost = cost or close
        holding = Holding(symbol=SYMBOL, sector=SECTOR, qty=100, avg_buy_price=cost,
                          adj_avg_price=cost, adj_qty=100, buy_date="2026-05-04",
                          applied_actions=list(actions))
        sig = build_signals(holding, Portfolio(user_id="u", holdings=[holding],
                                               cash_deployable=900_000.0),
                            on, VerdictStore(SYMBOL, sector=SECTOR), {}, close=close,
                            corp_record=record)
        # what the fixture has no store for: a healthy week, a known regime, a BUY analysis
        ready = {"direction_accuracy_7d": 0.70, "position_weight_pct": 5.0,
                 "regime_unavailable": "", "top_up_wait": "", **over}
        return holding, sig.model_copy(update=ready)
    return _signals


# -- the card's example ---------------------------------------------------------------------------

def test_a_path_that_ends_at_980_reads_down_after_a_1_for_1_bonus(signals):
    """Issued at 1,000, ending at 980; a 1:1 bonus ex 4 June; Monday 8 June closes at 500.
    980 / 2 = 490, 2% under 500: DOWN. As stored it read +96%."""
    _, sig = signals(envelope(980.0), d(8), 500.0, nse((d(4), BONUS)))
    assert sig.envelope_direction == "DOWN"
    assert sig.forecast_basis_gap == ""


@pytest.mark.parametrize("listed, holds", [
    (nse((d(4), BONUS)), []),                               # NSE's list alone (bought since)
    (None, [applied(d(4), "bonus", 2.0)]),                  # what the sync applied, no list
    (nse((d(4), BONUS)), [applied(d(4), "bonus", 2.0)]),    # both name the same bonus: once
])
def test_the_bonus_is_read_from_nses_list_or_from_the_holding_and_once(signals, listed, holds):
    _, sig = signals(envelope(980.0), d(8), 500.0, listed, holds)
    assert sig.envelope_direction == "DOWN"
    # 1,020 / 2 = 510 is +2% on 500; divided twice (255) it would read DOWN
    _, sig = signals(envelope(1020.0), d(8), 500.0, listed, holds)
    assert sig.envelope_direction == "UP"


def test_nses_ratio_is_used_when_the_holding_applied_another(signals):
    _, sig = signals(envelope(980.0), d(8), 500.0, nse((d(4), BONUS)), [applied(d(4), "bonus", 1.5)])
    assert sig.envelope_direction == "DOWN" and sig.forecast_basis_gap == ""


def test_the_crisis_and_the_shock_exits_fire_again(signals):
    """Both need a falling path. In a crisis the holding above is sold; so it is on a shock
    re-forecast of Friday 5 June, 16:45, drawn before a bonus ex Monday 8 June."""
    holding, sig = signals(envelope(980.0), d(8), 500.0, nse((d(4), BONUS)),
                           regime_label="MACRO_CRISIS")
    assert decide(sig, holding, "balanced").triggers == ["crisis_regime_bearish"]

    shocked = reforecast(envelope(1000.0), d(4), at(d(5), 16, 45), 1000.0, 980.0)
    holding, sig = signals(shocked, d(8), 500.0, nse((d(8), BONUS)))
    assert sig.reforecast_reason == "external_shock" and sig.envelope_direction == "DOWN"
    assert decide(sig, holding, "balanced").triggers == ["shock_reforecast"]


def test_a_flat_path_no_longer_tops_up_after_a_split(signals):
    """Ten shares for one: a path that stays at 1,000 is 100 a share, and 100 is the close."""
    holding, sig = signals(envelope(1000.0), d(8), 100.0, nse((d(4), SPLIT_10_TO_1)))
    assert sig.envelope_direction == "FLAT"
    assert decide(sig, holding, "balanced").verdict == "HOLD"
    # and one that does rise 5% still does: 1,050 / 10 = 105
    holding, sig = signals(envelope(1050.0), d(8), 100.0, nse((d(4), SPLIT_10_TO_1)))
    assert decide(sig, holding, "balanced").verdict == "ADD"


def test_a_small_bonus_counts_too(signals):
    """1:10 is eleven shares for ten: 1,000 becomes 909.09. A path ending at 1,000 with a close
    of 909 is flat; as stored it read +10%, a top-up."""
    _, sig = signals(envelope(1000.0), d(8), 909.0, nse((d(4), "Bonus 1:10")))
    assert sig.envelope_direction == "FLAT"


def test_a_bonus_and_a_split_multiply(signals):
    """1:1 and 10-to-2 on two days: a tenth of the price. 980 / 10 = 98 against 100."""
    _, sig = signals(envelope(980.0), d(10), 100.0,
                     nse((d(4), BONUS), (d(9), SPLIT_10_TO_2)))
    assert sig.envelope_direction == "DOWN"


@pytest.mark.parametrize("on, close, want", [
    (d(3), 1000.0, "DOWN"),      # the day before: 980 against 1,000, nothing to convert yet
    (d(4), 500.0, "DOWN"),       # the ex-date's own close is in the new shares: 490 against 500
])
def test_the_ex_date_itself_is_the_first_day_converted(signals, on, close, want):
    _, sig = signals(envelope(980.0), on, close, nse((d(4), BONUS)))
    assert sig.envelope_direction == want and sig.forecast_basis_gap == ""


def test_a_bonus_from_before_the_forecast_is_already_in_it(signals):
    """Ex Friday 29 May, the session Monday's forecast is drawn from: 1,000 is the new price."""
    _, sig = signals(envelope(980.0), d(8), 1000.0, nse((d(29, 5), BONUS)))
    assert sig.envelope_direction == "DOWN" and sig.forecast_basis_gap == ""


def test_a_dividend_changes_nothing(signals):
    _, sig = signals(envelope(980.0), d(8), 1000.0,
                     nse((d(4), "Interim Dividend - Rs 8 Per Share")))
    assert sig.envelope_direction == "DOWN" and sig.forecast_basis_gap == ""


# -- a path drawn again ---------------------------------------------------------------------------

def test_a_path_drawn_after_the_bonus_is_not_converted_again(signals):
    """Bonus ex 4 June; Friday's review on Monday 8 June, 16:45, draws the path again from 510.
    On 9 June it ends at 530 against 500: UP. Halved it would be 265."""
    env = reforecast(envelope(980.0), d(5), at(d(8), 16, 45), 510.0, 530.0)
    _, sig = signals(env, d(9), 500.0, nse((d(4), BONUS)))
    assert sig.envelope_direction == "UP" and sig.forecast_basis_gap == ""


def test_a_path_drawn_again_before_the_bonus_is_converted(signals):
    """Drawn on 8 June from 1,010 to 990, bonus ex 10 June: 495 against 505 on 11 June."""
    env = reforecast(envelope(1100.0), d(5), at(d(8), 16, 45), 1010.0, 990.0)
    _, sig = signals(env, d(11), 505.0, nse((d(10), BONUS)))
    assert sig.envelope_direction == "DOWN"


def test_a_pre_open_path_is_drawn_from_the_session_before(signals):
    """Tuesday 9 June, 08:45: drawn from Monday's close of 1,000. A bonus ex Monday is in it; one
    ex Wednesday is not."""
    env = reforecast(envelope(1100.0), d(9), at(d(9), 8, 45), 1000.0, 980.0, "preopen_shock")
    _, sig = signals(env, d(10), 1000.0, nse((d(8), BONUS)))
    assert sig.envelope_direction == "DOWN" and sig.forecast_basis_gap == ""
    _, sig = signals(env, d(10), 500.0, nse((d(10), BONUS)))
    assert sig.envelope_direction == "DOWN" and sig.forecast_basis_gap == ""


# -- no ratio settles it --------------------------------------------------------------------------

UNSETTLED = {
    "a demerger": (nse((d(4), "Demerger")), [], "demerger"),
    "a rights issue": (nse((d(4), "Rights 2:25 @ Premium Rs 17/-")), [], "rights issue"),
    "a split that cannot be read": (nse((d(4), "Fv Rs10tors5")), [], "could not be read"),
    "two ratios for one day": (nse((d(4), BONUS), (d(4), "Bonus 1:2")), [], "two ratios"),
    "a demerger the operator applied": (None, [applied(d(4), "demerger", 1.0)], "demerger"),
    "a bonus on the day the forecast was made": (nse((d(1), BONUS)), [], "2026-06-01"),
}


@pytest.mark.parametrize("case", list(UNSETTLED))
def test_a_path_no_ratio_converts_is_not_read(signals, case):
    """No direction: nothing is bought on it and nothing is sold on it. The rest of the forecast,
    which is not in rupees, is still read; the stop still sells; and the record says why."""
    record, holds, why = UNSETTLED[case]
    for end, close in ((1100.0, 1000.0), (900.0, 1000.0)):
        holding, sig = signals(envelope(end), d(8), close, record, holds,
                               regime_label="NORMAL" if end > close else "MACRO_CRISIS")
        assert sig.envelope_direction == "FLAT"
        assert why in sig.forecast_basis_gap
        assert sig.confidence == 0.7 and sig.forecast_gate == "actionable"
        rec = decide(sig, holding, "balanced")
        assert (rec.verdict, rec.triggers) == ("HOLD", [])
        assert "FORECAST_BASIS" in rec.notes and rec.forecast_basis_gap == sig.forecast_basis_gap
    holding, sig = signals(envelope(900.0), d(8), 1000.0, record, holds, cost=2000.0)
    assert decide(sig, holding, "balanced").triggers == ["stop_breach"]


def test_a_path_drawn_again_after_the_demerger_is_read(signals):
    env = reforecast(envelope(1100.0), d(5), at(d(8), 16, 45), 600.0, 570.0)
    _, sig = signals(env, d(9), 600.0, nse((d(4), "Demerger")))
    assert sig.envelope_direction == "DOWN" and sig.forecast_basis_gap == ""


def test_a_bonus_between_the_close_drawn_from_and_the_run_is_not_guessed(signals):
    """Friday 5 June's close, read on Monday 8 June, the ex-date: NSE's figure is in the old
    shares, Yahoo's may be in the new. The record of the run does not say which it was."""
    env = reforecast(envelope(980.0), d(5), at(d(8), 16, 45), 1000.0, 980.0)
    _, sig = signals(env, d(9), 500.0, nse((d(8), BONUS)))
    assert sig.envelope_direction == "FLAT" and "2026-06-08" in sig.forecast_basis_gap


def test_a_pre_open_path_drawn_on_the_ex_date_is_not_guessed(signals):
    """Tuesday 9 June, 08:45, the ex-date: drawn from Monday's close, read that morning."""
    env = reforecast(envelope(1100.0), d(9), at(d(9), 8, 45), 1000.0, 980.0, "preopen_shock")
    _, sig = signals(env, d(10), 500.0, nse((d(9), BONUS)))
    assert sig.envelope_direction == "FLAT" and "2026-06-09" in sig.forecast_basis_gap


def test_a_path_drawn_after_a_bonus_is_not_read_for_a_session_before_it():
    """Drawn from Monday 8 June's close, the ex-date, so in the new shares; Friday 5 June had the
    old ones. The rows the first run drew are Friday's as they stand."""
    env = reforecast(envelope(980.0), d(8), at(d(9), 16, 45), 500.0, 490.0)
    read, gaps = forecast_basis.rows_on(env, d(5), nse((d(8), BONUS)))
    assert min(gaps) == "2026-06-10" and "2026-06-08" in gaps["2026-06-10"]
    assert read.get_forecast("2026-06-05").predicted_close == env.get_forecast(
        "2026-06-05").predicted_close


def test_a_path_drawn_again_with_no_time_on_record_is_read_with_care(signals):
    """Stored before FIX-027: the run was on the session or the next one."""
    env = reforecast(envelope(980.0), d(5), None, 1000.0, 980.0)
    _, sig = signals(env, d(10), 500.0, nse((d(8), BONUS)))
    assert sig.envelope_direction == "FLAT" and sig.forecast_basis_gap
    _, sig = signals(env, d(10), 500.0, nse((d(9), BONUS)))
    assert sig.envelope_direction == "DOWN" and sig.forecast_basis_gap == ""


def test_the_note_is_told_in_plain_words(signals):
    holding, sig = signals(envelope(1100.0), d(8), 1000.0, nse((d(4), "Demerger")))
    rec = decide(sig, holding, "balanced")
    assert "FORECAST_BASIS" in NOTE_ORDER
    said = note_sentence("FORECAST_BASIS", {})
    assert said.endswith(".") and "forecast" in said and "FORECAST_BASIS" not in said
    assert "FORECAST_BASIS" not in fallback_narrative(rec)
    # a stock with nothing in the way has no such note
    holding, sig = signals(envelope(1100.0), d(8), 1000.0, nse())
    assert "FORECAST_BASIS" not in decide(sig, holding, "balanced").notes


def test_a_path_made_after_the_close_is_named_only_if_it_can_be_read(signals, tmp_path):
    """FIX-027 names an ADD only a later path would allow. Monday 8 June's decision; the path drawn
    on Tuesday, a bonus's ex-date, is in shares nobody can tell: it is not called a rise."""
    store = PredictionStore(SYMBOL, sector=SECTOR, base_dir=str(tmp_path / "predictions"))
    store.save_envelope(envelope(1000.0))
    archived = store.archive_envelope(CYCLE)
    env = reforecast(envelope(1000.0), d(8), at(d(9), 16, 45), 1000.0, 1100.0)
    env.reforecast_history[-1].archived_file = archived
    _, sig = signals(env, d(8), 1000.0, nse((d(9), BONUS)))
    assert sig.envelope_direction == "FLAT" and sig.forecast_basis_gap == ""
    assert sig.envelope_late_direction == ""
    _, sig = signals(env, d(8), 1000.0, nse())
    assert sig.envelope_late_direction == "UP"


# -- the rule against a simulated company ---------------------------------------------------------

def test_random_histories_against_a_company_kept_in_todays_shares():
    """400 forecasts, each drawn again up to twice, with bonuses and splits on random days. The
    oracle never divides a forecast: it keeps how many of the first day's shares one share is worth
    on each day, and gives each row the value its run meant, in the session's shares. A row the
    product leaves out must have a change between the close it was drawn from and its run."""
    rng = random.Random(78)
    ratios = {"Bonus 1:1": 2.0, "Bonus 1:2": 1.5, "Bonus 1:10": 1.1, SPLIT_10_TO_2: 5.0}
    left_out = checked = 0
    for _ in range(400):
        # Friday's close (29 May) for the month's run, then a run of an evening review
        actions = {date.fromisoformat(x): what for x, what in
                   ((rng.choice(DAYS), rng.choice(list(ratios))) for _ in range(rng.randint(0, 3)))}

        def shares(on: date) -> float:
            n = 1.0
            for ex, what in actions.items():
                n *= ratios[what] if ex <= on else 1.0
            return n

        drawn = {x: (d(29, 5), ISSUED) for x in DAYS}
        env = envelope(1000.0)
        for i in sorted(rng.sample(range(len(DAYS) - 3), rng.randint(0, 2))):
            of, ran = date.fromisoformat(DAYS[i]), date.fromisoformat(DAYS[i + 1])
            env = reforecast(env, of, at(ran, 16, 45), 1000.0, 1000.0)
            for x in DAYS[i + 2:]:
                drawn[x] = (of, ran)
        # every run meant the same value: 1,000 a share of the first day
        env.daily_forecasts = [f.model_copy(update={
            "predicted_close": 1000.0 / shares(drawn[f.date][0]),
            "price_lower": 900.0 / shares(drawn[f.date][0]),
            "price_upper": None}) for f in env.daily_forecasts]
        on = date.fromisoformat(rng.choice(DAYS))
        read, gaps = forecast_basis.rows_on(env, on, nse(*actions.items()))
        by_day = {f.date: f for f in read.daily_forecasts}
        for x, (of, ran) in drawn.items():
            if ran > on:
                continue                    # drawn after the session: not this rule's
            if any(of < ex <= ran for ex in actions):
                assert x in gaps and x not in by_day
                left_out += 1
                continue
            assert x not in gaps
            assert by_day[x].predicted_close == pytest.approx(1000.0 / shares(on), abs=0.01)
            assert by_day[x].price_lower == pytest.approx(900.0 / shares(on), abs=0.01)
            assert by_day[x].price_upper is None
            checked += 1
    assert checked > 2000 and left_out > 50


def test_nothing_stored_is_changed():
    env = envelope(980.0)
    before = env.model_dump()
    read, gaps = forecast_basis.rows_on(env, d(8), nse((d(4), BONUS)))
    assert env.model_dump() == before and not gaps
    assert read.daily_forecasts[-1].predicted_close == 490.0
    assert forecast_basis.rows_on(env, d(8), nse()) == (env, {})
    assert forecast_basis.rows_on(env, d(8)) == (env, {})


def test_a_forecast_with_no_readable_day_is_left_out_only_when_a_change_is_listed():
    env = envelope(980.0).model_copy(update={"generated_at": ""})
    assert forecast_basis.rows_on(env, d(8), nse())[1] == {}
    read, gaps = forecast_basis.rows_on(env, d(8), nse((d(4), BONUS)))
    assert not read.daily_forecasts and set(gaps) == set(DAYS)


# -- the daily review -----------------------------------------------------------------------------

@pytest.fixture
def review(tmp_path, monkeypatch):
    """`review(env, on, close, record)`: the real run_daily_review of a stored forecast. Returns
    (summary, the feedback entry it wrote or None, what the feedback model was given, the gate's
    rows, the stored forecast after it)."""
    import core.intelligence.rl.workflows.daily_review as dr
    from core.intelligence.rl.agents.feedback_agent import FeedbackAgent
    from core.intelligence.rl.agents.thesis_reviewer import ThesisReviewer
    from core.schemas.feedback import FeedbackAgentOutput, RegimeSnapshot, RevisedContext
    from tests.unit.intelligence.rl.test_shock_path import _patch_common
    import core.intelligence.rl.stores.offmarket_fetcher as offmarket_mod

    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "enforce")

    def _review(env, on: date, close: float, record):
        _patch_common(dr, monkeypatch, tmp_path, actual_close=close)
        store = PredictionStore(SYMBOL, sector=SECTOR, base_dir=str(tmp_path))
        store.save_envelope(env)
        monkeypatch.setattr(dr, "_fetch_session_close",
                            lambda t, x: dr.SessionClose(close, on, "agree"))
        monkeypatch.setattr(offmarket_mod.OffMarketFetcher, "__init__",
                            lambda self: setattr(self, "_nse", None))
        monkeypatch.setattr(dr.settings, "RL_REFORECAST_ENABLED", False)
        monkeypatch.setattr(dr.RegimeDetector, "detect",
                            lambda self, a, b: RegimeSnapshot(multipliers={}))
        monkeypatch.setattr(ThesisReviewer, "should_review", lambda self, *a, **k: False)
        monkeypatch.setattr(dr, "_run_todays_agent_scores", lambda *a, **k: {"risk_macro": 0.5})
        seen: list = []
        monkeypatch.setattr(FeedbackAgent, "run", lambda self, given, ledger: (
            seen.append(given) or FeedbackAgentOutput(
                primary_miss_agent="risk_macro", miss_type="model_bias", new_lessons=[],
                revised_context=RevisedContext(headline="Test.",
                                               horizon_confidence_adjustment=0.0))))
        if record is not REAL_LISTED:
            monkeypatch.setattr(forecast_basis, "listed_actions", lambda ticker, x: record)
        else:
            monkeypatch.setattr(forecast_basis, "listed_actions", REAL_LISTED)
        summary = dr.run_daily_review(SYMBOL, on, sector=SECTOR)
        log = store.load_feedback_log(CYCLE)
        entry = next((e for e in (log.entries if log else []) if e.date == on.isoformat()), None)
        gate = tmp_path / "decision_gate.jsonl"
        gated = [json.loads(x) for x in gate.read_text().splitlines()] if gate.exists() else []
        return summary, entry, seen, gated, store.load_envelope(CYCLE)
    return _review


def test_the_daily_error_is_in_the_sessions_shares(review):
    """A SELL path at 980 every day, a 1:1 bonus ex 4 June, Monday 8 June closes at 480:
    480 against 490 is -2.04%, down as a SELL says. As stored it was -51%, thrown out as stale."""
    env = envelope(980.0, start=980.0, verdict="SELL")
    summary, entry, seen, gated, after = review(env, d(8), 480.0, nse((d(4), BONUS)))
    assert summary["status"] == "completed" and not gated
    assert (entry.predicted_close, entry.actual_close) == (490.0, 480.0)
    assert entry.price_error_pct == pytest.approx(-2.0408, abs=0.0001)
    assert entry.actual_direction == "DOWN" and entry.direction_correct is True
    assert summary["miss_type"] != "data_stale"
    assert all(x.predicted_close == 490.0 for x in seen)
    # the stored forecast keeps the rupees it was issued in
    assert {f.predicted_close for f in after.daily_forecasts} == {980.0}


def test_a_bonus_that_hid_a_right_call_counts_as_right(review):
    """A BUY path at 1,000, a 1:2 bonus, a close of 700: 1,000 / 1.5 = 666.67, up 5%. As stored
    it was -30%, under the 50% guard, so the week's accuracy took a miss."""
    _, entry, _, _, _ = review(envelope(1000.0), d(8), 700.0, nse((d(4), "Bonus 1:2")))
    assert entry.predicted_close == pytest.approx(666.67, abs=0.01)
    assert entry.price_error_pct == pytest.approx(5.0, abs=0.001)
    assert entry.actual_direction == "UP" and entry.direction_correct is True


def test_the_days_before_the_ex_date_are_graded_as_issued(review):
    _, entry, _, _, _ = review(envelope(1000.0), d(3), 1050.0, nse((d(4), BONUS)))
    assert entry.predicted_close == 1000.0 and entry.price_error_pct == 5.0


def test_the_paths_peak_is_found_in_one_basis(review):
    """A BUY path that rises to 1,040 on the last day; its first rows are in the old shares and the
    ones drawn after the bonus, 505 to 520, in the new. The peak is still the last day. As stored
    it was a day before the bonus."""
    env = reforecast(envelope(1040.0), d(5), at(d(8), 16, 45), 505.0, 520.0)
    last_day = env.daily_forecasts[-1].day
    _, entry, _, _, _ = review(env, d(10), 560.0, nse((d(4), BONUS)))
    assert entry.timing.predicted_peak_day == last_day


@pytest.mark.parametrize("record, why", [
    (nse((d(4), "Demerger")), "demerger"),
    (None, "could not be read"),
])
def test_a_day_no_ratio_settles_is_not_graded(review, record, why):
    """As with a close on another listing (SA-008): named, and nothing written."""
    env = envelope(1000.0)
    summary, entry, seen, gated, after = review(env, d(8), 1000.0, record)
    assert summary["status"] == "data_gated"
    assert entry is None and seen == []
    assert [(g["stage"], g["enforced"]) for g in gated] == [("price_basis", True)]
    assert why in gated[0]["reasons"][0]
    assert after.model_dump() == env.model_dump()


def test_record_mode_grades_as_before_and_says_so(review, monkeypatch):
    env = envelope(1000.0)
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "record")
    summary, entry, _, gated, _ = review(env, d(8), 1050.0, None)
    assert summary["status"] == "completed" and entry.predicted_close == 1000.0
    assert [(g["stage"], g["enforced"]) for g in gated] == [("price_basis", False)]


# -- where the review reads NSE's list ------------------------------------------------------------

# What NSE's stored listing says each stock is. The whole market's list names only the first two.
LISTING = {"INFY": {"series": "EQ", "isin": "INE009A01021"},
           "SUZLON": {"series": "BE", "isin": "INE040H01021"},
           "LIQUID1": {"series": "EQ", "isin": "INF0GCD01750"},
           "ANLON": {"series": "SM", "isin": "INE01WM01018"}}


@pytest.fixture
def market_list(tmp_path, monkeypatch):
    """`market_list(rows, fetched_on, to)`: the list the 19:00 job stores, beside NSE's LISTING.
    NSE's own answer for one stock is `asked`, a list of rows or an exception."""
    from services.data.fetchers import bhavcopy, corporate_action_list, corporate_events
    path, listing = tmp_path / "market.json", tmp_path / "listing.json"
    monkeypatch.setattr(corporate_action_list, "_cache_path", lambda: path)
    monkeypatch.setattr(bhavcopy, "_listing_path", lambda: listing)
    listing.write_text(json.dumps({"as_of": "2026-06-05", "securities": LISTING}))
    calls: list[str] = []
    answer: dict = {"rows": RuntimeError("NSE did not answer")}

    def _read(symbol):
        calls.append(symbol)
        if isinstance(answer["rows"], Exception):
            raise answer["rows"]
        return answer["rows"]
    monkeypatch.setattr(corporate_events, "read_corp_actions", _read)

    def _store(listed, fetched_on: str, to: str | None = None, start: str = "2024-10-04"):
        path.write_text(json.dumps({"fetched_on": fetched_on, "from": start,
                                    "to": to or fetched_on, "rows": [
            {"symbol": s, "series": "EQ", "subject": what, "exDate": x.strftime("%d-%b-%Y")}
            for s, x, what in listed]}))
    return _store, calls, answer


OTHER = ("TCS", d(5), "Interim Dividend - Rs 10 Per Share")


def test_the_stored_list_answers_without_a_request(market_list):
    store, calls, _ = market_list
    store([(SYMBOL, d(4), BONUS), OTHER], "2026-06-08")
    assert [(a.ex_date, a.ratio) for a in REAL_LISTED(SYMBOL, d(8)).actions] == [("2026-06-04", 2.0)]
    assert calls == []


@pytest.mark.parametrize("company", ["INFY", "SUZLON"])
def test_a_company_the_list_does_not_name_had_no_change(market_list, company):
    """The list holds every change of a main-board company; one that pays no dividend is never in
    it. NSE is not asked: 17 of production's 124 stocks with a forecast are such."""
    store, calls, _ = market_list
    store([(SYMBOL, d(4), BONUS), OTHER], "2026-06-08")
    record = REAL_LISTED(company, d(8))
    assert record is not None and record.actions == () and record.basis_changes == ()
    assert calls == []


@pytest.mark.parametrize("stock", ["LIQUID1", "ANLON", "NEWCO"])
def test_a_stock_the_list_never_holds_is_asked_for_by_itself(market_list, stock):
    """NSE keeps funds and small companies in lists of their own, and a stock that is in no listing
    yet may be either: not named is not "no change". Its own list has the split."""
    store, calls, answer = market_list
    store([(SYMBOL, d(4), BONUS), OTHER], "2026-06-08")
    assert REAL_LISTED(stock, d(8)) is None                 # its own list did not answer
    answer["rows"] = [{"symbol": stock, "exDate": "04-Jun-2026", "subject": SPLIT_10_TO_1}]
    assert [(a.ex_date, a.ratio) for a in REAL_LISTED(stock, d(8)).actions] == [("2026-06-04", 10.0)]
    assert calls == [stock, stock]


def test_with_no_listing_a_stock_the_list_does_not_name_is_asked_for(market_list, tmp_path):
    store, calls, answer = market_list
    store([(SYMBOL, d(4), BONUS), OTHER], "2026-06-08")
    (tmp_path / "listing.json").unlink()
    answer["rows"] = []
    assert REAL_LISTED("INFY", d(8)).actions == () and calls == ["INFY"]
    assert len(REAL_LISTED(SYMBOL, d(8)).actions) == 1 and calls == ["INFY"]      # named: no need


def test_a_list_with_rows_of_no_stock_is_not_believed(market_list):
    store, calls, _ = market_list
    store([("", d(5), "Interim Dividend - Rs 10 Per Share")], "2026-06-08")
    assert REAL_LISTED("INFY", d(8)) is None and calls == ["INFY"]


@pytest.mark.parametrize("listed, fetched_on, to", [
    ([(SYMBOL, d(4), BONUS), OTHER], "2026-06-05", None),               # read before the session
    ([(SYMBOL, d(4), BONUS), OTHER], "2026-06-05", "2026-06-12"),       # the same, asked ahead
    ([(SYMBOL, d(4), BONUS), OTHER], "2026-06-09", "2026-06-05"),       # asked for fewer days
    ([], "2026-06-08", None),                                           # an empty answer, stored
    (None, "", None),                                                   # none stored
])
def test_a_list_that_does_not_reach_the_session_is_not_believed(market_list, listed, fetched_on, to):
    store, calls, answer = market_list
    if listed is not None:
        store(listed, fetched_on, to)
    assert REAL_LISTED(SYMBOL, d(8)) is None
    answer["rows"] = [{"symbol": SYMBOL, "exDate": "08-Jun-2026", "subject": BONUS}]
    assert [a.ex_date for a in REAL_LISTED(SYMBOL, d(8)).actions] == ["2026-06-08"]
    assert calls == [SYMBOL, SYMBOL]


def test_a_list_that_starts_inside_the_forecasts_months_is_not_believed(market_list):
    """A forecast is six weeks old at most; the list must start two months back or earlier."""
    store, calls, _ = market_list
    store([(SYMBOL, d(4), BONUS), OTHER], "2026-06-08", start="2026-04-10")
    assert REAL_LISTED(SYMBOL, d(8)) is None and calls == [SYMBOL]
    store([(SYMBOL, d(4), BONUS), OTHER], "2026-06-08", start="2026-04-09")
    assert len(REAL_LISTED(SYMBOL, d(8)).actions) == 1 and calls == [SYMBOL]


def test_nse_is_asked_under_its_own_code(market_list, monkeypatch, tmp_path):
    """TVSMOTORS is our name for NSE's TVSMOTOR."""
    registry = tmp_path / "instruments.yaml"
    from pathlib import Path
    registry.write_text((Path(__file__).resolve().parents[2]
                         / "config/instruments.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(registry))
    store, calls, answer = market_list
    store([("TVSMOTOR", d(4), BONUS), OTHER], "2026-06-08")
    assert len(REAL_LISTED("TVSMOTORS", d(8)).actions) == 1
    answer["rows"] = []
    assert REAL_LISTED("TVSMOTORS", d(9)).actions == () and calls == ["TVSMOTOR"]


def test_the_review_reads_the_stored_list(review, market_list):
    """The whole way: the list on disk, the review, the entry."""
    store, _, _ = market_list
    store([(SYMBOL, d(4), BONUS), OTHER], "2026-06-08")
    _, entry, _, _, _ = review(envelope(1000.0), d(8), 525.0, REAL_LISTED)
    assert entry.predicted_close == 500.0 and entry.price_error_pct == 5.0


def test_a_funds_split_is_graded_in_todays_units(review, market_list, monkeypatch):
    """The whole way for a fund: a path at 1,000 a unit, a 10-for-1 split, a close of 102. The whole
    market's list does not name it. Read as "no change" the day was a fall of 89.8%; it is +2%."""
    from services.data.fetchers import bhavcopy
    listing = bhavcopy._listing_path()
    listing.write_text(json.dumps({"securities": {SYMBOL: LISTING["LIQUID1"]}}))
    store, calls, answer = market_list
    store([OTHER], "2026-06-08")
    answer["rows"] = [{"symbol": SYMBOL, "exDate": "04-Jun-2026", "subject": SPLIT_10_TO_1}]
    _, entry, _, _, _ = review(envelope(1000.0), d(8), 102.0, REAL_LISTED)
    assert entry.predicted_close == 100.0 and entry.price_error_pct == 2.0
    assert calls == [SYMBOL]
