"""DATA-2: how long each page's data took, by screen, from the app itself."""
from __future__ import annotations

import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.config import settings
from services.api import page_timing
from services.data.stores import log_store


def app() -> FastAPI:
    made = FastAPI()

    @made.get("/portfolio/holdings/{symbol}")
    def holding(symbol: str):
        return {"symbol": symbol}

    @made.get("/health")
    def health():
        return {}

    @made.get("/boom")
    def boom():
        raise RuntimeError("x")

    @made.get("/{full_path:path}")
    def spa(full_path: str):
        return {}

    made.add_middleware(page_timing.PageTiming)
    return made


def rows() -> list[tuple]:
    page_timing.flush()
    conn = sqlite3.connect(settings.TELEMETRY_DB_PATH)
    found = conn.execute("SELECT route, method, status, ms FROM page_times ORDER BY id").fetchall()
    conn.close()
    return found


def fresh(monkeypatch):
    monkeypatch.setattr(log_store, "_conn", None)
    page_timing.reset()


def test_the_route_is_kept_as_a_template_never_the_path(monkeypatch):
    fresh(monkeypatch)
    client = TestClient(app(), raise_server_exceptions=False)
    client.get("/portfolio/holdings/MARUTI?user=someone")
    client.get("/health")
    client.get("/some/screen")
    client.get("/boom")
    found = rows()
    assert [(r, m, s) for r, m, s, _ in found] == [
        ("/portfolio/holdings/{symbol}", "GET", 200), ("/boom", "GET", 500)]
    assert all(ms >= 0 for *_, ms in found) and "MARUTI" not in str(found)


def test_switched_off_nothing_is_kept(monkeypatch):
    fresh(monkeypatch)
    monkeypatch.setattr(settings, "PAGE_TIMES_ENABLED", False)
    TestClient(app()).get("/portfolio/holdings/MARUTI")
    assert page_timing.flush() == 0


def test_rows_are_written_in_batches_off_the_request(monkeypatch):
    fresh(monkeypatch)
    written = []
    monkeypatch.setattr(log_store, "log_page_times", lambda batch: written.append(len(batch)) or True)
    with TestClient(app()) as client:
        for _ in range(page_timing.BATCH + 1):
            client.get("/portfolio/holdings/A")
    page_timing.flush()
    assert sum(written) == page_timing.BATCH + 1 and len(written) <= 2


def test_the_real_app_has_the_recorder():
    from services.api.server import app as real
    assert any(m.cls is page_timing.PageTiming for m in real.user_middleware)
