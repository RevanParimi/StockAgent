"""
PR-020: the record on one page.

`build_record` gathers, for one account, what the weekly scorecard and the
portfolio screen already work out, up to the day asked. **Nothing is worked out
a second way**: the money against the Nifty is `results.vs_nifty` on
`results.capital_flows`, the trades are `results.closed_trades`, the worst fall
is `loss_limit.walk`, costs and tax are `costs`, the prices that could be had
are `executable`, the ideas and the conviction check are `core/audit/ideas`,
and the breadth over time is what each week's stored scorecard row recorded.
For the same ledger and the same last day, a figure here is the scorecard's.

It reads nothing and writes nothing itself: the route hands it the account's
rows. A figure that cannot be worked out says why; none is filled in.

The record starts on RECORD_FROM for the owner's account (the first day the
rules that put idle cash to work acted) and at the first deposit for any other.
The whole-life figures stand beside the period's, so the start date hides
nothing.
"""
from __future__ import annotations

import logging
from calendar import monthrange
from datetime import date, timedelta
from typing import Callable, Iterable

from core.audit.ideas import MIN_N, TOO_FEW, conviction_line, idea_block, idea_line
from core.portfolio import costs, explain, loss_limit, parking, plain_words, results

logger = logging.getLogger(__name__)

RECORD_FROM = date(2026, 11, 16)       # deployment's first run (PR-014)
IDEA_HORIZON_TD = results.IDEA_LINE_TD
NO_REASON = "No reason was recorded."


def _day(value) -> date | None:
    return results._day(value)


def _months(first: date, last: date) -> list[tuple[date, date]]:
    """(first day, last day) of each month from `first` to `last`, both cut to them."""
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        out.append((max(date(y, m, 1), first), min(date(y, m, monthrange(y, m)[1]), last)))
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return out


def _money(points: list[dict], flows, close_on, *, start: date | None, end: date) -> dict:
    """results.vs_nifty over [start, end], with `n`, the valuations after the one
    it starts from. With no valuation before `start` the money starts at the
    first deposit, and the figure says so."""
    out = results.vs_nifty(points, close_on, end=end, start=start, flows=flows)
    if start is not None and out.get("reason") == "younger":
        start = None
        out = results.vs_nifty(points, close_on, end=end, flows=flows)
    if out["available"]:
        after = results._day(out["from"])
    else:
        after = start - timedelta(days=1) if start else None
    n = sum(1 for p in results._value_points(points)
            if (after is None or p["_day"] > after) and p["_day"] <= end)
    return {**out, "n": n}


def _worst(points: list[dict], txns: list, stock_close_on) -> dict:
    """The deepest fall of the book from a peak, money added or taken aside
    (loss_limit.walk: the scorecard's measure)."""
    try:
        days, unread = loss_limit.walk(points, txns, stock_close_on, loss_limit.RECORD_PCT)
    except Exception as exc:
        logger.warning("[record] worst fall not worked out: %s", exc)
        return {"available": False, "reason": "it could not be worked out"}
    if len(days) < 2:
        return {"available": False, "reason": "fewer than two valuations with money in them"}
    deepest = max(days, key=lambda d: d.fall)
    def printed(fall: float) -> str | None:       # as the scorecard prints it
        pct = loss_limit._pct(fall)
        return loss_limit._show(pct) if pct else None
    return {"available": True, "fall_pct": loss_limit._pct(deepest.fall),
            "fall_text": printed(deepest.fall), "now_text": printed(days[-1].fall),
            "peak_day": deepest.peak_day.isoformat() if deepest.fall else None,
            "day": deepest.day.isoformat() if deepest.fall else None,
            "now_pct": loss_limit._pct(days[-1].fall),
            "from": days[0].day.isoformat(), "to": days[-1].day.isoformat(),
            "valuations": len(days), "unread": len(unread)}


def _breadth_over_time(scorecards: Iterable[dict], points: list[dict], holdings: int | None,
                       start: date, end: date) -> list[dict]:
    """Holdings and the invested share as each week's stored scorecard row recorded
    them, then the latest valuation's where no week recorded that day (today's
    holdings are not what was held then). One row a valuation date."""
    found: dict[str, dict] = {}
    for row in scorecards:
        b = row.get("breadth") if isinstance(row, dict) else None
        day = _day((b or {}).get("as_of"))
        if day is not None and start <= day <= end:
            found[day.isoformat()] = b
    now = results.breadth(points, holdings, end)
    if now["as_of"] and _day(now["as_of"]) >= start:
        found.setdefault(now["as_of"], now)
    return [{"date": k, "holdings": b.get("holdings"), "invested_pct": b.get("invested_pct"),
             "parked_pct": b.get("parked_pct")} for k, b in sorted(found.items())]


def opening_buys(txns: Iterable, bought_on: dict[str, str]) -> dict[str, object]:
    """{symbol: the BUY that opened the position still held}: since the symbol was
    last flat, the first BUY dated on the holding's own `bought_on`. None carrying
    that date (a renamed stock) leaves the symbol out."""
    open_buys: dict[str, object] = {}
    for t in results._in_order(txns):
        if t.side == "BUY" and t.date == bought_on.get(t.symbol):
            open_buys.setdefault(t.symbol, t)
        elif t.side == "SELL" and float(t.holding_qty_after or 0.0) <= results._FLAT_QTY:
            open_buys.pop(t.symbol, None)
    return open_buys


