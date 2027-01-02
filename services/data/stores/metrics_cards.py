"""
services/data/stores/metrics_cards.py
=====================================
One short card for each store the nightly bridge counts (DATA-2). A card says
the store's kind, where its rows are, which field dates a row, which fields
become labels and which become figures. One engine reads them all
(core/ops/metrics_bridge.py).

Kinds: an `event` is counted the next night and closed. A `result` is counted
on the day of its question, which stays open 450 days. A `ledger` is counted,
never summed, and its day stays open 7. `text` is counted by pattern, the words stay. A `copy` or a
`state` store has no card of its own: its size each night is in `store_sizes`.

No card names a user or a stock, as a label or a figure.
"""
from __future__ import annotations

import gzip
import json
import re
import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from core.config import settings
from services.data.stores.console_archive import logs_dir
from services.data.stores.history import files_of, has_left

# The screen that waits on a route, for the pages a person opens.
SCREENS = (("/ui/bootstrap", "Today"), ("/portfolio/record", "Record"), ("/portfolio", "Portfolio"),
           ("/discovery", "Ideas"), ("/delivery", "Inbox"), ("/ui/rl", "Learning"),
           ("/analytics", "Analytics"), ("/history", "History"), ("/ui/agents", "Agents"),
           ("/ui/logs", "Logs"), ("/ui/chat", "Chat"), ("/auth", "Sign-in"))


def screen_of(row: dict) -> str:
    route = row["route"]
    return next((name for start, name in SCREENS
                 if route == start or route.startswith(start + "/")), "other")


def _caller(row: dict) -> str:
    """"unified_analyst:MARUTI" is counted as "unified_analyst": the rest names a stock."""
    return str(row["caller"]).split(":")[0]


def _job_seconds(row: dict) -> float | None:
    if not row["finished_at"]:
        return None
    took = datetime.fromisoformat(row["finished_at"]) - datetime.fromisoformat(row["started_at"])
    return took.total_seconds()


# Yielded after each file's rows: what is undated at a file's end is not ended
# by the next file's first row.
NEXT_FILE = object()


class Missing(Exception):
    """A source that had rows before is not there now."""


@dataclass(frozen=True)
class Card:
    source: str
    kind: str                                   # event | result | ledger | text
    rows: Callable[[date | None], Iterator]     # raw rows; None for one that cannot be read
    when: str                                   # the field that dates a row
    labels: dict = field(default_factory=dict)  # label -> field, dotted, or a function of the row
    values: dict = field(default_factory=dict)  # measure -> the same


def _table(table: str, column: str, *fields: str) -> Callable:
    """Rows of one telemetry.db table from the day before `since` on (`column`
    holds UTC times, and an IST day starts the evening before)."""
    def read(since: date | None) -> Iterator:
        path = Path(settings.TELEMETRY_DB_PATH)
        if not path.exists():
            raise Missing(f"{path.name} is not there")
        conn = sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            sql = f"SELECT {', '.join((column, *fields))} FROM {table}"
            args: tuple = ()
            if since is not None:
                # A row whose time cannot be read may belong to any day after the last
                # readable row before it. So reading starts at the last readable row
                # before the window, not at the window's own first one (B-429).
                ok = (f"(typeof({column}) = 'text' AND date({column}) IS NOT NULL AND {column} GLOB "
                      "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*')")
                start = (f"COALESCE((SELECT MAX(rowid) FROM {table} WHERE {ok} AND rowid < COALESCE("
                         f"(SELECT MIN(rowid) FROM {table} WHERE {ok} AND {column} >= ?), 9223372036854775807)), 0)")
                sql += f" WHERE ({ok} AND {column} >= ?) OR rowid = {start} OR (NOT {ok} AND rowid > {start})"
                args = ((since - timedelta(days=1)).isoformat(),) * 3
            for row in conn.execute(sql + " ORDER BY rowid", args):
                yield dict(row)
        finally:
            conn.close()
    return read


def _lines(paths: list[Path]) -> Iterator:
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as stream:
            for line in stream:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    row = None
                yield row if isinstance(row, dict) else None
        yield NEXT_FILE


def _run_log(name: str) -> Callable:
    """A run log's closed months on the volume, then the live file, read as the
    one file they were (DATA-3). In a new month the live file is not there
    until its next row; once every month has left the volume too, there is
    nothing new to read, which is no fault."""
    def read(since: date | None) -> Iterator:
        paths = files_of(logs_dir() / name)
        if not paths and not has_left(name):
            raise Missing(f"data/logs/{name} is not there")
        yield from (row for row in _lines(paths) if row is not NEXT_FILE)
        yield NEXT_FILE
    return read


def _accounts(name: str) -> Callable:
    """Every account's file of that name. The account is not read."""
    def read(since: date | None) -> Iterator:
        paths = sorted(Path(settings.PORTFOLIO_DATA_DIR).glob(f"*/{name}"))
        if not paths:
            raise Missing(f"no account has {name}")
        yield from _lines(paths)
    return read


def _graded(since: date | None) -> Iterator:
    from core.audit.store import WRONG_GRADES
    for row in _accounts("advice_outcomes.jsonl")(since):
        if isinstance(row, dict) and not row.get("basis") \
                and (row.get("ref"), row.get("horizon_td")) in WRONG_GRADES:
            continue                      # FIX-076: a grade known to be wrong is not a result
        yield row


