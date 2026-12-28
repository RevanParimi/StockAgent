"""FIX-090: money put in is not counted as a gain.

Two readings called it one:

- the day's change on the Portfolio screen was the book's value over the last
  point's, whatever arrived: ₹5 L paid into ₹10 L read "+50.00% today";
- a holding added with an old buy date was counted as money in at the shares
  typed, though the sync had already applied a bonus since: 100 shares bought in
  June, 1:1 in August, close ₹500, read ₹50,000 in where ₹1,00,000 arrived.

The adds, deposits, syncs, sales and valuations here are the product's own
(route, CSV import, `sync_corp_actions`, `execute_advice`,
`record_value_point`); every expected figure is worked by hand or, in the random
histories, by this file's own arithmetic. No trading costs, no NSE holidays.
"""
from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

import services.api.routes.portfolio_api as papi
from backend.shared.schemas.portfolio import AdviceRecord, Holding
from core.config import settings
from core.portfolio import autopilot, corp_actions, deployment
from core.portfolio import loss_limit as L
from core.portfolio import results as R
from core.portfolio.corp_actions import sync_corp_actions
from core.portfolio.store import import_csv
from tests.unit.test_deploy_idle_cash_sa049 import _pinned as _executor  # noqa: F401  (autouse)
from tests.unit.test_portfolio_vs_nifty_sa051 import (  # noqa: F401  (fixtures)
    Clock, _pinned, _tx, cash_account, client, point)

LAKH = 100_000.0
JUNE = "2025-06-02"
AUGUST = "18-Aug-2025"
MON, TUE, WED, THU, FRI = ("2026-02-02", "2026-02-03", "2026-02-04", "2026-02-05", "2026-02-06")


class Book:
    """A ₹10 L cash account. Adds, deposits and syncs happen at 11:00 and the
    valuation at 17:00 of the day named, unless a test says otherwise."""

    def __init__(self, client, tmp_path, monkeypatch):
        self.client, self.base = client, str(tmp_path)
        self.store = cash_account(tmp_path)
        self.clock = Clock(monkeypatch)
        self.seen: dict = {}                      # (symbol, day) -> the close it was valued at
        monkeypatch.setattr("core.portfolio.store.datetime", papi.datetime)
        monkeypatch.setattr(corp_actions, "datetime", papi.datetime)
        monkeypatch.setattr(papi, "_deposit_day", lambda: self.clock.now.date())
        monkeypatch.setattr(R, "stock_close_fn", lambda: lambda symbol, on: self.seen[(symbol, on)])
        client.app.dependency_overrides[papi.require_owner] = lambda: {"user_id": "primary",
                                                                       "role": "owner"}

    def deposit(self, day, amount):
        self.clock.at(day, "11:00")
        r = self.client.post("/portfolio/deposit", json={"amount": amount, "reference": day})
        assert r.status_code == 200 and r.json()["duplicate"] is False, r.text

    def withdraw(self, amount):
        """No route takes money out; an operator's correction lowers both figures."""
        p = self.store.load()
        p.cash_deployable -= amount
        p.capital_in -= amount
        self.store.save(p)

    def add(self, day, symbol, qty, price, bought=JUNE, at="11:00", by="route"):
        self.clock.at(day, at)
        if by == "csv":
            out = import_csv("symbol,sector,qty,avg_buy_price,buy_date\n"
                             f"{symbol},pharma,{qty},{price},{bought}\n",
                             user_id="primary", base_dir=self.base)
            assert (out["imported"], out["errors"]) == (1, [])
            return
        r = self.client.post("/portfolio/holdings", json={
            "symbol": symbol, "sector": "pharma", "qty": qty, "buy_date": bought, "price": price})
        assert r.status_code == 200 and r.json()["transaction"], r.text

    def sync(self, on, rows: dict):
        """The review's corporate-action sync, a minute after what came before it;
        `rows`: symbol -> [(subject, ex-date)]."""
        self.clock.now += timedelta(minutes=1)
        sync_corp_actions(self.store, date.fromisoformat(on), fetch=lambda symbol: [
            {"subject": subject, "exDate": ex} for subject, ex in rows.get(symbol, [])])

    def trade(self, day, verdict, symbol, closes):
        """One verdict through the real executor; its report."""
        self.clock.at(day, "16:30")
        report: dict = {}
        advice = [AdviceRecord(date=day, user_id="primary", symbol=symbol, verdict=verdict,
                               close=closes[symbol], unrealised_pnl_pct=0.0, stop_pct=12.0,
                               rationale_hash=f"{day}{symbol}")] if verdict else []
        autopilot.execute_advice(self.store, self.store.load(), advice, dict(closes),
                                 date.fromisoformat(day), report=report)
        return report

    def value(self, day, closes=None, at=None):
        closes = closes or {}
        self.clock.at(*(at or (day, "17:00")))
        self.seen.update({(s, date.fromisoformat(day)): c for s, c in closes.items()})
        p = autopilot.record_value_point(self.store, self.store.load(), closes,
                                         date.fromisoformat(day))
        assert p is not None and self.store.load_value_history()[-1] == p
        return p

    def flows(self):
        """{day: money in}, as every reader of the stored points gets it."""
        return {f.day.isoformat(): f.amount if f.amount is None else round(f.amount, 2)
                for f in R.capital_flows(self.store.load_value_history(limit=10_000),
                                         self.store.load_transactions(limit=10_000),
                                         R.stock_close_fn())}

    def made_pct(self):
        """"You vs the Nifty" since the start, with the Nifty level: the portfolio's side."""
        points = self.store.load_value_history(limit=10_000)
        m = R.portfolio_vs_nifty(points, self.store.load_transactions(limit=10_000),
                                 close_on=lambda on: 100.0, stock_close_on=R.stock_close_fn(),
                                 ranges={"all": len(points)})
        return m["since_start"]["portfolio_pct"]


