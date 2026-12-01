"""YARD-1: each idea judged against an index of companies its own size, beside
the NIFTY 50 (owner, 1 Dec 2026, "act on ATTR-1"; ATTR-1's recommendation R5).

About three in four stocks the screen can pick are small or micro companies.
Against the NIFTY 50 alone, skill and the size cycle are mixed: from 29 Aug the
universe trailed the NIFTY 50 by 7.7 points at 30 sessions, 7.1 of them from
size (ATTR-1). The NIFTY 50 stays the owner's bar; the size-matched index is
the yardstick for skill. Nothing buys, sells or sizes on it; FLOOR-2's shadow
rule reads it (core/portfolio/active_share.py).

**The construction** (ATTR-1's, its decision D3; fixed in docs/planning/
PI-2026-09/evidence/YARD-1-implementation.md before any production figure was
read):

- *The size bucket* of a stock: NSE's index lists as last read (`members`,
  refreshed when a week old): in the NIFTY 100 it is large, else in the NIFTY
  MIDCAP 150 mid, else in the NIFTY SMALLCAP 250 small; any other company is
  micro. Each bucket's index (SIZE_INDEX): the NIFTY 100, NIFTY MIDCAP 150,
  NIFTY SMALLCAP 250 and NIFTY MICROCAP 250. The lists are today's, not those
  of each call's day; the row keeps the day they were read (`members_as_of`).
- *Companies only* (ATTR-1 review F1): by NSE's listing
  (`universe.instrument_kind`). A fund, a trust or a symbol the listing does
  not know gets no size figure; it is counted each night.
- *The figure*: the row's own stock return as graded (`return_pct`) less its
  bucket index's move over the same two sessions as the row's NIFTY 50 leg
  (`size_sessions`): on the idea lanes from the close of the session before
  the entry open, on the shelf and advice lanes from the close of the call's
  day (the last session on or before it), to the close of `graded_on`.
- *The index closes* are NSE's own (its historical index data), each session's
  close exactly: a close not yet published leaves the row waiting (`pending`),
  and the next night reads again. Never the close of another day.
- *The lanes* (LANES): the ideas, that is the dive, screen and bare-model
  lanes (PR-017) and the shelf lane, and the holdings, that is the advice
  lane (each day's advice on a held stock, graded from the close of its day).
  The alert, switch and IPO lanes keep the NIFTY 50 alone.

**Rows** (`size_grades.jsonl` beside the user's `advice_outcomes.jsonl`): one
per (reference, horizon), written once, from the first outcome row of that
key; the outcome rows are never rewritten. `AuditOutcomeStore.load_all` joins
each row's figure onto its outcome (`size_index`, `size_pct`,
`size_excess_pct`), so every reader of the grades sees it. The first night
after the deploy sizes every row already graded.

Network: at most the three member lists a week and, a night, the index closes
the cache lacks, a month a call (NSE's endpoint answers about 70 sessions a
call). Both caches live in `audit.size_yard_dir`; past closes never change.
"""
from __future__ import annotations

import json
import logging
import math
import statistics
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from backend.shared.schemas.audit import IDEA_LANES
from core.audit.rules import excess
from core.config import settings

logger = logging.getLogger(__name__)

SIZE_INDEX = {"large": "NIFTY 100", "mid": "NIFTY MIDCAP 150",
              "small": "NIFTY SMALLCAP 250", "micro": "NIFTY MICROCAP 250"}
# The lists read for the buckets, in order: the first that holds a stock wins.
MEMBER_LISTS = (("large", "NIFTY 100"), ("mid", "NIFTY MIDCAP 150"),
                ("small", "NIFTY SMALLCAP 250"))
# A list shorter than this is a partial answer, never stored: a stock left out
# of it would be graded in a smaller bucket for good.
MIN_MEMBERS = {"NIFTY 100": 90, "NIFTY MIDCAP 150": 135, "NIFTY SMALLCAP 250": 225}
MEMBERS_MAX_AGE_DAYS = 7
LANES = (*IDEA_LANES, "shelf", "advice")
CHUNK_DAYS = 30                 # one call a month: NSE answers about 70 sessions a call
CALL_PAUSE_S = 0.6              # between NSE calls, as ATTR-1's reads


