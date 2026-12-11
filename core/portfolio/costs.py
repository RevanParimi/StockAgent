"""
Trading costs and the capital-gains tax estimate of the paper portfolio (SA-048).

Every virtual BUY and SELL pays what an NSE equity delivery trade pays at a
zero-brokerage broker: STT on both sides, stamp duty on the buy, the exchange's
transaction charge and SEBI's fee on both sides, GST on the broker's, the
exchange's and SEBI's charges, and the depository's charge per scrip sold. The
rates are in config.yaml (`portfolio.costs`), dated. A trade's charges are
written on its own ledger row and taken from cash with it: one row, one txn_id,
so a crash and a re-run can never charge twice, and a later rate change never
alters a past trade.

A row written before costs were charged has none recorded. It is never read as
free: `costs_of` estimates it from the configured rates and labels it
estimated. Those costs were never taken from cash, so the performance view
lists them apart from the charged ones.

Realized P&L stays the price difference (`realized_pnl`, before costs).
`cost_summary` adds what each sale paid: its own charges and the share of its
position's buy charges that the sold shares carried.

**Example (ACMESOLAR, the owner's screen of 27 Sep):** 509 shares bought at
₹372.88 (₹1,89,795.92) and sold at ₹446.65 (₹2,27,344.85) pay ₹225.57 on the
buy and ₹250.85 on the sale: ₹476.42 in all. The realized +₹37,548.93 is
+₹37,072.51 net of costs, and the short-term tax estimate is ₹7,797.82.

The tax estimate (`tax_estimate`) is shown, never taken from cash. Per
financial year (April to March), a sale takes the oldest purchases first, each
at its own cost and with its own buy charges (FIX-022), and each part of the
gain is short-term when those shares were held 12 months or less and long-term
otherwise. Short-term losses offset short-term gains, then
long-term gains; long-term losses offset long-term gains only, as the law has
it. So a year with a short-term gain and a larger long-term loss still owes
tax on the short-term gain; that long-term loss would be carried forward,
which the estimate does not model. The long-term exemption applies once per
year, then the cess on the tax. STT is not deductible from a gain; every other
charge is.

**Example (FIX-022):** 200 shares bought at ₹1,500 on 2 Jun 2025 and 50 at
₹1,000 on 13 Jul 2026, all sold at ₹1,400 on 15 Jul 2026. Lot by lot that is a
long-term loss of ₹20,000 and a short-term gain of ₹20,000. The loss cannot
offset the gain, so the tax is ₹4,160. At the position's average cost (₹1,400)
every share gains nothing and the estimate would read ₹0.

A position whose instrument changed its code (a rename, demerger or relisting
applied by core/portfolio/identity_reconcile.py) has no ledger row for the
change. The functions below take those changes as `moves`
(`identity_reconcile.applied_moves`), so the successor keeps the purchase
dates, costs and charges of the shares it came from.

Pure apart from reading the rates from settings: no clock, no network, no files.
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Iterator

from core.config import settings
from backend.shared.schemas.portfolio import TradeCosts
from core.portfolio.results import _FLAT_QTY, _day

COST_KEYS = ("as_of", "brokerage_pct", "brokerage_max_inr", "stt_pct",
             "stamp_duty_buy_pct", "exchange_fee_pct", "sebi_fee_pct", "gst_pct",
             "dp_charge_inr")
TAX_KEYS = ("as_of", "short_term_pct", "long_term_pct", "long_term_exemption_inr",
            "long_term_after_months", "cess_pct")

_PAISA = Decimal("0.01")
_RUPEE = Decimal("1")
_ZERO = Decimal("0")
# The ledger rounds a sale's average cost to four decimals, so the lots' own
# average may differ from it by that step and a hundredth of a percent.
_AVERAGE_STEP = Decimal("0.0001")
_AVERAGE_TOL = Decimal("0.0001")


def _d(x) -> Decimal:
    return Decimal(str(x))


def _round(x: Decimal, unit: Decimal = _PAISA) -> Decimal:
    return x.quantize(unit, rounding=ROUND_HALF_UP)


def _money(x: Decimal) -> float:
    return float(_round(x))


def _rates(block, keys: tuple[str, ...], name: str) -> dict:
    block = block if isinstance(block, dict) else {}
    missing = [k for k in keys if block.get(k) in (None, "")]
    if missing:
        raise ValueError(f"config.yaml portfolio.{name} has no {', '.join(missing)}: "
                         "a trade is never charged nothing for want of a rate")
    return block


def cost_rates() -> dict:
    """The configured trading-cost rates (`portfolio.costs`); raises if one is missing."""
    return _rates(settings.PORTFOLIO_COSTS, COST_KEYS, "costs")


def tax_rates() -> dict:
    """The configured tax rates (`portfolio.tax`); raises if one is missing."""
    return _rates(settings.PORTFOLIO_TAX, TAX_KEYS, "tax")


# ---------------------------------------------------------------------------
# One trade's charges
# ---------------------------------------------------------------------------

def trade_costs(side: str, value: float, *, rates: dict | None = None,
                estimated: bool = False) -> TradeCosts:
    """The charges on one BUY or SELL of `value` rupees (quantity × price).

    Each charge is rounded to the paisa, except STT: the STT Rules round both
    the taxable value and the tax to the nearest rupee. GST is charged on the
    rounded brokerage, exchange fee and SEBI fee."""
    if side not in ("BUY", "SELL"):
        raise ValueError(f"no trading costs for a {side} row")
    r = rates or cost_rates()
    v = _d(value)
    if v <= 0:
        return TradeCosts(rates_as_of=str(r["as_of"]), estimated=estimated)

    def pct(key: str) -> Decimal:
        return v * _d(r[key]) / 100

    brokerage = pct("brokerage_pct")
    cap = _d(r["brokerage_max_inr"])
    if cap > 0:
        brokerage = min(brokerage, cap)
    brokerage = _round(brokerage)
    stt = _round(_round(v, _RUPEE) * _d(r["stt_pct"]) / 100, _RUPEE)
    exchange = _round(pct("exchange_fee_pct"))
    sebi = _round(pct("sebi_fee_pct"))
    stamp = _round(pct("stamp_duty_buy_pct")) if side == "BUY" else _ZERO
    gst = _round((brokerage + exchange + sebi) * _d(r["gst_pct"]) / 100)
    dp = _round(_d(r["dp_charge_inr"])) if side == "SELL" else _ZERO
    total = brokerage + stt + exchange + sebi + stamp + gst + dp
    return TradeCosts(brokerage=float(brokerage), stt=float(stt), exchange_fee=float(exchange),
                      sebi_fee=float(sebi), stamp_duty=float(stamp), gst=float(gst),
                      dp_charge=float(dp), total=float(total),
                      rates_as_of=str(r["as_of"]), estimated=estimated)


def buy_charge(value: float) -> float:
    """The total charges on a BUY of `value` rupees (sizing keeps cash above
    its floor after them)."""
    return trade_costs("BUY", value).total


def costs_of(t, rates: dict | None = None) -> TradeCosts | None:
    """A ledger row's charges: as recorded, or, for a BUY or SELL written
    before costs were charged, estimated from the configured rates and
    labelled so. None for a row that is not a trade (a dividend)."""
    if t.side not in ("BUY", "SELL"):
        return None
    if t.costs is not None:
        return t.costs
    return trade_costs(t.side, t.value, rates=rates, estimated=True)


def _deductible(c: TradeCosts) -> Decimal:
    """What a gain may deduct: every charge but STT."""
    return _d(c.total) - _d(c.stt)


# ---------------------------------------------------------------------------
# The ledger as it was written
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class IdentityMove:
    """One applied identity reconciliation: `symbol`'s whole position became the
    successors', each (symbol, shares per old share, share of the old cost)."""
    at: datetime
    symbol: str
    successors: tuple[tuple[str, float, float], ...]


