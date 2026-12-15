"""B-285: the Portfolio screen's first open after a deploy took 9 to 12 seconds.

The close cache lived only in the process and every push restarts it, so the first open
downloaded one close per holding. A close that has SETTLED never changes, so it is kept
on disk (`<PORTFOLIO_DATA_DIR>/settled_closes.json`) and a fresh process reads it back.
A provisional bar (fetched before 18:00 IST on its own day), a bar carried forward from an
earlier session, a miss and a damaged file are never trusted from disk.
"""
import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from core.intelligence.rl import nse_calendar
from core.intelligence.rl.workflows.daily_review import SessionClose

SETTLED = date(2026, 12, 8)          # a Tuesday
IST = ZoneInfo("Asia/Kolkata")


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(nse_calendar, "market_session",
                        lambda now=None: {"last_close_day": SETTLED})
    monkeypatch.setattr(nse_calendar, "now_ist",
                        lambda: datetime(2026, 12, 9, 10, 0, tzinfo=IST))   # the day after: settled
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
    for n in ("AAA", "BBB", "CCC"):
        r = client.post("/portfolio/holdings", json={
            "symbol": n, "sector": "metals", "qty": 1, "buy_date": "2026-09-01", "price": 100.0})
        assert r.status_code == 200
    papi._reset_mark_cache()
    calls.clear()
    return client, calls, tmp_path


def _restart():
    """A deploy: the process forgets everything it held in memory."""
    papi._reset_mark_cache()


def test_a_fresh_process_reads_settled_closes_from_disk_and_fetches_nothing(env):
    client, calls, tmp = env
    first = client.get("/portfolio").json()["holdings"]
    assert len(calls) == 3
    assert (tmp / "settled_closes.json").exists()
    _restart()
    calls.clear()
    again = client.get("/portfolio").json()["holdings"]
    assert calls == []                                   # nothing downloaded after the restart
    assert [(h["last_close"], h["last_close_date"], h["pnl_pct"]) for h in again] == \
           [(h["last_close"], h["last_close_date"], h["pnl_pct"]) for h in first]
    assert all(h["last_close"] == 110.0 and h["last_close_date"] == "2026-12-08" for h in again)


def test_a_provisional_bar_is_not_written_to_disk(env, monkeypatch):
    client, calls, tmp = env
    # fetched at 10:00 IST on the session's own day: NSE's official close has not landed
    monkeypatch.setattr(nse_calendar, "now_ist",
                        lambda: datetime(2026, 12, 8, 10, 0, tzinfo=IST))
    client.get("/portfolio")
    assert len(calls) == 3
    f = tmp / "settled_closes.json"
    assert not f.exists() or json.loads(f.read_text(encoding="utf-8")) == {}
    _restart()
    calls.clear()
    client.get("/portfolio")
    assert len(calls) == 3                               # asked again, not served from disk


def test_a_bar_carried_forward_from_an_earlier_session_is_not_kept(env, monkeypatch):
    client, calls, tmp = env
    older = date(2026, 12, 4)
    monkeypatch.setattr(papi, "session_close",
                        lambda s, on: (SessionClose(95.0, older, "test"), on))
    client.get("/portfolio")
    f = tmp / "settled_closes.json"
    assert not f.exists() or json.loads(f.read_text(encoding="utf-8")) == {}


def test_a_damaged_file_is_ignored_and_rewritten(env):
    client, calls, tmp = env
    (tmp / "settled_closes.json").write_text("{not json", encoding="utf-8")
    rows = client.get("/portfolio").json()["holdings"]
    assert len(calls) == 3 and all(r["last_close"] == 110.0 for r in rows)
    _restart()
    calls.clear()
    client.get("/portfolio")
    assert calls == []                                   # the rewrite is sound


def test_a_new_session_does_not_read_the_old_sessions_close(env, monkeypatch):
    client, calls, tmp = env
    client.get("/portfolio")
    _restart()
    calls.clear()
    monkeypatch.setattr(nse_calendar, "market_session",
                        lambda now=None: {"last_close_day": date(2026, 12, 9)})
    client.get("/portfolio")
    assert {on for _s, on in calls} == {date(2026, 12, 9)} and len(calls) == 3


def test_only_the_latest_sessions_are_kept_so_the_file_stays_small(env, monkeypatch):
    client, calls, tmp = env
    day = date(2026, 11, 1)
    for i in range(7):
        d = date.fromordinal(day.toordinal() + i)
        monkeypatch.setattr(nse_calendar, "market_session",
                            lambda now=None, d=d: {"last_close_day": d})
        monkeypatch.setattr(nse_calendar, "now_ist",
                            lambda d=d: datetime(d.year, d.month, d.day, 20, 0, tzinfo=IST))
        _restart()
        client.get("/portfolio")
    data = json.loads((tmp / "settled_closes.json").read_text(encoding="utf-8"))
    assert len({k.split("|")[1] for k in data}) == 5



def test_two_app_workers_saving_at_once_keep_every_close(env):
    """Opus check 16 Dec: the Dockerfile runs two uvicorn workers; a thread lock does not
    reach the other process, so each one's read-modify-write could overwrite the other's."""
    import multiprocessing as mp
    client, calls, tmp = env

    def save_many(tag):
        for i in range(25):
            papi._settled_save((f"{tag}{i}", SETTLED), SessionClose(100.0 + i, SETTLED, "t"))

    ctx = mp.get_context("fork")
    procs = [ctx.Process(target=save_many, args=(t,)) for t in ("A", "B")]   # 2 processes only
    for p in procs:
        p.start()
    for p in procs:
        p.join(60)
        if p.is_alive():
            p.kill()
        assert p.exitcode == 0
    data = json.loads((tmp / "settled_closes.json").read_text(encoding="utf-8"))
    assert len(data) == 50
