"""
FIX-034 — one read view of the price store: each share's own price history.

The store (services/data/stores/eod_store.py) keeps NSE's daily delivery file
as NSE sent it, and that file restates no split, bonus or demerger: measured on
28 Nov 2026, 49 of 49 equity splits and bonuses from 20 Mar to 27 Nov kept the
previous close unadjusted. Read raw, KMEW's 5-for-1 split of 6 Nov reads as a
66% fall over six months where a holder is 68% up, and its 20-session average
range as 29.4% instead of 5.5%, so a dive's stop sits 22% under the close
instead of 16.6%. The file also carries a company's debentures, partly paid
shares and same-day-settlement rows under its ticker (B-57: M&MFIN's
debentures at Rs 2,343.95 read as its share price).

`read_view(window, actions, as_of)` gives every reader the same prices:

- **One row a stock a day**, from its equity series (EQ, then BE, BZ, SM, ST,
  SZ). Other series are left out and counted (`other_rows`).
- **Splits and bonuses converted.** For each one NSE's list gives a ratio for
  (`corp_actions.action_record`'s rules: an equity bonus or a face-value split,
  read in full), with an ex-date on or before `as_of`, every price of a session
  before the ex-date is divided by the ratio and its share volume and delivery
  quantity multiplied by it; turnover and delivery % are unchanged. A row's
  previous close is the close of the session before it, so it takes that
  session's basis: on an ex-date it is divided too, unless the file already
  restated it. Example: a 5-for-1 split ex 6 Nov, Rs 3,143.30 on 5 Nov and
  Rs 652.80 on 6 Nov: 5 Nov reads Rs 628.66 and 6 Nov's previous close Rs
  628.66, a 3.8% rise.
- **No look-ahead.** An action whose ex-date is after `as_of` changes nothing,
  so the last session's own prices are always the file's: NSE lists ex-dates to
  come, and a 1:1 bonus due next week applied early would halve today's close,
  its entry band and its stop.
- **What no ratio converts ends the history read** when it moved the price.
  A change on NSE's list with no ratio (a demerger, a scheme, a rights issue, a
  consolidation, a capital reduction, two ratios for one day, a share-count row
  not read, a row of no known kind) is marked; when the stock moved 10% or more
  either way on its ex-day, the sessions before are another basis (`basis` -1,
  -2, ...) and `current` holds only the latest. With nothing on the list, a
  session at most half or at least double the one before ends it too, and a
  move of more than 25% is marked and read as it is: 25% is beyond NSE's widest
  daily band (20%). Measured on 28 Nov over 272 sessions: 9 of 13 demergers and
  18 of 47 rights issues moved 10% or more on their ex-day; CCAVENUE's 10:1
  merge (+840%, on no list) is the only company on the screen that halved or
  doubled with nothing listed; POLICYBZR's -36% stays a fall.
- **The list is named when it is missing or behind**: `checks` holds
  `corporate_actions: ...` when there is no list, when it starts after the
  first session read, or when it was read before `as_of`. Prices are never
  read as converted without saying so.

The stored files are never changed. Readers: the screen (universe, signals,
guards, bulk deals), the deep dive's and the watchlist's entry levels, the
weekly review's last closes, and the PR-039 and PR-041 reports' returns.
"""
from __future__ import annotations

import logging
import math
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from core.portfolio.corp_actions import _row_ex_date, action_record

logger = logging.getLogger(__name__)

EQUITY_SERIES = ("EQ", "BE", "BZ", "SM", "ST", "SZ")
_RANK = {s: i for i, s in enumerate(EQUITY_SERIES)}
_PRICES = ("open", "high", "low", "close")
_SHARES = ("volume", "delivery_qty")
LISTED_MOVE = 0.10        # a listed change no ratio converts ends the history at this ex-day move
NAMED_MOVE = 0.25         # with nothing listed, a move over this is marked
BREAK_FACTOR = 2.0        # with nothing listed, a close at most 1/2 or at least 2x the one before ends it


@dataclass(frozen=True)
class Mark:
    """Why a stock's prices are not read as one series: `day` is the session
    it concerns; `breaks` says the sessions before it are not read."""
    day: str
    why: str
    breaks: bool


