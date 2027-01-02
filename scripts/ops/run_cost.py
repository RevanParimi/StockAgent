"""What one analysis run sent, and what it cost (SA-025 step C). Read-only.

    python scripts/ops/run_cost.py               the latest runs
    python scripts/ops/run_cost.py <run_id>      one run's requests and cost
    ... --json                                   the same as JSON

It reads `request_attempts` (one row for each model, search or market-data
request that left the process) and `run_summaries` from telemetry.db, opened
read-only. Rows older than about 90 days have left that table for the bucket
(DATA-3) and are fetched from there. No row holds a user id, header, prompt,
search text or answer.

Cost and credits are only what the provider reported. A request with no figure is
counted beside the sum as unknown, never as zero. The app's own price-list
estimate for the run is shown apart and never added to them.

Exit code: 0 printed, 1 the run has no request rows, 2 the database or the bucket
could not be read (or the arguments were wrong).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path
from urllib.parse import quote

# Repo root + src/ on sys.path (mirrors pyproject pythonpath = [".", "src"])
_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from core.config import settings  # noqa: E402
from services.data.offsite import OffsiteError  # noqa: E402
from services.data.stores.history import HistoryError, runs_that_left, with_rows_that_left  # noqa: E402

LATEST = 10
OK, NO_ROWS, UNREADABLE = 0, 1, 2
# Named, not `*`: a table without one of them is "could not be read", not a crash.
_COLUMNS = ("id", "ts", "kind", "provider", "model", "outcome", "retry_cause", "input_tokens",
            "output_tokens", "cost_usd", "credits")
# A run that could not name its stock stores what the user typed as the ticker.
_SYMBOL = re.compile(r"[A-Z0-9&.\-]{1,20}")


def _query(db: Path, sql: str, args: tuple = ()) -> list[dict]:
    """The rows as dicts. Raises when the database is missing or unreadable, and
    never creates one."""
    if not db.is_file():
        raise FileNotFoundError(str(db))
    with closing(sqlite3.connect(f"file:{quote(str(db.resolve()))}?mode=ro", uri=True,
                                 timeout=5.0)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, args)]


def _totals(rows: list[dict]) -> dict:
    """Counts and reported figures of `rows`. A sum with nothing reported is
    None, not 0."""
    def reported(column: str) -> list:
        return [r[column] for r in rows if r[column] is not None]

    costs, credits = reported("cost_usd"), reported("credits")
    tokens_in, tokens_out = reported("input_tokens"), reported("output_tokens")
    return {
        "requests": len(rows),
        "not_ok": sum(r["outcome"] != "ok" for r in rows),
        "cost_usd": sum(costs) if costs else None,
        "cost_unknown": len(rows) - len(costs),
        "credits": sum(credits) if credits else None,
        "credits_unknown": len(rows) - len(credits),
        "input_tokens": sum(tokens_in) if tokens_in else None,
        "output_tokens": sum(tokens_out) if tokens_out else None,
        "tokens_unknown": sum(r["input_tokens"] is None or r["output_tokens"] is None
                              for r in rows),
    }


def _symbol(ticker: str | None) -> str | None:
    return ticker if ticker and _SYMBOL.fullmatch(ticker) else None


def _rows_of(db: Path, run_id: str) -> list[dict]:
    """A run's rows, in the order written: those in the table and those whose
    month has left it."""
    rows = _query(db, f"SELECT {', '.join(_COLUMNS)} FROM request_attempts WHERE run_id = ?", (run_id,))
    return [{column: row.get(column) for column in _COLUMNS}
            for row in with_rows_that_left("request_attempts", run_id, rows)]


def run_report(db: Path, run_id: str) -> dict | None:
    """One run's requests, grouped by kind, host and model. None: no rows."""
    rows = _rows_of(db, run_id)
    return _report(db, run_id, rows) if rows else None


def _report(db: Path, run_id: str, rows: list[dict]) -> dict:
    summary = _query(db, "SELECT ticker, total_cost_usd FROM run_summaries "
                         "WHERE run_id = ? ORDER BY id DESC LIMIT 1", (run_id,))
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        groups.setdefault((row["kind"], row["provider"], row["model"]), []).append(row)
    kinds: dict[str, list[dict]] = {}
    for row in rows:
        kinds.setdefault(row["kind"], []).append(row)
    return {
        "run_id": run_id,
        "summary": bool(summary),
        "ticker": _symbol(summary[0]["ticker"]) if summary else None,
        "first": rows[0]["ts"],
        "last": rows[-1]["ts"],
        "groups": [{"kind": kind, "provider": provider, "model": model, **_totals(part)}
                   for (kind, provider, model), part in sorted(
                       groups.items(), key=lambda g: tuple(str(k) for k in g[0]))],
        "kinds": {kind: _totals(part) for kind, part in sorted(kinds.items())},
        "causes": dict(Counter(r["retry_cause"] for r in rows if r["retry_cause"])),
        "outcomes": dict(Counter(r["outcome"] for r in rows if r["outcome"] != "ok")),
        "estimate_usd": summary[0]["total_cost_usd"] if summary else None,
    }


