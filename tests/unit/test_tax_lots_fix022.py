"""FIX-022: the tax estimate at each lot's own cost, and SA-048's loose ends.

Expected figures are worked by hand in the docstrings, or by `_Shares`, an
oracle that keeps every share as its own object and never reads
core/portfolio/costs.py. Rates and helpers are SA-048's test file's.

- M1: a sale takes the oldest purchases first, each at its own cost.
- The fallback: where the purchases on record do not give the ledger's own
  average cost, the sale is priced at that average and counted.
- L2: a position whose instrument changed its code keeps its charges and dates.
- L1: a CSV import with a missing rate writes nothing.
"""
from __future__ import annotations

import json
import logging
import random
import textwrap
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction

import pytest

import services.api.routes.portfolio_api as papi
from backend.shared.schemas.portfolio import AppliedCorpAction, TradeCosts
from core.config import settings
from core.portfolio import autopilot as ap
from core.portfolio import costs
from core.portfolio import identity_reconcile as ir
from core.portfolio.corp_actions import apply_actions_to_holding
from core.portfolio.store import PortfolioStore, import_csv
from tests.unit.test_trading_costs_sa048 import (  # noqa: F401 - _pinned and client are fixtures
    CHECKED, D, _account, _advice, _pinned, _row, _year, client)


def _written(row, at: str):
    """`row` with another write time: a manual add carries an older buy date."""
    return row.model_copy(update={"ts": at})


def _classes(y: dict) -> dict:
    return {"short": (y["short_term"]["gains"], y["short_term"]["losses"]),
            "long": (y["long_term"]["gains"], y["long_term"]["losses"])}


# ---------------------------------------------------------------------------
# M1: lot by lot
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("old_px,new_px,average,short,long_,tax", [
    # Long 200 x (1,400 - 1,500) = -20,000; short 50 x (1,400 - 1,000) = +20,000. The long-term
    # loss never offsets the short-term gain: 20,000 x 20% = 4,000, cess 160. At the average: 0.
    (1500.0, 1000.0, 1400.0, (20_000.0, 0.0), (0.0, 20_000.0), 4_160.0),
    # Long 200 x 400 = +80,000; short 50 x (1,400 - 1,500) = -5,000. 75,000 is under the
    # exemption: 0. At the average (1,100) the short part alone reads 15,000 x 20.8% = 3,120.
    (1000.0, 1500.0, 1100.0, (0.0, 5_000.0), (80_000.0, 0.0), 0.0),
])
def test_the_cards_two_rows(old_px, new_px, average, short, long_, tax):
    """200 bought 2 Jun 2025 and 50 bought 13 Jul 2026, all sold at 1,400 on 15 Jul 2026."""
    rows = [_row("2025-06-02", "X", "BUY", 200, old_px, after=200),
            _row("2026-07-13", "X", "BUY", 50, new_px, after=250),
            _row("2026-07-15", "X", "SELL", 250, 1400.0, after=0, cost_basis=average,
                 realized=(1400.0 - average) * 250)]
    est = costs.tax_estimate(rows)
    y = _year(est, "2026-27")
    assert _classes(y) == {"short": short, "long": long_}
    assert est["total"] == tax and y["sales_at_average_cost"] == 0


def test_each_lot_carries_its_own_charges_and_its_part_of_the_sales():
    """100 at 100 (charges 30, STT 10 of them) on 10 Jan 2025, 100 at 200 (70, STT 20) on 4 May
    2026; 150 sold at 300 (90, STT 45) on 1 Jun 2026: the sale's 45 without STT is 0.30 a share.
    Long: 30,000 - 30 - 10,000 - 20 = 19,950. Short: 50 of the new lot, 15,000 - 15 - 10,000 -
    half of 50 = 4,960. The last 50, sold at 190 on 2 Jun with no charges: 9,500 - 10,000 - 25
    = -525, short."""
    rows = [_row("2025-01-10", "X", "BUY", 100, 100.0, after=100,
                 charges=TradeCosts(total=30.0, stt=10.0)),
            _row("2026-05-04", "X", "BUY", 100, 200.0, after=200,
                 charges=TradeCosts(total=70.0, stt=20.0)),
            _row("2026-06-01", "X", "SELL", 150, 300.0, after=50, cost_basis=150.0,
                 charges=TradeCosts(total=90.0, stt=45.0)),
            _row("2026-06-02", "X", "SELL", 50, 190.0, after=0, cost_basis=150.0)]
    y = _year(costs.tax_estimate(rows), "2026-27")
    assert _classes(y) == {"short": (4_960.0, 525.0), "long": (19_950.0, 0.0)}
    assert y["sales_at_average_cost"] == 0


