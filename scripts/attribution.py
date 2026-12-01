"""ATTR-1: where did the gap to the NIFTY 50 come from? An attribution, by stage.

A read-only report, run by hand. Each stored weekly screen is graded forward
from the first session after its run (PR-041's entry), and the path from the
market to the book is cut into stages, each measured on the same dates:

  1. universe   every stock the screen could have picked (its cut, the rest
                inside its floors, and the stocks its guards rejected),
                equally weighted, against the NIFTY 50, the NIFTY 500 and a
                size-matched index (below)
  2. screen     the cut against the universe (the chain) and against the
                rest (PR-041's lead, re-derived)
  3. deep dive  of the cut: the stocks the run shelved, against the cut, the
                cut's top N by screen rank (N = the number shelved), the cut's
                stocks the run did not dive, and those it dived and did not
                shelve; every idea the run shelved (re-dives and IPOs too)
                against the NIFTY 50
  4. conviction every dive of the run by its conviction band, against the cut
  5. the book   the paper book against the same money held in the NIFTY 50,
                split into its idle cash and its holdings; each idea it bought
                against the idea's own entry; each sale against holding on

The size-matched index of a group is the mix of index returns its stocks'
sizes call for: a stock in the NIFTY 100 counts as the NIFTY 100, one in the
NIFTY MIDCAP 150 as that index, one in the NIFTY SMALLCAP 250 as that, and any
other as the NIFTY MICROCAP 250. The memberships are the ones read when the
report runs (today's lists), not the lists of each screen's day.

Who was dived is read from the score history: an analysis on a Saturday from
12:25 IST is the weekly run's deep dive (PR-039's `analysis_kind`). The history
on production begins 26 Aug 2026, so the screens run before then have no
"dived" groups: only their shelved stocks (the shelf's events) are known.
Shelved means an `added` or `redived` shelf event on the run's day (IST).

Returns are PR-041's: chained on NSE's previous close in the price view
(FIX-034: splits and bonuses converted; a stock whose basis changed by what no
ratio converts has no return and is left out and counted). Index returns are
the index closes on the same two sessions. Horizons 10, 30 and 60 sessions,
each only when matured. No costs, no dividends, no taxes.

Pooling: each stage's figure is a difference of two group means on one
screen; over the screens it is the mean and the median of those differences,
every screen weighted equally, with the number of screens and of stocks
beside. Groups with a stock or two a week are also pooled stock by stock (each
stock's return less its own screen's cut mean). Nothing here is tested
against a rule: the card asks which stage lost the money, and how sure.

Reads (nothing is written, no network, no model call): the stored bhavcopy,
NSE's corporate-action list beside it, the weekly screens, the listing, the
score history, the shelf's events, the paper book's transactions and value
history, and a folder of index closes and memberships (`--indices`: files
`close_<INDEX>.json`, {"YYYY-MM-DD": close}, and `members_<INDEX>.json`, a
list of symbols, with the index's name's spaces as underscores).

Usage (repository root, or a production-shaped `--root`):
    python -B scripts/attribution.py --indices DIR [--root DIR] [--end YYYY-MM-DD]
        [--split YYYY-MM-DD] [--json]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True     # no __pycache__ beside a production-shaped root

import argparse  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import statistics  # noqa: E402
from collections import defaultdict  # noqa: E402
from datetime import date, timedelta  # noqa: E402
from pathlib import Path  # noqa: E402

_REPO = Path(__file__).resolve().parents[1]
for _p in (str(_REPO), str(_REPO / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from core.config import settings  # noqa: E402
from scripts import missed_risers as mr  # noqa: E402
from scripts import screen_cut as sc  # noqa: E402

HORIZONS = (10, 30, 60)
READ_AT = 30                       # the per-screen table's horizon
# The score history on production begins 26 Aug 2026: runs from this day on
# have their dives read; the screens before it are pooled apart.
SPLIT = date(2026, 8, 29)
BENCH = "NIFTY 50"
WIDE = "NIFTY 500"
SIZE_INDEX = {"large": "NIFTY 100", "mid": "NIFTY MIDCAP 150",
              "small": "NIFTY SMALLCAP 250", "micro": "NIFTY MICROCAP 250"}
MEMBERS = (("large", "NIFTY 100"), ("mid", "NIFTY MIDCAP 150"),
           ("small", "NIFTY SMALLCAP 250"))     # first list that holds a stock wins
INDICES = (BENCH, WIDE, *SIZE_INDEX.values())
# Conviction bands (the card's), with the floor's underside for context.
BANDS = ((None, 0.55, "below 0.55"), (0.55, 0.62, "0.55-0.62"),
         (0.62, 0.70, "0.62-0.70"), (0.70, None, "0.70 and above"))
IDEA_BUYS = ("DEPLOY", "SWITCH")   # autopilot buys of a shelf idea (ADD tops up a holding)
POSITION_INR = 320000.0            # one 3.2% position of a Rs 1 crore book, for money lines

LIMITS = (
    "One market period, a few months: neighbouring screens' windows overlap, so the "
    "screens are far fewer independent tests than their count.",
    "Size buckets are today's index lists, not each screen's: a stock that moved between "
    "buckets since is counted in its bucket of today.",
    "Equal weights against capitalisation-weighted indices: part of any gap is that "
    "difference, not the stage's choice.",
    "Who was dived comes from the score history's Saturday analyses from 12:25 IST; the "
    "history begins 26 Aug 2026, so earlier screens have no dived groups.",
    "Shelved is a shelf event on the run's day. A cut stock already on the shelf, or dived "
    "within the month, is not dived again and counts as not dived.",
    "Price returns only: no dividends, costs or taxes; the indices are price indices too.",
    "The book's split into idle cash and holdings treats its value points as the dates "
    "money moved; costs, dividends and a trade between two points fall in 'holdings'. "
    "Its rupees follow the money (the Rs 90 lakh of 19 Nov weighs most); its points "
    "weigh each step equally.",
)


# ---------------------------------------------------------------------------
# Small arithmetic
# ---------------------------------------------------------------------------
def _r2(x):
    return None if x is None else round(float(x), 2)


def summary(values) -> dict:
    """n, mean and median (two places) of the values that are there."""
    values = [float(v) for v in values if v is not None and math.isfinite(v)]
    if not values:
        return {"n": 0, "mean": None, "median": None}
    return {"n": len(values), "mean": _r2(statistics.fmean(values)),
            "median": _r2(statistics.median(values))}


def _diff(a, b):
    return None if a is None or b is None else a - b


# ---------------------------------------------------------------------------
# Indices
# ---------------------------------------------------------------------------
def _file_key(name: str) -> str:
    return name.replace(" ", "_")


def load_indices(folder: Path) -> tuple[dict[str, dict[str, float]], dict[str, str], list[str]]:
    """({index: {day: close}}, {symbol: size bucket}, notes)."""
    folder = Path(folder)
    closes: dict[str, dict[str, float]] = {}
    notes: list[str] = []
    for name in INDICES:
        raw = mr._read_json(folder / f"close_{_file_key(name)}.json", None)
        if not isinstance(raw, dict) or not raw:
            notes.append(f"no closes for {name}: figures that need it are left blank")
            continue
        closes[name] = {str(d)[:10]: float(v) for d, v in raw.items()
                        if isinstance(v, (int, float)) and v > 0}
    bucket: dict[str, str] = {}
    for size, name in MEMBERS:
        raw = mr._read_json(folder / f"members_{_file_key(name)}.json", None)
        if not isinstance(raw, list) or not raw:
            notes.append(f"no member list for {name}: its stocks count as smaller")
            continue
        for sym in raw:
            bucket.setdefault(str(sym).strip().upper(), size)
    return closes, bucket, notes


def index_return(closes: dict, name: str, entry: str, exit_: str) -> float | None:
    """The index's % move from the entry session's close to the exit's; None
    when either close is missing."""
    series = closes.get(name) or {}
    a, b = series.get(entry), series.get(exit_)
    if not a or not b:
        return None
    return (b / a - 1.0) * 100.0


def size_of(sym: str, bucket: dict[str, str]) -> str:
    return bucket.get(sym, "micro")


def size_matched(symbols: list[str], bucket: dict, index_moves: dict) -> tuple[float | None, dict]:
    """(the size-matched index return of a group, its share in each bucket):
    each stock counts as its bucket's index."""
    if not symbols:
        return None, {}
    shares = defaultdict(int)
    for s in symbols:
        shares[size_of(s, bucket)] += 1
    total = 0.0
    for size, k in shares.items():
        move = index_moves.get(SIZE_INDEX[size])
        if move is None:
            return None, dict(shares)
        total += k * move
    return total / len(symbols), dict(shares)