def written_at(ts: str) -> datetime | None:
    """A row's write time (UTC when it names no zone), None when unreadable."""
    try:
        at = datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def _as_written(txns: Iterable, moves: Iterable[IdentityMove] = ()) -> Iterator:
    """The dated rows in the order they were written, which is the order the
    holdings changed in, each identity move before the first row written after
    it. Not by date: a manual add carries its own, older buy date, and a row
    written before it never saw those shares."""
    waiting = sorted(moves, key=lambda m: m.at)
    for t in txns:
        at = written_at(t.ts) if waiting else None
        while at is not None and waiting and waiting[0].at < at:
            yield waiting.pop(0)
        if _day(t.date) is not None:
            yield t
    yield from waiting


# ---------------------------------------------------------------------------
# Realized P&L net of costs
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SaleCost:
    """One SELL row's result before and after its costs."""
    txn_id: str
    symbol: str
    on: date | None
    gross: float             # realized_pnl, before costs
    own: float               # the sale's own charges
    carried: float           # the sold shares' share of their position's buy charges
    estimated: float         # the part of own + carried that is estimated

    @property
    def costs(self) -> float:
        return round(self.own + self.carried, 2)

    @property
    def net(self) -> float:
        return round(self.gross - self.own - self.carried, 2)


def _sold_fraction(t) -> Decimal:
    """The share of the position this SELL sold (1 when it sold the last share)."""
    after = _d(t.holding_qty_after)
    qty = _d(t.qty)
    if float(after) <= _FLAT_QTY or qty + after <= 0:
        return Decimal(1)
    return qty / (qty + after)