def test_a_split_between_two_purchases_scales_only_the_first():
    """10 at 100 on 10 Jan 2025; a 2:1 split makes them 20 at 50; 10 more at 80 on 4 May 2026 (30
    held, average 60). 20 sold at 90 on 1 Jun 2026 are the old ones: long 20 x 40 = 800, nothing
    short. Another 2:1 split leaves 20 of the new lot at 40, sold at 45: short 100."""
    rows = [_row("2025-01-10", "S", "BUY", 10, 100.0, after=10),
            _row("2026-05-04", "S", "BUY", 10, 80.0, after=30),
            _row("2026-06-01", "S", "SELL", 20, 90.0, after=10, cost_basis=60.0),
            _row("2026-07-01", "S", "SELL", 20, 45.0, after=0, cost_basis=30.0)]
    y = _year(costs.tax_estimate(rows), "2026-27")
    assert _classes(y) == {"short": (100.0, 0.0), "long": (800.0, 0.0)}
    assert y["sales_at_average_cost"] == 0


def test_a_purchase_added_later_with_an_older_date_is_the_oldest_lot():
    """100 at 100 bought and written on 1 Jul 2026; on 2 Jul 50 at 80 are added by hand with a
    buy date of 1 Jan 2025 (150 held, average 14,000 / 150 = 93.3333). 60 sold at 110 on
    10 Dec 2026: the 50 older ones first, long 50 x 30 = 1,500, then 10 x 10 = 100 short."""
    rows = [_row("2026-07-01", "B", "BUY", 100, 100.0, after=100),
            _written(_row("2025-01-01", "B", "BUY", 50, 80.0, after=150),
                     "2026-07-02T10:00:00+00:00"),
            _row("2026-12-10", "B", "SELL", 60, 110.0, after=90, cost_basis=93.3333)]
    y = _year(costs.tax_estimate(rows), "2026-27")
    assert _classes(y) == {"short": (100.0, 0.0), "long": (1_500.0, 0.0)}
    assert y["sales_at_average_cost"] == 0


def test_a_sale_dated_before_the_purchase_written_first_still_takes_its_charges():
    """Production's ledger on 11 Dec 2026 had such rows: read by date, four stocks no longer held
    kept buy charges "open". 10 at 100 (charges 12, STT 10 of them) are written first with the date
    3 Jul 2026; their sale at 110 (charges 25, STT 11) is written after it with the date 2 Jul.
    Realized 100 less 37 = 63, nothing open. Gain: 1,100 - 14 - 1,000 - 2 = 84, short."""
    rows = [_written(_row("2026-07-03", "W", "BUY", 10, 100.0, after=10,
                          charges=TradeCosts(total=12.0, stt=10.0)), "2026-07-03T10:00:00+00:00"),
            _written(_row("2026-07-02", "W", "SELL", 10, 110.0, after=0, cost_basis=100.0,
                          realized=100.0, charges=TradeCosts(total=25.0, stt=11.0)),
                     "2026-07-03T10:00:01+00:00")]
    s = costs.cost_summary(rows)
    assert (s["realized"]["costs"], s["realized"]["net_of_costs"]) == (37.0, 63.0)
    assert s["costs"]["on_open_positions"] == 0.0
    y = _year(costs.tax_estimate(rows), "2026-27")
    assert _classes(y) == {"short": (84.0, 0.0), "long": (0.0, 0.0)}
    assert y["sales_at_average_cost"] == y["sales_without_purchase_date"] == 0


# ---------------------------------------------------------------------------
# The fallback: priced at the ledger's average, and counted
# ---------------------------------------------------------------------------

