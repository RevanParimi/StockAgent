"""FIX-083: a SWITCH buys nothing on a crisis day, or on a day with no market regime.

A SWITCH sells a holding and puts the money into a stronger idea. ADD and idle-cash
deployment read the day's market regime; the SWITCH's buy did not. So a holding sold because
of a crisis had its money in a new stock the same evening, while the deployment record of
that run said "no new positions, cash held on purpose".

Every regime here is written to a real state file by the daily review's own functions and
read back by the product: no test answers `deployment.recorded_regime`.
"""
from __future__ import annotations

import random
from datetime import date

import pytest

import core.portfolio.autopilot as ap
from backend.shared.schemas.portfolio import Holding
from core.config import settings
from core.intelligence.regime import state
from core.portfolio import deployment, sizing
from core.portfolio import exit_shadow as xs
from core.portfolio import plain_words as words
from core.portfolio.advisor import AdvisorSignals, decide
from core.portfolio.deployment import switch_closed as THE_RULE
from core.portfolio.pricing import SessionClose
from core.portfolio.store import PortfolioStore
from tests.unit.test_decision_gate_portfolio_sa003 import gate_mode  # noqa: F401 (fixture)
from tests.unit.test_sizing_rule_sa050 import (  # noqa: F401 (_pinned: autouse)
    CONFIGURED_COSTS, D, _h, _idea, _pinned, _pipeline_day, _prices, _run, _sides, _store,
    _switch,
)

DAY = D.isoformat()                         # Monday 13 July 2026
FRIDAY = "2026-07-10"
CALM = ["NORMAL", "RISK_ON", "MOMENTUM_EXTENDED", "OVERSOLD"]


@pytest.fixture(autouse=True)
def _own_regime_file(monkeypatch, tmp_path):
    """The product's rule, not the calm day conftest gives other tests, and a predictions
    folder of the test's own."""
    monkeypatch.setattr(deployment, "switch_closed", THE_RULE)
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path / "predictions"))
    (tmp_path / "predictions").mkdir()


def _crisis():
    state.update_sticky_regime("MACRO_CRISIS", DAY)


def _no_file():
    pass


def _only_fridays_label():
    state.update_sticky_regime("NORMAL", FRIDAY)


def _day_without_india_vix():
    state.update_sticky_regime("NORMAL", FRIDAY)
    state.record_unavailable_day(DAY, "India VIX did not answer")


def _unreadable_file():
    state._state_path().write_text("{", encoding="utf-8")


CLOSED_DAYS = [
    (_crisis, "market regime MACRO_CRISIS: no new positions"),
    (_no_file, f"no market regime recorded for {DAY}; no new positions"),
    (_only_fridays_label, f"no market regime recorded for {DAY}; no new positions"),
    (_day_without_india_vix,
     f"market regime unavailable for {DAY}: India VIX did not answer; no new positions"),
    (_unreadable_file, f"no market regime recorded for {DAY}; no new positions"),
]


def _book(tmp_path, monkeypatch):
    """ACMESOLAR 1,000 × ₹227 = ₹2,27,000, ITCO 500 × ₹1,000 and ₹2,73,000 cash: ₹10 L.
    NEWPHARMA, a BUY idea, closes at ₹530, inside its band of ₹500-₹540."""
    _prices(monkeypatch, {"NEWPHARMA": 530.0})
    store = _store(tmp_path, [_h("ACMESOLAR", 1000, 260.0, "power"),
                              _h("ITCO", 500, 1000.0, "it_sector")], cash=273_000.0)
    return store, {"ACMESOLAR": 227.0, "ITCO": 1000.0}, [_idea("NEWPHARMA", 500.0, 540.0, 470.0)]


# -- The executor ----------------------------------------------------------------------------

@pytest.mark.parametrize("record, why", CLOSED_DAYS)
def test_the_holding_is_sold_and_nothing_is_bought(tmp_path, monkeypatch, record, why):
    record()
    store, closes, ideas = _book(tmp_path, monkeypatch)
    txns = _run(store, [_switch("ACMESOLAR", "NEWPHARMA", 227.0)], closes, ideas)
    assert _sides(txns) == [("SELL", "ACMESOLAR", 1000.0)]
    assert txns[0].note == (f"exit_full; buy leg skipped: NEWPHARMA: {why}; "
                            "₹2,27,000 stays in cash")
    after = store.load()
    assert [h.symbol for h in after.holdings] == ["ITCO"]
    assert after.cash_deployable == 500_000.0              # 2,73,000 + 2,27,000