# ---------------------------------------------------------------------------
# Dives and the shelf
# ---------------------------------------------------------------------------
def shelf_days(root: Path) -> tuple[dict[date, set[str]], dict[str, list[date]]]:
    """({IST day: symbols shelved that day}, {symbol: days shelved, ascending}):
    an `added` or `redived` event."""
    by_day: dict[date, set[str]] = defaultdict(set)
    by_sym: dict[str, list[date]] = defaultdict(list)
    disc = mr._resolve(root, settings.DISCOVERY_DATA_DIR)
    for e in mr._read_jsonl(disc / "shelf_events.jsonl"):
        if e.get("event") not in ("added", "redived"):
            continue
        at = mr._utc(e.get("ts"))
        sym = str(e.get("symbol") or "").strip().upper()
        if at is None or not sym:
            continue
        day = at.astimezone(mr.IST).date()
        by_day[day].add(sym)
        by_sym[sym].append(day)
    for days in by_sym.values():
        days.sort()
    return by_day, by_sym


def dives_by_day(analyses: dict) -> dict[date, dict[str, float]]:
    """{run day: {symbol: conviction}}: the weekly run's deep dives, the last
    of a stock's day where it was dived twice."""
    out: dict[date, dict[str, float]] = defaultdict(dict)
    for sym, rows in analyses.items():
        for a in sorted(rows, key=lambda a: a.at):
            if a.kind == "deep dive":
                out[a.day][sym] = float(a.score)
    return out


