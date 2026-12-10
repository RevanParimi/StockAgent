"""FIX-063 — rebuild the post-close verdict rows the evening sweep missed, and
count the leans against the listing day.

    python -m scripts.ipo_post_close              # dry run: the real rows, nothing written
    python -m scripts.ipo_post_close --write      # write them
    python -m scripts.ipo_post_close --tally      # read-only: the gate's count

The rebuild takes every issue closed since 24 Sep 2026 (the day the store's
forward rows begin) whose newest verdict does not rest on a final book: no
post-close row at all, or one judged on a reading from before the close. The
demand anchors were fitted on listings up to Aug 2026 and the 34 issues in
between have no verdict of any kind, so nothing older is touched.

It runs the sweep's own code (core/ipo/deep_dive.py::analyse) with the cached
dossier and extraction only: no search, no model call, no note. Where the
ledger's last reading is too early it asks NSE once for the final book. The
dry run does the same on a copy of the two ledgers, so what it prints is what
`--write` would store. Both can be repeated: a second run finds nothing to do.

A rebuilt row is written after its outcome is known. That is sound for the
lean, which depends only on a book that was final before the listing, but such
a row is not forward evidence. Its state says `listed` once the issue has
listed, and the tally keeps the two apart by the write time.

The tally joins each issue's newest verdict to the audit lane's day-1 row. It
does not read that row's `correct`: the lane grades an issue once, and the
issues the sweep missed were graded from their T-1 verdict. It counts a return
above the issue price, which is what config.yaml `ipo.short_cohorts` measured.

In production run `--write` clear of the 08:00 and 17:45 refresh and the 19:00
deep dive, which write the same files.
"""
from __future__ import annotations

import argparse
import json
import logging
import shutil
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from core.ipo.calendar import issue_state
from core.ipo.deep_dive import Candidate, analyse, has_final_row, row_from_ledgers
from core.ipo.final_book import FetchLadder, is_final_at
from core.ipo.signals import IpoSignalStore, _as_utc
from core.ipo.verdict import LEANS
from core.ipo.verdicts import IpoVerdictRecord, IpoVerdictStore
from services.data.stores.log_store import configure_logging

logger = logging.getLogger(__name__)

_IST = ZoneInfo("Asia/Kolkata")
FORWARD_SINCE = "2026-09-24"
_LEDGERS = ("ipo_signals.jsonl", "ipo_verdicts.jsonl")


def _newest(records: list[IpoVerdictRecord]) -> IpoVerdictRecord | None:
    return max(records, key=lambda r: r.written_at, default=None)


def due(cache: dict, on: date, snapshots: list, verdicts: list[IpoVerdictRecord],
        ) -> tuple[list[Candidate], dict[str, int]]:
    """The closed issues whose newest verdict is not on a final book, oldest
    close first, and how many were left alone and why. One close date per
    symbol: the one the evening sweep would use, so both write one key."""
    rows: dict[str, dict] = {}
    for bucket in ("current", "upcoming", "past"):
        for rec in cache.get(bucket, []) or []:
            if isinstance(rec, dict) and rec.get("symbol"):
                rows.setdefault(str(rec["symbol"]), rec)

    picked: list[Candidate] = []
    left: dict[str, int] = {}
    for symbol in sorted({r.verdict.symbol for r in verdicts if r.verdict.symbol}):
        rec = rows.get(symbol, {})
        row = rec if rec.get("issue_end") else row_from_ledgers(symbol, rec, snapshots, verdicts)
        close = str((row or {}).get("issue_end") or "")
        if not close:
            why = "no_close_date"
        elif close < FORWARD_SINCE:
            why = "before_24_sep"
        elif close >= on.isoformat():
            why = "still_open"
        elif has_final_row(verdicts, symbol, close):
            why = "already_on_a_final_book"
        else:
            state = "listed" if issue_state(rec, on) == "listed" else "closed"
            picked.append(Candidate(symbol=symbol, close_date=close, slot="post_close",
                                    state=state, row=row))
            continue
        left[why] = left.get(why, 0) + 1
    return sorted(picked, key=lambda c: (c.close_date, c.symbol)), left


def _rebuild_in(ledgers: Path, on: date, *, cache: dict, research_dir: str,
                fetch_ladder: FetchLadder | None) -> dict[str, Any]:
    signals = IpoSignalStore(base_dir=str(ledgers))
    verdicts = IpoVerdictStore(base_dir=str(ledgers))
    picked, left = due(cache, on, signals.load_all(), verdicts.load_all())
    rows: list[dict[str, Any]] = []
    for cand in picked:
        before = verdicts.latest(cand.symbol, cand.close_date)
        books = len(signals.load_symbol(cand.symbol))
        res = analyse(cand, on, research_dir=research_dir, signal_store=signals,
                      verdict_store=verdicts, fetch_ladder=fetch_ladder, cached_only=True)
        rows.append({
            "symbol": cand.symbol, "close_date": cand.close_date, "state": cand.state,
            "result": ("error" if res.error else "no_final_book" if res.no_final_book
                       else "unread" if res.unread else "written" if res.written else "deduped"),
            "book": ("" if res.no_final_book or res.error
                     else "read again from NSE" if len(signals.load_symbol(cand.symbol)) > books
                     else "the capture ledger"),
            "as_of": res.verdict.as_of, "demand": res.verdict.demand,
            "lean": res.verdict.short.lean, "substance": res.verdict.substance,
            "was": ({"state": before.verdict.state, "lean": before.verdict.short.lean,
                     "evidenced": before.verdict.short.evidenced, "as_of": before.verdict.as_of}
                    if before else None),
            "error": res.error,
        })
    return {"due": len(picked), "written": sum(r["result"] == "written" for r in rows),
            "left_alone": left, "rows": rows}