def test_shares_the_ledger_has_no_purchase_of_fall_back_until_the_position_is_sold_out():
    """200 held, only 100 (at 100) on record; the ledger's average is 150. 50 sold at 200: 50 x
    50 = 2,500, dated by the lot on record (long). The other 150 at 160: 1,500. Both counted.
    Bought again after that, 10 at 100 sold at 130 are priced by lot: 300, short."""
    rows = [_row("2025-01-10", "M", "BUY", 100, 100.0, after=200),
            _row("2026-05-04", "M", "SELL", 50, 200.0, after=150, cost_basis=150.0),
            _row("2026-05-05", "M", "SELL", 150, 160.0, after=0, cost_basis=150.0),
            _row("2027-04-05", "M", "BUY", 10, 100.0, after=10),
            _row("2027-05-04", "M", "SELL", 10, 130.0, after=0, cost_basis=100.0)]
    est = costs.tax_estimate(rows)
    y = _year(est, "2026-27")
    assert _classes(y) == {"short": (0.0, 0.0), "long": (4_000.0, 0.0)}
    assert (y["sales"], y["sales_at_average_cost"], y["sales_without_purchase_date"]) == (2, 2, 0)
    again = _year(est, "2027-28")
    assert _classes(again)["short"] == (300.0, 0.0) and again["sales_at_average_cost"] == 0


def test_a_purchase_onto_shares_with_no_record_falls_back():
    """100 held before the ledger began (cost unknown to it), 50 more bought at 120: the average
    of 90 is the ledger's. 150 sold at 100: +1,500 at the average, counted."""
    rows = [_row("2026-05-04", "P", "BUY", 50, 120.0, after=150),
            _row("2026-06-01", "P", "SELL", 150, 100.0, after=0, cost_basis=90.0)]
    y = _year(costs.tax_estimate(rows), "2026-27")
    assert _classes(y)["short"] == (1_500.0, 0.0) and y["sales_at_average_cost"] == 1


def test_a_cost_changed_by_more_than_a_split_falls_back():
    """100 at 1,000, 40% of the cost gone to a demerged company no record names: the holding's
    average is 600. Sold at 700 the gain is +10,000, not the -30,000 the purchase would give."""
    rows = [_row("2025-01-10", "Q", "BUY", 100, 1000.0, after=100),
            _row("2026-06-01", "Q", "SELL", 100, 700.0, after=0, cost_basis=600.0)]
    y = _year(costs.tax_estimate(rows), "2026-27")
    assert _classes(y) == {"short": (0.0, 0.0), "long": (10_000.0, 0.0)}
    assert y["sales_at_average_cost"] == 1


def test_a_sale_with_no_recorded_cost_reads_its_realized_profit_and_is_counted():
    """100 at 100; 40 sold at 130 by an old row with no cost basis, realized 1,200. Then 60 at
    90 against 100: the rest of the position stays at the ledger's average, -600."""
    rows = [_row("2026-05-04", "R", "BUY", 100, 100.0, after=100),
            _row("2026-06-01", "R", "SELL", 40, 130.0, after=60, realized=1_200.0),
            _row("2026-06-02", "R", "SELL", 60, 90.0, after=0, cost_basis=100.0)]
    y = _year(costs.tax_estimate(rows), "2026-27")
    assert _classes(y)["short"] == (1_200.0, 600.0)
    assert (y["sales_without_cost_basis"], y["sales_at_average_cost"]) == (1, 2)


def test_a_position_that_left_without_a_sale_lends_its_dates_to_no_later_one():
    """100 bought 10 Jan 2025 left the portfolio with no sale row. 100 bought at 200 on 4 May
    2026 (100 held after it, so none before) are sold at 250 on 1 Jun: +5,000, all short."""
    rows = [_row("2025-01-10", "V", "BUY", 100, 100.0, after=100),
            _row("2026-05-04", "V", "BUY", 100, 200.0, after=100),
            _row("2026-06-01", "V", "SELL", 100, 250.0, after=0, cost_basis=200.0)]
    y = _year(costs.tax_estimate(rows), "2026-27")
    assert _classes(y) == {"short": (5_000.0, 0.0), "long": (0.0, 0.0)}
    assert y["sales_at_average_cost"] == 0


# ---------------------------------------------------------------------------
# Random ledgers against an oracle that keeps every share apart
# ---------------------------------------------------------------------------

