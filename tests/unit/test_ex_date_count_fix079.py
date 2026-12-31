"""
tests/unit/test_ex_date_count_fix079.py
=======================================
FIX-079: on an ex-date the screen and a hand sale use the new share count.

The rule, checked apart from the code that applies it: shares and price belong together. A close
of the ex-date or later is a price of the new shares, so it is multiplied by the new count; a
close from before it is a price of the old shares and keeps the old count. The evening sync books
the action a session later, so until then the count is worked out where the close is used. Looking
writes nothing. A sale, which moves money, books the action first, or is refused when nobody can
say whether there is one. NSE's list for the whole market never holds a fund or a small-company
(SME) stock, so its silence about one says nothing: NSE is asked for that stock by itself.

The holding is 100 shares bought at Rs 1,000 on 25 Sep 2026. A 1:1 bonus goes ex on Friday 23 Oct
2026, whose close is Rs 520: 200 shares at an average of Rs 500, worth Rs 1,04,000, 4% up. The
old count read 48% down and a sale credited Rs 52,000.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import date, datetime

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from services.api import behind
from backend.shared.schemas.portfolio import Holding, Portfolio, TransactionRecord
from core.intelligence.rl import nse_calendar
from core.intelligence.rl.workflows.daily_review import SessionClose
from core.portfolio import corp_actions as ca
from core.portfolio.pricing import PriceUnavailableError
from core.portfolio.store import PortfolioStore
from services.data.fetchers import bhavcopy
from services.data.fetchers import corporate_action_list as cal
from services.data.stores.eod_store import COLUMNS, EodStore
from tests.unit.test_corp_actions_unread_fix075 import DOWN, OTHER, _answers, _stored
from tests.unit.test_corp_sync_fix017 import REGISTRY

THURSDAY, FRIDAY = date(2026, 10, 22), date(2026, 10, 23)
BOUGHT = "2026-09-25"
CASH = 10_000.0
SALE_COSTS = 123.22     # on Rs 1,04,000: STT 104, NSE 3.19, SEBI 0.10, GST 0.59, DP 15.34


def _row(subject, ex="23-Oct-2026", symbol="EEE"):
    return {"symbol": symbol, "series": "EQ", "subject": subject, "exDate": ex}


BONUS = _row("Bonus 1:1")
DIVIDEND = _row("Dividend - Rs 20 Per Share")
SPLIT_10 = "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 1/- Per Share"
# What NSE's stored listing says each stock is. The whole market's list holds the first two alone.
LISTING = {"EEE": {"series": "EQ", "isin": "INE000E01011"},
           "PAYTM": {"series": "EQ", "isin": "INE982J01020"},
           "GOLDBEES": {"series": "EQ", "isin": "INF204KB17I5"},
           "NIFTYBEES": {"series": "EQ", "isin": "INF204KB14I2"},
           "ANLON": {"series": "SM", "isin": "INE01WM01018"}}


def _held(symbol="EEE", *, qty=100.0, price=1000.0, bought=BOUGHT, sector="automobile"):
    return Holding(symbol=symbol, sector=sector, qty=qty, avg_buy_price=price,
                   adj_avg_price=price, adj_qty=qty, buy_date=bought)


class World:
    """One book, its closes and NSE's answers. `closes` maps a symbol to (close, the bar's day)."""

    def __init__(self, tmp_path, monkeypatch):
        self.mp, self.dir = monkeypatch, tmp_path / "pf"
        self.closes = {"EEE": (520.0, FRIDAY)}
        self.store = PortfolioStore(user_id="primary", base_dir=str(self.dir))
        app = FastAPI()
        app.include_router(papi.router)
        self.client = TestClient(app)
        self.nse = self.listed([BONUS, OTHER])

    def quote(self, symbol, on):
        if symbol not in self.closes:
            raise PriceUnavailableError(symbol)
        close, day = self.closes[symbol]
        return SessionClose(close, day, "agree"), FRIDAY

    def listed(self, market, own=None):
        """NSE lists `market` for every equity, and each stock's own rows out of it. `own`: the
        answers for stocks that list never holds, {symbol: rows, or the exception raised}."""
        cal.forget_actions()
        stock = {} if isinstance(market, Exception) else {
            r["symbol"]: [x for x in market if x["symbol"] == r["symbol"]] for r in market}
        self.nse = _answers(self.mp, market=market, stock={**stock, **(own or {})})
        return self.nse

    def asked_for(self, symbol):
        """How often NSE was asked for this stock by itself."""
        return self.nse.asked.count(symbol)

    def book(self, *held, cash=CASH, **kw):
        self.store.save(Portfolio(user_id="primary", holdings=list(held) or [_held()],
                                  cash_deployable=cash, capital_in=110_000.0, **kw))
        return self.store

    def no_trade_on_friday(self):
        """FIX-086: NSE's list of Friday is in, without EEE: Thursday's close is its last."""
        EodStore().save_day(FRIDAY, pd.DataFrame(
            [{**{c: 0.0 for c in COLUMNS}, "symbol": "OTHER", "series": "EQ",
              "date": FRIDAY.isoformat(), "close": 50.0, "volume": 5_000.0}]))

    def sync(self, day=FRIDAY):
        return ca.sync_corp_actions(self.store, day)

    def files(self):
        """Every file of the book, byte for byte."""
        return {str(p.relative_to(self.dir)): p.read_bytes()
                for p in sorted(self.store._dir.rglob("*")) if p.is_file() and p.suffix != ".lock"}

    def shown(self, symbol="EEE"):
        """(shares, average, close, P&L %) of a holding on the Portfolio screen."""
        answer = self.client.get("/portfolio")
        assert answer.status_code == 200, answer.text[:300]
        h = next(h for h in answer.json()["holdings"] if h["symbol"] == symbol)
        return h["adj_qty"], h["adj_avg_price"], h["last_close"], h["pnl_pct"]

    def sell(self, symbol="EEE"):
        return self.client.delete(f"/portfolio/holdings/{symbol}")

    def rows(self):
        return [(t.side, t.symbol, t.qty, t.value) for t in self.store.load_transactions()]


@pytest.fixture
def world(tmp_path, monkeypatch):
    w = World(tmp_path, monkeypatch)
    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(w.dir))
    monkeypatch.setattr(papi, "promote_symbol", lambda *a, **k: {"status": "test"})
    monkeypatch.setattr(papi, "demote_symbol", lambda *a, **k: False)
    monkeypatch.setattr(papi, "session_close", lambda sym, on: w.quote(sym, on))
    monkeypatch.setattr(papi, "close_on", lambda sym, on: w.quote(sym, on)[0].close)
    monkeypatch.setattr(papi.settings, "DISCOVERY_BHAVCOPY_DIR", str(tmp_path / "eod"))
    monkeypatch.setattr(nse_calendar, "now_ist", lambda: datetime(
        2026, 10, 23, 19, 30, tzinfo=nse_calendar.IST))
    listing = tmp_path / "listing.json"
    listing.write_text(json.dumps({"as_of": "2026-10-23", "securities": LISTING}))
    monkeypatch.setattr(bhavcopy, "_listing_path", lambda: listing)
    return w


# -- The card's example --------------------------------------------------------------------

def test_the_screen_counts_the_bonus_from_its_ex_date_and_writes_nothing(world):
    world.book()
    before = world.files()
    assert world.shown() == (200.0, 500.0, 520.0, 4.0)
    assert world.files() == before
    assert world.store.load().holdings[0].adj_qty == 100.0


@pytest.mark.parametrize("synced_first", [False, True])
def test_a_hand_sale_on_the_ex_date_credits_the_new_shares(world, synced_first):
    world.book()
    if synced_first:
        assert world.sync()["applied"] == 1
    sold = world.sell()
    assert sold.status_code == 200, sold.text
    txn = sold.json()["transaction"]
    assert (txn["qty"], txn["price"], txn["value"]) == (200.0, 520.0, 104_000.0)
    assert (txn["cost_basis"], txn["realized_pnl"], txn["pnl_pct"]) == (500.0, 4_000.0, 4.0)
    assert txn["costs"]["total"] == pytest.approx(SALE_COSTS, abs=0.001)
    book = world.store.load()
    assert book.holdings == []
    assert book.cash_deployable == pytest.approx(CASH + 104_000.0 - SALE_COSTS, abs=0.001)
    assert world.rows() == [("SELL", "EEE", 200.0, 104_000.0)]
    assert world.sell().status_code == 404
    assert world.store.load().cash_deployable == book.cash_deployable


def test_the_sync_books_the_bonus_once_after_the_screen_showed_it(world):
    world.book()
    world.shown()
    world.sync()
    held = world.store.load().holdings[0]
    assert (held.adj_qty, held.adj_avg_price) == (200.0, 500.0)
    assert world.shown() == (200.0, 500.0, 520.0, 4.0)


def test_the_count_is_worked_out_on_a_copy_and_says_nothing_was_applied(world, caplog):
    """An open screen is not a booking: the book in hand keeps its shares, and the log, which the
    owner reads for what was booked, gets no "applied" line."""
    world.listed([BONUS, DIVIDEND, _row("Dividend 150%", ex="25-Aug-2026"), OTHER])
    world.book()
    stored = world.store.load()
    before = stored.model_dump_json()
    with caplog.at_level("INFO"):
        counted, due = ca.counted_at(stored, {"EEE": FRIDAY})
    assert counted.holdings[0].adj_qty == 200.0
    assert [(t.side, t.symbol) for t in due] == [("DIV", "EEE")]
    assert stored.model_dump_json() == before
    assert "applied" not in caplog.text and "percent" not in caplog.text
    with caplog.at_level("INFO"):
        world.sync()
    assert "applied bonus" in caplog.text


# -- Shares and price belong together ------------------------------------------------------

def test_a_close_from_before_the_ex_date_keeps_the_old_count(world):
    """No Friday bar yet: Thursday's Rs 1,040 is a price of the old shares."""
    world.book()
    world.closes["EEE"] = (1040.0, THURSDAY)
    world.no_trade_on_friday()
    assert world.shown() == (100.0, 1000.0, 1040.0, 4.0)
    assert world.sell().json()["transaction"]["value"] == 104_000.0
    assert world.rows() == [("SELL", "EEE", 100.0, 104_000.0)]


