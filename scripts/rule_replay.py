"""PR-026: the fixed rules replayed over stored history. Rules only: the analysis is not replayed.

A read-only report, run by hand. It walks the stored sessions in order and, on each
one, lets the LIVE rules decide on what was known that day: the weekly screen
(`compute_signals`, its blend and its price-file floors), the entry band
(`deep_dive.entry_levels`, `sizing.entry_check`), the sizing and its caps
(`deployment`, `sizing.size_buy`), the exits (`advisor.decide` under the evidence rule),
the index sleeve (`parking`) and the charges (`costs`). The AI's verdict is not replayed:
a model asked today about March 2025 knows what happened next. The screen's best stocks
stand in for its ideas, so this tests the rules around the analysis, never the analysis.

**Nothing later is read.** `History` holds the day files behind a clock that only moves
forward, in two steps a day. At the open, that session's opens are known and nothing else
of it; at the close, the whole day. A read of a later session, corporate action or deal
raises `LookAhead`. Prices are read through the price view as of the day, so a split that
comes later changes nothing before it. Everything is decided on a session's close and
traded at the next session's open.

**The question it was built for** (docs/planning/PI-2026-09/evidence/PR-026-implementation.md,
written before any run): the six signal weights as they are (A) against more on momentum
and less on volume, delivery and bulk deals (B), over the whole market. The idea came from
the screens of 10 Jul 2026 on, so only the weeks whose 30-session result ended before that
day count; later weeks are shown and never counted. `verdict` holds the rule.

Reads (nothing is written, no network, no model call): the daily price files, NSE's
corporate actions, the instrument listing, and where given older history (`--older`, a
folder with `bhavcopy/`, `corporate_actions.json`, `listings.json`, `deals.json`,
`industries.csv`). It prints symbols, counts and percentages; the book is made up.

Usage (repository root):
    python -B scripts/rule_replay.py --root DIR [--older DIR] [--rules FILE [--rules FILE]]
        [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--capital 10000000] [--json]

A rules file is JSON: {"name": "wide band", "band_above_pct": 5}. Its keys are `RuleSet`'s;
one it does not know is refused, and one left out is the live rule's. One file is compared
with the live rules, two with each other.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True     # no __pycache__ in /app either

import argparse  # noqa: E402
import csv  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import math  # noqa: E402
from bisect import bisect_left, bisect_right  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from contextlib import contextmanager  # noqa: E402
from dataclasses import asdict, dataclass, field, fields, replace  # noqa: E402
from datetime import date, timedelta  # noqa: E402
from functools import lru_cache  # noqa: E402
from pathlib import Path  # noqa: E402

_REPO = Path(__file__).resolve().parents[1]
for _p in (str(_REPO), str(_REPO / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

from backend.shared.schemas.portfolio import AppliedCorpAction, Holding, Portfolio  # noqa: E402
from core.config import settings  # noqa: E402
from core.discovery import price_view  # noqa: E402
from core.discovery.deep_dive import entry_levels  # noqa: E402
from core.discovery.shelf import saturday_after  # noqa: E402
from core.discovery.signals import compute_signals  # noqa: E402
from core.discovery.universe import COMPANY, UNKNOWN, build_universe, instrument_kind  # noqa: E402
from core.portfolio import advisor, costs, deployment, parking, sizing  # noqa: E402
from core.portfolio.cases import purchase_window  # noqa: E402
from core.portfolio.corp_actions import _row_ex_date  # noqa: E402
from scripts.missed_risers import action_list_path, floors_out  # noqa: E402
from services.data.fetchers.corporate_action_list import ActionList, load_action_list  # noqa: E402

LABEL = "rules only; the analysis is not replayed"
USER = "primary"                 # whose deployment settings the made-up book uses
SCREEN_SESSIONS = 260            # the signals read 252 and the change before
FIRST_SCREEN = 252               # sessions a momentum signal needs
NEAR_SESSIONS = 45               # what the stops read: 21 sessions, and room for halts
GONE_SESSIONS = 20               # a held stock without a row for this long is sold at its last close
DEAL_DAYS = 29                   # the live deal cache's window, both ends included
HORIZONS = (10, 30)
READ_AT = 30

# The rule, written on 2 Jan 2027 before any run. Never changed after a figure was seen.
CLEAN_BEFORE = "2026-07-10"
MIN_WEEKS = 150
MIN_LEAD = 0.5
MIN_T = 2.0
LAGS = 6
DEEPER_FALL = 5.0
PASSES = "B passes"
WORSE = "B is worse"
NO_GAIN = "no gain shown, the weights stay"
TOO_FEW = "too few weeks to decide"
NOT_REGISTERED = "no pass rule was written for these versions; figures only"

LIMITS = (
    "The analysis is not replayed: the screen's best stocks stand in for its ideas. TRIM, ADD "
    "and SWITCH read forecasts, and the filing exits read news, so none of them happens here.",
    "Dark for every version: insider buying (no history), surveillance stages, free float and "
    "promoter pledges. Bulk deals are read only in weeks whose deal report was whole.",
    "No stock is credited a dividend, while NIFTYBEES keeps its own inside its price: every "
    "version looks a little worse against the index than it would have been, all alike.",
    "An order fills at the next session's open whatever its size; a stock locked at its price "
    "band would not have traded.",
    "The regime is NORMAL where none was recorded. A company outside NSE's industry list is a "
    "sector of its own, so the sector cap never holds it back.",
    "Neighbouring weeks share most of their 30 sessions; the t value allows for that.",
)


class LookAhead(RuntimeError):
    """A read of something the day being replayed could not have known."""


# ---------------------------------------------------------------------------
# History behind a clock
# ---------------------------------------------------------------------------
def holiday_files(files: dict[str, Path]) -> list[str]:
    """The days whose file is the session before it again: NSE's archive answers a holiday so,
    and the fetcher stores the answer under the day asked for. No two real sessions have every
    stock's close and volume alike. The row counts are compared first, to open few files."""
    def rows(day: str) -> int:
        try:
            return pq.read_metadata(files[day]).num_rows
        except (OSError, ValueError):
            return 0                           # unreadable: `_load` counts it

    @lru_cache(maxsize=2)                      # a day is compared with both its neighbours
    def traded(day: str):
        names = ["symbol", "close", "volume"]
        with pq.ParquetFile(files[day]) as f:
            return f.read(columns=names).sort_by([(n, "ascending") for n in names])

    days = sorted(files)
    count = {d: rows(d) for d in days}
    return [b for a, b in zip(days, days[1:])
            if count[b] and count[a] == count[b] and traded(a).equals(traded(b))]


