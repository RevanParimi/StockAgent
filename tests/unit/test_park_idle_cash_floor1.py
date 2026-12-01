"""FLOOR-1 — idle cash parked in a NIFTY 50 ETF (NIFTYBEES), not held as cash.

Every expected figure is worked by hand in the test's docstring from the
fixture's own numbers, never asked of the code under test. The worked
examples run without trading costs unless a test sets them; one pins the costs
on a parking purchase and one the units a sale must raise after its charges.

SA-049's harness (`_pinned`): caps 10% a position and 30% a sector of total
equity, a ₹10,000 cash floor, deployment on with 2 new positions a day and 12
holdings to size a position by (80% ÷ 12 of equity), NORMAL recorded for every
day, a surveillance report that clears every symbol, the data gate in record
mode. Here parking is switched on and its least trade is ₹25,000.

The card's acceptance: cash above the floor is parked; a buy sells units
first; RISK_OFF keeps cash; costs are paid; a re-run never trades twice; the
ETF never counts toward the limits or the advisor; the executable-price check
covers its trades. Independent invariants: a property test over random books
and regimes (cash floor kept, a defensive regime's ceiling kept, a calm one
leaving less than the least trade idle, the ledger's cash chain unbroken,
the ETF never a holding).
"""
from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from backend.shared.schemas.discovery import ShelfIdea
from backend.shared.schemas.portfolio import Holding
from core.config import settings
from core.portfolio import autopilot as ap
from core.portfolio import costs, deployment, explain, parking, sizing
from core.portfolio import plain_words as words
from core.portfolio import results as R
from core.portfolio.pricing import SessionClose
from core.portfolio.reconcile import reconcile
from core.portfolio.store import PortfolioStore
from tests.unit.test_deploy_idle_cash_sa049 import (  # noqa: F401  (_pinned: autouse)
    CONFIGURED_COSTS, D, NO_COSTS, _h, _idea, _pinned, _pipeline_world, _regime, _report,
    _run, _store)

ETF = "NIFTYBEES"
D2 = D + timedelta(days=1)


@pytest.fixture(autouse=True)
def _parking_on(_pinned, monkeypatch):
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", True)
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_MIN_TRADE_INR", 25_000.0)


def _prices(monkeypatch, prices, bars=None):
    """The executor's close for each symbol, dated the session asked (or
    `bars[sym]`, a stale bar)."""
    bars = bars or {}

    def quote(sym, d):
        if sym not in prices:
            raise LookupError(f"no close for {sym}")
        return SessionClose(prices[sym], bars.get(sym, d), "agree"), d
    monkeypatch.setattr(ap, "session_close", quote)


def _book(tmp_path, *, stocks, cash, units=0.0, unit_cost=250.0):
    """AAA and BBB at ₹100, `stocks` rupees between them, and `units` parked."""
    half = stocks / 2 / 100.0
    s = _store(tmp_path, [_h("AAA", half, 100.0, "it_sector"), _h("BBB", half, 100.0, "fmcg")]
               if stocks else [], cash=cash)
    if units:
        p = s.load()
        p.parked = Holding(symbol=ETF, sector="index", qty=units, avg_buy_price=unit_cost,
                           adj_avg_price=unit_cost, adj_qty=units, buy_date="2026-07-01")
        s.save(p)
    return _seeded(s)


MARKS = {"AAA": 100.0, "BBB": 100.0}


def _rows(txns):
    return [(t.side, t.symbol, t.qty, t.price, t.verdict) for t in txns]


def _seeded(s):
    """The fixture's starting positions as seed rows that move no cash, so
    reconcile checks the run's own rows: its cash chain, its cash and every
    position's units, the index's included."""
    from backend.shared.schemas.portfolio import TransactionRecord
    p = s.load()
    for i, h in enumerate(parking.positions(p)):
        s.append_transaction(TransactionRecord(
            txn_id=f"seed{i}", date="2026-07-01", ts="2026-07-01T11:00:00+00:00",
            user_id=p.user_id, symbol=h.symbol, side="BUY", qty=h.adj_qty,
            price=h.adj_avg_price, value=h.adj_qty * h.adj_avg_price,
            cash_before=p.cash_deployable, cash_after=p.cash_deployable,
            holding_qty_after=h.adj_qty, source="seed"))
    return s


def _drift(s):
    return reconcile(s)["issues"]


# ---------------------------------------------------------------------------
# The card's acceptance
# ---------------------------------------------------------------------------

