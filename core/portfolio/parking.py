"""
FLOOR-1: idle cash parked in a NIFTY 50 ETF, not held as cash (owner, 1 Dec 2026,
"approve the benchmark floor"; docs/audit/2026-12-01-decision-path-audit.md gap 2).

The book kept about 20% in cash in calm markets (deployment's 80% target), and
that cash earned nothing while the NIFTY 50 was fully invested: ATTR-1 measured
the book's −7.9 points against it since 28 Aug as −7.5 points of idle cash.
With `portfolio.park_idle_cash_in_index` on for a portfolio, that cash is held
in NIFTYBEES (Nippon India's NIFTY 50 ETF) instead.

**Where the units live.** `Portfolio.parked`, one Holding of PARK_SYMBOL beside
the holdings, never in them: so the advisor never reviews it, no stop or exit
rule sells it, it has no investment case, no daily review or forecast, and it
counts toward none of the position (10%), sector (30%) or holdings-count
limits, nor toward the share "in stocks" deployment works toward. It does
count in total equity (`sizing.total_equity`), so every weight and every new
position's size is a share of the whole book, and in the value history's
`market_value` (with its own `parked` figure), so the comparison with the
Nifty and the P&L see it. Corporate actions apply to it like any holding
(corp_actions.sync_corp_actions).

**The day's order** (core/portfolio/autopilot.py `execute_advice`):

1. sells (EXIT, SWITCH's sell leg, TRIM) as before;
2. each buy (SWITCH's buy leg, ADD, idle-cash deployment) first sells just
   enough units, at the same session's close, that cash pays for it and its
   charges and keeps the ₹10,000 floor (`fund`); then the buy is sized again
   on the cash now held, with all its usual checks (`sizing.size_buy`); its
   plan counts the units it could sell (`sellable`) as cash;
3. last, `rebalance` moves the units toward the day's target, in whole units,
   paying the same costs as any trade (core/portfolio/costs.py):

   - calm regimes (deployment.CALM): every rupee above the floor is parked;
   - RISK_OFF and MACRO_CRISIS keep their purpose (decision of 1 Dec 2026):
     stocks and the index together hold at most the regime's own target share
     of equity (50%, none), and the rest stays in cash; units above that are
     sold;
   - no regime recorded for the day, or none configured for it: the units are
     kept as they are, and nothing is parked (as deployment opens nothing);
   - the switch off for a portfolio that still holds units: they are sold, so
     switching it off restores plain cash at the next review.

   A purchase or a partial sale under `portfolio.park_min_trade_inr` waits, so
   a day's few rupees of change are not traded; a sale to nothing (a crisis,
   the switch off, stocks above a defensive target) is made whatever its size.

**Prices.** Every index trade is booked at the review session's close, read
like any buy's (pricing.session_close). No close: no index trade that day, and
the day's buys are paid from cash alone, as before FLOOR-1. A close from an
earlier bar, or an identity the registry does not resolve, withholds index
trades under the data gate's enforce mode and is noted in record mode, as a
buy is. A purchase also needs NSE's surveillance report to clear the ETF
(sizing.surveillance_issue); a sale never does.

**Ledger rows.** source "autopilot", verdict PARK (a purchase) or UNPARK (a
sale), trigger `park_idle_cash`; the txn_id is unique to the day and purpose,
so a re-run never trades twice. `is_parking` tells them from stock trades: the
scorecard's trade record, sold-too-early and buy-backs leave them out
(results.build_row); the costs, the tax estimate, the realized P&L and the
executable-price check (executable.py) keep them.

Rollback: switch it off and let one review run, which sells the units to cash;
only then roll the code back (an older release ignores `parked` and would read
the book without it).
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import date
from typing import Callable

from backend.shared.schemas.portfolio import Holding, TradeCosts, TransactionRecord
from core.config import settings
from core.portfolio import books, costs, sizing

logger = logging.getLogger(__name__)

PARK_SYMBOL = "NIFTYBEES"        # Nippon India ETF Nifty 50 BeES, NSE series EQ
PARK_SECTOR = "index"
PARK_NAME = "a NIFTY 50 index fund"
NOT_AN_IDEA = "the index fund idle cash is parked in; never bought as a stock idea"
PARK = "PARK"                    # a ledger row's verdict: units bought
UNPARK = "UNPARK"                # units sold
TRIGGER = "park_idle_cash"


# ---------------------------------------------------------------------------
# The switch and the record
# ---------------------------------------------------------------------------

def switched_on(user_id: str) -> bool:
    """`portfolio.park_idle_cash_in_index`, or the portfolio's own entry in
    `portfolio.overrides` (a guest book reads the main book's, FRESH-1)."""
    own = (settings.PORTFOLIO_OVERRIDES or {}).get(books.rules_id(user_id)) or {}
    value = own.get("park_idle_cash_in_index") if isinstance(own, dict) else None
    return bool(settings.PORTFOLIO_PARK_IDLE_CASH_IN_INDEX if value is None else value)


def active(portfolio) -> bool:
    """Whether the autopilot parks this portfolio's idle cash: the autopilot
    on, the portfolio opted in with cash accounting, and the switch on."""
    return bool(settings.AUTOPILOT_ENABLED and portfolio.autopilot
                and portfolio.cash_deployable is not None
                and switched_on(portfolio.user_id))


def units(portfolio) -> float:
    p = getattr(portfolio, "parked", None)
    return float(p.adj_qty) if p is not None and p.adj_qty > 1e-9 else 0.0


def involved(portfolio) -> bool:
    """Whether a run must look at the index: parking on, or units still held."""
    return active(portfolio) or units(portfolio) > 0


def symbol_of(portfolio) -> str:
    p = getattr(portfolio, "parked", None)
    return p.symbol if p is not None else PARK_SYMBOL


def value(portfolio, marks: dict[str, float]) -> float:
    """The units at the mark, or at their adjusted cost when there is none."""
    p = getattr(portfolio, "parked", None)
    if p is None or p.adj_qty <= 1e-9:
        return 0.0
    return p.adj_qty * marks.get(p.symbol, p.adj_avg_price)


def positions(portfolio) -> list[Holding]:
    """The holdings and the parked units: what corporate actions apply to."""
    p = getattr(portfolio, "parked", None)
    return [*portfolio.holdings, *([p] if p is not None else [])]


def is_parking(txn) -> bool:
    """A ledger row of the index sleeve (a dict or a TransactionRecord)."""
    get = txn.get if isinstance(txn, dict) else (lambda k, d=None: getattr(txn, k, d))
    return get("verdict") in (PARK, UNPARK) or TRIGGER in (get("triggers") or [])


def stock_trades(txns):
    """The ledger without the index sleeve's rows: the stock picks' trades."""
    return [t for t in txns if not is_parking(t)]


# ---------------------------------------------------------------------------
# The index's price for one run
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Quote:
    symbol: str
    price: float | None
    blocked: str          # why no index trade may be made today; "" when one may
    note: str             # what the data gate would withhold in record mode


def read_quote(symbol: str, review_date: date, *, fetch: Callable, enforcing: bool,
               identity: Callable[[str, date], str]) -> Quote:
    """The review session's close for the index, as a buy reads a close
    (`fetch` is pricing.session_close or a test's)."""
    try:
        quote, session = fetch(symbol, review_date)
    except Exception as exc:
        logger.warning("[parking] no close for %s on %s, no index trade today: %s",
                       symbol, review_date, exc)
        return Quote(symbol, None, f"no close for {symbol} for the review session", "")
    price = float(quote.close or 0.0)
    if price <= 0:
        return Quote(symbol, None, f"no close for {symbol} for the review session", "")
    withheld = []
    if not quote.fresh_for(session):
        bar = quote.bar_date.isoformat() if quote.bar_date else "undated"
        withheld.append(f"{symbol}'s close is from bar {bar}, not the review session")
    issue = identity(symbol, session)
    if issue:
        withheld.append(f"identity: {issue}")
    if withheld and enforcing:
        return Quote(symbol, price, "withheld by the data gate: " + "; ".join(withheld), "")
    note = ("record mode: the data gate would withhold it: " + "; ".join(withheld)
            if withheld else "")
    return Quote(symbol, price, "", note)


# ---------------------------------------------------------------------------
# Trades
# ---------------------------------------------------------------------------

def _net_of_sale(qty: float, price: float) -> float:
    gross = round(qty * price, 2)
    return gross - costs.trade_costs("SELL", gross).total


def sellable(portfolio, quote: Quote | None) -> float:
    """Cash the parked units would bring at today's close after the sale's
    charges; 0 when none are held or none may be sold today."""
    n = units(portfolio)
    if n <= 0 or quote is None or quote.blocked or not quote.price:
        return 0.0
    return max(0.0, _net_of_sale(n, quote.price))


def units_to_raise(held: float, price: float, shortfall: float) -> float:
    """The fewest whole units whose sale, after its charges, brings at least
    `shortfall`; all of them when even that is not enough."""
    if shortfall <= 0 or held <= 0 or price <= 0:
        return 0.0
    qty = float(min(held, math.ceil(shortfall / price)))
    while qty < held and _net_of_sale(qty, price) < shortfall - 1e-9:
        qty += 1.0
    return qty


def units_to_buy(budget: float, cash_room: float, price: float) -> float:
    """Whole units costing at most `budget` whose cost and charges fit in
    `cash_room` (cash above the floor)."""
    qty = sizing.whole_shares(min(budget, cash_room), price)
    while qty > 0 and qty * price + costs.buy_charge(round(qty * price, 2)) > cash_room + 1e-6:
        qty -= 1.0
    return qty


def _row(portfolio, *, day: str, side: str, qty: float, price: float, cash_before: float,
         held_after: float, realized: float, charges: TradeCosts, ref: str, note: str,
         cost_basis: float | None = None, why: str = "") -> TransactionRecord:
    from core.portfolio.autopilot import _now_iso, make_txn_id   # lazy: autopilot imports us
    symbol = symbol_of(portfolio)
    pnl_pct = (round(realized / (cost_basis * qty) * 100, 2)
               if side == "SELL" and cost_basis and qty > 0 else None)
    return TransactionRecord(
        txn_id=make_txn_id(portfolio.user_id, day, symbol, side, ref), date=day,
        ts=_now_iso(), user_id=portfolio.user_id, symbol=symbol, side=side, qty=qty,
        price=price, value=round(qty * price, 2), cash_before=round(cash_before, 2),
        cash_after=round(portfolio.cash_deployable, 2), holding_qty_after=held_after,
        realized_pnl=realized, source="autopilot", verdict=PARK if side == "BUY" else UNPARK,
        advice_ref=ref, triggers=[TRIGGER], note=note, cost_basis=cost_basis,
        pnl_pct=pnl_pct, reason=why, costs=charges)


def _txn_id(portfolio, day: str, side: str, ref: str) -> str:
    from core.portfolio.autopilot import make_txn_id
    return make_txn_id(portfolio.user_id, day, symbol_of(portfolio), side, ref)


def _sell(portfolio, quote: Quote, qty: float, *, day: str, ref: str, note: str,
          why: str) -> TransactionRecord:
    p = portfolio.parked
    price = float(quote.price)
    cost_basis = round(p.adj_avg_price, 4)
    charges = costs.trade_costs("SELL", round(qty * price, 2))
    cash_before = portfolio.cash_deployable
    realized = p.sell(qty, price)
    portfolio.cash_deployable = round(portfolio.cash_deployable + qty * price - charges.total, 2)
    held_after = p.adj_qty if p.adj_qty > 1e-9 else 0.0
    row = _row(portfolio, day=day, side="SELL", qty=qty, price=price, cash_before=cash_before,
               held_after=held_after, realized=realized, charges=charges, ref=ref,
               note="; ".join(n for n in (note, quote.note) if n), cost_basis=cost_basis,
               why=why)
    if held_after <= 0:
        portfolio.parked = None
    return row


def _buy(portfolio, quote: Quote, qty: float, *, day: str, ref: str, note: str,
         why: str) -> TransactionRecord:
    price = float(quote.price)
    charges = costs.trade_costs("BUY", round(qty * price, 2))
    cash_before = portfolio.cash_deployable
    portfolio.cash_deployable = round(portfolio.cash_deployable - qty * price - charges.total, 2)
    p = portfolio.parked
    if p is None:
        portfolio.parked = p = Holding(symbol=quote.symbol, sector=PARK_SECTOR, qty=qty,
                                       avg_buy_price=price, adj_avg_price=price, adj_qty=qty,
                                       buy_date=day)
    else:
        total = p.adj_qty + qty
        p.adj_avg_price = (p.adj_avg_price * p.adj_qty + price * qty) / total
        p.adj_qty = total
        raw = p.qty + qty
        p.avg_buy_price = (p.avg_buy_price * p.qty + price * qty) / raw
        p.qty = raw
    return _row(portfolio, day=day, side="BUY", qty=qty, price=price, cash_before=cash_before,
                held_after=p.adj_qty, realized=0.0, charges=charges, ref=ref,
                note="; ".join(n for n in (note, quote.note) if n), why=why)


def fund(portfolio, quote: Quote | None, *, spend: float, floor: float, for_symbol: str,
         kind: str, day: str, existing_ids: set[str]) -> TransactionRecord | None:
    """Sell just enough parked units, at today's close, that cash pays
    `spend` (a buy and its charges) and keeps `floor`. None when cash already
    does, or when no unit may be sold (no units, no close, the data gate, or
    the row already in the ledger: the buy is then sized on cash alone)."""
    shortfall = spend + floor - (portfolio.cash_deployable or 0.0)
    if shortfall <= 0 or not sellable(portfolio, quote):
        return None
    qty = units_to_raise(units(portfolio), float(quote.price), shortfall)
    if qty <= 0:
        return None
    ref = f"{day}|{symbol_of(portfolio)}|unpark|{kind}|{for_symbol}"
    if _txn_id(portfolio, day, "SELL", ref) in existing_ids:
        logger.warning("[parking] the sale paying for %s (%s) is already in the ledger but "
                       "the run marker predates this run; manual reconciliation may be "
                       "needed", for_symbol, kind)
        return None
    return _sell(portfolio, quote, qty, day=day, ref=ref,
                 note=f"unpark: sold to pay for {for_symbol} ({kind})",
                 why=f"Units of {PARK_NAME} sold at the same close to pay for {for_symbol}.")


# ---------------------------------------------------------------------------
# The day's target
# ---------------------------------------------------------------------------

def exposure_cap(regime: str | None, shares: dict[str, float], equity: float,
                 floor: float) -> tuple[float | None, str]:
    """(the most stocks and the index may hold together today, in rupees, or
    None when the units are to be kept as they are; the rule in words)."""
    from core.portfolio.deployment import CALM
    if not regime:
        return None, "no market regime recorded for the review day: the units are kept"
    if regime in CALM:
        return max(0.0, equity - floor), f"regime {regime}: every rupee above the floor parked"
    share = shares.get(regime)
    if share is None:
        return None, f"no target set for market regime {regime}: the units are kept"
    share = max(0.0, float(share))
    return (min(share / 100.0 * equity, max(0.0, equity - floor)),
            f"regime {regime}: stocks and the index at most {share:g}% of equity, "
            "the rest in cash")


@dataclass(frozen=True)
class Target:
    want: float | None     # rupees of index wanted after today; None = keep the units
    rule: str


def target(portfolio, marks: dict[str, float], *, on: bool, regime: str | None,
           shares: dict[str, float], floor: float) -> Target:
    """What the parked units should be worth after today's trades."""
    if not on:
        return Target(0.0, "parking is switched off for this portfolio: the units are sold")
    equity = sizing.total_equity(portfolio, marks)
    cap, rule = exposure_cap(regime, shares, equity, floor)
    if cap is None:
        return Target(None, rule)
    stocks = sizing.holdings_value(portfolio, marks)
    room = (portfolio.cash_deployable or 0.0) + value(portfolio, marks) - floor
    return Target(max(0.0, min(cap - stocks, room)), rule)


def rebalance(portfolio, marks: dict[str, float], quote: Quote | None, *, on: bool,
              regime: str | None, shares: dict[str, float], floor: float, day: str,
              existing_ids: set[str], surveillance: Callable[[], str]) -> tuple[
                  list[TransactionRecord], dict]:
    """After the day's trades: buy or sell units toward `target`. Returns the
    rows and the day's record (kept in the digest as `parked`)."""
    min_trade = float(settings.PORTFOLIO_PARK_MIN_TRADE_INR)
    t = target(portfolio, marks, on=on, regime=regime, shares=shares, floor=floor)
    held_before = units(portfolio)
    txns: list[TransactionRecord] = []
    action, why = "kept", t.rule
    price = quote.price if quote is not None else None
    if quote is not None and price:
        marks[quote.symbol] = price        # AUD-003: one price basis per run
    current = value(portfolio, marks)
    if t.want is None:
        pass
    elif quote is None or quote.blocked or not price:
        if (t.want > current and t.want - current >= min_trade) or t.want < current:
            action = "waiting"
            why = (quote.blocked if quote is not None and quote.blocked
                   else f"no close for {symbol_of(portfolio)} for the review session")
    elif t.want < current - 1e-6:
        excess = current - t.want
        if t.want <= 1e-6:
            qty = held_before
        elif excess >= min_trade:
            qty = float(min(held_before, math.ceil(excess / price)))
        else:
            qty = 0.0
            why = (f"{t.rule}; {sizing.inr(excess)} above it is under the "
                   f"{sizing.inr(min_trade)} least trade, kept")
        ref = f"{day}|{symbol_of(portfolio)}|unpark|excess"
        if qty > 0 and _txn_id(portfolio, day, "SELL", ref) in existing_ids:
            action, why = "ledger", "already in the ledger; needs manual reconciliation"
        elif qty > 0:
            txns.append(_sell(portfolio, quote, qty, day=day, ref=ref,
                              note=f"unpark: {t.rule}",
                              why=f"Units of {PARK_NAME} sold: {t.rule}."))
            action = "sold"
    elif t.want > current + 1e-6:
        budget = t.want - current
        room = (portfolio.cash_deployable or 0.0) - floor
        qty = units_to_buy(budget, room, price)
        ref = f"{day}|{quote.symbol}|park"
        watched = surveillance() if qty > 0 and budget >= min_trade else ""
        if budget < min_trade:
            why = (f"{t.rule}; {sizing.inr(budget)} to park is under the "
                   f"{sizing.inr(min_trade)} least trade, kept in cash")
        elif qty < 1:
            why = f"{sizing.inr(budget)} to park is less than one unit at {price:,.2f}"
        elif watched:
            action, why = "waiting", watched
        elif _txn_id(portfolio, day, "BUY", ref) in existing_ids:
            action, why = "ledger", "already in the ledger; needs manual reconciliation"
        else:
            txns.append(_buy(portfolio, quote, qty, day=day, ref=ref,
                             note=f"park: {t.rule}",
                             why=(f"Cash above the {sizing.inr(floor)} floor put in "
                                  f"{PARK_NAME}, so it earns the market's return while it "
                                  "waits for ideas.")))
            action = "bought"
    after = value(portfolio, marks)
    equity = sizing.total_equity(portfolio, marks)
    record = {
        "date": day, "symbol": symbol_of(portfolio), "switch": bool(on), "regime": regime,
        "action": action, "why": why,
        "units_before": held_before, "units_after": units(portfolio),
        "price": price, "value": round(after, 2),
        "pct_of_equity": round(after / equity * 100.0, 1) if equity > 0 else None,
        "cash_after": round(portfolio.cash_deployable or 0.0, 2),
        "traded": [{"side": x.side, "qty": x.qty, "price": x.price} for x in txns],
    }
    record["plain"] = plain_record(record, floor)
    return txns, record


# ---------------------------------------------------------------------------
# Plain words (core/portfolio/plain_words.py's contract: four parts, no codes)
# ---------------------------------------------------------------------------

_WHY = ("Cash that waits for ideas earned nothing while the market rose; held in an index "
        "fund it earns about what the NIFTY 50 earns, and it is sold first whenever a stock "
        "is bought.")


def plain_record(record: dict, floor: float) -> dict:
    """The digest's sentence on the index sleeve, code only."""
    from core.portfolio import plain_words as words
    worth = record.get("value") or 0.0
    pct = record.get("pct_of_equity")
    held = (f"{words.money(worth)} is parked in the index"
            + (f", {pct:.1f}% of the money" if isinstance(pct, (int, float)) else "") + "."
            if worth > 0 else "Nothing is parked in the index.")
    act = record.get("action")
    if act == "bought":
        did = f"Cash above the {words.money(floor)} kept aside was put in {PARK_NAME}. {held}"
    elif act == "sold":
        did = f"Units of {PARK_NAME} were sold back to cash. {held}"
    else:
        did = held
    defensive = isinstance(record.get("regime"), str) and record["regime"] in (
        "RISK_OFF", "MACRO_CRISIS")
    why = ("The market's condition calls for holding cash, so only part of the money, or "
           "none, stays in the market." if defensive else _WHY)
    if not record.get("switch"):
        why = "Parking idle cash in the index is switched off, so the money goes back to cash."
    wrong = ("If the index falls, the parked money falls with it, as the rest of the market "
             "does.")
    nxt = "The next review sells units first for any purchase and parks what is left over."
    return words.parts(did, why, wrong, nxt)


def plain_trade(txn) -> dict:
    """One index trade's four parts (explain.py stores them), code only: no
    model call and no investment case."""
    from core.portfolio import plain_words as words
    n = words.shares(txn.qty).replace("share", "unit")
    if txn.side == "BUY":
        did = (f"We put {words.money(txn.value)} of cash in {PARK_NAME}: {n} at "
               f"{words.price(txn.price)}.")
        why = _WHY
    else:
        paid_for = ""
        note = str(getattr(txn, "note", "") or "")
        if note.startswith("unpark: sold to pay for "):
            paid_for = note.split("unpark: sold to pay for ", 1)[1].split(" (", 1)[0]
        did = (f"We sold {n} of {PARK_NAME} at {words.price(txn.price)}, "
               f"{words.money(txn.value)}.")
        why = (f"The money pays for {paid_for}: the index is sold first whenever a stock is "
               "bought." if paid_for else
               "The market's condition, or the switch, calls for this money in cash.")
    wrong = "If the index falls, money held in it falls with the market."
    return words.parts(did, why, wrong, words.TRADE_NEXT)
