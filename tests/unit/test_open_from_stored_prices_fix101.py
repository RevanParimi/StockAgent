"""
FIX-101: the Portfolio and Today screens open from stored prices.

The rules, each checked with a fetcher that does not answer: neither `GET /portfolio` nor
`GET /ui/bootstrap` waits for it; each price is served with its own date, and an older one is
never dated today; the fetch goes on behind the page and the next open has it; the evening job
stores the settled close of every held stock, for all accounts.
"""
from __future__ import annotations

import sys
import threading
import time
import types
from datetime import date, datetime

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from core.intelligence.rl import nse_calendar
from core.intelligence.rl.workflows.daily_review import SessionClose

FRIDAY, MONDAY, TUESDAY = date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8)
STOCKS = ("AAA", "BBB", "CCC")
HANG_S = 6.0        # how long a fetch that "sleeps" holds on when nobody releases it
QUICK_S = 3.0       # well under HANG_S: an answer this fast did not wait for the fetch


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=nse_calendar.IST)


class Clock:
    def __init__(self, monkeypatch, now: datetime):
        self.now = now
        monkeypatch.setattr(nse_calendar, "now_ist", lambda: self.now)


class Gate:
    """A fetcher that sleeps until released."""

    def __init__(self):
        self.open = threading.Event()
        self.asked: list = []

    def wait(self, what) -> None:
        self.asked.append(what)
        self.open.wait(HANG_S)


@pytest.fixture
def gate():
    g = Gate()
    yield g
    g.open.set()
    _settle()


def _settle() -> None:
    """Wait for what runs behind the pages, so it cannot outlive its test."""
    from services.api import behind
    assert behind.wait_idle(20), "work behind a page did not end"


@pytest.fixture(autouse=True)
def _really_behind(monkeypatch):
    """The suite runs what goes behind a page at once (conftest); here it really goes behind."""
    from services.api import behind
    monkeypatch.setattr(behind, "INLINE", False)
    yield
    _settle()


def _until(check, seconds: float = 15.0):
    end = time.monotonic() + seconds
    while True:
        value = check()
        if value or time.monotonic() > end:
            return value
        time.sleep(0.05)


def _timed(call):
    started = time.monotonic()
    result = call()
    return result, time.monotonic() - started


# -- GET /portfolio ----------------------------------------------------------------------------

@pytest.fixture
def book(tmp_path, monkeypatch):
    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "pf"))
    monkeypatch.setattr(papi.settings, "DISCOVERY_BHAVCOPY_DIR", str(tmp_path / "eod"))
    monkeypatch.setattr(papi.settings, "DISCOVERY_DATA_DIR", str(tmp_path / "discovery"))
    monkeypatch.setattr(papi, "close_on", lambda sym, d: 100.0)
    monkeypatch.setattr(papi, "promote_symbol",
                        lambda symbol, sector, origin: {"status": "test"})
    app = FastAPI()
    app.include_router(papi.router)
    client = TestClient(app)
    for symbol in STOCKS:
        assert client.post("/portfolio/holdings", json={
            "symbol": symbol, "sector": "metals", "qty": 1, "buy_date": "2026-09-01",
            "price": 100.0}).status_code == 200
    return client


def _rows(client) -> dict:
    answer = client.get("/portfolio")
    assert answer.status_code == 200, answer.text[:300]
    return {h["symbol"]: h for h in answer.json()["holdings"]}


