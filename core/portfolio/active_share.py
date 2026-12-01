"""
FLOOR-2: the active share grows only on measured edge, in shadow (owner, 1 Dec
2026, "approve the benchmark floor"; docs/audit/2026-12-01-decision-path-audit.md
gap 2; ATTR-1's recommendations R1 to R4). Nothing is bought or sold on it:
each review day the rule's target is recorded beside the current one, and the
weekly scorecard shows what the book would have held. Switching it on needs
the owner's word after at least four weeks of shadow rows.

**The rule** (pre-registered in docs/planning/PI-2026-09/evidence/
FLOOR-2-implementation.md before any shadow row existed; its values are fixed
here, not read from a setting, so a setting can never move the rule a result
is judged by):

- The *active share* is the share of total equity held in stocks; the rest
  above the cash floor sits in the NIFTY 50 ETF (FLOOR-1, parking.py). Its
  target moves between FLOOR_PCT (40%) and CEILING_PCT (80%) in steps of
  STEP_PCT (10 points), and starts at the floor.
- *The picks*: the auditor's `dive` rows (PR-017, core/audit/idea_lanes.py)
  rated BUY or STRONG BUY at or above the shelf's conviction floor
  (`ideas.is_buy_dive`: the ideas the product would shelve), companies only by
  NSE's listing (`universe.instrument_kind`: a fund, the index ETF among them,
  never counts; a symbol the listing does not know is left out), graded at
  HORIZON_TD (30) sessions from the open of the first session after the dive,
  against the NIFTY 50 over the same days; one value per dive, equally
  weighted.
- *The window*: the picks whose grade matured in the WINDOW_SESSIONS (60)
  sessions ending on the read day.
- *The yardsticks*: the NIFTY 50 (the row's `excess_pct`) and the size-matched
  index (`size_excess`: YARD-1's figure on the same row; until YARD-1 writes
  it, "not measured", and the share cannot step up).
- *When*: the first review of each calendar month (IST) reads the window once;
  the first row ever starts at the floor and counts as its month's read.
  Between reads the target is carried. One step a read at most.
- *The step*, in this order, on figures rounded to two places as recorded:
  down one step when fewer than MIN_PICKS (10) picks are graded in the window,
  or when their mean excess over the NIFTY 50 is below −BAND_POINTS (1.00);
  up one step when the mean and the median excess are both above +1.00 over
  the NIFTY 50 and both above +1.00 over the size-matched index, every pick
  carrying a size-matched figure; otherwise hold. Never below the floor nor
  above the ceiling.

**What the book would hold** (`would_hold`): the target share of equity in
stocks, never more than the market regime's own target (deployment's share:
80% calm, 50% RISK_OFF, none in MACRO_CRISIS); the index takes what FLOOR-1's
rule allows above it (`parking.exposure_cap`); cash the rest. A day with no
regime recorded counts as calm here.

**Rows** (`data/portfolio/<user>/active_share_shadow.jsonl`, one a review day,
append-only, written by the 16:30 pipeline after the value point): only for a
portfolio that parks its idle cash (`parking.active`) while
`portfolio.active_share_shadow` is on. A re-run of a day adds nothing. A read
whose inputs fail (the auditor's rows unreadable, no NSE listing to tell
companies from funds) writes no row, so the next review day reads again: a
failure never steps the share.
"""
from __future__ import annotations

import logging
import math
import statistics
from collections import Counter
from datetime import date
from typing import Callable, Iterable

from core.config import settings

logger = logging.getLogger(__name__)

FLOOR_PCT = 40.0
CEILING_PCT = 80.0
STEP_PCT = 10.0
START_PCT = FLOOR_PCT
HORIZON_TD = 30
WINDOW_SESSIONS = 60
MIN_PICKS = 10
BAND_POINTS = 1.0

START, UP, DOWN, HOLD, CARRIED = "start", "up", "down", "hold", "carried"


class Unmeasurable(Exception):
    """The window cannot be read today: no row is written, and the next review
    day reads again."""


# ---------------------------------------------------------------------------
# The measure
# ---------------------------------------------------------------------------

def size_excess(row) -> float | None:
    """The pick's excess over its size-matched index, in points: YARD-1's
    figure on the auditor's row (`size_excess_pct`). None until YARD-1 writes
    it, or when the row's figure is not a number."""
    value = getattr(row, "size_excess_pct", None)
    if value is None or isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def window_after(as_of: date) -> date:
    """The session before the window: the window is the WINDOW_SESSIONS
    sessions after it, up to and including `as_of` (a review day)."""
    from core.intelligence.rl.nse_calendar import trading_days_ago
    return trading_days_ago(as_of, WINDOW_SESSIONS)