@pytest.fixture
def book(client, tmp_path, monkeypatch, _executor):  # noqa: F811
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", False)
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 0)
    return Book(client, tmp_path, monkeypatch)


def hold(book, symbol, qty, price):
    """`qty` shares bought with the account's own cash, before the first valuation."""
    p = book.store.load()
    p.holdings.append(Holding(symbol=symbol, sector="pharma", qty=qty, avg_buy_price=price,
                              adj_avg_price=price, adj_qty=qty, buy_date="2026-01-05"))
    p.cash_deployable -= qty * price
    book.store.save(p)


# -- The day's change -----------------------------------------------------------------

def test_the_cards_deposit_with_no_price_move_is_no_change(book):
    assert book.value(MON)["day_change_pct"] is None              # nothing before it
    book.deposit(TUE, 5 * LAKH)
    p = book.value(TUE)
    assert (p["total_equity"], p["capital_in"]) == (15 * LAKH, 15 * LAKH)
    assert p["day_change_pct"] == 0.0
    assert book.value(WED)["day_change_pct"] == 0.0


def test_a_price_move_on_the_day_of_a_deposit_is_all_that_shows(book):
    """₹9 L cash and 1,000 shares at ₹100. They close at ₹110 on the day ₹5 L
    arrives: ₹10,000 made on ₹10 L is +1%, not +51%."""
    hold(book, "BASE", 1000, 100.0)
    book.value(MON, {"BASE": 100.0})
    book.deposit(TUE, 5 * LAKH)
    p = book.value(TUE, {"BASE": 110.0})
    assert p["total_equity"] == 15.1 * LAKH and p["day_change_pct"] == 1.0


def test_money_taken_out_is_not_a_loss(book):
    """₹3 L out on the day 1,000 shares fall from ₹100 to ₹90: -1%, not -31%."""
    hold(book, "BASE", 1000, 100.0)
    book.value(MON, {"BASE": 100.0})
    book.withdraw(3 * LAKH)
    p = book.value(TUE, {"BASE": 90.0})
    assert p["total_equity"] == 6.9 * LAKH and p["day_change_pct"] == -1.0


def test_a_holding_added_with_a_gain_from_before_is_not_the_days_gain(book):
    """1,000 shares bought at ₹50 and worth ₹150: ₹1.5 L arrived."""
    book.value(MON)
    book.add(TUE, "ACME", 1000, 50.0)
    p = book.value(TUE, {"ACME": 150.0})
    assert p["total_equity"] == 11.5 * LAKH and p["day_change_pct"] == 0.0
    assert "arrived" not in p