def sale_costs(txns: Iterable, rates: dict | None = None, *,
               moves: Iterable[IdentityMove] = ()) -> tuple[list[SaleCost], dict]:
    """Every SELL with its costs, in ledger order, and the buy charges still
    carried by open positions ({symbol: (total, estimated part)}).

    A position's buy charges are pooled; a sale takes the share of the pool
    that its shares are of the position (quantity sold over quantity held
    before the sale, so a split in between changes nothing). An identity move
    hands the pool to the successors by their shares of the old cost."""
    pool: dict[str, list[Decimal]] = defaultdict(lambda: [_ZERO, _ZERO])
    out: list[SaleCost] = []
    for t in _as_written(txns, moves):
        if isinstance(t, IdentityMove):
            total, est = pool.pop(t.symbol, (_ZERO, _ZERO))
            for symbol, _, cost_share in t.successors:
                pool[symbol][0] += total * _d(cost_share)
                pool[symbol][1] += est * _d(cost_share)
            continue
        c = costs_of(t, rates)
        if c is None:
            continue
        total = _d(c.total)
        est = total if c.estimated else _ZERO
        if t.side == "BUY":
            pool[t.symbol][0] += total
            pool[t.symbol][1] += est
            continue
        frac = _sold_fraction(t)
        held = pool[t.symbol]
        carried, carried_est = held[0] * frac, held[1] * frac
        if frac == 1:
            pool.pop(t.symbol, None)
        else:
            held[0] -= carried
            held[1] -= carried_est
        out.append(SaleCost(txn_id=t.txn_id, symbol=t.symbol, on=_day(t.date),
                            gross=float(t.realized_pnl or 0.0), own=_money(total),
                            carried=_money(carried), estimated=_money(est + carried_est)))
    still_open = {s: (_money(v[0]), _money(v[1])) for s, v in pool.items() if v[0] > 0}
    return out, still_open


def cost_summary(txns: Iterable, rates: dict | None = None, *,
                 moves: Iterable[IdentityMove] = ()) -> dict:
    """Realized P&L before and after costs, and the account's costs.

    realized.gross is the ledger's realized P&L (the price difference),
    realized.costs what the sales and the shares they sold paid, and
    realized.net_of_costs the difference. costs.charged were taken from cash;
    costs.estimated belong to trades made before costs were charged and were
    not; costs.on_open_positions are buy charges of shares still held."""
    txns = list(txns)
    r = rates or cost_rates()
    sales, still_open = sale_costs(txns, r, moves=moves)
    charged = estimated = _ZERO
    for t in txns:
        c = costs_of(t, r)
        if c is None:
            continue
        if c.estimated:
            estimated += _d(c.total)
        else:
            charged += _d(c.total)
    gross = sum((_d(s.gross) for s in sales), _ZERO)
    paid = sum((_d(s.own) + _d(s.carried) for s in sales), _ZERO)
    return {
        "realized": {"gross": _money(gross), "costs": _money(paid),
                     "net_of_costs": _money(gross - paid),
                     "estimated_costs": _money(sum((_d(s.estimated) for s in sales), _ZERO))},
        "costs": {"charged": _money(charged), "estimated": _money(estimated),
                  "on_open_positions": _money(sum((_d(v[0]) for v in still_open.values()), _ZERO)),
                  "rates_as_of": str(r["as_of"])},
    }


# ---------------------------------------------------------------------------
# The capital-gains tax estimate
# ---------------------------------------------------------------------------

