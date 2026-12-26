"""
One sizing and entry rule for every autopilot buy (SA-050).

Weights are measured against **total equity**: every holding at its mark, the
units parked in the index (FLOOR-1, core/portfolio/parking.py) and deployable
cash. A holding without a mark is valued at its adjusted cost, as
the value history does. Measuring against the holdings alone made a ₹1.3 L
position in a ₹10 L portfolio that is 81% cash read as 72.9%, so ADD could
never fire and every review noted a concentration that was not there.

A buy paid from cash moves money from cash into a holding, so it leaves total
equity unchanged but for its charges (SA-048, about 0.12% of the value). The
room under a cap after the trade is therefore `cap × equity − current value`,
in rupees; the cash floor is kept after the charges.

Every autopilot buy (ADD, SWITCH and idle-cash deployment) goes through
`size_buy`: the position at most `advisor.max_position_pct`, its sector at
most `advisor.max_sector_pct`, and the cash floor kept. A buy that opens a
position must also pass `entry_check` against its shelf idea's band and
`surveillance_issue` against NSE's daily surveillance report.

Pure: no I/O, no clock, no settings reads beyond the caps.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from core.config import settings


def inr(x: float) -> str:
    """₹ with Indian digit grouping, whole rupees: ₹1,27,140."""
    n = int(round(x))
    sign, s = ("-" if n < 0 else ""), str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups + [tail])
    return f"{sign}₹{s}"


def _price(x: float) -> str:
    """A share price: ₹1,911 or ₹330.15."""
    return f"₹{x:,.0f}" if round(x, 2) == round(x) else f"₹{x:,.2f}"


def marked_value(holding, marks: dict[str, float]) -> float:
    """Adjusted quantity at the mark, or at adjusted cost when there is none."""
    return holding.adj_qty * marks.get(holding.symbol, holding.adj_avg_price)


def holdings_value(portfolio, marks: dict[str, float]) -> float:
    return sum(marked_value(h, marks) for h in portfolio.holdings)


def parked_value(portfolio, marks: dict[str, float]) -> float:
    """FLOOR-1: the units parked in the index (core/portfolio/parking.py) at
    their mark, or at their adjusted cost; 0 when none are held."""
    p = getattr(portfolio, "parked", None)
    return marked_value(p, marks) if p is not None and p.adj_qty > 0 else 0.0


def total_equity(portfolio, marks: dict[str, float]) -> float:
    """Holdings at their marks, the units parked in the index (FLOOR-1) and
    deployable cash (none when cash is off)."""
    return (holdings_value(portfolio, marks) + parked_value(portfolio, marks)
            + (portfolio.cash_deployable or 0.0))


@dataclass(frozen=True)
class Weights:
    """Shares of total equity, in percent."""
    equity: float
    position_pct: dict[str, float]
    sector_pct: dict[str, float]
    cash_pct: float | None          # None when cash accounting is off
    parked_pct: float = 0.0         # FLOOR-1: the units parked in the index


def weights(portfolio, marks: dict[str, float]) -> Weights:
    equity = total_equity(portfolio, marks)
    position: dict[str, float] = {}
    sector: dict[str, float] = {}
    if equity > 0:
        for h in portfolio.holdings:
            pct = marked_value(h, marks) / equity * 100.0
            position[h.symbol] = position.get(h.symbol, 0.0) + pct
            sector[h.sector] = sector.get(h.sector, 0.0) + pct
    cash = portfolio.cash_deployable
    cash_pct = (cash / equity * 100.0 if equity > 0 else 0.0) if cash is not None else None
    parked = parked_value(portfolio, marks)
    return Weights(equity=equity, position_pct=position, sector_pct=sector, cash_pct=cash_pct,
                   parked_pct=parked / equity * 100.0 if equity > 0 else 0.0)


def position_cap_pct() -> float:
    return float(settings.ADVISOR_MAX_POSITION_PCT)


def sector_cap_pct() -> float:
    return float(settings.ADVISOR_MAX_SECTOR_PCT)


# ---------------------------------------------------------------------------
# Sizing
# ---------------------------------------------------------------------------

def whole_shares(budget: float, price: float) -> float:
    """Whole shares of `price` that `budget` pays for, counted in paisa, so a
    budget of an exact number of shares buys all of them. An ADD of 144
    shares at ₹6,358.80 (a 25% tranche) asks for ₹2,28,916.80, exactly 36
    shares; in floating point 36 × 6358.8 is 228916.80000000002, more than
    the budget, and a rupee comparison bought 35. The budget is floored to
    the paisa, so the shares never cost more than it (a price with more than
    two decimals is checked again in rupees)."""
    if price <= 0 or budget <= 0:
        return 0.0
    qty = math.floor(round(budget * 100, 4)) // max(1, round(price * 100))
    while qty > 0 and qty * price > budget + 1e-6:
        qty -= 1
    return float(qty)


@dataclass(frozen=True)
class BuySize:
    qty: float              # whole shares; 0 = no buy
    wanted: float           # rupees asked for (sale proceeds, or the ADD tranche)
    budget: float           # rupees the rule allows (never negative)
    binding: str            # "" when the request itself was the limit; else
                            # "position cap" | "sector cap" | "cash floor"
    limit: str              # that limit in words ("the 10% position cap"); "" for none


def size_buy(portfolio, marks: dict[str, float], *, symbol: str, sector: str,
             price: float, wanted: float, floor_cash: float,
             charge: Callable[[float], float] | None = None,
             spare: float = 0.0) -> BuySize:
    """
    How many whole shares of `symbol` (in `sector`) at `price` one autopilot
    buy may take when it asks for `wanted` rupees.

    After the trade the position is at most the position cap and the sector
    at most the sector cap, both of total equity, and cash stays at or above
    `floor_cash`; when `charge` (trade value -> its charges, SA-048) is given,
    all three hold after the buy's charges. The tightest limit wins; on a tie
    the order is the request, then position cap, sector cap, cash floor.
    `spare` (FLOOR-1) is cash the buy may raise first by selling units parked
    in the index (parking.sellable), counted as cash: a plan, sized again on
    the cash held once they are sold.
    """
    equity = total_equity(portfolio, marks)
    position = sum(marked_value(h, marks) for h in portfolio.holdings if h.symbol == symbol)
    in_sector = sum(marked_value(h, marks) for h in portfolio.holdings if h.sector == sector)
    pos_cap, sec_cap = position_cap_pct(), sector_cap_pct()
    limits = [
        ("", wanted),
        ("position cap", pos_cap / 100.0 * equity - position),
        ("sector cap", sec_cap / 100.0 * equity - in_sector),
        ("cash floor", (portfolio.cash_deployable or 0.0) + spare - floor_cash),
    ]
    binding, room = min(limits, key=lambda kv: kv[1])   # min keeps the first on ties
    budget = max(0.0, room)
    qty = whole_shares(budget, price)
    if charge is not None:
        # The charges come out of cash and so out of equity: re-check each
        # limit after them, a share at a time (they are about 0.12% of value).
        cash = (portfolio.cash_deployable or 0.0) + spare
        while qty > 0:
            spend = qty * price
            fee = charge(round(spend, 2))
            after = equity - fee
            over = ("cash floor" if cash - spend - fee < floor_cash else
                    "position cap" if position + spend > pos_cap / 100.0 * after + 1e-6 else
                    "sector cap" if in_sector + spend > sec_cap / 100.0 * after + 1e-6 else "")
            if not over:
                break
            qty -= 1.0
            binding = over
    limit = {
        "": "",
        "position cap": f"the {pos_cap:g}% position cap",
        "sector cap": f"the {sec_cap:g}% cap on {sector or 'its sector'}",
        "cash floor": f"the {inr(floor_cash)} cash floor",
    }[binding]
    return BuySize(qty=qty, wanted=wanted, budget=budget, binding=binding, limit=limit)


def capped_note(size: BuySize, price: float, what: str) -> str:
    """'capped by the 10% position cap: ₹1,27,360 of the ₹2,27,000 proceeds
    stay in cash' — empty when nothing but the request limited the buy."""
    if not size.binding:
        return ""
    left = max(0.0, size.wanted - size.qty * price)
    return f"capped by {size.limit}: {inr(left)} of the {inr(size.wanted)} {what} stay in cash"