def test_money_that_cannot_be_valued_leaves_no_change_to_show(book):
    """ACME (bought at ₹50) has no close on the day it is added, so the point
    holds it at cost; the next one, at ₹150, jumps ₹1 L that nobody made. Neither
    says a change. The day after does: ₹150 to ₹165 is ₹15,000 on ₹11.5 L."""
    book.value(MON)
    book.add(TUE, "ACME", 1000, 50.0)
    first = book.value(TUE)
    assert first["at_cost"] == ["ACME"] and first["day_change_pct"] is None
    assert book.value(WED, {"ACME": 150.0})["day_change_pct"] is None
    assert book.value(THU, {"ACME": 165.0})["day_change_pct"] == pytest.approx(1.3043)


def test_a_purchase_arrives_once_also_when_a_later_day_has_no_close(book):
    """1,000 ACME at ₹150 arrive on Tuesday. No close on Wednesday, so the book is stored at
    their cost of ₹50 (₹10.5 L), and Thursday is measured against that, as the loss limit
    measures it: 11.5 / 10.5. They did not arrive again, which would leave no figure."""
    book.value(MON)
    book.add(TUE, "ACME", 1000, 50.0)
    book.value(TUE, {"ACME": 150.0})
    assert book.value(WED)["at_cost"] == ["ACME"]
    p = book.value(THU, {"ACME": 150.0})
    assert p["day_change_pct"] == pytest.approx(9.5238)
    days, unread = L.walk(book.store.load_value_history(), book.store.load_transactions(),
                          R.stock_close_fn(), 10.0)
    assert unread == [] and days[-1].fall == pytest.approx(0.0, abs=1e-9)
    assert days[-2].fall == pytest.approx(1 / 11.5)


def test_a_point_that_does_not_say_what_was_paid_in_gives_no_change(book):
    """₹10 L paid in, the book at ₹10.5 L. Read as nothing paid in before, Tuesday's
    ₹10 L would be new money and the day a fall of 95%."""
    p = book.store.load()
    p.cash_deployable += 0.5 * LAKH
    book.store.save(p)
    book.store.append_value_point({"date": MON, "total_equity": 10.5 * LAKH})
    assert book.value(TUE)["day_change_pct"] is None
    assert book.value(WED)["day_change_pct"] == 0.0


@pytest.mark.parametrize("made", [0.0, 1000.0], ids=["prices level", "a gain the same day"])
def test_a_book_emptied_and_filled_again(book, made):
    """All of it out is no loss; the ₹4 L that comes in next has nothing to be measured
    against, whatever it made that day, and the day after has."""
    book.value(MON)
    book.withdraw(10 * LAKH)
    assert book.value(TUE)["day_change_pct"] == 0.0
    book.deposit(WED, 4 * LAKH)
    p = book.store.load()
    p.cash_deployable += made
    book.store.save(p)
    p = book.value(WED)
    assert (p["total_equity"], p["day_change_pct"]) == (4 * LAKH + made, None)
    assert book.value(THU)["day_change_pct"] == 0.0


@pytest.mark.parametrize("arrived", [6 * LAKH, 5 * LAKH], ids=["more", "all of it"])
def test_as_much_money_recorded_as_the_book_holds_gives_no_change(book, arrived):
    """₹6 L recorded as arriving and a book of ₹5 L, or ₹5 L and ₹5 L (which would read
    -100%): what it did cannot be told."""
    book.value(MON)
    p = book.store.load()
    p.cash_deployable, p.capital_in = 5 * LAKH, 10 * LAKH + arrived
    book.store.save(p)
    assert book.value(TUE)["day_change_pct"] is None


# -- Shares a bonus changed before they arrived ----------------------------------------

@pytest.mark.parametrize("by", ["route", "csv"])
def test_the_cards_old_purchase_arrives_at_the_shares_it_is_now(book, by):
    """100 shares bought in June at ₹900, 1:1 in August, added in February at a
    close of ₹500: 200 shares, ₹1,00,000. At the 100 typed it read ₹50,000 in,
    and the book (11 - 10 - 0.5) / 10.5 = 4.8% ahead of a level Nifty for good."""
    book.value(MON)
    book.add(TUE, "ACME", 100, 900.0, by=by)
    book.sync(TUE, {"ACME": [("Bonus 1:1", AUGUST)]})
    p = book.value(TUE, {"ACME": 500.0})
    assert (p["total_equity"], p["capital_in"]) == (11 * LAKH, 10.9 * LAKH)
    assert list(p["arrived"].values()) == [200.0]
    assert book.flows() == {MON: 10 * LAKH, TUE: LAKH}
    assert p["day_change_pct"] == 0.0 and book.made_pct() == 0.0
    # From then on it is a holding like any other: ₹500 to ₹550 is ₹10,000 on ₹11 L.
    later = book.value(WED, {"ACME": 550.0})
    assert "arrived" not in later and later["day_change_pct"] == pytest.approx(0.9091)
    assert book.flows() == {MON: 10 * LAKH, TUE: LAKH}


