"""FIX-006: no route reaches another account's data for a caller it does not know.

`PortfolioStore`, `AuditOutcomeStore`, `PushStore` and the alert log all read
"no user" as the default user, who is the owner: right for a job, an open door
in a route. FIX-005 and FIX-056 closed the two routes that had left the user
out. This is the sweep over all of them, so that a route added later, or a
caller that drops `user_id=`, fails here.

The rule, from the card, through the real application (every router, real
sessions in a real users.db, real portfolio files, in the test's own folder):

- with sign-in required, a caller with no session, or a forged one, opens no
  account's store on any route, and every write is refused;
- a member's reads open the member's stores only, also when the query names
  the owner, and no answer holds one of the owner's stocks;
- a member's writes, the body and the query naming the owner, leave the
  owner's files byte for byte as they were.

Example: the owner holds QOWNHELD and watches QOWNWATCH; the member watches
QMEMWATCH. `GET /delivery/brief/latest?user_id=primary` with the member's
session opens the member's folder and answers 404 (no brief yet); if the route
called `PortfolioStore()`, it would open `primary` and send the owner's brief.
"""
from __future__ import annotations

import json
import types
from pathlib import Path

import pytest
import yfinance
from fastapi.testclient import TestClient

from backend.shared.schemas.portfolio import Holding, Portfolio, WatchlistItem
from core.audit.store import AuditOutcomeStore
from core.config import settings
from core.delivery import alerts
from core.delivery.channels import PushStore
from core.portfolio.cases import CaseStore
from core.portfolio.explain import ExplanationStore
from core.portfolio.store import PortfolioStore
from services.api.routes import portfolio_api
from services.api.server import app
from services.data.stores import atlas_store, user_store

OWNER = settings.PORTFOLIO_DEFAULT_USER_ID
KEY = "machine-key-for-fix006-tests"
PRIVATE = ("QOWNHELD", "QOWNWATCH", "QOWNBRIEF", "QOWNALERT")
OWNER_PUSH = "https://fcm.googleapis.com/fcm/send/owner-device"
MEMBER_PUSH = "https://fcm.googleapis.com/fcm/send/member-device"
FORGED = {"Authorization": "Bearer not-a-session"}
SIGN_IN = {("post", "/auth/login"), ("post", "/auth/signup")}


def _operations(*methods: str) -> list[tuple[str, str]]:
    """Every (method, path) the application serves, a path parameter filled in
    with a stock. The log stream never ends, so it is left out (owner only:
    test_log_routes_owner_only_fix007)."""
    found = []
    for path, ops in app.openapi()["paths"].items():
        filled = "/".join("MARUTI" if part.startswith("{") else part for part in path.split("/"))
        found += [(m, filled) for m in ops if m in methods and not path.endswith("/stream")]
    return sorted(found)


READS = _operations("get")
WRITES = _operations("post", "put", "patch", "delete")


@pytest.fixture(params=["atlas-on", "atlas-off"])
def world(request, tmp_path, monkeypatch):
    monkeypatch.setenv("SCHEDULER_KEY", KEY)
    monkeypatch.setattr(user_store, "_DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(user_store, "_conn_holder", {"conn": None})
    monkeypatch.setattr(PortfolioStore, "_sync_instrument", lambda self, *a, **k: None)
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True)
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "portfolios"))
    monkeypatch.setattr(atlas_store, "enabled", lambda: request.param == "atlas-on")
    monkeypatch.setattr(atlas_store, "record_feedback_event", lambda *a, **k: None)

    def no_market(*a, **k):
        raise ConnectionError("no market in this test")
    monkeypatch.setattr(yfinance, "Ticker", no_market)
    monkeypatch.setattr(yfinance, "download", no_market)
    monkeypatch.setattr(portfolio_api, "_marked_close", no_market)
    monkeypatch.setattr(portfolio_api, "close_on", no_market)

    owner = user_store.create_user("o-fix006@example.invalid", "pw-for-tests-1", "O",
                                   role="owner", user_id=OWNER)
    member = user_store.create_user("m-fix006@example.invalid", "pw-for-tests-1", "M")
    mine = PortfolioStore(user_id=OWNER)
    mine.save(Portfolio(
        user_id=OWNER, watchlist=[WatchlistItem(symbol="QOWNWATCH", added="2026-10-01")],
        holdings=[Holding(symbol="QOWNHELD", sector="Test", qty=1, avg_buy_price=100.0,
                          adj_avg_price=100.0, adj_qty=1, buy_date="2026-09-01")]))
    mine.save_brief({"date": "2026-12-22", "headline": "QOWNBRIEF"})
    PortfolioStore(user_id=member["user_id"]).save(Portfolio(
        user_id=member["user_id"],
        watchlist=[WatchlistItem(symbol="QMEMWATCH", added="2026-10-01")]))
    log = alerts._sent_log_path(None)
    log.parent.mkdir(parents=True, exist_ok=True)
    # The older records carry no user id: they are the owner's too.
    log.write_text("".join(json.dumps({"date": "2026-12-22", "kind": kind, "symbol": "QOWNALERT",
                                       **who}) + "\n"
                           for kind, who in (("a", {"user_id": OWNER}), ("b", {}))),
                   encoding="utf-8")
    PushStore().add({"endpoint": OWNER_PUSH}, user_id=OWNER)

    opened: list[str] = []
    for cls in (PortfolioStore, AuditOutcomeStore, CaseStore, ExplanationStore):
        def spy(self, *a, _real=cls.__init__, **k):
            _real(self, *a, **k)
            opened.append(self.user_id)
        monkeypatch.setattr(cls, "__init__", spy)
    for name in ("add", "remove", "list"):
        def push_spy(self, *a, _real=getattr(PushStore, name), **k):
            opened.append(k.get("user_id") or OWNER)
            return _real(self, *a, **k)
        monkeypatch.setattr(PushStore, name, push_spy)

    def session(user):
        return {"Authorization": f"Bearer {user_store.create_session(user['user_id'], True)}"}
    yield types.SimpleNamespace(
        client=TestClient(app, raise_server_exceptions=False), opened=opened,
        root=tmp_path / "portfolios", member=member["user_id"],
        as_owner=session(owner), as_member=session(member), atlas=request.param == "atlas-on")
    if user_store._conn_holder.get("conn") is not None:
        user_store._conn_holder["conn"].close()