class History:
    """The stored sessions, NSE's actions and the deal reports, readable up to the clock.
    `folders`: price-file folders, the first one that has a day wins. `deals`:
    {"<first>:<last day>": {"deals": [...], "kinds": {...}}} (NSE's report a month). A holiday's
    file is no session: it is left out and named in `holidays`."""

    def __init__(self, folders, actions: ActionList | None, deals: dict | None = None,
                 keep: int = SCREEN_SESSIONS + 5):
        self._files: dict[str, Path] = {}
        for folder in folders:
            for p in sorted(Path(folder).glob("????-??-??.parquet")):
                self._files.setdefault(p.stem, p)
        self.holidays = holiday_files(self._files)
        for day in self.holidays:
            del self._files[day]
        self.sessions: list[str] = sorted(self._files)
        self._keep = keep
        self._days: dict[str, pd.DataFrame] = {}
        self._parts: dict[str, tuple[frozenset, pd.DataFrame]] = {}   # the stocks last asked for
        self._clock = ("", 0)                     # (session, 0 at its open, 1 after its close)
        self._list = actions
        dated = [(_row_ex_date(r), i, r) for i, r in enumerate(actions.rows)] if actions else []
        self._actions = sorted((x for x in dated if x[0]), key=lambda x: x[:2])
        self._months = []
        for span, month in sorted((deals or {}).items()):
            first, last = span.split(":")
            whole = bool((month.get("kinds") or {}).get("bulk", {}).get("whole"))
            self._months.append((first, last, whole, month.get("deals") or []))
        self.unreadable: list[str] = []

    # -- the clock
    def _move(self, day: str, phase: int) -> None:
        if (day, phase) < self._clock or (phase == 0 and (day, 0) == self._clock):
            raise LookAhead(f"the clock stands at {self._clock} and never moves back to {day}")
        if day not in self._files:
            raise ValueError(f"no session {day} is stored")
        self._clock = (day, phase)
        first = max(0, self.index(day) - self._keep)
        for old in [d for d in self._days if d < self.sessions[first]]:
            del self._days[old]
            self._parts.pop(old, None)

    def to_open(self, day: str) -> None:
        self._move(day, 0)

    def to_close(self, day: str) -> None:
        self._move(day, 1)

    @property
    def today(self) -> str:
        return self._clock[0]

    def _known(self, day: str, what: str) -> None:
        if not self._clock[0] or (day, 1) > self._clock:
            raise LookAhead(f"{what} of {day} asked for at {self._clock}")

    # -- the calendar (which days are sessions is public in advance)
    def index(self, day: str) -> int:
        return bisect_left(self.sessions, day)

    def sessions_after(self, first: str, last: str) -> int:
        """Exchange sessions after `first`, up to and including `last`."""
        return bisect_right(self.sessions, last) - bisect_right(self.sessions, first)

    def ends_week(self, day: str) -> bool:
        i = self.index(day) + 1
        if i >= len(self.sessions):
            return date.fromisoformat(day).weekday() == 4
        return (date.fromisoformat(self.sessions[i]).isocalendar()[:2]
                != date.fromisoformat(day).isocalendar()[:2])

    # -- what may be read
    def _load(self, day: str) -> pd.DataFrame:
        if day not in self._days:
            try:
                df = pd.read_parquet(self._files[day])
            except (OSError, ValueError):
                self.unreadable.append(day)
                df = pd.DataFrame(columns=["symbol", "series", "date", "prev_close", "open",
                                           "high", "low", "close", "volume", "traded_value_cr",
                                           "delivery_qty", "delivery_pct"])
            self._days[day] = df.assign(date=day)
        return self._days[day]

    def day(self, day: str) -> pd.DataFrame:
        self._known(day, "the prices")
        return self._load(day)

    def _opens(self, day: str) -> pd.DataFrame:
        """A session at its open: every price is the open, and nothing was traded yet."""
        df = self._load(day)
        df = df[df["open"] > 0]
        return df.assign(high=df["open"], low=df["open"], close=df["open"], volume=float("nan"),
                         traded_value_cr=float("nan"), delivery_qty=float("nan"),
                         delivery_pct=float("nan"))

    def frame(self, sessions: int, symbols=None) -> pd.DataFrame:
        """The newest `sessions` sessions up to the clock, of `symbols` if given."""
        day, phase = self._clock
        if not day:
            raise LookAhead("prices asked for before the clock started")
        last = self.index(day)
        names = None if symbols is None else frozenset(symbols)
        out = []
        for d in self.sessions[max(0, last + 1 - sessions):last + 1]:
            if d == day and phase == 0:
                df = self._opens(d)
                out.append(df if names is None else df[df["symbol"].isin(names)])
            else:
                out.append(self.day(d) if names is None else self._part(d, names))
        full = [f for f in out if len(f)]
        return pd.concat(full, ignore_index=True) if full else out[-1].copy()

    def _part(self, day: str, names: frozenset) -> pd.DataFrame:
        """A whole day's rows of `names`; a walk asks for the same ones session after session."""
        df = self.day(day)
        kept = self._parts.get(day)
        if kept is None or kept[0] != names:
            kept = self._parts[day] = (names, df[df["symbol"].isin(names)])
        return kept[1]

    def actions(self, first: str) -> ActionList | None:
        """NSE's list with the ex-dates from `first` to the clock's day."""
        if self._list is None:
            return None
        days = [x[0] for x in self._actions]
        rows = self._actions[bisect_left(days, first):bisect_right(days, self.today)]
        return replace(self._list, rows=tuple(r for _, _, r in rows))

    def deals(self, first: str, last: str) -> dict | None:
        """The bulk and block deals of `first` to `last`, None unless the bulk report of every
        day asked for was whole."""
        self._known(last, "the deals")
        found, upto = [], first
        for start, end, whole, rows in self._months:
            if end < first or start > last:
                continue
            if not whole or start > upto:
                return None
            upto = (date.fromisoformat(end) + timedelta(days=1)).isoformat()
            found += [d for d in rows if first <= str(d.get("date") or "") <= last]
        return {"deals": found} if upto > last else None


# ---------------------------------------------------------------------------
# A version of the rules
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class RuleSet:
    """What a version changes; None is the live rule."""
    name: str
    weights: dict | None = None             # signal: weight, of all six or some (the rest are 0)
    band_below_pct: float | None = None     # the entry band under and over the screen's close
    band_above_pct: float | None = None
    stop_atr_mult: float | None = None
    max_new_per_day: int | None = None
    target_holdings: int | None = None      # a new position asks for the NORMAL share over this
    max_holdings: int | None = None
    max_sector_pct: float | None = None
    ideas_per_week: int = 7                 # the shelf's new ideas a week (PR-035's read)


_WEIGHTS = {"momentum": 0.30, "delivery_surge": 0.15, "volume_breakout": 0.15,
            "bulk_block": 0.15, "high_52wk_rs": 0.10, "insider_buying": 0.10}
QUESTION = (RuleSet("A, the weights of 2 Jan 2027", weights=_WEIGHTS),
            RuleSet("B, more on momentum", weights={
                **_WEIGHTS, "momentum": 0.60, "delivery_surge": 0.05, "volume_breakout": 0.05,
                "bulk_block": 0.05}))


def _number(key: str, value, whole: bool = False) -> None:
    good = isinstance(value, int if whole else (int, float)) and not isinstance(value, bool)
    if not good or not math.isfinite(value) or value < 0:
        raise ValueError(f"{key}: {value!r} is not a {'whole number' if whole else 'number'} "
                         "of 0 or more")


