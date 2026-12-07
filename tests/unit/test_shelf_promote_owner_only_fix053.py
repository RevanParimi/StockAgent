"""FIX-053: only the owner (or the machine key) may promote a shared shelf idea.

The shelf is one list for every account. Promoting an idea sets its status to
`promoted`, and idle-cash buying reads active ideas only
(`core/portfolio/pipeline.py`), so a member who promoted the top idea would
change what the owner's next 16:30 review can buy. Example: the shelf's top
idea is MUTECO; a member calls `POST /discovery/shelf/MUTECO/promote`; before
this fix the owner's idle cash could no longer go to MUTECO.

The invariant, through the real application (every router and middleware,
real sessions, the real shelf, portfolio and managed-list files in this test's
own folder): a member's or an anonymous caller's promote is refused and
changes no byte of the shelf, of any account's portfolio or of the managed
list; the owner's and the machine key's promote work as before; and every
write route under /discovery is owner-or-machine (`require_owner`).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.openapi.utils import get_openapi
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

import core.discovery.shelf as shelf_mod
import core.portfolio.promotion as promotion
import services.api.log_buffer as lb
from backend.shared.schemas.discovery import DeepDiveResult, SectorReading
from core.config import settings
from services.api.auth import require_owner
from services.api.routes import discovery_api
from services.api.server import app
from services.data.stores import user_store

KEY = "machine-key-for-fix053-tests"
ON = "2026-11-28"


def _dive(symbol: str, conviction: float) -> DeepDiveResult:
    """A dive whose analysis named "pharma", so the idea may be promoted."""
    return DeepDiveResult(symbol=symbol, sector="pharma", graph="generic",
                          conviction=conviction, verdict="BUY", model_verdict="BUY", thesis="t",
                          entry_low=97.0, entry_high=102.0, invalidation_level=88.0,
                          close=100.0, composite=0.8, dive_date=ON,
                          sector_reading=SectorReading(answer="pharma", named_on=ON))


@pytest.fixture()
def world(tmp_path, monkeypatch):
    """An owner and a member with live sessions and a watchlist each, a shelf
    with two active ideas (MUTECO on top), a managed list, login required (as
    in production) and the machine key set."""
    monkeypatch.setenv("ATLAS_ENABLED", "false")
    monkeypatch.setenv("SCHEDULER_KEY", KEY)
    monkeypatch.setattr(user_store, "_DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(user_store, "_conn_holder", {"conn": None})
    monkeypatch.setattr(lb, "_MANAGED_TICKERS_PATH", tmp_path / "data" / "managed_tickers.json")
    monkeypatch.setattr(promotion, "resolve_company_name", lambda sym: f"{sym} Ltd")
    for name, value in {
        "AUTH_REQUIRED": True, "PORTFOLIO_DATA_DIR": str(tmp_path / "portfolio"),
        "DISCOVERY_DATA_DIR": str(tmp_path / "disc"), "DISCOVERY_SHELF_SIZE": 10,
        "DISCOVERY_STALE_DAYS": 60, "DISCOVERY_MIN_CONVICTION": 0.55,
        "PORTFOLIO_MAX_MANAGED_TICKERS": 40,
    }.items():
        monkeypatch.setattr(settings, name, value)

    owner = user_store.create_user("o@example.invalid", "pw-for-tests-1", "O", role="owner",
                                   user_id=settings.PORTFOLIO_DEFAULT_USER_ID)
    member = user_store.create_user("m@example.invalid", "pw-for-tests-1", "M")
    for user_id in (owner["user_id"], member["user_id"]):
        path = tmp_path / "portfolio" / user_id / "portfolio.json"
        path.parent.mkdir(parents=True)
        path.write_bytes(json.dumps({"user_id": user_id, "watchlist": [
            {"symbol": "TCS", "added": "2026-10-01"}]}).encode("utf-8"))
    lb._MANAGED_TICKERS_PATH.parent.mkdir(parents=True)
    lb._MANAGED_TICKERS_PATH.write_bytes(json.dumps([
        {"sym": "TCS", "name": "TCS Ltd", "sector": "it_sector", "enabled": True,
         "origin": "watchlist", "cadence": "weekly"}], indent=2).encode("utf-8"))
    shelf_mod.ShelfStore().apply_deep_dives([_dive("MUTECO", 0.82), _dive("AUROPHARMA", 0.70)],
                                            on=date(2026, 11, 28))
    assert _statuses() == {"MUTECO": "active", "AUROPHARMA": "active"}, "precondition"

    headers = {"owner": {"Authorization": f"Bearer {user_store.create_session(owner['user_id'], True)}"},
               "member": {"Authorization": f"Bearer {user_store.create_session(member['user_id'], True)}"},
               "machine": {"X-Scheduler-Key": KEY},
               "anonymous": {}}
    yield {"client": TestClient(app), "headers": headers, "tmp": tmp_path,
           "owner": owner["user_id"], "member": member["user_id"]}
    if user_store._conn_holder.get("conn") is not None:
        user_store._conn_holder["conn"].close()


def _statuses() -> dict[str, str]:
    return {i.symbol: i.status for i in shelf_mod.ShelfStore().load().ideas}


def _watchlist(tmp: Path, user_id: str) -> list[str]:
    doc = json.loads((tmp / "portfolio" / user_id / "portfolio.json").read_text(encoding="utf-8"))
    return [w["symbol"] for w in doc.get("watchlist", [])]


def _managed() -> dict[str, dict]:
    return {t["sym"]: t for t in json.loads(lb._MANAGED_TICKERS_PATH.read_text(encoding="utf-8"))}


def _files(tmp: Path) -> dict[str, bytes]:
    """Every byte of the shelf, the portfolios and the managed list (the user
    database is left out: resolving a session may write to it)."""
    return {str(p.relative_to(tmp)): p.read_bytes()
            for folder in ("disc", "portfolio", "data") for p in sorted((tmp / folder).rglob("*"))
            if p.is_file() and not p.name.endswith(".lock")}


@pytest.mark.parametrize("who,code", [("member", 403), ("anonymous", 401)])
@pytest.mark.parametrize("symbol", ["MUTECO", "muteco", "AUROPHARMA", "NOPE"])
def test_a_member_or_anonymous_caller_cannot_promote_a_shared_idea(world, who, code, symbol):
    before = _files(world["tmp"])
    r = world["client"].post(f"/discovery/shelf/{symbol}/promote", headers=world["headers"][who])
    assert r.status_code == code, r.text
    # The refusal comes before the shelf is read: no hint whether the stock is on it.
    assert "shelf" not in r.text.lower()
    assert _statuses() == {"MUTECO": "active", "AUROPHARMA": "active"}
    assert _watchlist(world["tmp"], world["member"]) == ["TCS"]
    assert _watchlist(world["tmp"], world["owner"]) == ["TCS"]
    assert set(_managed()) == {"TCS"}
    assert _files(world["tmp"]) == before


def test_the_owner_promotes_as_before(world):
    r = world["client"].post("/discovery/shelf/muteco/promote", headers=world["headers"]["owner"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "promoted" and body["symbol"] == "MUTECO"
    assert _statuses() == {"MUTECO": "promoted", "AUROPHARMA": "active"}
    assert _watchlist(world["tmp"], world["owner"]) == ["TCS", "MUTECO"]
    assert _watchlist(world["tmp"], world["member"]) == ["TCS"]
    assert _managed()["MUTECO"]["origin"] == "watchlist"


def test_the_machine_key_promotes_onto_the_owners_watchlist(world):
    r = world["client"].post("/discovery/shelf/MUTECO/promote", headers=world["headers"]["machine"])
    assert r.status_code == 200, r.text
    assert _statuses()["MUTECO"] == "promoted"
    assert _watchlist(world["tmp"], world["owner"]) == ["TCS", "MUTECO"]
    assert _watchlist(world["tmp"], world["member"]) == ["TCS"]


def test_the_owner_still_gets_404_for_a_stock_not_on_the_shelf(world):
    before = _files(world["tmp"])
    r = world["client"].post("/discovery/shelf/NOPE/promote", headers=world["headers"]["owner"])
    assert r.status_code == 404
    assert _files(world["tmp"]) == before


def test_a_member_still_reads_the_shelf(world):
    r = world["client"].get("/discovery/shelf", headers=world["headers"]["member"])
    assert r.status_code == 200
    assert {i["symbol"] for i in r.json()["ideas"]} == {"MUTECO", "AUROPHARMA"}


def test_every_write_route_under_discovery_is_owner_or_machine():
    """Step 2 of the card, kept: a write route added under /discovery later
    fails here unless it takes `require_owner` too. The routes are read from
    the discovery router, and the app's published schema must list no other
    /discovery write (another router cannot add one unseen)."""
    writes = {}
    for route in discovery_api.router.routes:
        assert isinstance(route, APIRoute), route
        for method in set(route.methods) - {"GET", "HEAD", "OPTIONS"}:
            writes[(route.path, method)] = {d.call for d in route.dependant.dependencies}
    assert set(writes) >= {("/discovery/run", "POST"),
                           ("/discovery/shelf/{symbol}/promote", "POST"),
                           ("/discovery/shelf/{symbol}", "DELETE")}
    assert [key for key, calls in writes.items() if require_owner not in calls] == []

    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    published = {(path, method.upper()) for path, item in schema["paths"].items()
                 if path.startswith("/discovery")
                 for method in item if method in {"post", "put", "patch", "delete"}}
    assert published == set(writes)