def test_cash_above_the_floor_is_parked_in_a_calm_market(tmp_path, monkeypatch):
    """Stocks ₹7,00,000, cash ₹3,00,000, the ETF at ₹250, NORMAL, no idea.
    ₹3,00,000 − ₹10,000 = ₹2,90,000 = 1,160 units exactly; cash ₹10,000.
    Equity ₹10,00,000, of which ₹2,90,000 (29.0%) parked."""
    s = _book(tmp_path, stocks=700_000.0, cash=300_000.0)
    _prices(monkeypatch, {ETF: 250.0})
    report: dict = {}
    txns, _ = _run(s, [], dict(MARKS), report=report)
    assert _rows(txns) == [("BUY", ETF, 1160.0, 250.0, "PARK")]
    t = txns[0]
    assert t.source == "autopilot" and t.triggers == ["park_idle_cash"]
    assert (t.cash_before, t.cash_after, t.holding_qty_after) == (300_000.0, 10_000.0, 1160.0)
    p = s.load()
    assert p.cash_deployable == 10_000.0 and p.parked.adj_qty == 1160.0
    assert [h.symbol for h in p.holdings] == ["AAA", "BBB"]          # never a holding
    rec = report["parking"]
    assert (rec["action"], rec["value"], rec["pct_of_equity"]) == ("bought", 290_000.0, 29.0)
    assert not words.check_parts(rec["plain"])
    assert "parked in the index" in rec["plain"]["did"]
    assert _drift(s) == []


def test_a_buy_sells_units_first_at_the_same_close(tmp_path, monkeypatch):
    """Day 2: stocks ₹7,00,000, 1,160 units bought at ₹250 now at ₹260
    (₹3,01,600), cash ₹10,000: equity ₹10,11,600. One idea, P1 at ₹500.
    A position asks for 80% × ₹10,11,600 ÷ 12 = ₹67,440: 134 shares, ₹67,000
    (within 10% = ₹1,01,160). Cash must reach ₹67,000 + ₹10,000: short by
    ₹67,000, so ceil(67,000 ÷ 260) = 258 units (257 bring only ₹66,820) are
    sold for ₹67,080, realizing (260 − 250) × 258 = ₹2,580. Cash ₹77,080,
    then ₹10,080 after the buy; 902 units left (₹2,34,520).
    The share in stocks is the stocks alone: 7,00,000 ÷ 10,11,600 = 69.2%
    before, 7,67,000 ÷ 10,11,600 = 75.8% after (counting the units it would
    read 99%, past the 80% target, and nothing would be bought).
    Then the target is ₹10,080 + ₹2,34,520 − ₹10,000 = ₹2,34,600, ₹80 above
    what is held: under the ₹25,000 least trade, kept."""
    s = _book(tmp_path, stocks=700_000.0, cash=10_000.0, units=1160.0)
    _prices(monkeypatch, {ETF: 260.0, "P1": 500.0})
    report: dict = {}
    txns, dep = _run(s, [_idea("P1", 500.0, 0.9, "pharma")], dict(MARKS), on=D2, report=report)
    assert _rows(txns) == [("SELL", ETF, 258.0, 260.0, "UNPARK"),
                           ("BUY", "P1", 134.0, 500.0, "DEPLOY")]
    sale, buy = txns
    assert sale.note == "unpark: sold to pay for P1 (deploy)"
    assert (sale.cash_before, sale.cash_after, sale.realized_pnl) == (10_000.0, 77_080.0, 2_580.0)
    assert (buy.cash_before, buy.cash_after) == (77_080.0, 10_080.0)
    assert (dep["bought"], dep["invested_before_pct"], dep["invested_after_pct"]) == \
        (["P1"], 69.2, 75.8)
    p = s.load()
    assert p.parked.adj_qty == 902.0 and p.cash_deployable == 10_080.0
    assert report["parking"]["action"] == "kept"
    assert _drift(s) == []


def test_without_units_to_sell_the_buy_is_sized_on_cash_alone(tmp_path, monkeypatch):
    """The data gate enforcing and the ETF's close a day old: no index trade.
    Cash is ₹10,000, the floor: P1 cannot take one share ("size"), and the
    units are kept."""
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "enforce")
    s = _book(tmp_path, stocks=700_000.0, cash=10_000.0, units=1160.0)
    _prices(monkeypatch, {ETF: 260.0, "P1": 500.0}, bars={ETF: D2 - timedelta(days=1)})
    report: dict = {}
    txns, dep = _run(s, [_idea("P1", 500.0, 0.9, "pharma")], dict(MARKS), on=D2, report=report)
    assert txns == []
    assert {o["symbol"]: o["outcome"] for o in dep["ideas"]} == {"P1": "size"}
    assert s.load().parked.adj_qty == 1160.0
    assert report["parking"]["action"] == "kept"