# ---------------------------------------------------------------------------
# One screen
# ---------------------------------------------------------------------------
GROUPS = ("universe", "cut", "rest", "rejected", "shelved", "dived_not_shelved",
          "not_dived", "top_n", "all_shelved")


def grade_screen(priced: dict, sessions: list[date], entry: date, members: dict[str, list[str]],
                 dives: dict[str, float] | None, closes: dict, bucket: dict) -> dict:
    """The matured horizons' figures for one screen."""
    start = sessions.index(entry)
    out: dict[int, dict] = {}
    asked = sorted({s for group in members.values() for s in group} | set(dives or {}))
    for h in HORIZONS:
        if start + h >= len(sessions):
            continue
        exit_ = sessions[start + h].isoformat()
        rets = {s: v[0] for s, v in
                sc.forward_returns(priced, asked, entry.isoformat(), exit_).items()}
        moves = {name: index_return(closes, name, entry.isoformat(), exit_) for name in INDICES}
        row: dict = {"exit": exit_, "index": {k: _r2(v) for k, v in moves.items()}, "groups": {}}
        for key, group in members.items():
            have = [s for s in group if s in rets]
            stats = summary(rets[s] for s in have)
            stats["asked"] = len(group)
            if key in ("universe", "cut", "shelved", "all_shelved") and have:
                sm, shares = size_matched(have, bucket, moves)
                stats["size_matched"] = _r2(sm)
                stats["shares"] = shares
            row["groups"][key] = stats
        cut_mean = row["groups"]["cut"]["mean"]
        # Stock by stock: each return less the screen's cut mean, and less the NIFTY 50.
        row["stocks"] = {key: [(s, _r2(rets[s]), _r2(_diff(rets[s], cut_mean)),
                                _r2(_diff(rets[s], moves.get(BENCH))))
                               for s in members[key] if s in rets]
                         for key in ("shelved", "dived_not_shelved", "not_dived", "top_n",
                                     "all_shelved")}
        row["dives"] = [(s, conv, _r2(rets[s]), _r2(_diff(rets[s], cut_mean)),
                         _r2(_diff(rets[s], moves.get(BENCH))))
                        for s, conv in sorted((dives or {}).items()) if s in rets]
        out[h] = row
    return out


def _stage(row: dict) -> dict:
    """One screen's stage differences at one horizon (None where a side is missing)."""
    g, ix = row["groups"], row["index"]
    m = {k: g[k]["mean"] if g[k]["n"] else None for k in g}
    um = m["universe"]
    sm_u = g["universe"].get("size_matched")
    return {
        "universe_vs_nifty50": _diff(um, ix.get(BENCH)),
        "size_vs_nifty50": _diff(sm_u, ix.get(BENCH)),
        "universe_vs_size_matched": _diff(um, sm_u),
        "universe_vs_nifty500": _diff(um, ix.get(WIDE)),
        "cut_vs_universe": _diff(m["cut"], um),
        "cut_vs_rest": _diff(m["cut"], m["rest"]),
        "cut_vs_size_matched": _diff(m["cut"], g["cut"].get("size_matched")),
        "shelved_vs_cut": _diff(m["shelved"], m["cut"]),
        "shelved_vs_top_n": _diff(m["shelved"], m["top_n"]),
        "shelved_vs_not_dived": _diff(m["shelved"], m["not_dived"]),
        "shelved_vs_dived_not_shelved": _diff(m["shelved"], m["dived_not_shelved"]),
        "shelved_vs_nifty50": _diff(m["shelved"], ix.get(BENCH)),
        "shelved_vs_size_matched": _diff(m["shelved"], g["shelved"].get("size_matched")),
        "all_shelved_vs_nifty50": _diff(m["all_shelved"], ix.get(BENCH)),
        "all_shelved_vs_size_matched": _diff(m["all_shelved"],
                                             g["all_shelved"].get("size_matched")),
    }


