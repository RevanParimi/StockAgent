"""PORT-UI-3: the comparison the Portfolio screen opens with ("are we beating the Nifty?").

Read only: no buy, sell, size, grade or ledger is touched. For each period (1W, 1M, 3M and
since the start) it gives the day-by-day money-weighted return of four lines, every one
starting from the period's first valuation:

- `you`: the portfolio's total equity (cash counted),
- `nifty` and `sensex`: the same deposits, each put into the index at its own day's close,
- `size`: the same deposits in the size indices YARD-1 stores, in the size mix of today's
  holdings (stocks only, so it is the yardstick of the picks, not of the cash).

Each point is the figure `results.vs_nifty` would give for a period that ended that day:
(value - value at the start - deposits since) / (value at the start + deposits since).
A deposit is therefore never read as growth, and the last point of a line is the figure
in the matrix and the one `results.vs_nifty` gives for the same dates (a test holds all
three together). A day a line cannot be told leaves a gap (None), never a carried or
flat value; a line whose last point is missing reads unavailable with its reason.

A period longer than the book's history is unavailable ("younger"): a ten-session-old book
does not claim a month.
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Callable, Iterable

from core.portfolio import period_view, results

logger = logging.getLogger(__name__)

# Value points per period, as the chips of the old screen counted them (a period of n points
# runs from the n-th last point to the last). None: from the first deposit.
PERIODS: dict[str, int | None] = {"1W": 5, "1M": 22, "3M": 66, "Start": None}
LINES = ("you", "nifty", "sensex", "size")


class _Gap(Exception):
    """A point of a line that cannot be told; the message is the reason."""


def _pct(value: float, start_value: float, inside: float) -> float:
    base = start_value + inside
    if base <= 0:
        raise _Gap("no money invested yet")
    return (value - start_value - inside) / base * 100.0


def _index_pct(flows: list, close_on: Callable[[date], float], name: str,
               start: date | None, day: date, inside: float, unvalued_before: bool) -> float:
    """One index line's figure for the period start..day, the same arithmetic as vs_nifty."""
    try:
        if unvalued_before:
            # The index's units are unknown but constant over the period: its own move.
            return (float(close_on(day)) / float(close_on(start)) - 1.0) * 100.0
        start_value = results.nifty_equivalent(flows, close_on, start) if start else 0.0
        value = results.nifty_equivalent(flows, close_on, day)
    except Exception as exc:
        logger.debug("[compare_view] %s: %s", name, exc)
        raise _Gap(f"no {name} close for a needed day") from exc
    return _pct(value, start_value, inside)


class _Ctx:
    """What every line needs for one period: the points, the deposits, the start, the sources."""

    def __init__(self, flows, start, start_equity, sources, size_mix, size_closes, size_reason):
        self.flows = flows
        self.valued = [f for f in flows if f.amount is not None]
        self.start = start
        self.start_equity = start_equity
        self.sources = sources
        self.size_mix = size_mix
        self.size_closes = size_closes
        self.size_reason = size_reason

    def figure(self, key: str, pt: dict) -> float:
        """The line's figure for the period start..pt's day, or raise _Gap with the reason."""
        day = pt["_day"]
        inside_flows = [f for f in self.flows
                        if (self.start is None or f.day > self.start) and f.day <= day]
        unvalued = any(f.amount is None for f in self.flows if f.day <= day)
        # vs_nifty: an unvalued deposit makes the figure unavailable when it falls in the
        # period (or the period starts at the first deposit); before a period with no flow in
        # it the index sides are still known (their units are constant).
        blocked = unvalued and (self.start is None or bool(inside_flows))
        if blocked:
            raise _Gap("a deposit could not be valued")
        if key == "size" and unvalued:
            # the size mix weighs every deposit, so one that could not be valued (even before
            # the period) leaves the line unknown, as period_view.yardstick does
            raise _Gap("a deposit could not be valued")
        inside = sum(f.amount for f in inside_flows if f.amount is not None)
        if key == "you":
            return _pct(float(pt["total_equity"]), self.start_equity, inside)
        if key == "size":
            return self._size(day, inside)
        close_on, name = self.sources[key]
        if close_on is None:
            raise _Gap(f"no {name} series")
        return _index_pct(self.flows, close_on, name, self.start, day, inside, unvalued)

    def _size(self, day: date, inside: float) -> float:
        if self.size_mix is None or self.size_closes is None:
            raise _Gap(self.size_reason or "the size index lists are not stored yet")
        if not self.size_mix:
            raise _Gap("no holdings to size")
        deposits = [f for f in self.valued if f.day <= day]
        d_iso = day.isoformat()
        s_iso = self.start.isoformat() if self.start else d_iso
        start_value = 0.0
        if self.start is not None:
            start_value, err = period_view.size_equivalent(
                self.size_mix, self.size_closes, deposits, s_iso, s_iso, d_iso)
            if err:
                raise _Gap(err["reason"])
        value, err = period_view.size_equivalent(
            self.size_mix, self.size_closes, deposits, d_iso, s_iso, d_iso)
        if err:
            raise _Gap(err["reason"])
        return _pct(value, start_value, inside)