def test_in_record_mode_a_stale_close_trades_and_says_so(tmp_path, monkeypatch):
    s = _book(tmp_path, stocks=700_000.0, cash=300_000.0)
    _prices(monkeypatch, {ETF: 250.0}, bars={ETF: D - timedelta(days=3)})
    txns, _ = _run(s, [], dict(MARKS))
    assert _rows(txns) == [("BUY", ETF, 1160.0, 250.0, "PARK")]
    assert "record mode: the data gate would withhold it: NIFTYBEES's close is from bar " \
           "2026-07-10, not the review session" in txns[0].note


def test_risk_off_parks_only_up_to_its_own_target(tmp_path, monkeypatch):
    """RISK_OFF (50%): stocks ₹3,00,000, cash ₹7,00,000, equity ₹10,00,000.
    Stocks and the index at most ₹5,00,000: ₹2,00,000 = 800 units at ₹250;
    ₹5,00,000 stays in cash."""
    _regime(monkeypatch, "RISK_OFF")
    s = _book(tmp_path, stocks=300_000.0, cash=700_000.0)
    _prices(monkeypatch, {ETF: 250.0})
    report: dict = {}
    txns, _ = _run(s, [], dict(MARKS), report=report)
    assert _rows(txns) == [("BUY", ETF, 800.0, 250.0, "PARK")]
    assert s.load().cash_deployable == 500_000.0
    assert "at most 50% of equity" in report["parking"]["why"]


@pytest.mark.parametrize("regime", ["RISK_OFF", "MACRO_CRISIS"])
def test_a_defensive_regime_sells_the_units_above_its_target(tmp_path, monkeypatch, regime):
    """Stocks ₹7,00,000, 1,160 units at ₹250 (₹2,90,000), cash ₹10,000.
    RISK_OFF allows ₹5,00,000 and MACRO_CRISIS nothing: the stocks alone are
    above either (and are not sold), so every unit is sold: cash ₹3,00,000."""
    _regime(monkeypatch, regime)
    s = _book(tmp_path, stocks=700_000.0, cash=10_000.0, units=1160.0)
    _prices(monkeypatch, {ETF: 250.0})
    txns, _ = _run(s, [], dict(MARKS))
    assert _rows(txns) == [("SELL", ETF, 1160.0, 250.0, "UNPARK")]
    p = s.load()
    assert p.parked is None and p.cash_deployable == 300_000.0
    assert [h.adj_qty for h in p.holdings] == [3500.0, 3500.0]


def test_risk_off_sells_only_down_to_its_target(tmp_path, monkeypatch):
    """Stocks ₹4,00,000, 800 units at ₹250 (₹2,00,000), cash ₹4,00,000:
    equity ₹10,00,000, RISK_OFF allows ₹5,00,000, so ₹1,00,000 of index:
    400 units sold, 400 kept, cash ₹5,00,000."""
    _regime(monkeypatch, "RISK_OFF")
    s = _book(tmp_path, stocks=400_000.0, cash=400_000.0, units=800.0)
    _prices(monkeypatch, {ETF: 250.0})
    txns, _ = _run(s, [], dict(MARKS))
    assert _rows(txns) == [("SELL", ETF, 400.0, 250.0, "UNPARK")]
    assert (s.load().parked.adj_qty, s.load().cash_deployable) == (400.0, 500_000.0)


def test_parking_pays_its_costs(tmp_path, monkeypatch):
    """STT 0.1% (to the rupee) and nothing else. Stocks ₹8,00,000, cash
    ₹2,00,000: ₹1,90,000 above the floor. 760 units cost ₹1,90,000 + ₹190
    STT, over it; 759 cost ₹1,89,750 + ₹190 (189.75 rounded) = ₹1,89,940.
    Cash after: ₹2,00,000 − ₹1,89,940 = ₹10,060."""
    monkeypatch.setattr(settings, "PORTFOLIO_COSTS", {**NO_COSTS, "stt_pct": 0.1})
    s = _book(tmp_path, stocks=800_000.0, cash=200_000.0)
    _prices(monkeypatch, {ETF: 250.0})
    txns, _ = _run(s, [], dict(MARKS))
    assert _rows(txns) == [("BUY", ETF, 759.0, 250.0, "PARK")]
    assert txns[0].costs.total == 190.0
    assert s.load().cash_deployable == 10_060.0


