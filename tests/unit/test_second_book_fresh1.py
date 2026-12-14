"""FRESH-1 — a second paper book must not change what the main book buys or sells.

Two real books in the test's own folder: the main one (`primary`) and a guest
(`g1`), made a guest by the marker file `guest_book.json` beside its
portfolio.json, written here by hand. Nothing is faked between the code under
test and the files: only prices, NSE, the clock and the news search are fixed.

Part A, what each test expects (worked by hand from its own fixture):
- a guest trades by the main book's switches; a member without the marker, and
  the main book itself, read their own;
- a guest's sale does not bring its idea forward in Saturday's dives, and a
  guest's holding does not stop a stock the main book sold from being dived;
- the managed list never moves for a guest, by its autopilot or by hand, and a
  guest's unreadable file does not stop the main book's releases;
- the event feed plans the main book's stocks only; a guest's own stocks are
  read in a pass of their own, into a store and a news count of their own;
- the daily pipeline leaves guests out unless it is asked for them alone.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.log_buffer as lb
from backend.shared.schemas.portfolio import (
    AdviceRecord, Holding, TransactionRecord, WatchlistItem)
from core.config import settings
from core.portfolio import autopilot as ap
from core.portfolio import deployment, parking, promotion
from core.portfolio.pricing import SessionClose
from core.portfolio.store import PortfolioStore

MON = date(2026, 7, 13)
TODAY = date(2026, 7, 31)
IST = timezone(timedelta(hours=5, minutes=30))
MAIN, GUEST, MEMBER = "primary", "g1", "m1"


@pytest.fixture(autouse=True)
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_ENABLED", "false")
    monkeypatch.setattr(lb, "_MANAGED_TICKERS_PATH", tmp_path / "data" / "managed_tickers.json")
    for name, value in {
        "PORTFOLIO_DATA_DIR": str(tmp_path / "pf"), "PORTFOLIO_DEFAULT_USER_ID": MAIN,
        "AUTOPILOT_ENABLED": True, "AUTOPILOT_DEPLOY_IDLE_CASH": False,
        "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX": False, "AUTOPILOT_TRIM_PCT": 25.0,
        "DECISION_GATE_MODE": "record", "ADVISOR_MAX_POSITION_PCT": 100.0,
        "ADVISOR_MAX_SECTOR_PCT": 100.0, "AUTOPILOT_MIN_CASH_FLOOR": 0.0,
        "PORTFOLIO_MAX_MANAGED_TICKERS": 40, "PORTFOLIO_OVERRIDES": {},
        "ADVISOR_CASE_WRITE": False,
    }.items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(ap, "_today_ist", lambda: TODAY)
    monkeypatch.setattr(ap, "_now_iso", lambda: "2026-07-14T11:30:00+00:00")
    monkeypatch.setattr(promotion, "resolve_company_name", lambda sym: f"{sym} Ltd")
    monkeypatch.setattr(ap, "session_close",
                        lambda sym, d: (SessionClose(100.0, d, "agree"), d))
    return tmp_path


def _h(sym: str, qty: float = 10, sector: str = "pharma") -> Holding:
    return Holding(symbol=sym, sector=sector, qty=qty, avg_buy_price=100.0,
                   adj_avg_price=100.0, adj_qty=qty, buy_date="2026-06-01")


def _book(tmp_path, name: str, holdings=(), watchlist=(), cash=100_000.0) -> PortfolioStore:
    s = PortfolioStore(user_id=name, base_dir=str(tmp_path / "pf"))
    p = s.load()
    p.holdings, p.watchlist = list(holdings), list(watchlist)
    p.cash_deployable, p.capital_in, p.autopilot = cash, 200_000.0, True
    s.save(p)
    return s


def _mark(tmp_path, name: str = GUEST) -> None:
    folder = tmp_path / "pf" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "guest_book.json").write_text('{"opened": "2026-07-13"}', encoding="utf-8")


def _write_managed(*entries: dict) -> None:
    lb._MANAGED_TICKERS_PATH.parent.mkdir(parents=True, exist_ok=True)
    lb._MANAGED_TICKERS_PATH.write_text(json.dumps(list(entries), indent=2), encoding="utf-8")


def _managed_bytes() -> bytes:
    return lb._MANAGED_TICKERS_PATH.read_bytes()


def _managed() -> dict[str, dict]:
    return {t["sym"]: t for t in json.loads(_managed_bytes())}


def _entry(sym: str, origin: str = "held", enabled: bool = True) -> dict:
    return {"sym": sym, "name": sym, "sector": "pharma", "enabled": enabled, "origin": origin,
            "cadence": "daily" if origin == "held" else "weekly", "promoted_at": "2026-07-01"}


def _advice(sym: str, verdict: str) -> AdviceRecord:
    return AdviceRecord(date=MON.isoformat(), user_id="u", symbol=sym, verdict=verdict,
                        close=100.0, unrealised_pnl_pct=0.0, stop_pct=12.0,
                        rationale_hash=f"{sym}-{verdict}")


def _run(store: PortfolioStore, *advice: AdviceRecord, report=None):
    return ap.execute_advice(store, store.load(), list(advice), {}, MON, sector_lookup={},
                             shelf_index={}, report=report)


# ---------------------------------------------------------------------------
# The switches
# ---------------------------------------------------------------------------

def test_a_guest_trades_by_the_main_books_switches(world, monkeypatch):
    """config.yaml's override names `primary` alone: deploying and parking on,
    30 holdings at most. The guest reads the same; a member without the marker
    reads the defaults (both off, the default maximum)."""
    monkeypatch.setattr(settings, "PORTFOLIO_OVERRIDES", {MAIN: {
        "deploy_idle_cash": True, "park_idle_cash_in_index": True, "max_holdings": 30}})
    monkeypatch.setattr(settings, "PORTFOLIO_MAX_HOLDINGS", 25)
    _book(world, GUEST)
    _book(world, MEMBER)
    _mark(world)
    assert deployment.breadth(GUEST) == deployment.breadth(MAIN)
    assert deployment.breadth(GUEST).deploy is True and deployment.breadth(GUEST).max_holdings == 30
    assert parking.switched_on(GUEST) is True
    assert deployment.breadth(MEMBER).deploy is False and parking.switched_on(MEMBER) is False
    assert deployment.breadth(MEMBER).max_holdings == 25


def test_a_marker_in_the_main_books_folder_does_not_make_it_a_guest(world):
    """The main book can never be a guest: a stray marker would take its
    holdings off the managed list and out of every shared reader."""
    _write_managed(_entry("BACK"), _entry("GONE"))
    s = _book(world, MAIN, [_h("BACK"), _h("GONE")])
    _mark(world, MAIN)
    _run(s, _advice("GONE", "EXIT"))
    assert {k: v["enabled"] for k, v in _managed().items()} == {"BACK": True, "GONE": False}


# ---------------------------------------------------------------------------
# Saturday's dives (leak 1)
# ---------------------------------------------------------------------------

def _sale(store: PortfolioStore, sym: str, day: str) -> None:
    store.append_transaction(TransactionRecord(
        txn_id=f"{store.user_id}-{sym}", date=day, ts=f"{day}T11:30:00+00:00",
        user_id=store.user_id, symbol=sym, side="SELL", qty=10, price=100.0, value=1000.0,
        cash_before=0.0, cash_after=1000.0, holding_qty_after=0.0, source="autopilot",
        verdict="EXIT", note="exit_full"))


def test_a_guests_sale_and_holding_do_not_reach_saturdays_dives(world):
    """The main book sold AAA; the guest sold BBB and still holds AAA. Saturday
    sees one sale, AAA, and nobody of concern holds it any more: exactly what
    it sees with no guest at all."""
    from core.discovery import shelf
    main = _book(world, MAIN, [_h("KEEP")])
    _sale(main, "AAA", "2026-07-14")
    alone = shelf.autopilot_sales(), shelf.no_longer_held({"AAA", "BBB", "KEEP"})
    guest = _book(world, GUEST, [_h("AAA")])
    _sale(guest, "BBB", "2026-07-15")
    _mark(world)
    assert (shelf.autopilot_sales(), shelf.no_longer_held({"AAA", "BBB", "KEEP"})) == alone
    assert set(alone[0]) == {"AAA"} and alone[1] == {"AAA", "BBB"}


def test_a_member_without_the_marker_still_counts(world):
    from core.discovery import shelf
    _book(world, MAIN)
    member = _book(world, MEMBER, [_h("AAA")])
    _sale(member, "BBB", "2026-07-15")
    assert set(shelf.autopilot_sales()) == {"BBB"}
    assert shelf.no_longer_held({"AAA", "BBB"}) == {"BBB"}


# ---------------------------------------------------------------------------
# The managed list (leak 2)
# ---------------------------------------------------------------------------

def test_a_guests_autopilot_run_never_writes_the_managed_list(world):
    """The guest holds NEW (not managed), WATCH (the main book's weekly entry)
    and SOLD, which it exits. With no guest rule NEW would be added and WATCH
    made daily. The main book's GONE entry, which nobody holds, is the main
    run's to release, not the guest's."""
    _write_managed(_entry("WATCH", "watchlist"), _entry("SOLD", "manual"), _entry("GONE"))
    before = _managed_bytes()
    _book(world, MAIN, watchlist=[WatchlistItem(symbol="WATCH", added="2026-07-01")])
    g = _book(world, GUEST, [_h("NEW"), _h("WATCH"), _h("SOLD")])
    _mark(world)
    report: dict = {}
    sold = _run(g, _advice("SOLD", "EXIT"), report=report)
    assert [(t.side, t.symbol) for t in sold] == [("SELL", "SOLD")]
    assert _managed_bytes() == before
    assert not report.get("not_reviewed")


def test_the_main_books_sale_is_released_while_a_guest_still_holds_it(world):
    _write_managed(_entry("BACK"), _entry("OTHER", "manual"))
    s = _book(world, MAIN, [_h("BACK")])
    _book(world, GUEST, [_h("BACK")])
    _mark(world)
    _run(s, _advice("BACK", "EXIT"))
    assert _managed()["BACK"]["enabled"] is False


def test_a_guests_quarantined_file_does_not_stop_the_main_books_releases(world):
    """A member's unreadable file does (FIX-032: its holdings are unknown); a
    guest's holdings never counted, so its file cannot hold a release back."""
    _write_managed(_entry("BACK"), _entry("OTHER", "manual"))
    s = _book(world, MAIN, [_h("BACK")])
    folder = world / "pf" / GUEST
    folder.mkdir(parents=True)
    (folder / "portfolio.json.corrupt-20260713").write_text("{", encoding="utf-8")
    _mark(world)
    _run(s, _advice("BACK", "EXIT"))
    assert _managed()["BACK"]["enabled"] is False

    _write_managed(_entry("BACK"), _entry("OTHER", "manual"))
    (folder / "guest_book.json").unlink()
    assert promotion.release_unheld()["released"] == []
    assert _managed()["BACK"]["enabled"] is True


@pytest.fixture
def client(world, monkeypatch):
    """The member routes, signed in as whoever `client.user` names."""
    import services.api.routes.portfolio_api as papi
    from services.api.auth import get_current_user
    monkeypatch.setattr(papi, "close_on", lambda sym, d: 100.0)
    app = FastAPI()
    app.include_router(papi.router)
    c = TestClient(app)
    c.user = GUEST
    app.dependency_overrides[get_current_user] = lambda: {"user_id": c.user, "role": "member"}
    return c


def _every_edit(client) -> None:
    """Add a holding, watch, unwatch, import, then remove a managed holding."""
    ok = [client.post("/portfolio/holdings", json={
              "symbol": "NEWH", "sector": "pharma", "qty": 5, "buy_date": "2026-07-10",
              "avg_buy_price": 100.0}),
          client.post("/portfolio/watchlist", json={"symbol": "NEWW", "sector": "pharma"}),
          client.post("/portfolio/import-csv",
                      content="symbol,sector,qty,avg_buy_price,buy_date\n"
                              "NEWC,pharma,5,100,2026-07-10\n"),
          client.delete("/portfolio/holdings/BACK"),
          client.delete("/portfolio/watchlist/WATCH")]
    assert [r.status_code for r in ok] == [200] * 5, [r.text[:200] for r in ok]


def _edited_book(world, name: str) -> PortfolioStore:
    _write_managed(_entry("BACK"), _entry("WATCH", "watchlist"), _entry("OTHER", "manual"))
    return _book(world, name, [_h("BACK")], [WatchlistItem(symbol="WATCH", added="2026-07-01")])


def test_a_guests_hand_edits_leave_the_managed_list_alone(world, client):
    g = _edited_book(world, GUEST)
    _mark(world)
    before = _managed_bytes()
    _every_edit(client)
    assert _managed_bytes() == before
    assert {h.symbol for h in g.load().holdings} == {"NEWH", "NEWC"}       # the book did change
    assert [w.symbol for w in g.load().watchlist] == ["NEWW"]


def test_a_members_hand_edits_move_it_as_before(world, client):
    client.user = MEMBER
    _edited_book(world, MEMBER)
    _every_edit(client)
    m = _managed()
    assert {"NEWH", "NEWW", "NEWC"} <= set(m)
    assert (m["BACK"]["enabled"], m["WATCH"]["enabled"]) == (False, False)


def test_a_guests_home_page_removal_leaves_the_managed_list_alone(world, monkeypatch):
    import asyncio
    import services.api.routes.ui_data as ui
    monkeypatch.setattr(ui.atlas_store, "enabled", lambda: True)
    monkeypatch.setattr(PortfolioStore, "_sync_instrument", lambda self, *a, **k: None)
    _edited_book(world, GUEST)
    _mark(world)
    before = _managed_bytes()
    out = asyncio.run(ui.update_watchlist(ui._WatchlistBody(remove=["WATCH"]),
                                          user={"user_id": GUEST, "role": "member"}))
    assert out == {"watchlist": []} and _managed_bytes() == before


def test_a_guest_watching_a_shelf_idea_leaves_it_on_the_shelf(world, monkeypatch):
    """Promoting an idea takes it off the active shelf, where the main book
    buys from. A guest's promotion only fills its own watchlist."""
    from backend.shared.schemas.discovery import ShelfIdea
    from core.discovery import shelf
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(world / "disc"))
    monkeypatch.setattr(shelf, "unnamed_why", lambda idea, keys: "")     # FIX-026, not under test
    _write_managed(_entry("OTHER", "manual"))
    store = shelf.ShelfStore()
    s = store.load()
    s.ideas = [ShelfIdea(symbol="IDEA", sector="pharma", added="2026-07-11", dived="2026-07-11",
                         conviction=0.8, verdict="BUY", model_verdict="BUY", entry_low=96.0,
                         entry_high=104.0, invalidation_level=90.0, thesis="why")]
    store.save(s)
    g = _book(world, GUEST)
    _mark(world)
    before = _managed_bytes()
    assert store.promote("IDEA", user_id=GUEST)["status"] == "promoted"
    assert [w.symbol for w in g.load().watchlist] == ["IDEA"]
    assert [i.status for i in store.load().ideas] == ["active"]
    assert _managed_bytes() == before
    _book(world, MAIN)
    store.promote("IDEA", user_id=MAIN)
    assert [i.status for i in store.load().ideas] == ["promoted"] and "IDEA" in _managed()