SPLIT = "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share"


@pytest.mark.parametrize("rows, shares", [
    ([("Bonus 1:10", AUGUST)], 110.0), ([("Bonus 3:1", AUGUST)], 400.0), ([(SPLIT, AUGUST)], 500.0),
    ([("Bonus 1:3", AUGUST)], 400 / 3), ([("Bonus 1:1", AUGUST), (SPLIT, "20-Nov-2025")], 1000.0)],
    ids=["1:10", "3:1", "split", "a fraction of a share", "a bonus and a split"])
def test_any_ratio_of_a_bonus_or_a_split(book, rows, shares):
    book.value(MON)
    book.add(TUE, "ACME", 100, 900.0)
    book.sync(TUE, {"ACME": rows})
    p = book.value(TUE, {"ACME": 500.0})
    assert list(p["arrived"].values()) == [pytest.approx(shares)]
    assert book.flows()[TUE] == pytest.approx(shares * 500.0)
    assert p["day_change_pct"] == 0.0


def test_as_production_dates_it_the_run_values_the_session_before(book):
    """The run of Wednesday 16:30 reviews Tuesday's session: an add of Wednesday
    morning is in the point dated Tuesday."""
    book.value(MON, at=(TUE, "16:50"))
    book.add(WED, "ACME", 100, 900.0)
    book.sync(TUE, {"ACME": [("Bonus 1:1", AUGUST)]})
    p = book.value(TUE, {"ACME": 500.0}, at=(WED, "16:50"))
    assert book.flows() == {MON: 10 * LAKH, TUE: LAKH} and p["day_change_pct"] == 0.0


@pytest.mark.parametrize("verdict, left", [("EXIT", 0.0), ("TRIM", 100.0)])
def test_sold_the_day_it_arrives_it_still_arrived_whole(book, monkeypatch, verdict, left):
    """The run syncs, sells at the close and only then values the book: what
    arrived is ₹1,00,000 though the holding is gone, or half gone."""
    monkeypatch.setattr(settings, "AUTOPILOT_TRIM_PCT", 50.0)
    book.value(MON)
    book.add(TUE, "ACME", 100, 900.0)
    book.sync(TUE, {"ACME": [("Bonus 1:1", AUGUST)]})
    book.trade(TUE, verdict, "ACME", {"ACME": 500.0})
    assert sum(h.adj_qty for h in book.store.load().holdings) == left
    p = book.value(TUE, {"ACME": 500.0})
    assert list(p["arrived"].values()) == [200.0]
    assert book.flows() == {MON: 10 * LAKH, TUE: LAKH}
    assert p["day_change_pct"] == 0.0 and book.made_pct() == 0.0


def test_a_second_purchase_of_the_stock_is_not_changed_by_the_firsts_bonus(book):
    """100 bought in June (200 since August) and, the next day, 50 bought in
    January, after the bonus: ₹1,00,000 and ₹25,000 arrived."""
    book.value(MON)
    book.add(TUE, "ACME", 100, 900.0)
    book.sync(TUE, {"ACME": [("Bonus 1:1", AUGUST)]})
    book.add(WED, "ACME", 50, 480.0, bought="2026-01-05")
    p = book.value(WED, {"ACME": 500.0})
    first, second = [t.txn_id for t in book.store.load_transactions() if t.side == "BUY"]
    assert p["arrived"] == {first: 200.0} and second not in p["arrived"]
    assert book.flows() == {MON: 10 * LAKH, WED: 1.25 * LAKH} and p["day_change_pct"] == 0.0