def picks(rows: Iterable, *, as_of: date, floor: float, listing: dict | None) -> tuple[list, dict]:
    """(the window's picks, {why a graded BUY dive was left out: count}).
    One value per (reference, horizon): the first row written, as the
    scorecard's idea record reads them (`ideas.idea_block`)."""
    from core.audit.ideas import is_buy_dive
    from core.discovery.universe import COMPANY, instrument_kind
    after, to = window_after(as_of).isoformat(), as_of.isoformat()
    first: dict[tuple[str, int], object] = {}
    for r in rows:
        if getattr(r, "lane", "") != "dive" or int(r.horizon_td) != HORIZON_TD:
            continue
        first.setdefault((r.ref, int(r.horizon_td)), r)
    kept: list = []
    left: Counter = Counter()
    for r in first.values():
        if not after < str(r.graded_on)[:10] <= to or not is_buy_dive(r, floor):
            continue
        kind = instrument_kind(r.symbol, listing)
        if kind != COMPANY:
            left[kind] += 1
        elif not math.isfinite(float(r.excess_pct)):
            left["no_figure"] += 1
        else:
            kept.append(r)
    return kept, dict(left)


def _stats(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "mean": None, "median": None}
    return {"n": len(values), "mean": round(statistics.fmean(values), 2),
            "median": round(statistics.median(values), 2)}


def measure(rows: Iterable, *, as_of: date, floor: float, listing: dict | None) -> dict:
    """The window's figures, in points over each yardstick. Raises
    Unmeasurable without a listing: companies cannot be told from funds."""
    if not listing:
        raise Unmeasurable("no NSE listing to tell companies from funds")
    kept, left = picks(rows, as_of=as_of, floor=floor, listing=listing)
    sized = [v for v in (size_excess(r) for r in kept) if v is not None]
    return {"after": window_after(as_of).isoformat(), "to": as_of.isoformat(),
            "horizon_td": HORIZON_TD, "picks": len(kept), "left_out": left,
            "vs_nifty": _stats([float(r.excess_pct) for r in kept]),
            "vs_size": _stats(sized)}


# ---------------------------------------------------------------------------
# The rule
# ---------------------------------------------------------------------------

def clamp(pct) -> float:
    """A stored target within the floor and the ceiling; START_PCT when it is
    not a number."""
    try:
        pct = float(pct)
    except (TypeError, ValueError):
        return START_PCT
    if not math.isfinite(pct):
        return START_PCT
    return min(CEILING_PCT, max(FLOOR_PCT, pct))


def _pts(x: float) -> str:
    return f"{x:+.2f}"


def step(previous: float, m: dict) -> tuple[float, str, str]:
    """(the new target, the step, why) at a read, from the previous target and
    the window's measure."""
    prev = clamp(previous)
    down, up = max(FLOOR_PCT, prev - STEP_PCT), min(CEILING_PCT, prev + STEP_PCT)
    at_floor = "" if down < prev else f"; already at the {FLOOR_PCT:g}% floor"
    n, nifty, size = m["picks"], m["vs_nifty"], m["vs_size"]
    if n < MIN_PICKS:
        return down, DOWN, (f"{n} pick{'' if n == 1 else 's'} graded in the window, fewer than "
                            f"{MIN_PICKS}: no measured edge{at_floor}")
    if nifty["mean"] < -BAND_POINTS:
        return down, DOWN, (f"the picks trailed the NIFTY 50 by {-nifty['mean']:.2f} points on "
                            f"average (median {_pts(nifty['median'])}){at_floor}")
    ahead = nifty["mean"] > BAND_POINTS and nifty["median"] > BAND_POINTS
    if size["n"] < n:
        size_ok, size_why = False, (f"the size-matched index is measured for {size['n']} of "
                                    f"{n} picks")
    else:
        size_ok = size["mean"] > BAND_POINTS and size["median"] > BAND_POINTS
        size_why = (f"over the size-matched index {_pts(size['mean'])} on average "
                    f"(median {_pts(size['median'])})")
    nifty_why = (f"over the NIFTY 50 {_pts(nifty['mean'])} on average "
                 f"(median {_pts(nifty['median'])})")
    if ahead and size_ok:
        top = "" if up > prev else f"; already at the {CEILING_PCT:g}% ceiling"
        return up, UP, f"{n} picks ahead: {nifty_why}, {size_why}{top}"
    return prev, HOLD, (f"{n} picks, {nifty_why}; {size_why}: not ahead of both by more than "
                        f"{BAND_POINTS:g} point")


