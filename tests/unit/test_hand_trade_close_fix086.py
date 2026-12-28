"""
tests/unit/test_hand_trade_close_fix086.py
==========================================
FIX-086: a hand trade never books another day's close.

The rule, checked apart from the code that applies it: "Remove", "Add holding" without a price and
a CSV row without one book the closing price of the newest session that has closed, or nothing.
While the market is open there is no such price: Yahoo gives the running one, NSE's history ends
the session before, and with more than 1% between them NSE's wins. That stays so after 15:30 until
NSE lists the day, at the latest in its daily file (19:00 IST).

Yahoo and NSE are faked below the fetcher, so the real comparison picks the close. The stock closed
at Rs 1,000 on Thursday 22 Oct 2026 and at Rs 900 on Friday; the holding is 10 shares bought at
Rs 800.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, time, timedelta

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from backend.shared.schemas.portfolio import Holding, Portfolio
from core.intelligence.rl import nse_calendar
from core.intelligence.rl.workflows import daily_review as dr
from core.intelligence.rl.workflows.daily_review import SessionClose
from core.portfolio import pricing
from core.portfolio.store import PortfolioStore
from services.data.fetchers import close_verifier
from services.data.stores.eod_store import COLUMNS, EodStore

WED, THU, FRI = date(2026, 10, 21), date(2026, 10, 22), date(2026, 10, 23)
SAT, SUN, MON = date(2026, 10, 24), date(2026, 10, 25), date(2026, 10, 26)
CASH = 10_000.0


class Market:
    """The clock, what Yahoo and NSE say at that moment, and one book."""

    def __init__(self, tmp_path, monkeypatch):
        self.mp = monkeypatch
        self.now = None
        self.yahoo: dict[date, float] = {}       # the bars Yahoo gives
        self.nse: dict[date, float] = {}         # the rows of NSE's history
        self.asked: list[str] = []
        self.store = PortfolioStore(user_id="primary", base_dir=str(tmp_path / "pf"))
        app = FastAPI()
        app.include_router(papi.router)
        self.client = TestClient(app)

    def at(self, day: date, clock: str):
        self.now = datetime.combine(day, time.fromisoformat(clock), nse_calendar.IST)
        return self

    def download(self, symbol, **kw):
        self.asked.append(symbol)
        bars = self.yahoo
        return pd.DataFrame({"Close": list(bars.values())},
                            index=pd.DatetimeIndex([pd.Timestamp(d) for d in bars]))

    def history(self, ticker, from_date, to_date):
        self.asked.append(ticker)
        return [{"mtimestamp": d.strftime("%d-%b-%Y"), "chClosingPrice": c}
                for d, c in sorted(self.nse.items()) if from_date <= d <= to_date]

    def daily_file(self, day: date, closes: dict[str, float]):
        """NSE's list of everything traded that day, as the 19:00 sync stores it."""
        EodStore().save_day(day, pd.DataFrame([
            {**{c: 0.0 for c in COLUMNS}, "symbol": s, "series": "EQ", "date": day.isoformat(),
             "close": c, "volume": 5_000.0} for s, c in closes.items()]))

    def book(self, cash: float | None = CASH):
        self.store.save(Portfolio(
            user_id="primary", cash_deployable=cash, capital_in=18_000.0,
            holdings=[Holding(symbol="EEE", sector="automobile", qty=10, avg_buy_price=800.0,
                              adj_avg_price=800.0, adj_qty=10, buy_date="2026-09-25")]))
        return self

    def files(self):
        return {str(p): p.read_bytes() for p in sorted(self.store._dir.rglob("*"))
                if p.is_file() and p.suffix != ".lock"}

    def sell(self):
        return self.client.delete("/portfolio/holdings/EEE")

    def add(self, buy_date: date, **kw):
        return self.client.post("/portfolio/holdings", json={
            "symbol": "FFF", "sector": "automobile", "qty": 10,
            "buy_date": buy_date.isoformat(), **kw})

    def import_row(self, buy_date: date, price: str = ""):
        return self.client.post("/portfolio/import-csv", content=(
            "symbol,sector,qty,avg_buy_price,buy_date\n"
            f"FFF,automobile,10,{price},{buy_date.isoformat()}\n")).json()