def rebuild(on: date, *, write: bool = False, ledgers_dir: str | None = None,
            research_dir: str | None = None, cache_path: str | None = None,
            fetch_ladder: FetchLadder | None = None) -> dict[str, Any]:
    """Write the missing rows, or with `write` off do the same on a copy."""
    from services.data.fetchers.ipo import load_ipo_cache

    real = Path(ledgers_dir or "data/ipo")
    cache = load_ipo_cache(cache_path=cache_path)
    if cache.get("degraded") or not any(cache.get(b) for b in ("current", "upcoming", "past")):
        # Only fresh lists say which issues have listed; without them a row
        # written after the listing would claim the state `closed`.
        raise SystemExit("the IPO lists are missing or stale (the last refresh failed): "
                         "nothing rebuilt")
    run = {"cache": cache, "research_dir": research_dir or str(real / "research"),
           "fetch_ladder": fetch_ladder}
    if write:
        return {"on": on.isoformat(), "wrote": True, **_rebuild_in(real, on, **run)}
    with tempfile.TemporaryDirectory(prefix="ipo_post_close_") as scratch:
        for name in _LEDGERS:
            if (real / name).exists():
                shutil.copy2(real / name, Path(scratch) / name)
        return {"on": on.isoformat(), "wrote": False, **_rebuild_in(Path(scratch), on, **run)}


# ─────────────────────────── the gate's count ────────────────────────────

def _written_before(record: IpoVerdictRecord, listing_day: str) -> bool:
    written = _as_utc(record.written_at)
    return written is not None and written.astimezone(_IST).date().isoformat() < listing_day


def tally(*, ledgers_dir: str | None = None, audit_store: Any = None) -> dict[str, Any]:
    """Per lean, the issues that listed above their issue price: rows written
    before the listing day (`forward`) and after it (`rebuilt`) apart."""
    from core.config import settings
    if audit_store is None:
        from core.audit.store import AuditOutcomeStore
        audit_store = AuditOutcomeStore(user_id=settings.PORTFOLIO_DEFAULT_USER_ID)

    day_1 = {o.ref: o for o in audit_store.load_all() if o.lane == "ipo" and o.horizon_td == 1}
    by_symbol: dict[str, list[IpoVerdictRecord]] = {}
    for record in IpoVerdictStore(base_dir=ledgers_dir).load_all():
        by_symbol.setdefault(record.verdict.symbol, []).append(record)

    cohorts = getattr(settings, "IPO_SHORT_COHORTS", None) or {}
    leans: dict[str, dict[str, Any]] = {
        lean: {"forward": {"n": 0, "positive": 0}, "rebuilt": {"n": 0, "positive": 0},
               "history": cohorts.get(lean)} for lean in LEANS}
    left: dict[str, list[str]] = {"not_on_a_final_book": [], "no_day_1_return": [], "no_lean": []}
    for symbol, records in sorted(by_symbol.items()):
        # An extension leaves verdicts under two close dates: one listing, one row.
        close = max(r.verdict.close_date for r in records)
        newest = _newest([r for r in records if r.verdict.close_date == close])
        short = newest.verdict.short
        outcome = day_1.get(f"ipo:{close}|{symbol.strip().upper()}")
        if not (short.evidenced and is_final_at(newest.verdict.as_of, close)):
            left["not_on_a_final_book"].append(symbol)
        elif short.lean not in leans:
            left["no_lean"].append(symbol)
        elif outcome is None or outcome.return_pct is None:
            left["no_day_1_return"].append(symbol)
        else:
            side = "forward" if _written_before(newest, outcome.graded_on) else "rebuilt"
            leans[short.lean][side]["n"] += 1
            leans[short.lean][side]["positive"] += int(outcome.return_pct > 0)
    return {"leans": leans, "left_out": left}


def main(argv: list[str] | None = None) -> None:
    configure_logging(level=logging.INFO)
    ap = argparse.ArgumentParser(description="Rebuild missing post-close IPO verdicts (FIX-063)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="write the rows (default: a dry run)")
    mode.add_argument("--tally", action="store_true",
                      help="read-only: each lean against the listing-day return")
    args = ap.parse_args(argv)
    result = tally() if args.tally else rebuild(datetime.now(_IST).date(), write=args.write)
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
