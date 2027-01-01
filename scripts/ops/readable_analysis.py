#!/usr/bin/env python
"""
scripts/ops/readable_analysis.py
================================
Analyses as plain text, made on request from analysis_rich.jsonl (DATA-3),
from the volume and the bucket alike. Read-only.

    python scripts/ops/readable_analysis.py MARUTI
    python scripts/ops/readable_analysis.py MARUTI --from 2026-09-01 --to 2026-09-30
    python scripts/ops/readable_analysis.py --run 1a2b3c4d --from 2026-09-01
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]


def main(argv: list[str] | None = None) -> int:
    from services.data.stores.analysis_logger import readable_block
    from services.data.stores.history import HistoryError, history

    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    parser.add_argument("ticker", nargs="?", help="one stock; all when left out")
    parser.add_argument("--run", help="one run's id")
    parser.add_argument("--from", dest="start", type=date.fromisoformat, default=today - timedelta(days=7))
    parser.add_argument("--to", dest="end", type=date.fromisoformat, default=today)
    args = parser.parse_args(argv)
    found = 0
    try:
        for _, row in history("analysis_rich", args.start, args.end):
            if args.ticker and str(row.get("ticker")).upper() != args.ticker.upper():
                continue
            if args.run and row.get("run_id") != args.run:
                continue
            print(readable_block(row), end="")
            found += 1
    except HistoryError as exc:
        print(f"Not all of it can be read: {exc}", file=sys.stderr)
        return 1
    if not found:
        print(f"No analysis from {args.start} to {args.end}.", file=sys.stderr)
    return 0 if found else 2


if __name__ == "__main__":
    sys.exit(main())
