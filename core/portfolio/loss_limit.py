"""
PR-028: how far the whole book is below its highest value, and a limit on that
fall past which no new position opens.

Each stock has its own stop; nothing watched the book. Twelve positions can each
sit just above their stops while the book is down 9%, and the product goes on
opening new ones.

**Off by default, and then only recorded.** Each review day the digest says how
far the book is below its peak and whether a RECORD_PCT limit would have stopped
that day's new purchases; the weekly scorecard says it since the start. The owner
switches it on per portfolio (`portfolio.overrides.<id>.loss_limit_pct`, or
`autopilot.loss_limit_pct` for all).

**The measure.** An index of the book, 1.0 at its first valuation. Each step is
(equity - the money that arrived) / the equity before it, so a deposit, a
withdrawal or a holding added without cash (results.capital_flows) is neither a
rise nor a fall. The money counts at the END of its step: it is in that day's
close and has earned nothing yet. A step whose money could not be valued counts
as no move, keeps the peak and is named in the row (`unread`).

**The rule.** Stopped from the day the fall from the peak reaches the limit. It
ends when half of the fall is recovered AND the book is less than the limit below
its peak; the two differ only after a fall of over twice the limit. The fall that
is halved is the deepest one since that stop began, so a book that hovers at the
limit does not start and stop buying each day. A new high ends it. Nothing is
stored: it is worked out from the value history each time.

**Example.** The book peaks at ₹11.0 L and falls to ₹9.9 L, 10%: stopped. At
₹10.44 L (5.1% below) it still is; at ₹10.45 L half is recovered and buying may
start again.

**What it never does:** sell, or refuse a sale. A switch's purchase, a top-up and
cash parked in the index go on, as the first two do on a MACRO_CRISIS day.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import date
from typing import Callable, Iterable

from core.portfolio import sizing

logger = logging.getLogger(__name__)

RECORD_PCT = 10.0       # the limit recorded while none is switched on
TOLERANCE = 1e-9        # 9.9 / 11.0 is 0.8999999...: a fall of 10%
EVERY = 1_000_000       # the stores read their last `limit` lines
UNREAD_WHY = "the book's fall from its peak could not be read: no new positions"

CloseOn = Callable[[str, date], float]


# -- The setting ----------------------------------------------------------------------

def limit(raw) -> tuple[float, str]:
    """(the limit in percent, what is wrong with the setting). 0, false or
    empty is off. A value that is not a number from 1 to 99 acts as RECORD_PCT:
    someone meant to switch it on. Never raises: the day's sells wait on it."""
    if not raw:
        return 0.0, ""
    if isinstance(raw, (int, float)) and not isinstance(raw, bool) and 1 <= raw <= 99:
        return float(raw), ""
    return RECORD_PCT, (f"loss_limit_pct is {raw!r}, not a number from 1 to 99: "
                        f"{RECORD_PCT:g}% is used")


# -- The measure ----------------------------------------------------------------------

@dataclass(frozen=True)
class Day:
    day: date
    fall: float              # share below the peak; 0 at a peak
    peak_day: date
    since: date | None       # the day the stop in force began; None = not stopped
    low: float               # the deepest fall since then


