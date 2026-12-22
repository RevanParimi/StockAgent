"""
PR-027: holdings that fall together, measured and recorded only.

The caps look at one stock and one sector at a time, so twelve holdings in nine
sectors can still be one bet. Each review day this records how the holdings
moved together over the last SESSIONS daily returns, and, for each buy
candidate, whether the group that candidate moves with would be above FLAG_PCT
of the whole portfolio with it. **It reads and records; nothing is bought, sold or
sized on it.** A rule that stops a buy needs the owner's word, after 8 weeks of
rows with the flagged buys' results beside the unflagged ones (the card).

**The measure** (fixed here, not read from a setting, so the rows of different
weeks stay comparable):

- Prices: NSE's daily closes up to the review session, one row a stock a day,
  splits and bonuses converted (core/discovery/price_view.read_view). A stock
  with under MIN_RETURNS daily returns is left out and named.
- *Separate bets*: the diversification ratio squared, by value: the sum of each
  holding's weighted volatility over the holdings' volatility as one book,
  squared. Identical holdings read 1; unrelated, equal ones read their number.
- *Groups*: stocks merged while the average correlation between two groups is
  TOGETHER_CORR or more (average linkage, so a chain of pairs is not one
  group). A group needs two stocks; its share is of total equity.
- *Nifty pull*: the measured stocks' beta to the NIFTY 50 over the same
  sessions, with the index units held at 1 and cash at 0.
- *Candidates*, flagged when the group the candidate itself moves with is above
  FLAG_PCT with it. A stock bought or topped up that day (the day's autopilot
  BUY rows in the ledger, so a re-run reads the same) is added in ledger order
  to the book as it was before the day's buys, so two buys that make a group
  together are seen; a shelf idea not held, and not sold by the autopilot that
  day, is then tried, at one new position's budget, against the book after them.
  Ideas are tried only for a book the autopilot can buy for.

**Rows** (`data/portfolio/<user>/holdings_together.jsonl`, one a review day,
append-only, written by the 16:30 pipeline after the day's trades). A day whose
prices cannot be read writes no row, and so does a late run for a past day: the
book it would read is today's.
"""
from __future__ import annotations

import logging
import math
from datetime import date
from typing import Callable, Iterable

import pandas as pd

from core.config import settings
from core.portfolio import parking, sizing

logger = logging.getLogger(__name__)

SESSIONS = 60
MIN_RETURNS = 30
TOGETHER_CORR = 0.5
FLAG_PCT = 40.0


# -- Prices ---------------------------------------------------------------------------

def load_returns(day: date, *, eod=None, actions=None) -> tuple[pd.DataFrame, list[str]]:
    """(daily returns, session by symbol, over the SESSIONS + 1 sessions ending
    on or before `day`, the first of which has none; what the price view says is
    missing). Nothing dated after `day` is read."""
    from core.discovery.price_view import read_view
    from services.data.fetchers.corporate_action_list import load_action_list
    from services.data.stores.eod_store import EodStore

    window = (eod or EodStore()).load_window(end=day, sessions=SESSIONS + 1)
    if window.empty:
        return pd.DataFrame(), []
    view = read_view(window, actions if actions is not None else load_action_list(),
                     as_of=day.isoformat())
    frame = view.current
    closes = frame.pivot_table(index="date", columns="symbol", values="close",
                               aggfunc="last").sort_index()
    closes = closes.where(closes > 0)
    return closes.pct_change(fill_method=None), list(view.checks)


def nifty_returns(sessions: list[str]) -> pd.Series:
    """The NIFTY 50's daily returns on `sessions` (the first has none)."""
    from core.audit.benchmark import BenchmarkSeries
    bench = BenchmarkSeries()
    days = [date.fromisoformat(d) for d in sessions]
    bench.preload(days[0], days[-1])
    closes = pd.Series([bench.close_on(d) for d in days], index=sessions, dtype=float)
    return closes.pct_change(fill_method=None)


class Reader:
    """One run's prices: read once, when the first portfolio needs them."""

    def __init__(self, day: date, *, returns: Callable | None = None,
                 nifty: Callable | None = None) -> None:
        self.day = day
        self._returns_fn = returns or (lambda: load_returns(day))
        self._nifty_fn = nifty or nifty_returns
        self._returns: tuple[pd.DataFrame, list[str]] | None = None
        self._nifty: pd.Series | None = None
        self._nifty_read = False

    def returns(self) -> tuple[pd.DataFrame, list[str]]:
        if self._returns is None:
            self._returns = self._returns_fn()
        return self._returns

    def nifty(self) -> pd.Series | None:
        """None when the index's closes cannot be read."""
        if not self._nifty_read:
            self._nifty_read = True
            rets, _checks = self.returns()
            try:
                self._nifty = self._nifty_fn(list(rets.index))
            except Exception as exc:
                logger.warning("[together] NIFTY closes unread: %s", exc)
        return self._nifty


