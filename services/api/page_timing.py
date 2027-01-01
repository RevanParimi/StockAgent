"""
services/api/page_timing.py
===========================
How long each request for a page's data took (DATA-2), from the app itself;
until now only Railway's log had it. A row holds the route as written in the
code ("/portfolio/holdings/{symbol}"), never the path, the query, an account or
a stock. The nightly bridge turns the rows into figures by screen.

The time is to the start of the answer: for a JSON route that is the server's
work, and a stream is not counted for as long as it stays open. Rows are kept
in memory and written to telemetry.db a batch at a time, off the request.
"""
from __future__ import annotations

import asyncio
import threading
import time
from datetime import datetime, timezone

from core.config import settings
from services.data.stores import log_store

BATCH = 25                  # write once this many rows wait
MAX_WAIT_S = 60.0           # or once the oldest has waited this long
MAX_HELD = 2000             # rows held while a write is slow; more are dropped
SKIPPED = ("/health", "/ready")

_lock = threading.Lock()
_rows: list[dict] = []
_since = 0.0


def _route_of(scope: dict) -> str | None:
    path = getattr(scope.get("route"), "path", None)
    if not path or path in SKIPPED or path.startswith("/{"):     # the app's own files
        return None
    return path


def _keep(scope: dict, status: int, started: float) -> list[dict]:
    """Keep one request's row; returns the batch to write now, if one is due."""
    global _rows, _since
    route = _route_of(scope)
    if route is None or not settings.PAGE_TIMES_ENABLED:
        return []
    now = time.monotonic()
    with _lock:
        if not _rows:
            _since = now
        if len(_rows) < MAX_HELD:
            _rows.append({"ts": datetime.now(timezone.utc).isoformat(), "route": route,
                          "method": scope.get("method", ""), "status": status,
                          "ms": round((now - started) * 1000, 1)})
        if len(_rows) < BATCH and now - _since < MAX_WAIT_S:
            return []
        due, _rows = _rows, []
    return due


def flush() -> int:
    """Write what waits (at shutdown, and in tests). Returns how many rows."""
    global _rows
    with _lock:
        due, _rows = _rows, []
    if due:
        log_store.log_page_times(due)
    return len(due)


def reset() -> None:
    """Drop what waits (tests)."""
    global _rows
    with _lock:
        _rows = []


class PageTiming:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.monotonic()
        answered = False

        def record(status: int) -> None:
            due = _keep(scope, status, started)
            if due:
                asyncio.get_running_loop().run_in_executor(None, log_store.log_page_times, due)

        async def timed(message) -> None:
            nonlocal answered
            if message["type"] == "http.response.start" and not answered:
                answered = True
                record(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, timed)
        except Exception:
            if not answered:            # the 500 is written outside this layer
                record(500)
            raise
