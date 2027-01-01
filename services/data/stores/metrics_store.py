"""
services/data/stores/metrics_store.py
=====================================
data/metrics.db: one row a day for each source, measure and set of labels
(DATA-2). The nightly bridge (core/ops/metrics_bridge.py) writes it;
`scripts/ops/metrics.py` and the 06:30 check read it. No reader of a live
decision does.

metrics : day, source, name, labels (JSON), count, sum, steps
days    : source, day, read, understood, closed. A closed day is never
          counted again. Closed alone does not make raw rows safe to remove:
          only a day that is closed, known (`not_known` gives nothing) and
          fully understood (`understood` = `read`), and never a ledger or
          result file, which is a record.
runs    : source, ran_on, error: how the last night went.

`steps` counts the values in bands 10% wide, of either sign, so a p95 over any
number of days can be worked out from them (a stored p95 cannot be added up).
"""
from __future__ import annotations

import json
import math
import sqlite3
import statistics
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from core.config import settings

IST = timezone(timedelta(hours=5, minutes=30))
WIDTH = 1.1                 # each band is 10% wider than the one below
UNDERSTOOD_MIN = 0.95       # under this share of rows understood: not known
USUAL_MIN_ROWS = 20         # "half of the usual" says nothing about a smaller source
USUAL_WEEKS = (1, 2, 3, 4)  # the same weekday of the last four weeks
USUAL_MIN_WEEKS = 3

_SCHEMA = """
CREATE TABLE IF NOT EXISTS metrics (
    day TEXT NOT NULL, source TEXT NOT NULL, name TEXT NOT NULL, labels TEXT NOT NULL,
    count INTEGER NOT NULL, sum REAL NOT NULL, steps TEXT NOT NULL,
    PRIMARY KEY (source, name, day, labels));
CREATE TABLE IF NOT EXISTS days (
    source TEXT NOT NULL, day TEXT NOT NULL, read INTEGER NOT NULL,
    understood INTEGER NOT NULL, closed INTEGER NOT NULL, kind TEXT NOT NULL,
    PRIMARY KEY (source, day));
CREATE TABLE IF NOT EXISTS runs (
    source TEXT PRIMARY KEY, ran_on TEXT NOT NULL, error TEXT);
"""


def db_path() -> Path:
    return Path(settings.METRICS_DB_PATH)


def ist_day(value) -> str:
    """The IST day of a field: a date as written, or a time (no zone = UTC)."""
    text = str(value)
    if len(text) == 10:
        return date.fromisoformat(text).isoformat()
    when = datetime.fromisoformat(text)
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(IST).date().isoformat()


def band(value: float) -> str:
    """The step a value is counted in: "0", or a sign and the band's number."""
    if not value:
        return "0"
    return ("+" if value > 0 else "-") + str(math.floor(math.log(abs(value), WIDTH)))


def _middle(key: str) -> float:
    if key == "0":
        return 0.0
    size = WIDTH ** (int(key[1:]) + 0.5)
    return size if key[0] == "+" else -size


def quantile(steps: dict[str, int], q: float) -> float | None:
    """The middle of the band that holds the q-th value; None with no values."""
    total = sum(steps.values())
    if not total:
        return None
    rank, seen = max(1, math.ceil(q * total)), 0
    for key in sorted(steps, key=_middle):
        seen += steps[key]
        if seen >= rank:
            return _middle(key)
    return None


def _open() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10.0)
    conn.executescript(_SCHEMA)
    return conn


def _read(sql: str, args: tuple = ()) -> list[tuple]:
    """Rows of a read; [] when there is no metrics.db yet."""
    if not db_path().exists():
        return []
    with closing(_open()) as conn:
        return conn.execute(sql, args).fetchall()


def write_day(source: str, day: str, *, kind: str, groups: dict, read: int,
              understood: int, closed: bool) -> None:
    """Replace one source's day, in one transaction. `groups` is
    {(name, labels JSON): [count, sum, {band: count}]}."""
    rows = [(day, source, name, labels, count, total,
             json.dumps(steps, sort_keys=True) if steps else "")
            for (name, labels), (count, total, steps) in sorted(groups.items())]
    with closing(_open()) as conn, conn:
        conn.execute("DELETE FROM metrics WHERE source = ? AND day = ?", (source, day))
        conn.executemany("INSERT INTO metrics (day, source, name, labels, count, sum, steps) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        conn.execute("INSERT OR REPLACE INTO days (source, day, read, understood, closed, kind) "
                     "VALUES (?, ?, ?, ?, ?, ?)",
                     (source, day, read, understood, int(closed), kind))


def note_run(source: str, ran_on: str, error: str | None) -> None:
    with closing(_open()) as conn, conn:
        conn.execute("INSERT OR REPLACE INTO runs (source, ran_on, error) VALUES (?, ?, ?)",
                     (source, ran_on, error))