def _series(returns: pd.DataFrame, symbol: str, day: date) -> pd.Series | None:
    """The stock's returns under its NSE code, None under MIN_RETURNS of them."""
    from backend.shared.data.fetchers.symbol_resolver import nse_symbol
    key = nse_symbol(symbol, day).upper()
    if key not in returns.columns:
        return None
    series = returns[key]
    return series if series.count() >= MIN_RETURNS else None


def _table(returns: pd.DataFrame, symbols: Iterable[str], day: date
           ) -> tuple[pd.DataFrame, list[str]]:
    """(returns of the symbols with enough history, under the book's own names;
    the symbols left out)."""
    held, left_out = {}, []
    for symbol in sorted(set(symbols)):
        series = _series(returns, symbol, day)
        if series is None:
            left_out.append(symbol)
        else:
            held[symbol] = series
    return pd.DataFrame(held, index=returns.index), left_out


# -- The measure ----------------------------------------------------------------------

def groups(corr: pd.DataFrame) -> list[list[str]]:
    """The groups of two or more that move together (average linkage)."""
    values = corr.fillna(0.0).to_numpy()
    names = list(corr.columns)
    clusters = [[i] for i in range(len(names))]

    def linkage(a: list[int], b: list[int]) -> float:
        return sum(values[i, j] for i in a for j in b) / (len(a) * len(b))

    while len(clusters) > 1:
        score, i, j = max((linkage(clusters[i], clusters[j]), i, j)
                          for i in range(len(clusters)) for j in range(i + 1, len(clusters)))
        if score < TOGETHER_CORR:
            break
        clusters[i] += clusters.pop(j)
    return [sorted(names[k] for k in c) for c in clusters if len(c) > 1]


def _bets(values: pd.Series, table: pd.DataFrame, corr: pd.DataFrame) -> float | None:
    total = float(values.sum())
    if total <= 0 or len(values) < 2:
        return None
    risk = (values / total * table.std()).to_numpy()
    matrix = corr.fillna(0.0).to_numpy(copy=True)
    for i in range(len(matrix)):
        matrix[i, i] = 1.0
    variance = float(risk @ matrix @ risk)
    if not variance > 0:
        return None
    return min(max(float(risk.sum()) ** 2 / variance, 1.0), float(len(values)))


def measure(values: dict[str, float], equity: float, returns: pd.DataFrame,
            day: date) -> dict:
    """The book `values` (rupees by symbol) as a set of bets."""
    table, left_out = _table(returns, values, day)
    corr = table.corr(min_periods=MIN_RETURNS)
    held = pd.Series({s: values[s] for s in table.columns}, dtype=float)
    found = sorted(({"symbols": g,
                     "share_pct": round(sum(values[s] for s in g) / equity * 100.0, 2)}
                    for g in groups(corr)), key=lambda g: (-g["share_pct"], g["symbols"])
                   ) if equity > 0 else []
    pairs = [corr.iat[i, j] for i in range(len(corr)) for j in range(i + 1, len(corr))]
    pairs = [float(p) for p in pairs if math.isfinite(p)]
    bets = _bets(held, table, corr)
    return {"holdings": len(values), "measured": len(table.columns), "left_out": left_out,
            "bets": None if bets is None else round(bets, 2),
            "avg_correlation": round(sum(pairs) / len(pairs), 3) if pairs else None,
            "groups": found, "largest": found[0] if found else None}


def nifty_move(values: dict[str, float], equity: float, parked: float,
               returns: pd.DataFrame, nifty: pd.Series | None, day: date) -> float | None:
    """What the book has moved for a 1% move of the NIFTY 50: the measured
    stocks' beta on their value, the index units at 1, cash at 0; the holdings
    left out are left out of the equity too."""
    if nifty is None:
        return None
    table, left_out = _table(returns, values, day)
    base = equity - sum(values[s] for s in left_out)
    if table.empty or not len(table.columns) or base <= 0:
        return None
    weights = pd.Series({s: values[s] for s in table.columns}, dtype=float)
    present = table.notna().mul(weights, axis=1).sum(axis=1)
    book = table.fillna(0.0).mul(weights, axis=1).sum(axis=1) / present.where(present > 0)
    both = pd.concat([book, nifty.reindex(table.index)], axis=1, keys=["book", "nifty"]).dropna()
    variance = both["nifty"].var() if len(both) >= MIN_RETURNS else 0.0
    if not variance > 0:
        return None
    beta = float(both["book"].cov(both["nifty"]) / variance)
    return round((beta * float(weights.sum()) + parked) / base, 2)