def read_due(last_read_on: str | None, today: date) -> bool:
    """Whether today's review reads the window: the first review of a calendar
    month after the last read."""
    try:
        last = date.fromisoformat(str(last_read_on)[:10])
    except ValueError:
        return True
    return today > last and (today.year, today.month) != (last.year, last.month)


def latest_before(rows: Iterable[dict], day: date) -> dict | None:
    """The stored row of the latest day before `day`."""
    iso = day.isoformat()
    earlier = [r for r in rows if isinstance(r, dict) and isinstance(r.get("date"), str)
               and r["date"][:10] < iso and isinstance(r.get("rule"), dict)]
    return max(earlier, key=lambda r: r["date"][:10]) if earlier else None


def rule_for(day: date, previous: dict | None, measure_fn: Callable[[], dict]) -> dict:
    """The day's rule block: started, read (stepped or held) or carried."""
    if previous is None:
        return {"target_pct": START_PCT, "previous_pct": None, "step": START, "read": True,
                "read_on": day.isoformat(), "measure": measure_fn(),
                "why": f"the rule starts at the {FLOOR_PCT:g}% floor"}
    rule = previous["rule"]
    prev = clamp(rule.get("target_pct"))
    last = rule.get("read_on")
    if not read_due(last, day):
        return {"target_pct": prev, "previous_pct": prev, "step": CARRIED, "read": False,
                "read_on": last, "measure": None,
                "why": f"read once a month; the last read was on {last}"}
    m = measure_fn()
    new, verdict, why = step(prev, m)
    return {"target_pct": new, "previous_pct": prev, "step": verdict, "read": True,
            "read_on": day.isoformat(), "measure": m, "why": why}


# ---------------------------------------------------------------------------
# The book, as it is and as the rule would hold it
# ---------------------------------------------------------------------------

def _pct(part: float, whole: float) -> float | None:
    return round(part / whole * 100.0, 1) if whole > 0 else None


def book_split(portfolio, marks: dict[str, float]) -> dict:
    """The book in rupees and shares of equity: stocks, the index, cash."""
    from core.portfolio import parking, sizing
    stocks = sizing.holdings_value(portfolio, marks)
    index = parking.value(portfolio, marks)
    cash = float(portfolio.cash_deployable or 0.0)
    equity = stocks + index + cash
    return {"equity_inr": round(equity, 2), "stocks_inr": round(stocks, 2),
            "index_inr": round(index, 2), "cash_inr": round(cash, 2),
            "stocks_pct": _pct(stocks, equity), "index_pct": _pct(index, equity),
            "cash_pct": _pct(cash, equity)}


def would_hold(target_pct: float, *, regime: str | None, shares: dict[str, float],
               equity: float, floor: float) -> dict:
    """The book at the rule's target: stocks at the target share, never above
    the regime's own; the index as FLOOR-1 allows above them; cash the rest."""
    from core.portfolio.parking import exposure_cap
    regime_share = shares.get(regime) if regime else None
    share = clamp(target_pct)
    if regime_share is not None:
        share = min(share, max(0.0, float(regime_share)))
    stocks = share / 100.0 * equity
    cap, _ = exposure_cap(regime, shares, equity, floor)
    if cap is None:                  # no regime recorded (or none set): read as calm
        cap = max(0.0, equity - floor)
    stocks = min(stocks, max(0.0, equity - floor))
    index = max(0.0, cap - stocks)
    return {"stocks_pct": round(share, 1), "stocks_inr": round(stocks, 2),
            "index_inr": round(index, 2), "cash_inr": round(equity - stocks - index, 2)}


# ---------------------------------------------------------------------------
# The day's row
# ---------------------------------------------------------------------------

def enabled(portfolio) -> bool:
    """Rows are written for a portfolio that parks its idle cash, while
    `portfolio.active_share_shadow` is on."""
    from core.portfolio import parking
    return bool(settings.PORTFOLIO_ACTIVE_SHARE_SHADOW and parking.active(portfolio))


def build_row(day: date, *, previous: dict | None, measure_fn: Callable[[], dict],
              book: dict, regime: str | None, shares: dict[str, float], floor: float) -> dict:
    """The day's shadow row (pure apart from `measure_fn`)."""
    rule = rule_for(day, previous, measure_fn)
    current = shares.get(regime) if regime else None
    return {"date": day.isoformat(), "rule": rule,
            "current": {"regime": regime,
                        "target_pct": float(current) if current is not None else None},
            "book": book,
            "would_hold": would_hold(rule["target_pct"], regime=regime, shares=shares,
                                     equity=book["equity_inr"], floor=floor)}


