"""SHADOW-1: two alternative shelves recorded beside the live one each week and
graded forward; nothing is bought from them (owner, 1 Dec 2026, "act on
ATTR-1"; ATTR-1's recommendations R6 and R7). Switching to either needs the
owner's word.

ATTR-1 found that the screen earns money over its universe, that the deep dive
shows no measured edge over simply taking the screen's top ranks, and that the
universe is a small-company bet by default. It recommended testing changes in
shadow, with the rule fixed before the data, not changing the live path.

**The two shelves** (fixed in docs/planning/PI-2026-09/evidence/
SHADOW-1-implementation.md before any shadow row existed), formed at each
discovery run from that run's own cut and dives: no model call, no price.

- *The dive as a veto* (R7): the cut's top N by screen rank, N being the
  number of ideas the live shelf added in the same run, skipping a stock the
  deep dive rated below the shelf's conviction floor or that abstained.
- *Size-balanced* (R6): the same walk, also keeping micro companies to at most
  one pick in every MICRO_EVERY (3), rounded down; a micro company past that
  cap gives its place to the next ranked stock that is not micro. Sizes are
  YARD-1's buckets (NSE's NIFTY 100, MIDCAP 150 and SMALLCAP 250 lists as last
  read; any other company is micro). With N = 2 no micro company is taken,
  with N = 3 one.

The two shelves differ only in the cap, so the size-balanced shelf against
the veto shelf reads the size mix alone, and the veto shelf against the live
shelf the dive's role alone (it picks by conviction live; here it may only
say no).

*The dive's answer* for a stock of the cut: the run's own dive of it, else its
latest dive on record (`dives.jsonl`) within the shelf's re-dive age
(DISCOVERY_REDIVE_AFTER_DAYS), the answer the live run itself treats as known
(`ShelfStore.recently_dived`). A stock with none is not dived and is never
vetoed. The veto reads the conviction and the abstention only, as R7 says; a
verdict is not read. Companies only, by NSE's listing.

**Grading** (PR-017's idea lanes, YARD-1's yardsticks): every pick, live or
shadow, is read from the auditor's 30-session grade of the same run: the
screen lane's row of the run's screen (every stock of the cut has one), else
the dive lane's row of the run day (a live idea from outside the cut, an IPO).
Both enter at the open of the first session after the run, against the NIFTY
50 over the same days, and carry YARD-1's size-matched figure. A grade whose
entry is another session is not used (counted with the ungraded).

**The rule** (the card's, fixed on 1 Dec 2026). Each screen weighs the same:
its group's mean excess over the NIFTY 50 at HORIZON_TD (30) sessions. A
screen is read once its 30th session is GRACE_SESSIONS (10) sessions behind
the read day, so late price files and the night's reads have landed; a pick
still ungraded then is left out and counted. A shadow shelf may replace the
live choice only when, over at least MIN_SCREENS (8) screens read, its lead
over the live shelf (the two means' difference) and over the NIFTY 50 (its
mean excess) each has a mean and a median above +LEAD_POINTS (1.00) point and
is ahead (above zero at two places) in at least 60% of the screens. Figures
are judged rounded to two places, as they are shown. Meeting the rule changes
nothing: the owner decides.

**Rows** (`{DISCOVERY_DATA_DIR}/shadow_shelves.jsonl`, append-only): one per
run day, written by the discovery run after the shelf changed; a second run
on the same day adds nothing. The monthly read is the weekly scorecard's of
each month's first Sunday, the default user's only (the idea grades are kept
there): `read` and `line_text`.
"""
from __future__ import annotations

import json
import logging
import math
import statistics
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from core.config import settings

logger = logging.getLogger(__name__)

HORIZON_TD = 30
GRACE_SESSIONS = 10
MIN_SCREENS = 8
LEAD_POINTS = 1.0
AHEAD_NUM, AHEAD_DEN = 3, 5           # ahead in at least 3 screens of 5 (60%)
MICRO_EVERY = 3                       # at most one micro company in every three picks

LIVE, VETO, SIZE = "live", "veto", "size"
GROUPS = (LIVE, VETO, SIZE)
SHADOWS = (VETO, SIZE)
LABELS = {LIVE: "the live shelf", VETO: "The dive as a veto", SIZE: "Size-balanced"}