def latest_runs(db: Path, limit: int = LATEST) -> list[dict]:
    """The runs started last, those that ended in no analysis included. A run
    starts with its first row, also when that row has left the table: an old run
    whose id is used again months later is no new one."""
    started = {run["run_id"]: run["first"] for run in _query(
        db, "SELECT run_id, MIN(id) AS first FROM request_attempts WHERE run_id IS NOT NULL GROUP BY run_id")}
    for run_id, first in runs_that_left("request_attempts").items():
        started[run_id] = min(first, started.get(run_id, first))
    out = []
    for run_id in sorted(started, key=started.get, reverse=True)[:limit]:
        rows = _rows_of(db, run_id)
        report = _report(db, run_id, rows)
        kinds = report["kinds"].values()
        model = report["kinds"].get("model")
        out.append({
            "run_id": run_id, "first": min(row["ts"] for row in rows), "ticker": report["ticker"],
            "requests": sum(k["requests"] for k in kinds),
            "model_cost_usd": model["cost_usd"] if model else None,
            "model_cost_unknown": model["cost_unknown"] if model else 0,
        })
    return out


def _money(value: float | None) -> str:
    return "none reported" if value is None else f"${value:.6f}"


def _count(value: int | None) -> str:
    return "none reported" if value is None else str(value)


def render(report: dict) -> str:
    name = report["ticker"] or ("stock not named" if report["summary"] else
                                "no run summary (still running, or it ended with no analysis)")
    lines = [f"Run {report['run_id']} · {name} · "
             f"{report['first']} to {report['last']}", ""]
    for g in report["groups"]:
        line = (f"  {g['kind']:<6} {g['provider']}" + (f" {g['model']}" if g["model"] else "")
                + f": {g['requests']} sent, {g['not_ok']} not ok")
        if g["kind"] != "market":
            line += f", cost {_money(g['cost_usd'])} ({g['cost_unknown']} with no figure)"
        if g["kind"] == "search":
            credits = "none reported" if g["credits"] is None else f"{g['credits']:g}"
            line += f", credits {credits} ({g['credits_unknown']} with no figure)"
        if g["kind"] == "model":
            line += (f", tokens in {_count(g['input_tokens'])} / out "
                     f"{_count(g['output_tokens'])} ({g['tokens_unknown']} with no count)")
        lines.append(line)
    lines.append("")
    for kind, total in report["kinds"].items():
        if kind == "market":
            lines.append(f"  Market-data requests with this run id: {total['requests']} "
                         "(no price per request)")
            continue
        lines.append(f"  All {kind} requests: {total['requests']}; reported cost "
                     f"{_money(total['cost_usd'])}; {total['cost_unknown']} gave no cost (unknown, "
                     "not zero)")
    for name, counts in (("Sent again or as a stand-in", report["causes"]),
                         ("Not ok", report["outcomes"])):
        if counts:
            lines.append(f"  {name}: " + ", ".join(f"{k} x{v}" for k, v in sorted(counts.items())))
    lines.append(f"  The app's price-list estimate for the run (not a provider's figure): "
                 f"{_money(report['estimate_usd']) if report['estimate_usd'] is not None else 'none'}")
    lines.append("  Not in any run's rows: every yf.download price request (the stock's own history "
                 "included) and the search shadow's requests.")
    lines.append("  A run started by a script, not the app, has no Yahoo or NSE rows at all.")
    return "\n".join(lines)


def render_latest(runs: list[dict]) -> str:
    if not runs:
        return "No run has request rows yet."
    return "\n".join(
        f"  {r['run_id']}  {r['first']}  {r['ticker'] or '-':<12} {r['requests']:>4} requests  "
        f"model cost {_money(r['model_cost_usd'])} ({r['model_cost_unknown']} with no figure)"
        for r in runs)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run_id", nargs="?")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    db = Path(settings.TELEMETRY_DB_PATH)
    try:
        if args.run_id is None:
            result = latest_runs(db)
        else:
            result = run_report(db, args.run_id)
    except (OSError, sqlite3.Error) as exc:
        print(f"telemetry.db could not be read: {type(exc).__name__}", file=sys.stderr)
        return UNREADABLE
    except (HistoryError, OffsiteError) as exc:
        print(f"Older rows are in the bucket, which could not be read: {exc}", file=sys.stderr)
        return UNREADABLE
    if result is None:
        print(f"No request rows for run {args.run_id}.", file=sys.stderr)
        return NO_ROWS
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(render_latest(result) if args.run_id is None else render(result))
    return OK


if __name__ == "__main__":
    sys.exit(main())