def under_one_share_note(size: BuySize, price: float, what: str) -> str:
    """Why a buy came to less than one share."""
    if size.binding:
        return f"{size.limit} leaves room for less than one share at {_price(price)}"
    return f"{inr(size.wanted)} of {what} is less than one share at {_price(price)}"


# ---------------------------------------------------------------------------
# Entry rule
# ---------------------------------------------------------------------------

def _band(lo: float, hi: float) -> str:
    return f"{_price(lo)}–{_price(hi)}" if lo > 0 else f"up to {_price(hi)}"


def entry_check(price: float, idea) -> tuple[bool, str]:
    """
    May a buy that opens a position take place at `price`, given its shelf
    idea's band? Returns (allowed, note).

    Allowed at or below `entry_high` and above `invalidation_level`. Below
    `entry_low` it is cheaper than planned, and the note says so. No idea, or
    an idea with no band, is refused: the case was never priced.

    FIX-084: every buy passes the idea's band in the rupees of the session's
    close (entry_basis.EntryBand); one that a bonus or split changed is named
    with the prices of the dive, and one that could not be converted (`gap`)
    is refused.
    """
    if idea is None:
        return False, "not an active shelf idea with an entry band; needs a fresh deep dive"
    gap = getattr(idea, "gap", "")
    if gap:
        return False, f"its planned price range cannot be set against this close: {gap}"
    lo = float(getattr(idea, "entry_low", 0.0) or 0.0)
    hi = float(getattr(idea, "entry_high", 0.0) or 0.0)
    inval = float(getattr(idea, "invalidation_level", 0.0) or 0.0)
    if hi <= 0:
        return False, "no entry band on record; needs a fresh deep dive"
    band, level = _band(lo, hi), _price(inval)
    at_dive = getattr(idea, "at_dive", None)
    if at_dive:
        said = f"at the dive, {idea.adjusted}"
        band = f"{band}, {_band(*at_dive[:2])} {said}"
        level = f"{level} ({_price(at_dive[2])} {said})"
    if price > hi:
        return False, (f"{(price / hi - 1) * 100:.1f}% above entry band ({band}); "
                       "needs a fresh deep dive")
    if inval > 0 and price <= inval:
        return False, (f"at or below its invalidation level {level}; "
                       "the idea's case no longer holds")
    if lo > 0 and price < lo:
        return True, (f"{(1 - price / lo) * 100:.1f}% below entry band ({band}): "
                      "cheaper than planned")
    return True, ""