def test_each_holding_is_counted_at_its_own_close(world):
    world.listed([BONUS, _row("Bonus 1:1", symbol="FFF"), OTHER])
    world.book(_held(), _held("FFF"))
    world.closes = {"EEE": (520.0, FRIDAY), "FFF": (1040.0, THURSDAY)}
    assert world.shown("EEE") == (200.0, 500.0, 520.0, 4.0)
    assert world.shown("FFF") == (100.0, 1000.0, 1040.0, 4.0)


def test_one_list_reaches_from_the_oldest_buy_to_the_newest_close(world):
    world.book(_held(bought="2026-01-05"), _held("FFF"))
    world.closes = {"EEE": (1040.0, THURSDAY), "FFF": (1000.0, FRIDAY)}
    world.shown()
    assert world.nse.market_reads == [(date(2026, 1, 5), FRIDAY)]


def test_an_undated_close_is_taken_as_the_session_asked_for(world):
    world.book()
    world.closes["EEE"] = (520.0, None)
    world.no_trade_on_friday()
    assert world.shown()[0] == 200.0
    assert world.sell().json()["transaction"]["qty"] == 200.0


@pytest.mark.parametrize("bought, shares", [("2026-10-22", 200.0), ("2026-10-23", 100.0)])
def test_only_shares_held_before_the_ex_date_get_the_bonus(world, bought, shares):
    world.book(_held(bought=bought))
    assert world.shown()[0] == shares
    assert world.sell().json()["transaction"]["qty"] == shares


