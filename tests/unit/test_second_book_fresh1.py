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

Part B2, what the pipeline reads for a guest (the files are written by the
app's own stores, in the main book's folders and in the guest's):
- a stock the main book's reviews cover every day is read from them, under the
  managed record's sector; any other from the guest's own reviews;
- the newest analysis of either score history decides a guest's top-up and its
  research verdict, and both event stores count, an event in both once;
- the main book, and a member without the marker, read the main book's only.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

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
    monkeypatch.setattr(papi, "session_close",
                        lambda sym, d: (SessionClose(100.0, d, "agree"), d))
    monkeypatch.setattr(papi.corp_actions, "known_rows", lambda held, on: ({}, {}))   # FIX-079
    from core.intelligence.rl import nse_calendar      # FIX-086: a hand sale waits for the close
    monkeypatch.setattr(nse_calendar, "now_ist", lambda: datetime(
        2026, 10, 23, 19, 30, tzinfo=nse_calendar.IST))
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


# ---------------------------------------------------------------------------
# What the pipeline reads for a guest (part B2)
# ---------------------------------------------------------------------------

MAIN_ROOT, GUEST_ROOT = Path("data/predictions"), Path("data/guest/predictions")
MAIN_SCORES, GUEST_SCORES = Path("data/scores.db"), Path("data/guest/scores.db")
MAIN_EVENTS, GUEST_EVENTS = Path("data/events"), Path("data/guest/events")


def _forecast(root: Path, sector: str, target: float, confidence: float, sym: str = "OWN") -> None:
    """July's envelope of the stock: from its 100.0 to `target` on 31 July."""
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    from core.schemas.feedback import DailyForecast, PredictionEnvelope
    PredictionStore(sym, sector=sector, base_dir=str(root)).save_envelope(PredictionEnvelope(
        ticker=sym, sector=sector, cycle_id=f"{sym}_2026-07", generated_at="2026-07-01T04:00:00",
        base_close=100.0, daily_forecasts=[
            DailyForecast(day=n, date=day, predicted_close=close, predicted_verdict="HOLD",
                          predicted_agent_scores={}, confidence=confidence,
                          data_gate="actionable")
            for n, day, close in ((9, MON.isoformat(), 100.0), (23, "2026-07-31", target))]))


def _analysis(path: Path, verdict: str, run_at: str, sym: str = "OWN",
              score: float = 0.7) -> None:
    """One score-history row; `run_at` is naive UTC, as the store keeps it."""
    from core.schemas.pipeline import FinalReport
    from services.data.stores.score_store import ScoreStore
    row = ScoreStore(str(path)).save(FinalReport(
        ticker=sym, company_name=sym, final_score=score, verdict=verdict, model_verdict=verdict,
        weighted_agent_scores={}, decision_gate={"status": "actionable"}))
    with closing(sqlite3.connect(path)) as db:
        db.execute("UPDATE score_history SET run_at = ? WHERE id = ?", (run_at, row))
        db.commit()


def _filing(root: Path, n: int, what: str = "Somebody left.", sym: str = "OWN") -> None:
    """A bad NSE filing of Friday 10 July, the close before MON's, whose own
    words may sell (FIX-092): 1 the auditor left, 2 the managing director."""
    from backend.shared.schemas.events import CompanyEvent
    from core.events.store import EventStore
    EventStore(root).append_new(sym, [CompanyEvent(
        id=f"nse-{n}", symbol=sym, what=what, category="results", direction="negative",
        title="Resignation", text="Resignation of " + {
            1: "the Statutory Auditors of the Company",
            2: "Mr. A B as Managing Director of the company"}[n],
        materiality="high", source="nse_announcement",
        published_at=f"2026-07-10T1{n}:00:00+05:30", fetched_at="2026-07-10T18:30:00+05:30")])


@pytest.fixture
def evening(world, monkeypatch):
    """`evening(name)` runs the pipeline for that book on MON, for real: the
    advice, the evidence exit rule (config.yaml's) and the trades. Prices,
    NSE's lists and the deliveries are fixed. It returns {symbol: what the
    stock's decision was given}."""
    import core.portfolio.cases as cases
    import core.portfolio.pipeline as pl
    for name, value in {"ADVISOR_ENABLED": True, "ADVISOR_NARRATE": False,
                        "ADVISOR_PLAIN_REASONS": False, "ADVISOR_CASE_WRITE": True,
                        "DISCOVERY_DATA_DIR": str(world / "disc")}.items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(pl, "is_trading_day", lambda d: True)
    monkeypatch.setattr(pl, "_switch_eval_enabled", lambda: False)
    monkeypatch.setattr(pl, "sync_corp_actions", lambda store, d: {})
    monkeypatch.setattr(pl, "refresh_events_calendar", lambda symbols: {"events": {}})
    monkeypatch.setattr(pl, "get_price_history", lambda sym, years=1: None)
    monkeypatch.setattr(pl, "float_mcap_read", lambda sym: (None, "not read"))
    monkeypatch.setattr(pl, "session_close", lambda sym, d: (SessionClose(100.0, d, "agree"), d))
    monkeypatch.setattr("core.delivery.alerts.emit_alerts", lambda *a, **k: {"emitted": 0})
    monkeypatch.setattr("core.delivery.channels.deliver", lambda *a, **k: {"delivered": False})
    given: dict[str, dict] = {}
    decide, review_pillars = pl.gated_decide, cases.review_pillars

    def watched(signals, holding, *a, evidence=None, **kw):
        given.setdefault(holding.symbol, {}).update(
            forecast=(signals.envelope_direction, signals.confidence),
            top_up_wait=signals.top_up_wait, research=evidence.research_verdict,
            score=signals.analysis_score,
            events=[e["id"] for e in evidence.negative_events], gaps=evidence.gaps)
        return decide(signals, holding, *a, evidence=evidence, **kw)

    def pillars(store, holding, events, on, **kw):
        events = list(events)
        given.setdefault(holding.symbol, {})["case_events"] = [(e.id, e.what) for e in events]
        return review_pillars(store, holding, events, on, **kw)
    monkeypatch.setattr(pl, "gated_decide", watched)
    monkeypatch.setattr(cases, "review_pillars", pillars)

    def run(name: str) -> dict[str, dict]:
        given.clear()
        monkeypatch.setattr(pl, "active_user_ids", lambda: [name])
        out = pl.run_post_review_pipeline(MON, guests=name == GUEST)
        assert out["status"] == "completed" and out["users"] == 1 and not out["not_advised"]
        return dict(given)
    return run


def _three_books(world, *holdings: Holding) -> None:
    """The main book, a guest and a member without the marker, same holdings."""
    for name in (MAIN, GUEST, MEMBER):
        _book(world, name, holdings)
    _mark(world)


def test_a_guests_advice_reads_its_own_reviews_of_a_stock_only_it_holds(world, evening):
    """The main book's folder still holds an old forecast of OWN (up to 120,
    80% sure); the guest's own says down to 80, 30% sure."""
    _three_books(world, _h("OWN"))
    _write_managed(_entry("OTHER"))
    _forecast(MAIN_ROOT, "pharma", 120.0, 0.8)
    _forecast(GUEST_ROOT, "pharma", 80.0, 0.3)
    assert evening(GUEST)["OWN"]["forecast"] == ("DOWN", 0.3)
    assert evening(MAIN)["OWN"]["forecast"] == ("UP", 0.8)
    assert evening(MEMBER)["OWN"]["forecast"] == ("UP", 0.8)


@pytest.mark.parametrize("entry, read", [
    ({"cadence": "daily"}, ("UP", 0.8)),
    ({"cadence": None}, ("UP", 0.8)),               # no cadence kept means every day
    ({"cadence": "weekly"}, ("DOWN", 0.3)),         # watched: main reviews it on one weekday
    ({"cadence": "daily", "enabled": False}, ("DOWN", 0.3)),       # main sold it
], ids=["daily", "no cadence", "weekly", "switched off"])
def test_a_guest_reads_the_main_books_reviews_only_while_they_run_daily(world, evening, entry, read):
    """Main's daily reviews write under the managed record's sector
    (chemicals), which is not the one the guest's holding keeps (pharma)."""
    _three_books(world, _h("OWN"))
    record = {**_entry("OWN"), "sector": "chemicals", **entry}
    _write_managed(_entry("OTHER"), {k: v for k, v in record.items() if v is not None})
    _forecast(MAIN_ROOT, "chemicals", 120.0, 0.8)
    _forecast(MAIN_ROOT, "pharma", 100.0, 0.5)
    _forecast(GUEST_ROOT, "pharma", 80.0, 0.3)
    _forecast(GUEST_ROOT, "chemicals", 100.0, 0.6)
    assert evening(GUEST)["OWN"]["forecast"] == read


def test_no_readable_managed_list_sends_a_guest_to_its_own_reviews(world, evening):
    """A reader must not write: log_buffer's loader would seed a new list."""
    _three_books(world, _h("OWN"))
    _forecast(MAIN_ROOT, "pharma", 120.0, 0.8)
    _forecast(GUEST_ROOT, "pharma", 80.0, 0.3)
    assert evening(GUEST)["OWN"]["forecast"] == ("DOWN", 0.3)
    assert not lb._MANAGED_TICKERS_PATH.exists()


@pytest.mark.parametrize("main_at, guest_at, newest", [
    ("2026-07-08T12:00:00", "2026-07-10T12:00:00.250000", "SELL"),
    ("2026-07-10T12:00:00.250000", "2026-07-08T12:00:00", "BUY"),
], ids=["the guest's is newer", "main's is newer"])
def test_the_newest_analysis_of_either_history_speaks_for_a_guest(world, evening, main_at,
                                                                 guest_at, newest):
    """Main's row says BUY, the guest's SELL. A third, made after MON's close,
    is too late for either. The main book and a member read main's BUY."""
    _three_books(world, _h("OWN"))
    _write_managed(_entry("OTHER"))
    _analysis(MAIN_SCORES, "BUY", main_at, score=0.71)
    _analysis(GUEST_SCORES, "SELL", guest_at, score=0.32)
    _analysis(GUEST_SCORES, "STRONG BUY", "2026-07-13T12:00:00", score=0.88)
    own = evening(GUEST)["OWN"]
    assert own["research"] == newest
    assert own["top_up_wait"] == ("" if newest == "BUY" else "latest analysis is SELL")
    assert own["score"] == (0.71 if newest == "BUY" else 0.32)       # FIX-074: a switch's own side
    for name in (MAIN, MEMBER):
        read = evening(name)["OWN"]
        assert (read["research"], read["top_up_wait"], read["score"]) == ("BUY", "", 0.71)


def test_both_event_stores_count_for_a_guest_each_event_once(world, evening):
    """Filing 1 is in both stores, read apart by two model calls: main's
    reading of it stands. The exit evidence and the case upkeep see the same.
    Bought on 6 July, the stock is inside its minimum holding period, so no
    filing sells it before the upkeep."""
    _three_books(world, _h("OWN").model_copy(update={"buy_date": "2026-07-06"}))
    _write_managed(_entry("OTHER"))
    _filing(MAIN_EVENTS, 1, "main's words")
    _filing(GUEST_EVENTS, 1, "the guest's words")
    _filing(GUEST_EVENTS, 2, "only here")
    own = evening(GUEST)["OWN"]
    assert own["events"] == ["nse-1", "nse-2"]
    assert own["case_events"] == [("nse-1", "main's words"), ("nse-2", "only here")]
    for name in (MAIN, MEMBER):
        read = evening(name)["OWN"]
        assert read["events"] == ["nse-1"] and read["case_events"] == [("nse-1", "main's words")]


def test_a_guest_sells_on_the_filing_its_own_feed_read_and_the_main_book_does_not(world, evening):
    """The trade itself: bought on 1 June, past the minimum holding period,
    with one bad filing in the guest's store alone."""
    _three_books(world, _h("OWN"))
    _write_managed(_entry("OTHER"))
    _filing(GUEST_EVENTS, 2)
    for name, sold in ((GUEST, [("SELL", "OWN", 10.0)]), (MAIN, []), (MEMBER, [])):
        evening(name)
        ledger = PortfolioStore(user_id=name, base_dir=str(world / "pf")).load_transactions()
        assert [(t.side, t.symbol, t.qty) for t in ledger] == sold, name


def test_a_guests_evening_changes_no_file_the_main_book_reads(world, evening):
    """Every file outside the guest's own folders and data/telemetry.db (the
    app's log and call counts) is as it was, byte for byte."""
    _three_books(world, _h("OWN"), _h("BOTH"))
    _write_managed(_entry("BOTH"))
    for sym in ("OWN", "BOTH"):
        _forecast(MAIN_ROOT, "pharma", 120.0, 0.8, sym)
        _analysis(MAIN_SCORES, "BUY", "2026-07-08T12:00:00", sym)
        _filing(MAIN_EVENTS, 1, sym=sym)

    def files() -> dict[str, bytes]:
        here = {p.as_posix(): p.read_bytes() for p in Path("data").rglob("*") if p.is_file()}
        there = {str(p): p.read_bytes() for p in (world / "pf").rglob("*") if p.is_file()}
        return {k: v for k, v in {**here, **there}.items()
                if not k.startswith(("data/guest/", "data/telemetry.db", str(world / "pf" / GUEST)))}
    before = files()
    evening(GUEST)
    assert files() == before


def test_an_unreadable_guest_history_holds_the_top_up_and_says_so(world, evening):
    """Main's BUY alone must not pass for the newest analysis. The stock is
    still advised, and the main book never opens the guest's file."""
    _three_books(world, _h("OWN"))
    _write_managed(_entry("OTHER"))
    _analysis(MAIN_SCORES, "BUY", "2026-07-08T12:00:00")
    GUEST_SCORES.parent.mkdir(parents=True, exist_ok=True)
    GUEST_SCORES.write_bytes(b"not a database" * 100)
    own = evening(GUEST)["OWN"]
    assert own["top_up_wait"] == "latest analysis could not be read"
    assert own["research"] == "" and any("research verdicts unread" in g for g in own["gaps"])
    assert own["score"] is None
    read = evening(MAIN)["OWN"]
    assert (read["research"], read["top_up_wait"], read["gaps"]) == ("BUY", "", [])
