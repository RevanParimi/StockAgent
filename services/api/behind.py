"""
services/api/behind.py
======================
FIX-101: work that a page starts and never waits for.

A screen answers from what is stored; what is missing or old is fetched here, in
a thread, and the next open reads it. One piece of work per `key` is under way
at a time, so ten opens ask a provider once. A piece that raises is logged and
dropped: the next open starts it again.
"""
from __future__ import annotations

import logging
import threading
from concurrent.futures import Future, ThreadPoolExecutor, wait
from typing import Callable

logger = logging.getLogger(__name__)

# True runs the work at once, in the caller: the tests' setting (tests/conftest.py), so a
# test reads what one open brought in without waiting for a thread.
INLINE = False

_pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="behind")
_lock = threading.Lock()
_running: dict[str, Future] = {}


def _safe(key: str, work: Callable[[], object]) -> None:
    try:
        work()
    except Exception as exc:
        logger.warning("[behind] %s failed: %s", key.split(":", 1)[0], type(exc).__name__)


def run(key: str, work: Callable[[], object]) -> None:
    """Start `work` unless the same `key` is already under way."""
    if INLINE:
        _safe(key, work)
        return
    with _lock:
        for done in [k for k, f in _running.items() if f.done()]:
            del _running[done]
        if key not in _running:
            _running[key] = _pool.submit(_safe, key, work)


def busy(key: str) -> bool:
    with _lock:
        running = _running.get(key)
    return running is not None and not running.done()


def wait_idle(timeout: float) -> bool:
    """True once nothing is under way; False when `timeout` seconds passed first."""
    with _lock:
        pending = list(_running.values())
    return not wait(pending, timeout=timeout).not_done