def read_rules(path: Path) -> RuleSet:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: a rules file is one JSON object")
    unknown = sorted(set(raw) - {f.name for f in fields(RuleSet)})
    if unknown:
        raise ValueError(f"{path}: unknown rule {', '.join(unknown)}")
    if not isinstance(raw.get("name"), str) or not raw["name"].strip():
        raise ValueError(f"{path}: a version needs a name")
    for key, value in raw.items():
        if key == "weights":
            if not isinstance(value, dict) or set(value) - set(settings.DISCOVERY_SIGNAL_WEIGHTS):
                raise ValueError(f"{path}: weights name a signal the screen does not have")
            for name, w in value.items():
                _number(f"weights.{name}", w)
            if sum(value.values()) <= 0:
                raise ValueError(f"{path}: weights that add up to nothing")
        elif key != "name":
            _number(key, value, whole=key in ("max_new_per_day", "ideas_per_week",
                                              "target_holdings", "max_holdings"))
    return RuleSet(**raw)


@contextmanager
def in_force(rules: RuleSet):
    """The live modules read this version's values inside, and their own again after."""
    given = {"DISCOVERY_SIGNAL_WEIGHTS": rules.weights, "ADVISOR_STOP_ATR_MULT": rules.stop_atr_mult,
             "ADVISOR_MAX_SECTOR_PCT": rules.max_sector_pct,
             "AUTOPILOT_DEPLOY_MAX_NEW_PER_DAY": rules.max_new_per_day,
             "PORTFOLIO_TARGET_HOLDINGS": rules.target_holdings,
             "PORTFOLIO_MAX_HOLDINGS": rules.max_holdings}
    given = {k: v for k, v in given.items() if v is not None}
    before = {k: getattr(settings, k) for k in given}
    try:
        for k, v in given.items():
            setattr(settings, k, v)
        yield
    finally:
        for k, v in before.items():
            setattr(settings, k, v)


def levels(rules: RuleSet, close: float, sym_win: pd.DataFrame) -> tuple[float, float, float]:
    """The live band and invalidation price, with the version's own width if it has one."""
    low, high, level = entry_levels(close, sym_win)
    if rules.band_below_pct is not None:
        low = round(close * (1 - rules.band_below_pct / 100), 2)
    if rules.band_above_pct is not None:
        high = round(close * (1 + rules.band_above_pct / 100), 2)
    return low, high, level


# ---------------------------------------------------------------------------
# The weekly screen
# ---------------------------------------------------------------------------
@dataclass
class Market:
    listing: dict = field(default_factory=dict)      # symbol: {"series", "isin"} (`known_kinds`)
    industries: dict = field(default_factory=dict)   # symbol: NSE's industry
    regimes: dict = field(default_factory=dict)      # day: the review's recorded label

    def sector(self, symbol: str) -> str:
        return self.industries.get(symbol) or f"unlisted industry: {symbol}"


def known_kinds(today: dict | None, older: dict | None = None) -> dict:
    """What each symbol is: today's listing, else the newest older one that names it. Without
    the older ones a liquid fund that has left the listing would read as an unknown company,
    and with almost no volatility it would top the momentum rank."""
    out: dict = {}
    for day in sorted(older or {}):
        out.update(older[day])
    out.update(today or {})
    return out


@dataclass
class Week:
    day: str
    universe: list[str]
    ranks: dict[str, pd.Series]
    dark: list[str]
    unknown: list[str]                 # companies no listing knows, kept
    rows: dict[str, pd.DataFrame]      # a stock's rows in the view, by symbol, made when asked
    _window: pd.DataFrame
    _spots: dict
    _inside: dict = field(default_factory=dict)

    def of(self, symbol: str) -> pd.DataFrame:
        if symbol not in self.rows:
            self.rows[symbol] = self._window.iloc[self._spots[symbol]]
        return self.rows[symbol]

    def inside(self, symbol: str) -> bool:
        """Inside the screen's price-file floors (its listing was checked apart)."""
        if symbol not in self._inside:
            self._inside[symbol] = not floors_out(self.of(symbol), None, symbol)
        return self._inside[symbol]


def rank_week(hist: History, market: Market) -> Week:
    """`screen.run_screen`'s ranks as of the clock: the same view, universe and signals. Only
    the universe's rows are put through the view, which reads each stock apart."""
    day = hist.today
    full = hist.frame(SCREEN_SESSIONS)
    last, _ = price_view.one_row_a_day(full[full["date"] == day])
    kinds = {s: instrument_kind(s, market.listing) for s in build_universe(last)
             if s != parking.PARK_SYMBOL}
    universe = [s for s, kind in kinds.items() if kind in (COMPANY, UNKNOWN)]
    full = full[full["symbol"].isin(universe)]
    view = price_view.read_view(full, hist.actions(str(full["date"].min())), as_of=day)
    window = view.current
    run_day = saturday_after(date.fromisoformat(day))
    deals = hist.deals((run_day - timedelta(days=DEAL_DAYS - 1)).isoformat(), day)
    raw = compute_signals(window, universe, view.deals_in_basis(deals), None)
    return Week(day=day, universe=universe,
                ranks={k: v.rank(pct=True) for k, v in raw.items() if v is not None},
                dark=[k for k, v in raw.items() if v is None],
                unknown=sorted(s for s in universe if kinds[s] == UNKNOWN), rows={},
                _window=window, _spots=window.groupby("symbol", sort=False).indices)


def composite(week: Week, rules: RuleSet) -> pd.Series:
    """The screen's blend, as `run_screen` makes it: a missing rank is the middle, and the
    weights are shared among the signals that are lit."""
    given = rules.weights if rules.weights is not None else settings.DISCOVERY_SIGNAL_WEIGHTS
    weights = {k: given.get(k, 0.0) for k in week.ranks}
    total = sum(weights.values()) or 1.0
    out = pd.Series(0.0, index=pd.Index(week.universe, name="symbol"))
    for name, ranks in week.ranks.items():
        out = out + ranks.reindex(week.universe).fillna(0.5) * (weights[name] / total)
    return out


def best(week: Week, score: pd.Series, n: int) -> list[str]:
    """The `n` best stocks inside the floors. Stocks with one score share their average rank:
    two at ranks 3 and 4 are both 3.5, so both are out of a best 3."""
    out: list[str] = []
    ahead = 0
    for _, tied in score.sort_values(ascending=False, kind="stable").groupby(
            lambda s: -score[s], sort=True):
        if ahead >= n:
            break
        names = sorted(s for s in tied.index if week.inside(s))
        if names and ahead + (len(names) + 1) / 2 <= n:
            out += names
        ahead += len(names)
    return out


# ---------------------------------------------------------------------------
# The book
# ---------------------------------------------------------------------------
@dataclass
class Idea:
    symbol: str
    sector: str
    conviction: float
    entry_low: float
    entry_high: float
    invalidation_level: float
    made_on: str


@dataclass(frozen=True)
class Order:
    """A trade somebody else decided on a day's close (`rule_replay_live`: the live ledger's)."""
    side: str
    symbol: str
    qty: float = 0.0
    sector: str = ""
    why: str = ""
    only_if_held: bool = False         # a top-up


def _quote(price: float | None) -> parking.Quote | None:
    return None if not price else parking.Quote(parking.PARK_SYMBOL, float(price), "", "")


def _last_rows(near: price_view.PriceView, day: str) -> dict[str, float]:
    """{symbol: its price on `day`}."""
    f = near.frame
    f = f[(f["date"] == day) & (f["close"] > 0)]
    return dict(zip(f["symbol"], f["close"].astype(float)))


