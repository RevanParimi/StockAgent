"""What each refusal rule cost (PR-019): the ideas a rule kept out of the book,
and what they did next against the Nifty, beside the ideas that were bought.

An idea is bought only if it passes about a dozen checks (the entry band, the
conviction floor, a deep dive at most 30 days old, the data gate, NSE's
surveillance report, the caps, the daily limit ...). Each is sensible. This
report says, per rule, whether the ideas it refused then did better than the
ones it let through. A report: it changes no decision, no setting and no
buy; a rule it marks "costing money" goes to the owner as a decision.

**Where the facts come from.** The day's digest (`digests/<day>.json`, kept
for good) holds the autopilot's idle-cash record (`deployment.ideas`: one
outcome per idea the candidate list offered) and, since PR-019,
`deployment.not_offered`: each shelf idea the candidate list itself left off
(sold since, close before the dive, not a BUY, another company's analysis, sector unnamed, deep dive too
old; `core/discovery/candidates.py`). Digests before PR-019 have no
`not_offered`: the candidate list's own refusals by those six rules are not in the record, and
the report says from which day it is complete (`complete_from`).

**One count per deep dive.** Each outcome is joined to the stock's latest deep
dive made by the time the run was written (`dives.jsonl`, PR-017). An idea
refused on five days is one dive, counted once, under the rule that refused it
on its first day, from that day. An idea refused and then bought is counted
as bought, from the day it was bought. A held stock, and an idea from the
watchlist (no deep dive), are not counted as refusals; the watchlist ones are
counted apart (`no_dive`).

**Excess from the day of the refusal, not from the dive.** A refused idea is
graded as PR-017 grades a dive, with the same code (`idea_lanes.grade_calls`:
entry at the open of the first session after the day, the horizon close in the
entry's price basis, the Nifty over the same sessions), but with the refusal
day (or the buy day) as the call's day. Grading from the dive instead would
credit a refused idea with the rise that made the band refuse it, a gain no
one could have had. The grades are worked out each month and kept nowhere: the
audit store and every reader of it stay as they were.

**Reading the numbers.** At 10 and 30 sessions, per rule: n, the mean and the
median excess in points and the share that beat the Nifty (`ideas.stats`).
Under `MIN_N` (30) a line reads "too few to judge". The flag: a rule is
"costing money" when its refused ideas beat the bought ones by `MARGIN_POINTS`
(2) or more in mean excess at 30 sessions, each with 30 or more graded ideas.
The flag changes nothing by itself.
"""
from __future__ import annotations

import logging
from datetime import date
from types import SimpleNamespace
from typing import Iterable, NamedTuple

from core.audit.ideas import MIN_N, TOO_FEW, stats

logger = logging.getLogger(__name__)

HORIZONS = (10, 30)
FLAG_HORIZON = 30
MARGIN_POINTS = 2.0
BOUGHT = "bought"
LANE = "dive"     # the schema's lane for a graded deep dive; these rows are never stored

# The rule that refused an idea, in the words a line uses. Keys are the
# outcomes of `deployment.OUTCOME_WORDS` and the kinds of
# `candidates.REFUSAL_KINDS`; "held" and "ledger" are no refusals.
REASONS = {
    "band": "entry band",
    "invalidated": "at or below invalidation",
    "gate": "data gate",
    "price": "no close for the session",
    "before_dive": "close from before the deep dive",
    "surveillance": "NSE surveillance",
    "size": "position or sector cap, cash floor",
    "waiting": "daily limit or target reached",
    "sold": "sold since the idea was decided",
    "verdict": "not rated a BUY",
    "other_company": "analysis of another company",
    "sector_unnamed": "sector not named",
    "stale": "deep dive too old",
}
BOUGHT_VERDICTS = ("SWITCH", "DEPLOY")     # the verdicts of a BUY in the digest's trades


class Event(NamedTuple):
    """One deep dive's first outcome: refused by `reason`, or bought."""
    ref: str            # the dive's reference, dive:<dive date>|<symbol>
    symbol: str         # as the dive record writes it (what the panel is read by)
    day: date           # the first refusal day, or the day it was bought
    reason: str         # a key of REASONS, or BOUGHT


def _plain(value) -> str:
    from core.discovery.shelf import plain_symbol
    return plain_symbol(value)


def _day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _asof(digest: dict, day: date) -> date:
    """The latest day a deep dive may have been made on for this digest's run:
    the day the run was written (it can be the day after the session it
    reviews), never before the review day."""
    written = _day(digest.get("generated_at"))
    return max(day, written) if written else day