def financial_year(d: date) -> str:
    """'2026-27' for any day from 1 Apr 2026 to 31 Mar 2027."""
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def _add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def _is_long_term(bought_on: date, sold_on: date, months: int) -> bool:
    return sold_on > _add_months(bought_on, months)


@dataclass
class _Lot:
    """What is left of one purchase. A split changes `qty` alone, so the cost
    per share falls as the shares grow."""
    on: date
    qty: Decimal
    cost: Decimal            # of all of `qty`, before charges
    charges: Decimal         # the deductible buy charges `qty` carries


@dataclass
class _Position:
    """One symbol's open position, as its purchases on record give it."""
    lots: list[_Lot] = field(default_factory=list)
    book: Decimal = _ZERO    # the shares' cost at the position's average, as the holding keeps it
    charges: Decimal = _ZERO
    # False once a sale or a purchase showed shares or a cost the lots do not
    # explain. The rest of the position is then priced at the ledger's average.
    by_lot: bool = True

    def fit(self, held: Decimal) -> None:
        """Bring the lots to the `held` shares the ledger says there were just
        before a row. The difference is a split or bonus since the last row,
        or shares the ledger has no purchase of, which `explains` tells apart
        by their cost."""
        on_record = sum((lot.qty for lot in self.lots), _ZERO)
        if abs(held - on_record) <= _d(_FLAT_QTY):
            return
        if on_record <= 0:
            self.by_lot = False
            return
        for lot in self.lots:
            lot.qty *= held / on_record

    def explains(self, average: Decimal, held: Decimal) -> bool:
        """Whether the purchases on record give the average cost the ledger
        recorded at the sale. They do not when shares are missing from the
        record, or their cost changed by more than a split."""
        tolerance = average * _AVERAGE_TOL + _AVERAGE_STEP
        return held > 0 and abs(self.book / held - average) <= tolerance

    def take(self, qty: Decimal) -> list[_Lot]:
        """Remove `qty` shares, oldest purchase first, and return them."""
        self.lots.sort(key=lambda lot: lot.on)
        out: list[_Lot] = []
        while qty > 0 and self.lots:
            lot = self.lots[0]
            if lot.qty <= qty:
                out.append(self.lots.pop(0))
            else:
                part = qty / lot.qty
                out.append(_Lot(lot.on, qty, lot.cost * part, lot.charges * part))
                lot.cost -= out[-1].cost
                lot.charges -= out[-1].charges
                lot.qty -= qty
            qty -= out[-1].qty
        return out

    def scaled(self, ratio: Decimal, cost_share: Decimal) -> _Position:
        """What one successor of an identity move takes over."""
        return _Position([_Lot(lot.on, lot.qty * ratio, lot.cost * cost_share,
                               lot.charges * cost_share) for lot in self.lots],
                         self.book * cost_share, self.charges * cost_share, self.by_lot)

    def merge(self, other: _Position) -> None:
        self.lots += other.lots
        self.book += other.book
        self.charges += other.charges
        self.by_lot = self.by_lot and other.by_lot


def _year_tax(b: dict, r: dict) -> dict:
    """One financial year's estimate from its gains and losses."""
    st_net = b["st_gains"] - b["st_losses"]
    lt_net = b["lt_gains"] - b["lt_losses"]
    lt_net = max(lt_net, _ZERO)                 # a long-term loss offsets long-term gains only
    if st_net < 0:                              # a short-term loss offsets long-term gains too
        lt_net = max(lt_net + st_net, _ZERO)
        st_net = _ZERO
    exemption = min(lt_net, _d(r["long_term_exemption_inr"]))
    lt_taxable = lt_net - exemption
    tax = _round(st_net * _d(r["short_term_pct"]) / 100
                 + lt_taxable * _d(r["long_term_pct"]) / 100)
    cess = _round(tax * _d(r["cess_pct"]) / 100)
    return {
        "short_term": {"gains": _money(b["st_gains"]), "losses": _money(b["st_losses"])},
        "long_term": {"gains": _money(b["lt_gains"]), "losses": _money(b["lt_losses"])},
        "short_term_taxable": _money(st_net), "long_term_taxable": _money(lt_taxable),
        "long_term_exemption_used": _money(exemption),
        "tax": float(tax), "cess": float(cess), "total": float(tax + cess),
        "sales": b["sales"], "sales_without_cost_basis": b["no_basis"],
        "sales_without_purchase_date": b["no_date"],
        "sales_at_average_cost": b["at_average"],
    }