# ---------------------------------------------------------------------------
# The event feed (leak 5)
# ---------------------------------------------------------------------------

@pytest.fixture
def feed(world, monkeypatch):
    """The real run over real stores; NSE answers nothing, each stock gets one
    news search, which is recorded and finds nothing."""
    from core.events import feed as f
    for name, value in {
        "EVENTS_ENABLED": True, "EVENTS_DATA_DIR": str(world / "events"),
        "EVENTS_NEWS_QUERIES_PER_DAY": 40, "EVENTS_MAX_SYMBOLS": 60,
        "EVENTS_INGEST_ON_RESULTS": True, "DISCOVERY_DATA_DIR": str(world / "disc"),
        "EVENTS_DISCLOSE_INSIDER": False, "EVENTS_DISCLOSE_SAST": False,
        "EVENTS_DISCLOSE_PLEDGE": False, "EVENTS_DISCLOSE_OWNERSHIP": False,
        "GUEST_DATA_DIR": str(world / "guest"),
    }.items():
        monkeypatch.setattr(settings, name, value, raising=False)
    f.searched = []
    monkeypatch.setattr(f, "_identity_issue", lambda s, on: "")
    monkeypatch.setattr(f, "_nse_code", lambda s, on: s)
    monkeypatch.setattr(f, "_make_nse", lambda: object())
    monkeypatch.setattr(f, "_close_nse", lambda nse: None)
    monkeypatch.setattr(f, "_fetch_filings",
                        lambda nse, code, since, until: {"announcements": [], "board_meetings": [],
                                                         "errors": {}})
    monkeypatch.setattr(f, "_news_query", lambda s: (s, s))
    monkeypatch.setattr(f, "_search_news", lambda q: (f.searched.append(q), ([], "ok"))[1])
    monkeypatch.setattr(f, "_search_usage", lambda: {})
    return f