class Book:
    """One made-up portfolio under one version of the rules. `portfolio` is a book to go on
    from, as it stood at the close of `since`; `orders` are traded beside the rules' own, or
    instead of them (`own` False); the index sleeve starts on `parks_from`. `earlier`: the
    rules in force before a day, ((day, rules), ...), the first day later than today counts.
    `barred`: the stocks no idea may open that day, for what the price files do not hold."""

    def __init__(self, rules: RuleSet, *, capital: float = 10_000_000.0,
                 regimes: dict | None = None, portfolio: Portfolio | None = None,
                 levels_held: dict | None = None, peaks: dict | None = None,
                 flows: dict | None = None, since: str = "", orders: dict | None = None,
                 own: bool = True, parks_from: str = "",
                 earlier: tuple[tuple[str, RuleSet], ...] = (), barred: dict | None = None):
        self.rules, self._earlier = rules, sorted(earlier, key=lambda x: x[0])
        self.barred = barred or {}
        self.portfolio = portfolio or Portfolio(user_id=USER, cash_deployable=capital,
                                                capital_in=capital, autopilot=True)
        self.regimes = regimes or {}
        self.level: dict[str, float] = dict(levels_held or {})
        self.peak: dict[str, float] = dict(peaks or {})
        self.flows = flows or {}               # day: rupees put in before that day's decisions
        self.orders: dict[str, list[Order]] = orders or {}
        self._ordered = {o.symbol for each in self.orders.values() for o in each}
        self.own, self.parks_from = own, parks_from
        self.ideas: dict[str, Idea] = {}
        self.asked: dict[str, str] = {}        # symbol: the day it was last made an idea
        self.marks: dict[str, float] = {}
        self.equity: dict[str, float] = {}
        self.held: dict[str, int] = {}         # day: stocks held
        self.invested: dict[str, float] = {}   # day: the share of the book in them
        self.trades: list[dict] = []
        self.decisions: list[dict] = []
        self.counts: Counter = Counter()
        self._sells: list[tuple[str, str]] = []
        self._buys: list[tuple[Idea, float]] = []
        self._regime: str | None = None
        self._last = since
        self._broke: set[str] = set()

    def rules_on(self, day: str) -> RuleSet:
        return next((r for until, r in self._earlier if day < until), self.rules)

    # -- what it follows
    def symbols(self) -> set[str]:
        return ({h.symbol for h in self.portfolio.holdings} | set(self.ideas)
                | {i.symbol for i, _ in self._buys} | {parking.PARK_SYMBOL} | self._ordered)

    def _holding(self, symbol: str, pf: Portfolio | None = None) -> Holding | None:
        pf = pf or self.portfolio
        return next((h for h in parking.positions(pf) if h.symbol == symbol), None)

    def wants(self, symbol: str, day: str) -> bool:
        """May `symbol` be made an idea: not held, and not made one in the last 30 days."""
        asked = self.asked.get(symbol)
        return (self._holding(symbol) is None
                and (asked is None or _days(asked, day) > settings.DISCOVERY_REDIVE_AFTER_DAYS))

    def take(self, ideas: list[Idea]) -> None:
        """Ideas made after the day's close: the next session's close is the first to buy on."""
        for i in ideas:
            self.ideas[i.symbol] = i
            self.asked[i.symbol] = i.made_on

    def forget(self, symbol: str) -> None:
        self.ideas.pop(symbol, None)

    # -- corporate actions
    def _rebase(self, symbol: str, q: float, day: str, kind: str) -> None:
        h = self._holding(symbol)
        if h is not None and h.buy_date < day:
            h.multiply(q, day)
            h.applied_actions.append(AppliedCorpAction(
                key=f"{symbol}|{day}|{kind}", ex_date=day, kind=kind, desc=kind, ratio=q,
                applied_on=day))
            self.peak.pop(symbol, None)        # live reads the peak from the ex-date on
            if symbol in self.level:
                self.level[symbol] /= q
        if symbol in self.marks:
            self.marks[symbol] /= q
        if kind == "split":
            i = self.ideas.get(symbol)
            if i is not None:
                self.ideas[symbol] = i = replace(
                    i, entry_low=i.entry_low / q, entry_high=i.entry_high / q,
                    invalidation_level=i.invalidation_level / q)
            self._buys = [(i or idea, math.floor(n * q + 1e-6)) if idea.symbol == symbol
                          else (idea, n) for idea, n in self._buys]
        else:                                  # live refuses a band it cannot convert
            self.forget(symbol)
            self._buys = [(idea, n) for idea, n in self._buys if idea.symbol != symbol]

    def _carry(self, day: str, near: price_view.PriceView, at_open: bool) -> None:
        """Bonuses and splits that went ex since the last session, then any break no ratio
        converts (a demerger): the holder got the rest in another share, so the holding keeps
        the value it had."""
        for symbol in sorted(self.symbols()):
            if at_open and self._last:
                q = math.prod(r for ex, r in near.ratios.get(symbol, ()) if self._last < ex <= day)
                if q != 1:
                    self._rebase(symbol, q, day, "split")
            if symbol in self._broke or not any(
                    m.breaks and m.day == day for m in near.marks.get(symbol, ())):
                continue
            f = near.frame
            last = f[f["symbol"] == symbol]["close"].tail(2).tolist()
            h = self._holding(symbol)
            if len(last) == 2 and last[1] > 0:
                self._broke.add(symbol)
                if h is not None and h.buy_date < day:
                    self.counts["basis breaks held through"] += 1
                self._rebase(symbol, last[0] / last[1], day, "demerger")

    # -- trades
    def _note(self, day, symbol, side, qty, price, charges, why) -> None:
        self.trades.append({"day": day, "symbol": symbol, "side": side, "qty": qty,
                            "price": price, "value": round(qty * price, 2), "costs": charges,
                            "why": why})

    def _sell(self, pf: Portfolio, symbol: str, price: float, day: str, why: str) -> None:
        h = next(x for x in pf.holdings if x.symbol == symbol)
        qty = h.adj_qty
        fee = costs.trade_costs("SELL", round(qty * price, 2)).total
        pf.cash_deployable = round(pf.cash_deployable + qty * price - fee, 2)
        pf.holdings = [x for x in pf.holdings if x is not h]
        if pf is self.portfolio:
            self._note(day, symbol, "SELL", qty, price, fee, why)
            self.peak.pop(symbol, None)
            self.level.pop(symbol, None)
            self.forget(symbol)                # live waits for an analysis made after the sale

    def _buy(self, pf: Portfolio, idea: Idea, qty: float, price: float, day: str,
             level: float = 0.0) -> None:
        fee = costs.trade_costs("BUY", round(qty * price, 2)).total
        pf.cash_deployable = round(pf.cash_deployable - qty * price - fee, 2)
        bought = Holding(symbol=idea.symbol, sector=idea.sector, qty=qty, avg_buy_price=price,
                         adj_avg_price=price, adj_qty=qty, buy_date=day)
        held = next((h for h in pf.holdings if h.symbol == idea.symbol), None)
        if held is not None:
            held.add_lot(bought)
        else:
            pf.holdings = [*pf.holdings, bought]
        if pf is self.portfolio:
            self._note(day, idea.symbol, "BUY", qty, price, fee,
                       "idea" if held is None else "top-up")
            if held is None:
                self.level[idea.symbol] = level
                self.forget(idea.symbol)

    def _fund(self, pf: Portfolio, quote, symbol: str, spend: float, day: str) -> None:
        row = parking.fund(pf, quote, spend=spend, floor=settings.AUTOPILOT_MIN_CASH_FLOOR,
                           for_symbol=symbol, kind="deploy", day=day, existing_ids=set())
        if row is not None and pf is self.portfolio:
            self._note(day, row.symbol, row.side, row.qty, row.price, row.costs.total, "index")

    def _plan_buy(self, plan: Portfolio, idea: Idea, qty: float, price: float, day: str,
                  quote) -> None:
        value = round(qty * price, 2)
        self._fund(plan, quote, idea.symbol, value + costs.buy_charge(value), day)
        self._buy(plan, idea, qty, price, day)
        self._buys.append((idea, qty))
        self.decisions.append({"day": day, "act": "BUY", "symbol": idea.symbol, "qty": qty,
                               "at": price})

    @staticmethod
    def _stop(near: price_view.PriceView, symbol: str, before: str = "9999") -> tuple[float, float]:
        """(ATR %, stop %) on the sessions before `before`."""
        rows = near.current
        rows = rows[(rows["symbol"] == symbol) & (rows["date"] < before)].rename(
            columns={"high": "High", "low": "Low", "close": "Close"})
        atr = advisor.atr_pct(rows, settings.ADVISOR_ATR_PERIOD)
        return atr, advisor.compute_stop_pct(atr, "mid", "balanced")

    def _kept_level(self, near, idea: Idea, price: float, day: str) -> float:
        """The idea's invalidation price where live keeps it (`cases.invalidation_from`): above
        the stop, which covers the rest, and no nearer the buy than an ordinary day's move."""
        atr, stop = self._stop(near, idea.symbol, day)
        if not atr > 0:
            return 0.0
        low, noise = purchase_window(price, atr, stop)
        return idea.invalidation_level if low < idea.invalidation_level <= noise else 0.0

    # -- a session
    def open(self, day: str, near: price_view.PriceView) -> None:
        """Yesterday's orders, at today's open."""
        self._broke = set()
        self._carry(day, near, at_open=True)
        opens = _last_rows(near, day)
        pf, floor = self.portfolio, settings.AUTOPILOT_MIN_CASH_FLOOR
        quote = _quote(opens.get(parking.PARK_SYMBOL))
        for symbol, why in self._sells:
            if symbol in opens:
                self._sell(pf, symbol, opens[symbol], day, why)
            else:
                self.counts["orders not filled: no trade that session"] += 1
        for idea, qty in self._buys:
            price = opens.get(idea.symbol)
            if price is None:
                self.counts["orders not filled: no trade that session"] += 1
                continue
            value = round(qty * price, 2)
            self._fund(pf, quote, idea.symbol, value + costs.buy_charge(value), day)
            got = min(qty, parking.units_to_buy(value, pf.cash_deployable - floor, price))
            if got < qty:
                self.counts["buys cut to the cash held"] += 1
            if got >= 1:
                self._buy(pf, idea, got, price, day, self._kept_level(near, idea, price, day))
        if self._last:
            rows, _ = parking.rebalance(
                pf, {**self.marks, **opens}, quote, on=parking.switched_on(USER) and day >= self.parks_from,
                regime=self._regime, shares=deployment.breadth(USER).shares, floor=floor, day=day,
                existing_ids=set(), surveillance=lambda: "")
            for r in rows:
                self._note(day, r.symbol, r.side, r.qty, r.price, r.costs.total, "index")
        self._sells, self._buys = [], []

    def close(self, day: str, near: price_view.PriceView, hist: History) -> None:
        """The day's marks, then what the live rules do on its close, for the next open."""
        self._carry(day, near, at_open=False)
        closes = _last_rows(near, day)
        self.marks.update(closes)
        pf = self.portfolio
        pf.cash_deployable = round(pf.cash_deployable + self.flows.get(day, 0.0), 2)
        for h in pf.holdings:
            if h.symbol in closes:
                self.peak[h.symbol] = max(self.peak.get(h.symbol, 0.0), round(closes[h.symbol], 4))
        self.equity[day] = sizing.total_equity(pf, self.marks)
        self.held[day] = len(pf.holdings)
        self.invested[day] = sizing.holdings_value(pf, self.marks) / self.equity[day]
        self._regime = self.regimes.get(day)
        if self._regime is None:
            self.counts["days of an assumed NORMAL regime"] += 1
            self._regime = "NORMAL"
        self._exits(day, near, closes, hist)
        self.ideas = {s: i for s, i in self.ideas.items()       # too old to buy: not followed on
                      if _days(i.made_on, day) <= settings.DISCOVERY_REDIVE_AFTER_DAYS}
        self._entries(day, closes)
        self._last = day

    def _exits(self, day, near, closes, hist) -> None:
        for h in sorted(self.portfolio.holdings, key=lambda x: x.symbol):
            symbol = h.symbol
            if symbol not in closes:
                seen = near.frame[near.frame["symbol"] == symbol]["date"]
                if seen.empty or hist.sessions_after(seen.max(), day) >= GONE_SESSIONS:
                    self.counts["sold: no longer traded"] += 1
                    self._sell(self.portfolio, symbol, self.marks.get(symbol, h.adj_avg_price),
                               day, "no longer traded")
                continue
            if not self.own:
                continue
            said = advisor.decide(
                advisor.AdvisorSignals(
                    symbol=symbol, sector=h.sector, close=closes[symbol],
                    atr_stop_pct=self._stop(near, symbol)[1],
                    unrealised_pnl_pct=h.unrealised_pnl_pct(closes[symbol]),
                    holding_age_days=_days(h.buy_date, day), regime_label=self._regime,
                    peak_close_since_entry=self.peak.get(symbol)),
                h, "balanced", exit_rule="evidence",
                evidence=advisor.ExitEvidence(
                    sessions_held=hist.sessions_after(h.buy_date, day),
                    invalidation_level=self.level.get(symbol, 0.0)))
            if said.verdict == "EXIT":
                why = "+".join(said.triggers)
                self._sells.append((symbol, why))
                self.decisions.append({"day": day, "act": "SELL", "symbol": symbol, "why": why})
        for o in self.orders.get(day, ()):
            if o.side == "SELL" and o.symbol not in {s for s, _ in self._sells}:
                if o.symbol in closes and any(
                        h.symbol == o.symbol for h in self.portfolio.holdings):
                    self._sells.append((o.symbol, o.why))
                else:
                    self.counts["orders left out: the book does not hold the stock"] += 1

    def _entries(self, day, closes) -> None:
        """`autopilot._deploy_idle_cash` on a copy of the book, as if the day's sales and buys
        were made at its close: what each cap leaves for the next one."""
        floor = settings.AUTOPILOT_MIN_CASH_FLOOR
        plan = self.portfolio.model_copy(deep=True)
        leaving = {s for s, _ in self._sells}
        for symbol in leaving:
            self._sell(plan, symbol, closes[symbol], day, "")
        b = deployment.breadth(USER)
        quote = _quote(closes.get(parking.PARK_SYMBOL))
        marks = dict(self.marks)
        for o in self.orders.get(day, ()):
            if o.side != "BUY":
                continue
            if o.only_if_held and not any(h.symbol == o.symbol for h in plan.holdings):
                self.counts["orders left out: the book does not hold the stock"] += 1
            elif o.symbol not in closes:
                self.counts["orders left out: no price that day"] += 1
            else:
                self._plan_buy(plan, Idea(o.symbol, o.sector, 0.0, 0.0, math.inf, 0.0, day),
                               o.qty, closes[o.symbol], day, quote)
        if not self.own:
            return
        given = len(self._buys)
        equity = sizing.total_equity(plan, marks)
        wanted = b.position_inr(equity)
        target = deployment.target(self._regime, equity, b, floor)
        for idea in sorted(self.ideas.values(), key=lambda i: (-i.conviction, i.symbol)):
            if deployment.stop_reason(
                    target, b, equity=sizing.total_equity(plan, marks),
                    invested=sizing.holdings_value(plan, marks), holdings=len(plan.holdings),
                    opened=len(self._buys) - given, max_new=int(settings.AUTOPILOT_DEPLOY_MAX_NEW_PER_DAY)):
                break
            price = closes.get(idea.symbol)
            if (price is None or idea.symbol in leaving
                    or idea.symbol in self.barred.get(day, ())
                    or any(h.symbol == idea.symbol for h in plan.holdings)
                    or not sizing.entry_check(price, idea)[0]):
                continue
            size = sizing.size_buy(
                plan, marks, symbol=idea.symbol, sector=idea.sector, price=price, wanted=wanted,
                floor_cash=floor, charge=costs.buy_charge, spare=parking.sellable(plan, quote))
            if size.qty >= 1:
                self._plan_buy(plan, idea, size.qty, price, day, quote)


