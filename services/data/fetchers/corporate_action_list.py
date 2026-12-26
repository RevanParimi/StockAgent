"""
FIX-034 — NSE's corporate-action list for every equity, cached beside the
price store.

NSE's daily delivery file (bhavcopy.py) restates no split, bonus or demerger:
measured on 28 Nov 2026, 49 of 49 equity splits and bonuses from 20 Mar to
27 Nov kept the previous close unadjusted, so each reads as a fall. The price
view (core/discovery/price_view.py) converts them with the ratios NSE lists;
this module keeps that list.

refresh_action_list(end)  -> ask NSE for every equity row with an ex-date from
                             the store's first session to `end`, at most 365
                             days a request, and cache it; on any failure the
                             cache stands. Never raises.
load_action_list(path)    -> the cached list (ActionList) | None
actions_between(a, b)     -> the list for the ex-dates a..b, asked now, else the
                             cached one when it answers for b: the holding sync's
                             second source (FIX-075). Never raises.
known_actions(a, b)       -> the same for a screen or a hand sale between two
                             syncs: the list on hand when it answers, else NSE
                             asked once (FIX-079). Never raises.

The cache is {DISCOVERY_DATA_DIR}/corporate_actions.json:
{"fetched_at": UTC ISO time, "fetched_on": IST date, "from": first ex-date
asked, "to": last ex-date asked, "rows": [{"symbol", "series", "subject",
"exDate"}]}. One request answered 2,339 rows for 1 Oct 2025 to 31 Dec 2026
(28 Nov 2026). The daily bhavcopy job and the weekly discovery run refresh it,
so it is current for the weekly screen and for the weekday review's watchlist
levels alike. A list read before the session a reader reads, or one that does
not reach back to its first session, is named by the reader, never read as
complete.

House pattern as corporate_events.py: an isolated _make_nse_client factory
(tests monkeypatch it), close_nse in a finally.
"""
from __future__ import annotations

import json
import logging
import pathlib
import tempfile
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from core.config import settings

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
_MAX_SPAN_DAYS = 365            # one request covers at most this many days
_SLEEP_BETWEEN_CALLS = 0.5      # same safe margin as nse_announcements.py
_KEPT_FIELDS = ("symbol", "series", "subject", "exDate")
# FIX-075: the holding sync's second source.
_READS = 2                      # how often the whole market is asked for
_WAIT_BETWEEN_READS = 2.0       # seconds
_ALWAYS_ROWS_DAYS = 60          # the market lists rows in any two months: none is no answer
_NAMING_DAYS = _MAX_SPAN_DAYS   # a year, one request: long enough to name most stocks it knows
# FIX-079: a screen's or a hand sale's list, kept by this process.
_ASK_WAIT_S = 10.0              # how long a request waits for the one that is asking NSE
_ASK_AGAIN_S = 60.0             # how long a failed ask stands before NSE is asked again
_ask_lock = threading.Lock()
_kept: ActionList | None = None
_ask_failed: tuple[float, str] | None = None     # (when, why)
_now = time.monotonic           # a seam: tests move the clock


@dataclass(frozen=True)
class ActionList:
    """NSE's rows and what they cover: every equity row with an ex-date from
    `covers_from` to `covers_to` as NSE listed them on `fetched_on` (IST)."""
    rows: tuple[dict, ...]
    covers_from: str
    covers_to: str
    fetched_on: str


def _make_nse_client():
    """Isolated factory so tests can monkeypatch it."""
    from nse import NSE
    return NSE(download_folder=pathlib.Path(tempfile.mkdtemp()))


def _cache_path() -> pathlib.Path:
    return pathlib.Path(settings.DISCOVERY_DATA_DIR) / "corporate_actions.json"


def _spans(first: date, last: date) -> list[tuple[date, date]]:
    """[first, last] cut into consecutive spans of at most _MAX_SPAN_DAYS."""
    out, start = [], first
    while start <= last:
        stop = min(last, start + timedelta(days=_MAX_SPAN_DAYS - 1))
        out.append((start, stop))
        start = stop + timedelta(days=1)
    return out


def _read_span(nse, first: date, last: date) -> list[dict]:
    raw = nse.actions("equities",
                      from_date=datetime(first.year, first.month, first.day),
                      to_date=datetime(last.year, last.month, last.day))
    items = raw.get("data") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise ValueError(f"unexpected actions() answer: {type(raw).__name__}")
    return [{k: str(item.get(k) or "") for k in _KEPT_FIELDS}
            for item in items if isinstance(item, dict)]