@pytest.mark.parametrize("rows", [
    [_row("Bonus 1:1"), _row("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- "
                             "Per Share", ex="12-Oct-2026")],
    [_row("Bonus 1:1/Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share")],
    [_row("Bonus 1:1"), _row("Bonus 1:1 (Revised)")],
    [_row("Bonus 1:1"), _row("Bonus 2:1")],
    [_row("Bonus Preference Shares 21:1")],
    [_row("Dividend - Rs 20 Per Share", ex="12-Oct-2026"), _row("Bonus 1:1")],
    [_row("Interim Dividend - Rs 5 Per Share"), _row("Bonus 1:1")],
    [_row("Dividend 150%"), _row("Rights 1:5 @ Premium Rs 10")],
    [_row("Bonus 1:1", ex="26-Oct-2026")],
], ids=["bonus and split", "one row for both", "reworded", "two ratios", "preference",
        "dividend before", "same day", "no amount", "not yet ex"])
def test_the_screen_shows_what_the_next_sync_books(world, rows):
    world.listed([*rows, OTHER])
    world.book()
    shown = world.client.get("/portfolio").json()["holdings"][0]
    world.sync()
    booked = world.store.load().holdings[0]
    for field in ("adj_qty", "adj_avg_price", "dividends_received"):
        assert shown[field] == pytest.approx(getattr(booked, field)), field
    assert [a["key"] for a in shown["applied_actions"]] == [a.key for a in booked.applied_actions]


def test_a_stock_is_looked_up_under_nses_code(world, monkeypatch):
    """The book says CANARABANK; NSE lists it as CANBK."""
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(REGISTRY))
    world.listed([_row("Bonus 1:1", symbol="CANBK"), OTHER])
    world.book(_held("CANARABANK"))
    world.closes = {"CANARABANK": (520.0, FRIDAY)}
    assert world.shown("CANARABANK") == (200.0, 500.0, 520.0, 4.0)
    assert world.sell("CANARABANK").json()["transaction"]["qty"] == 200.0


def test_an_older_purchase_gets_the_bonus_the_newest_one_missed(world):
    """FIX-077: 100 bought on 5 Jan at 1,000 were added to 100 bought on the ex-date at 520. The
    bonus is for the older ones: 200 + 100 = 300 shares that cost 1,52,000. At 520 they are worth
    1,56,000, 2.63% up; on the 200 shares of the book, 1,04,000."""
    world.book(_held(bought="2026-10-23", price=520.0))
    world.store.add_holding(_held(bought="2026-01-05"))
    before = world.files()
    shares, average, _close, pnl = world.shown()
    assert (shares, round(average, 4), pnl) == (300.0, 506.6667, 2.63)
    assert world.files() == before
    assert world.nse.market_reads == [(date(2026, 1, 5), FRIDAY)]
    txn = world.sell().json()["transaction"]
    assert (txn["qty"], txn["value"], txn["realized_pnl"]) == (300.0, 156_000.0, 4_000.0)