def _call(world, method, path, headers):
    """One request that also names the owner; the accounts whose stores it opened."""
    world.opened.clear()
    answer = world.client.request(method, path, headers=headers,
                                  params={"user_id": OWNER, "q": "QO"})
    return answer, set(world.opened)


def _named(text: str) -> list[str]:
    return [s for s in PRIVATE if s in text]


@pytest.mark.parametrize("headers", [{}, FORGED], ids=["no-session", "forged"])
def test_a_caller_we_do_not_know_opens_no_account(world, headers):
    wrong = {}
    for method, path in READS + WRITES:
        answer, opened = _call(world, method, path, headers)
        refused = answer.status_code in (401, 403) or (method, path) in SIGN_IN
        if opened or _named(answer.text) or (method != "get" and not refused):
            wrong[method, path] = (answer.status_code, opened, _named(answer.text))
    assert wrong == {}


def test_a_member_s_reads_open_the_member_s_stores_only(world):
    wrong, own = {}, set()
    for method, path in READS:
        answer, opened = _call(world, method, path, world.as_member)
        if opened - {world.member} or _named(answer.text):
            wrong[path] = (answer.status_code, opened, _named(answer.text))
        if opened:
            own.add(path)
    assert wrong == {}
    # The spies see these reads, so an empty result above says something.
    assert {"/portfolio", "/portfolio/cases", "/portfolio/transactions", "/audit/summary",
            "/delivery/brief/latest", "/delivery/weekly/latest", "/events/MARUTI",
            "/ui/search", "/ui/learnings"} <= own
    assert ("/ui/watchlist" in own) == world.atlas


def test_the_owner_s_reads_do_name_the_owner_s_stocks(world):
    """The control: the same requests with the owner's session find the data."""
    for path, stocks in (("/portfolio", ["QOWNHELD", "QOWNWATCH"]),
                         ("/delivery/brief/latest", ["QOWNBRIEF"]),
                         ("/delivery/alerts", ["QOWNALERT"]),
                         ("/ui/watchlist", ["QOWNWATCH"] if world.atlas else [])):
        answer, opened = _call(world, "get", path, world.as_owner)
        assert (answer.status_code, _named(answer.text)) == (200, stocks), path
        assert opened <= {OWNER}


def _files(folder: Path) -> dict[str, bytes]:
    return {str(p.relative_to(folder)): p.read_bytes()
            for p in folder.rglob("*") if p.is_file() and p.suffix != ".lock"}


def test_a_member_s_writes_leave_the_owner_s_files_alone(world):
    before = _files(world.root / OWNER)
    assert "portfolio.json" in before
    as_owner = {"user_id": OWNER}

    def send(method, path, **kw):
        params = {**as_owner, **kw.pop("params", {})}
        return world.client.request(method, path, headers=world.as_member, params=params, **kw)
    assert send("post", "/portfolio/watchlist",
                json={"symbol": "MARUTI", "sector": "automobile", **as_owner}).status_code == 200
    assert send("delete", "/portfolio/holdings/QOWNHELD").status_code == 404
    assert send("delete", "/portfolio/watchlist/QOWNWATCH").status_code == 404
    assert send("post", "/portfolio/holdings", json={
        "symbol": "MARUTI", "sector": "automobile", "qty": 1, "price": 100.0,
        "buy_date": "2026-12-01", **as_owner}).status_code == 200
    assert send("post", "/portfolio/import-csv", content=(
        "symbol,sector,qty,avg_buy_price,buy_date\n"
        "TCS,it_sector,1,100,2026-12-01\n")).json() == {"imported": 1, "errors": []}
    if world.atlas:
        assert send("put", "/ui/watchlist", json={"remove": ["QMEMWATCH", "QOWNWATCH"],
                                                  **as_owner}).json()["watchlist"] == ["MARUTI"]
    else:
        assert send("put", "/ui/watchlist", json={"add": ["MARUTI"]}).status_code == 403
    assert send("post", "/delivery/push/subscribe",
                json={"endpoint": MEMBER_PUSH, **as_owner}).status_code == 200
    assert send("delete", "/delivery/push/subscribe",
                params={"endpoint": OWNER_PUSH}).json() == {"removed": False}

    assert _files(world.root / OWNER) == before
    saved = PortfolioStore(user_id=world.member).load()
    assert {h.symbol for h in saved.holdings} == {"MARUTI", "TCS"}
    assert "MARUTI" in {w.symbol for w in saved.watchlist}
    assert [s["endpoint"] for s in PushStore().list(user_id=OWNER)] == [OWNER_PUSH]
    assert [s["endpoint"] for s in PushStore().list(user_id=world.member)] == [MEMBER_PUSH]
