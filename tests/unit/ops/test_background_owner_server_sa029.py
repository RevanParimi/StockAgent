"""SA-029, the real application's start and stop (services/api/server.py):

- a worker that did not get the lock serves, watches, and starts no scheduler;
- the worker that got it runs a real scheduler and says so in its record; a
  stop closes the record and the scheduler.

The process test beside this one kills a worker; here the duties are the app's.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.ops import readiness
from services.api import server

RECORD = Path("data") / "ops" / "background_owner.json"


@pytest.fixture(autouse=True)
def _fresh_worker(monkeypatch):
    monkeypatch.setattr(server, "_background", None)
    monkeypatch.setattr(server, "_scheduler_instance", None)
    monkeypatch.setattr(server, "_readiness", readiness.Readiness(
        stopping=server._is_stopping, needs_volume=lambda: False))
    Path("data").mkdir(exist_ok=True)


def test_a_worker_without_the_lock_serves_and_starts_nothing(api_worker_app):
    with TestClient(api_worker_app) as client:
        answer = client.get("/ready")
        assert (answer.status_code, answer.json()["status"]) == (200, "ready")
        assert server._background.is_owner is False
        assert server._scheduler_instance is None
    assert server._background.stopping and not RECORD.exists()


def test_the_worker_with_the_lock_runs_the_scheduler_until_the_app_stops(monkeypatch):
    for name in ("_ensure_calendar_file", "_self_heal_rl"):
        monkeypatch.setattr(server, name, lambda: None)
    monkeypatch.setattr(server, "_acquire_singleton_lock", lambda: True)
    monkeypatch.setattr(settings, "SCHEDULER_ENABLED", True)
    with TestClient(server.app) as client:
        record = json.loads(RECORD.read_text(encoding="utf-8"))
        assert (record["scheduler"], record["stopped_at"]) == ("running", None)
        assert server._scheduler_instance.alive()
        assert client.get("/ready").json() == {"status": "ready", "background": "running"}
    assert json.loads(RECORD.read_text(encoding="utf-8"))["stopped_at"]
    assert not server._scheduler_instance.alive()