def reason_line(case, plain: dict | None, buy) -> str:
    """One line for why a position is held: its investment case's own words
    (PR-005), else the plain "why" of the trade that opened it (PR-007), else
    the reason the ledger kept with that trade. `buy` is None when the ledger has
    no buy of this holding: a renamed stock, or one held from before it."""
    if case is not None and (first := explain._plain_first(case.one_line)):
        return first
    if plain and plain.get("why"):
        return plain["why"]
    if buy is None:
        return NO_REASON
    if buy.source in ("manual", "seed"):
        return "Your own holding."
    return plain_words.first_sentence(buy.reason) or NO_REASON


def _conviction(scorecards: Iterable[dict], end: date) -> dict | None:
    """The newest stored conviction check of a week that ended by `end`."""
    found = [r for r in scorecards
             if isinstance(r, dict) and isinstance(r.get("conviction_check"), dict)
             and (_day(r.get("week_end")) or date.max) <= end]
    if not found:
        return None
    row = max(found, key=lambda r: str(r.get("week_end")))
    try:
        return {"week_end": row["week_end"], "line": conviction_line(row["conviction_check"])}
    except Exception as exc:
        logger.warning("[record] stored conviction check not readable: %s", exc)
        return None


def build_record(*, txns: Iterable, points: Iterable[dict], audit_rows: Iterable | None,
                 scorecards: Iterable[dict], executable_rows: Iterable[dict],
                 positions: list[dict], close_on: Callable[[date], float],
                 stock_close_on: Callable[[str, date], float] | None, today: date,
                 record_from: date | None = None, moves=(), cash: bool = True) -> dict:
    """The record up to `today`. `positions` are the open holdings, already
    marked: {symbol, qty, bought_on, pnl_pct, close_on_date, reason}.
    `audit_rows` is None for an account that keeps no idea grades. `cash` is
    False without cash accounting: then no deposit or sale is on record."""
    txns = [t for t in txns if (_day(t.date) or date.max) <= today]
    points = [p for p in points if (_day(p.get("date")) or date.max) <= today]
    scorecards = list(scorecards)
    valued = results._value_points(points)
    picks = parking.stock_trades(txns)
    flows = results.capital_flows(points, txns, stock_close_on)
    first_deposit = next((f.day for f in flows if f.amount is None or f.amount > 0), None)
    start = record_from or first_deposit or (valued[0]["_day"] if valued else today)
    last_valuation = valued[-1]["_day"] if valued else None

    money: dict = {"since_first_deposit": _money(points, flows, close_on, start=None, end=today),
                   "period": _money(points, flows, close_on, start=start, end=today),
                   "months": []}
    if last_valuation is not None and last_valuation >= start:
        for first, last in _months(start, last_valuation):
            money["months"].append({"month": first.strftime("%Y-%m"),
                                    "from": first.isoformat(), "to": last.isoformat(),
                                    "vs": _money(points, flows, close_on, start=first, end=last)})

    # The period's fall starts from the valuation the period starts from.
    before = [p for p in valued if p["_day"] < start]
    window = before[-1:] + [p for p in valued if p["_day"] >= start]
    worst = {"period": _worst(window, txns, stock_close_on),
             "all": _worst(points, txns, stock_close_on)}

    trades = results.closed_trades(picks)
    closed = costs_paid = tax = None
    if cash:
        closed = {"period": results.results_by_reason(trades, start, today),
                  "all": results.results_by_reason(trades, None, today)}
        costs_paid = costs.cost_summary(txns, moves=moves)
        tax = costs.tax_estimate(txns, moves=moves)

    executable = None
    if cash:
        from core.portfolio import executable as ex
        block = ex.scorecard_block(txns, executable_rows, end=today,
                                   since_start=money["since_first_deposit"])
        executable = {**block, "line": ex.line_text(results._rounded(block))}

    ideas = None
    if audit_rows is not None:
        audit_rows = list(audit_rows)
        block = idea_block(audit_rows, (IDEA_HORIZON_TD,), as_of=today)
        # Rounded first, as the scorecard's row is: the same line to the digit.
        ideas = {"line": idea_line(results._rounded(block), IDEA_HORIZON_TD),
                 "conviction": _conviction(scorecards, today)}

    return results._rounded({
        "paper": True,
        # Below this many valuations or closed trades the screen says so.
        "min_n": MIN_N,
        "too_few": TOO_FEW,
        "from": start.isoformat(),
        "to": today.isoformat(),
        "valued_to": last_valuation.isoformat() if last_valuation else None,
        "first_deposit": first_deposit.isoformat() if first_deposit else None,
        "vs_nifty": money,
        "worst_fall": worst,
        "breadth": _breadth_over_time(scorecards, points, len(positions), start, today),
        "closed_trades": closed,
        "costs": costs_paid,
        "sales": sum(1 for t in txns if t.side == "SELL") if cash else None,
        "tax_estimate": tax,
        "executable": executable,
        "ideas": ideas,
        "positions": positions,
        "cash_accounting": cash,
    })