@pytest.fixture
def market(tmp_path, monkeypatch):
    m = Market(tmp_path, monkeypatch)
    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "pf"))
    monkeypatch.setattr(papi.settings, "DISCOVERY_BHAVCOPY_DIR", str(tmp_path / "eod"))
    monkeypatch.setattr(papi.settings, "CLOSE_VERIFY_ENABLED", True, raising=False)
    monkeypatch.setattr(papi.settings, "CLOSE_VERIFY_TOLERANCE_PCT", 1.0, raising=False)
    monkeypatch.setattr(papi, "promote_symbol", lambda *a, **k: {"status": "test"})
    monkeypatch.setattr(papi, "demote_symbol", lambda *a, **k: False)
    monkeypatch.setattr(papi.corp_actions, "known_rows", lambda held, on: ({}, {}))
    monkeypatch.setattr(nse_calendar, "now_ist", lambda: m.now)

    class _Day(date):
        @classmethod
        def today(cls):                      # production's machine keeps IST
            return m.now.date()
    monkeypatch.setattr(papi, "date", _Day)
    monkeypatch.setattr(close_verifier, "date", _Day)     # its answers are kept for the day
    monkeypatch.setattr(pricing.time, "sleep", lambda s: None)
    monkeypatch.setattr("yfinance.download", lambda symbol, **kw: m.download(symbol, **kw))
    monkeypatch.setattr(dr, "get_price_history", lambda *a, **k: pd.DataFrame())

    class _NSE:
        def __init__(self, download_folder=None):
            self.dir = download_folder

        def fetch_equity_historical_data(self, ticker, from_date=None, to_date=None):
            return m.history(ticker, from_date, to_date)

        def exit(self):
            pass
    monkeypatch.setitem(sys.modules, "nse", type("module", (), {"NSE": _NSE}))
    close_verifier._NSE_CLOSE_CACHE.clear()
    yield m
    close_verifier._NSE_CLOSE_CACHE.clear()


def _friday(market, clock: str, running: float = 900.0):
    """Friday: Yahoo gives `running` for the day, NSE's history still ends on Thursday."""
    market.yahoo = {WED: 990.0, THU: 1000.0, FRI: running}
    market.nse = {WED: 990.0, THU: 1000.0}
    return market.at(FRI, clock)


def _refused(answer, status: int, *words: str):
    assert answer.status_code == status, answer.text
    for word in words:
        assert word in answer.json()["detail"]


# -- While the market is open ---------------------------------------------------------------

def test_a_sale_at_eleven_is_refused_and_nothing_moves(market):
    """The card's case: at 11:00 the sale booked Thursday's Rs 1,000 for a stock at Rs 900."""
    _friday(market, "11:00").book()
    before = market.files()
    _refused(market.sell(), 409, "EEE was not removed", "15:30 IST")
    assert market.files() == before
    assert market.asked == []              # refused before a price is asked for


@pytest.mark.parametrize("running", [900.0, 995.0, 1005.0, 1100.0])
def test_a_small_move_is_no_exception(market, running):
    """Under 1% the running price itself was booked; it is not the day's close either."""
    _friday(market, "11:00", running).book()
    _refused(market.sell(), 409, "15:30 IST")


@pytest.mark.parametrize("clock, price", [
    ("00:10", 1000.0), ("08:59", 1000.0),          # Thursday's is the newest close there is
    ("09:00", None), ("09:15", None), ("15:29", None),
    ("15:30", 995.0), ("23:59", 995.0)])