PASSES, NOT_DIVED, BELOW_FLOOR, ABSTAINED, NOT_COMPANY = (
    "passes", "not_dived", "below_floor", "abstained", "not_company")
VETOED = (BELOW_FLOOR, ABSTAINED)
MICRO = "micro"
FILE = "shadow_shelves.jsonl"


def enabled() -> bool:
    return bool(getattr(settings, "DISCOVERY_SHADOW_SHELVES", True))


def path(base_dir: str | None = None) -> Path:
    return Path(base_dir or settings.DISCOVERY_DATA_DIR) / FILE


def _day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


# ---------------------------------------------------------------------------
# The two shelves of one run
# ---------------------------------------------------------------------------

def micro_cap(n: int) -> int:
    """The most micro companies the size-balanced shelf takes among n picks."""
    return max(0, int(n)) // MICRO_EVERY


def dive_answer(dive: dict | None, floor: float) -> str:
    """What the veto reads from a stock's dive: ABSTAINED (the analysis gave no
    judgement: its verdict INSUFFICIENT DATA, its data gate `abstain`, or no
    conviction number), BELOW_FLOOR, PASSES, or NOT_DIVED without a dive."""
    from backend.shared.pipeline.decision_gate import ABSTAIN, ABSTAIN_VERDICT
    if dive is None:
        return NOT_DIVED
    verdict = " ".join(str(dive.get("verdict") or "").split()).upper()
    gate = str(dive.get("data_gate") or "").strip().lower()
    conviction = _number(dive.get("conviction"))
    if verdict == ABSTAIN_VERDICT or gate == ABSTAIN or conviction is None:
        return ABSTAINED
    return BELOW_FLOOR if conviction < floor else PASSES


def latest_dives(rows: Iterable[dict], run_day: date, days: int) -> dict[str, dict]:
    """Each stock's latest dive on or before `run_day` and at most `days`
    calendar days before it (the shelf's re-dive age; 0 or less: the run
    day's own). `rows` are `DiveRecord.dive_rows()`, one per reference."""
    days = max(0, int(days))
    out: dict[str, dict] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        day = _day(row.get("dive_date"))
        symbol = str(row.get("symbol") or "").strip().upper()
        if day is None or not symbol or day > run_day or (run_day - day).days > days:
            continue
        held = out.get(symbol)
        if held is None or day > _day(held.get("dive_date")):
            out[symbol] = row
    return out


def form(cut: list[str], n: int, *, answers: dict[str, dict], floor: float,
         is_company: Callable[[str], bool],
         bucket: Callable[[str], str] | None) -> dict:
    """The two shadow shelves of one screen (pure). `cut` is the screen's
    candidates in rank order; `answers` each stock's dive (`latest_dives`);
    `bucket` a stock's size ("large", "mid", "small" or "micro"), None when the
    size lists are not to be had (the size-balanced shelf is then None).
    `considered` holds every stock walked, in rank order, with its answer."""
    n = max(0, int(n))
    cap = micro_cap(n)
    veto: list[str] = []
    size: list[str] | None = [] if bucket is not None else None
    considered: list[dict] = []
    micro = 0
    for rank, raw in enumerate(cut, start=1):
        if len(veto) >= n and (size is None or len(size) >= n):
            break
        symbol = str(raw).strip().upper()
        entry: dict = {"symbol": symbol, "rank": rank}
        considered.append(entry)
        if not is_company(symbol):
            entry["answer"] = NOT_COMPANY
            continue
        dive = answers.get(symbol)
        entry["answer"] = answer = dive_answer(dive, floor)
        if dive is not None:
            entry["dive_date"] = str(dive.get("dive_date") or "")[:10]
            entry["conviction"] = _number(dive.get("conviction"))
        size_of = bucket(symbol) if bucket is not None else ""
        if size_of:
            entry["bucket"] = size_of
        taken: list[str] = []
        if answer not in VETOED:
            if len(veto) < n:
                veto.append(symbol)
                taken.append(VETO)
            if size is not None and len(size) < n:
                if size_of == MICRO and micro >= cap:
                    entry["size_skipped"] = "micro_cap"
                else:
                    size.append(symbol)
                    micro += size_of == MICRO
                    taken.append(SIZE)
        entry["taken"] = taken
    return {VETO: veto, SIZE: size, "micro_cap": cap, "considered": considered}