@pytest.mark.parametrize("label", [*CALM, "RISK_OFF"])
def test_on_any_other_day_the_switch_buys_as_before(tmp_path, monkeypatch, label):
    """The 10% cap of ₹10 L is ₹1,00,000: 188 shares at ₹530. RISK_OFF too: the new stock
    takes the place of the one sold, so a SWITCH adds nothing to what is invested."""
    state.update_sticky_regime(label, DAY)
    store, closes, ideas = _book(tmp_path, monkeypatch)
    txns = _run(store, [_switch("ACMESOLAR", "NEWPHARMA", 227.0)], closes, ideas)
    assert _sides(txns) == [("SELL", "ACMESOLAR", 1000.0), ("BUY", "NEWPHARMA", 188.0)]


def test_a_holding_sold_by_the_crisis_itself_waits_in_cash(tmp_path, monkeypatch):
    """The card's case, from the advisor's own words: a falling path in a crisis is an EXIT,
    a stronger idea makes it a SWITCH, and the money still stays in cash."""
    _crisis()
    store, closes, ideas = _book(tmp_path, monkeypatch)
    holding = store.load().holdings[0]
    signals = AdvisorSignals(symbol="ACMESOLAR", sector="power", close=227.0, atr_stop_pct=20.0,
                             unrealised_pnl_pct=-12.7, holding_age_days=42,
                             regime_label="MACRO_CRISIS", envelope_direction="DOWN")
    advice = decide(signals, holding, "balanced", shelf_ideas=ideas,
                    sector_weights={"power": 22.7}, held_symbols={"ACMESOLAR", "ITCO"})
    assert (advice.verdict, advice.switch_candidate) == ("SWITCH", "NEWPHARMA")
    assert "crisis_regime_bearish" in advice.triggers
    advice.date, advice.user_id = DAY, "u"
    assert _sides(_run(store, [advice], closes, ideas)) == [("SELL", "ACMESOLAR", 1000.0)]


def _two_switches(tmp_path, monkeypatch):
    """The same book with OILX, 100 × ₹400 = ₹40,000, sold for a bank."""
    _prices(monkeypatch, {"NEWPHARMA": 530.0, "NEWBANK": 400.0, "NIFTYBEES": 250.0})
    store = _store(tmp_path, [_h("ACMESOLAR", 1000, 260.0, "power"),
                              _h("OILX", 100, 500.0, "energy"),
                              _h("ITCO", 500, 1000.0, "it_sector")], cash=10_000.0)
    ideas = [_idea("NEWPHARMA", 500.0, 540.0, 470.0),
             _idea("NEWBANK", 380.0, 420.0, 350.0, sector="banking")]
    return store, {"ACMESOLAR": 227.0, "OILX": 400.0, "ITCO": 1000.0}, ideas


def test_each_of_two_switches_says_why_on_its_own_sale(tmp_path, monkeypatch):
    """Each SELL names its own idea and its own money (fresh review, 27 Dec 2026)."""
    _crisis()
    store, closes, ideas = _two_switches(tmp_path, monkeypatch)
    txns = _run(store, [_switch("ACMESOLAR", "NEWPHARMA", 227.0),
                        _switch("OILX", "NEWBANK", 400.0)], closes, ideas)
    why = "market regime MACRO_CRISIS: no new positions"
    assert [t.note for t in txns] == [
        f"exit_full; buy leg skipped: NEWPHARMA: {why}; ₹2,27,000 stays in cash",
        f"exit_full; buy leg skipped: NEWBANK: {why}; ₹40,000 stays in cash"]
    assert store.load().cash_deployable == 277_000.0       # 10,000 + 2,27,000 + 40,000


@pytest.mark.parametrize("record, units_left, cash", [
    (_no_file, 400.0, 237_000.0), (_crisis, 0.0, 337_000.0)])
def test_units_parked_in_the_index_pay_for_no_switch(tmp_path, monkeypatch, record, units_left,
                                                     cash):
    """400 units at ₹250. With no regime they are kept as they are; a crisis sells them all,
    once, by parking's own rule, and nothing is bought with the money."""
    record()
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", True)
    monkeypatch.setattr(settings, "PORTFOLIO_OVERRIDES", {})
    store, closes, ideas = _two_switches(tmp_path, monkeypatch)
    book = store.load()
    book.parked = Holding(symbol="NIFTYBEES", sector="index", qty=400.0, avg_buy_price=250.0,
                          adj_avg_price=250.0, adj_qty=400.0, buy_date="2026-07-01")
    store.save(book)
    txns = _run(store, [_switch("ACMESOLAR", "NEWPHARMA", 227.0)], closes, ideas)
    assert _sides(txns) == [("SELL", "ACMESOLAR", 1000.0)] + (
        [] if units_left else [("SELL", "NIFTYBEES", 400.0)])
    after = store.load()
    assert ((after.parked.adj_qty if after.parked else 0.0),
            after.cash_deployable) == (units_left, cash)