def test_the_sale_waits_from_the_pre_open_to_the_close(market, clock, price):
    _friday(market, clock, 995.0).book()
    if clock < "09:00":
        market.yahoo.pop(FRI)
    sold = market.sell()
    if price is None:
        _refused(sold, 409, "15:30 IST")
    else:
        assert sold.status_code == 200, sold.text
        assert sold.json()["transaction"]["price"] == price


def test_an_add_without_a_price_waits_for_the_close(market):
    """The other way round: up 10% at 11:00, it was added at Rs 1,000 and showed +10% by evening."""
    _friday(market, "11:00", 1100.0).book()
    before = market.files()
    _refused(market.add(FRI), 422, "FFF was not added", "2026-10-23", "15:30 IST", "price")
    assert market.files() == before and market.asked == []


def test_an_imported_row_without_a_price_waits_too(market):
    _friday(market, "11:00", 1100.0).book()
    before = market.files()
    result = market.import_row(FRI)
    assert result["imported"] == 0
    [error] = result["errors"]
    assert error["row"] == 2 and "15:30 IST" in error["error"]
    assert market.files() == before


def test_a_price_typed_by_hand_is_taken_at_any_hour(market):
    _friday(market, "11:00", 1100.0).book()
    assert market.add(FRI, price=1090.0).json()["holding"]["avg_buy_price"] == 1090.0
    assert market.import_row(FRI, "1090") == {"imported": 1, "errors": []}
    assert market.asked == []


def test_a_book_that_keeps_no_cash_can_drop_a_holding_at_any_hour(market):
    """Nothing is sold there, so no price is booked."""
    _friday(market, "11:00").book(cash=None)
    removed = market.sell()
    assert removed.status_code == 200 and removed.json()["transaction"] is None
    assert market.store.load().holdings == []


# -- After the close, until NSE lists the day -----------------------------------------------

def test_a_sale_after_the_close_waits_for_the_days_own_price(market):
    """16:00: Yahoo has Friday's Rs 900, NSE's history still ends with Thursday's Rs 1,000 and
    wins. The daily file of 19:00 has Friday's: the sale books Rs 900."""
    _friday(market, "16:00").book()
    before = market.files()
    _refused(market.sell(), 409, "EEE was not removed", "2026-10-23", "19:00 IST")
    assert market.files() == before
    market.daily_file(FRI, {"EEE": 900.0, "FFF": 50.0})
    sold = market.at(FRI, "19:10").sell()
    assert sold.status_code == 200, sold.text
    txn = sold.json()["transaction"]
    assert (txn["qty"], txn["price"], txn["value"], txn["realized_pnl"]) == (
        10.0, 900.0, 9_000.0, 1_000.0)
    assert market.store.load().cash_deployable == pytest.approx(
        CASH + 9_000.0 - txn["costs"]["total"], abs=0.001)


def test_an_add_after_the_close_waits_for_the_days_own_price(market):
    _friday(market, "16:00", 1100.0).book()
    _refused(market.add(FRI), 422, "FFF was not added", "2026-10-23", "19:00 IST")
    assert "19:00 IST" in market.import_row(FRI)["errors"][0]["error"]
    market.daily_file(FRI, {"FFF": 1100.0})
    assert market.at(FRI, "19:10").add(FRI).json()["holding"]["avg_buy_price"] == 1100.0


def test_nses_own_row_of_the_day_is_enough(market):
    _friday(market, "18:00").book()
    market.nse[FRI] = 900.0
    assert market.sell().json()["transaction"]["price"] == 900.0


@pytest.mark.parametrize("day, clock", [(FRI, "16:00"), (SAT, "11:00"), (SUN, "20:00"),
                                        (MON, "08:30")])
def test_a_stock_that_did_not_trade_is_sold_at_its_last_close_once_nse_says_so(market, day, clock):
    """No bar of Friday anywhere: at first nobody can say whether it traded. The daily file without
    it says it did not, and Thursday's Rs 1,000 is its last price."""
    _friday(market, clock).book()
    market.at(day, clock)
    market.yahoo.pop(FRI)
    _refused(market.sell(), 409, "2026-10-23", "19:00 IST")
    market.daily_file(FRI, {"FFF": 50.0})
    assert market.sell().json()["transaction"]["price"] == 1000.0