class IndexOnce:
    """All the money in NIFTYBEES at the first open the books can trade at, and held."""

    def __init__(self, capital: float):
        self.cash, self.units, self.price, self._last = capital, 0.0, 0.0, ""
        self.rules = RuleSet("NIFTYBEES, bought once")
        self.equity: dict[str, float] = {}

    def rules_on(self, day: str) -> RuleSet:
        return self.rules

    def symbols(self) -> set[str]:
        return {parking.PARK_SYMBOL}

    def open(self, day, near) -> None:
        q = math.prod(r for ex, r in near.ratios.get(parking.PARK_SYMBOL, ())
                      if self._last and self._last < ex <= day)
        self.units, self.price = self.units * q, self.price / q
        price = _last_rows(near, day).get(parking.PARK_SYMBOL)
        if self._last and not self.units and price:
            self.units = parking.units_to_buy(self.cash, self.cash, price)
            value = round(self.units * price, 2)
            self.cash -= value + costs.buy_charge(value)

    def close(self, day, near, hist) -> None:
        self.price = _last_rows(near, day).get(parking.PARK_SYMBOL, self.price)
        self.equity[day] = self.cash + self.units * self.price
        self._last = day


def _days(first: str, last: str) -> int:
    return (date.fromisoformat(last[:10]) - date.fromisoformat(first[:10])).days