# ---------------------------------------------------------------------------
# The run's row
# ---------------------------------------------------------------------------

def load(base_dir: str | None = None) -> list[dict]:
    """Every readable row, in file order; [] when there is no file."""
    target = path(base_dir)
    if not target.exists():
        return []
    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        logger.warning("[shadow_shelves] %s unreadable: %s", target, exc)
        return []
    out: list[dict] = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and _day(row.get("run_date")) is not None:
            out.append(row)
    return out


def first_by_run(rows: Iterable[dict]) -> list[dict]:
    """The first row of each run day, in run-day order."""
    first: dict[str, dict] = {}
    for row in rows:
        if isinstance(row, dict) and _day(row.get("run_date")) is not None:
            first.setdefault(str(row["run_date"])[:10], row)
    return [first[k] for k in sorted(first)]


def _size_lists(on: date) -> dict | None:
    from core.audit.size_yard import members
    return members(on)


def record_run(*, on: date, screen, dives: Iterable, added: Iterable[str],
               listing: dict | None, base_dir: str | None = None,
               dive_rows: Callable[[], Iterable[dict]] | None = None,
               size_lists: Callable[[date], dict | None] | None = None) -> dict:
    """Write the run's row once, after the shelf took the run's dives.
    `screen` is the run's ScreenResult, `dives` the run's DeepDiveResults,
    `added` the ideas the live shelf added. Returns a short summary for the
    run's result; never trades and never changes the shelf."""
    if not enabled():
        return {"skipped": "off"}
    run_day = on.isoformat()
    if any(str(r.get("run_date"))[:10] == run_day for r in load(base_dir)):
        return {"skipped": "already recorded today"}
    from core.discovery.universe import COMPANY, instrument_kind
    live = list(dict.fromkeys(str(s).strip().upper() for s in added if str(s).strip()))
    cut = [str(c.symbol).strip().upper() for c in (getattr(screen, "candidates", None) or [])]
    floor = float(settings.DISCOVERY_MIN_CONVICTION)
    days = int(settings.DISCOVERY_REDIVE_AFTER_DAYS)
    row: dict = {"run_date": run_day, "screen_date": str(getattr(screen, "screen_date", "")),
                 "recorded_at": datetime.now(timezone.utc).isoformat(),
                 "floor": floor, "redive_after_days": days, "cut": len(cut),
                 "n": len(live), LIVE: live, VETO: None, SIZE: None, "micro_cap": None,
                 "members_as_of": None, "why": {}, "considered": []}
    if not live:
        row["why"] = {VETO: "the live shelf added nothing", SIZE: "the live shelf added nothing"}
    elif not listing:
        why = "no NSE listing to tell companies from funds"
        row["why"] = {VETO: why, SIZE: why}
    else:
        if dive_rows is None:
            from core.discovery.dive_record import DiveRecord
            record = DiveRecord(base_dir)
            dive_rows = record.dive_rows
        answers = latest_dives(dive_rows(), on, days)
        for d in dives:                 # the run's own, should the record's write have failed
            symbol = str(getattr(d, "symbol", "") or "").strip().upper()
            if symbol and str(getattr(d, "dive_date", ""))[:10] == run_day:
                answers[symbol] = {"dive_date": run_day, "conviction": getattr(d, "conviction", None),
                                   "verdict": getattr(d, "verdict", ""),
                                   "data_gate": getattr(d, "data_gate", "")}
        lists = None
        try:
            lists = (size_lists or _size_lists)(on)
        except Exception as exc:
            logger.warning("[shadow_shelves] size lists unread (no size-balanced shelf): %s", exc)
        bucket = None
        if isinstance(lists, dict) and isinstance(lists.get("lists"), dict):
            from core.audit.size_yard import bucket_of
            named = lists["lists"]
            bucket = lambda s: bucket_of(s, named)          # noqa: E731
            row["members_as_of"] = lists.get("fetched_on")
        else:
            row["why"][SIZE] = "NSE's size lists could not be read"
        formed = form(cut, len(live), answers=answers, floor=floor,
                      is_company=lambda s: instrument_kind(s, listing) == COMPANY,
                      bucket=bucket)
        row[VETO], row[SIZE] = formed[VETO], formed[SIZE]
        row["micro_cap"], row["considered"] = formed["micro_cap"], formed["considered"]
    target = path(base_dir)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError as exc:
        logger.warning("[shadow_shelves] row not written: %s", exc)
        return {"error": f"not written: {exc}"}
    return {"n": row["n"], LIVE: live, VETO: row[VETO], SIZE: row[SIZE],
            **({"why": row["why"]} if row["why"] else {})}