def test_property_no_book_gains_a_stock_on_a_closed_day(tmp_path, monkeypatch):
    """300 seeded random books, each with SWITCHes and EXITs on one day, deployment on, at the
    configured trading costs. The same book also runs on a NORMAL day.
      - The sales are the same: the regime never holds one back.
      - Closed day: no BUY, and cash rises by exactly the sales less their costs.
      - RISK_OFF: the switches buy what they buy on a NORMAL day."""
    monkeypatch.setattr(settings, "PORTFOLIO_COSTS", CONFIGURED_COSTS)
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", True)
    monkeypatch.setattr(settings, "PORTFOLIO_OVERRIDES", {})
    sectors = ["power", "pharma", "it_sector", "banking"]
    seen = {"closed": 0, "closed_with_a_switch_that_would_buy": 0, "risk_off_switch_buys": 0}

    def run(seed, name, record):
        path = state._state_path()
        path.unlink(missing_ok=True)
        record()
        rng = random.Random(seed)
        holdings, closes, advice, prices, ideas = [], {}, [], {}, []
        for i in range(rng.randint(1, 6)):
            h = _h(f"H{i}", float(rng.randint(5, 400)), round(rng.uniform(50, 3000), 2),
                   rng.choice(sectors))
            holdings.append(h)
            closes[h.symbol] = round(h.adj_avg_price * rng.uniform(0.6, 1.2), 2)
        for k in range(rng.randint(1, 5)):
            sym = f"C{k}"
            prices[sym] = round(rng.uniform(20, 3000), 2)
            ideas.append(_idea(sym, prices[sym] * 0.95, prices[sym] * 1.05, prices[sym] * 0.8,
                               rng.choice(sectors)))
        for h in holdings:
            kind = rng.choice(["SWITCH", "SWITCH", "EXIT", "HOLD"])
            rec = _switch(h.symbol, rng.choice(ideas).symbol, closes[h.symbol])
            if kind != "SWITCH":
                rec.verdict, rec.switch_candidate = kind, ""
            advice.append(rec)
        _prices(monkeypatch, prices)
        store = _store(tmp_path, holdings, round(rng.uniform(0, 1_500_000), 2), name=name)
        cash = store.load().cash_deployable
        return _run(store, advice, closes, ideas), cash, store.load()

    def rows(txns, side, verdicts=("SWITCH", "EXIT")):
        return [(t.symbol, t.qty, t.price) for t in txns
                if t.side == side and t.verdict in verdicts]

    days = [_crisis, _no_file, _day_without_india_vix,
            lambda: state.update_sticky_regime("RISK_OFF", DAY)]
    for seed in range(300):
        record = days[seed % 4]
        normal, _, _ = run(seed, f"n{seed}", lambda: state.update_sticky_regime("NORMAL", DAY))
        txns, cash, after = run(seed, f"d{seed}", record)
        assert rows(txns, "SELL") == rows(normal, "SELL"), seed
        would_buy = rows(normal, "BUY", ("SWITCH",))
        if seed % 4 == 3:
            assert rows(txns, "BUY", ("SWITCH",)) == would_buy, seed
            seen["risk_off_switch_buys"] += len(would_buy)
            continue
        seen["closed"] += 1
        seen["closed_with_a_switch_that_would_buy"] += bool(would_buy)
        assert [t for t in txns if t.side == "BUY"] == [], seed
        got = sum(t.qty * t.price - t.costs.total for t in txns)
        assert after.cash_deployable == pytest.approx(cash + got, abs=0.02 * (len(txns) + 1)), seed
    assert seen["closed"] == 225 and seen["closed_with_a_switch_that_would_buy"] > 60, seen
    assert seen["risk_off_switch_buys"] > 20, seen


# -- What the owner reads --------------------------------------------------------------------