@dataclass
class PriceView:
    frame: pd.DataFrame
    as_of: str
    marks: dict[str, list[Mark]] = field(default_factory=dict)
    checks: list[str] = field(default_factory=list)
    ratios: dict[str, tuple[tuple[str, float], ...]] = field(default_factory=dict)
    other_rows: int = 0

    @property
    def current(self) -> pd.DataFrame:
        """Each stock's rows in its latest price basis, without `basis`."""
        f = self.frame
        if "basis" not in f.columns:
            return f
        return f[f["basis"] == 0].drop(columns="basis").reset_index(drop=True)

    def shares_factor(self, symbol: str, day: str) -> float:
        """How many of today's shares one share of `day` is: the product of
        the ratios applied that went ex after `day`."""
        q = 1.0
        for ex, r in self.ratios.get(symbol, ()):
            if str(day)[:10] < ex:
                q *= r
        return q

    def deals_in_basis(self, cache: dict | None) -> dict | None:
        """A copy of the bulk and block deal cache with each deal's quantity
        in today's shares. An undated deal of a converted stock is left as it is
        and logged."""
        if not cache or not self.ratios:
            return cache
        deals = []
        for d in cache.get("deals", []):
            sym = str(d.get("symbol") or "")
            if sym in self.ratios:
                day = str(d.get("date") or "")
                if day:
                    d = dict(d, qty=float(d.get("qty", 0.0)) * self.shares_factor(sym, day))
                else:
                    logger.info("[price_view] %s: an undated deal is left in its own shares", sym)
            deals.append(d)
        return dict(cache, deals=deals)

    def named(self, symbols, since: str) -> list[str]:
        """`price_basis:<SYMBOL> <why>` for each of `symbols` with a mark on
        or after `since`, its latest mark, sorted by symbol."""
        out = []
        for sym in sorted(set(symbols)):
            hits = [m for m in self.marks.get(sym, ()) if m.day >= since]
            if hits:
                more = f" (and {len(hits) - 1} more)" if len(hits) > 1 else ""
                out.append(f"price_basis:{sym} {hits[-1].why}{more}")
        return out


