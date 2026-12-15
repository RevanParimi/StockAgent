"""PORT-UI-4: "are the newer picks better than the Nifty?" (every buy, by the month it was made).

Read only: no buy, sell, size, grade or ledger is touched. A *pick* is a stock the autopilot
bought (the index sleeve and the holdings someone added by hand are not picks). Each pick is
followed through the ledger, oldest shares sold first, to what it brought back: its sales after
their charges, its share of the dividends, and the shares still held at the last settled close.
Against it stands the same money (the buy and its charges) in the Nifty 50 over the same days:
each part until the day it was sold, the rest until the day of the close it is valued at.

Sold stocks stay in. A pick that cannot be valued is named with its reason and left out of both
sides of every total. The verdict speaks only once MIN_BUYS picks have had MIN_SESSIONS sessions
since they were bought, and reads only those picks.

The record page (PR-020) reads the same `build`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Iterable, Mapping

from core.portfolio import costs, parking, results

logger = logging.getLogger(__name__)

MIN_BUYS = 30
MIN_SESSIONS = 30
LEVEL_POINTS = 0.05              # a gap that rounds to 0.0 points on the screen
_EPS = 1e-9

NO_PRICE = "no recent price"
NO_PRICE_SINCE = "no price since it was bought"
NO_NIFTY = "no Nifty 50 price for a needed day"
NO_END = "the trade record does not show how it ended"


@dataclass
class _Buy:
    symbol: str
    day: date
    money: float                                        # the buy and its charges
    back: float = 0.0                                   # sales after charges, dividends, open value
    exits: list = field(default_factory=list)           # (day, share of `money`)
    last_sale: date | None = None
    held: bool = False
    priced_on: date | None = None                       # set when the close is older than as_of
    reason: str | None = None


@dataclass
class _Part:
    """Shares of one purchase still held. `buy` is None for shares that are not a pick."""
    day: date
    qty: float
    share: float                 # the share of the purchase's money these shares carry
    buy: _Buy | None


def _fit(parts: list[_Part], held: float) -> None:
    """Bring the parts to the `held` shares the ledger says there are. A difference is a split or
    bonus since the last row; with no part on record they are shares from before the ledger,
    which are sold first and belong to no pick."""
    on_record = sum(p.qty for p in parts)
    if abs(held - on_record) <= _EPS:
        return
    if on_record <= _EPS:
        parts[:] = [_Part(date.min, held, 0.0, None)] if held > _EPS else []
        return
    for p in parts:
        p.qty *= held / on_record


def _orphan(parts: Iterable[_Part]) -> None:
    for p in parts:
        if p.buy is not None:
            p.buy.reason = p.buy.reason or NO_END


def _sell(parts: list[_Part], t, day: date) -> None:
    qty = float(t.qty)
    charges = costs.costs_of(t)
    proceeds = float(t.value) - (float(charges.total) if charges else 0.0)
    parts.sort(key=lambda p: p.day)
    left = qty
    while left > _EPS and parts:
        p = parts[0]
        taken = min(p.qty, left)
        whole = p.qty - taken <= _EPS
        share = p.share if whole else p.share * taken / p.qty
        if p.buy is not None:
            p.buy.back += proceeds * taken / qty
            p.buy.exits.append((day, share))
            p.buy.last_sale = max(p.buy.last_sale or day, day)
        if whole:
            parts.pop(0)
        else:
            p.qty -= taken
            p.share -= share
        left -= taken


def _walk(txns: Iterable, moves: Iterable) -> tuple[list[_Buy], dict[str, list[_Part]]]:
    buys: list[_Buy] = []
    lots: dict[str, list[_Part]] = {}
    for t in costs.as_written(parking.stock_trades(txns), moves):
        if isinstance(t, costs.IdentityMove):
            old = lots.pop(t.symbol, [])
            for symbol, ratio, cost_share in (t.successors if old else ()):
                lots.setdefault(symbol, []).extend(
                    _Part(p.day, p.qty * ratio, p.share * cost_share, p.buy) for p in old)
            continue
        day, qty, after = date.fromisoformat(str(t.date)[:10]), float(t.qty), float(t.holding_qty_after)
        if t.side == "DIV":
            parts = lots.get(t.symbol, [])
            _fit(parts, after)
            total = sum(p.qty for p in parts)
            for p in parts:
                if p.buy is not None and total > _EPS:
                    p.buy.back += float(t.value) * p.qty / total
        elif t.side == "BUY":
            parts = lots.setdefault(t.symbol, [])
            if after - qty <= _EPS:                  # nothing was held: a new position
                _orphan(parts)
                parts.clear()
            else:
                _fit(parts, after - qty)
            buy = None
            if t.source == "autopilot" and qty > 0:
                c = costs.costs_of(t)
                buy = _Buy(t.symbol, day, float(t.value) + (float(c.total) if c else 0.0))
                buys.append(buy)
            if qty > 0:
                parts.append(_Part(day, qty, 1.0, buy))
        elif t.side == "SELL" and qty > 0:
            parts = lots.setdefault(t.symbol, [])
            _fit(parts, qty + after)
            _sell(parts, t, day)
    return buys, lots


def _mark_open(lots: Mapping[str, list], holdings: Mapping[str, float],
               marks: Mapping[str, tuple | None], as_of: date) -> None:
    for symbol, parts in lots.items():
        held = float(holdings.get(symbol) or 0.0)
        if held <= _EPS:
            _orphan(parts)
            continue
        _fit(parts, held)
        mark = marks.get(symbol)
        # An old close still counts (the Nifty stops on the same day): leaving out a stock that
        # has not traded would leave out the likely losers.
        usable = mark is not None and mark[0] and mark[0] > 0 and mark[1] is not None
        for p in parts:
            if p.buy is None:
                continue
            p.buy.held = True
            if not usable:
                p.buy.reason = p.buy.reason or NO_PRICE
            elif mark[1] < p.buy.day:
                p.buy.reason = p.buy.reason or NO_PRICE_SINCE
            else:
                if mark[1] < as_of:
                    p.buy.priced_on = mark[1]
                p.buy.back += p.qty * float(mark[0])
                p.buy.exits.append((mark[1], p.share))


def _nifty_value(buy: _Buy, close_on: Callable[[date], float]) -> float | None:
    try:
        return sum(results.nifty_equivalent([(buy.day, buy.money * share)], close_on, day)
                   for day, share in buy.exits)
    except Exception as exc:
        logger.debug("[buys_view] no Nifty close for %s bought %s: %s", buy.symbol, buy.day, exc)
        return None


def _figures(rows: list[dict]) -> dict:
    """Money-weighted result of the priced rows, the Nifty's, and the points between them."""
    money = sum(r["_money"] for r in rows)
    if money <= 0:
        return {"pct": None, "nifty_pct": None, "gap": None}
    pct = (sum(r["_back"] for r in rows) / money - 1.0) * 100.0
    nifty = (sum(r["_nifty"] for r in rows) / money - 1.0) * 100.0
    return {"pct": round(pct, 2), "nifty_pct": round(nifty, 2), "gap": round(pct - nifty, 2)}