class _Shares:
    """One stock, share by share: [bought on, order bought, cost, charges]."""

    def __init__(self):
        self.shares: list[list] = []
        self.average = 0.0                     # as Holding.adj_avg_price keeps it

    def buy(self, day, qty, price, charges, order):
        held = len(self.shares)
        self.average = (self.average * held + price * qty) / (held + qty)
        self.shares += [[day, order, Fraction(str(price)), Fraction(str(charges)) / qty]
                        for _ in range(qty)]

    def split(self, ratio):
        self.shares = [[d, o, cost / ratio, charges / ratio]
                       for d, o, cost, charges in self.shares for _ in range(ratio)]
        self.average /= ratio

    def sell(self, day, qty, price, charges) -> list[tuple[bool, Fraction]]:
        self.shares.sort(key=lambda s: (s[0], s[1]))
        sold, self.shares = self.shares[:qty], self.shares[qty:]
        each = Fraction(str(price)) - Fraction(str(charges)) / qty
        parts: dict[tuple, Fraction] = {}
        for bought, order, cost, carried in sold:
            parts[bought, order] = parts.get((bought, order), Fraction(0)) + each - cost - carried
        return [((day.year, day.month, day.day) > (b.year + 1, b.month, b.day), gain)
                for (b, _), gain in parts.items()]


def _fy(day: date) -> str:
    first = day.year - (day.month < 4)
    return f"{first}-{str(first + 1)[2:]}"


def _owed(short_gain, short_loss, long_gain, long_loss) -> float:
    """The year's tax, the set-off written the other way round: a short-term loss no gain of its
    own absorbed lowers the long-term net, never the reverse."""
    short = short_gain - short_loss
    long_ = max(Fraction(0), long_gain - long_loss)
    if short < 0:
        long_, short = max(Fraction(0), long_ + short), Fraction(0)
    return float((short * 20 + max(Fraction(0), long_ - 125_000) * Fraction(25, 2)) / 100
                 * Fraction(104, 100))


def _random_ledger(seed: int):
    """(rows, the oracle's parts per year, each symbol's gains, the rows' net money per symbol,
    the symbols fully sold). Purchases, some dated up to 20 months back, 2:1 and 5:1 splits,
    partial and full sales, one to three stocks interleaved."""
    rng = random.Random(seed)
    books = {f"S{i}": _Shares() for i in range(rng.randint(1, 3))}
    day, rows = date(2024, 5, 6), []
    years: dict[str, list] = {}
    gained = {s: Fraction(0) for s in books}
    money = {s: Fraction(0) for s in books}
    for n in range(rng.randint(6, 22)):
        day += timedelta(days=rng.randint(1, 130))
        symbol = rng.choice(sorted(books))
        book = books[symbol]
        held = len(book.shares)
        price = round(rng.uniform(20, 3000), 2)
        stt, other = round(rng.uniform(0, 60), 2), round(rng.uniform(0, 40), 2)
        charges = TradeCosts(total=round(stt + other, 2), stt=stt)
        at = f"{day}T10:00:{n:02d}+00:00"
        if held and held < 60 and rng.random() < 0.2:
            book.split(rng.choice([2, 5]))
        elif held and rng.random() < 0.5:
            qty = held if rng.random() < 0.35 else rng.randint(1, held)
            rows.append(_written(_row(day.isoformat(), symbol, "SELL", qty, price,
                                      after=held - qty, cost_basis=round(book.average, 4),
                                      charges=charges, tid=f"{seed}-{n}"), at))
            for long_, gain in book.sell(day, qty, price, other):
                years.setdefault(_fy(day), []).append((long_, gain))
                gained[symbol] += gain
            money[symbol] += Fraction(str(price)) * qty - Fraction(str(other))
        else:
            qty = rng.randint(1, 40)
            bought = day - timedelta(days=rng.randint(30, 600)) if rng.random() < 0.25 else day
            book.buy(bought, qty, price, other, n)
            rows.append(_written(_row(bought.isoformat(), symbol, "BUY", qty, price,
                                      after=held + qty, charges=charges, tid=f"{seed}-{n}"), at))
            money[symbol] -= Fraction(str(price)) * qty + Fraction(str(other))
    return rows, years, gained, money, {s for s, b in books.items() if not b.shares}