def enabled() -> bool:
    return bool(getattr(settings, "AUDIT_SIZE_YARD_ENABLED", True))


def _dir(folder: str | None = None) -> Path:
    return Path(folder or settings.AUDIT_SIZE_YARD_DIR)


def _day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# The buckets
# ---------------------------------------------------------------------------

def bucket_of(symbol: str, lists: dict[str, Iterable[str]]) -> str:
    """"large", "mid", "small" or "micro": the first list holding `symbol`."""
    sym = symbol.strip().upper()
    for size, name in MEMBER_LISTS:
        if sym in {str(s).strip().upper() for s in lists.get(name) or ()}:
            return size
    return "micro"


def _symbols(raw, index: str) -> list[str]:
    """The constituents in NSE's answer (`listEquityStocksByIndex`), without
    the index's own row."""
    rows = raw.get("data", []) if isinstance(raw, dict) else []
    return sorted({str(r.get("symbol", "")).strip().upper() for r in rows
                   if isinstance(r, dict) and str(r.get("symbol", "")).strip()
                   and str(r.get("symbol", "")).strip().upper() != index.upper()})


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write_json(path: Path, value) -> None:
    """A cache written whole (a unique temporary file, then a rename), so the
    nightly job and an on-demand grading never interleave a write."""
    from core.utils.atomic_io import atomic_write_json
    atomic_write_json(path, value, indent=None, sort_keys=True)


def members(on: date, *, folder: str | None = None,
            fetch: Callable[[str], object] | None = None) -> dict | None:
    """{"fetched_on": ISO day, "lists": {name: [symbols]}}: the cached lists,
    read again from NSE when a week old or missing. A read that fails, or
    gives a list shorter than MIN_MEMBERS, keeps the cached lists whole; with
    none cached, None (nothing is sized that night)."""
    path = _dir(folder) / "members.json"
    cached = _read_json(path)
    if not (isinstance(cached, dict) and isinstance(cached.get("lists"), dict)
            and all(isinstance(cached["lists"].get(n), list) for _s, n in MEMBER_LISTS)):
        cached = None
    fetched = _day(cached.get("fetched_on")) if cached else None
    if fetched is not None and 0 <= (on - fetched).days < MEMBERS_MAX_AGE_DAYS:
        return cached
    try:
        lists: dict[str, list[str]] = {}
        for _size, name in MEMBER_LISTS:
            got = _symbols((fetch or _fetch_members)(name), name)
            if len(got) < MIN_MEMBERS[name]:
                raise ValueError(f"{name}: {len(got)} constituents, fewer than "
                                 f"{MIN_MEMBERS[name]}")
            lists[name] = got
    except Exception as exc:
        logger.warning("[audit.size] index lists not read, the cached ones stand "
                       "(non-fatal): %s", exc)
        return cached
    fresh = {"fetched_on": on.isoformat(), "lists": lists}
    try:
        _write_json(path, fresh)
    except OSError as exc:
        logger.warning("[audit.size] index lists not cached (non-fatal): %s", exc)
    return fresh


# ---------------------------------------------------------------------------
# The index closes
# ---------------------------------------------------------------------------

def _closes_from(rows) -> dict[str, float]:
    """{ISO day: close} from NSE's historical index rows."""
    out: dict[str, float] = {}
    for r in rows or ():
        try:
            day = datetime.strptime(str(r["EOD_TIMESTAMP"]), "%d-%b-%Y").date()
            close = float(r["EOD_CLOSE_INDEX_VAL"])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(close) and close > 0:
            out[day.isoformat()] = close
    return out


def _spans(days: Iterable[date]) -> list[tuple[date, date]]:
    """The missing sessions grouped into calls: each span starts at a missing
    session and runs CHUNK_DAYS calendar days at most."""
    out: list[tuple[date, date]] = []
    for d in sorted(set(days)):
        if out and (d - out[-1][0]).days < CHUNK_DAYS:
            out[-1] = (out[-1][0], d)
        else:
            out.append((d, d))
    return out


