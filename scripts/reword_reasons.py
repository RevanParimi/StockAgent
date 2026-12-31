"""FIX-097: count, and when asked re-word, the stored reasons that say what did not happen.

A dry run by default: it reads and prints counts by kind, and writes nothing.
`--apply` appends a corrected row for each to
data/portfolio/<user>/explanations.jsonl, where the newest row of a key is the
one shown. The ledger, the advice, the digests and the older rows are never
changed, no model is called and no price is read. Run in production it writes
production files, so it runs there only at the owner's word. A second run finds
nothing left to do.

    python scripts/reword_reasons.py --user primary --before 2027-01-05            # counts
    python scripts/reword_reasons.py --user primary --before 2027-01-05 --apply

`--before` is the first review day the fixed narrator wrote: a sale's sentence
from that day on was written with the reason in hand and is left alone.

What it looks for, among one user's stored rows:

- `goal`: a review's card that says the goal for stocks was "reached" when the
  book stood more than one position above it;
- `holdings`: a card that says "27 of the 25 holdings";
- `top_ups`: a card that leaves out the day's top-ups or a switch's buy;
- `told_twice`: a sale whose "why" gives one event as two reasons
  (core/events/sale_kinds.py `same_event`, and two departures filed on one day
  of which one names nobody);
- `cause_unknown`: the "details" sentence of a `case_broken` sale. A model wrote
  it from the bare code, so whatever cause it names is a guess. It is replaced by
  what the day's evidence kept, and the new text says so.

Counted and left: a card whose digest is gone or damaged (`no_digest`); a sale with
no stored plain words (`no_words`), which scripts/explain_trades.py drafts first; and a
sale whose evidence cannot be read whole (`no_events`): the exit shadow names an event
that the event file no longer gives, or has a damaged line and none for that sale. Once
the file is back, a second run corrects it.
A user with no folder is refused, and none is made.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

from core.config import settings                                  # noqa: E402
from core.events import sale_kinds                                # noqa: E402
from core.portfolio import explain, narrator                      # noqa: E402
from core.portfolio import plain_words as words                   # noqa: E402
from core.portfolio.store import PortfolioStore                   # noqa: E402

KINDS = ("goal", "holdings", "top_ups", "told_twice", "cause_unknown")
LEFT = ("no_digest", "no_words", "no_events")


class EvidenceLost(Exception):
    """What a sale rested on cannot be read whole, so its cause is not told."""


def review_faults(parts: dict, digest: dict) -> list[str]:
    """Which of the card's false or missing sentences these stored `parts` have."""
    dep = digest.get("deployment") or {}
    switched, top_ups = explain.day_buys(digest.get("trades"))
    did, why, nxt = (str(parts.get(k) or "") for k in ("did", "why", "next"))
    out = []
    if explain.over_goal(dep) and why.startswith("We had reached the share of money"):
        out.append("goal")
    held = re.search(r"we hold (\d+) of the (\d+) holdings", nxt)
    if held and int(held.group(1)) > int(held.group(2)):
        out.append("holdings")
    if any(symbol not in did for symbol in [*switched, *(t.get("symbol") for t in top_ups)]):
        out.append("top_ups")
    return out


def _one_departure(a, b) -> bool:
    """Two filings of one day that somebody left: one names nobody and no post that sells, the
    other at most one person. MOTILALOFS, 16 Dec 2026: "Resignation of Director/KMP/SMP" beside
    Mr. Ajay Menon's. Only the words of an old sale rest on this, never a sale."""
    if (a.published_day() is None or a.published_day() != b.published_day()
            or not all(e.source in sale_kinds.MODEL_TYPED_SOURCES for e in (a, b))):
        return False
    for bare, other in ((a, b), (b, a)):
        read = sale_kinds.departure(bare)
        said = f"{other.title}. {other.text or other.what}"
        if (read and not read.name and not read.posts and sale_kinds._LEFT.search(said)
                and not re.search(r"\bauditors?\b", said, re.I)
                and len(re.findall(rf"\b{sale_kinds._HONORIFIC}", said, re.I)) <= 1):
            return True
    return False


def retold(events: list) -> list:
    """The later filings among `events` that tell an earlier one's event again."""
    groups = sale_kinds.tellings(sorted(events, key=lambda e: e.published_at or ""),
                                 lambda e, k: sale_kinds.same_event(e, k) or _one_departure(e, k))
    return [e for group in groups for e in group[1:]]


def _brief(e) -> dict:
    return {"id": e.id, "published_at": e.published_at, "what": e.what, "source": e.source}


def _shadow_is_damaged(store: PortfolioStore) -> bool:
    """Whether the exit shadow has a line that `load_exit_shadow` skips."""
    path = store._exit_shadow_path()
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        try:
            if line.strip() and not isinstance(json.loads(line), dict):
                return True
        except ValueError:
            return True
    return False


def _sale_events(store: PortfolioStore, txn) -> tuple[dict | None, list]:
    """(the evidence the exit shadow kept of the sale's day, the events it names).
    EvidenceLost when an event it names, or perhaps the row itself, cannot be read."""
    row = next((r for r in store.load_exit_shadow()
                if r.get("date") == txn.date and r.get("symbol") == txn.symbol), None)
    if row is None:
        if _shadow_is_damaged(store):
            raise EvidenceLost(f"{txn.symbol} {txn.date}: a line of the exit shadow is damaged")
        return None, []
    evidence = dict(row.get("evidence") or {})
    ids = set(evidence.get("event_ids") or [])
    if not ids:
        return evidence, []
    from core.events.store import EventStore
    events = [e for e in EventStore().load(txn.symbol) if e.id in ids]
    lost = ids - {e.id for e in events}
    if lost:
        raise EvidenceLost(f"{txn.symbol} {txn.date}: {len(lost)} of {len(ids)} events not found")
    return evidence, events