def refresh_action_list(end: date | None = None, first: date | None = None,
                        path: pathlib.Path | None = None) -> dict:
    """Read NSE's list for ex-dates from `first` (default: the price store's
    first session) to `end` (default: today, IST) and cache it whole. A failed
    request leaves the cache as it was: a partial list is never written.

    Returns {"fresh": bool, "from", "to", "rows", "error"}."""
    end = end or datetime.now(IST).date()
    path = path or _cache_path()
    out = {"fresh": False, "from": first.isoformat() if first else "", "to": end.isoformat(),
           "rows": 0, "error": ""}
    try:
        nse = _make_nse_client()
    except Exception as exc:
        out["error"] = f"NSE client unavailable: {exc}"[:200]
        logger.warning("[corporate_action_list] %s; the cached list stands", out["error"])
        return out
    if first is None:
        from services.data.stores.eod_store import EodStore
        first = EodStore().earliest_day() or end
    first = min(first, end)
    out["from"] = first.isoformat()
    rows: list[dict] = []
    try:
        for i, (a, b) in enumerate(_spans(first, end)):
            if i:
                time.sleep(_SLEEP_BETWEEN_CALLS)
            rows.extend(_read_span(nse, a, b))
    except Exception as exc:
        out["error"] = f"actions() failed: {exc}"[:200]
        logger.warning("[corporate_action_list] %s; the cached list stands", out["error"])
        return out
    finally:
        from services.data.fetchers.nse_client import close_nse
        close_nse(nse)
    record = {"fetched_at": datetime.now(timezone.utc).isoformat(),
              "fetched_on": datetime.now(IST).date().isoformat(),
              "from": first.isoformat(), "to": end.isoformat(), "rows": rows}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record), encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:
        out["error"] = f"cache write failed: {exc}"[:200]
        logger.error("[corporate_action_list] %s", out["error"])
        return out
    out.update(fresh=True, rows=len(rows))
    logger.info("[corporate_action_list] %d rows, ex-dates %s to %s", len(rows), first, end)
    return out


def load_action_list(path: pathlib.Path | None = None) -> ActionList | None:
    """The cached list, or None when there is none or it cannot be read."""
    path = path or _cache_path()
    if not path.exists():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        rows = record["rows"]
        if not isinstance(rows, list):
            raise ValueError("rows is not a list")
        return ActionList(rows=tuple(r for r in rows if isinstance(r, dict)),
                          covers_from=str(record.get("from") or ""),
                          covers_to=str(record.get("to") or ""),
                          fetched_on=str(record.get("fetched_on") or ""))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logger.warning("[corporate_action_list] cache unreadable %s: %s", path, exc)
        return None


def _two_months_to(day: date) -> date:
    return day - timedelta(days=_ALWAYS_ROWS_DAYS)


def _lists_rows_to(day: date, rows) -> bool:
    """Whether `rows` name a stock with an ex-date in the two months to `day`."""
    from services.data.fetchers.corporate_events import _parse_nse_date
    since, until = _two_months_to(day).isoformat(), day.isoformat()
    return any(str(r.get("symbol") or "").strip()
               and since <= (_parse_nse_date(str(r.get("exDate") or "")) or "") <= until
               for r in rows)


def _read_market(first: date, last: date) -> list[dict]:
    """NSE's rows for every equity with an ex-date from `first` to `last`,
    each once. Raises when a request fails or its answer lists nothing for
    its last two months, which every request covers."""
    nse = _make_nse_client()
    rows: list[dict] = []
    try:
        for i, (a, b) in enumerate(_spans(first, last)):
            if i:
                time.sleep(_SLEEP_BETWEEN_CALLS)
            found = _read_span(nse, min(a, _two_months_to(b)), b)
            if not _lists_rows_to(b, found):
                raise ValueError(f"no row in the two months to {b}")
            rows.extend(found)
    finally:
        from services.data.fetchers.nse_client import close_nse
        close_nse(nse)
    return [dict(r) for r in dict.fromkeys(tuple(r.items()) for r in rows)]


def _falls_short(listed: ActionList, first: date, on: date) -> str:
    """Why `listed` does not answer for the ex-dates from `first` to `on`; ""
    when it does: it starts by `first`, reaches `on`, was read on `on` or
    later and names a stock in the two months to `on`."""
    if not listed.covers_from or listed.covers_from > first.isoformat():
        return f"starts {listed.covers_from or '?'}"
    read_to = min(listed.fetched_on, listed.covers_to)
    if read_to < on.isoformat():
        return f"was read for days up to {read_to or '?'}"
    if not _lists_rows_to(on, listed.rows):
        return f"has no row in the two months to {on}"
    return ""