def tax_estimate(txns: Iterable, *, rates: dict | None = None,
                 charge_rates: dict | None = None,
                 moves: Iterable[IdentityMove] = ()) -> dict:
    """The capital-gains tax the paper sales would owe, per financial year.

    A sale takes the oldest purchases first. Each lot's gain is its part of
    the sale's value and deductible charges, less its own cost and its own
    deductible buy charges, short- or long-term by its own date.

    Where the purchases on record do not give the average cost the ledger
    recorded at the sale (shares with no purchase row, a cost changed by more
    than a split), or the sale recorded none, the sale and the rest of its
    position are priced as one at that average (or at the realized P&L), with
    their share of the position's buy charges, split by the dates on record.
    With no purchase on record at all the shares count as short-term (the
    higher rate: the estimate never reads low for want of a date). Every such
    sale is counted in `sales_at_average_cost`, and also in
    `sales_without_cost_basis` or `sales_without_purchase_date` when that is
    why."""
    r = rates or tax_rates()
    cr = charge_rates or cost_rates()
    months = int(r["long_term_after_months"])
    positions: dict[str, _Position] = defaultdict(_Position)
    years: dict[str, dict] = {}
    for t in _as_written(txns, moves):
        if isinstance(t, IdentityMove):
            old = positions.pop(t.symbol, None)
            for symbol, ratio, cost_share in (t.successors if old else ()):
                positions[symbol].merge(old.scaled(_d(ratio), _d(cost_share)))
            continue
        c = costs_of(t, cr)
        if c is None:
            continue
        day, qty, after = _day(t.date), _d(t.qty), _d(t.holding_qty_after)
        if t.side == "BUY":
            if after - qty <= _d(_FLAT_QTY):     # nothing was held: a new position
                positions[t.symbol] = _Position()
            pos = positions[t.symbol]
            pos.fit(after - qty)
            if qty > 0:
                pos.lots.append(_Lot(day, qty, qty * _d(t.price), _deductible(c)))
            pos.book += qty * _d(t.price)
            pos.charges += _deductible(c)
            continue
        b = years.setdefault(financial_year(day), {
            "st_gains": _ZERO, "st_losses": _ZERO, "lt_gains": _ZERO, "lt_losses": _ZERO,
            "sales": 0, "no_basis": 0, "no_date": 0, "at_average": 0})
        b["sales"] += 1
        pos = positions[t.symbol]
        held, frac = qty + after, _sold_fraction(t)
        average = _d(t.cost_basis) if t.cost_basis and t.cost_basis > 0 else None
        pos.fit(held)
        pos.by_lot = (pos.by_lot and average is not None and qty > 0
                      and pos.explains(average, held))
        sold = pos.take(qty)
        proceeds = _d(t.value) - _deductible(c)
        if pos.by_lot:
            parts = [(proceeds * lot.qty / qty - lot.cost - lot.charges,
                      _is_long_term(lot.on, day, months)) for lot in sold]
            carried = sum((lot.charges for lot in sold), _ZERO)
        else:
            b["at_average"] += 1
            carried = pos.charges * frac
            if average is not None:
                gain = proceeds - average * qty - carried
            else:
                b["no_basis"] += 1
                gain = _d(t.realized_pnl or 0.0) - _deductible(c) - carried
            if not sold:
                b["no_date"] += 1
            long_qty = sum((lot.qty for lot in sold if _is_long_term(lot.on, day, months)),
                           _ZERO)
            long_gain = gain * long_qty / qty if qty > 0 else _ZERO
            parts = [(gain - long_gain, False), (long_gain, True)]
        pos.charges -= carried
        pos.book -= pos.book * frac
        if frac == 1:
            del positions[t.symbol]
        for gain, long_term in parts:
            key = "lt" if long_term else "st"
            if gain > 0:
                b[f"{key}_gains"] += gain
            elif gain < 0:
                b[f"{key}_losses"] -= gain
    out = [{"year": fy, **_year_tax(b, r)} for fy, b in sorted(years.items())]
    return {"years": out, "total": _money(sum((_d(y["total"]) for y in out), _ZERO)),
            "rates_as_of": str(r["as_of"]),
            "basis": ("estimate for a resident individual, shown and not taken from cash; "
                      "no surcharge, basic-exemption shortfall or losses carried forward")}