def _outcomes(digest: dict) -> Iterable[tuple[str, str, bool]]:
    """(symbol, reason, from the watchlist) for every idea the day's record
    names, offered or not, and, on a day with an idle-cash record, every BUY of a switch or a
    deployment in the day's trades (a switch's buy is in no idle-cash record)."""
    record = digest.get("deployment") or {}
    for row in record.get("ideas") or []:
        yield (str(row.get("symbol") or ""), str(row.get("outcome") or ""),
               row.get("source") == "watchlist")
    for row in record.get("not_offered") or []:
        yield str(row.get("symbol") or ""), str(row.get("kind") or ""), False
    if "deployment" in digest:      # the same weeks as the refusals: no record, no purchases
        for row in digest.get("trades") or []:
            if row.get("side") == "BUY" and row.get("verdict") in BOUGHT_VERDICTS:
                yield str(row.get("symbol") or ""), BOUGHT, False


def complete_from(digests: Iterable[dict]) -> str:
    """The first day whose record names the ideas the candidate list left off
    (`not_offered`), "" when none does. Before it, the candidate list's own refusals are
    not in the record."""
    days = [str(d.get("date") or "") for d in digests
            if "not_offered" in (d.get("deployment") or {})]
    return min(days) if days else ""


def events(digests: Iterable[dict], dive_rows: Iterable[dict]) -> tuple[list[Event], dict]:
    """The first outcome of each deep dive, and the counts the rest left out:
    `no_dive` (outcomes of an idea with no deep dive by then, once per stock
    and day) and `unreadable` (digests with no readable day)."""
    by_symbol: dict[str, list[tuple[str, str, str]]] = {}
    for row in dive_rows:
        day = str(row.get("dive_date") or "")
        if row.get("ref") and row.get("symbol") and _day(day):
            by_symbol.setdefault(_plain(row["symbol"]), []).append(
                (day, str(row["ref"]), str(row["symbol"])))
    for found in by_symbol.values():
        found.sort()
    refused: dict[str, Event] = {}
    bought: dict[str, Event] = {}
    counts = {"no_dive": 0, "unreadable": 0}
    for digest in sorted(digests, key=lambda d: str(d.get("date") or "")):
        day = _day(digest.get("date"))
        if day is None:
            counts["unreadable"] += 1
            continue
        held = {_plain(h.get("symbol")) for h in digest.get("holdings") or []}
        # Sold in this very run: it was in the book when the run began, so no refusal.
        held |= {_plain(t.get("symbol")) for t in digest.get("trades") or []
                 if t.get("side") == "SELL"}
        until = _asof(digest, day).isoformat()
        for symbol, reason, watchlist in _outcomes(digest):
            plain = _plain(symbol)
            if not plain or reason in ("held", "ledger", "not_an_idea"):
                continue
            if reason != BOUGHT and reason not in REASONS:
                continue
            if reason != BOUGHT and plain in held:
                continue                    # already owned: nothing was refused
            if watchlist and reason != BOUGHT:
                counts["no_dive"] += 1      # no deep dive of its own: an old one is not its
                continue
            dives = [d for d in by_symbol.get(plain, []) if d[0] <= until]
            if not dives:
                counts["no_dive"] += 1
                continue
            _dived, ref, name = dives[-1]
            event = Event(ref, name, day, reason)
            if reason == BOUGHT:
                bought.setdefault(ref, event)
            else:
                refused.setdefault(ref, event)
    out = list(bought.values())
    out += [e for ref, e in refused.items() if ref not in bought]
    return out, counts


def grade(found: Iterable[Event], on: date, *, prices) -> tuple[dict, dict]:
    """({(ref, horizon): excess in points}, `grade_calls`' summary) for each
    event, graded from its day like a dive (module docstring). Never raises
    for one stock."""
    from core.audit import idea_lanes as lanes

    class _Rows:
        def __init__(self) -> None:
            self.rows: list = []

        def append(self, row) -> None:
            self.rows.append(row)

    sink = _Rows()
    calls = [lanes.Call(ref=e.ref, lane=LANE, symbol=e.symbol, issued=e.day,
                        triggers=(e.reason,)) for e in found]
    summary = lanes.grade_calls(calls, on, "refusal_cost", store=sink, prices=prices,
                                seen=set())
    return ({(r.ref, int(r.horizon_td)): float(r.excess_pct) for r in sink.rows
             if r.graded_on <= on.isoformat()}, summary)