def walk(hist: History, days, books, after_close=lambda day: None) -> None:
    """Each session in order: the orders at its open, the marks and decisions at its close."""
    def near(names):
        f = hist.frame(NEAR_SESSIONS, names)
        first = str(f["date"].min()) if len(f) else hist.today
        return price_view.read_view(f, hist.actions(first), as_of=hist.today)

    for day in days:
        names = sorted(set().union(*(b.symbols() for b in books)))
        hist.to_open(day)
        view = near(names)
        for b in books:
            with in_force(b.rules_on(day)):
                b.open(day, view)
        hist.to_close(day)
        view = near(names)
        for b in books:
            with in_force(b.rules_on(day)):
                b.close(day, view, hist)
        after_close(day)


# ---------------------------------------------------------------------------
# A run
# ---------------------------------------------------------------------------
@dataclass
class Run:
    books: list[Book]
    index: IndexOnce
    picks: list[dict[str, list[str]]]      # a version's best stocks, by screen day
    weeks: dict[str, dict]                 # screen day: universe, unknown, dark
    days: list[str]


def ideas_of(week: Week, rules: RuleSet, score: pd.Series, picks: list[str], book: Book,
             market: Market) -> list[Idea]:
    out: list[Idea] = []
    for symbol in picks:
        if len(out) >= rules.ideas_per_week:
            break
        if not book.wants(symbol, week.day):
            continue
        rows = week.of(symbol)
        low, high, level = levels(rules, float(rows["close"].iloc[-1]), rows)
        out.append(Idea(symbol, market.sector(symbol), float(score[symbol]), low, high, level,
                        week.day))
    return out


def replay(hist: History, versions: list[RuleSet], market: Market, *, first: str = "",
           last: str = "", capital: float = 10_000_000.0, progress=lambda text: None) -> Run:
    """Every version over the same sessions in one pass, from the first weekly screen with a
    momentum signal."""
    books = [Book(r, capital=capital, regimes=market.regimes) for r in versions]
    run = Run(books, IndexOnce(capital), [{} for _ in versions], {}, [])
    run.days = [d for d in hist.sessions[FIRST_SCREEN - 1:] if first <= d <= (last or "9999")]

    def after_close(day: str) -> None:
        if not hist.ends_week(day):
            return
        week = rank_week(hist, market)
        if "momentum" in week.dark:
            return
        run.weeks[day] = {"universe": len(week.universe), "unknown": len(week.unknown),
                          "dark": week.dark}
        for rules, book, picks in zip(versions, books, run.picks):
            with in_force(rules):
                score = composite(week, rules)
                picks[day] = best(week, score, settings.DISCOVERY_DEEP_DIVE_COUNT)
                book.take(ideas_of(week, rules, score, picks[day], book, market))
        if len(run.weeks) % 20 == 0:
            progress(f"{day}: {len(run.weeks)} screens")

    walk(hist, run.days, [*books, run.index], after_close)
    return run


@dataclass
class Returns:
    returns: dict[str, float] = field(default_factory=dict)      # symbol: percent
    ended_early: list[str] = field(default_factory=list)
    left_out: dict[str, str] = field(default_factory=dict)