def test_a_sale_raises_enough_after_its_charges(monkeypatch):
    """STT 0.1% and a ₹15.34 DP charge on a sale. ₹50,000 to raise at ₹250:
    200 units bring 50,000 − 50 − 15.34 = ₹49,934.66, short; 201 bring
    50,250 − 50 − 15.34 = ₹50,184.66."""
    monkeypatch.setattr(settings, "PORTFOLIO_COSTS",
                        {**NO_COSTS, "stt_pct": 0.1, "dp_charge_inr": 15.34})
    assert parking.units_to_raise(1000.0, 250.0, 50_000.0) == 201.0
    assert parking.units_to_raise(150.0, 250.0, 50_000.0) == 150.0     # all there is


def test_a_re_run_never_trades_twice(tmp_path, monkeypatch):
    """The same day again stops at the run marker; and a run whose ledger row
    landed but whose portfolio was never saved (a crash between the two)
    finds its purchase in the ledger and buys nothing."""
    s = _book(tmp_path, stocks=700_000.0, cash=300_000.0)
    _prices(monkeypatch, {ETF: 250.0})
    before = s.load()
    assert len(_run(s, [], dict(MARKS))[0]) == 1
    assert _run(s, [], dict(MARKS))[0] == []
    assert [t.verdict for t in s.load_transactions() if t.source != "seed"] == ["PARK"]
    s.save(before)                                   # the portfolio as if never saved
    report: dict = {}
    assert _run(s, [], dict(MARKS), report=report)[0] == []
    assert report["parking"]["action"] == "ledger"
    assert [t.verdict for t in s.load_transactions() if t.source != "seed"] == ["PARK"]


def test_the_etf_counts_in_equity_and_toward_no_limit(tmp_path, monkeypatch):
    """After the first test's purchase: stocks ₹7,00,000, 1,160 units at ₹250,
    cash ₹10,000. Weights are shares of ₹10,00,000 (AAA and BBB 35.0% each,
    the index 29.0%, cash 1.0%); the index is in no position or sector. A new
    stock's cap is 10% of ₹10,00,000 = ₹1,00,000 (of ₹7,10,000 it would be
    ₹71,000): 200 shares at ₹500 of the ₹2,00,000 asked, paid by units."""
    s = _book(tmp_path, stocks=700_000.0, cash=10_000.0, units=1160.0)
    p = s.load()
    marks = {**MARKS, ETF: 250.0}
    w = sizing.weights(p, marks)
    assert (w.equity, w.position_pct, round(w.parked_pct, 9), w.cash_pct) == (
        1_000_000.0, {"AAA": 35.0, "BBB": 35.0}, 29.0, 1.0)
    assert ETF not in w.position_pct and "index" not in w.sector_pct
    size = sizing.size_buy(p, marks, symbol="NEW", sector="index", price=500.0,
                           wanted=200_000.0, floor_cash=10_000.0, spare=290_000.0)
    assert (size.qty, size.binding) == (200.0, "position cap")


def test_the_etf_is_never_a_stock_idea():
    from backend.shared.schemas.portfolio import Portfolio
    from core.discovery.candidates import buy_candidates
    p = Portfolio(user_id="x")
    idea = ShelfIdea(symbol=ETF, sector="generic", added="2026-07-01", dived="2026-07-08",
                     conviction=0.9, entry_low=240.0, entry_high=260.0, verdict="BUY")
    offered, excluded = buy_candidates(p, D, [idea], managed={})
    assert offered == [] and excluded == {ETF: parking.NOT_AN_IDEA}