def block(found: list[Event], grades: dict, *, on: date, no_dive: int = 0,
          complete: str = "") -> dict:
    """The monthly block: per horizon the bought ideas' `ideas.stats`, then
    each rule's, with the flag (module docstring), and the counts."""
    out: dict = {"as_of": on.isoformat(), "min_n": MIN_N, "complete_from": complete,
                 "horizons": {}, "no_dive": no_dive,
                 "dives": {"bought": sum(e.reason == BOUGHT for e in found),
                           "refused": sum(e.reason != BOUGHT for e in found)}}
    flags: list[dict] = []
    for h in HORIZONS:
        def values(reason: str) -> list[float]:
            return [grades[(e.ref, h)] for e in found
                    if e.reason == reason and (e.ref, h) in grades]
        bought = stats(values(BOUGHT))
        reasons: dict[str, dict] = {}
        for reason in REASONS:
            asked = sum(e.reason == reason for e in found)
            if not asked:
                continue
            row = {**stats(values(reason)), "refused": asked}
            row["costing_money"] = bool(
                h == FLAG_HORIZON and row["n"] >= MIN_N and bought["n"] >= MIN_N
                and round(row["mean_excess_pct"] - bought["mean_excess_pct"], 6)
                >= MARGIN_POINTS)
            reasons[reason] = row
            if row["costing_money"]:
                flags.append({"reason": reason, "label": REASONS[reason], "n": row["n"],
                              "mean_excess_pct": row["mean_excess_pct"],
                              "bought_n": bought["n"],
                              "bought_mean_excess_pct": bought["mean_excess_pct"],
                              "example": example(reason, row, bought)})
        out["horizons"][str(h)] = {"bought": bought, "reasons": reasons}
    out["costing_money"] = flags
    return out


def example(reason: str, refused: dict, bought: dict) -> str:
    """The flag's sentence: "Entry band: 34 ideas refused. They then beat the
    Nifty by 3.1 points at 30 sessions. The ideas bought did so by 1.2 (n 41).
    That rule is refusing the better ideas." """
    return (f"{REASONS[reason].capitalize()}: {refused['n']} ideas refused, then "
            f"{_vs(refused['mean_excess_pct'])} at {FLAG_HORIZON} sessions; the "
            f"{bought['n']} bought {_vs(bought['mean_excess_pct'])}. That rule is "
            "refusing the better ideas. A decision for you; nothing has changed.")


def _vs(points: float) -> str:
    return (f"beat the Nifty by {points:.1f} points" if points >= 0
            else f"trailed the Nifty by {-points:.1f} points")


def line_text(blk: dict) -> str:
    """The scorecard line: at 30 sessions the bought ideas, then each rule
    with its n, and the rules costing money, plainly."""
    at = (blk.get("horizons") or {}).get(str(FLAG_HORIZON)) or {}
    bought = at.get("bought") or {}

    def one(label: str, st: dict) -> str:
        n = st.get("n", 0)
        if not n:
            return f"{label}: none graded yet"
        tail = f" ({TOO_FEW})" if n < blk.get("min_n", MIN_N) else ""
        return f"{label}: {st['mean_excess_pct']:+.1f} points (n {n}){tail}"

    parts = [one("bought", bought)]
    for reason, st in (at.get("reasons") or {}).items():
        label = REASONS.get(reason, reason)
        shown = one(label, st)
        if st.get("refused", 0) > st.get("n", 0):
            shown += f", {st['refused']} refused"
        parts.append(shown)
    text = f"At {FLAG_HORIZON} sessions, against the Nifty, from the day of the refusal: " \
           + "; ".join(parts) + "."
    if blk.get("complete_from"):
        text += (f" The candidate list's own refusals are recorded from "
                 f"{blk['complete_from']}; earlier days lack them.")
    else:
        text += " The candidate list's own refusals are not recorded yet."
    for flag in blk.get("costing_money") or []:
        text += " Costing money: " + flag["example"]
    return text


def scorecard_block(digests: Iterable[dict], dive_rows: Iterable[dict], *, on: date,
                    panel, corp_actions, close_on) -> dict | None:
    """The block for the scorecard of the week ending `on`, None when no digest
    names an idea. `panel(symbol, day)`, `corp_actions(symbol)` and the Nifty's
    `close_on(day)` are the readers the idea lanes use."""
    from core.audit import idea_lanes as lanes
    # Facts dated after the week are ignored, as in the rest of the scorecard.
    digests = [d for d in digests if str(d.get("date") or "")[:10] <= on.isoformat()]
    found, counts = events(digests, dive_rows)
    if not found and not counts["no_dive"]:
        return None
    prices = lanes.Prices(panel=panel, corp_actions=corp_actions,
                          bench=SimpleNamespace(close_on=close_on), cap=lanes._max_reads())
    grades, summary = grade(found, on, prices=prices)
    blk = block(found, grades, on=on, no_dive=counts["no_dive"],
                complete=complete_from(digests))
    blk["pending"] = summary.get("pending", 0)
    blk["not_priced"] = (summary.get("no_entry_price", 0) + summary.get("no_exit_price", 0)
                         + summary.get("skipped_unpriceable", 0))
    return blk