# ---------------------------------------------------------------------------
# The monthly read
# ---------------------------------------------------------------------------

def _grades(audit_rows: Iterable) -> tuple[dict, dict]:
    """The idea lanes' 30-session grades, the first row of a key: the screen
    lane's by (screen date, symbol), the dive lane's by reference."""
    screen: dict[tuple[str, str], object] = {}
    dive: dict[str, object] = {}
    for r in audit_rows:
        try:
            if int(getattr(r, "horizon_td", 0)) != HORIZON_TD:
                continue
        except (TypeError, ValueError):
            continue
        lane = getattr(r, "lane", "")
        if lane == "screen":
            dated = [t[len("screen:"):] for t in (getattr(r, "triggers", None) or [])
                     if str(t).startswith("screen:")]
            if dated:
                screen.setdefault((dated[0][:10], str(r.symbol).upper()), r)
        elif lane == "dive":
            dive.setdefault(str(r.ref), r)
    return screen, dive


def _mean(values: list[float]) -> float | None:
    return round(statistics.fmean(values), 4) if values else None


def screen_figures(row: dict, screen_grades: dict, dive_grades: dict) -> dict:
    """Each group's picks, graded picks and mean excess over the NIFTY 50 and
    over the size-matched index (over its sized picks), for one screen."""
    from core.intelligence.rl.nse_calendar import next_trading_day
    from core.portfolio.active_share import size_excess
    run_day = _day(row.get("run_date"))
    entry = next_trading_day(run_day).isoformat()
    screen_date = str(row.get("screen_date") or "")[:10]
    out: dict = {}
    for group in GROUPS:
        symbols = row.get(group)
        if not isinstance(symbols, list):
            out[group] = None
            continue
        excess: list[float] = []
        sized: list[float] = []
        for raw in symbols:
            symbol = str(raw).strip().upper()
            grade = (screen_grades.get((screen_date, symbol))
                     or dive_grades.get(f"dive:{run_day.isoformat()}|{symbol}"))
            value = _number(getattr(grade, "excess_pct", None)) if grade is not None else None
            if value is None or str(getattr(grade, "entry_on", "") or "")[:10] != entry:
                continue
            excess.append(value)
            size_value = size_excess(grade)
            if size_value is not None:
                sized.append(size_value)
        out[group] = {"picks": len(symbols), "graded": len(excess), "mean": _mean(excess),
                      "sized": len(sized), "size_mean": _mean(sized)}
    return out


def _stats(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "mean": None, "median": None, "ahead": 0}
    return {"n": len(values), "mean": round(statistics.fmean(values), 2),
            "median": round(statistics.median(values), 2),
            "ahead": sum(1 for v in values if round(v, 2) > 0)}


def _ahead_of(s: dict) -> bool:
    return (s["n"] >= MIN_SCREENS and s["mean"] > LEAD_POINTS and s["median"] > LEAD_POINTS
            and s["ahead"] * AHEAD_DEN >= s["n"] * AHEAD_NUM)


def verdict(vs_live: dict, vs_nifty: dict) -> tuple[bool, str]:
    """(met, why) for one shadow shelf."""
    n = vs_live["n"]
    if n < MIN_SCREENS:
        return False, f"{n} screen{'' if n == 1 else 's'} read, fewer than {MIN_SCREENS}"
    behind = [name for name, s in (("the live shelf", vs_live), ("the NIFTY 50", vs_nifty))
              if not _ahead_of(s)]
    if behind:
        return False, "not ahead of " + " nor of ".join(behind) + " by the rule"
    return True, "ahead of both by the rule: it may replace the live choice at the owner's word"