def test_property_random_ledgers_match_the_share_by_share_oracle():
    """400 ledgers. Every year's gains and losses by class, and its tax, are the oracle's; no sale
    falls back; and a stock fully sold gained what its rows' money says, which is the average
    method's total too."""
    seen = {"long": 0, "short": 0, "closed": 0, "taxed": 0}
    for seed in range(400):
        rows, years, gained, money, closed = _random_ledger(seed)
        est = costs.tax_estimate(rows)
        assert [y["year"] for y in est["years"]] == sorted(years), seed
        for y in est["years"]:
            parts = years[y["year"]]
            sums = {(lng, up): sum((abs(g) for is_long, g in parts
                                    if is_long == lng and (g > 0) == up), Fraction(0))
                    for lng in (False, True) for up in (False, True)}
            assert _classes(y) == {
                "short": (pytest.approx(float(sums[False, True]), abs=0.006),
                          pytest.approx(float(sums[False, False]), abs=0.006)),
                "long": (pytest.approx(float(sums[True, True]), abs=0.006),
                         pytest.approx(float(sums[True, False]), abs=0.006))}, (seed, y["year"])
            assert y["total"] == pytest.approx(
                _owed(sums[False, True], sums[False, False], sums[True, True],
                      sums[True, False]), abs=0.02), (seed, y["year"])
            assert y["sales_at_average_cost"] == y["sales_without_purchase_date"] == 0, seed
            seen["long"] += any(p[0] for p in parts)
            seen["short"] += any(not p[0] for p in parts)
            seen["taxed"] += y["total"] > 0
        for symbol in closed:
            own = [r for r in rows if r.symbol == symbol]
            net = sum((y["short_term"]["gains"] - y["short_term"]["losses"]
                       + y["long_term"]["gains"] - y["long_term"]["losses"]
                       for y in costs.tax_estimate(own)["years"]), 0.0)
            assert net == pytest.approx(float(money[symbol]), abs=0.03), (seed, symbol)
            assert gained[symbol] == money[symbol]         # the oracle's own arithmetic
            seen["closed"] += bool(own)
    assert min(seen.values()) > 100, seen


def test_property_a_lost_purchase_row_is_never_silent():
    """400 ledgers, each with one random BUY row missing. Whatever that moves in a year's gains,
    tax or years, a sale is counted as priced at the average (or as without a purchase date): the
    estimate is never wrong and silent."""
    moved = 0
    for seed in range(400):
        rows, *_ = _random_ledger(seed)
        buys = [i for i, t in enumerate(rows) if t.side == "BUY"]
        lost = random.Random(seed).choice(buys)
        whole = costs.tax_estimate(rows)
        short = costs.tax_estimate(rows[:lost] + rows[lost + 1:])
        same = all(_classes(a)[c] == pytest.approx(_classes(b)[c], abs=0.02)
                   for a, b in zip(whole["years"], short["years"]) for c in ("short", "long"))
        counted = sum(y["sales_at_average_cost"] for y in short["years"])
        assert same or counted, seed
        moved += not same
    assert moved > 100


def test_property_a_better_price_never_lowers_the_tax():
    """One sale's price raised by 10%, on 200 ledgers: the estimate never falls."""
    moved = 0
    for seed in range(200):
        rows, *_ = _random_ledger(seed)
        sales = [i for i, t in enumerate(rows) if t.side == "SELL"]
        if not sales:
            continue
        i = random.Random(seed).choice(sales)
        dearer = list(rows)
        price = round(rows[i].price * 1.1, 2)
        dearer[i] = rows[i].model_copy(update={"price": price,
                                               "value": round(price * rows[i].qty, 2)})
        before, after = costs.tax_estimate(rows)["total"], costs.tax_estimate(dearer)["total"]
        assert after >= before - 0.02, seed
        moved += after > before
    assert moved > 50