def _finite(value) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def walk(points: Iterable[dict], txns: Iterable, close_on: CloseOn | None,
         limit_pct: float) -> tuple[list[Day], list[dict]]:
    """(each valuation from the first with money in the book, the steps whose
    money could not be valued: [{"day", "why"}]). A point whose equity or
    capital_in is not a finite number is left out whole, so the money it showed
    is read at the next one."""
    from core.portfolio import results
    used = [p for p in points if isinstance(p, dict)
            and _finite(p.get("total_equity")) and _finite(p.get("capital_in"))]
    flows = {f.day: f for f in results.capital_flows(used, txns, close_on)}
    line = limit_pct / 100.0
    days: list[Day] = []
    unread: list[dict] = []
    index = peak = 1.0
    previous = low = 0.0
    peak_day = since = None
    for p in results._value_points(used):
        day, equity = p["_day"], float(p["total_equity"])
        if peak_day is None:
            if equity > 0:
                previous, peak_day = equity, day
                days.append(Day(day, 0.0, day, None, 0.0))
            continue
        flow = flows.get(day)
        arrived = flow.amount if flow else 0.0
        if arrived is None:
            unread.append({"day": day.isoformat(), "why": flow.note})
        elif previous > 0 and equity - arrived <= 0:
            unread.append({"day": day.isoformat(),
                           "why": "the money recorded as arriving is all the book holds"})
        elif previous > 0:
            index *= (equity - arrived) / previous
        previous = equity
        if index >= peak * (1 - TOLERANCE):
            peak, peak_day, since, low = max(peak, index), day, None, 0.0
            days.append(Day(day, 0.0, day, None, 0.0))
            continue
        fall = 1 - index / peak
        under = fall < line - TOLERANCE
        if since is None:
            if not under:
                since, low = day, fall
        else:
            low = max(low, fall)
            if under and fall <= low / 2 + TOLERANCE:
                since, low = None, 0.0
        days.append(Day(day, fall, peak_day, since, low))
    return days, unread


def _pct(fall: float) -> float:
    """In percent, rounded down: a fall just under a limit never reads as at it."""
    return math.floor(fall * 10_000 + 1e-5) / 100


def _show(pct: float) -> str:
    shown = math.floor(pct * 10 + 1e-6) / 10
    return f"{shown:.1f}%" if shown else "less than 0.1%"


def _short(day: date) -> str:
    return f"{day.day} {day.strftime('%b')}"


# -- One review day -------------------------------------------------------------------

def _row(days: list[Day], unread: list[dict], *, limit_pct: float, on: bool,
         at_cost: list[str]) -> dict:
    from core.portfolio import plain_words
    now = days[-1]
    deepest = max(days, key=lambda d: d.fall)
    stops = now.since is not None
    fall, low, peak = _pct(now.fall), _pct(now.low), now.peak_day
    limit_text = f"{limit_pct:g}%"
    if not fall:
        why = "book at its peak"
        text = "Your portfolio is at its highest value so far, deposits and withdrawals aside."
    else:
        why = f"book {_show(fall)} below its peak of {_short(peak)}"
        text = (f"Your portfolio is {_show(fall)} below its highest value, of "
                f"{plain_words.day(peak)}.")
        if stops:
            # Past twice the limit, half of the fall is still at the limit or
            # below it: what buying waits for is the limit itself.
            deep = now.low / 2 >= limit_pct / 100 - TOLERANCE
            until = ""
            if now.low > now.fall + TOLERANCE:       # some of it is won back
                why += f", after {_show(low)}"
                until = (f" until it is less than {limit_text} below" if deep else
                         " until half of that fall is recovered")
            why += (f": no new positions{until}" if on else
                    f": a {limit_text} limit would open no new positions{until}")
            back, had = ((f"is less than {limit_text} below that value",
                          f"was less than {limit_text} below that value") if deep else
                         (f"has won back half of its {_show(low)} fall",
                          f"had won back half of its {_show(low)} fall"))
            text += (f" No new stock is bought until it {back}." if on else
                     f" A {limit_text} limit would have held back new stocks until it {had}; "
                     "it is only recorded, and held nothing back.")
        else:
            text += (f" New stocks are held back from {limit_text} below." if on else
                     f" A {limit_text} limit, only recorded, would not have held back new "
                     "stocks.")
    if unread and unread[-1]["day"] == now.day.isoformat():
        text += " Money that arrived could not be valued, so this day's move is left out."
    return {
        "date": now.day.isoformat(), "fall_pct": fall, "peak_day": peak.isoformat(),
        "deepest_pct": _pct(deepest.fall), "deepest_day": deepest.day.isoformat(),
        "limit_pct": limit_pct, "on": on, "stops": stops,
        "since": now.since.isoformat() if stops else None,
        "why": why, "text": text, "unread": unread, "at_cost": at_cost,
    }