def write_day(store, portfolio, marks: dict[str, float], day: date, *,
              audit_rows: Callable[[], Iterable] | None = None,
              listing: Callable[[], dict | None] | None = None) -> dict | None:
    """Record the day's row for `portfolio` (after the day's trades and value
    point). Returns the row written, or None (not enabled, already written,
    or the window could not be read today)."""
    if not enabled(portfolio):
        return None
    from core.portfolio import deployment
    stored = store.load_active_share()
    if any(isinstance(r, dict) and str(r.get("date"))[:10] == day.isoformat() for r in stored):
        return None

    def read_rows():
        if audit_rows is not None:
            return audit_rows()
        from core.audit.store import AuditOutcomeStore
        # The dive grades are kept for the default user alone (idea_lanes).
        return AuditOutcomeStore(user_id=settings.PORTFOLIO_DEFAULT_USER_ID,
                                 base_dir=store.base_dir).load_all()

    def read_listing():
        if listing is not None:
            return listing()
        from services.data.fetchers.bhavcopy import load_listing
        return load_listing()

    def measure_fn():
        from core.audit.ideas import _floor
        return measure(read_rows(), as_of=day, floor=_floor(), listing=read_listing())

    try:
        row = build_row(day, previous=latest_before(stored, day), measure_fn=measure_fn,
                        book=book_split(portfolio, marks),
                        regime=deployment.recorded_regime(day),
                        shares=deployment.breadth(portfolio.user_id).shares,
                        floor=settings.AUTOPILOT_MIN_CASH_FLOOR)
    except Unmeasurable as exc:
        logger.warning("[active_share] %s: no shadow row for %s, read again next review: %s",
                       portfolio.user_id, day, exc)
        return None
    return row if store.append_active_share_once(row) else None


# ---------------------------------------------------------------------------
# The weekly scorecard
# ---------------------------------------------------------------------------

def scorecard_block(rows: Iterable[dict], start: date, end: date) -> dict | None:
    """The week's last shadow row and the last read on or before it; None
    when the week has no row."""
    rows = [r for r in rows if isinstance(r, dict) and isinstance(r.get("date"), str)
            and isinstance(r.get("rule"), dict)]
    week = [r for r in rows if start.isoformat() <= r["date"][:10] <= end.isoformat()]
    if not week:
        return None
    last = max(week, key=lambda r: r["date"][:10])
    reads = [r for r in rows if r["rule"].get("read") and r["date"][:10] <= last["date"][:10]]
    read = max(reads, key=lambda r: r["date"][:10]) if reads else None
    return {"date": last["date"][:10], "rows_this_week": len(week),
            "target_pct": last["rule"].get("target_pct"), "current": last.get("current"),
            "book": last.get("book"), "would_hold": last.get("would_hold"),
            "last_read": ({"date": read["date"][:10], "step": read["rule"].get("step"),
                           "why": read["rule"].get("why"),
                           "measure": read["rule"].get("measure")} if read else None)}


def _lakh(x) -> str:
    return f"₹{float(x) / 1e5:,.1f} L"


def _short(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b')}"


def line_text(block: dict) -> str:
    """The scorecard's sentence: the rule's target, the book as it is, the
    book at the target, and the last read's evidence."""
    book, would = block.get("book") or {}, block.get("would_hold") or {}
    text = (f"In shadow, nothing traded: the rule's target is {block['target_pct']:g}% of the "
            f"money in stocks ({_short(block['date'])}).")
    if book.get("stocks_pct") is not None:
        text += (f" The book holds {book['stocks_pct']:.0f}% in stocks and "
                 f"{book.get('index_pct') or 0:.0f}% in the index; at the target, "
                 f"{_lakh(would.get('stocks_inr', 0))} would be in stocks and "
                 f"{_lakh(would.get('index_inr', 0))} in the index.")
    read = block.get("last_read")
    if read and read.get("measure"):
        m = read["measure"]
        nifty = m["vs_nifty"]
        text += f" Last read {_short(read['date'])}: {m['picks']} graded pick"
        text += "" if m["picks"] == 1 else "s"
        if nifty["mean"] is not None:
            text += (f", {_pts(nifty['mean'])} points against the NIFTY 50 on average "
                     f"(median {_pts(nifty['median'])})")
        size = m["vs_size"]
        text += ("; the size-matched index not measured yet" if size["n"] == 0 else
                 f"; {_pts(size['mean'])} against the size-matched index "
                 f"({size['n']} of {m['picks']})")
        text += f"; step {read['step']}."
    return text
