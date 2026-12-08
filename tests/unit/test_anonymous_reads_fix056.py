"""FIX-056: an anonymous caller cannot read an account's stocks.

Production demands a sign-in (`AUTH_REQUIRED` true), yet on 2 Dec 2026 three
reads named an account's stocks to a caller with no session (B-178):
`GET /ui/watchlist` fell back to the default user's watchlist (21 stocks),
`GET /ui/tickers/managed` had no check and said which stocks a book holds or
has held and when each joined (`origin`, `cadence`, `promoted_at`), and
`GET /ui/bootstrap` served `WATCHLIST` from the legacy file to anyone.

The rule, written from the card and tested through the real application
(every router and middleware, real sessions in a real users.db, real
portfolio files, the real managed list and legacy watchlist file, all in the
test's own folder; yfinance replaced by a module that raises):

- an anonymous GET of each route names no stock of either account, none of
  the legacy file's, and no `origin`, `cadence` or `promoted_at`; the
  default-user fallback is gone, also when the query names a user;
- a member reads only their own watchlist, and the managed list without
  `origin`, `cadence`, `promoted_at` or any other field the screens do not
  read; the owner (the operator role, `role == "owner"`) and the machine key
  read every field, as before;
- an anonymous visit gets an empty list in the same shape, not an error
  page: the watchlist and bootstrap answer 200; the managed list answers 401,
  which both screens that read it turn into an empty list (asserted from the
  screens' own source below);
- with `AUTH_REQUIRED` off, a caller with no session is the owner
  passthrough, here as on every route, so nothing changes there.

Worked example (Atlas on, as in config.yaml): the owner watches QOWNWATCHA
and QOWNWATCHB and holds QOWNHELD; the member watches QMEMWATCH; the legacy
file lists QFILEWATCH and MARUTI. Anonymous: `/ui/watchlist` gives
`{"watchlist": [], "tickers": []}`, `/ui/bootstrap` gives `WATCHLIST: []`,
`/ui/tickers/managed` gives 401. The member gets `["QMEMWATCH"]` and the
managed list's names, sectors and switches; the owner gets
`["QOWNWATCHA", "QOWNWATCHB"]` and the whole managed file.
"""
from __future__ import annotations

import json
import sys
import types
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

import services.api.log_buffer as lb
from backend.shared.schemas.portfolio import Holding, Portfolio, WatchlistItem
from core.config import settings
from core.portfolio.store import PortfolioStore
from services.api.routes import ui_data
from services.api.server import app
from services.data.stores import atlas_store, score_store, user_store
from services.data.stores.score_store import ScoreStore

REPO = Path(__file__).resolve().parents[2]
KEY = "machine-key-for-fix056-tests"

OWNER_WATCH = ["QOWNWATCHA", "QOWNWATCHB"]
OWNER_HELD = "QOWNHELD"
MEMBER_WATCH = ["QMEMWATCH"]
FILE_WATCH = ["QFILEWATCH", "MARUTI"]      # the legacy global file (Atlas off, bootstrap)
PRIVATE = set(OWNER_WATCH) | {OWNER_HELD} | set(MEMBER_WATCH) | {"QFILEWATCH"}

MANAGED = [
    # A stock the book held and sold: M5 keeps it as held, switched off.
    {"sym": "QMGDHELD", "name": "Held Ltd", "sector": "automobile", "enabled": False,
     "origin": "held", "cadence": "daily", "promoted_at": "2026-11-02"},
    {"sym": "QMGDWATCH", "name": "Watched Ltd", "sector": "it_sector", "enabled": True,
     "origin": "watchlist", "cadence": "weekly", "promoted_at": "2026-11-20"},
    {"sym": "TATAMOTORS", "name": "Tata Motors", "sector": "automobile", "enabled": True},
    # A field added later reaches the operator only.
    {"sym": "QMGDNOTE", "name": "Note Ltd", "sector": "automobile", "enabled": True,
     "note": "joined 2026-11-25 from QOWNHELD's account"},
]
OPERATOR_ONLY = ("origin", "cadence", "promoted_at", "note", "2026-11-02", "2026-11-20",
                 "2026-11-25", "held", "weekly", "daily")
