"""
services/data/stores/guest_lane.py: where a guest book's reviews read and write.

FRESH-1: a stock only a guest book holds (core/portfolio/books.py) is reviewed
every day as the main book's are, but in stores of its own:

    <portfolio.guest_data_dir>/predictions/   forecasts, feedback, weights, lessons, dossier
    <portfolio.guest_data_dir>/scores.db      the score history
    <portfolio.guest_data_dir>/events/        the company events (the feed's guest pass)
    <portfolio.guest_data_dir>/verdict_shadow.jsonl   each analysis's own verdict beside its band

Inside the lane, a `PredictionStore` or `ScoreStore` opened with no folder
named opens the guest's, so every nested reader and writer of an analysis
follows without being told: the dossier section, the learned weights, the
score row, a re-forecast. A folder the caller names always wins. Outside the
lane nothing changes.

The lane is a context variable: it ends with the call that entered it,
`asyncio.to_thread` carries it to its worker, and another thread or task (the
main book's) is never in it. A plain `threading.Thread` or a
ThreadPoolExecutor does NOT carry it.

What stays shared in the lane: the market regime's state (read, never
written), market caches and telemetry. No user is named here.
"""
from __future__ import annotations

import functools
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from core.config import settings

_IN_LANE: ContextVar[bool] = ContextVar("guest_lane", default=False)


def active() -> bool:
    return _IN_LANE.get()


@contextmanager
def guest_lane():
    token = _IN_LANE.set(True)
    try:
        yield
    finally:
        _IN_LANE.reset(token)


def predictions_root() -> str:
    """The root of a PredictionStore opened with no folder named."""
    if active():
        return str(Path(settings.GUEST_DATA_DIR) / "predictions")
    return settings.PREDICTION_DATA_DIR


def scores_path() -> str:
    """The file of a ScoreStore opened with no path named."""
    if active():
        return str(Path(settings.GUEST_DATA_DIR) / "scores.db")
    return settings.SCORE_DB_PATH


def events_root() -> Path:
    """The guest feed's EventStore (core/events/feed.py run_guest_event_feed).
    Always named by its reader: an EventStore does not follow the lane."""
    return Path(settings.GUEST_DATA_DIR) / "events"


def verdict_log() -> Path:
    """The verdict-shadow log of the guest's analyses (verdict_shadow.py)."""
    return Path(settings.GUEST_DATA_DIR) / "verdict_shadow.jsonl"


def enters_lane(fn):
    """For a function with a keyword `guest`: run it in the lane when the flag
    is set, or when its caller is already in the lane, and tell it so. A
    nested call that says nothing can then never reach the main book's stores."""
    @functools.wraps(fn)
    def wrapper(*args, guest: bool = False, **kwargs):
        if guest or active():
            with guest_lane():
                return fn(*args, guest=True, **kwargs)
        return fn(*args, guest=False, **kwargs)
    return wrapper