def surveillance_issue(symbol: str, report: tuple[dict | None, str | None]) -> str:
    """Why a position may not be opened in `symbol`, nor one topped up, under
    NSE's daily Surveillance Indicator report, or "" when it may (owner, 1 and
    4 Nov 2026).

    `report` is (securities, as_of) as services/data/fetchers/surveillance
    `surveillance_list` returns it. The stock must be listed as active ("A")
    and under no GSM or long- or short-term ASM stage. No report from the
    last 7 days refuses every new position: the check cannot be made, and
    cash can wait. A stock the report does not list (a listing newer than
    the report) waits for the next one. Example: under long-term ASM stage I
    on 29 Oct 2026, A2Z Infra is refused: "under LT-ASM in NSE's surveillance
    report of 2026-10-29"."""
    securities, as_of = report if report else (None, None)
    if securities is None:
        return "NSE's surveillance report is unavailable (none from the last 7 days)"
    row = securities.get(symbol.strip().upper())
    if row is None:
        return f"not listed in NSE's surveillance report of {as_of}"
    if row.get("measures"):
        return (f"under {', '.join(row['measures'])} in NSE's surveillance report "
                f"of {as_of}")
    if row.get("status") != "A":
        return (f"status {row.get('status') or 'unknown'}, not active, in NSE's "
                f"surveillance report of {as_of}")
    return ""