MEMBER_FIELDS = {"sym", "name", "sector", "enabled"}


class _Clock:
    now = datetime(2026, 1, 1)


class _FakeDT(datetime):
    @classmethod
    def utcnow(cls):
        return _Clock.now


def _report(sym, verdict, score):
    ws = types.SimpleNamespace(raw=score, weight=0.5, weighted=score / 2)
    return types.SimpleNamespace(
        ticker=sym, company_name=f"{sym} Ltd", final_score=score, verdict=verdict,
        weighted_agent_scores={"fundamentals": ws, "sentiment": ws},
        investment_thesis=f"{sym} thesis", conviction_drivers=[f"{sym} driver"],
        top_risks=[], model_dump=lambda: {}, model_dump_json=lambda: "{}")


def _holding(symbol):
    return Holding(symbol=symbol, sector="Test", qty=1, avg_buy_price=100.0, adj_avg_price=100.0,
                   adj_qty=1, buy_date="2026-09-01")


@pytest.fixture(params=["atlas-on", "atlas-off"])
def world(request, tmp_path, monkeypatch):
    """An owner and a member with live sessions and their own watchlists, the
    legacy watchlist file, a managed list with held and watchlist origins,
    sign-in required (as in production) and the machine key set."""
    monkeypatch.setenv("ATLAS_ENABLED", "false")
    monkeypatch.setenv("SCHEDULER_KEY", KEY)
    monkeypatch.setattr(user_store, "_DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(user_store, "_conn_holder", {"conn": None})
    monkeypatch.setattr(lb, "_MANAGED_TICKERS_PATH", tmp_path / "data" / "managed_tickers.json")
    monkeypatch.setattr(ui_data, "_WATCHLIST_PATH", tmp_path / "data" / "watchlist.json")
    monkeypatch.setattr(PortfolioStore, "_sync_instrument", lambda self, *a, **k: None)
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True)
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "portfolios"))
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path / "discovery"))
    monkeypatch.setattr(atlas_store, "enabled", lambda: request.param == "atlas-on")

    owner = user_store.create_user("o-fix056@example.invalid", "pw-for-tests-1", "O", role="owner",
                                   user_id=settings.PORTFOLIO_DEFAULT_USER_ID)
    member = user_store.create_user("m-fix056@example.invalid", "pw-for-tests-1", "M")
    PortfolioStore(user_id=owner["user_id"]).save(Portfolio(
        user_id=owner["user_id"], holdings=[_holding(OWNER_HELD)],
        watchlist=[WatchlistItem(symbol=s, added="2026-10-01") for s in OWNER_WATCH]))
    PortfolioStore(user_id=member["user_id"]).save(Portfolio(
        user_id=member["user_id"],
        watchlist=[WatchlistItem(symbol=s, added="2026-10-01") for s in MEMBER_WATCH]))
    lb._MANAGED_TICKERS_PATH.parent.mkdir(parents=True, exist_ok=True)
    lb._MANAGED_TICKERS_PATH.write_text(json.dumps(MANAGED, indent=2), encoding="utf-8")
    ui_data._WATCHLIST_PATH.write_text(json.dumps(FILE_WATCH), encoding="utf-8")

    # MARUTI is a built-in bootstrap ticker rising to BUY 0.72: a suggestion,
    # unless the viewer's watchlist (the legacy file) already lists it.
    store = ScoreStore(db_path=str(tmp_path / "scores.db"))
    monkeypatch.setattr(score_store, "datetime", _FakeDT)
    real_now = datetime.utcnow()
    for hours, score in ((30, 0.55), (2, 0.72)):
        _Clock.now = real_now - timedelta(hours=hours)
        store.save(_report("MARUTI", "BUY", score))
    monkeypatch.setattr(score_store, "datetime", datetime)
    monkeypatch.setattr(ui_data, "_score_store", lambda: store)

    yf = types.ModuleType("yfinance")

    class _Ticker:
        def __init__(self, sym):
            self.sym = sym

        def history(self, *a, **k):
            raise ConnectionError("no market in this test")
    yf.Ticker = _Ticker
    yf.download = lambda *a, **k: (_ for _ in ()).throw(ConnectionError("no market in this test"))
    monkeypatch.setitem(sys.modules, "yfinance", yf)

    headers = {"owner": {"Authorization": f"Bearer {user_store.create_session(owner['user_id'], True)}"},
               "member": {"Authorization": f"Bearer {user_store.create_session(member['user_id'], True)}"},
               "machine": {"X-Scheduler-Key": KEY},
               "anonymous": {}}
    yield types.SimpleNamespace(client=TestClient(app), headers=headers, tmp=tmp_path,
                                mode=request.param, owner=owner["user_id"], member=member["user_id"])
    if user_store._conn_holder.get("conn") is not None:
        user_store._conn_holder["conn"].close()