def closes(needed: dict[str, set[date]], *, folder: str | None = None,
           fetch: Callable[[str, date, date], list] | None = None,
           pause: float = CALL_PAUSE_S) -> dict[str, dict[str, float]]:
    """{index: {ISO day: close}} for the four size indices, the cache first.
    The sessions in `needed` ({index: sessions}) it lacks are read from NSE, a
    span of at most a month a call, and cached. A session NSE does not answer
    for stays missing and is asked again the next night; after a failed call
    nothing more is asked that night (the rows wait)."""
    path = _dir(folder) / "closes.json"
    raw = _read_json(path)
    cache: dict[str, dict[str, float]] = {}
    for name in SIZE_INDEX.values():
        series = raw.get(name) if isinstance(raw, dict) else None
        cache[name] = {str(d): float(v) for d, v in series.items()
                       if isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) and v > 0} if isinstance(series, dict) else {}
    changed, calls, failed = False, 0, False
    for name in SIZE_INDEX.values():
        missing = [d for d in needed.get(name, ()) if d.isoformat() not in cache[name]]
        for a, b in _spans(missing):
            if failed:
                break
            if calls and pause:
                time.sleep(pause)
            calls += 1
            try:
                got = _closes_from((fetch or _fetch_closes)(name, a, b))
            except Exception as exc:
                logger.warning("[audit.size] %s closes %s..%s not read (non-fatal): %s",
                               name, a, b, exc)
                failed = True
                continue
            got = {d: v for d, v in got.items() if a.isoformat() <= d <= b.isoformat()}
            if got:
                cache[name].update(got)
                changed = True
    if changed:
        try:
            _write_json(path, cache)
        except OSError as exc:
            logger.warning("[audit.size] index closes not cached (non-fatal): %s", exc)
    return cache


def _fetch_members(name: str):
    from services.data.fetchers.nse_client import nse_session
    with nse_session() as nse:
        return nse.listEquityStocksByIndex(name)


def _fetch_closes(name: str, start: date, end: date) -> list:
    from services.data.fetchers.nse_client import nse_session
    with nse_session() as nse:
        return nse.fetch_historical_index_data(name, start, end)


# ---------------------------------------------------------------------------
# One row's figure
# ---------------------------------------------------------------------------

def size_sessions(row) -> tuple[date, date] | None:
    """The two sessions whose closes the row's NIFTY 50 leg reads: on the idea
    lanes the session before the entry open and `graded_on`
    (idea_lanes.grade_calls); on the shelf and advice lanes the call's day
    and `graded_on`, each walked back to the last session on or before it
    (BenchmarkSeries.close_on, as outcomes._grade_one and the advice lane
    read it)."""
    from core.audit.benchmark import _session_for
    from core.intelligence.rl.nse_calendar import trading_days_ago
    end = _day(row.graded_on)
    if end is None:
        return None
    if row.lane in IDEA_LANES:
        entry_on = _day(getattr(row, "entry_on", ""))
        if entry_on is None:
            return None
        start = trading_days_ago(entry_on, 1)
    else:
        start = _day(row.issued_on)
        if start is None:
            return None
    first, last = _session_for(start), _session_for(end)
    if first is None or last is None or not first < last:
        return None
    return first, last


def size_grade(row, *, bucket: str, series: dict[str, float],
               members_as_of: str) -> dict | None:
    """The size row for one outcome row, or None while a close is missing."""
    sessions = size_sessions(row)
    if sessions is None:
        return None
    index = SIZE_INDEX[bucket]
    first, last = sessions
    a, b = series.get(first.isoformat()), series.get(last.isoformat())
    if not a or not b:
        return None
    index_pct = round((b / a - 1.0) * 100.0, 4)
    return {"ref": row.ref, "horizon_td": int(row.horizon_td), "lane": row.lane,
            "symbol": row.symbol, "bucket": bucket, "index": index,
            "members_as_of": members_as_of, "start_on": first.isoformat(),
            "end_on": last.isoformat(), "index_entry": a, "index_exit": b,
            "index_pct": index_pct, "return_pct": float(row.return_pct),
            "size_excess_pct": excess(float(row.return_pct), index_pct),
            "graded_at": datetime.now(timezone.utc).isoformat()}