@pytest.mark.parametrize("record, why", CLOSED_DAYS)
def test_through_the_real_review_the_alert_says_why(tmp_path, monkeypatch, gate_mode, record,  # noqa: F811
                                                    why):
    """The daily run on that day, idle-cash deployment on: the advice is still a SWITCH, the
    ledger has the sale alone, the alert gives the reason, the trade's stored explanation says it
    in plain words, and the run's own deployment record names the same regime."""
    gate_mode("enforce")
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", True)
    monkeypatch.setattr(settings, "PORTFOLIO_OVERRIDES", {})
    record()
    advice, txns, emitted = _pipeline_day(tmp_path, monkeypatch, cand_price=530.0)
    assert (advice["ACMESOLAR"].verdict, advice["ACMESOLAR"].switch_candidate) == \
        ("SWITCH", "NEWPHARMA")
    assert _sides(txns) == [("SELL", "ACMESOLAR", 1000.0)]
    skipped = [e.message for e in emitted if e.kind == "switch_buy_skipped"]
    assert skipped == ["SWITCH ACMESOLAR→NEWPHARMA: sold but the buy leg was skipped: "
                       f"NEWPHARMA: {why}; ₹2,27,000 stays in cash"]
    digest = PortfolioStore(user_id="u", base_dir=str(tmp_path / "pf")).load_digest(DAY)
    assert digest["deployment"]["bought"] == []
    assert digest["deployment"]["reasons"][0].startswith(why)
    told = (tmp_path / "pf" / "u" / "explanations.jsonl").read_text(encoding="utf-8")
    assert "We meant to move the money into NEWPHARMA but did not: " in told
    assert f"{words.plain_skip(why)}. " in told


@pytest.mark.parametrize("why, said", [
    (CLOSED_DAYS[0][1], "the market's condition called for holding cash"),
    (CLOSED_DAYS[1][1], "we could not read the market's condition for the day"),
    (CLOSED_DAYS[3][1], "we could not read the market's condition for the day"),
    (f"market regime unavailable for {DAY}: no close for the Nifty; no new positions",
     "we could not read the market's condition for the day"),
])
def test_the_reason_in_plain_words(why, said):
    note = f"NEWPHARMA: {why}; ₹2,27,000 stays in cash"
    assert words.plain_skip(note) == said
    told = words.sale_next(proceeds=227_000.0, switch_to="NEWPHARMA", skip_reason=note)
    assert told == (f"We meant to move the money into NEWPHARMA but did not: {said}. "
                    "The money of ₹2,27,000 stays in cash.")
    assert words.banned_in(told) == []


# -- The exit rules' record --------------------------------------------------------------------

@pytest.mark.parametrize("label, benchmark, bought", [
    ("NORMAL", "nifty", True), ("RISK_OFF", "nifty", True), ("MACRO_CRISIS", "cash", False),
    ("", "cash", False)])
def test_the_exit_record_grades_that_sale_against_cash(tmp_path, monkeypatch, label, benchmark,
                                                       bought):
    """The two exit rules disagree on AAA and on BBB, and each sale is a SWITCH into ZZZ at ₹50,
    inside its band. Where the buy is refused the money waits in cash, so the row that will
    grade the sale must say cash, not the Nifty (FIX-016)."""
    import core.portfolio.pipeline as pipeline
    from tests.unit.test_exit_fix016 import D as day
    from tests.unit.test_exit_fix016 import _pipeline_world, _switch_world
    if label:
        state.update_sticky_regime(label, day.isoformat())
    store = _pipeline_world(monkeypatch, tmp_path, "shadow")
    _holding, _evidence, switch = _switch_world()
    monkeypatch.setattr("core.discovery.candidates.buy_candidates",
                        lambda portfolio, on, ideas, **k: (switch["shelf_ideas"], {}))
    closes = {"AAA": 480.0, "BBB": 190.0, "CCC": 80.0, "DDD": 310.0, "ZZZ": 50.0}

    def quote(sym, d):
        return SessionClose(closes[sym], day, "agree"), day
    monkeypatch.setattr(pipeline, "session_close", quote)
    monkeypatch.setattr(ap, "session_close", quote)
    pipeline.run_post_review_pipeline(day)
    rows = {r["symbol"]: r for r in store.load_exit_shadow()}
    assert (rows["AAA"]["legacy_verdict"], rows["BBB"]["evidence_verdict"]) == ("SWITCH", "SWITCH")
    assert (rows["AAA"]["benchmark"], rows["BBB"]["benchmark"]) == (benchmark, benchmark)
    assert ("ZZZ" in {t.symbol for t in store.load_transactions() if t.side == "BUY"}) is bought


def test_the_exit_records_check_reads_the_regime():
    idea = _idea("NEWPHARMA", 500.0, 540.0, 470.0)
    idea.dived = date(2026, 7, 8).isoformat()
    close = SessionClose(530.0, D, "agree")
    assert sizing.entry_check(530.0, idea)[0] and xs.switch_buy_lands(close, D, idea) is True
    assert xs.switch_buy_lands(close, D, idea, regime_issue=CLOSED_DAYS[0][1]) is False