def read(rows: Iterable[dict], audit_rows: Iterable, *, as_of: date) -> dict:
    """The read on `as_of` (pure apart from the NSE calendar): the screens
    recorded up to it, those ready to read, and for each shadow shelf its
    leads over the live shelf and the NIFTY 50 and whether the rule is met."""
    from core.intelligence.rl.nse_calendar import trading_days_after
    rows = [r for r in first_by_run(rows) if _day(r["run_date"]) <= as_of]
    with_picks = [r for r in rows if isinstance(r.get(LIVE), list) and r[LIVE]]
    ready = [r for r in with_picks
             if trading_days_after(_day(r["run_date"]), HORIZON_TD + GRACE_SESSIONS) <= as_of]
    screen_grades, dive_grades = _grades(audit_rows)
    figures = [screen_figures(r, screen_grades, dive_grades) for r in ready]
    ungraded = sum(f[g]["picks"] - f[g]["graded"] for f in figures for g in GROUPS if f[g])
    live = [f[LIVE] for f in figures if f[LIVE]["mean"] is not None]
    block: dict = {"as_of": as_of.isoformat(), "horizon_td": HORIZON_TD,
                   "recorded": len(rows), "with_picks": len(with_picks), "ready": len(ready),
                   "waiting": len(with_picks) - len(ready), "ungraded": ungraded,
                   LIVE: {"screens": len(live), "vs_nifty": _stats([g["mean"] for g in live]),
                          "vs_size": _stats([g["size_mean"] for g in live
                                             if g["size_mean"] is not None])}}
    for shadow in SHADOWS:
        leads_live: list[float] = []
        leads_nifty: list[float] = []
        sized: list[float] = []
        for f in figures:
            own, base = f[shadow], f[LIVE]
            if not own or own["mean"] is None or base["mean"] is None:
                continue
            leads_live.append(round(own["mean"] - base["mean"], 4))
            leads_nifty.append(own["mean"])
            if own["size_mean"] is not None:
                sized.append(own["size_mean"])
        vs_live, vs_nifty = _stats(leads_live), _stats(leads_nifty)
        met, why = verdict(vs_live, vs_nifty)
        block[shadow] = {"screens": vs_live["n"], "vs_live": vs_live, "vs_nifty": vs_nifty,
                         "vs_size": _stats(sized), "met": met, "why": why}
    return block


def _pts(x: float) -> str:
    return f"{x:+.2f}"


def _lead(s: dict, against: str) -> str:
    return (f"{_pts(s['mean'])} points a screen against {against} (median {_pts(s['median'])};"
            f" ahead in {s['ahead']} of {s['n']})")


def line_text(block: dict) -> str:
    """The scorecard's monthly sentence."""
    recorded, ready = block["recorded"], block["ready"]
    text = (f"In shadow, nothing bought: {recorded} screen{'' if recorded == 1 else 's'} "
            f"recorded, {ready} read at {block['horizon_td']} sessions")
    if block["waiting"]:
        text += f", {block['waiting']} still maturing"
    text += (f". Either shelf may replace the live choice, at your word, only after "
             f"{MIN_SCREENS} screens ahead of both the live shelf and the NIFTY 50 by more than "
             f"{LEAD_POINTS:g} point on the mean and the median, in 60% of them.")
    for shadow in SHADOWS:
        b = block[shadow]
        if not b["screens"]:
            text += f" {LABELS[shadow]}: no screen read yet."
            continue
        text += (f" {LABELS[shadow]}, {b['screens']} screen{'' if b['screens'] == 1 else 's'}: "
                 f"{_lead(b['vs_live'], 'the live shelf')}, "
                 f"{_lead(b['vs_nifty'], 'the NIFTY 50')}")
        if b["vs_size"]["n"]:
            text += f", {_pts(b['vs_size']['mean'])} against companies its size"
        text += "; the rule is met." if b["met"] else f"; not met ({b['why']})."
    if block["ungraded"]:
        text += f" {block['ungraded']} pick{'' if block['ungraded'] == 1 else 's'} ungraded, left out."
    return text