# -- A stock the whole market's list never holds --------------------------------------------

FUND = {"GOLDBEES": [_row(SPLIT_10, symbol="GOLDBEES")]}


def _fund(world, **kw):
    """100 units bought at Rs 1,000; a 10-for-1 split goes ex on Friday, whose close is Rs 102:
    1,000 units at Rs 100, 2% up. Read as "no split", 89.8% down and a sale of Rs 10,200."""
    world.closes["GOLDBEES"] = (102.0, FRIDAY)
    return world.book(_held("GOLDBEES", sector="index"), _held(), **kw)


def test_a_funds_split_is_read_from_its_own_list(world):
    world.listed([BONUS, OTHER], own=FUND)
    _fund(world)
    before = world.files()
    assert world.shown("GOLDBEES") == (1000.0, 100.0, 102.0, 2.0)
    assert world.shown() == (200.0, 500.0, 520.0, 4.0)
    assert world.files() == before
    txn = world.sell("GOLDBEES").json()["transaction"]
    assert (txn["qty"], txn["value"], txn["realized_pnl"]) == (1000.0, 102_000.0, 2_000.0)


def test_a_fund_whose_own_list_fails_is_not_sold_and_its_neighbour_is_still_counted(world):
    world.listed([BONUS, OTHER], own={"GOLDBEES": DOWN})
    _fund(world)
    before = world.files()
    assert world.shown("GOLDBEES") == (100.0, 1000.0, 102.0, -89.8)
    assert world.shown() == (200.0, 500.0, 520.0, 4.0)
    refused = world.sell("GOLDBEES")
    assert refused.status_code == 503 and "GOLDBEES was not removed" in refused.json()["detail"]
    assert world.files() == before
    assert world.sell().json()["transaction"]["qty"] == 200.0


def test_the_shares_shown_as_stored_are_named_in_one_line(world, caplog):
    world.listed([BONUS, OTHER], own={"GOLDBEES": DOWN, "ANLON": DOWN})
    world.closes["ANLON"] = (102.0, FRIDAY)
    _fund(world)
    world.store.add_holding(_held("ANLON"))
    caplog.clear()
    world.shown()
    [line] = [r.getMessage() for r in caplog.records if "shown as stored" in r.getMessage()]
    assert "ANLON, GOLDBEES" in line and "EEE" not in line


def test_a_main_board_company_the_list_does_not_name_had_no_action(world):
    """The list holds every action of one, so its silence is an answer: no second question."""
    world.closes["PAYTM"] = (990.0, FRIDAY)
    world.book(_held("PAYTM"))
    assert world.shown("PAYTM") == (100.0, 1000.0, 990.0, -1.0)
    assert world.sell("PAYTM").json()["transaction"]["qty"] == 100.0
    assert world.asked_for("PAYTM") == 0


@pytest.mark.parametrize("stock", ["ANLON", "NEWCO", "PAYTM"])
def test_a_stock_that_may_not_be_a_main_board_company_is_asked_for(world, stock):
    """A small company, one in no listing yet, and any stock when there is no listing."""
    if stock == "PAYTM":
        bhavcopy._listing_path().unlink()
    world.listed([OTHER], own={stock: [_row("Bonus 1:1", symbol=stock)]})
    world.closes[stock] = (520.0, FRIDAY)
    world.book(_held(stock))
    assert world.shown(stock) == (200.0, 500.0, 520.0, 4.0)
    assert world.sell(stock).json()["transaction"]["qty"] == 200.0


def test_a_stock_the_list_names_needs_no_question_of_its_own(world):
    """FFF is in no listing, but the whole market's list has its bonus: that is the answer, also
    when NSE does not answer for FFF alone."""
    world.listed([_row("Bonus 1:1", symbol="FFF"), OTHER], own={"FFF": DOWN})
    world.closes["FFF"] = (520.0, FRIDAY)
    world.book(_held("FFF"))
    assert world.shown("FFF") == (200.0, 500.0, 520.0, 4.0)
    assert world.sell("FFF").json()["transaction"]["qty"] == 200.0
    assert world.asked_for("FFF") == 0


def test_a_funds_own_list_is_asked_once_a_day(world):
    world.listed([BONUS, OTHER], own=FUND)
    _fund(world)
    for _ in range(3):
        assert world.shown("GOLDBEES")[0] == 1000.0
    assert world.sell("GOLDBEES").status_code == 200
    assert (world.asked_for("GOLDBEES"), len(world.nse.market_reads)) == (1, 1)


