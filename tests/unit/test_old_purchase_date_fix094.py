"""
tests/unit/test_old_purchase_date_fix094.py
===========================================
FIX-094: a very old or mistyped purchase date can be sold by hand, and hides no bonus.

The rule, checked apart from the code that applies it: NSE's list of corporate actions begins in
January 1995, so its silence about the days before is no failure. A holding bought in 1992, or in
the year 205 by a slip of the keys, is counted from the first row NSE has, and says nothing about
its neighbours. And a sale by hand, which asks about one stock, may be answered by NSE's own list
for that stock when the list for every equity does not answer: the evening sync asks it first.

An empty list of the stock's own is no answer to a sale. NSE gives one for a small company that
had a bonus (B-380), and for any stock on a day it answers everything with nothing: half the money
could be lost for good, and waiting loses nothing.

NSE here is the one measured on 27 Dec 2026: no row before 1995, and from then on no two months
without one (the longest stretch from 1995 to 2006 is 49 days). The holding is FIX-079's: 100 EEE
bought at Rs 1,000 on 25 Sep 2026, a 1:1 bonus ex Friday 23 Oct 2026, whose close is Rs 520.
"""
from __future__ import annotations

import threading
from datetime import date

import pytest

from core.portfolio import corp_actions as ca
from services.data.fetchers import corporate_action_list as cal
from services.data.fetchers import corporate_events as ce
from tests.unit.test_corp_actions_unread_fix075 import DOWN, OTHER, _answers, _Dated, _stored
from tests.unit.test_corp_sync_fix017 import REGISTRY
from tests.unit.test_ex_date_count_fix079 import (BONUS, CASH, DIVIDEND, FRIDAY,  # noqa: F401
                                                  _held, _row, world)

FIRST = date(1995, 1, 1)
OLD = ["1992-05-10", "1994-12-31", "0205-09-25"]


def _nse_since_1995(world, *rows, own=None):
    """NSE as measured: a dividend of some company in every month since January 1995, and `rows`."""
    cal.forget_actions()
    monthly = [_row("Dividend - Rs 1 Per Share", ex=date(y, m, 15).strftime("%d-%b-%Y"),
                    symbol="TCS")
               for y in range(1995, 2027) for m in range(1, 13) if date(y, m, 15) <= FRIDAY]
    stock = {r["symbol"]: [x for x in rows if x["symbol"] == r["symbol"]] for r in rows}
    world.mp.setattr(cal, "_SLEEP_BETWEEN_CALLS", 0.0)
    world.nse = _answers(world.mp, kind=_Dated, market=[*monthly, *rows],
                         stock={**stock, **(own or {})})
    return world.nse


def _beside(world, old):
    """The holding, and one of a main-board company without any action, bought on day `old`."""
    world.closes["PAYTM"] = (990.0, FRIDAY)
    return world.book(_held(), _held("PAYTM", bought=old))


# -- A purchase from before NSE's list -------------------------------------------------------

@pytest.mark.parametrize("old", OLD)
def test_an_old_purchase_hides_no_bonus_and_can_be_sold(world, old):
    _nse_since_1995(world, BONUS)
    _beside(world, old)
    assert world.shown() == (200.0, 500.0, 520.0, 4.0)
    assert world.shown("PAYTM") == (100.0, 1000.0, 990.0, -1.0)
    sold = world.sell("PAYTM")
    assert sold.status_code == 200, sold.text
    assert (sold.json()["transaction"]["qty"], sold.json()["transaction"]["value"]) == (
        100.0, 99_000.0)
    assert world.sell().json()["transaction"]["value"] == 104_000.0
    assert world.rows() == [("SELL", "PAYTM", 100.0, 99_000.0), ("SELL", "EEE", 200.0, 104_000.0)]
    assert world.store.load().holdings == []


@pytest.mark.parametrize("old", OLD)
def test_an_old_purchase_can_be_sold_before_any_screen_was_opened(world, old):
    _nse_since_1995(world, BONUS)
    _beside(world, old)
    assert world.sell("PAYTM").status_code == 200


def test_nse_is_asked_for_no_day_before_its_list_begins_and_once(world):
    _nse_since_1995(world, BONUS)
    _beside(world, "0205-09-25")
    for _ in range(3):
        world.shown()
    world.sell("PAYTM")
    asked = world.nse.market_reads
    assert min(a for a, _b in asked) == FIRST and max(b for _a, b in asked) == FRIDAY
    assert len(asked) == len(set(asked)) == 32          # a year each, 1995 to 2026


def test_an_old_purchase_gets_what_went_ex_since_1995(world):
    """100 bought in 1992, a 1:1 bonus in 2004 and Friday's: 400 shares that cost Rs 1,00,000."""
    _nse_since_1995(world, BONUS, _row("Bonus 1:1", ex="01-Jul-2004"))
    world.book(_held(bought="1992-05-10"))
    assert world.shown() == (400.0, 250.0, 520.0, 108.0)
    assert world.sell().json()["transaction"]["qty"] == 400.0


def test_a_list_that_reaches_back_to_1995_is_opened_again_without_reading_every_date(world):
    """The list since 1995 has 44,000 rows: to parse each date took half a second an open."""
    _nse_since_1995(world, BONUS)
    _beside(world, "1992-05-10")
    world.shown()
    read, parse = [], ce._parse_nse_date
    world.mp.setattr(ce, "_parse_nse_date", lambda raw: read.append(raw) or parse(raw))
    assert world.shown()[0] == 200.0
    assert len(read) < 20


# -- The evening sync's second source --------------------------------------------------------

