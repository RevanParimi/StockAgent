"""FIX (9 Dec 2026): the Portfolio screen took minutes to load.

`GET /portfolio` marked each holding one after another with a fetch for TODAY's bar,
which during market hours is not final: it missed, slept and fetched again. Now it
prices at the last settled session, shares one close per symbol and session between
requests, and marks holdings in parallel (bounded). SA-051's date beside the price and
SA-003's fallback bar stay.
"""
import threading
import time
from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from core.intelligence.rl import nse_calendar
from core.intelligence.rl.workflows.daily_review import SessionClose
from core.portfolio.pricing import PriceUnavailableError

SETTLED = date(2026, 12, 8)          # a Tuesday


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(nse_calendar, "market_session",
                        lambda now=None: {"last_close_day": SETTLED})
    calls = []

    def fake(sym, on, *, _calls=calls):
        _calls.append((sym, on))
        return SessionClose(110.0, on, "test"), on

    monkeypatch.setattr(papi, "session_close", fake)
    monkeypatch.setattr(papi, "close_on", lambda sym, d: 100.0)
    monkeypatch.setattr(papi, "promote_symbol",
                        lambda symbol, sector, origin: {"status": "promoted", "symbol": symbol})
    app = FastAPI()
    app.include_router(papi.router)
    client = TestClient(app)
    for n in ("AAA", "BBB", "CCC", "DDD", "EEE", "FFF"):
        r = client.post("/portfolio/holdings", json={
            "symbol": n, "sector": "metals", "qty": 1, "buy_date": "2026-09-01", "price": 100.0})
        assert r.status_code == 200
    calls.clear()
    return client, calls


def test_prices_at_the_last_settled_session_not_today(env):
    client, calls = env
    rows = client.get("/portfolio").json()["holdings"]
    assert {on for _s, on in calls} == {SETTLED}
    assert all(r["last_close"] == 110.0 and r["last_close_date"] == "2026-12-08"
               and r["pnl_pct"] == 10.0 for r in rows)
    assert [r["symbol"] for r in rows] == ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]  # order kept


def test_a_second_open_reuses_the_close_and_fetches_nothing(env):
    client, calls = env
    client.get("/portfolio")
    n = len(calls)
    assert n == 6
    client.get("/portfolio")
    assert len(calls) == n


def test_a_new_session_fetches_again(env, monkeypatch):
    client, calls = env
    client.get("/portfolio")
    monkeypatch.setattr(nse_calendar, "market_session",
                        lambda now=None: {"last_close_day": date(2026, 12, 9)})
    client.get("/portfolio")
    assert len(calls) == 12


def test_an_older_bar_is_asked_again_after_its_wait(env, monkeypatch):
    client, calls = env
    monkeypatch.setattr(papi, "session_close", lambda s, on: (
        calls.append(s) or SessionClose(105.0, date(2026, 12, 7), "t"), on))
    client.get("/portfolio")
    assert len(calls) == 6
    row = client.get("/portfolio").json()["holdings"][0]
    assert len(calls) == 6                                  # inside the wait: reused
    assert row["last_close_date"] == "2026-12-07"          # the bar's own date still shown
    monkeypatch.setattr(papi, "_MARK_STALE_TTL_S", 0.0)
    client.get("/portfolio")
    assert len(calls) == 12                                 # past the wait: asked again


def test_a_failed_mark_leaves_that_row_unpriced_and_the_rest_priced(env, monkeypatch):
    client, calls = env

    def flaky(sym, on):
        if sym == "CCC":
            raise PriceUnavailableError("none")
        return SessionClose(110.0, on, "t"), on

    monkeypatch.setattr(papi, "session_close", flaky)
    rows = {r["symbol"]: r for r in client.get("/portfolio").json()["holdings"]}
    assert rows["CCC"]["last_close"] is None and rows["CCC"]["pnl_pct"] is None
    assert rows["DDD"]["last_close"] == 110.0


