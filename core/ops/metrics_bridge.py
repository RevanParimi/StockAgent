"""
core/ops/metrics_bridge.py
==========================
The bridge (DATA-2): every morning each store's day that closed becomes rows in
data/metrics.db, so a question about any day is answered later without the raw
rows. The 06:30 watchdog job runs it before its checks.

- A day is an IST day. Today is never counted.
- A closed day is never counted again, so a run twice changes nothing.
- A `result` day stays open 450 days after its question, longer than any
  grading horizon, and is counted again each night; a `ledger` day stays open
  7, for a review run again for a past day.
- A row with no readable date counts, as not understood, against every day it
  may belong to: with no readable row after it in its file, every later day.
  A result file is in grading order, not in date order, so there the day
  charged can be the wrong one (a figure only: such files are never removed).
- A day with under 95% of its rows understood stays open and is said.
- A source that fails is named by the check and counted the next night; the
  others go on.
- The first run counts every day the raw rows still reach.

Nothing here deletes or changes a raw row, and no reader of a live decision
reads what it writes. Closed is not yet safe to remove: see metrics_store.
"""
from __future__ import annotations

import json
import logging
import math
from datetime import date, datetime, timedelta, timezone
from itertools import chain

from core.config import settings
from services.data.stores import metrics_store
from services.data.stores.console_archive import logs_dir
from services.data.stores.metrics_cards import CARDS, NEXT_FILE, Card, Missing

__all__ = ["run_bridge", "logs_dir"]

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
# A day of these kinds is counted again each night until it is this old: a result
# may arrive that long after its question, an advice review may be run again.
# An IPO is graded up to 252 sessions after its listing, about 380 days after
# the verdict.
OPEN_DAYS = {"result": 450, "ledger": 7}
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
                number = float(value)
                if not math.isfinite(number):   # NaN has no band, and no sum with it is one
                    return None
                values[name] = number
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError, IndexError):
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


def _count(card: Card, since: date | None, today: date, wanted) -> tuple[dict, list, bool]:
    """The rows of the days `wanted` as {day: its counts}; the runs of rows that
    have no day as (how many, first day, last day) they may belong to; and
    whether any row had a day.

    A run with no day may belong to the latest day read before it in its file,
    to each day up to the next row that has one and, with no such row, to each
    day up to yesterday. Rows before a file's first dated row go with that row.
    A first day of None is a file with no dated row: every day."""
    days: dict[str, dict] = {}
    doubts: list[tuple[int, str | None, str]] = []
    yesterday = (today - timedelta(days=1)).isoformat()
    latest, undated, dated = None, 0, False
    for row in chain(card.rows(since), (NEXT_FILE,)):
        if row is NEXT_FILE:
            if undated:
                doubts.append((undated, latest and min(latest, yesterday), yesterday))
            latest, undated = None, 0
            continue
        day = None
        if row is not None:
            try:
                day = _day(row[card.when])
            except (KeyError, TypeError, ValueError, OverflowError):
                pass
        if day is None:
            undated += 1
            continue
        dated = True
        if undated:
            first = day if latest is None else min(latest, yesterday)
            doubts.append((undated, first, max(first, day)))
            undated = 0
        latest = day if latest is None else max(latest, day)
        if not wanted(day):
            continue
        held = days.setdefault(day, _new_day())
        held["read"] += 1
        fits = _understand(card, row)
        if fits is None:
            continue
        held["understood"] += 1
        labels, values = fits
        _add(held["groups"], "rows", labels, None)
        for name, value in values.items():
            _add(held["groups"], name, labels, value)
    return days, doubts, dated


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
        counted, doubts, dated = _count(card, since, today, wanted)
    except Missing:
        if held:
            raise
        return 0                    # never written yet: nothing to count
    if doubts and not dated and not held:
        raise ValueError(f"no row of {sum(n for n, _, _ in doubts)} has a day the card can read")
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
        read = mine["read"] + sum(n for n, start, end in doubts
                                  if (start is None or start <= key) and key <= end)
        understood_well = mine["understood"] >= metrics_store.UNDERSTOOD_MIN * read
        still_arriving = (today - date.fromisoformat(key)).days < open_days
        metrics_store.write_day(card.source, key, kind=card.kind, groups=mine["groups"],
                                read=read, understood=mine["understood"],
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
        try:
            metrics_store.note_run(card.source, today.isoformat(), error)
        except Exception as exc:      # the check names the source: its run stays old
            if card.source not in failed:
                failed.append(card.source)
            logger.warning("[metrics] %s: how its count went was not recorded: %s: %s",
                           card.source, type(exc).__name__, exc)
    logger.info("[metrics] counted %d source-days; failed: %s", written, ", ".join(failed) or "none")
    return {"days": written, "failed": failed}