def test_portfolio_does_not_wait_and_shows_each_stored_close_with_its_own_date(
        book, gate, monkeypatch):
    Clock(monkeypatch, _at(TUESDAY, 16, 0))         # closed, the evening's closes not in yet
    papi._settled_save(("AAA", MONDAY), SessionClose(105.0, MONDAY, "nse"))
    papi._settled_save(("BBB", FRIDAY), SessionClose(104.0, FRIDAY, "nse"))

    def fetch(symbol, on):
        gate.wait(symbol)
        return SessionClose(120.0, on, "test"), on

    monkeypatch.setattr(papi, "session_close", fetch)
    rows, took = _timed(lambda: _rows(book))

    assert took < QUICK_S, f"the page waited {took:.1f} s for the fetcher"
    assert (rows["AAA"]["last_close"], rows["AAA"]["last_close_date"]) == (105.0, "2026-12-07")
    assert (rows["BBB"]["last_close"], rows["BBB"]["last_close_date"]) == (104.0, "2026-12-04")
    assert (rows["CCC"]["last_close"], rows["CCC"]["last_close_date"],
            rows["CCC"]["pnl_pct"]) == (None, None, None)          # nothing stored: no figure

    gate.open.set()                                   # behind the page the fetch goes on
    fresh = _until(lambda: (r := _rows(book)) and {x["last_close"] for x in r.values()} == {120.0}
                   and r)                             # the three arrive one by one
    assert fresh and {r["last_close_date"] for r in fresh.values()} == {"2026-12-08"}
    assert sorted(set(gate.asked)) == sorted(STOCKS)


def test_portfolio_takes_the_exchanges_day_file_before_it_asks_anyone(book, monkeypatch):
    from services.data.stores.eod_store import COLUMNS, EodStore
    Clock(monkeypatch, _at(TUESDAY, 19, 30))
    EodStore().save_day(TUESDAY, pd.DataFrame(
        [{**{c: 0.0 for c in COLUMNS}, "symbol": s, "series": "EQ",
          "date": TUESDAY.isoformat(), "close": 111.0, "volume": 5_000.0} for s in STOCKS]))
    asked: list = []
    monkeypatch.setattr(papi, "session_close", lambda s, on: asked.append(s))
    rows = _rows(book)
    assert {(r["last_close"], r["last_close_date"]) for r in rows.values()} == {(111.0, "2026-12-08")}
    assert asked == []


def test_the_evening_step_stores_the_close_of_every_held_stock_of_every_account(
        book, monkeypatch):
    from backend.shared.schemas.portfolio import Holding, Portfolio
    from core.portfolio.store import PortfolioStore
    Clock(monkeypatch, _at(TUESDAY, 19, 5))
    PortfolioStore(user_id="second").save(Portfolio(user_id="second", holdings=[Holding(
        symbol="ZZZ", sector="metals", qty=1, avg_buy_price=1.0, adj_avg_price=1.0,
        adj_qty=1, buy_date="2026-09-01")]))
    monkeypatch.setattr(papi, "session_close",
                        lambda s, on: (SessionClose(130.0, on, "test"), on))

    out = papi.store_held_closes()

    assert out["held"] == 4 and out["stored"] == 4
    papi._reset_mark_cache()                          # as after a deploy
    monkeypatch.setattr(papi, "session_close",
                        lambda s, on: pytest.fail(f"asked again for {s}"))
    assert {(r["last_close"], r["last_close_date"]) for r in _rows(book).values()} == {
        (130.0, "2026-12-08")}


# -- GET /ui/bootstrap -------------------------------------------------------------------------

def _yahoo(gate: Gate, last_day: date, closes: tuple[float, float]):
    class _Ticker:
        def __init__(self, symbol):
            self.symbol = symbol

        def history(self, **_kw):
            gate.wait(self.symbol)
            index = pd.DatetimeIndex([pd.Timestamp(MONDAY if last_day == TUESDAY else FRIDAY),
                                      pd.Timestamp(last_day)])
            return pd.DataFrame({"Close": list(closes)}, index=index)

    return types.SimpleNamespace(Ticker=_Ticker)


@pytest.fixture
def today_page():
    from services.api.routes import ui_data
    app = FastAPI()
    app.include_router(ui_data.router)
    return TestClient(app)


def _boot(client) -> dict:
    answer = client.get("/ui/bootstrap")
    assert answer.status_code == 200, answer.text[:300]
    return answer.json()