def test_a_funds_list_read_before_the_day_of_the_close_is_read_again(world, monkeypatch):
    """Read on Thursday it cannot answer for Friday: NSE may have added a row since."""
    class Thursday(cal.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 10, 22, 18, 0, tzinfo=tz)
    world.listed([OTHER], own={"GOLDBEES": []})
    with monkeypatch.context() as clock:
        clock.setattr(cal, "datetime", Thursday)
        assert cal.known_rows_of("GOLDBEES", THURSDAY) == ([], "")
        assert cal.known_rows_of("GOLDBEES", THURSDAY) == ([], "")
    assert world.asked_for("GOLDBEES") == 1
    world.nse.stock["GOLDBEES"] = FUND["GOLDBEES"]
    assert cal.known_rows_of("GOLDBEES", FRIDAY) == (FUND["GOLDBEES"], "")


def test_a_failed_ask_for_a_fund_stands_a_minute_and_holds_nothing_else_back(world):
    world.listed([BONUS, OTHER], own={"GOLDBEES": DOWN, "ANLON": [_row("Bonus 1:1", symbol="ANLON")]})
    clock = {"now": 1000.0}
    world.mp.setattr(cal, "_now", lambda: clock["now"])
    _fund(world)
    for _ in range(3):
        assert world.shown("GOLDBEES")[0] == 100.0
    assert world.asked_for("GOLDBEES") == 1
    assert cal.known_rows_of("ANLON", FRIDAY)[0]                 # another stock is still asked for
    world.nse.stock["GOLDBEES"] = FUND["GOLDBEES"]
    clock["now"] += 59.0
    assert world.shown("GOLDBEES")[0] == 100.0
    clock["now"] += 2.0
    assert world.shown("GOLDBEES")[0] == 1000.0


def test_a_failed_market_list_is_not_taken_for_a_failed_fund(world):
    """Each has its own minute: the market's list may answer though a fund's did not."""
    world.listed(DOWN, own=FUND)
    assert cal.known_actions(date(2026, 9, 25), FRIDAY)[0] is None
    assert cal.known_rows_of("GOLDBEES", FRIDAY) == (FUND["GOLDBEES"], "")


# -- Dividends -----------------------------------------------------------------------------

@pytest.mark.parametrize("synced_first", [False, True])
def test_a_dividend_is_in_the_gain_and_credited_once_by_the_sale(world, synced_first):
    """Rs 20 a share on 100 shares, close Rs 990: 1,000 down on the price, 2,000 received."""
    world.listed([DIVIDEND, OTHER])
    world.book()
    world.closes["EEE"] = (990.0, FRIDAY)
    if synced_first:
        world.sync()
    assert world.shown() == (100.0, 1000.0, 990.0, 1.0)
    txn = world.sell().json()["transaction"]
    assert txn["realized_pnl"] == 1_000.0
    assert world.rows() == [("DIV", "EEE", 0.0, 2_000.0), ("SELL", "EEE", 100.0, 99_000.0)]
    dividend, sale = world.store.load_transactions()
    assert (dividend.cash_before, dividend.cash_after) == (CASH, CASH + 2_000.0)
    assert (dividend.date, sale.cash_before) == ("2026-10-23", CASH + 2_000.0)
    assert world.store.load().cash_deployable == pytest.approx(
        CASH + 2_000.0 + 99_000.0 - txn["costs"]["total"], abs=0.001)


def test_a_dividend_is_in_the_gain_of_a_book_that_keeps_no_cash(world):
    world.listed([DIVIDEND, OTHER])
    world.book(cash=None)
    world.closes["EEE"] = (990.0, FRIDAY)
    assert world.shown() == (100.0, 1000.0, 990.0, 1.0)
    counted, due = ca.counted_at(world.store.load(), {"EEE": FRIDAY})
    assert (counted.cash_deployable, due) == (None, [])


def test_a_sync_between_the_sales_read_and_its_lock_books_nothing_twice(world):
    """The evening sync applies the bonus and the dividend while the sale waits for its price."""
    world.listed([DIVIDEND, BONUS, OTHER])
    world.book()
    first = world.quote

    def slow(symbol, on):
        world.sync()
        return first(symbol, on)
    world.mp.setattr(papi, "session_close", slow)
    assert world.sell().json()["transaction"]["qty"] == 200.0
    assert [r[0] for r in world.rows()] == ["DIV", "SELL"]


def test_with_no_price_the_sale_is_at_the_cost_read_with_the_shares(world):
    """The sync halves the average and doubles the shares while the price is looked for: at cost
    that is still Rs 1,00,000, not 200 shares at the old Rs 1,000."""
    world.book()

    def none(symbol, on):
        world.sync()
        raise PriceUnavailableError(symbol)
    world.mp.setattr(papi, "session_close", none)
    world.mp.setattr(papi, "close_on", none)
    txn = world.sell().json()["transaction"]
    assert (txn["qty"], txn["price"], txn["value"], txn["realized_pnl"]) == (
        200.0, 500.0, 100_000.0, 0.0)