def recorded_as(txn, broken: list[dict], today: str) -> str:
    """What "details" says in place of a sentence that guessed the cause."""
    rules = [narrator._TRIGGER_TEXT.get(t, "one of the tool's rules was met") for t in txn.triggers
             if t != "case_broken"]
    case = narrator._TRIGGER_TEXT["case_broken"] + (
        ": " + "; and ".join(words.broken_phrase(p) for p in broken) if broken
        else ". The record of that day does not say how")
    text = words.end("; ".join([*rules, case]))
    return (f"{text[0].upper()}{text[1:]} "
            f"(Re-worded on {words.day(today)}: the sentence first kept here was written by a "
            "model that had not been told which reason it was.)")


def _guessed(txn) -> bool:
    """Whether a model wrote this sale's kept sentence from the bare code: the
    fixed words open with the verdict and a dash."""
    text = (txn.reason or "").strip()
    return bool(text) and not text.startswith(f"{txn.verdict} — ")


def sale_fix(store: PortfolioStore, txn, row: dict, before: str, today: str) -> tuple[list[str], dict]:
    """(what is wrong with a `case_broken` sale's stored row, the corrected row)."""
    evidence, events = _sale_events(store, txn)
    again = retold(events)
    parts, faults = dict(row["parts"]), []
    for e in again:
        [part] = words.case_broken_parts({"negative_events": [_brief(e)]}, txn.price) or [None]
        clause = f"; and {words.broken_phrase(part)}" if part else ""
        if clause and clause in parts.get("why", ""):
            at = parts["why"].rindex(clause)          # the later telling is the later clause
            parts["why"] = parts["why"][:at] + parts["why"][at + len(clause):]
            faults.append("told_twice")
    fixed = {**row, "parts": parts}
    if txn.date < before and not row.get("recorded_as") and _guessed(txn):
        dropped = {e.id for e in again}
        kept = [_brief(e) for e in events if e.id not in dropped]
        broken = words.case_broken_parts({**(evidence or {}), "negative_events": kept}, txn.price)
        fixed["recorded_as"] = recorded_as(txn, broken, today)
        faults.append("cause_unknown")
    return sorted(set(faults)), fixed


def reword(user_id: str, *, before: str, apply: bool, base_dir: str | None = None,
           today: str | None = None, out=print) -> dict:
    """Count one user's false sentences, and with `apply` append the corrected
    rows. Returns {kind: rows}, with "rows" and "written". LookupError for a
    user with no folder, before anything is opened: a store makes its folder."""
    base = base_dir or settings.PORTFOLIO_DATA_DIR
    if not Path(base).is_dir() or user_id not in {d.name for d in Path(base).iterdir() if d.is_dir()}:
        raise LookupError(f"no portfolio of user {user_id!r} in {base}")
    today = today or datetime.now(explain.IST).date().isoformat()
    store, kept = PortfolioStore(user_id=user_id, base_dir=base), explain.ExplanationStore(user_id, base)
    have, counts, fixes = kept.load(), Counter(), []
    for row in have.values():
        if row.get("kind") != "review":
            continue
        try:
            digest = store.load_digest(str(row.get("date")))
            dep = digest["deployment"]              # TypeError: no digest, or no object
            faults = review_faults(row["parts"], digest)
            parts = explain.review_parts(dep, str(row["date"]), digest.get("trades")) if dep else {}
        except (AttributeError, KeyError, TypeError, ValueError):
            parts = {}
        if not parts:
            counts["no_digest"] += 1
        elif faults:
            fixes.append((faults, {**row, "parts": parts}))
    for txn in store.load_transactions(limit=1_000_000):
        if txn.side != "SELL" or txn.source != "autopilot" or "case_broken" not in txn.triggers:
            continue
        row = have.get(explain.txn_key(txn.txn_id))
        if row is None:
            counts["no_words"] += 1
            continue
        try:
            faults, fixed = sale_fix(store, txn, row, before, today)
        except EvidenceLost as exc:
            counts["no_events"] += 1
            out(f"left as it is, {exc}")
            continue
        if faults:
            fixes.append((faults, fixed))
    written = 0
    for faults, fixed in fixes:
        counts.update(faults)
        problem = words.check_parts(fixed["parts"])
        if problem:
            out(f"left as it is, {fixed['key']}: {problem}")
        elif apply:
            kept.put({**fixed, "reworded_on": today, "reworded_for": faults})
            written += 1
    out(f"{len(have)} stored row(s); {len(fixes)} with a sentence to correct: "
        + ", ".join(f"{k} {counts[k]}" for k in KINDS))
    out("left, not judged: " + ", ".join(f"{k} {counts[k]}" for k in LEFT))
    out(f"written {written} corrected row(s)" if apply
        else "dry run: nothing written; add --apply to append the corrected rows")
    return {**{k: counts[k] for k in (*KINDS, *LEFT)}, "rows": len(fixes), "written": written}


def _day(text: str) -> str:
    return date.fromisoformat(text).isoformat()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--user", required=True)
    parser.add_argument("--before", required=True, type=_day, metavar="YYYY-MM-DD",
                        help="the first review day the fixed narrator wrote")
    parser.add_argument("--apply", action="store_true", help="append the corrected rows")
    args = parser.parse_args(argv)
    try:
        counts = reword(args.user, before=args.before, apply=args.apply)
    except LookupError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    return 0 if not args.apply or counts["written"] == counts["rows"] else 1


if __name__ == "__main__":
    sys.exit(main())