STAGES = (
    ("universe_vs_nifty50", "1. universe less NIFTY 50", "universe"),
    ("size_vs_nifty50", "   of it, size (size-matched index less NIFTY 50)", "universe"),
    ("universe_vs_size_matched", "   of it, the universe less its size-matched index", "universe"),
    ("universe_vs_nifty500", "   universe less NIFTY 500", "universe"),
    ("cut_vs_universe", "2. cut less universe", "cut"),
    ("cut_vs_rest", "   cut less rest (PR-041's lead)", "cut"),
    ("cut_vs_size_matched", "   cut less its size-matched index", "cut"),
    ("shelved_vs_cut", "3. shelved (of the cut) less cut", "shelved"),
    ("shelved_vs_top_n", "   shelved less the cut's top N by rank", "shelved"),
    ("shelved_vs_not_dived", "   shelved less the cut's not dived", "shelved"),
    ("shelved_vs_dived_not_shelved", "   shelved less dived, not shelved", "shelved"),
    ("shelved_vs_nifty50", "   shelved (of the cut) less NIFTY 50", "shelved"),
    ("shelved_vs_size_matched", "   shelved less its size-matched index", "shelved"),
    ("all_shelved_vs_nifty50", "   every idea shelved that day less NIFTY 50", "all_shelved"),
    ("all_shelved_vs_size_matched", "   every idea shelved less its size-matched", "all_shelved"),
)


# ---------------------------------------------------------------------------
# Pooling
# ---------------------------------------------------------------------------
def pool(screens: list[dict], h: int) -> dict:
    rows = [s["horizons"][h] for s in screens if h in s["horizons"]]
    stages = {}
    for key, _label, group in STAGES:
        vals = [(_stage(r)[key], r["groups"][group]["n"]) for r in rows]
        vals = [(v, n) for v, n in vals if v is not None]
        stats = summary(v for v, _ in vals)
        stats["stocks"] = sum(n for _, n in vals)
        stats["led"] = len([v for v, _ in vals if v > 0])
        stages[key] = stats
    stocks = {}
    for key in ("shelved", "dived_not_shelved", "not_dived", "top_n", "all_shelved"):
        items = [x for r in rows for x in r["stocks"][key]]
        stocks[key] = {"vs_cut": summary(x[2] for x in items),
                       "vs_nifty50": summary(x[3] for x in items),
                       "own": summary(x[1] for x in items)}
    bands = {}
    for lo, hi, label in BANDS:
        items = [x for r in rows for x in r["dives"]
                 if (lo is None or x[1] >= lo - 1e-9) and (hi is None or x[1] < hi - 1e-9)]
        bands[label] = {"vs_cut": summary(x[3] for x in items),
                        "vs_nifty50": summary(x[4] for x in items),
                        "own": summary(x[2] for x in items)}
    groups = {}
    for key in GROUPS:
        groups[key] = summary(r["groups"][key]["mean"] for r in rows if r["groups"][key]["n"])
    nifty = summary(r["index"].get(BENCH) for r in rows)
    sizes = {}
    for key in ("universe", "cut", "shelved", "all_shelved"):
        counts = defaultdict(int)
        for r in rows:
            for size, k in (r["groups"][key].get("shares") or {}).items():
                counts[size] += k
        total = sum(counts.values())
        sizes[key] = ({size: round(100.0 * counts[size] / total, 1) for size in SIZE_INDEX}
                      if total else {})
    return {"screens": len(rows), "stages": stages, "stocks": stocks, "bands": bands,
            "group_means": groups, "nifty50": nifty, "sizes": sizes}


# ---------------------------------------------------------------------------
# The book
# ---------------------------------------------------------------------------
def close_on(closes: dict, name: str):
    series = sorted((closes.get(name) or {}).items())

    def at(d: date) -> float | None:
        key = d.isoformat()
        best = None
        for k, v in series:
            if k > key:
                break
            best = v
        return best
    return at