def test_property_the_apps_own_ledgers_never_fall_back(client, tmp_path, monkeypatch):  # noqa: F811
    """30 accounts through the real paths: positions added by hand, some with an old buy date,
    then traded by the executor with a split applied in between, and all sold at the end. Every
    sale is priced by lot, and the gains add up to what the ledger's rows paid and received."""
    sales = split = 0
    for seed in range(30):
        rng = random.Random(seed)
        monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path / f"a{seed}"))
        s = _account(tmp_path / f"a{seed}", cash=2_000_000.0)
        marks = {f"S{i}": round(rng.uniform(50, 900), 2) for i in range(3)}
        for sym, px in marks.items():
            for bought in ("2025-02-03", "2026-08-03")[:rng.randint(1, 2)]:
                assert client.post("/portfolio/holdings", json={
                    "symbol": sym, "sector": "power", "qty": rng.randint(10, 90),
                    "buy_date": bought, "price": round(px * rng.uniform(0.6, 1.4), 2)}).status_code == 200
        days = [D + timedelta(days=i) for i in range(0, 14) if (D + timedelta(days=i)).weekday() < 5]
        for n, day in enumerate(days):
            monkeypatch.setattr(ap, "_today_ist", lambda d=day: d)
            if n == 3:
                p = s.load()
                h = rng.choice(p.holdings) if p.holdings else None
                if h is not None:
                    split += apply_actions_to_holding(h, [AppliedCorpAction(
                        key=f"{h.symbol}|x", ex_date=day.isoformat(), kind="split", desc="x",
                        ratio=2.0, applied_on=day.isoformat())], day)[0]
                    s.save(p)
                    marks[h.symbol] = round(marks[h.symbol] / 2, 2)
            marks = {k: round(v * rng.uniform(0.9, 1.1), 2) for k, v in marks.items()}
            last = n == len(days) - 1
            advice = [_advice(h.symbol, "EXIT" if last else rng.choice(["HOLD", "ADD", "TRIM"]),
                              marks[h.symbol], day=day, confidence=rng.random())
                      for h in s.load().holdings]
            ap.execute_advice(s, s.load(), advice, dict(marks), day)
        assert s.load().holdings == []
        rows = s.load_transactions(limit=10_000)
        est = costs.tax_estimate(rows)
        assert sum(y["sales_at_average_cost"] for y in est["years"]) == 0, seed
        net = sum(y["short_term"]["gains"] - y["short_term"]["losses"]
                  + y["long_term"]["gains"] - y["long_term"]["losses"] for y in est["years"])
        paid = sum((1 if t.side == "SELL" else -1) * t.value - t.costs.total + t.costs.stt
                   for t in rows)
        assert net == pytest.approx(paid, abs=0.01 * len(rows)), seed
        sales += sum(y["sales"] for y in est["years"])
    assert sales > 150 and split == 30


# ---------------------------------------------------------------------------
# L2: an instrument that changed its code keeps its charges and dates
# ---------------------------------------------------------------------------

EVIDENCE = '[{source: "NSE circular", ref: "NSE/CML/2026/0002", date: 2026-06-01}]'
REGISTRY = f"""
version: 1
instruments:
  OLDCO:
    segments:
      - {{until: 2026-06-15, status: active, symbol: OLDCO.NS, basis: OLDCO}}
      - {{from: 2026-06-15, status: active, symbol: NEWCO.NS, basis: NEWCO, via: relisting,
         evidence: {EVIDENCE},
         successors: [{{ticker: NEWCO, ratio: 1, cost_fraction: 1.0}}]}}
  PARENT:
    segments:
      - {{until: 2026-06-15, status: active, symbol: PARENT.NS, basis: PARENT}}
      - {{from: 2026-06-15, status: active, symbol: PARENTA.NS, basis: PARENTA, via: demerger,
         evidence: {EVIDENCE},
         successors: [{{ticker: PARENTA, ratio: 1, cost_fraction: 0.6}},
                      {{ticker: PARENTB, ratio: 1, cost_fraction: 0.4}}]}}
"""


@pytest.fixture
def reconciled(tmp_path, monkeypatch, client):  # noqa: F811
    """`reconciled(symbol, qty, price, bought)`: the position added through the app, then replaced
    by its successors by the operator's real plan and apply."""
    path = tmp_path / "instruments.yaml"
    path.write_text(textwrap.dedent(REGISTRY), encoding="utf-8")
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(path))
    monkeypatch.setattr(papi, "close_on", lambda symbol, day: 500.0)
    monkeypatch.setattr(papi, "session_close",
                        lambda sym, d: (papi.SessionClose(500.0, d, "agree"), d))
    s = _account(tmp_path, cash=1_000_000.0)

    def run(symbol, qty, price, bought):
        r = client.post("/portfolio/holdings", json={"symbol": symbol, "sector": "power", "qty": qty,
                                                     "buy_date": bought, "price": price})
        assert r.status_code == 200
        doc = ir.plan(on=D, base_dir=str(tmp_path))
        ir.apply(doc, doc["plan_digest"], base_dir=str(tmp_path))
        return s
    return run