@pytest.mark.parametrize("trimmed", [False, True], ids=["kept", "trimmed the same day"])
def test_an_old_purchase_of_a_stock_bought_after_its_bonus(book, monkeypatch, trimmed):
    """100 ACME bought in January, after the 1:1 of August. The 100 bought in June and
    added now are 200 by it, the January ones stay 100 (FIX-077): ₹1,00,000 arrived.
    Spread over the whole holding, the 100 new shares made it 150 and ₹75,000."""
    monkeypatch.setattr(settings, "AUTOPILOT_TRIM_PCT", 50.0)
    hold(book, "ACME", 100, 500.0)
    book.value(MON, {"ACME": 500.0})
    book.add(TUE, "ACME", 100, 900.0)
    book.sync(TUE, {"ACME": [("Bonus 1:1", AUGUST)]})
    [h] = book.store.load().holdings
    assert h.adj_qty == 300.0
    if trimmed:
        book.trade(TUE, "TRIM", "ACME", {"ACME": 500.0})
        assert book.store.load().holdings[0].adj_qty == 150.0
    p = book.value(TUE, {"ACME": 500.0})
    assert list(p["arrived"].values()) == [200.0]
    assert book.flows() == {MON: 10 * LAKH, TUE: LAKH} and p["day_change_pct"] == 0.0


def test_a_purchase_from_the_ex_date_on_takes_no_part_in_the_bonus(book):
    """100 ACME at ₹1,000 go 1:1 on Tuesday, 200 at ₹500. The 50 bought that day and added
    on Wednesday morning, before the run has read the bonus, stay 50: ₹25,000 arrived. As
    a share of the holding's 250 they were 83, and the book looked ₹16,667 down."""
    hold(book, "ACME", 100, 1000.0)
    book.value(MON, {"ACME": 1000.0}, at=(TUE, "16:50"))
    book.add(WED, "ACME", 50, 500.0, bought=TUE)
    book.sync(TUE, {"ACME": [("Bonus 1:1", "03-Feb-2026")]})
    assert book.store.load().holdings[0].adj_qty == 250.0
    p = book.value(TUE, {"ACME": 500.0}, at=(WED, "16:50"))
    assert book.flows() == {MON: 10 * LAKH, TUE: 25_000.0} and p["day_change_pct"] == 0.0
    assert "arrived" not in p


def test_a_purchase_merged_after_the_bonus_was_read_is_not_multiplied_twice(book):
    """The holding has the bonus of August applied already, so FIX-077 merges the 100 bought
    in July as 200 and its ledger row says 200. Then a split 1:2 is read before the
    valuation: 400 at ₹250."""
    book.add(MON, "ACME", 100, 900.0)
    book.sync(MON, {"ACME": [("Bonus 1:1", AUGUST)]})
    book.value(MON, {"ACME": 500.0})
    book.add(TUE, "ACME", 100, 900.0, bought="2025-07-01")
    row = book.store.load_transactions()[-1]
    assert (row.qty, row.holding_qty_after) == (200.0, 400.0)
    p = book.value(TUE, {"ACME": 500.0})
    assert "arrived" not in p and p["day_change_pct"] == 0.0
    assert book.flows() == {MON: 11 * LAKH, TUE: LAKH}
    book.add(WED, "ACME", 100, 900.0, bought="2025-07-02")
    split = "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 5/- Per Share"
    book.sync(WED, {"ACME": [("Bonus 1:1", AUGUST), (split, "04-Feb-2026")]})
    p = book.value(WED, {"ACME": 250.0})
    assert list(p["arrived"].values()) == [400.0] and p["day_change_pct"] == 0.0
    assert book.flows()[WED] == LAKH


def test_a_bonus_applied_before_its_time_was_kept_was_merged_with(book):
    """A holding of July with the 1:1 of August applied and no time kept, as every one in
    production has it when this deploys. The 100 of June added now are merged in as 200, and
    their row says 200: ₹1,00,000 arrived. Taken as applied later, it would be ₹2,00,000."""
    hold(book, "ACME", 200, 500.0)
    p = book.store.load()
    [bonus] = corp_actions.action_record(
        [{"subject": "Bonus 1:1", "exDate": AUGUST}], "ACME").actions
    p.holdings[0].buy_date = "2025-07-01"
    p.holdings[0].applied_actions.append(bonus)
    book.store.save(p)
    assert bonus.applied_at == ""
    book.value(MON, {"ACME": 500.0})
    book.add(TUE, "ACME", 100, 900.0)
    book.sync(TUE, {"ACME": [("Bonus 1:1", AUGUST)]})
    assert book.store.load().holdings[0].adj_qty == 400.0
    p = book.value(TUE, {"ACME": 500.0})
    assert "arrived" not in p and p["day_change_pct"] == 0.0
    assert book.flows() == {MON: 10 * LAKH, TUE: LAKH}