def book_vs_nifty(points: list[dict], nifty_at, start: date | None, end: date | None) -> dict:
    """The book against its own equity held in the NIFTY 50 at each value point:
    rupees gained or lost against it, split into idle cash (its cash times the
    index's move) and holdings (the rest)."""
    pts = sorted((p for p in points if isinstance(p.get("total_equity"), (int, float))
                  and mr._iso_day(p.get("date"))), key=lambda p: str(p["date"]))
    pts = [p for p in pts if (end is None or mr._iso_day(p["date"]) <= end)]
    if start is not None:
        before = [p for p in pts if mr._iso_day(p["date"]) < start]
        pts = ([before[-1]] if before else []) + [p for p in pts
                                                  if mr._iso_day(p["date"]) >= start]
    if len(pts) < 2:
        return {"available": False}
    gap = cash_cost = 0.0
    tw_gap = tw_cash = 0.0             # points of return, each step on its own equity
    cash_share, equity = [], []
    pnl_total = flows_total = 0.0
    nifty_total = 0.0
    for a, b in zip(pts, pts[1:]):
        na, nb = nifty_at(mr._iso_day(a["date"])), nifty_at(mr._iso_day(b["date"]))
        if not na or not nb:
            return {"available": False, "reason": f"no NIFTY 50 close for {a['date']}"}
        r = nb / na - 1.0
        flow = float(b.get("capital_in") or 0) - float(a.get("capital_in") or 0)
        pnl = float(b["total_equity"]) - float(a["total_equity"]) - flow
        te, cash = float(a["total_equity"]), float(a.get("cash") or 0.0)
        gap += pnl - te * r
        cash_cost += -cash * r
        pnl_total += pnl
        nifty_total += te * r
        flows_total += flow
        if te > 0:
            cash_share.append(100.0 * cash / te)
            equity.append(te)
            tw_gap += 100.0 * (pnl - te * r) / te
            tw_cash += 100.0 * (-cash * r) / te
    last = pts[-1]
    mean_eq = statistics.fmean(equity) if equity else None
    return {"available": True, "from": pts[0]["date"], "to": last["date"],
            "points": len(pts), "pnl_inr": round(pnl_total), "nifty_pnl_inr": round(nifty_total),
            "gap_inr": round(gap), "idle_cash_inr": round(cash_cost),
            "holdings_inr": round(gap - cash_cost), "deposits_inr": round(flows_total),
            "capital_in_end": round(float(last.get("capital_in") or 0)),
            "mean_cash_share_pct": _r2(statistics.fmean(cash_share)) if cash_share else None,
            "mean_equity_inr": round(mean_eq) if mean_eq else None,
            "gap_points": _r2(tw_gap), "idle_cash_points": _r2(tw_cash),
            "holdings_points": _r2(tw_gap - tw_cash)}


def _session_on_or_after(sessions: list[date], d: date) -> date | None:
    return next((s for s in sessions if s >= d), None)