_RECORD = re.compile(r"^(\d{4}-\d{2}-\d{2}) ")      # a traceback's lines start otherwise
_CONSOLE = re.compile(r"^\d{4}-\d{2}-\d{2} [\d:.]+ IST (?P<level>[A-Z]+) +\[pid \d+\] \[(?P<logger>[^\]]+)\]")


def _console(since: date | None) -> Iterator:
    folder = logs_dir() / "console"
    paths = sorted(folder.glob("*.log*"))
    if not paths:
        raise Missing("data/logs/console holds no day")
    for path in paths:
        if since is not None and path.name[:10] < since.isoformat():
            continue
        if path.name.endswith(".log") and path.with_name(path.name + ".gz").exists():
            continue                      # the day is being gzipped: read one of the two
        opener = gzip.open if path.suffix == ".gz" else open
        records, other = 0, 0
        with opener(path, "rt", encoding="utf-8", errors="replace") as stream:
            for line in stream:
                record = _RECORD.match(line)
                if record is None:
                    other += bool(line.strip())
                    continue
                found = _CONSOLE.match(line)       # a row of its day alone is not understood
                if found is None and record.group(1) != path.name[:10]:
                    other += 1                     # message text that starts with a date
                    continue
                records += 1
                yield {"day": record.group(1), **(found.groupdict() if found else {})}
        if other and not records:       # no line starts as a record does: the file's own day
            yield {"day": path.name[:10]}


def _same(*names: str) -> dict:
    return {name: name for name in names}


CARDS: tuple[Card, ...] = (
    Card("llm_calls", "event",
         _table("llm_calls", "ts", "caller", "model", "success", "error_class",
                "input_tokens", "output_tokens", "latency_ms"), "ts",
         {"caller": _caller, **_same("model", "success", "error_class")},
         _same("input_tokens", "output_tokens", "latency_ms")),
    Card("request_attempts", "event",
         _table("request_attempts", "ts", "kind", "provider", "model", "outcome", "latency_ms",
                "input_tokens", "output_tokens", "cost_usd", "credits"), "ts",
         _same("kind", "provider", "model", "outcome"),
         _same("latency_ms", "input_tokens", "output_tokens", "cost_usd", "credits")),
    Card("app_logs", "event", _table("app_logs", "ts", "level", "logger"), "ts",
         _same("level", "logger")),
    Card("job_runs", "event",
         _table("job_runs", "started_at", "finished_at", "job_id", "status"), "started_at",
         _same("job_id", "status"), {"duration_s": _job_seconds}),
    Card("run_summaries", "event",
         _table("run_summaries", "ts", "verdict", "duration_seconds", "total_cost_usd",
                "total_prompt_tokens", "total_completion_tokens", "final_score", "error_count"), "ts",
         _same("verdict"),
         _same("duration_seconds", "total_cost_usd", "total_prompt_tokens",
               "total_completion_tokens", "final_score", "error_count")),
    Card("data_health", "event",
         _table("data_health", "ts", "health", "dimensions_scored", "degraded", "empty"), "ts",
         _same("health"), _same("dimensions_scored", "degraded", "empty")),
    Card("budget_readings", "event",
         _table("budget_readings", "ts", "provider", "status", "remaining", "usage_daily"), "ts",
         _same("provider", "status"), _same("remaining", "usage_daily")),
    Card("page_times", "event", _table("page_times", "ts", "route", "method", "status", "ms"), "ts",
         {"screen": screen_of, **_same("route", "method", "status")}, _same("ms")),
    Card("source_health", "event", _table("source_health_day", "day", "source", "ok", "fail"), "day",
         _same("source"), _same("ok", "fail")),
    # `rows` of a store is not read: it is unknown for most of them.
    Card("store_sizes", "event", _table("store_sizes", "day", "store", "bytes", "files"), "day",
         _same("store"), _same("bytes", "files")),
    Card("agent_calls", "event", _run_log("agent_calls.jsonl"), "ts",
         _same("phase", "agent", "model"),
         _same("cost_usd", "duration_ms", "prompt_tokens", "completion_tokens", "serper_queries")),
    Card("api_usage_events", "event", _run_log("api_usage_events.jsonl"), "timestamp",
         values={"serper": "serper.this_run", "tavily": "tavily.this_run"}),
    Card("analyses", "event", _run_log("analysis_rich.jsonl"), "ts", _same("verdict"),
         {"final_score": "final_score", "duration_seconds": "run_meta.duration_seconds"}),
    Card("search_shadow", "event", _run_log("search_shadow.jsonl"), "time"),
    Card("reported_financials", "event", _run_log("reported_financials.jsonl"), "time",
         _same("status")),
    Card("console", "text", _console, "day", _same("level", "logger")),
    Card("advice_results", "result", _graded, "issued_on",
         {"horizon": "horizon_td", **_same("lane", "verdict", "correct")},
         _same("excess_pct", "return_pct")),
    Card("advice", "ledger", _accounts("advice_ledger.jsonl"), "date", _same("verdict")),
    # By `ts`, when it was recorded: a buy typed in today may carry an old `date`.
    Card("trades", "ledger", _accounts("transactions.jsonl"), "ts", _same("side")),
)