def forward_returns(hist: History, picks: dict[str, list[str]],
                    horizons=HORIZONS) -> dict[str, dict[int, Returns]]:
    """What each screen's stocks did: from the open of the first session after it to the close
    of the h-th. A pass of its own with a `History` of its own, since it reads later days on
    purpose. A stock that stops trading on the way ends at its last close; left out, the ones
    that failed would vanish."""
    out: dict[str, dict[int, Returns]] = {}
    for day in sorted(picks):
        at = hist.index(day)
        ripe = [h for h in horizons if at + h < len(hist.sessions)]
        out[day] = {}
        if not ripe or not picks[day]:
            continue
        end = hist.sessions[at + max(ripe)]
        if end > hist.today:
            hist.to_close(end)
        first = hist.sessions[at + 1]
        f = hist.frame(hist.index(hist.today) - at, picks[day])
        view = price_view.read_view(f[f["date"] <= end], hist.actions(first), as_of=end).frame
        each = {s: g for s, g in view.groupby("symbol")}
        for h in ripe:
            stop, got = hist.sessions[at + h], Returns()
            for symbol in picks[day]:
                rows = each.get(symbol)
                rows = rows[rows["date"] <= stop] if rows is not None else None
                if (rows is None or rows.empty or rows["date"].iloc[0] != first
                        or not rows["open"].iloc[0] > 0):
                    got.left_out[symbol] = "no open to buy at"
                elif rows["basis"].nunique() > 1:
                    got.left_out[symbol] = "its price basis changed"
                else:
                    got.returns[symbol] = float(rows["close"].iloc[-1] / rows["open"].iloc[0]
                                                - 1) * 100
                    if rows["date"].iloc[-1] != stop:
                        got.ended_early.append(symbol)
            out[day][h] = got
    return out


# ---------------------------------------------------------------------------
# The measure and the rule
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Lead:
    """One week: B's best stocks' mean return less A's, in points, by horizon."""
    day: str
    points: dict[int, float]


def _mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def newey_west_t(xs: list[float], lags: int) -> float | None:
    """The mean over its standard error, which allows for weeks that share sessions."""
    n = len(xs)
    if n < 2:
        return None
    m = _mean(xs)
    d = [x - m for x in xs]
    var = sum(x * x for x in d) / n
    for lag in range(1, min(lags, n - 1) + 1):
        var += 2 * (1 - lag / (lags + 1)) * sum(d[i] * d[i - lag] for i in range(lag, n)) / n
    return m / math.sqrt(var / n) if var > 1e-12 else None


def leads_of(a: dict, b: dict) -> list[Lead]:
    out = []
    for day in sorted(set(a) & set(b)):
        points = {h: _mean(b[day][h].returns.values()) - _mean(a[day][h].returns.values())
                  for h in a[day] if h in b[day] and a[day][h].returns and b[day][h].returns}
        if points:
            out.append(Lead(day, points))
    return out


def years_of(leads: list[Lead]) -> dict[str, float]:
    each = defaultdict(list)
    for x in leads:
        each[x.day[:4]].append(x.points[READ_AT])
    return {y: _mean(v) for y, v in sorted(each.items())}


def verdict(leads: list[Lead], book_a: dict, book_b: dict) -> tuple[str, list[str]]:
    """The rule written before any run, on the clean weeks alone."""
    if len(leads) < MIN_WEEKS:
        return TOO_FEW, [f"{len(leads)} clean weeks; {MIN_WEEKS} are needed"]
    at30 = [x.points[READ_AT] for x in leads]
    mean, t, short = _mean(at30), newey_west_t(at30, LAGS), _mean(x.points[10] for x in leads)
    years = years_of(leads)
    won = sum(v > 0 for v in years.values())
    gain = book_b["return_pct"] - book_a["return_pct"]
    deeper = book_a["worst_fall_pct"] - book_b["worst_fall_pct"]
    checks = [
        (mean >= MIN_LEAD - 1e-9, f"mean lead at 30 sessions {mean:+.2f} points, at least "
                                  f"+{MIN_LEAD:g} needed"),
        (t is not None and t >= MIN_T, f"t {'none' if t is None else format(t, '.2f')}, at least "
                                       f"{MIN_T:g} needed"),
        (short > 0, f"mean lead at 10 sessions {short:+.2f} points, above 0 needed"),
        (3 * won >= 2 * len(years), f"ahead in {won} of {len(years)} years, two thirds needed"),
        (gain > 0, f"B's book ended {gain:+.1f} points from A's, above 0 needed"),
        (deeper <= DEEPER_FALL + 1e-9, f"B's worst fall {deeper:+.1f} points deeper, at most "
                                       f"{DEEPER_FALL:g} allowed")]
    said = [f"{'met' if ok else 'NOT met'}: {text}" for ok, text in checks]
    if all(ok for ok, _ in checks):
        return PASSES, said
    if mean < 0 and t is not None and t <= -MIN_T:
        return WORSE, said
    return NO_GAIN, said


def figures(equity: dict[str, float], days: list[str], trades=(), held=None) -> dict:
    """A book's result over `days`: each day's equity, its trades, the stocks it held."""
    days = [d for d in days if d in equity]
    if len(days) < 2:
        return {}
    top, fall = equity[days[0]], 0.0
    for d in days:
        top = max(top, equity[d])
        fall = min(fall, equity[d] / top - 1)
    years = _days(days[0], days[-1]) / 365.25
    growth = equity[days[-1]] / equity[days[0]]
    inside = [t for t in trades if days[0] < t["day"] <= days[-1]]
    stocks = [t for t in inside if t["symbol"] != parking.PARK_SYMBOL]
    average = _mean(equity[d] for d in days)
    return {
        "first_day": days[0], "last_day": days[-1], "sessions": len(days),
        "return_pct": round((growth - 1) * 100, 2),
        "a_year_pct": round((growth ** (1 / years) - 1) * 100, 2) if years >= 1 else None,
        "worst_fall_pct": round(fall * 100, 2),
        "turnover_a_year": round(sum(t["value"] for t in stocks) / 2 / average / years, 2),
        "costs_pct": round(sum(t["costs"] for t in inside) / average * 100, 2),
        "buys": sum(t["side"] == "BUY" for t in stocks),
        "sells": sum(t["side"] == "SELL" for t in stocks),
        "sold_for": dict(Counter(t["why"] for t in stocks if t["side"] == "SELL")),
        "stocks_held": round(_mean(held[d] for d in days), 1) if held else None,
    }