def book_trades(root: Path, raw: dict, priced: dict, sessions: list[date], closes: dict,
                shelved_days: dict[str, list[date]], end: date | None) -> dict:
    """Each autopilot buy of a shelf idea against the idea's entry (the close of
    the first session after the dive that shelved it), and each autopilot sale
    against holding on 10 and 30 sessions, both less the NIFTY 50 over the same
    sessions."""
    book = mr._resolve(root, settings.PORTFOLIO_DATA_DIR) / settings.PORTFOLIO_DEFAULT_USER_ID
    txns = [t for t in mr._read_jsonl(book / "transactions.jsonl")
            if mr._iso_day(t.get("date")) and (end is None or mr._iso_day(t["date"]) <= end)]
    counts = defaultdict(int)
    for t in txns:
        counts[f"{t.get('side')} {t.get('source')}"] += 1
    buys, sales = [], []
    for t in txns:
        side, src = t.get("side"), t.get("source")
        day = mr._iso_day(t["date"])
        sym = str(t.get("symbol") or "").strip().upper()
        price = float(t.get("price") or 0.0)
        if src != "autopilot" or price <= 0:
            continue
        if side == "BUY" and str(t.get("verdict") or "").upper() in IDEA_BUYS:
            idea = [d for d in shelved_days.get(sym, []) if d <= day]
            if not idea:
                counts["idea buys with no shelving found"] += 1
                continue
            entry = next((s for s in sessions if s > idea[-1]), None)
            traded = _session_on_or_after(sessions, day)
            if entry is None or traded is None:
                continue
            moved = (sc.forward_returns(priced, [sym], entry.isoformat(), traded.isoformat())
                     .get(sym) if entry <= traded else None)
            close_t = _raw_close(raw.get(sym), traded)
            if moved is None or not close_t:
                counts["idea buys with no price path"] += 1
                continue
            # what the buy paid over the idea's entry: the path to the trade day,
            # then the fill against that day's close (same basis)
            paid = ((1 + moved[0] / 100.0) * (price / close_t) - 1.0) * 100.0
            nifty = index_return(closes, BENCH, entry.isoformat(), traded.isoformat())
            buys.append({"symbol": sym, "idea": idea[-1].isoformat(), "entry": entry.isoformat(),
                         "bought": day.isoformat(), "verdict": t.get("verdict"),
                         "sessions_late": sessions.index(traded) - sessions.index(entry),
                         "paid_over_entry_pct": _r2(paid),
                         "vs_nifty50": _r2(_diff(paid, nifty))})
        elif side == "SELL":
            sold = _session_on_or_after(sessions, day)
            if sold is None:
                continue
            close_s = _raw_close(raw.get(sym), sold)
            row = {"symbol": sym, "sold": day.isoformat(),
                   "triggers": len(t.get("triggers") or []), "after": {}}
            for h in (10, 30):
                i = sessions.index(sold) + h
                if i >= len(sessions) or not close_s:
                    continue
                later = sessions[i]
                moved = sc.forward_returns(priced, [sym], sold.isoformat(),
                                           later.isoformat()).get(sym)
                if moved is None:
                    continue
                held = ((close_s / price) * (1 + moved[0] / 100.0) - 1.0) * 100.0
                nifty = index_return(closes, BENCH, sold.isoformat(), later.isoformat())
                row["after"][h] = {"held_on_pct": _r2(held), "vs_nifty50": _r2(_diff(held, nifty))}
            sales.append(row)
    out = {"counts": dict(sorted(counts.items())), "buys": buys, "sales": sales,
           "buy_summary": {"paid_over_entry": summary(b["paid_over_entry_pct"] for b in buys),
                           "vs_nifty50": summary(b["vs_nifty50"] for b in buys),
                           "sessions_late": summary(b["sessions_late"] for b in buys)},
           "sale_summary": {h: {"held_on": summary(s["after"][h]["held_on_pct"]
                                                   for s in sales if h in s["after"]),
                                "vs_nifty50": summary(s["after"][h]["vs_nifty50"]
                                                      for s in sales if h in s["after"])}
                            for h in (10, 30)}}
    return out