@pytest.mark.parametrize("file", ["absent", "cut short", "no rows"])
def test_a_daily_file_that_says_nothing_vouches_for_nothing(market, tmp_path, file):
    _friday(market, "19:10").book()
    if file == "cut short":
        (tmp_path / "eod").mkdir()
        (tmp_path / "eod" / f"{FRI.isoformat()}.parquet").write_bytes(b"cut short")
    elif file == "no rows":
        EodStore().save_day(FRI, pd.DataFrame(columns=COLUMNS))
    _refused(market.sell(), 409, "19:00 IST")
    assert (tmp_path / "eod").exists() == (file != "absent")      # asking makes no folder


def test_a_daily_file_that_lands_during_the_ask_does_not_vouch_for_the_older_price(market):
    """The price was asked for before the file was there, so the file could not correct it."""
    _friday(market, "19:00").book()

    def close(symbol, on):
        market.daily_file(FRI, {"EEE": 900.0})
        return SessionClose(1000.0, THU, "nse"), on
    market.mp.setattr(papi, "session_close", close)
    _refused(market.sell(), 409, "19:00 IST")


def test_an_undated_price_is_not_taken_as_the_days(market):
    _friday(market, "16:00").book()
    market.mp.setattr(papi, "session_close",
                      lambda symbol, on: (SessionClose(1000.0, None, "nse"), on))
    _refused(market.sell(), 409, "19:00 IST")


def test_no_price_at_all_is_still_a_sale_at_cost(market):
    """As before this story: the card changes what a wrong price does, not a missing one."""
    _friday(market, "19:10").book()
    market.yahoo, market.nse = {}, {}
    assert market.sell().json()["transaction"]["price"] == 800.0


# -- Which day a buy date asks for ----------------------------------------------------------

@pytest.mark.parametrize("day, clock, bought, price", [
    (FRI, "08:00", FRI, None),          # Friday has not opened: its close does not exist
    (FRI, "11:00", MON, None),          # a buy date still to come
    (SAT, "11:00", MON, None),
    (FRI, "11:00", THU, 1000.0),        # Thursday's close is out, whatever Friday does
    (FRI, "11:00", WED, 990.0),
    (SAT, "11:00", SAT, 900.0),         # a weekend walks back to Friday
    (SUN, "11:00", FRI, 900.0),
    (MON, "11:00", SUN, 900.0),
])
def test_the_close_of_the_buy_date(market, day, clock, bought, price):
    _friday(market, clock).book()
    market.at(day, clock)
    if day > FRI:
        market.nse[FRI] = 900.0
    added = market.add(bought)
    if price is None:
        _refused(added, 422, "15:30 IST")
        assert market.asked == []
    else:
        assert added.status_code == 200, added.text
        assert added.json()["holding"]["avg_buy_price"] == price


def test_an_older_buy_date_is_priced_as_before(market):
    """A stock with no trade on a day long gone takes the close before it. No daily file is asked
    for: they are kept for a limited time only."""
    _friday(market, "11:00").book()
    market.yahoo, market.nse = {date(2026, 7, 1): 640.0}, {date(2026, 7, 1): 640.0}
    assert market.add(date(2026, 7, 2)).json()["holding"]["avg_buy_price"] == 640.0


# -- From the fresh review: what the cases above did not catch -------------------------------

@pytest.mark.parametrize("day, clock", [(SAT, "11:00"), (SUN, "11:00"), (MON, "08:30")])
@pytest.mark.parametrize("bought", [FRI, SAT])
def test_an_add_after_friday_waits_while_fridays_close_is_missing(market, day, clock, bought):
    """Neither NSE's row nor its daily file of Friday came: Thursday's Rs 1,000 is not Friday's
    close on Saturday, on Sunday or before Monday's open either."""
    _friday(market, clock).book()
    _refused(market.at(day, clock).add(bought), 422, "FFF was not added", "2026-10-23", "19:00 IST")