def runs() -> dict[str, dict]:
    return {s: {"ran_on": r, "error": e}
            for s, r, e in _read("SELECT source, ran_on, error FROM runs")}


def days_of(source: str) -> dict[str, dict]:
    return {d: {"read": r, "understood": u, "closed": bool(c), "kind": k} for d, r, u, c, k in
            _read("SELECT day, read, understood, closed, kind FROM days WHERE source = ?", (source,))}


def sources() -> dict[str, list[str]]:
    """Every source counted so far and the measures it has."""
    found: dict[str, list[str]] = {}
    for source, name in _read("SELECT DISTINCT source, name FROM metrics ORDER BY 1, 2"):
        found.setdefault(source, []).append(name)
    return found


def not_known(days: dict[str, dict], day: str) -> str | None:
    """Why a day's numbers cannot be trusted, or None. They are then "not
    known", never zero."""
    held = days.get(day)
    if held is None:
        return "not counted"
    read, understood = held["read"], held["understood"]
    if read and understood < UNDERSTOOD_MIN * read:
        return f"{understood} of {read} rows understood"
    if held["kind"] == "result":        # its rows keep arriving: there is no usual
        return None if read else "no results yet"
    from core.intelligence.rl.nse_calendar import is_trading_day
    when = date.fromisoformat(day)
    if when.weekday() < 5 and not is_trading_day(when):
        return None                     # an NSE holiday: few rows, or none, are its usual
    before = [(date.fromisoformat(day) - timedelta(weeks=w)).isoformat() for w in USUAL_WEEKS]
    seen = [days[d]["read"] for d in before if d in days]
    usual = statistics.median(seen) if len(seen) >= USUAL_MIN_WEEKS else None
    if usual is not None and usual >= USUAL_MIN_ROWS and read < usual / 2:
        return f"{read} rows, usually {usual:.0f}"
    if not read and usual != 0:
        return "no rows"
    return None


def _merge(into: dict, count: int, total: float, steps: str) -> None:
    into["count"] += count
    into["sum"] += total
    for key, n in json.loads(steps or "{}").items():
        into["steps"][key] = into["steps"].get(key, 0) + n


def _figures(held: dict) -> dict:
    return {"count": held["count"], "sum": round(held["sum"], 6),
            "p50": quantile(held["steps"], 0.5), "p95": quantile(held["steps"], 0.95)}


def query(name: str, days: int, *, today: date | None = None, by: str | None = None,
          where: dict[str, str] | None = None) -> dict:
    """The last `days` days before today of one measure: "source" (its rows) or
    "source.measure". `where` keeps the rows with those label values; `by`
    splits the total by one label. A day that is not known has count None and
    says why, and is left out of the total."""
    source, _, measure = name.partition(".")
    today = today or datetime.now(IST).date()
    wanted = [(today - timedelta(days=n)).isoformat() for n in range(days, 0, -1)]
    held = days_of(source)
    per_day: dict[str, dict] = {d: {"count": 0, "sum": 0.0, "steps": {}} for d in wanted}
    split: dict[str, dict] = {}
    flags = {d: not_known(held, d) for d in wanted}
    for day, labels, count, total, steps in _read(
            "SELECT day, labels, count, sum, steps FROM metrics "
            "WHERE source = ? AND name = ? AND day >= ? AND day < ?",
            (source, measure or "rows", wanted[0], today.isoformat())):
        label = json.loads(labels)
        if any(label.get(k) != v for k, v in (where or {}).items()):
            continue
        _merge(per_day[day], count, total, steps)
        if by and not flags[day]:
            part = split.setdefault(label.get(by, ""), {"count": 0, "sum": 0.0, "steps": {}})
            _merge(part, count, total, steps)
    total = {"count": 0, "sum": 0.0, "steps": {}}
    out = []
    for day in wanted:
        is_open = day in held and not held[day]["closed"]
        unread = held[day]["read"] - held[day]["understood"] if day in held else 0
        if flags[day]:
            out.append({"day": day, "count": None, "sum": None, "p50": None, "p95": None,
                        "open": is_open, "unread": unread, "not_known": flags[day]})
            continue
        mine = per_day[day]
        total["count"] += mine["count"]
        total["sum"] += mine["sum"]
        for key, n in mine["steps"].items():
            total["steps"][key] = total["steps"].get(key, 0) + n
        out.append({"day": day, **_figures(mine), "open": is_open, "unread": unread, "not_known": None})
    return {"source": source, "name": measure or "rows", "days": out,
            "known_days": sum(1 for d in out if not d["not_known"]),
            "total": _figures(total),
            "by": {k: _figures(v) for k, v in sorted(split.items())}}