def test_a_failure_is_not_kept_past_its_short_wait(env, monkeypatch):
    client, _ = env
    state = {"fail": True, "n": 0}

    def sometimes(sym, on):
        state["n"] += 1
        if state["fail"]:
            raise PriceUnavailableError("none")
        return SessionClose(110.0, on, "t"), on

    monkeypatch.setattr(papi, "session_close", sometimes)
    client.get("/portfolio")
    assert state["n"] == 6
    client.get("/portfolio")
    assert state["n"] == 6                                  # a recent miss is not hammered
    state["fail"] = False
    monkeypatch.setattr(papi, "_MARK_FAIL_TTL_S", 0.0)
    rows = client.get("/portfolio").json()["holdings"]
    assert all(r["last_close"] == 110.0 for r in rows)


def test_holdings_are_marked_in_parallel_within_the_bound(env, monkeypatch):
    client, _ = env
    live, peak, lock = 0, 0, threading.Lock()

    def slow(sym, on):
        nonlocal live, peak
        with lock:
            live += 1
            peak = max(peak, live)
        time.sleep(0.15)
        with lock:
            live -= 1
        return SessionClose(110.0, on, "t"), on

    monkeypatch.setattr(papi, "session_close", slow)
    rows = client.get("/portfolio").json()["holdings"]
    assert all(r["last_close"] == 110.0 for r in rows)
    assert 2 <= peak <= papi._MARK_MAX_PARALLEL           # parallel, and bounded


def test_two_requests_for_one_symbol_share_one_fetch(env, monkeypatch):
    _client, _ = env
    n = {"calls": 0}

    def slow(sym, on):
        n["calls"] += 1
        time.sleep(0.2)
        return SessionClose(110.0, on, "t"), on

    monkeypatch.setattr(papi, "session_close", slow)
    out = []
    ts = [threading.Thread(target=lambda: out.append(papi._marked_close("AAA", SETTLED)))
          for _ in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert n["calls"] == 1 and len(out) == 3


def _clock(monkeypatch, hh, mm, day=SETTLED):
    from datetime import datetime
    monkeypatch.setattr(nse_calendar, "now_ist",
                        lambda: datetime(day.year, day.month, day.day, hh, mm, tzinfo=nse_calendar.IST))


def test_todays_bar_is_provisional_until_the_close_has_settled(env, monkeypatch):
    """After 15:30 IST the settled session is today, but the provider's bar can still hold
    the last trade, not NSE's official close: it must be asked again, not pinned for a day."""
    client, calls = env
    monkeypatch.setattr(nse_calendar, "market_session", lambda now=None: {"last_close_day": SETTLED})
    _clock(monkeypatch, 15, 35)
    client.get("/portfolio")
    assert len(calls) == 6
    client.get("/portfolio")
    assert len(calls) == 6                                  # inside the short wait
    monkeypatch.setattr(papi, "_MARK_STALE_TTL_S", 0.0)
    client.get("/portfolio")
    assert len(calls) == 12                                 # past it, still before 18:00: again
    _clock(monkeypatch, 18, 30)
    monkeypatch.setattr(papi, "_MARK_STALE_TTL_S", 0.0)
    client.get("/portfolio")
    assert len(calls) == 18                                 # a close read at 15:35 is not final at 18:30
    client.get("/portfolio")
    assert len(calls) == 18                                 # fetched after settling: kept for the session


def test_a_failed_refresh_keeps_the_close_already_known(env, monkeypatch):
    client, calls = env
    monkeypatch.setattr(papi, "session_close", lambda s, on: (
        SessionClose(105.0, date(2026, 12, 7), "t"), on))   # an older bar: provisional
    client.get("/portfolio")
    monkeypatch.setattr(papi, "_MARK_STALE_TTL_S", 0.0)

    def down(sym, on):
        raise PriceUnavailableError("none")

    monkeypatch.setattr(papi, "session_close", down)
    rows = client.get("/portfolio").json()["holdings"]
    assert all(r["last_close"] == 105.0 and r["last_close_date"] == "2026-12-07" for r in rows)


def test_the_caches_stay_bounded(env, monkeypatch):
    monkeypatch.setattr(papi, "_MARK_CACHE_MAX", 5)
    monkeypatch.setattr(papi, "session_close", lambda s, on: (SessionClose(1.0, on, "t"), on))
    for i in range(20):
        papi._marked_close(f"S{i}", SETTLED)
    assert len(papi._mark_cache) <= 5 and len(papi._mark_locks) <= 5
