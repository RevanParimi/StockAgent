#!/usr/bin/env python
"""
scripts/ops/metrics.py
======================
The one way to ask data/metrics.db (DATA-2): how often, how much, how long, for
any day the nightly bridge has counted. Read-only.

    python scripts/ops/metrics.py --list
    python scripts/ops/metrics.py llm_calls 7
    python scripts/ops/metrics.py llm_calls.latency_ms 30 --by caller
    python scripts/ops/metrics.py page_times.ms 7 --where screen=Today

A name is a source (its rows) or source.measure. A day that says "not known"
was not read well enough and is left out of the total; it is never zero. A day
marked * is still open: results are still arriving. "(3 unread)" is rows of the
day that no figure holds.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]


def _number(value) -> str:
    if value is None:
        return "-"
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:.4g}"


def _line(label: str, figures: dict, measured: bool) -> str:
    cells = [figures["count"]] + ([figures["sum"], figures["p50"], figures["p95"]] if measured else [])
    return f"{label:<28}" + "".join(f"{_number(c):>14}" for c in cells)


def main(argv: list[str] | None = None) -> int:
    from services.data.stores import metrics_store

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    parser.add_argument("name", nargs="?", help="source or source.measure")
    parser.add_argument("days", nargs="?", type=int, default=7)
    parser.add_argument("--by", help="split the total by this label")
    parser.add_argument("--where", action="append", default=[], metavar="LABEL=VALUE")
    parser.add_argument("--list", action="store_true", help="the sources and their measures")
    args = parser.parse_args(argv)

    if args.days < 1:
        print("Ask for 1 day or more.", file=sys.stderr)
        return 2
    held = metrics_store.sources()
    if args.list or not args.name:
        for source, names in held.items():
            print(f"{source}: {', '.join(names)}")
        if not held:
            print("Nothing is counted yet.")
        return 0
    source, _, measure = args.name.partition(".")
    if measure and measure not in held.get(source, ()) or source not in held:
        print(f"No figures under {args.name!r}. Run with --list.", file=sys.stderr)
        return 2
    answer = metrics_store.query(args.name, args.days, by=args.by,
                                 where=dict(w.split("=", 1) for w in args.where))
    measured = answer["name"] != "rows"
    heads = ["count"] + (["sum", "p50", "p95"] if measured else [])
    print(f"{args.name}".ljust(28) + "".join(f"{h:>14}" for h in heads))
    for day in answer["days"]:
        mark = day["day"] + ("*" if day["open"] else "")
        if day["not_known"]:
            print(f"{mark:<28}not known: {day['not_known']}")
        else:
            unread = f"  ({day['unread']} unread)" if day["unread"] else ""
            print(_line(mark, day, measured) + unread)
    print(_line(f"total of {answer['known_days']} known days", answer["total"], measured))
    for label, figures in answer["by"].items():
        print(_line(f"  {args.by}={label}", figures, measured))
    return 0


if __name__ == "__main__":
    sys.exit(main())