def test_bootstrap_does_not_wait_and_each_price_carries_its_own_date(
        today_page, gate, monkeypatch):
    clock = Clock(monkeypatch, _at(MONDAY, 12, 0))

    # The first open ever: nothing is stored, and the page still does not wait.
    monkeypatch.setitem(sys.modules, "yfinance", _yahoo(gate, MONDAY, (100.0, 101.0)))
    body, took = _timed(lambda: _boot(today_page))
    assert took < QUICK_S, f"the page waited {took:.1f} s for the fetcher"
    assert body["NIFTY50"] is None and body["_fetchedAt"] is None
    assert all(t["price"] == 0 and t["priceDate"] is None for t in body["TICKERS"])

    gate.open.set()
    body = _until(lambda: (b := _boot(today_page))["NIFTY50"] and b)
    assert body, "the snapshot was not read behind the page"
    assert {(t["price"], t["priceDate"]) for t in body["TICKERS"]} == {(101.0, "2026-12-07")}
    assert body["NIFTY50"]["asOf"] == "2026-12-07"
    assert {s["asOf"] for s in body["MARKET_TODAY"]["sectorChange"]} == {"2026-12-07"}
    read_at = body["_fetchedAt"]
    assert read_at.startswith("2026-12-07T12:00")

    # The next day, with the fetcher asleep again: the stored figures at once, under their date.
    slow = Gate()
    monkeypatch.setitem(sys.modules, "yfinance", _yahoo(slow, TUESDAY, (101.0, 102.0)))
    clock.now = _at(TUESDAY, 11, 0)
    try:
        body, took = _timed(lambda: _boot(today_page))
        assert took < QUICK_S, f"the page waited {took:.1f} s for the fetcher"
        assert {(t["price"], t["priceDate"]) for t in body["TICKERS"]} == {(101.0, "2026-12-07")}
        assert body["_fetchedAt"] == read_at, "an old snapshot keeps its own time"
    finally:
        slow.open.set()
    body = _until(lambda: (b := _boot(today_page))["NIFTY50"]["value"] == 102.0 and b)
    assert body and {t["priceDate"] for t in body["TICKERS"]} == {"2026-12-08"}


def test_one_answer_is_made_from_one_reading(today_page, monkeypatch):
    """A newer reading that lands while a page is being answered waits for the next open:
    its prices, its index lines and its time are never mixed with the older one's."""
    from services.data.stores import market_snapshot

    def reading(day: str, price: float) -> dict:
        return {"read_at": f"{day}T11:00:00+05:30", "tried_at": f"{day}T11:00:00+05:30",
                "tickers": {"MARUTI": {"price": price, "change": 0.0, "date": day}},
                "nifty50": {"name": "Nifty 50", "value": price, "changePct": 0.0, "asOf": day}}

    landing = iter([reading("2026-12-07", 101.0)])
    monkeypatch.setattr(market_snapshot, "load",
                        lambda: next(landing, reading("2026-12-08", 102.0)))
    monkeypatch.setattr(market_snapshot, "due", lambda _stored: False)
    body = _boot(today_page)
    maruti = next(t for t in body["TICKERS"] if t["sym"] == "MARUTI")
    assert (maruti["priceDate"], body["NIFTY50"]["asOf"], body["_fetchedAt"][:10]) == (
        "2026-12-07", "2026-12-07", "2026-12-07")


def test_a_page_says_a_reading_is_coming_when_the_other_worker_reads_it(
        today_page, gate, monkeypatch):
    """The app runs two web workers. One reads the market; a page served by the other must
    still say that newer figures are on their way, or it stops looking for them."""
    from services.api import behind
    from services.data.stores import market_snapshot
    started = behind.run

    def ends_at_once(key, work):                      # it finds the market being read, and ends
        started(key, work)
        _settle()

    monkeypatch.setattr(behind, "run", ends_at_once)
    Clock(monkeypatch, _at(TUESDAY, 11, 0))
    market_snapshot.store({"tried_at": _at(MONDAY, 12).isoformat(),
                           "read_at": _at(MONDAY, 12).isoformat()})
    monkeypatch.setitem(sys.modules, "yfinance", _yahoo(gate, TUESDAY, (101.0, 102.0)))
    with market_snapshot.only_reader() as other_worker:
        assert other_worker
        assert _boot(today_page)["_refreshing"] is True
    assert gate.asked == []
    gate.open.set()
    assert _until(lambda: _boot(today_page)["_refreshing"] is False)