@pytest.mark.parametrize("old", OLD)
def test_the_sync_reads_the_markets_list_beside_an_old_purchase(world, old):
    """NSE's own lists for both stocks fail. The market's answers for each stock it names."""
    _nse_since_1995(world, BONUS, _row("Annual General Meeting", ex="12-Aug-2026", symbol="PAYTM"),
                    own={"EEE": DOWN, "PAYTM": DOWN})
    _beside(world, old)
    synced = world.sync()
    assert (synced["applied"], synced["unread"]) == (1, {})
    assert {h.symbol: h.adj_qty for h in world.store.load().holdings} == {
        "EEE": 200.0, "PAYTM": 100.0}


@pytest.mark.parametrize("since, answers", [("1995-01-01", True), ("1995-01-02", False)])
def test_a_stored_list_since_1995_answers_for_an_older_purchase(world, since, answers):
    world.listed(DOWN)
    _stored([BONUS, OTHER], first=since)
    for read in (cal.actions_between, cal.known_actions):
        assert (read(date(1992, 5, 10), FRIDAY)[0] is not None) is answers


# -- A hand sale when the market's list does not answer ----------------------------------------

@pytest.mark.parametrize("market", [DOWN, []], ids=["no answer", "an empty answer"])
def test_the_stocks_own_list_answers_a_hand_sale(world, market):
    world.listed(market, own={"EEE": [BONUS, _row("Dividend - Rs 20 Per Share", ex="12-Oct-2026")]})
    world.book()
    sold = world.sell()
    assert sold.status_code == 200, sold.text
    txn = sold.json()["transaction"]
    assert (txn["qty"], txn["value"], txn["realized_pnl"]) == (200.0, 104_000.0, 6_000.0)
    assert world.rows() == [("DIV", "EEE", 0.0, 2_000.0), ("SELL", "EEE", 200.0, 104_000.0)]
    assert world.store.load().cash_deployable == pytest.approx(
        CASH + 2_000.0 + 104_000.0 - txn["costs"]["total"], abs=0.001)


def test_an_own_list_without_an_action_since_the_buy_is_an_answer(world):
    """Its rows are from before the buy, so nothing is due and the fall is real: 100 shares at 520."""
    world.listed(DOWN, own={"EEE": [_row("Bonus 1:1", ex="12-Aug-2024"),
                                    _row("Dividend - Rs 5 Per Share", ex="25-Sep-2026")]})
    world.book()
    assert world.sell().status_code == 200
    assert world.rows() == [("SELL", "EEE", 100.0, 52_000.0)]


def test_the_sale_is_what_the_sync_would_have_booked(world):
    """The same silence from the market, the same answer from the stock's own list."""
    own = {"EEE": [_row("Bonus 1:2"), DIVIDEND]}
    world.listed(DOWN, own=own)
    world.book()
    sold = world.sell().json()["transaction"]["qty"]
    world.listed(DOWN, own=own)
    world.book()
    world.sync()
    assert sold == world.store.load().holdings[0].adj_qty == 150.0


@pytest.mark.parametrize("market", [DOWN, []], ids=["no answer", "an empty answer"])
@pytest.mark.parametrize("own", [DOWN, []], ids=["own fails", "own is empty"])
def test_the_sale_is_refused_when_the_stocks_own_list_says_nothing_either(world, market, own):
    world.listed(market, own={"EEE": own})
    world.book()
    before = world.files()
    refused = world.sell()
    assert refused.status_code == 503
    assert "Try again in a few minutes" in refused.json()["detail"]
    assert world.files() == before


def test_the_own_list_is_asked_for_under_nses_code(world, monkeypatch):
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(REGISTRY))
    world.listed(DOWN, own={"CANBK": [_row("Bonus 1:1", symbol="CANBK")]})
    world.closes = {"CANARABANK": (520.0, FRIDAY)}
    world.book(_held("CANARABANK"))
    assert world.sell("CANARABANK").json()["transaction"]["qty"] == 200.0


def test_a_fund_whose_own_list_failed_is_not_asked_for_twice(world):
    """Also when the minute a failed question stands for is over by then."""
    clock = {"now": 1000.0}

    def later():
        clock["now"] += 61.0
        return clock["now"]
    world.mp.setattr(cal, "_now", later)
    world.listed([OTHER], own={"GOLDBEES": DOWN})
    world.closes["GOLDBEES"] = (102.0, FRIDAY)
    world.book(_held("GOLDBEES", sector="index"))
    assert world.sell("GOLDBEES").status_code == 503
    assert world.asked_for("GOLDBEES") == 1


def test_a_screen_asks_for_no_stock_by_itself_when_the_markets_list_fails(world):
    """A question for each holding would hold NSE and the screen for as many answers."""
    world.listed(DOWN, own={"EEE": [BONUS]})
    world.book()
    world.shown()
    assert world.asked_for("EEE") == 0


def test_a_long_read_of_the_market_does_not_hold_a_sale(world):
    """The screen's read since 1995 takes 41 s. A sale waits for it, gives up, and asks for its
    stock: that question has a turn of its own."""
    world.listed([OTHER], own={"EEE": [BONUS]})
    world.book()
    reading, done, asked = threading.Event(), threading.Event(), world.nse.actions

    def slow(segment="equities", symbol=None, **k):
        if symbol is None:
            reading.set()
            assert done.wait(20)
        return asked(segment, symbol=symbol, **k)
    world.mp.setattr(world.nse, "actions", slow)
    world.mp.setattr(cal, "_ASK_WAIT_S", 0.2)
    screen = threading.Thread(target=ca.counted_at, args=(world.store.load(), {"EEE": FRIDAY}))
    screen.start()
    try:
        assert reading.wait(10)
        sold = world.sell()
    finally:
        done.set()
        screen.join(20)
    assert sold.status_code == 200, sold.text
    assert sold.json()["transaction"]["qty"] == 200.0
