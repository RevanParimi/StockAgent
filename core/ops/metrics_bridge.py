"""
core/ops/metrics_bridge.py
==========================
The bridge (DATA-2): every morning each store's day that closed becomes rows in
data/metrics.db, so a question about any day is answered later without the raw
rows. The 06:30 watchdog job runs it before its checks.

- A day is an IST day. Today is never counted.
- A closed day is never counted again, so a run twice changes nothing.
- A `result` day stays open 140 days after its question and is counted again
  each night; a `ledger` day stays open 7, for a review run again for a past
  day.
- A day with under 95% of its rows understood stays open and is said.
- A source that fails is named by the check and counted the next night; the
  others go on.
- The first run counts every day the raw rows still reach.

Nothing here deletes or changes a raw row, and no reader of a live decision
reads what it writes.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone

from core.config import settings
from services.data.stores import metrics_store
from services.data.stores.console_archive import logs_dir
from services.data.stores.metrics_cards import CARDS, Card, Missing

__all__ = ["run_bridge", "logs_dir"]

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
# A day of these kinds is counted again each night until it is this old: a result
# may arrive that long after its question, an advice review may be run again.
OPEN_DAYS = {"result": 140, "ledger": 7}
LABEL_MAX = 60


def _day(value) -> str:
    """The IST day of a field: a date as written, or a time (no zone = UTC)."""
    text = str(value)
    if len(text) == 10:
        return date.fromisoformat(text).isoformat()
    when = datetime.fromisoformat(text)
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(IST).date().isoformat()


def _field(row: dict, how):
    """A card's field of a row. A key that is not there raises: the card no
    longer fits the store. A value of None is "not given"."""
    if callable(how):
        return how(row)
    value = row
    for key in how.split("."):
        if value is None:
            return None
        value = value[key]
    return value


def _label(value) -> str:
    if isinstance(value, bool):
        value = int(value)
    return str(value)[:LABEL_MAX]


def _understand(card: Card, row: dict):
    """(labels JSON, {measure: number}) of a row, or None when it does not fit."""
    try:
        labels = {}
        for name, how in card.labels.items():
            value = _field(row, how)
            if value is not None:
                labels[name] = _label(value)
        values = {}
        for name, how in card.values.items():
            value = _field(row, how)
            if value is not None:
                values[name] = float(value)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return None
    return json.dumps(labels, sort_keys=True), values


def _new_day() -> dict:
    return {"read": 0, "understood": 0, "groups": {}}


def _add(groups: dict, name: str, labels: str, value: float | None) -> None:
    held = groups.setdefault((name, labels), [0, 0.0, {}])
    held[0] += 1
    if value is not None:
        held[1] += value
        step = metrics_store.band(value)
        held[2][step] = held[2].get(step, 0) + 1


def _count(card: Card, since: date | None, wanted) -> tuple[dict, int]:
    """{day: its counts} of the days `wanted`, and how many rows had no day.
    A row with no day of its own belongs with the row before it."""
    days: dict[str, dict] = {}
    last, before_any = None, 0
    for row in card.rows(since):
        day = None
        if row is not None:
            try:
                day = _day(row[card.when])
            except (KeyError, TypeError, ValueError):
                row = None
        if day is None:
            day = last
            if day is None:
                before_any += 1
                continue
        else:
            last = day
        if not wanted(day):
            continue
        held = days.setdefault(day, _new_day())
        if before_any:
            held["read"] += before_any
            before_any = 0
        held["read"] += 1
        fits = None if row is None else _understand(card, row)
        if fits is None:
            continue
        held["understood"] += 1
        labels, values = fits
        _add(held["groups"], "rows", labels, None)
        for name, value in values.items():
            _add(held["groups"], name, labels, value)
    return days, before_any


def _bridge_one(card: Card, today: date) -> int:
    """Count one source's days that are not closed. Returns how many were written."""
    held = metrics_store.days_of(card.source)
    open_days = OPEN_DAYS.get(card.kind, 0)
    since = None
    if held and not open_days:
        after = date.fromisoformat(max(held)) + timedelta(days=1)
        since = min([date.fromisoformat(d) for d, v in held.items() if not v["closed"]] + [after])

    def wanted(day: str) -> bool:
        return day < today.isoformat() and not held.get(day, {}).get("closed")

    try:
        counted, undated = _count(card, since, wanted)
    except Missing:
        if held:
            raise
        return 0                    # never written yet: nothing to count
    if undated and not counted and not held:
        raise ValueError(f"no row of {undated} has a day the card can read")
    first = min([*held, *counted], default=None)
    if first is None:
        return 0
    written = 0
    day = date.fromisoformat(first)
    while day < today:
        key = day.isoformat()
        day += timedelta(days=1)
        if not wanted(key):
            continue
        mine = counted.get(key) or _new_day()
        understood_well = mine["understood"] >= metrics_store.UNDERSTOOD_MIN * mine["read"]
        still_arriving = (today - date.fromisoformat(key)).days < open_days
        metrics_store.write_day(card.source, key, kind=card.kind, groups=mine["groups"],
                                read=mine["read"], understood=mine["understood"],
                                closed=understood_well and not still_arriving)
        written += 1
    return written


def run_bridge(now: datetime | None = None) -> dict:
    """Count every source's closed days. Returns {"days": written, "failed": [...]};
    a source that fails does not stop the others."""
    if not settings.METRICS_ENABLED:
        return {"days": 0, "failed": []}
    today = (now or datetime.now(IST)).astimezone(IST).date()
    written, failed = 0, []
    for card in CARDS:
        error = None
        try:
            written += _bridge_one(card, today)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"[:200]
            failed.append(card.source)
            logger.warning("[metrics] %s not counted, tried again tomorrow: %s", card.source, error)
        metrics_store.note_run(card.source, today.isoformat(), error)
    logger.info("[metrics] counted %d source-days; failed: %s", written, ", ".join(failed) or "none")
    return {"days": written, "failed": failed}