def _raw_close(rows, day: date) -> float | None:
    """The stored close of `day` (as NSE printed it), or None."""
    if rows is None:
        return None
    hit = rows[rows["date"] == day.isoformat()]
    if not len(hit):
        return None
    value = hit["close"].iloc[0]
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if value > 0 and math.isfinite(value) else None


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------
def build_report(root: Path, indices: Path, *, end: date | None = None,
                 split: date = SPLIT) -> dict:
    root = Path(root)
    report: dict = {"limits": list(LIMITS), "notes": [], "screens": [], "pooled": {},
                    "split": split.isoformat(), "book": {}}
    notes = report["notes"]
    closes, bucket, index_notes = load_indices(indices)
    notes.extend(index_notes)
    screens, screen_notes = sc.load_screens(root, end)
    notes.extend(screen_notes)
    if not screens:
        report["error"] = "no stored weekly screen: nothing to grade"
        return report
    sessions, eod, other_rows, priced_frame, price_notes = sc.load_prices(root, end, min(screens))
    notes.extend(price_notes)
    report["sessions_to"] = sessions[-1].isoformat() if sessions else None
    groups = sc.by_symbol(eod)
    priced = sc.by_symbol(priced_frame)
    listing = (mr._read_json(mr._resolve(root, settings.DISCOVERY_DATA_DIR) / "listing.json",
                             {}) or {}).get("securities") or None
    analyses, read_from, _gate = mr._read_analyses(root, min(screens) - timedelta(days=31))
    report["dives_read_from"] = read_from
    dived = dives_by_day(analyses)
    first_dive = min(dived) if dived else None
    shelved_on, shelved_days = shelf_days(root)

    entries: dict[date, tuple[date, date]] = {}
    for screen_day in sorted(screens):
        record = screens[screen_day]
        if not sc.candidates_of(record) or screen_day not in sessions:
            notes.append(f"screen of {screen_day}: no candidates or no session that day; "
                         "not graded")
            continue
        ran, _recorded = sc.run_day(record, screen_day)
        entry = next((d for d in sessions if d > ran), None)
        if entry is None:
            continue
        if entry in entries:
            notes.append(f"screen of {entries[entry][0]} enters with the screen of "
                         f"{screen_day}; only the later is graded")
        entries[entry] = (screen_day, ran)

    for entry, (screen_day, ran) in sorted(entries.items()):
        record = screens[screen_day]
        cands = [c["symbol"] for c in sc.candidates_of(record)]
        rejected = sorted(set(sc._symbols(record.get("rejected") or {})) - set(cands))
        rest, unlisted = sc.rest_of(groups, listing, screen_day, set(cands) | set(rejected))
        shelved_today = shelved_on.get(ran, set())
        dives = dived.get(ran) if first_dive is not None and ran >= first_dive else None
        shelved = [s for s in cands if s in shelved_today]
        members = {
            "universe": sorted(set(cands) | set(rest) | set(rejected)),
            "cut": cands, "rest": rest, "rejected": rejected, "shelved": shelved,
            "dived_not_shelved": ([s for s in cands if s in dives and s not in shelved_today]
                                  if dives is not None else []),
            "not_dived": ([s for s in cands if s not in dives and s not in shelved_today]
                          if dives is not None else []),
            "top_n": cands[:len(shelved)],
            "all_shelved": sorted(shelved_today),
        }
        horizons = grade_screen(priced, sessions, entry, members, dives, closes, bucket)
        report["screens"].append({
            "screen": screen_day.isoformat(), "ran": ran.isoformat(), "entry": entry.isoformat(),
            "period": "from split" if ran >= split else "before split",
            "dives_known": dives is not None,
            "sizes": {k: len(v) for k, v in members.items()}, "not_in_listing": unlisted,
            "dived_that_day": len(dives or {}),
            "shelved_outside_cut": len(shelved_today - set(cands)),
            "horizons": horizons})

    for label, pick in (("all screens", lambda s: True),
                        ("before split", lambda s: s["period"] == "before split"),
                        ("from split", lambda s: s["period"] == "from split")):
        chosen = [s for s in report["screens"] if pick(s)]
        report["pooled"][label] = {h: pool(chosen, h) for h in HORIZONS}

    book = mr._resolve(root, settings.PORTFOLIO_DATA_DIR) / settings.PORTFOLIO_DEFAULT_USER_ID
    points = mr._read_jsonl(book / "value_history.jsonl")
    nifty_at = close_on(closes, BENCH)
    report["book"]["whole"] = book_vs_nifty(points, nifty_at, None, end)
    report["book"]["from split"] = book_vs_nifty(points, nifty_at, split, end)
    days = sorted(d for d in (mr._iso_day(p.get("date")) for p in points) if d is not None)
    months = sorted({(d.year, d.month) for d in days if end is None or d <= end})
    report["book"]["months"] = {}
    for y, m in months:
        first = date(y, m, 1)
        last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
        report["book"]["months"][f"{y}-{m:02d}"] = book_vs_nifty(
            points, nifty_at, first, min(last, end) if end else last)
    report["book"]["trades"] = book_trades(root, groups, priced, sessions, closes, shelved_days,
                                           end)
    return report


# ---------------------------------------------------------------------------
# Printing
# ---------------------------------------------------------------------------
def _f(x, places: int = 2) -> str:
    return "-" if x is None else f"{x:+.{places}f}"


def _stat(s: dict) -> str:
    return f"{_f(s.get('mean'))} (median {_f(s.get('median'))}, n {s.get('n', 0)})"