def _row(buy: _Buy, close_on, as_of: date) -> dict:
    reason, nifty = buy.reason, None
    if reason is None:
        covered = sum(share for _, share in buy.exits)
        # nifty_equivalent ignores money put in after its end day, so a part that ends before
        # the buy would read as the Nifty at -100%
        if buy.money <= 0 or abs(covered - 1.0) > 1e-6 or any(d < buy.day for d, _ in buy.exits):
            reason = NO_END
        else:
            nifty = _nifty_value(buy, close_on)
            if nifty is None:
                reason = NO_NIFTY
    if buy.held:
        status = "part sold" if buy.last_sale else "held"
    else:
        status = "sold" if buy.last_sale and reason != NO_END else "unknown"
    out = {"symbol": buy.symbol, "bought": buy.day.isoformat(), "status": status,
           "sold_on": buy.last_sale.isoformat() if status == "sold" else None,
           "matured": results.sessions_held(buy.day, as_of) >= MIN_SESSIONS,
           "priced_on": buy.priced_on.isoformat() if buy.priced_on and reason is None else None,
           "pct": None, "nifty_pct": None, "gap": None, "reason": reason}
    if reason is None:
        out.update(_money=buy.money, _back=buy.back, _nifty=nifty)
        out.update(_figures([out]))
    return out


def _verdict(rows: list[dict]) -> dict:
    old = [r for r in rows if r["matured"] and r["reason"] is None]
    out = {"state": "too_early", "matured": len(old), "needed": MIN_BUYS,
           "left_out": sum(1 for r in rows if r["matured"] and r["reason"] is not None),
           "sessions": MIN_SESSIONS, "pct": None, "nifty_pct": None, "gap": None}
    if rows and all(r["reason"] is not None for r in rows) and any(
            r["reason"] == NO_NIFTY for r in rows):
        out["state"] = "unavailable"
        return out
    if len(old) < MIN_BUYS:
        return out
    out.update(_figures(old))
    gap = out["gap"]
    out["state"] = "level" if abs(gap) < LEVEL_POINTS else "ahead" if gap > 0 else "behind"
    return out


def build(txns: Iterable, *, holdings: Mapping[str, float], marks: Mapping[str, tuple | None],
          as_of: date, nifty_close_on: Callable[[date], float], moves: Iterable = ()) -> dict:
    """Every pick by the month it was bought, newest month first.

    `holdings` is {symbol: shares held now}; `marks` is {symbol: (close, the close's own day)},
    None or absent where there is no close; `as_of` is the last settled session."""
    buys, lots = _walk(txns, moves)
    _mark_open(lots, holdings, marks, as_of)
    rows = [_row(b, nifty_close_on, as_of) for b in buys]
    months: list[dict] = []
    for key in sorted({r["bought"][:7] for r in rows}, reverse=True):
        mine = sorted((r for r in rows if r["bought"][:7] == key),
                      key=lambda r: (r["bought"], r["symbol"]), reverse=True)
        priced = [r for r in mine if r["reason"] is None]
        months.append({"month": key, "n": len(mine), "unpriced": len(mine) - len(priced),
                       "sold": sum(1 for r in mine if r["status"] == "sold"),
                       "ahead": sum(1 for r in priced if r["gap"] > 0),
                       "matured": sum(1 for r in priced if r["matured"]),
                       **_figures(priced), "buys": mine})
    verdict = _verdict(rows)
    for r in rows:
        for k in ("_money", "_back", "_nifty"):
            r.pop(k, None)
    return {"as_of": as_of.isoformat(), "benchmark": "Nifty 50", "n": len(rows),
            "unpriced": sum(1 for r in rows if r["reason"] is not None),
            "verdict": verdict, "months": months}