def _line_points(pts: list[dict], ctx: _Ctx, i0: int | None) -> tuple[dict, dict]:
    """({key: [figure or None per point from i0]}, {key: why its last gap})."""
    out: dict[str, list] = {k: [] for k in LINES}
    why: dict[str, str] = {}
    for t in range(i0 if i0 is not None else 0, len(pts)):
        for key in LINES:
            if t == i0:
                out[key].append(0.0)        # every line starts at 0% on the period's first valuation
                continue
            try:
                out[key].append(round(ctx.figure(key, pts[t]), 4))
            except _Gap as gap:
                out[key].append(None)
                why[key] = str(gap)         # the last gap: what leaves the last point unavailable
    return out, why


def build(points: Iterable[dict], flows: Iterable, *,
          nifty_close_on: Callable[[date], float] | None,
          sensex_close_on: Callable[[date], float] | None,
          holdings: Iterable = (), lists: dict | None = None, closes: dict | None = None,
          periods: dict[str, int | None] | None = None) -> dict:
    """The /portfolio/performance `compare` body: {"periods": {name: period}, "matrix": ...}.

    A period: {"available": True, "from", "to", "dates": [ISO day per point], "lines":
    {key: {"available", "pct": [..], "reason"}}, "gaps": {key: [points ahead of that line]}}
    or {"available": False, "reason"}. `matrix[key][name]` is the last point of the line,
    with `gap_points` (you minus the line; None for `you`)."""
    periods = PERIODS if periods is None else periods
    pts = results._value_points(points)
    flows = sorted(flows, key=lambda f: f.day)
    size_mix = size_closes = None
    size_reason = None
    if lists is None:
        size_reason = "the size index lists are not stored yet"
    else:
        try:
            size_mix = period_view.size_mix(holdings, lists)
            size_closes = closes or {}
        except Exception as exc:
            logger.warning("[compare_view] size mix failed (non-fatal): %s", exc)
            size_reason = "the size index could not be read"
    out_periods: dict[str, dict] = {}
    for name, n in periods.items():
        if not pts:
            out_periods[name] = {"available": False, "reason": "no valuation recorded yet"}
            continue
        if n is None:
            i0 = None
            if len(pts) < 2:
                out_periods[name] = {"available": False, "reason": "not enough valuations yet"}
                continue
        else:
            if len(pts) < n:
                out_periods[name] = {"available": False, "reason": "younger"}
                continue
            i0 = len(pts) - n
        start_pt = pts[i0] if i0 is not None else None
        ctx = _Ctx(flows, start_pt["_day"] if start_pt else None,
                   float(start_pt["total_equity"]) if start_pt else 0.0,
                   {"nifty": (nifty_close_on, "Nifty 50"), "sensex": (sensex_close_on, "Sensex")},
                   size_mix, size_closes, size_reason)
        series_by_key, why = _line_points(pts, ctx, i0)
        first = i0 if i0 is not None else 0
        dates = [p["_day"].isoformat() for p in pts[first:]]
        lines, gaps = {}, {}
        for key in LINES:
            series = series_by_key[key]
            ok = bool(series) and series[-1] is not None
            lines[key] = {"available": ok, "pct": series,
                          "reason": None if ok else why.get(key, "unavailable")}
        for key in LINES:
            if key == "you":
                continue
            gaps[key] = [None if (a is None or b is None) else round(a - b, 4)
                         for a, b in zip(lines["you"]["pct"], lines[key]["pct"])]
        out_periods[name] = {"available": True, "from": dates[0], "to": dates[-1],
                             "dates": dates, "lines": lines, "gaps": gaps}
    matrix: dict[str, dict] = {k: {} for k in LINES}
    for name, per in out_periods.items():
        for key in LINES:
            if not per.get("available"):
                matrix[key][name] = {"available": False, "reason": per.get("reason")}
                continue
            line = per["lines"][key]
            if not line["available"]:
                matrix[key][name] = {"available": False, "reason": line["reason"]}
                continue
            cell = {"available": True, "pct": line["pct"][-1], "gap_points": None}
            if key != "you":
                cell["gap_points"] = per["gaps"][key][-1]
            matrix[key][name] = cell
    return {"periods": out_periods, "matrix": matrix, "lines": list(LINES)}