# -- When no list answers ------------------------------------------------------------------

def test_with_no_list_the_screen_answers_and_the_sale_is_refused(world):
    world.book()
    world.listed(DOWN)
    before = world.files()
    assert world.shown() == (100.0, 1000.0, 520.0, -48.0)
    refused = world.sell()
    assert refused.status_code == 503
    assert "EEE was not removed" in refused.json()["detail"]
    assert "Try again in a few minutes" in refused.json()["detail"]
    assert world.files() == before


def test_a_fault_in_the_count_shows_the_stored_shares(world):
    world.book()

    def broken(first, on):
        raise RuntimeError("a fault in the reader")
    world.mp.setattr(ca, "known_actions", broken)
    assert world.shown() == (100.0, 1000.0, 520.0, -48.0)


def test_with_no_list_and_no_price_the_sale_is_at_cost(world):
    """Rs 1,00,000 on either count, so nothing has to be known."""
    world.book()
    world.listed(DOWN)
    world.closes = {}
    txn = world.sell().json()["transaction"]
    assert (txn["qty"], txn["price"], txn["realized_pnl"]) == (100.0, 1000.0, 0.0)


def test_with_no_cash_kept_a_holding_is_removed_without_a_list(world):
    world.book(cash=None)
    world.listed(DOWN)
    assert world.sell().status_code == 200
    assert world.store.load().holdings == [] and world.rows() == []


def test_a_holding_whose_buy_date_cannot_be_read_can_still_be_sold(world):
    """A file import takes any text as a date. Waiting will not make it readable."""
    world.book(_held(bought="25/09/2026"), _held("FFF"))
    world.listed([BONUS, _row("Bonus 1:1", symbol="FFF"), OTHER])
    world.closes["FFF"] = (520.0, FRIDAY)
    assert world.shown("EEE")[0] == 100.0
    assert world.shown("FFF")[0] == 200.0             # its neighbour is still counted
    assert world.sell("EEE").json()["transaction"]["qty"] == 100.0


def test_a_slow_nse_does_not_hold_the_screen_and_its_answer_is_kept(world):
    world.book()
    answer, asked = threading.Event(), world.nse.actions

    def slow(*a, **k):
        assert answer.wait(20)
        return asked(*a, **k)
    world.mp.setattr(world.nse, "actions", slow)
    world.mp.setattr(papi, "_ACTIONS_WAIT_S", 0.2)
    world.mp.setattr(behind, "INLINE", False)             # FIX-101: really behind the page
    with world.client:                     # one event loop for every request, as the app has
        try:
            started = time.monotonic()
            assert world.shown()[0] == 100.0
            assert time.monotonic() - started < 5.0
        finally:
            answer.set()
        until = time.monotonic() + 10
        while world.shown()[0] != 200.0 and time.monotonic() < until:
            time.sleep(0.02)
        assert world.shown()[0] == 200.0
        assert behind.wait_idle(10)
    assert len(world.nse.market_reads) == 1


def test_a_new_close_waits_for_the_list_that_counts_its_shares(world):
    """FIX-101: the screen does not wait for NSE. Friday's close is on disk, the list on
    hand was read on Thursday: showing Rs 520 against 100 shares would read 48% down."""
    world.book()
    cal._cache_path().parent.mkdir(parents=True, exist_ok=True)
    _stored([_row("Dividend - Rs 2", ex="01-Oct-2026", symbol="PAYTM")],
            first="2025-11-01", to="2026-10-22", read="2026-10-22")    # one request's span
    papi._settled_save(("EEE", THURSDAY), SessionClose(1040.0, THURSDAY, "nse"))
    papi._settled_save(("EEE", FRIDAY), SessionClose(520.0, FRIDAY, "nse"))
    answer, asked = threading.Event(), world.nse.actions

    def slow(*a, **k):
        answer.wait(20)
        return asked(*a, **k)
    world.mp.setattr(world.nse, "actions", slow)
    world.mp.setattr(behind, "INLINE", False)
    try:
        assert world.shown() == (100.0, 1000.0, 1040.0, 4.0)
        # Every close is on hand and only the list is awaited: the page is told to read again.
        assert world.client.get("/portfolio").json()["refreshing"] is True
    finally:
        answer.set()
        assert behind.wait_idle(20)
    assert world.shown() == (200.0, 500.0, 520.0, 4.0)
    assert world.client.get("/portfolio").json()["refreshing"] is False


# -- How often NSE is asked ----------------------------------------------------------------

def test_opening_the_screen_again_asks_nothing(world):
    world.book()
    for _ in range(3):
        assert world.shown()[0] == 200.0
    assert world.sell().status_code == 200
    assert len(world.nse.market_reads) == 1


def test_the_stored_list_answers_without_asking(world):
    world.book()
    _stored([BONUS, OTHER])
    assert world.shown()[0] == 200.0
    assert world.nse.market_reads == []