def test_a_renamed_position_keeps_its_buy_charges_and_dates(reconciled, client):  # noqa: F811
    """RV5's case. OLDCO, 100 at 500 on 10 Jan 2025, pays 59.38 (STT 50, stamp 7.50, NSE 1.54,
    SEBI 0.05, GST 0.29), becomes NEWCO, and NEWCO is sold at 600: 77.58 (STT 60, NSE 1.84, SEBI
    0.06, GST 0.34, DP 15.34). Realized 10,000 less 136.96 = 9,863.04, which is equity less the
    money put in. Long-term: 60,000 - 17.58 - 50,000 - 9.38 = 9,973.04."""
    s = reconciled("OLDCO", 100, 500.0, "2025-01-10")
    assert [h.symbol for h in s.load().holdings] == ["NEWCO"]
    held = client.get("/portfolio/performance").json()
    assert held["costs"]["on_open_positions"] == 59.38

    [sale] = ap.execute_advice(s, s.load(), [_advice("NEWCO", "EXIT", 600.0)], {"NEWCO": 600.0}, D)
    assert sale.costs.total == 77.58
    d = client.get("/portfolio/performance").json()
    assert d["realized"]["gross"] == 10_000.0
    assert (d["realized"]["costs"], d["realized"]["net_of_costs"]) == (136.96, 9_863.04)
    assert d["costs"]["on_open_positions"] == 0.0
    assert d["total_equity"] - d["capital_in"] == pytest.approx(9_863.04, abs=0.005)
    [y] = d["tax_estimate"]["years"]
    assert _classes(y) == {"short": (0.0, 0.0), "long": (9_973.04, 0.0)}
    assert (y["sales_at_average_cost"], y["sales_without_purchase_date"], y["total"]) == (0, 0, 0.0)


def test_a_demergers_successors_share_the_charges_by_cost(reconciled, client):  # noqa: F811
    """PARENT, 100 at 1,000 on 5 May 2025, pays 118.74 (STT 100). PARENTA takes 60% of the cost:
    sold at 700 it pays 87.96 (STT 70) and carries 71.24; PARENTB keeps 47.50 open. Long-term:
    70,000 - 17.96 - 60,000 - 60% of 18.74 = 9,970.80."""
    s = reconciled("PARENT", 100, 1000.0, "2025-05-05")
    ap.execute_advice(s, s.load(), [_advice("PARENTA", "EXIT", 700.0)], {"PARENTA": 700.0}, D)
    d = client.get("/portfolio/performance").json()
    assert d["realized"]["costs"] == pytest.approx(159.20)
    assert d["costs"]["on_open_positions"] == 47.50
    [y] = d["tax_estimate"]["years"]
    assert _classes(y) == {"short": (0.0, 0.0), "long": (9_970.80, 0.0)}
    assert y["sales_at_average_cost"] == 0