def build_report(run: Run, results: list[dict], registered: bool) -> dict:
    a, b = results
    leads = leads_of(a, b)
    sessions = run.days
    ends = {d: sessions[i + READ_AT] for i, d in enumerate(sessions) if i + READ_AT < len(sessions)}
    clean = [x for x in leads if READ_AT in x.points and ends.get(x.day, "9999") < CLEAN_BEFORE]
    later = [x for x in leads if x not in clean]
    before = [d for d in sessions if d < CLEAN_BEFORE]
    after = sessions[max(0, len(before) - 1):]
    books = [figures(x.equity, before, x.trades, x.held) for x in run.books]
    if not registered:
        word, why = NOT_REGISTERED, []
    elif all(books):
        word, why = verdict(clean, *books)
    else:
        word, why = TOO_FEW, ["no session before the clean weeks end"]

    def group(rows: list[Lead]) -> dict:
        at = {h: [x.points[h] for x in rows if h in x.points] for h in HORIZONS}
        return {"weeks": len(rows), "first": rows[0].day if rows else None,
                "last": rows[-1].day if rows else None,
                "lead": {str(h): round(_mean(v), 3) if v else None for h, v in at.items()},
                "t": {str(h): None if (t := newey_west_t(v, LAGS)) is None else round(t, 2)
                      for h, v in at.items()},
                "ahead": {str(h): sum(p > 0 for p in v) for h, v in at.items()},
                "years": {y: round(v, 2) for y, v in years_of(
                    [x for x in rows if READ_AT in x.points]).items()}}

    versions = []
    for rules, book, clean_book, got, picks in zip(
            (x.rules for x in run.books), run.books, books, results, run.picks):
        all_of = [r for each in got.values() for h, r in each.items() if h == READ_AT]
        versions.append({
            "rules": {k: v for k, v in asdict(rules).items() if v is not None},
            "clean": clean_book, "later": figures(book.equity, after, book.trades, book.held),
            "mean_return_30": round(_mean(
                _mean(got[x.day][READ_AT].returns.values()) for x in clean), 2) if clean else None,
            "stocks_a_week": round(_mean(len(p) for p in picks.values()), 1) if picks else None,
            "ended_early": sum(len(r.ended_early) for r in all_of),
            "left_out": dict(Counter(w for r in all_of for w in r.left_out.values())),
            "counts": dict(book.counts)})
    return {"label": LABEL, "verdict": word, "why": why, "clean_before": CLEAN_BEFORE,
            "first_day": sessions[0] if sessions else None,
            "last_day": sessions[-1] if sessions else None,
            "screens": len(run.weeks), "clean_weeks": group(clean), "later_weeks": group(later),
            "index": {"clean": figures(run.index.equity, before),
                      "later": figures(run.index.equity, after)},
            "universe": [min((w["universe"] for w in run.weeks.values()), default=0),
                         max((w["universe"] for w in run.weeks.values()), default=0)],
            "unknown_kept": max((w["unknown"] for w in run.weeks.values()), default=0),
            "dark_weeks": dict(Counter(s for w in run.weeks.values() for s in w["dark"])),
            "versions": versions, "limits": list(LIMITS)}


def render(r: dict) -> str:
    def pct(x):
        return "-" if x is None else f"{x:+.1f}%"

    out = [f"THE FIXED RULES, REPLAYED ({r['label']})",
           f"{r['first_day']} to {r['last_day']}, {r['screens']} weekly screens, "
           f"{r['universe'][0]} to {r['universe'][1]} companies each",
           "", f"VERDICT: {r['verdict']}", *(f"  {w}" for w in r["why"]), ""]
    for title, key in ((f"Weeks that count (result before {r['clean_before']})", "clean_weeks"),
                       ("Later weeks, shown and never counted", "later_weeks")):
        g = r[key]
        out.append(f"{title}: {g['weeks']}" + (f", {g['first']} to {g['last']}" if g["weeks"] else ""))
        for h in HORIZONS if g["weeks"] else ():
            if g["lead"][str(h)] is not None:
                out.append(f"  second less first, {h} sessions: {g['lead'][str(h)]:+.2f} points a "
                           f"week, t {g['t'][str(h)]}, ahead in {g['ahead'][str(h)]}")
        if g["years"]:
            out.append("  by year: " + ", ".join(f"{y} {v:+.2f}" for y, v in g["years"].items()))
    for title, key in (("The book over the weeks that count", "clean"), ("The book since", "later")):
        out += ["", title]
        for name, f in [(v["rules"]["name"], v[key]) for v in r["versions"]] + [
                ("NIFTYBEES, bought once", r["index"][key])]:
            if not f:
                out.append(f"  {name}: no sessions")
                continue
            out.append(f"  {name}: {pct(f['return_pct'])} ({pct(f['a_year_pct'])} a year), worst "
                       f"fall {pct(f['worst_fall_pct'])}, {f['first_day']} to {f['last_day']}")
            if f["stocks_held"] is not None:
                out.append(f"    {f['buys']} buys, {f['sells']} sales, {f['stocks_held']} stocks held, "
                           f"turnover {f['turnover_a_year']} a year, costs {f['costs_pct']}% of the "
                           f"book; sold for {f['sold_for']}")
    out += ["", "Counted"]
    for v in r["versions"]:
        out.append(f"  {v['rules']['name']}: {v['stocks_a_week']} stocks a week, mean return at 30 "
                   f"sessions {v['mean_return_30']}%; stopped trading on the way {v['ended_early']}; "
                   f"left out {v['left_out']}; {v['counts']}")
    out.append(f"  signals dark, in weeks: {r['dark_weeks']}; companies no listing knows, kept: at "
               f"most {r['unknown_kept']} a week")
    n = r["holiday_files"]
    out.append(f"  {n} holiday file{'' if n == 1 else 's'} left out: the session before, stored again; "
               f"files that could not be read: {len(r['unreadable_days'])}")
    return "\n".join([*out, "", "Limits", *(f"  - {x}" for x in r["limits"])])


# ---------------------------------------------------------------------------
# The command
# ---------------------------------------------------------------------------
def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def load_market(root: Path, older: Path | None) -> Market:
    today = _json(root / settings.DISCOVERY_DATA_DIR / "listing.json")
    industries = {}
    table = older / "industries.csv" if older else None
    if table and table.exists():
        with table.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                industries[row["Symbol"].strip().upper()] = row["Industry"].strip()
    regimes = {}
    for p in sorted((root / settings.PORTFOLIO_DATA_DIR / USER / "digests").glob("????-??-??.json")):
        label = (_json(p).get("deployment") or {}).get("regime")
        if label:
            regimes[p.stem] = label
    return Market(known_kinds(today.get("securities") or today,
                              _json(older / "listings.json") if older else None),
                  industries, regimes)


def open_history(root: Path, older: Path | None, keep: int = SCREEN_SESSIONS + 5) -> History:
    folders = [root / settings.DISCOVERY_BHAVCOPY_DIR, *([older / "bhavcopy"] if older else [])]
    longer = older / "corporate_actions.json" if older else None
    actions = load_action_list(longer if longer and longer.exists() else action_list_path(root))
    return History(folders, actions, _json(older / "deals.json") if older else None, keep)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--older", type=Path, help="a folder with older history")
    ap.add_argument("--rules", type=Path, action="append", default=[], help="a version's file")
    ap.add_argument("--from", dest="first", default="")
    ap.add_argument("--to", dest="last", default="")
    ap.add_argument("--capital", type=float, default=10_000_000.0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    logging.disable(logging.WARNING)          # the live modules log each stock they convert
    try:
        if len(args.rules) > 2:
            ap.error("two versions at most")
        given = [read_rules(p) for p in args.rules]
        versions = given if len(given) == 2 else [RuleSet("the live rules"), *given] if given \
            else list(QUESTION)
        hist = open_history(args.root, args.older)
        if len(hist.sessions) < FIRST_SCREEN:
            print(f"{len(hist.sessions)} sessions stored; a momentum signal needs {FIRST_SCREEN}")
            return 1
        run = replay(hist, versions, load_market(args.root, args.older), first=args.first,
                     last=args.last, capital=args.capital,
                     progress=lambda text: print(text, file=sys.stderr, flush=True))
        results = [forward_returns(open_history(args.root, args.older, keep=READ_AT + 30), picks)
                   for picks in run.picks]
        report = build_report(run, results, registered=not given)
        report["unreadable_days"] = hist.unreadable
        report["holiday_files"] = len(hist.holidays)
        print(json.dumps(report, indent=1) if args.json else render(report))
        return 0
    finally:
        logging.disable(logging.NOTSET)


if __name__ == "__main__":
    sys.exit(main())