def test_a_bonus_after_the_first_valuation_is_neither_money_in_nor_a_gain(book):
    """100 shares at ₹1,000 arrive on Tuesday; 1:1 goes ex on Thursday, 200 at ₹500."""
    book.value(MON)
    book.add(TUE, "ACME", 100, 900.0)
    book.value(TUE, {"ACME": 1000.0})
    book.sync(THU, {"ACME": [("Bonus 1:1", "05-Feb-2026")]})
    p = book.value(THU, {"ACME": 500.0})
    assert book.store.load().holdings[0].adj_qty == 200.0
    assert "arrived" not in p and p["day_change_pct"] == 0.0
    assert book.flows() == {MON: 10 * LAKH, TUE: LAKH}


def test_points_stored_before_keep_their_figures():
    """The card's Care: a point with no `arrived` is read at the shares typed."""
    add = _tx(JUNE, "ACME", "BUY", 100, 900.0, 100, source="manual",
              ts=f"{TUE}T05:30:00+00:00", cash_before=1e6, cash_after=1e6)
    points = [point(MON, 10 * LAKH, 10 * LAKH), point(TUE, 11 * LAKH, 10.9 * LAKH)]
    assert R.capital_flows(points, [add], lambda s, d: 500.0) == [
        R.Flow(date(2026, 2, 2), 10 * LAKH), R.Flow(date(2026, 2, 3), 50_000.0)]


def test_a_stock_sold_out_and_bought_again_is_another_position():
    """200 of the 100 typed are sold; the 30 bought after that, and their own 3:1
    (120 held), say nothing of the purchase that arrived."""
    rows = [_tx(JUNE, "ACME", "BUY", 100, 900.0, 100, source="manual", txn_id="old",
                ts=f"{TUE}T05:30:00+00:00", cash_before=1e6, cash_after=1e6),
            _tx(TUE, "ACME", "SELL", 200, 500.0, 0, cash_before=1e6, cash_after=1.1e6),
            _tx(TUE, "ACME", "BUY", 30, 500.0, 30, cash_before=1.1e6, cash_after=1.085e6)]
    before = [point(MON, 10 * LAKH, 10 * LAKH)]
    now = Holding(symbol="ACME", sector="pharma", qty=30, avg_buy_price=500.0,
                  adj_avg_price=500.0, adj_qty=30, buy_date=TUE)
    [bonus] = corp_actions.action_record(
        [{"subject": "Bonus 3:1", "exDate": "04-Feb-2026"}], "ACME").actions
    corp_actions.apply_actions_to_holding(now, [bonus], date(2026, 2, 4))
    assert now.adj_qty == 120.0
    assert R.arrived_shares(rows, [now], before) == {"old": 200.0}
    # A row the ledger holds twice is one row, wherever its repeat stands.
    assert R.arrived_shares(rows + rows[:1], [now], before) == {"old": 200.0}
    assert R.arrived_shares(rows[:1] + rows, [now], before) == {"old": 200.0}
    # Once a valuation holds the arrival, no later one says it again.
    assert R.arrived_shares(rows, [now], before + [point(TUE, 1.0, 1.0)]) == {}


# -- The limit on the book's fall ------------------------------------------------------

def test_an_old_purchase_does_not_hide_the_books_fall_from_the_limit(book, monkeypatch):
    """The peak is ₹11.2 L; the book is ₹10 L on the day ₹1 L arrives as in the
    card: 1.2 / 11.2 = 10.7% down, and the 10% limit holds new purchases back. At
    the 100 shares typed it read (11 - 0.5) / 11.2, 6.2% down, and bought on."""
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 10)
    book.store.append_value_point(point(MON, 11.2 * LAKH, 10 * LAKH))
    book.add(TUE, "ACME", 100, 900.0)
    book.sync(TUE, {"ACME": [("Bonus 1:1", AUGUST)]})
    row = book.trade(TUE, "", "", {"ACME": 500.0})["loss_limit"]
    assert (row["on"], row["stops"], row["fall_pct"], row["unread"]) == (True, True, 10.71, [])
    # The point recorded after the run says the same to a day it did not run for.
    p = book.value(TUE, {"ACME": 500.0})
    again = L.at_point(book.store, p, {"ACME": 500.0}, deployment.breadth("primary"))
    assert (again["stops"], again["fall_pct"]) == (True, 10.71)
    assert p["day_change_pct"] == pytest.approx(-10.7143)