def test_the_switch_off_sells_the_units_back_to_cash(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", False)
    s = _book(tmp_path, stocks=700_000.0, cash=10_000.0, units=1160.0)
    _prices(monkeypatch, {ETF: 250.0})
    report: dict = {}
    txns, _ = _run(s, [], dict(MARKS), report=report)
    assert _rows(txns) == [("SELL", ETF, 1160.0, 250.0, "UNPARK")]
    assert s.load().parked is None and s.load().cash_deployable == 300_000.0
    assert not words.check_parts(report["parking"]["plain"])


def test_the_switch_off_and_no_units_never_reads_the_index(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", False)
    s = _book(tmp_path, stocks=700_000.0, cash=300_000.0)
    _prices(monkeypatch, {})                   # any read of a close would fail
    report: dict = {}
    assert _run(s, [], dict(MARKS), report=report)[0] == []
    assert "parking" not in report


def test_a_day_without_a_regime_keeps_the_units(tmp_path, monkeypatch):
    _regime(monkeypatch, None)
    s = _book(tmp_path, stocks=700_000.0, cash=300_000.0, units=100.0)
    _prices(monkeypatch, {ETF: 250.0})
    report: dict = {}
    assert _run(s, [], dict(MARKS), report=report)[0] == []
    assert report["parking"]["action"] == "kept"
    assert report["parking"]["why"].startswith("no market regime recorded")
    assert s.load().parked.adj_qty == 100.0


def test_nse_surveillance_still_applies_to_a_purchase(tmp_path, monkeypatch):
    _report(monkeypatch, measures={ETF: ["ST-ASM Stage I"]})
    s = _book(tmp_path, stocks=700_000.0, cash=300_000.0)
    _prices(monkeypatch, {ETF: 250.0})
    report: dict = {}
    assert _run(s, [], dict(MARKS), report=report)[0] == []
    assert report["parking"]["action"] == "waiting"
    assert report["parking"]["why"].startswith("under ST-ASM Stage I")


def test_less_than_the_least_trade_stays_in_cash(tmp_path, monkeypatch):
    """₹30,000 cash: ₹20,000 above the floor, under ₹25,000: kept in cash."""
    s = _book(tmp_path, stocks=700_000.0, cash=30_000.0)
    _prices(monkeypatch, {ETF: 250.0})
    report: dict = {}
    assert _run(s, [], dict(MARKS), report=report)[0] == []
    assert "under the ₹25,000 least trade" in report["parking"]["why"]


def _advice(sym, verdict, **kw):
    from backend.shared.schemas.portfolio import AdviceRecord
    return AdviceRecord(date=D.isoformat(), user_id="u", symbol=sym, verdict=verdict,
                        close=100.0, unrealised_pnl_pct=0.0, stop_pct=10.0, confidence=0.9,
                        rationale_hash=sym.lower(), **kw)


def test_a_top_up_sells_units_first(tmp_path, monkeypatch):
    """AAA 500 × ₹100 (₹50,000) and BBB 6,500 × ₹100, 1,160 units at ₹250,
    cash ₹10,000: equity ₹10,00,000. AAA is topped up by 25%: 125 shares,
    ₹12,500 (₹62,500 held after, within 10% = ₹1,00,000). Cash must reach
    ₹22,500: 12,500 ÷ 250 = 50 units sold. 1,110 units are left (₹2,77,500),
    exactly what is above the floor: nothing more is parked."""
    s = _store(tmp_path, [_h("AAA", 500, 100.0, "it_sector"), _h("BBB", 6500, 100.0, "fmcg")],
               cash=10_000.0)
    p = s.load()
    p.parked = Holding(symbol=ETF, sector="index", qty=1160, avg_buy_price=250.0,
                       adj_avg_price=250.0, adj_qty=1160, buy_date="2026-07-01")
    s.save(p)
    _seeded(s)
    _prices(monkeypatch, {ETF: 250.0})
    txns, _ = _run(s, [], dict(MARKS), advice=[_advice("AAA", "ADD")])
    assert _rows(txns) == [("SELL", ETF, 50.0, 250.0, "UNPARK"),
                           ("BUY", "AAA", 125.0, 100.0, "ADD")]
    assert txns[0].note == "unpark: sold to pay for AAA (add)"
    assert (s.load().parked.adj_qty, s.load().cash_deployable) == (1110.0, 10_000.0)
    assert _drift(s) == []


def test_a_switch_paid_by_its_sale_parks_what_is_left(tmp_path, monkeypatch):
    """BBB (3,500 × ₹100) switched into P1 at ₹500: the ₹3,50,000 proceeds
    meet the 10% cap of ₹10,00,000 first, 200 shares (₹1,00,000), so no unit
    is sold. Cash ₹2,60,000; ₹2,50,000 above the floor is parked: 1,000
    units at ₹250."""
    s = _book(tmp_path, stocks=700_000.0, cash=10_000.0, units=1160.0)
    _prices(monkeypatch, {ETF: 250.0, "P1": 500.0})
    txns, _ = _run(s, [_idea("P1", 500.0, 0.9, "pharma")], dict(MARKS),
                   advice=[_advice("BBB", "SWITCH", switch_candidate="P1")])
    assert _rows(txns) == [("SELL", "BBB", 3500.0, 100.0, "SWITCH"),
                           ("BUY", "P1", 200.0, 500.0, "SWITCH"),
                           ("BUY", ETF, 1000.0, 250.0, "PARK")]
    assert (s.load().parked.adj_qty, s.load().cash_deployable) == (2160.0, 10_000.0)
    assert _drift(s) == []


# ---------------------------------------------------------------------------
# Records, reports and words
# ---------------------------------------------------------------------------

def test_the_value_point_counts_the_units_as_market_value(tmp_path, monkeypatch):
    """₹7,00,000 of stocks + 1,160 × ₹250 = ₹9,90,000 market value, of which
    ₹2,90,000 parked; total ₹10,00,000."""
    s = _book(tmp_path, stocks=700_000.0, cash=10_000.0, units=1160.0)
    point = ap.record_value_point(s, s.load(), {**MARKS, ETF: 250.0}, D)
    assert (point["market_value"], point["parked"], point["total_equity"]) == \
        (990_000.0, 290_000.0, 1_000_000.0)
    no_close = ap.record_value_point(s, s.load(), dict(MARKS), D2)
    assert no_close["at_cost"] == [ETF]


def test_the_scorecard_leaves_index_trades_out_of_the_picks_record(tmp_path, monkeypatch):
    """A park, a funding sale of all units and one stock round trip (+10%):
    the closed-trade record counts the stock alone; breadth reads 70% in
    stocks and 29% parked from the point (₹7,00,000 and ₹2,90,000 of
    ₹10,00,000)."""
    from backend.shared.schemas.portfolio import TransactionRecord

    def row(i, day, sym, side, qty, price, after, verdict="", trig=()):
        return TransactionRecord(txn_id=f"t{i}", date=day, ts=f"{day}T11:00:00+00:00",
                                 user_id="u", symbol=sym, side=side, qty=qty, price=price,
                                 value=qty * price, cash_before=0.0, cash_after=0.0,
                                 holding_qty_after=after, verdict=verdict,
                                 triggers=list(trig), cost_basis=100.0 if side == "SELL" else None,
                                 realized_pnl=(price - 100.0) * qty if side == "SELL" else 0.0,
                                 pnl_pct=(price / 100.0 - 1) * 100 if side == "SELL" else None)
    txns = [row(1, "2026-07-13", ETF, "BUY", 100, 250.0, 100, "PARK", ["park_idle_cash"]),
            row(2, "2026-07-13", "AAA", "BUY", 10, 100.0, 10, "DEPLOY"),
            row(3, "2026-07-14", ETF, "SELL", 100, 240.0, 0, "UNPARK", ["park_idle_cash"]),
            row(4, "2026-07-15", "AAA", "SELL", 10, 110.0, 0, "EXIT")]
    assert [t.symbol for t in R.closed_trades(parking.stock_trades(txns))] == ["AAA"]
    week = R.week_of(date(2026, 7, 15))
    points = [{"date": "2026-07-15", "market_value": 990_000.0, "parked": 290_000.0,
               "cash": 10_000.0, "total_equity": 1_000_000.0, "capital_in": 1_000_000.0}]
    out = R.build_row(week=week, txns=txns, points=points, audit_rows=[],
                      close_on=lambda d: 100.0, holdings=2)
    assert out["closed_trades"]["since_start"]["count"] == 1
    assert (round(out["breadth"]["invested_pct"]), round(out["breadth"]["parked_pct"])) == (70, 29)
    line = next(x["text"] for x in out["lines"] if x.get("label") == "Breadth")
    assert "70% of the money invested in stocks, 29% parked in the index" in line


def test_an_index_trade_is_worded_by_code_with_no_model_call(tmp_path, monkeypatch):
    s = _book(tmp_path, stocks=700_000.0, cash=300_000.0)
    _prices(monkeypatch, {ETF: 250.0})
    txns, _ = _run(s, [], dict(MARKS))

    def no_model(*a, **k):
        raise AssertionError("an index trade made a model call")
    monkeypatch.setattr(explain, "_call_model", no_model)
    out = explain.explain_run("u", D, base_dir=str(tmp_path / "pf"), txns=txns, contexts={},
                              digest=None)
    (row,) = out.values()
    assert row["source"] == "template" and not words.check_parts(row["parts"])
    assert row["parts"]["did"] == ("We put ₹2,90,000 of cash in a NIFTY 50 index fund: "
                                   "1,160 units at ₹250.00.")


@pytest.mark.parametrize("stop", [True, False], ids=["a-stop-and-a-funded-buy",
                                                      "index-sales-only"])
def test_the_brief_never_reads_an_index_sale_as_the_days_exit(tmp_path, monkeypatch, stop):
    """FIX-046 (FLOOR-1's review, F1), on the rows the executor writes. The
    1,160 units cost ₹250 and sell at ₹260, so a sale of units is a +4.0%
    gain. AAA's 100 shares cost ₹100 and its EXIT sells them at ₹92, −8.0%.
    Their ₹9,200 cannot pay for P1, so units are sold after that sale and the
    index's is the day's last sale. The brief's last exit is AAA; on a day
    with no stock sale it has none and says nothing of an exit."""
    from core.delivery import brief
    from core.portfolio.digest import build_digest
    s = _store(tmp_path, [_h("AAA", 100, 100.0, "it_sector"),
                          _h("BBB", 7000, 100.0, "fmcg")], cash=10_000.0)
    p = s.load()
    p.parked = Holding(symbol=ETF, sector="index", qty=1160, avg_buy_price=250.0,
                       adj_avg_price=250.0, adj_qty=1160, buy_date="2026-07-01")
    s.save(p)
    _seeded(s)
    marks = {"AAA": 92.0, "BBB": 100.0}
    advice = [_advice("AAA", "EXIT")] if stop else []
    _prices(monkeypatch, {ETF: 260.0, "P1": 500.0, "AAA": 92.0})
    txns, _ = _run(s, [_idea("P1", 500.0, 0.9, "pharma")], dict(marks), on=D2, advice=advice)
    sales = [(t.symbol, t.verdict, t.pnl_pct) for t in txns if t.side == "SELL"]
    assert sales == ([("AAA", "EXIT", -8.0)] if stop else []) + [(ETF, "UNPARK", 4.0)]

    digest = build_digest("u", D2, advice, s.load(), marks, transactions=txns)
    extras = brief._portfolio_extras(digest)
    html = brief.render_brief_html({"date": "2026-07-15", "portfolio": {
        "portfolio_value": digest["portfolio_value"], "total_pnl_pct": 0.0, **extras}})
    assert "Your portfolio" in html and ETF not in html
    if stop:
        assert extras["last_exit"] == {"symbol": "AAA", "pnl_pct": -8.0}
        assert "autopilot exited" in html and "AAA -8.0%</b>" in html
    else:
        assert "last_exit" not in extras
        assert "autopilot exited" not in html


def test_corporate_actions_apply_to_the_units(tmp_path):
    """A 1:1 bonus on the ETF: 100 units become 200 at half the cost."""
    from core.portfolio.corp_actions import sync_corp_actions
    s = PortfolioStore(user_id="u", base_dir=str(tmp_path))
    p = s.load()
    p.cash_deployable, p.parked = 0.0, Holding(
        symbol=ETF, sector="index", qty=100, avg_buy_price=250.0, adj_avg_price=250.0,
        adj_qty=100, buy_date="2026-06-01")
    s.save(p)
    out = sync_corp_actions(s, date(2026, 6, 15),
                            fetch=lambda sym: [{"subject": "Bonus 1:1", "exDate": "10-Jun-2026"}]
                            if sym == ETF else [])
    assert out["applied"] == 1
    assert (s.load().parked.adj_qty, s.load().parked.adj_avg_price) == (200.0, 125.0)


def test_the_executable_price_check_covers_index_trades(tmp_path, monkeypatch):
    from core.portfolio.executable import is_autopilot_trade
    s = _book(tmp_path, stocks=700_000.0, cash=300_000.0)
    _prices(monkeypatch, {ETF: 250.0})
    txns, _ = _run(s, [], dict(MARKS))
    assert all(is_autopilot_trade(t) for t in txns) and txns


def test_the_pipeline_never_advises_the_etf_and_digests_it(tmp_path, monkeypatch):
    """The real advisor reviews AAA and BBB only; the run parks the cash, the
    value point and the digest show it, and its alert says what it is."""
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    store, emitted = _pipeline_world(
        tmp_path, monkeypatch, [_h("AAA", 3500, 100.0, "it_sector"),
                                _h("BBB", 3500, 100.0, "fmcg")], 300_000.0, [],
        {"AAA": 100.0, "BBB": 100.0, ETF: 250.0})
    assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
    assert {a.symbol for a in store.load_advice()} == {"AAA", "BBB"}
    point = store.load_value_history()[-1]
    assert (point["market_value"], point["parked"], point["cash"]) == \
        (990_000.0, 290_000.0, 10_000.0)
    digest = store.load_latest_digest()
    assert [r["symbol"] for r in digest["holdings"]] == ["AAA", "BBB"]
    assert digest["parked"]["action"] == "bought"
    assert not words.check_parts(digest["parked"]["plain"])
    trade_alerts = [e for e in emitted if e.kind == "autopilot_trade"]
    assert [(e.symbol, e.severity) for e in trade_alerts] == [(ETF, "info")]
    assert trade_alerts[0].message.startswith("Parked in the index: BUY 1160 NIFTYBEES")


def test_a_holding_of_the_etf_cannot_be_added_while_parking(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import services.api.routes.portfolio_api as papi
    monkeypatch.setattr(papi, "_store", lambda uid: _book(tmp_path, stocks=0.0, cash=50_000.0))
    app = FastAPI()
    app.include_router(papi.router)
    app.dependency_overrides[papi.get_current_user] = lambda: {"user_id": "u", "role": "owner"}
    r = TestClient(app).post("/portfolio/holdings", json={
        "symbol": ETF, "sector": "generic", "qty": 10, "price": 250.0,
        "buy_date": "2026-07-13"})
    assert r.status_code == 422 and "parks idle cash in" in r.json()["detail"]


# ---------------------------------------------------------------------------
# Property: random books and regimes
# ---------------------------------------------------------------------------

def test_random_books_keep_every_parking_invariant(tmp_path, monkeypatch):
    """Over random books on the configured costs: cash never ends below the
    floor (nor below where it began when it began below); a defensive
    regime's ceiling holds within one least trade and one unit, and with the
    stocks alone above it no unit is left; a calm regime leaves at most a
    least trade and one unit's money idle; without a regime the units stay;
    the ETF is never a holding; the ledger's cash chain is unbroken."""
    monkeypatch.setattr(settings, "PORTFOLIO_COSTS", dict(CONFIGURED_COSTS))
    rng = random.Random(20261201)
    floor, least = 10_000.0, 25_000.0
    shares = dict(settings.AUTOPILOT_DEPLOY_TARGET_PCT)
    seen: set = set()
    for case in range(120):
        regime = rng.choice(["NORMAL", "RISK_ON", "RISK_OFF", "MACRO_CRISIS", None])
        _regime(monkeypatch, regime)
        price = round(rng.uniform(200.0, 320.0), 2)
        _prices(monkeypatch, {ETF: price})
        stocks = rng.choice([0.0, rng.uniform(0, 900_000.0)])
        cash = rng.choice([rng.uniform(0, 600_000.0), rng.uniform(0, 30_000.0)])
        units = float(rng.choice([0, rng.randint(1, 3000)]))
        s = _book(tmp_path / f"c{case}", stocks=round(stocks, -2), cash=round(cash, 2),
                  units=units)
        start = s.load()
        marks = dict(MARKS)
        txns, _ = _run(s, [], dict(marks))
        p = s.load()
        held = parking.units(p)
        value = held * price
        equity = sizing.total_equity(p, {**marks, ETF: price})
        stock_value = sizing.holdings_value(p, marks)
        assert all(h.symbol != ETF for h in p.holdings)
        assert p.cash_deployable >= min(floor, start.cash_deployable) - 0.01, case
        if regime is None:
            assert held == units and txns == [], case
        elif regime in deployment.CALM:
            assert p.cash_deployable - floor < least + price + 1_000.0, case
            assert held >= units, case                     # a calm day never sells units
        else:
            ceiling = shares[regime] / 100.0 * equity - stock_value
            if ceiling <= 0:
                assert held == 0, case
            else:
                assert value <= ceiling + least + price + 1e-6, case
        seen.add((regime in deployment.CALM if regime else None,
                  tuple(t.verdict for t in txns)))
        for prev, cur in zip(txns, txns[1:]):
            assert abs(cur.cash_before - prev.cash_after) <= 0.05, case
        assert _drift(s) == [], case
    # The cases reach every branch: a calm purchase and a calm day with no
    # trade, a defensive sale and a defensive purchase, a day with no regime.
    assert {(True, ("PARK",)), (True, ()), (False, ("UNPARK",)), (False, ("PARK",)),
            (None, ())} <= seen