def flags(base: dict[str, float], equity: float, candidates: list[dict],
          returns: pd.DataFrame, day: date) -> list[dict]:
    """Each candidate with the group it would move with: `group_pct` is that
    group's share of equity with it, `before_pct` the same less what it adds
    (both None when it would move with nothing). A bought candidate stays in
    the book for the ones after it."""
    book = dict(base)
    rows = []
    for c in candidates:
        row = {k: c[k] for k in ("symbol", "kind", "bought")}
        row["add_inr"] = round(c["add_inr"], 2)
        with_it = dict(book)
        with_it[c["symbol"]] = with_it.get(c["symbol"], 0.0) + c["add_inr"]
        if c["bought"]:
            book = with_it
        if _series(returns, c["symbol"], day) is None:
            rows.append({**row, "flagged": None,
                         "why": f"under {MIN_RETURNS} sessions of prices"})
            continue
        own = next((g for g in measure(with_it, equity, returns, day)["groups"]
                    if c["symbol"] in g["symbols"]), None)
        share = own["share_pct"] if own else None
        rows.append({**row, "group_pct": share,
                     "before_pct": None if share is None
                     else round(share - c["add_inr"] / equity * 100.0, 2),
                     "flagged": share is not None and share > FLAG_PCT})
    return rows


# -- The day's row --------------------------------------------------------------------

def _values(portfolio, marks: dict[str, float]) -> dict[str, float]:
    values: dict[str, float] = {}
    for h in portfolio.holdings:
        value = sizing.marked_value(h, marks)
        if value > 0:
            values[h.symbol] = values.get(h.symbol, 0.0) + value
    return values


def _candidates(portfolio, marks: dict[str, float], txns: Iterable, ideas: Iterable,
                day: date) -> tuple[dict[str, float], list[dict]]:
    """(the book before the day's buys; the candidates: the day's autopilot buys
    in ledger order, then the shelf ideas not held). Index units are not stock
    picks (parking.is_parking). A stock the autopilot sold that day is no
    candidate, and a book it cannot buy for has no idea candidates."""
    from core.portfolio import deployment
    bought: dict[str, float] = {}
    sold: set[str] = set()
    for t in txns:
        if (str(t.date)[:10] != day.isoformat() or t.source != "autopilot"
                or parking.is_parking(t)):
            continue
        if t.side == "BUY":
            bought[t.symbol] = bought.get(t.symbol, 0.0) + t.qty * marks.get(t.symbol, t.price)
        else:
            sold.add(t.symbol)
    held = _values(portfolio, marks)
    base = dict(held)
    for symbol, value in bought.items():
        base[symbol] = base.get(symbol, 0.0) - value
    base = {s: v for s, v in base.items() if v > 0.5}        # half a rupee: float residue
    found = [{"symbol": s, "add_inr": v, "bought": True,
              "kind": "top_up" if s in base else "new"} for s, v in bought.items()]
    # The executor's three conditions (core/portfolio/autopilot.py).
    if (settings.AUTOPILOT_ENABLED and portfolio.autopilot
            and portfolio.cash_deployable is not None):
        budget = deployment.breadth(portfolio.user_id).position_inr(
            sizing.total_equity(portfolio, marks))
        offered = sorted({i.symbol for i in ideas} - set(held) - set(bought) - sold)
        found += [{"symbol": s, "add_inr": budget, "bought": False, "kind": "idea"}
                  for s in offered]
    return base, found


def _is_past(store, portfolio, stored: list[dict], day: date) -> bool:
    """Whether something later than `day` is on file: the book now is not that
    day's."""
    seen = [str(r.get("date") or "") for r in stored]
    seen += [str(r.get("date") or "") for r in store.load_value_history(limit=1)]
    seen.append(str(portfolio.last_autopilot_run or ""))
    return any(d[:10] > day.isoformat() for d in seen)