# -- Random histories -------------------------------------------------------------------

@pytest.mark.parametrize("moving", [False, True], ids=["prices level", "prices moving"])
@pytest.mark.parametrize("seed", range(12))
def test_random_histories_show_only_what_prices_did(book, seed, moving):
    """Ten sessions of deposits, withdrawals, old purchases (with a bonus since,
    without one, of a stock held already, and some added after the valuation),
    bonuses while held, trims and exits. The day's change must be what yesterday's
    cash and holdings did at today's prices, worked here from the values at each valuation: 0 whenever
    prices are level. The book's fall, which the limit reads, must be that of the
    same chain, and with prices level the money in is all the book is worth."""
    rng = random.Random(9000 + seed)
    price: dict[str, float] = {}
    actions: dict[str, list] = {}
    worth: dict[str, float] = {}         # symbol -> its value at the last valuation
    cash = equity = None
    index = peak = 1.0
    day = date(2026, 2, 2)
    merged: set[str] = set()             # held already, and bought again since the last valuation
    typed: set[tuple] = set()            # the route takes the same purchase twice for a retry

    def add(on, at):
        if price and rng.random() < 0.4:
            symbol = rng.choice(sorted(price))
            if any(h.symbol == symbol for h in book.store.load().holdings):
                merged.add(symbol)
        else:
            symbol = f"S{len(price):02d}"
            price[symbol] = float(rng.choice([256, 512, 1024]))
            actions[symbol] = [("Bonus 1:1", AUGUST)] if rng.random() < 0.6 else []
        qty, cost = rng.randint(10, 200), rng.choice([100.0, 700.0])
        bought = rng.choice([JUNE, "2026-01-05", on])
        while (symbol, qty, cost, bought) in typed:
            qty += 1
        typed.add((symbol, qty, cost, bought))
        book.add(on, symbol, qty, cost, at=at, bought=bought, by=rng.choice(["route", "csv"]))

    for _ in range(10):
        on = day.isoformat()
        moves = {s: rng.uniform(0.9, 1.1) if moving else 1.0 for s in price}
        for s in price:
            price[s] *= moves[s]
        if rng.random() < 0.4:
            book.deposit(on, float(rng.randint(1, 5) * 50_000))
        if rng.random() < 0.3:
            book.withdraw(float(rng.randint(1, 4) * 10_000))
        for _ in range(rng.randint(0, 2)):
            add(on, "11:00")
        held = [h.symbol for h in book.store.load().holdings]
        if worth and rng.random() < 0.3:                   # a bonus on a stock held already
            s = rng.choice(sorted(worth))
            actions[s] = actions[s] + [("Bonus 1:1", day.strftime("%d-%b-%Y"))]
            price[s] /= 2
        book.sync(on, actions)
        marks = {s: price[s] for s in held}
        if held and rng.random() < 0.4:
            s = rng.choice(held)           # B-376: a merged one sold out whole is the known gap
            book.trade(on, rng.choice(["TRIM", "TRIM" if s in merged else "EXIT"]), s, marks)
        p = book.value(on, marks)
        merged.clear()
        if equity is None:
            assert p["day_change_pct"] is None
        else:
            moved = (cash + sum(v * moves[s] for s, v in worth.items())) / equity
            assert p["day_change_pct"] == pytest.approx((moved - 1) * 100, abs=2e-4), on
            index *= moved
            peak = max(peak, index)
        now = book.store.load()
        cash, equity = now.cash_deployable, p["total_equity"]
        worth = {h.symbol: h.adj_qty * price[h.symbol] for h in now.holdings}
        if rng.random() < 0.2:
            add(on, "19:00")                               # in the next valuation
        day += timedelta(days=3 if day.weekday() == 4 else 1)
    points = book.store.load_value_history(limit=10_000)
    days, unread = L.walk(points, book.store.load_transactions(limit=10_000),
                          R.stock_close_fn(), 10.0)
    assert unread == [] and days[-1].fall == pytest.approx(1 - index / peak, abs=1e-6)
    if not moving:
        assert sum(book.flows().values()) == pytest.approx(equity, abs=0.05)