AT = datetime(2026, 7, 13, 18, 30, tzinfo=IST)


def test_the_feed_plans_the_main_books_stocks_only(world, feed):
    _book(world, MAIN, [_h("MMM")], [WatchlistItem(symbol="WWW", added="2026-07-01")])
    alone = feed.tracked_symbols()
    _book(world, GUEST, [_h("AAA"), _h("MMM")], [WatchlistItem(symbol="BBB", added="2026-07-01")])
    _mark(world)
    assert feed.tracked_symbols() == alone == [("MMM", "held"), ("WWW", "watched")]


def test_a_guests_own_stocks_are_read_apart_on_their_own_count(world, feed, monkeypatch):
    """The main book tracks MMM; the guest holds MMM and AAA. The guest pass
    reads AAA alone, counts its search in its own store, and never runs the
    dossier ingest, which writes the main book's files."""
    from core.events.store import EventStore
    _book(world, MAIN, [_h("MMM")])
    _book(world, GUEST, [_h("AAA"), _h("MMM")])
    _mark(world)
    feed.run_event_feed("pm", now=AT)
    assert feed.searched == ["MMM"]
    main_files = {p.name: p.read_bytes() for p in (world / "events").rglob("*") if p.is_file()}
    monkeypatch.setattr(feed, "_one_symbol_real", feed._one_symbol, raising=False)
    monkeypatch.setattr(feed, "_one_symbol",
                        lambda *a, **k: (feed._one_symbol_real(*a, **k), True)[1])
    monkeypatch.setattr(feed, "_trigger_ingest",
                        lambda *a, **k: pytest.fail("a guest pass ran the dossier ingest"))
    rec = feed.run_guest_event_feed(now=AT)
    assert feed.searched == ["MMM", "AAA"]
    assert (rec["status"], rec["symbols_used"], rec["news_queries_used"]) == ("ok", 1, 1)
    assert {p.name: p.read_bytes() for p in (world / "events").rglob("*")
            if p.is_file()} == main_files
    own = EventStore(world / "guest" / "events").load_state()["queries"]
    assert own == {"day": "2026-07-13", "used": 1}