def _named(text: str) -> set[str]:
    return {s for s in PRIVATE if s in text}


def _portfolio_dirs(tmp: Path) -> set[str]:
    return {p.name for p in (tmp / "portfolios").iterdir()}


# ---------------------------------------------------------------------------
# Anonymous: no symbol of either account, none of the file's, no origin or date
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("query", [{}, {"user_id": settings.PORTFOLIO_DEFAULT_USER_ID}])
def test_an_anonymous_watchlist_read_is_empty_and_never_the_default_user_s(world, query):
    before = _portfolio_dirs(world.tmp)
    r = world.client.get("/ui/watchlist", params=query)
    assert r.status_code == 200
    assert r.json() == {"watchlist": [], "tickers": []}
    assert _named(r.text) == set()
    assert "MARUTI" not in r.text
    # The read creates no account's folder.
    assert _portfolio_dirs(world.tmp) == before


def test_an_anonymous_bootstrap_names_no_watchlist_and_hides_none_by_it(world):
    r = world.client.get("/ui/bootstrap")
    assert r.status_code == 200
    body = r.json()
    assert body["WATCHLIST"] == []
    assert _named(r.text) == set()
    # MARUTI is in the legacy file. An anonymous suggestion list that left it
    # out would say so; it is suggested as for any viewer with no watchlist.
    assert [s["sym"] for s in body["SUGGESTIONS"]] == ["MARUTI"]


def test_an_anonymous_managed_list_read_is_refused_and_names_nothing(world):
    r = world.client.get("/ui/tickers/managed")
    assert r.status_code == 401
    assert not any(t["sym"] in r.text for t in MANAGED)
    assert not any(word in r.text for word in OPERATOR_ONLY)


# ---------------------------------------------------------------------------
# Signed in: each account its own; the operator alone the managed list's detail
# ---------------------------------------------------------------------------

def test_each_account_reads_its_own_watchlist(world):
    owner = world.client.get("/ui/watchlist", headers=world.headers["owner"])
    member = world.client.get("/ui/watchlist", headers=world.headers["member"])
    assert owner.status_code == member.status_code == 200
    if world.mode == "atlas-on":
        assert owner.json()["watchlist"] == OWNER_WATCH
        assert member.json()["watchlist"] == MEMBER_WATCH
        assert _named(member.text) == set(MEMBER_WATCH)
        assert _named(owner.text) == set(OWNER_WATCH)
    else:
        # Atlas off: the legacy global list, one for everyone, as before.
        assert owner.json()["watchlist"] == member.json()["watchlist"] == FILE_WATCH
    assert [t["sym"] for t in member.json()["tickers"]] == member.json()["watchlist"]