def one_row_a_day(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """(one row a stock a day, from its equity series; how many other rows
    shared such a stock's day). A frame without `series` is all equity."""
    if frame.empty:
        return frame.copy(), 0
    if "series" not in frame.columns:
        kept = frame.drop_duplicates(["symbol", "date"], keep="last")
        return kept.copy(), len(frame) - len(kept)
    own = frame["series"].isin(EQUITY_SERIES)
    kept = frame[own]
    if kept.duplicated(["symbol", "date"]).any():
        kept = (kept.assign(_rank=kept["series"].map(_RANK))
                .sort_values(["symbol", "date", "_rank"], kind="stable")
                .drop_duplicates(["symbol", "date"]).drop(columns="_rank"))
    days = kept[["symbol", "date"]]
    shared = len(frame[~own][["symbol", "date"]].merge(days, on=["symbol", "date"]))
    return kept.copy(), shared + int(own.sum()) - len(kept)


def _list_checks(actions, first: str, as_of: str) -> list[str]:
    if actions is None:
        return ["corporate_actions: no list of NSE's corporate actions, so no split or "
                "bonus is converted"]
    checks = []
    if not actions.covers_from or actions.covers_from > first:
        checks.append(f"corporate_actions: the list starts {actions.covers_from or '?'}, after "
                      f"the first session read ({first})")
    read_on = min(actions.fetched_on or "", actions.covers_to or "")
    if read_on < as_of:
        checks.append(f"corporate_actions: the list was read on {read_on or '?'}, before the "
                      f"session read ({as_of})")
    return checks


def _read_list(actions, symbols: set[str], as_of: str, checks: list[str]):
    """({symbol: [(ex, ratio)]}, {symbol: [(ex, what)]}): the ratios to apply,
    one product per ex-date, and the changes no ratio converts, each with an
    ex-date on or before `as_of`."""
    ratios: dict[str, list[tuple[str, float]]] = {}
    changes: dict[str, list[tuple[str, str]]] = {}
    if actions is None:
        return ratios, changes
    by_symbol: dict[str, list[dict]] = defaultdict(list)
    undated = 0
    for row in actions.rows:
        sym = str(row.get("symbol") or "").strip().upper()
        series = str(row.get("series") or "").strip().upper()
        if sym not in symbols or (series and series not in EQUITY_SERIES):
            continue
        if _row_ex_date(row) is None:
            undated += 1
            continue
        by_symbol[sym].append(row)
    if undated:
        checks.append(f"corporate_actions: {undated} rows of the stocks read have no "
                      "readable ex-date")
    for sym, rows in by_symbol.items():
        record = action_record(rows, sym)
        steps: dict[tuple[str, str], set[float]] = defaultdict(set)
        for a in record.actions:
            if a.ex_date <= as_of:
                steps[(a.ex_date, a.kind)].add(round(a.ratio, 9))
        per_day: dict[str, float] = defaultdict(lambda: 1.0)
        found: list[tuple[str, str]] = []
        for (ex, kind), qs in sorted(steps.items()):
            if len(qs) == 1:
                per_day[ex] *= next(iter(qs))
            else:
                found.append((ex, f"two {kind} ratios ({min(qs):g} and {max(qs):g})"))
        found += [(ex, "a share-count row not read") for ex in record.unparsed if ex <= as_of]
        found += [(ex, kind) for ex, kind in record.basis_changes if ex <= as_of]
        if per_day:
            ratios[sym] = sorted(per_day.items())
        by_day: dict[str, list[str]] = defaultdict(list)
        for ex, what in sorted(set(found)):
            by_day[ex].append(what)
        if by_day:
            changes[sym] = [(ex, " and ".join(whats)) for ex, whats in sorted(by_day.items())]
    return ratios, changes


def _convert(eq: pd.DataFrame, pos: dict, ratios: dict) -> None:
    """Put each converted stock's rows into its latest basis, in place."""
    if not ratios:
        return
    cols = {c: eq[c].to_numpy(dtype=float).copy()
            for c in (*_PRICES, *_SHARES, "prev_close") if c in eq.columns}
    close_raw = cols["close"].copy()
    prev_raw = cols["prev_close"].copy() if "prev_close" in cols else None
    all_dates = eq["date"].to_numpy()
    for sym, steps in ratios.items():
        p = pos.get(sym)
        if p is None or not len(p):
            continue
        dates = all_dates[p]
        factor = np.ones(len(p))
        for ex, q in steps:
            factor[dates < ex] *= q
        for col in _PRICES:
            if col in cols:
                cols[col][p] = cols[col][p] / factor
        for col in _SHARES:
            if col in cols:
                cols[col][p] = cols[col][p] * factor
        if prev_raw is None:
            continue
        # The previous close is the session before's: its factor, unless NSE restated it.
        prev_factor = np.empty(len(p))
        prev_factor[1:] = factor[:-1]
        prev_factor[0] = factor[0] * math.prod(q for ex, q in steps if ex == dates[0])
        for i in np.nonzero(prev_factor != factor)[0]:
            if i == 0:
                continue
            last, said = close_raw[p[i - 1]], prev_raw[p[i]]
            if last > 0 and said > 0:
                step = prev_factor[i] / factor[i]
                if abs(math.log(said * step / last)) < abs(math.log(said / last)):
                    prev_factor[i] = factor[i]          # the file already restated it
        cols["prev_close"][p] = prev_raw[p] / prev_factor
    for col, values in cols.items():
        eq[col] = values


def read_view(window: pd.DataFrame | None, actions, as_of: str | None = None) -> PriceView:
    """The view of `window` (store rows, any series) as of `as_of` (default:
    its last session), with NSE's list `actions`
    (services/data/fetchers/corporate_action_list.ActionList, None when there
    is none). Rows after `as_of` are dropped."""
    if window is None or window.empty:
        frame = pd.DataFrame(columns=[*(window.columns if window is not None else []), "basis"])
        return PriceView(frame=frame, as_of=as_of or "")
    if not {"symbol", "date", "close"} <= set(window.columns):
        return PriceView(frame=window.assign(basis=0), as_of=as_of or "")  # nothing to convert
    frame = window.copy()
    frame["date"] = frame["date"].astype(str).str[:10]
    as_of = (as_of or frame["date"].max())[:10]
    frame = frame[frame["date"] <= as_of]
    eq, other_rows = one_row_a_day(frame)
    for col in (*_PRICES, "prev_close", *_SHARES):
        if col in eq.columns:
            eq[col] = pd.to_numeric(eq[col], errors="coerce").astype(float)
    eq = eq.sort_values(["symbol", "date"], kind="stable").reset_index(drop=True)
    if eq.empty:
        eq["basis"] = pd.Series(dtype=int)
        return PriceView(frame=eq, as_of=as_of, other_rows=other_rows)
    first = str(eq["date"].min())
    checks = _list_checks(actions, first, as_of)
    pos = eq.groupby("symbol", sort=False).indices
    ratios, changes = _read_list(actions, set(pos), as_of, checks)
    _convert(eq, pos, ratios)

    syms = eq["symbol"].to_numpy()
    dates = eq["date"].to_numpy()
    close = eq["close"].to_numpy(dtype=float)
    n = len(eq)
    move = np.full(n, np.nan)
    same = np.zeros(n, dtype=bool)
    same[1:] = syms[1:] == syms[:-1]
    ok = same.copy()
    ok[1:] &= (close[1:] > 0) & (close[:-1] > 0)
    move[1:] = np.where(ok[1:], close[1:] / np.where(close[:-1] > 0, close[:-1], 1.0) - 1.0,
                        np.nan)
    breaks = np.zeros(n, dtype=bool)
    marks: dict[str, list[Mark]] = defaultdict(list)
    listed_rows: set[int] = set()
    for sym, found in changes.items():
        p = pos[sym]
        d = dates[p]
        for ex, what in found:
            i = int(np.searchsorted(d, ex, side="left"))
            if i == 0:
                continue                               # on or before the first session read
            if i >= len(p):
                marks[sym].append(Mark(ex, f"{what} ex {ex}: no session since", False))
                continue
            row = p[i]
            listed_rows.add(row)
            m = move[row]
            if not math.isfinite(m):
                marks[sym].append(Mark(d[i], f"{what} ex {ex}: its move cannot be read", False))
            elif abs(m) >= LISTED_MOVE:
                breaks[row] = True
                marks[sym].append(Mark(d[i], f"{what} ex {ex}: moved {m:+.0%} that session; "
                                             "earlier prices not read", True))
            else:
                marks[sym].append(Mark(d[i], f"{what} ex {ex}: moved {m:+.1%} that session; "
                                             "read through", False))
    big = np.nonzero(np.isfinite(move) & (np.abs(move) > NAMED_MOVE))[0]
    for row in big:
        if row in listed_rows:
            continue
        r = 1.0 + move[row]
        sym = syms[row]
        if r <= 1.0 / BREAK_FACTOR or r >= BREAK_FACTOR:
            breaks[row] = True
            marks[sym].append(Mark(dates[row], f"moved {move[row]:+.0%} on {dates[row]} with "
                                   "no change on NSE's list to explain it; earlier prices not "
                                   "read", True))
        else:
            marks[sym].append(Mark(dates[row], f"moved {move[row]:+.0%} on {dates[row]} with "
                                   "no change on NSE's list to explain it; read as it is", False))
    eq["basis"] = 0
    if breaks.any():
        b = pd.Series(breaks.astype(int), index=eq.index)
        grouped = b.groupby(eq["symbol"])
        eq["basis"] = (grouped.cumsum() - grouped.transform("sum")).astype(int)
    for sym in marks:
        marks[sym].sort(key=lambda m: m.day)
    view = PriceView(frame=eq, as_of=as_of, marks=dict(marks), checks=checks,
                     ratios={s: tuple(v) for s, v in ratios.items()}, other_rows=other_rows)
    if ratios or marks or other_rows:
        logger.info("[price_view] as of %s: %d stocks converted, %d marked (%d with earlier "
                    "prices not read), %d other-series rows left out", as_of, len(ratios),
                    len(marks), len({syms[i] for i in np.nonzero(breaks)[0]}), other_rows)
    return view


def latest_session_since(frame: pd.DataFrame, sessions: int) -> str:
    """The first of the last `sessions` sessions in `frame` (its first one when
    it holds fewer): the start of a signal's window."""
    days = sorted(frame["date"].astype(str).str[:10].unique()) if not frame.empty else []
    if not days:
        return ""
    return days[-sessions] if len(days) >= sessions else days[0]