def test_a_continuing_company_is_topped_up_and_its_child_splits():
    """PARENT, 100 at 1,000 (Jan 2025), keeps its code with 60% of the cost (600 a share); CHILD
    comes one for two with 40% (50 at 800). 50 PARENT more at 700, then 120 sold at 800: long 100 x
    200 = 20,000, short 20 x 100 = 2,000. CHILD splits 2:1 (100 at 400), sold at 450: long 5,000."""
    moves = [costs.IdentityMove(datetime(2026, 6, 15, tzinfo=timezone.utc), "PARENT",
                                (("PARENT", 1.0, 0.6), ("CHILD", 0.5, 0.4)))]
    rows = [_row("2025-01-10", "PARENT", "BUY", 100, 1000.0, after=100,
                 charges=TradeCosts(total=50.0, stt=50.0)),
            _row("2026-06-16", "PARENT", "BUY", 50, 700.0, after=150),
            _row("2026-07-01", "PARENT", "SELL", 120, 800.0, after=30,
                 cost_basis=round(95_000 / 150, 4)),
            _row("2026-07-02", "CHILD", "SELL", 100, 450.0, after=0, cost_basis=400.0)]
    y = _year(costs.tax_estimate(rows, moves=moves), "2026-27")
    assert _classes(y) == {"short": (2_000.0, 0.0), "long": (25_000.0, 0.0)}
    assert y["sales_at_average_cost"] == 0
    # The buy's 50: 30 stay with PARENT, of which 120 / 150 are sold with it, and 20 go to CHILD.
    sales, still_open = costs.sale_costs(rows, moves=moves)
    assert [(t.symbol, t.carried) for t in sales] == [("PARENT", 24.0), ("CHILD", 20.0)]
    assert still_open == {"PARENT": (6.0, 0.0)}


def test_the_recorded_moves_are_read_back_and_a_bad_line_is_named(reconciled, caplog):
    s = reconciled("PARENT", 10, 100.0, "2026-05-04")
    path = s._dir / "identity_reconciliations.jsonl"
    good = path.read_text(encoding="utf-8")
    undated = json.dumps({**json.loads(good), "ts": "never"})
    path.write_text("{half a line\n\n" + undated + "\n" + good, encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        [move] = ir.applied_moves(s)
    assert move.symbol == "PARENT" and move.at.tzinfo is not None
    assert move.successors == (("PARENTA", 1.0, pytest.approx(0.6)),
                               ("PARENTB", 1.0, pytest.approx(0.4)))
    named = [r.getMessage() for r in caplog.records if "left out" in r.getMessage()]
    assert len(named) == 2 and "line 1 " in named[0] and "line 3 " in named[1]


def test_an_account_with_no_reconciliation_has_no_moves(tmp_path):
    assert ir.applied_moves(_account(tmp_path, cash=1.0)) == []


# ---------------------------------------------------------------------------
# L1: no half import
# ---------------------------------------------------------------------------

CSV = ("symbol,sector,qty,avg_buy_price,buy_date\n"
       "INFY,it_sector,4,1500,2026-07-01\n"
       "TCS,it_sector,2,,2026-07-01\n")


@pytest.mark.parametrize("key", ["stt_pct", "dp_charge_inr", "as_of"])
def test_a_csv_import_with_a_missing_rate_writes_nothing(tmp_path, monkeypatch, key):
    s = _account(tmp_path, cash=1_000.0)
    before = {p.name: p.read_bytes() for p in s._dir.iterdir() if p.suffix == ".json"}
    monkeypatch.setattr(settings, "PORTFOLIO_COSTS", {k: v for k, v in CHECKED.items() if k != key})
    asked = []
    with pytest.raises(ValueError, match=key):
        import_csv(CSV, user_id="primary", base_dir=str(tmp_path),
                   price_lookup=lambda sym, d: asked.append(sym) or 3000.0)
    assert {p.name: p.read_bytes() for p in s._dir.iterdir() if p.suffix == ".json"} == before
    assert s.load_transactions() == [] and asked == []


def test_a_row_whose_charges_cannot_be_worked_out_leaves_the_others_whole(tmp_path):
    """A quantity of "nan" is that row's error. INFY's 4 at 1,500 are imported with their row and
    their money in: 6,000 + 7.12 (STT 6, stamp 0.90, NSE 0.18, SEBI 0.01, GST 0.03)."""
    s = _account(tmp_path, cash=1_000.0)
    out = import_csv(CSV.replace("TCS,it_sector,2,,", "TCS,it_sector,nan,3000,"),
                     user_id="primary", base_dir=str(tmp_path))
    assert out["imported"] == 1 and [e["row"] for e in out["errors"]] == [3]
    p = PortfolioStore(user_id="primary", base_dir=str(tmp_path)).load()
    assert [h.symbol for h in p.holdings] == ["INFY"]
    assert p.capital_in == pytest.approx(1_000.0 + 6_000.0 + 7.12, abs=1e-6)
    [row] = s.load_transactions()
    assert (row.symbol, row.holding_qty_after, row.costs.total) == ("INFY", 4.0, 7.12)