def _guarded(user_id: str, day: str, b, read: Callable[[float, bool], dict | None]) -> dict | None:
    """`read(limit, on)`. A failure while the limit is off is a warning and no
    row; while it is on, nothing new opens and the row says so."""
    on = b.loss_limit_pct > 0
    limit_pct = b.loss_limit_pct if on else RECORD_PCT
    if b.loss_limit_error:
        logger.error("[loss_limit] %s: %s", user_id, b.loss_limit_error)
    try:
        return read(limit_pct, on)
    except Exception as exc:
        if not on:
            logger.warning("[loss_limit] %s %s: the book's fall was not read (non-fatal): %s",
                           user_id, day, exc)
            return None
        logger.error("[loss_limit] %s %s: the book's fall was not read, no new positions: %s",
                     user_id, day, exc)
        return {"date": day, "limit_pct": limit_pct, "on": True, "stops": True,
                "error": f"{type(exc).__name__}: {exc}", "why": UNREAD_WHY,
                "text": "How far your portfolio is below its highest value could not be worked "
                        "out, so no new stock is bought today."}


def arrival_closes(store, before: date) -> CloseOn:
    """The closes the holdings added before `before` are valued at, read ahead
    of the portfolio's lock (they may be network reads). The lookup returned
    reads nothing more: what it does not hold raises. Never raises itself."""
    known: dict[tuple[str, date], float] = {}
    try:
        from core.portfolio import results
        fetch = results.stock_close_fn()

        def keep(symbol: str, on: date) -> float:
            known[(symbol, on)] = close = fetch(symbol, on)
            return close
        walk([p for p in store.load_value_history(limit=EVERY)
              if str(p.get("date"))[:10] < before.isoformat()],
             store.load_transactions(limit=EVERY), keep, RECORD_PCT)
    except Exception as exc:
        logger.warning("[loss_limit] %s: closes of earlier arrivals not read (non-fatal): %s",
                       getattr(store, "user_id", "?"), exc)

    def lookup(symbol: str, on: date) -> float:
        return known[(symbol, on)]
    return lookup


def for_run(store, portfolio, closes: dict[str, float], review_date: date, b, *,
            taken_at: str, close_on: CloseOn) -> dict | None:
    """The row of the run for `review_date`, before its trades: the recorded
    valuations up to then and the book at the day's closes. `b` is the
    portfolio's deployment.Breadth; `close_on` is `arrival_closes`'. Changes
    neither `portfolio` nor `closes`. None when there is no money in the book,
    or when the reading failed and no limit is on."""
    from core.portfolio import parking, results
    day = review_date.isoformat()

    def read(limit_pct: float, on: bool) -> dict | None:
        equity = sizing.total_equity(portfolio, closes)
        if not math.isfinite(equity):
            raise ValueError("the book's value is not a number")
        at_cost = sorted(h.symbol for h in parking.positions(portfolio)
                         if h.symbol not in closes)
        points = [p for p in store.load_value_history(limit=EVERY)
                  if str(p.get("date"))[:10] < day]
        txns = store.load_transactions(limit=EVERY)
        arrived = results.arrived_shares(       # FIX-090: as the day's own point will say it
            txns, {h.symbol: h.adj_qty for h in portfolio.holdings}, points)
        points.append({"date": day, "total_equity": equity, "capital_in": portfolio.capital_in,
                       "recorded_at": taken_at, "at_cost": at_cost, "arrived": arrived})
        days, unread = walk(
            points, txns,
            lambda symbol, on_day: (closes[symbol] if on_day == review_date
                                    else close_on(symbol, on_day)), limit_pct)
        if not days:
            return None
        if days[-1].day != review_date:
            raise ValueError("the book's value for the day is not usable")
        return _row(days, unread, limit_pct=limit_pct, on=on, at_cost=at_cost)
    return _guarded(portfolio.user_id, day, b, read)