def render(report: dict) -> str:
    out = ["ATTR-1: where the gap to the NIFTY 50 came from, stage by stage",
           f"prices to {report.get('sessions_to')}; dives read from {report.get('dives_read_from')};"
           f" split at runs from {report['split']}"]
    if report.get("error"):
        return "\n".join(out + [report["error"]])
    out.append("")
    out.append(f"== PER SCREEN at {READ_AT} sessions (% points; group sizes: cut / universe / "
               "shelved of the cut / dived that day)")
    out.append("screen     run        entry      cut  univ shelv dived | univ-N50  size-N50 "
               "cut-univ cut-rest shelv-cut shelv-N50")
    for s in report["screens"]:
        z = s["sizes"]
        h = s["horizons"].get(READ_AT)
        st = _stage(h) if h else {}
        out.append(f"{s['screen']} {s['ran']} {s['entry']} {z['cut']:4d} {z['universe']:5d} "
                   f"{z['shelved']:5d} {s['dived_that_day'] if s['dives_known'] else '-':>5} | "
                   + " ".join(f"{_f(st.get(k)):>8}" for k in
                              ("universe_vs_nifty50", "size_vs_nifty50", "cut_vs_universe",
                               "cut_vs_rest", "shelved_vs_cut", "shelved_vs_nifty50")))
    for label, by_h in report["pooled"].items():
        out.append("")
        out.append(f"== POOLED, {label.upper()} (each screen weighted equally: mean (median, "
                   "screens), stocks, screens the first side led)")
        for h in HORIZONS:
            p = by_h[h]
            out.append(f"-- {h} sessions: {p['screens']} screens; NIFTY 50 {_stat(p['nifty50'])}")
            for key, text, _g in STAGES:
                st = p["stages"][key]
                out.append(f"   {text:<56} {_stat(st)} stocks {st['stocks']}, led {st['led']}")
            out.append("   size shares, % of stocks (large / mid / small / micro): " + "; ".join(
                f"{k} " + " / ".join(f"{v.get(z, 0):g}" for z in SIZE_INDEX)
                for k, v in p["sizes"].items() if v))
            out.append("   group means: " + "; ".join(
                f"{k} {_f(v['mean'])}" for k, v in p["group_means"].items()))
            out.append("   stock by stock, less the screen's cut mean | less NIFTY 50 | own:")
            for key, v in p["stocks"].items():
                out.append(f"     {key:<18} {_stat(v['vs_cut'])} | {_stat(v['vs_nifty50'])} | "
                           f"{_stat(v['own'])}")
            out.append("   dives by conviction, less the cut mean | less NIFTY 50 | own:")
            for band, v in p["bands"].items():
                out.append(f"     {band:<18} {_stat(v['vs_cut'])} | {_stat(v['vs_nifty50'])} | "
                           f"{_stat(v['own'])}")
    out.append("")
    out.append("== THE BOOK against its own equity held in the NIFTY 50 (rupees)")
    labels = ["whole", "from split", *sorted(report["book"].get("months") or {})]
    for label in labels:
        b = (report["book"].get(label) or (report["book"].get("months") or {}).get(label) or {})
        if not b.get("available"):
            out.append(f"   {label}: not available ({b.get('reason', 'too few value points')})")
            continue
        out.append(f"   {label}, {b['from']} to {b['to']} ({b['points']} points): book "
                   f"{b['pnl_inr']:+,}, NIFTY 50 {b['nifty_pnl_inr']:+,}, gap {b['gap_inr']:+,} = "
                   f"idle cash {b['idle_cash_inr']:+,} + holdings {b['holdings_inr']:+,}; "
                   f"mean cash share {b['mean_cash_share_pct']}%, deposits {b['deposits_inr']:,}")
        out.append(f"      in points of return (each step on its own equity, summed): gap "
                   f"{_f(b['gap_points'])} = idle cash {_f(b['idle_cash_points'])} + holdings "
                   f"{_f(b['holdings_points'])}; mean equity Rs {b['mean_equity_inr']:,}")
    t = report["book"].get("trades") or {}
    if t:
        bs = t["buy_summary"]
        out.append(f"   trades read: {t['counts']}")
        out.append(f"   idea buys: paid over the idea's entry {_stat(bs['paid_over_entry'])}; "
                   f"less NIFTY 50 {_stat(bs['vs_nifty50'])}; sessions late "
                   f"{_stat(bs['sessions_late'])}")
        for h, v in t["sale_summary"].items():
            out.append(f"   sales, held on {h} sessions instead: {_stat(v['held_on'])}; less "
                       f"NIFTY 50 {_stat(v['vs_nifty50'])}")
        for b in t["buys"]:
            out.append(f"     buy  {b['symbol']:<12} idea {b['idea']} entry {b['entry']} bought "
                       f"{b['bought']} ({b['verdict']}, {b['sessions_late']} sessions late): "
                       f"{_f(b['paid_over_entry_pct'])}%, less N50 {_f(b['vs_nifty50'])}")
        for s in t["sales"]:
            out.append(f"     sale {s['symbol']:<12} {s['sold']}: " + ", ".join(
                f"{h} sessions on {_f(v['held_on_pct'])}% (less N50 {_f(v['vs_nifty50'])})"
                for h, v in s["after"].items()))
    out.append("")
    out.append(f"money: one position of Rs {POSITION_INR:,.0f}; 1 point = Rs "
               f"{POSITION_INR / 100:,.0f}")
    out.append("== NOTES")
    out.extend(f"   {n}" for n in report["notes"])
    out.append("== LIMITS")
    out.extend(f"   {x}" for x in report["limits"])
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--indices", required=True)
    ap.add_argument("--end", type=date.fromisoformat)
    ap.add_argument("--split", type=date.fromisoformat, default=SPLIT)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    report = build_report(Path(args.root), Path(args.indices), end=args.end, split=args.split)
    if args.json:
        print(json.dumps(report, default=str, indent=1))
    else:
        print(render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
