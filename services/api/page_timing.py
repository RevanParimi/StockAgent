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
import logging
import threading
import time
from datetime import datetime, timezone

from core.config import settings
from services.data.stores import log_store

BATCH = 25                  # write once this many rows wait
MAX_WAIT_S = 60.0           # or this long after the first of them, on a timer
SKIPPED = ("/health", "/ready")

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_rows: list[dict] = []


def _route_of(scope: dict) -> str | None:
    path = getattr(scope.get("route"), "path", None)
    if not path or path in SKIPPED or path.startswith("/{"):     # the app's own files
        return None
    return path


def _take() -> list[dict]:
    global _rows
    with _lock:
        due, _rows = _rows, []
    return due


def _keep(scope: dict, status: int, started: float) -> tuple[list[dict], bool]:
    """Keep one request's row. Returns the batch to write now, if one is due,
    and whether this row is the first that waits."""
    global _rows
    route = _route_of(scope)
    if route is None or not settings.PAGE_TIMES_ENABLED:
        return [], False
    row = {"ts": datetime.now(timezone.utc).isoformat(), "route": route,
           "method": scope.get("method", ""), "status": status,
           "ms": round((time.monotonic() - started) * 1000, 1)}
    with _lock:
        _rows.append(row)
        if len(_rows) < BATCH:
            return [], len(_rows) == 1
        due, _rows = _rows, []
    return due, False


def _write_waiting(loop) -> None:
    """The timer: an idle worker's rows must arrive before their day is counted."""
    due = _take()
    if due:
        loop.run_in_executor(None, log_store.log_page_times, due)


def flush() -> int:
    """Write what waits (at shutdown, and in tests). Returns how many rows."""
    due = _take()
    if due:
        log_store.log_page_times(due)
    return len(due)


def reset() -> None:
    """Drop what waits (tests)."""
    _take()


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
            try:
                due, first = _keep(scope, status, started)
                loop = asyncio.get_running_loop()
                if first:
                    loop.call_later(MAX_WAIT_S, _write_waiting, loop)
                if due:
                    loop.run_in_executor(None, log_store.log_page_times, due)
            except Exception as exc:      # the record is never worth the request
                logger.warning("[page_timing] request not recorded: %s", type(exc).__name__)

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