def at_point(store, point: dict, closes: dict[str, float], b) -> dict | None:
    """The row of a day the autopilot did not run for, from the valuation just
    recorded at `closes`."""
    from core.portfolio import results
    fetch = results.stock_close_fn()

    def read(limit_pct: float, on: bool) -> dict | None:
        points = [p for p in store.load_value_history(limit=EVERY)
                  if str(p.get("date"))[:10] <= point["date"]]
        days, unread = walk(
            points, store.load_transactions(limit=EVERY),
            lambda symbol, day: (closes[symbol] if day.isoformat() == point["date"]
                                 else fetch(symbol, day)), limit_pct)
        if not days or days[-1].day.isoformat() != point["date"]:
            return None
        return _row(days, unread, limit_pct=limit_pct, on=on,
                    at_cost=list(point.get("at_cost") or []))
    return _guarded(store.user_id, point["date"], b, read)


def stop_words(row: dict | None) -> str:
    """Why no new position opens today, "" when the limit is off or not reached."""
    return row["why"] if row and row.get("on") and row.get("stops") else ""


# -- The weekly scorecard -------------------------------------------------------------

def scorecard_block(points: Iterable[dict], txns: Iterable, close_on: CloseOn | None,
                    limit_pct: float) -> dict | None:
    """The fall at the last valuation, the deepest so far and, since the start,
    the review days a limit would have stopped new purchases on with the
    idle-cash purchases made on them. It reads each day's recorded valuation,
    taken after that day's trades, so a day within a trade's charges of the line
    can differ from the digest's own reading. None with no usable valuation."""
    on = limit_pct > 0
    limit_pct = limit_pct if on else RECORD_PCT
    txns = list(txns)
    days, unread = walk(points, txns, close_on, limit_pct)
    if not days:
        return None
    now, deepest = days[-1], max(days, key=lambda d: d.fall)
    stopped = {d.day.isoformat() for d in days if d.since is not None}
    bought = [t for t in txns if t.side == "BUY" and t.verdict == "DEPLOY"
              and str(t.date)[:10] in stopped]
    return {"date": now.day.isoformat(), "fall_pct": _pct(now.fall),
            "peak_day": now.peak_day.isoformat(),
            "deepest_pct": _pct(deepest.fall), "deepest_day": deepest.day.isoformat(),
            "limit_pct": limit_pct, "on": on, "stops": now.since is not None,
            "review_days": len(days), "days_stopped": len(stopped),
            "purchases": len(bought), "purchases_inr": sum(float(t.value) for t in bought),
            "bought": list(dict.fromkeys(t.symbol for t in bought)),
            "unread": [u["day"] for u in unread]}


def scorecard_text(block: dict) -> str:
    when = _short(date.fromisoformat(block["date"]))
    if block["fall_pct"] <= 0:
        text = f"On {when} your portfolio was at its highest value so far"
    else:
        text = (f"On {when} your portfolio was {_show(block['fall_pct'])} below its highest "
                f"value ({_short(date.fromisoformat(block['peak_day']))})")
    text += ", deposits and withdrawals aside."
    if block["deepest_pct"] > block["fall_pct"]:
        text += (f" Its deepest fall so far: {_show(block['deepest_pct'])} "
                 f"({_short(date.fromisoformat(block['deepest_day']))}).")
    n, total = block["days_stopped"], block["review_days"]
    of = f"{n or 'none'} of {total} review day{'' if total == 1 else 's'} since the start"
    text += (f" The {block['limit_pct']:g}% limit is on; by its rule new stocks are held back on "
             f"{of}" if block["on"] else
             f" A {block['limit_pct']:g}% limit, only recorded, would have held back new stocks "
             f"on {of}")
    if block["purchases"]:
        k, names = block["purchases"], block["bought"]
        more = f" and {len(names) - 5} more" if len(names) > 5 else ""
        text += (f". {k} purchase{'' if k == 1 else 's'} worth "
                 f"{sizing.inr(block['purchases_inr'])} fell on those days: "
                 f"{', '.join(names[:5])}{more}")
    text += "."
    if block["unread"]:
        k = len(block["unread"])
        text += (f" The moves of {k} day{'' if k == 1 else 's'} are left out: money that arrived "
                 "could not be valued.")
    return text