# ---------------------------------------------------------------------------
# The night's pass
# ---------------------------------------------------------------------------

def _summary() -> dict:
    """`sized` rows written tonight; `already` sized before; `not_company` a
    fund, trust or unknown symbol (never sized); `pending` waits for a close
    or the lists; `unreadable` a row whose sessions cannot be told."""
    return {"sized": 0, "already": 0, "not_company": 0, "pending": 0, "unreadable": 0}


def grade_size(on: date, user_id: str | None = None, *, store=None, base_dir: str | None = None,
               size_dir: str | None = None, listing: dict | None = None,
               fetch_members: Callable | None = None, fetch_closes: Callable | None = None,
               pause: float = CALL_PAUSE_S, **_ignored) -> dict:
    """Size every outcome row of LANES graded by `on` that has no size row.
    Never raises for one row; reads NSE only when a row needs it."""
    from core.audit.store import AuditOutcomeStore, SizeGradeStore
    from core.discovery.universe import COMPANY, instrument_kind
    summary = _summary()
    if not enabled():
        return {**summary, "enabled": False}
    store = store or AuditOutcomeStore(user_id=user_id, base_dir=base_dir)
    sized = SizeGradeStore(store.path.parent)
    done = set(sized.load())
    first: dict[tuple[str, int], object] = {}
    for r in store.load_raw():
        if r.lane in LANES and (_day(r.graded_on) or date.max) <= on:
            first.setdefault(r.key(), r)
    todo = []
    for key, r in first.items():
        if key in done:
            summary["already"] += 1
        else:
            todo.append(r)
    if not todo:
        return summary
    if listing is None:
        from services.data.fetchers.bhavcopy import load_listing
        listing = load_listing()
    if not listing:
        summary["pending"] += len(todo)
        summary["no_listing"] = True
        return summary
    companies = []
    for r in todo:
        if instrument_kind(r.symbol, listing) != COMPANY:
            summary["not_company"] += 1
        else:
            companies.append(r)
    spans = {}
    for r in companies:
        try:
            spans[r.key()] = size_sessions(r)
        except Exception as exc:
            logger.debug("[audit.size] %s %s: sessions unread: %s", r.lane, r.ref, exc)
            spans[r.key()] = None
    summary["unreadable"] = sum(1 for s in spans.values() if s is None)
    companies = [r for r in companies if spans[r.key()] is not None]
    if not companies:
        return summary
    lists = members(on, folder=size_dir, fetch=fetch_members)
    if lists is None:
        summary["pending"] += len(companies)
        summary["no_lists"] = True
        return summary
    buckets = {r.key(): bucket_of(r.symbol, lists["lists"]) for r in companies}
    needed: dict[str, set[date]] = {}
    for r in companies:
        needed.setdefault(SIZE_INDEX[buckets[r.key()]], set()).update(spans[r.key()])
    series = closes(needed, folder=size_dir, fetch=fetch_closes, pause=pause)
    for r in companies:
        try:
            bucket = buckets[r.key()]
            row = size_grade(r, bucket=bucket, series=series[SIZE_INDEX[bucket]],
                             members_as_of=str(lists["fetched_on"]))
        except Exception as exc:
            logger.debug("[audit.size] %s %s not sized: %s", r.lane, r.ref, exc)
            row = None
        if row is None:
            summary["pending"] += 1
            continue
        sized.append(row)
        summary["sized"] += 1
    return summary


# ---------------------------------------------------------------------------
# What the auditor's report and the weekly scorecard show
# ---------------------------------------------------------------------------

# The groups: the ideas' groups as the idea record reads them (ideas.group_of),
# then the shelf ideas and the holdings (the advice lane).
GROUPS = ("buy_dives", "rejected_dives", "screen_only", "bare_buys", "shelf", "holdings")
GROUP_LABELS = {"buy_dives": "BUY dives", "rejected_dives": "rejected dives",
                "screen_only": "screen only", "bare_buys": "the bare model's BUYs",
                "shelf": "shelf ideas", "holdings": "holdings (each day's advice)"}