@pytest.mark.parametrize("kept", [
    {"read": "2026-10-22"},                    # read the evening before
    {"to": "2026-10-22"},                      # asked only up to the day before
    {"first": "2026-09-28"},                   # starts after the buy
])
def test_a_stored_list_that_does_not_reach_the_day_is_not_used(world, kept):
    world.book()
    _stored([OTHER], **kept)
    assert world.shown()[0] == 200.0
    assert len(world.nse.market_reads) == 1


def test_a_stored_list_with_no_row_in_two_months_is_not_used(world):
    world.book()
    _stored([])
    assert world.shown()[0] == 200.0


def test_a_later_day_or_an_older_holding_asks_again(world):
    listed, why = cal.known_actions(date(2026, 9, 25), THURSDAY)
    assert (listed.covers_to, why) == ("2026-10-22", "")
    cal.known_actions(date(2026, 9, 25), FRIDAY)
    cal.known_actions(date(2026, 1, 5), FRIDAY)
    cal.known_actions(date(2026, 9, 25), FRIDAY)
    assert [a[1] for a in world.nse.market_reads] == [THURSDAY, FRIDAY, FRIDAY]
    assert world.nse.market_reads[-1][0] == date(2026, 1, 5)


def test_a_newer_holding_does_not_narrow_the_list_an_older_one_needs(world):
    old, new = date(2026, 1, 5), date(2026, 9, 25)
    cal.known_actions(old, THURSDAY)
    cal.known_actions(new, FRIDAY)
    cal.known_actions(old, FRIDAY)
    assert [a[:2] for a in world.nse.market_reads] == [(old, THURSDAY), (old, FRIDAY)]


def test_a_failed_ask_is_not_repeated_for_a_minute(world):
    world.book()
    world.listed(DOWN)
    clock = {"now": 1000.0}
    world.mp.setattr(cal, "_now", lambda: clock["now"])
    for _ in range(3):
        assert world.shown()[0] == 100.0
    assert len(world.nse.market_reads) == 1
    world.nse.market = [BONUS, OTHER]
    clock["now"] += 59.0
    assert world.shown()[0] == 100.0
    clock["now"] += 2.0
    assert world.shown()[0] == 200.0