NOV_9, HOLIDAY, NOV_11 = date(2026, 11, 9), date(2026, 11, 10), date(2026, 11, 11)


@pytest.mark.parametrize("day, clock, price", [
    (NOV_9, "16:00", None), (HOLIDAY, "11:00", 900.0), (NOV_11, "11:00", 900.0)])
def test_a_buy_date_on_a_holiday_in_the_week_is_the_session_before(market, day, clock, price):
    """Tuesday 10 Nov 2026 is a holiday: its close is Monday's Rs 900, once NSE has Monday."""
    market.at(day, clock).book()
    market.yahoo = {date(2026, 11, 6): 1000.0, NOV_9: 900.0}
    market.nse = {date(2026, 11, 6): 1000.0, **({NOV_9: 900.0} if day > NOV_9 else {})}
    added = market.add(HOLIDAY)
    if price is None:
        _refused(added, 422, "2026-11-09", "19:00 IST")
    else:
        assert added.json()["holding"]["avg_buy_price"] == price


def test_a_row_with_a_buy_date_to_come_is_refused(market):
    """A row dated Monday, imported on Saturday: Friday's Rs 900 is not Monday's close."""
    _friday(market, "11:00").book()
    market.nse[FRI] = 900.0
    result = market.at(SAT, "11:00").import_row(MON)
    assert result["imported"] == 0 and "2026-10-26" in result["errors"][0]["error"]


# -- Every quarter of an hour of five days --------------------------------------------------

def test_no_hand_trade_books_another_days_close_at_any_hour(market):
    """A sale and an add each quarter of an hour, Thursday to Monday, against a market whose NSE
    row comes at 17:15 on one day and never on another (its daily file comes at 19:00). Whatever is
    booked is the close of the newest session that has closed; each day both go through."""
    closes = {WED: 990.0, THU: 1000.0, FRI: 900.0, MON: 1010.0}
    row_at = {THU: "17:15", FRI: None, MON: "15:45"}
    sold: dict[date, set[str]] = {}
    refused = 0
    for day in (THU, FRI, SAT, SUN, MON):
        market.nse = {d: c for d, c in closes.items() if d < day}
        market.yahoo = dict(market.nse)
        for quarter in range(96):
            at = (datetime.min + timedelta(minutes=15 * quarter)).strftime("%H:%M")
            market.at(day, at).book()
            if day in closes:
                if "09:00" <= at < "15:30":
                    market.yahoo[day] = closes[day] + (quarter % 7) * 5.0 - 15.0
                elif at >= "15:30":
                    market.yahoo[day] = closes[day]
                if row_at[day] and at >= row_at[day]:
                    market.nse[day] = closes[day]
                if at == "19:00":
                    market.daily_file(day, {"EEE": closes[day], "FFF": closes[day]})
            struck = max(d for d in closes if d < day or (d == day and at >= "15:30"))
            sale, add = market.sell(), market.add(day)
            if sale.status_code == 200:
                assert sale.json()["transaction"]["price"] == closes[struck], (day, at)
                sold.setdefault(day, set()).add(at)
            else:
                assert sale.status_code == 409, sale.text
                refused += 1
            if add.status_code == 200:
                assert add.json()["holding"]["avg_buy_price"] == closes[struck], (day, at)
                assert day not in closes or struck == day, (day, at)
            else:
                assert add.status_code == 422, add.text
    assert set(sold) == {THU, FRI, SAT, SUN, MON}
    assert len(sold[SAT]) == len(sold[SUN]) == 96
    assert all("19:00" in sold[d] and "08:45" in sold[d] and "11:00" not in sold[d]
               for d in (THU, FRI, MON))
    assert refused >= 3 * 26                              # 09:00 to 15:15, three sessions