LINE_HORIZON_TD = 30
MIN_N = 30                      # under it a group reads "too few to judge" (ideas.MIN_N)
TOO_FEW = "too few to judge"


def group_of(row, floor: float) -> str:
    """The row's group; "" for none."""
    if row.lane == "shelf":
        return "shelf"
    if row.lane == "advice":
        return "holdings"
    from core.audit.ideas import group_of as idea_group
    return idea_group(row, floor)


def _figure(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def group_stats(rows: list, min_n: int = MIN_N) -> dict:
    """`graded` rows; `n` of them with a size figure; over those same n rows,
    the mean excess over the NIFTY 50 and the mean and median excess over the
    size-matched index, and the share ahead of it, in points."""
    pairs = [(_figure(r.excess_pct), _figure(getattr(r, "size_excess_pct", None)))
             for r in rows]
    pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
    out = {"graded": len(rows), "n": len(pairs), "nifty_mean_pct": None,
           "size_mean_pct": None, "size_median_pct": None, "size_beat_pct": None,
           "judge": TOO_FEW if len(pairs) < min_n else ""}
    if pairs:
        nifty = [a for a, _b in pairs]
        size = [b for _a, b in pairs]
        out.update(nifty_mean_pct=round(statistics.fmean(nifty), 4),
                   size_mean_pct=round(statistics.fmean(size), 4),
                   size_median_pct=round(statistics.median(size), 4),
                   size_beat_pct=round(sum(1 for v in size if v > 0) / len(size) * 100.0, 2))
    return out


def size_record(rows: Iterable, horizons: Iterable[int], *, as_of: date | None = None,
                floor: float | None = None, min_n: int = MIN_N) -> dict:
    """{"horizons": {h: {group: group_stats}}, "floor", "min_n"}. With `as_of`,
    only grades whose horizon ended on or before it. One value per (reference,
    horizon): the first row written, as the idea record reads them."""
    if floor is None:
        from core.audit.ideas import _floor
        floor = _floor()
    first: dict[tuple[str, int], object] = {}
    for r in rows:
        if r.lane not in LANES:
            continue
        if as_of is not None and str(r.graded_on)[:10] > as_of.isoformat():
            continue
        first.setdefault(r.key(), r)
    out: dict = {"horizons": {}, "floor": floor, "min_n": min_n}
    for h in horizons:
        by_group: dict[str, list] = {g: [] for g in GROUPS}
        for (_ref, hh), r in first.items():
            if hh == h:
                g = group_of(r, floor)
                if g:
                    by_group[g].append(r)
        out["horizons"][str(h)] = {g: group_stats(by_group[g], min_n) for g in GROUPS}
    return out


def _part(label: str, s: dict) -> str:
    if not s["n"]:
        return f"{label}: not measured yet (0 of {s['graded']})"
    text = (f"{label} {s['nifty_mean_pct']:+.1f} against the NIFTY 50, "
            f"{s['size_mean_pct']:+.1f} against their size (median {s['size_median_pct']:+.1f}, "
            f"{s['size_beat_pct']:.0f}% ahead; n {s['n']} of {s['graded']}")
    return text + (f", {s['judge']})" if s["judge"] else ")")


def horizon_text(record: dict, horizon: int) -> str:
    """One sentence for one horizon: each group with graded rows."""
    h = (record.get("horizons") or {}).get(str(horizon)) or {}
    parts = [_part(GROUP_LABELS[g], h[g]) for g in GROUPS if g in h and h[g]["graded"]]
    if not parts:
        return f"At {horizon} sessions: nothing graded yet."
    return f"At {horizon} sessions, mean points over the same rows: " + "; ".join(parts) + "."


def size_line(record: dict, horizon: int = LINE_HORIZON_TD) -> str:
    """The weekly scorecard's line."""
    h = (record.get("horizons") or {}).get(str(horizon)) or {}
    if not any(s.get("graded") for s in h.values()):
        return (f"No idea or holding has reached {horizon} sessions yet "
                "(against companies their size).")
    return ("Skill, against companies their size; the NIFTY 50 stays the bar. "
            + horizon_text(record, horizon))