def test_a_signed_in_bootstrap_keeps_its_watchlist(world):
    body = world.client.get("/ui/bootstrap", headers=world.headers["owner"]).json()
    assert body["WATCHLIST"] == FILE_WATCH
    assert body["SUGGESTIONS"] == []          # MARUTI is on the viewer's list


@pytest.mark.parametrize("who", ["owner", "machine"])
def test_the_operator_reads_the_whole_managed_list(world, who):
    r = world.client.get("/ui/tickers/managed", headers=world.headers[who])
    assert r.status_code == 200
    assert r.json() == {"tickers": MANAGED}


def test_a_member_reads_the_managed_names_without_origin_cadence_or_dates(world):
    r = world.client.get("/ui/tickers/managed", headers=world.headers["member"])
    assert r.status_code == 200
    tickers = r.json()["tickers"]
    assert [t["sym"] for t in tickers] == [t["sym"] for t in MANAGED]
    for got, entry in zip(tickers, MANAGED):
        assert got == {k: entry[k] for k in MEMBER_FIELDS}
    assert not any(word in r.text for word in OPERATOR_ONLY)


def test_an_invalid_session_is_still_refused_where_it_was(world):
    bad = {"Authorization": "Bearer not-a-session"}
    assert world.client.get("/ui/watchlist", headers=bad).status_code == 401
    assert world.client.get("/ui/tickers/managed", headers=bad).status_code == 401
    # The bootstrap's only private part is the watchlist: an expired token
    # reads as no token there, and the market data still loads.
    r = world.client.get("/ui/bootstrap", headers=bad)
    assert r.status_code == 200
    assert r.json()["WATCHLIST"] == []
    assert _named(r.text) == set()


# ---------------------------------------------------------------------------
# AUTH_REQUIRED off: no session is the owner passthrough, unchanged
# ---------------------------------------------------------------------------

def test_with_sign_in_off_no_session_is_still_the_owner(world, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_REQUIRED", False)
    assert world.client.get("/ui/tickers/managed").json() == {"tickers": MANAGED}
    assert world.client.get("/ui/bootstrap").json()["WATCHLIST"] == FILE_WATCH
    expected = OWNER_WATCH if world.mode == "atlas-on" else FILE_WATCH
    assert world.client.get("/ui/watchlist").json()["watchlist"] == expected


# ---------------------------------------------------------------------------
# Every read the server offers without a sign-in names no account's stock
# ---------------------------------------------------------------------------

def _anonymous_get_paths() -> list[str]:
    """Every GET of the /ui router with no path parameter (the stream, an
    endless response, left out)."""
    return sorted({r.path for r in ui_data.router.routes
                   if isinstance(r, APIRoute) and "GET" in r.methods
                   and "{" not in r.path and not r.path.endswith("/stream")})


def test_no_anonymous_ui_read_names_an_account_s_stock(world):
    paths = _anonymous_get_paths()
    assert {"/ui/watchlist", "/ui/bootstrap", "/ui/tickers/managed"} <= set(paths)
    leaks = {}
    for path in paths:
        r = world.client.get(path, params={"q": "Q"})
        named = _named(r.text) | {w for w in ("origin", "cadence", "promoted_at") if w in r.text}
        if named:
            leaks[path] = sorted(named)
    assert leaks == {}


# ---------------------------------------------------------------------------
# The screens that read the managed list turn a 401 into an empty list
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("screen, line", [
    ("logs.jsx", "setTickers(d.tickers || [])"),
    ("analytics.jsx", "setManagedTickers((mt?.tickers || []))"),
])
def test_the_operator_screens_show_an_empty_list_on_a_refused_read(screen, line):
    """A 401's body is `{"detail": ...}`: both screens read `tickers` with an
    empty list as the default, so an anonymous visit shows an empty list and
    no error page. The fetch wrapper (index.html) drops a session only on a
    401 to a request that carried one."""
    src = (REPO / "src" / "frontend" / "prototypes" / screen).read_text(encoding="utf-8")
    assert "fetch('/ui/tickers/managed')" in src
    assert line in src