def test_requests_at_once_make_one_ask(world):
    asked = world.nse.actions

    def slow(*a, **k):
        time.sleep(0.2)
        return asked(*a, **k)
    world.mp.setattr(world.nse, "actions", slow)
    gate, found = threading.Barrier(8), []

    def ask():
        gate.wait()
        found.append(cal.known_actions(date(2026, 9, 25), FRIDAY)[0])
    threads = [threading.Thread(target=ask) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(20)
    assert [f is not None for f in found] == [True] * 8
    assert len(world.nse.market_reads) == 1


# -- The other places that value a holding -------------------------------------------------

def _autopilot_buy(day=BOUGHT, symbol="EEE", qty=100.0, price=1000.0):
    return TransactionRecord(
        txn_id=f"b-{symbol}", date=day, ts=f"{day}T11:00:00+00:00", user_id="primary",
        symbol=symbol, side="BUY", qty=qty, price=price, value=qty * price, cash_before=110_000.0,
        cash_after=10_000.0, holding_qty_after=qty, source="autopilot")


class _FlatNifty:
    def preload(self, start, end):
        return True

    def close_on(self, d):
        return 100.0


@pytest.fixture
def flat_index(monkeypatch):
    monkeypatch.setattr(papi, "_benchmark", _FlatNifty)
    monkeypatch.setattr(papi, "_sensex", _FlatNifty)
    monkeypatch.setattr(papi, "_stock_closes", lambda: (lambda symbol, d: 100.0))


@pytest.mark.parametrize("rows, close, back", [
    ([BONUS], 520.0, 104_000.0), ([DIVIDEND], 990.0, 101_000.0)], ids=["bonus", "dividend"])
def test_every_buy_values_the_new_shares_and_the_dividend(world, flat_index, rows, close, back):
    world.listed([*rows, OTHER])
    world.book().append_transaction(_autopilot_buy())
    world.closes["EEE"] = (close, FRIDAY)
    before = world.files()
    buy = _autopilot_buy()
    paid = 100_000.0 + papi.costs.costs_of(buy).total
    answer = world.client.get("/portfolio/buys")
    assert answer.status_code == 200, answer.text[:300]
    shown = json.dumps(answer.json())
    assert f'"pct": {round((back / paid - 1) * 100, 2)}' in shown, shown[:600]
    assert world.files() == before


def test_the_record_page_shows_the_new_shares(world, flat_index):
    world.book().append_transaction(_autopilot_buy())
    [row] = world.client.get("/portfolio/record").json()["positions"]
    assert (row["qty"], row["pnl_pct"]) == (200.0, 4.0)


def test_a_book_with_no_valuation_yet_is_worth_the_new_shares(world):
    parked = Holding(symbol="NIFTYBEES", sector="index", qty=10, avg_buy_price=250.0,
                     adj_avg_price=250.0, adj_qty=10, buy_date=BOUGHT)
    world.listed([BONUS, OTHER], own={"NIFTYBEES": [_row(SPLIT_10, symbol="NIFTYBEES")]})
    world.closes["NIFTYBEES"] = (26.0, FRIDAY)
    world.book(parked=parked)
    shown = world.client.get("/portfolio/performance").json()
    assert (shown["market_value"], shown["parked"]) == (104_000.0 + 2_600.0, 2_600.0)
    assert shown["total_equity"] == 116_600.0
    assert world.store.load().parked.adj_qty == 10


def test_a_dividend_due_is_cash_in_a_book_with_no_valuation_yet(world):
    world.listed([DIVIDEND, OTHER])
    world.closes["EEE"] = (990.0, FRIDAY)
    world.book()
    shown = world.client.get("/portfolio/performance").json()
    assert (shown["market_value"], shown["cash"], shown["total_equity"]) == (
        99_000.0, 12_000.0, 111_000.0)
    assert world.store.load().cash_deployable == CASH


def _eod(day, closes):
    from services.data.stores.eod_store import COLUMNS, EodStore
    frame = pd.DataFrame([{**{c: 0.0 for c in COLUMNS}, "symbol": s, "series": "EQ",
                           "date": day.isoformat(), "close": c} for s, c in closes.items()])
    EodStore().save_day(day, frame)


@pytest.fixture
def sunday(world, monkeypatch, tmp_path):
    """The Sunday review after the ex-date, on the week's day files."""
    import core.delivery.weekly as wk
    monkeypatch.setattr(papi.settings, "DISCOVERY_BHAVCOPY_DIR", str(tmp_path / "eod"))
    monkeypatch.setattr(wk, "_narrate_weekly", lambda r: "h")
    monkeypatch.setattr(wk, "_active_shelf_ideas", lambda: [])
    monkeypatch.setattr(wk, "_safe_scorecard", lambda *a, **k: None)
    monkeypatch.setattr(wk, "_safe_weekly_ipos", lambda on: [])
    return lambda: wk.build_weekly_review("primary", date(2026, 10, 25), store=world.store)


def test_the_sunday_review_values_the_new_shares(world, sunday):
    """EEE Rs 1,04,000, FFF Rs 86,000 and cash Rs 10,000: 52%, 43% and 5% of Rs 2,00,000."""
    world.book(_held(), _held("FFF", qty=86.0, sector="pharma"))
    _eod(THURSDAY, {"EEE": 1040.0, "FFF": 1000.0})
    _eod(FRIDAY, {"EEE": 520.0, "FFF": 1000.0})
    before = world.files()
    review = sunday()
    assert {a["sector"]: a["weight_pct"] for a in review["allocation"]} == {
        "automobile": 52.0, "pharma": 43.0}
    assert review["cash_pct"] == 5.0
    assert {r["symbol"]: r["pnl_pct"] for r in review["laggards"]} == {"EEE": 4.0, "FFF": 0.0}
    assert world.files() == before


def test_the_sunday_review_keeps_the_old_shares_beside_an_older_close(world, sunday):
    """EEE did not trade on Friday, so its last close is Thursday's."""
    world.book(_held(), _held("FFF", qty=86.0, sector="pharma"))
    _eod(THURSDAY, {"EEE": 1040.0, "FFF": 1000.0})
    _eod(FRIDAY, {"FFF": 1000.0})
    review = sunday()
    assert {r["symbol"]: r["pnl_pct"] for r in review["laggards"]} == {"EEE": 4.0, "FFF": 0.0}


def test_the_sunday_review_values_the_index_units_after_their_split(world, sunday):
    """10 units bought at Rs 1,000 split 10 for 1: 100 units at Rs 102, Rs 10,200, beside EEE's
    Rs 1,04,000 and cash of Rs 10,000. On the old count the units are Rs 1,020."""
    world.listed([BONUS, OTHER], own={"NIFTYBEES": [_row(SPLIT_10, symbol="NIFTYBEES")]})
    world.book(parked=_held("NIFTYBEES", qty=10.0, sector="index"))
    _eod(FRIDAY, {"EEE": 520.0, "NIFTYBEES": 102.0})
    review = sunday()
    assert {a["sector"]: a["weight_pct"] for a in review["allocation"]}["automobile"] == round(
        104_000 / 124_200 * 100, 1)


def test_the_sunday_review_is_built_when_no_list_answers(world, sunday):
    world.book()
    world.listed(DOWN)
    _eod(FRIDAY, {"EEE": 520.0})
    assert sunday()["laggards"][0]["pnl_pct"] == -48.0