def write_day(store, portfolio, marks: dict[str, float], day: date, *, reader: Reader,
              ideas: Iterable = ()) -> dict | None:
    """Record the day's row for `portfolio` (after the day's trades). Returns
    the row written, or None (no holdings, already written, a past day, or no
    prices)."""
    if not portfolio.holdings:
        return None
    stored = store.load_together()
    if any(str(r.get("date"))[:10] == day.isoformat() for r in stored):
        return None
    if _is_past(store, portfolio, stored, day):
        logger.info("[together] %s is past for %s; no row", day.isoformat(), portfolio.user_id)
        return None
    returns, checks = reader.returns()
    if returns.empty:
        logger.warning("[together] no price history up to %s; no row for %s",
                       day.isoformat(), portfolio.user_id)
        return None
    values = _values(portfolio, marks)
    equity = sizing.total_equity(portfolio, marks)
    base, candidates = _candidates(portfolio, marks, store.load_transactions(limit=2000),
                                   ideas, day)
    row = {"date": day.isoformat(), "closes_to": str(returns.index[-1]),
           "sessions": len(returns) - 1, "book": measure(values, equity, returns, day),
           "nifty_move": nifty_move(values, equity, sizing.parked_value(portfolio, marks),
                                    returns, reader.nifty(), day),
           "candidates": flags(base, equity, candidates, returns, day),
           "checks": checks}
    return row if store.append_together_once(row) else None


# -- The scorecard --------------------------------------------------------------------

def scorecard_block(rows: Iterable[dict], start: date, end: date,
                    after: str | None = None) -> dict | None:
    """The last row, and the candidates of every row this report covers; None
    when there is none. `after` is the last row's date in the previous week's
    report: a week's last session is reviewed on the next trading day, after
    that week's report is stored, so this one counts it."""
    def covered(day: str) -> bool:
        return (day > after if after else day >= start.isoformat()) and day <= end.isoformat()

    week = [r for r in rows if isinstance(r, dict) and isinstance(r.get("book"), dict)
            and covered(str(r.get("date"))[:10])]
    if not week:
        return None
    last = max(week, key=lambda r: str(r["date"]))
    every = [c for r in week for c in r.get("candidates") or []]
    seen = [c for c in every if c.get("flagged") is not None]
    return {"date": last["date"], "closes_to": last.get("closes_to"), "book": last["book"],
            "nifty_move": last.get("nifty_move"),
            "candidates": len({c["symbol"] for c in seen}),
            "unmeasured": len({c["symbol"] for c in every} - {c["symbol"] for c in seen}),
            "flagged": sorted({c["symbol"] for c in seen if c["flagged"]}),
            "flagged_bought": sorted({c["symbol"] for c in seen
                                      if c["flagged"] and c["bought"]})}


def _short(iso: str | None) -> str:
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return "?"
    return f"{d.day} {d.strftime('%b')}"


def together_text(block: dict) -> str:
    book = block["book"]
    left = (f" Not measured, under {MIN_RETURNS} sessions of prices: "
            f"{', '.join(book['left_out'])}." if book["left_out"] else "")
    if book["bets"] is None:
        return f"Too few holdings with enough prices to measure ({book['measured']})." + left
    who = (f"Your {book['measured']} holdings" if not book["left_out"]
           else f"The {book['measured']} of your {book['holdings']} holdings measured")
    bets = max(1, math.floor(book["bets"] + 0.5))
    text = (f"{who} behave like about {bets} separate bet{'' if bets == 1 else 's'} "
            f"(prices to {_short(block['closes_to'])}).")
    largest = book["largest"]
    if largest:
        text += (f" The largest group that moves together is {largest['share_pct']:.0f}% of "
                 f"your whole portfolio ({', '.join(largest['symbols'])}).")
    else:
        text += " No two of them move closely together."
    return text + left


def nifty_text(block: dict) -> str:
    move = block.get("nifty_move")
    if move is None:
        text = "How far your holdings move with the Nifty could not be read."
    else:
        text = (f"For each 1% the Nifty moved over the last {SESSIONS} sessions, what you hold "
                f"now (cash included) would have moved about {move:.2f}%.")
        if block["book"]["left_out"]:
            text += " Stocks not measured are left out."
    count, flagged, unmeasured = block["candidates"], block["flagged"], block["unmeasured"]
    if not count and not unmeasured:
        return text
    text += " Recorded only, no rule acts:"
    if count:
        text += (f" for {len(flagged)} of {count} buy candidate{'' if count == 1 else 's'} "
                 "measured in the reviews this report covers, the group it moves with "
                 "would be above "
                 f"{FLAG_PCT:.0f}% with it")
        if flagged:
            text += f" ({', '.join(flagged)}" + (
                f"; bought: {', '.join(block['flagged_bought'])}" if block["flagged_bought"]
                else "") + ")"
        text += "."
    if unmeasured:
        text += (f" {unmeasured} candidate{'' if unmeasured == 1 else 's'} had too few prices "
                 "to measure.")
    return text
