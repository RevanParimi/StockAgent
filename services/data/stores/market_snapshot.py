"""
services/data/stores/market_snapshot.py
=======================================
FIX-101: one reading of the market for every user and both web workers.

`data/market/snapshot.json` holds the Today screen's prices, sector moves and
Nifty lines, each with the date of its own bar, and `read_at`, when they were
read. A page serves the file at once; `due` says when it is time to read the
market again, by the hour of the market: every 5 minutes while it trades, every
15 from the close to the evening's closes, else every 6 hours, and once after
each close. A failed read is asked again after a minute, and what it did not
bring keeps its earlier value and date.

The file is a copy of what the providers say: losing it costs one read.
"""
from __future__ import annotations

import contextlib
import json
import logging
from datetime import datetime
from pathlib import Path

from core.utils.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

PATH = Path("data") / "market" / "snapshot.json"

TRADING_S = 300             # PRE_OPEN and OPEN
EVENING_S = 900             # from the close until the day's closes have settled
QUIET_S = 6 * 3600          # night, early morning, holidays
RETRY_S = 60                # after a read, however it went
_SETTLED_HOUR_IST = 19, 30


def load() -> dict | None:
    """The stored snapshot, or None when there is none or it cannot be read."""
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def store(snapshot: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(PATH, snapshot)


def _time(snapshot: dict, field: str) -> datetime | None:
    from core.intelligence.rl.nse_calendar import IST
    try:
        stamp = datetime.fromisoformat(snapshot[field])
    except (KeyError, TypeError, ValueError):
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=IST)


def due(snapshot: dict | None) -> bool:
    """Whether the market should be read again now."""
    from core.intelligence.rl import nse_calendar
    if snapshot is None:
        return True
    now = nse_calendar.now_ist()
    tried = _time(snapshot, "tried_at")
    if tried is not None and 0 <= (now - tried).total_seconds() < RETRY_S:
        return False
    read = _time(snapshot, "read_at")
    if read is None:
        return True
    market = nse_calendar.market_session(now)
    age = (now - read).total_seconds()
    if market["state"] in ("PRE_OPEN", "OPEN"):
        return not 0 <= age < TRADING_S
    if read < nse_calendar.session_close_at(market["last_close_day"]):
        return True                                   # read before the last close
    evening = market["state"] == "CLOSED" and (now.hour, now.minute) < _SETTLED_HOUR_IST
    return not 0 <= age < (EVENING_S if evening else QUIET_S)


@contextlib.contextmanager
def only_reader():
    """True for the one process that reads the market now, False for another
    meanwhile. Where file locks are unavailable every caller is the one."""
    try:
        import fcntl
        PATH.parent.mkdir(parents=True, exist_ok=True)
        handle = open(PATH.with_suffix(".lock"), "a")
    except (ImportError, OSError):
        yield True
        return
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
        else:
            yield True
    finally:
        handle.close()