def actions_between(first: date, on: date) -> tuple[ActionList | None, str]:
    """(NSE's list for every equity with an ex-date from `first` to `on`, ""),
    or (None, why) when no list answers for those days. FIX-075: it answers
    for a held stock whose own list NSE did not give, so a missing row must
    mean that no action went ex: one with no row in the two months to `on`
    is a failed read (an empty answer is cached like any other).

    It answers only for a stock it names. A stock with no row at all may be
    one this list never holds: NSE keeps funds and small-company (SME) stocks
    in lists of their own. So it is asked for a year at least: most stocks
    have some row in a year (a dividend, a meeting), whatever their buy date.

    Asked now, twice at most. Else the cached list, when it starts by
    `first`, reaches `on` and was read on `on` or later: the 16:30 review
    judges the session before, whose list the 19:00 job read that evening.
    The cache is never written here."""
    asked_from = min(first, on - timedelta(days=_NAMING_DAYS - 1))
    failed = ""
    for attempt in range(_READS):
        if attempt:
            time.sleep(_WAIT_BETWEEN_READS)
        try:
            rows = _read_market(asked_from, on)
        except Exception as exc:
            failed = type(exc).__name__
            logger.warning("[corporate_action_list] the whole market's list could not be read "
                           "(%d of %d): %s", attempt + 1, _READS, exc)
            continue
        return ActionList(rows=tuple(rows), covers_from=asked_from.isoformat(),
                          covers_to=on.isoformat(),
                          fetched_on=datetime.now(IST).date().isoformat()), ""
    why = f"the whole market's list could not be read ({failed})"
    cached = load_action_list()
    if cached is None:
        return None, f"{why}, and none is stored"
    short = _falls_short(cached, first, on)
    if short:
        return None, f"{why}, and the stored one {short}"
    logger.warning("[corporate_action_list] the list stored on %s answers for %s",
                   cached.fetched_on, on)
    return cached, ""


def forget_actions() -> None:
    """Drop what `known_actions` keeps (tests: one must not answer for another)."""
    global _kept, _ask_failed
    _kept = _ask_failed = None


def _on_hand(first: date, on: date) -> ActionList | None:
    """The list this process keeps, else the stored one, when it answers."""
    global _kept
    kept = _kept
    if kept is not None and not _falls_short(kept, first, on):
        return kept
    stored = load_action_list()
    if stored is None or _falls_short(stored, first, on):
        return None
    _kept = stored
    return stored


def known_actions(first: date, on: date) -> tuple[ActionList | None, str]:
    """(a list that answers for every equity's ex-dates from `first` to `on`,
    ""), or (None, why). FIX-079: for a screen or a hand sale, which come many
    a minute, where `actions_between` serves the one evening sync.

    The list on hand comes first; the 19:00 job stores the day's, so NSE is
    asked only from an ex-date's open to that evening, once however many
    requests wait, and not for `_ASK_AGAIN_S` after a failure. The stored list
    is never written here."""
    global _kept, _ask_failed
    listed = _on_hand(first, on)
    if listed is not None:
        return listed, ""
    if not _ask_lock.acquire(timeout=_ASK_WAIT_S):
        return None, "the whole market's list is still being read"
    try:
        listed = _on_hand(first, on)           # the request before this one asked
        if listed is not None:
            return listed, ""
        if _ask_failed is not None and _now() - _ask_failed[0] < _ASK_AGAIN_S:
            return None, _ask_failed[1]
        try:
            asked_from = min(first, _two_months_to(on))
            if _kept is not None:              # never less than was known: one list serves all
                asked_from = min(asked_from, date.fromisoformat(_kept.covers_from))
            rows = _read_market(asked_from, on)
        except Exception as exc:
            why = f"the whole market's list could not be read ({type(exc).__name__})"
            logger.warning("[corporate_action_list] %s for a screen or a hand sale: %s", why, exc)
            _ask_failed = (_now(), why)
            return None, why
        _kept = ActionList(rows=tuple(rows), covers_from=asked_from.isoformat(),
                           covers_to=on.isoformat(),
                           fetched_on=datetime.now(IST).date().isoformat())
        _ask_failed = None
        return _kept, ""
    finally:
        _ask_lock.release()