def test_no_guest_means_no_guest_pass_and_no_folder(world, feed):
    _book(world, MAIN, [_h("MMM")])
    _book(world, MEMBER, [_h("AAA")])
    rec = feed.run_guest_event_feed(now=AT)
    assert rec["status"] == "no_guest_stocks" and feed.searched == []
    assert not (world / "guest").exists()


# ---------------------------------------------------------------------------
# The pipeline (leak 6)
# ---------------------------------------------------------------------------

def _books_run(monkeypatch, ids, **kw) -> tuple[list[str], dict]:
    import core.portfolio.pipeline as pl
    ran: list[str] = []
    monkeypatch.setattr(settings, "ADVISOR_ENABLED", True)
    monkeypatch.setattr(pl, "is_trading_day", lambda d: True)
    monkeypatch.setattr(pl, "active_user_ids", lambda: list(ids))
    monkeypatch.setattr(pl, "sync_corp_actions", lambda store, d: ran.append(store.user_id))
    return ran, pl.run_post_review_pipeline(MON, **kw)


def test_the_pipeline_runs_the_main_book_first_and_leaves_guests_out(world, monkeypatch):
    """No book holds anything, so each is synced and passed over: the sync says
    who ran, and in what order."""
    for name in (GUEST, MEMBER, MAIN):
        _book(world, name)
    _mark(world)
    ran, out = _books_run(monkeypatch, [GUEST, MEMBER, MAIN])
    assert ran == [MAIN, MEMBER] and out["users"] == 2


def test_the_pipeline_runs_the_guests_alone_when_asked(world, monkeypatch):
    for name in (GUEST, MEMBER, MAIN):
        _book(world, name)
    _mark(world)
    ran, out = _books_run(monkeypatch, [GUEST, MEMBER, MAIN], guests=True)
    assert ran == [GUEST] and out["users"] == 1
