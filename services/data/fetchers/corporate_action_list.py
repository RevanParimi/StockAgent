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
                             second source (FIX-075), and what a new position's
                             price range is checked with (FIX-084). Never raises.
known_actions(a, b)       -> the same for a screen or a hand sale between two
                             syncs: the list on hand when it answers, else NSE
                             asked once (FIX-079). Never raises.
known_rows_of(code, on, since)
                          -> the same for one stock, from its own list: for a
                             fund or a small company (SME), which the list for
                             every equity never holds (FIX-079), and for a hand
                             sale when that list does not answer (FIX-094).
                             Never raises.

FIX-094: NSE's list begins in January 1995, so no question here is about an
earlier day: a year without a row counts as a failed read, and one holding
bought in 1992, or in the year 205 by a slip of the keys, failed every read.
And a stock's own list, asked without dates, stops at its 20 newest rows: TCS's
begins in May 2022 and names no bonus of 2018. Asked with dates it is whole for
a company (20 of 20 against the market's list, 90 rows for TCS) and has no row
of a fund's (27 Dec 2026).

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
from typing import Callable, TypeVar

from core.config import settings

logger = logging.getLogger(__name__)
_T = TypeVar("_T")

IST = timezone(timedelta(hours=5, minutes=30))
_MAX_SPAN_DAYS = 365            # one request covers at most this many days
_SLEEP_BETWEEN_CALLS = 0.5      # same safe margin as nse_announcements.py
_KEPT_FIELDS = ("symbol", "series", "subject", "exDate")
# FIX-075: the holding sync's second source.
_READS = 2                      # how often the whole market is asked for
_WAIT_BETWEEN_READS = 2.0       # seconds
_ALWAYS_ROWS_DAYS = 60          # the market lists rows in any two months: none is no answer
_NAMING_DAYS = _MAX_SPAN_DAYS   # a year, one request: long enough to name most stocks it knows
# FIX-094: NSE lists no row before this day, and some in any two months since (27 Dec 2026).
_LISTED_SINCE = date(1995, 1, 1)
_OWN_LIST_CUT = 20              # a stock's own list, asked without dates, is its newest 20 rows
# FIX-079: what a screen or a hand sale asked, kept by this process.
_ASK_WAIT_S = 10.0              # how long a request waits for the one that is asking NSE
_ASK_AGAIN_S = 60.0             # how long a failed ask stands before NSE is asked again
_ask_lock = threading.Lock()    # one question about the whole market at a time
_own_lock = threading.Lock()    # and one about a stock by itself: the market's can take 41 s
_kept: ActionList | None = None
# NSE's code -> (the day read, its rows, the first ex-date of a list NSE cut, "" for a whole one)
_kept_own: dict[str, tuple[str, list[dict], str]] = {}
_ask_failed: dict[str, tuple[float, str]] = {}        # what was asked -> (when, why it failed)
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


def _read_span(nse, first: date, last: date, code: str = "") -> list[dict]:
    """NSE's rows with an ex-date from `first` to `last`, of the stock `code` alone if given."""
    raw = nse.actions("equities", **({"symbol": code} if code else {}),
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
    """Whether `rows` name a stock with an ex-date in the two months to `day`.
    Read from the end, where the newest request's rows are: since 1995 there
    are 44,000, and a screen asks this at every open."""
    from services.data.fetchers.corporate_events import _parse_nse_date
    since, until = _two_months_to(day).isoformat(), day.isoformat()
    return any(str(r.get("symbol") or "").strip()
               and since <= (_parse_nse_date(str(r.get("exDate") or "")) or "") <= until
               for r in reversed(rows))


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
    The cache is never written here. A `first` from before NSE's list began
    is its first day (FIX-094)."""
    first = max(first, _LISTED_SINCE)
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
    """Drop what this process keeps (tests: one must not answer for another)."""
    global _kept
    _kept = None
    _kept_own.clear()
    _ask_failed.clear()


def _ask_once(what: str, on_hand: Callable[[], _T | None], ask: Callable[[], _T],
              lock: threading.Lock) -> tuple[_T | None, str]:
    """(what is on hand, else NSE's answer, ""), or (None, why). NSE is asked
    once however many requests wait for `lock`, and not again for
    `_ASK_AGAIN_S` after a failure of the same question."""
    found = on_hand()
    if found is not None:
        return found, ""
    if not lock.acquire(timeout=_ASK_WAIT_S):
        return None, f"{what} is still being read"
    try:
        found = on_hand()                      # the request before this one asked
        if found is not None:
            return found, ""
        failed = _ask_failed.get(what)
        if failed is not None and _now() - failed[0] < _ASK_AGAIN_S:
            return None, failed[1]
        try:
            found = ask()
        except Exception as exc:
            why = f"{what} could not be read ({type(exc).__name__})"
            logger.warning("[corporate_action_list] %s for a screen or a hand sale: %s", why, exc)
            _ask_failed[what] = (_now(), why)
            return None, why
        _ask_failed.pop(what, None)
        return found, ""
    finally:
        lock.release()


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


def read_short_of(on: date) -> date | None:
    """The last day the list on hand covers, when it is before `on` and NSE has
    not just failed to give a newer one; None otherwise (FIX-101: a screen that
    does not wait values a stock at a close that list still answers for)."""
    listed = _kept
    if listed is None or min(listed.fetched_on, listed.covers_to) < on.isoformat():
        stored = load_action_list()
        if stored is not None and (listed is None or stored.fetched_on > listed.fetched_on):
            listed = stored
    if listed is None:
        return None
    failed = _ask_failed.get("the whole market's list")
    if failed is not None and _now() - failed[0] < _ASK_AGAIN_S:
        return None
    try:
        read_to = date.fromisoformat(min(listed.fetched_on, listed.covers_to))
    except ValueError:
        return None
    return read_to if read_to < on else None


def known_actions(first: date, on: date, ask: bool = True) -> tuple[ActionList | None, str]:
    """(a list that answers for every equity's ex-dates from `first` to `on`,
    ""), or (None, why). FIX-079: for a screen or a hand sale, which come many
    a minute, where `actions_between` serves the one evening sync.

    The list on hand comes first; the 19:00 job stores the day's, so NSE is
    asked only from an ex-date's open to that evening, once however many
    requests wait, and not for `_ASK_AGAIN_S` after a failure. The stored list
    is never written here.

    A stock with no row in it had no action only if the list would hold one: it
    never holds a fund or a small company (SME), whose own list `known_rows_of`
    reads. A `first` from before NSE's list began is its first day (FIX-094).

    `ask` False (FIX-101): the list on hand or nothing; NSE is not asked."""
    first = max(first, _LISTED_SINCE)
    if not ask:
        found = _on_hand(first, on)
        return found, "" if found is not None else "the whole market's list is not read yet"

    def read() -> ActionList:
        global _kept
        asked_from = min(first, _two_months_to(on))
        if _kept is not None:                  # never less than was known: one list serves all
            asked_from = min(asked_from, date.fromisoformat(_kept.covers_from))
        rows = _read_market(asked_from, on)
        _kept = ActionList(rows=tuple(rows), covers_from=asked_from.isoformat(),
                           covers_to=on.isoformat(),
                           fetched_on=datetime.now(IST).date().isoformat())
        return _kept

    return _ask_once("the whole market's list", lambda: _on_hand(first, on), read, _ask_lock)


def _starts(rows: list[dict]) -> str:
    """The first ex-date of a stock's own list that NSE cut, "" for a whole one."""
    from services.data.fetchers.corporate_events import _parse_nse_date
    if len(rows) < _OWN_LIST_CUT:
        return ""
    return min(filter(None, (_parse_nse_date(str(r.get("exDate") or "")) for r in rows)),
               default=date.max.isoformat())


def _read_whole(code: str, newest: list[dict], on: date) -> list[dict]:
    """Every row NSE lists for the stock `code` up to `on`, asked with dates (one
    listed twice stays twice: a reader counts an action once). Raises when a
    row of `newest`, NSE's answer without dates, is not among them: with dates
    it has none of a fund's."""
    from services.data.fetchers.corporate_events import _parse_nse_date
    from services.data.fetchers.nse_client import close_nse
    nse = _make_nse_client()
    try:
        rows = _read_span(nse, _LISTED_SINCE, on, code)
    finally:
        close_nse(nse)

    def said(listed: list[dict]) -> set[tuple[str, str]]:
        return {(day, str(r.get("subject") or "").strip()) for r in listed
                if (day := _parse_nse_date(str(r.get("exDate") or ""))) and day <= on.isoformat()}
    lacks = len(said(newest) - said(rows))
    if lacks:
        raise ValueError(f"{lacks} of its newest rows are not in the list since {_LISTED_SINCE}")
    return rows


def known_rows_of(code: str, on: date, since: date | None = None,
                  ask: bool = True) -> tuple[list[dict] | None, str]:
    """(NSE's rows for the stock `code` by itself, ""), or (None, why). They hold
    every ex-date after `since` up to `on`. Without `since` the list may be one
    NSE cut, and its reader judges by its first row (`entry_basis`).

    One read on `on` or later answers for the ex-dates up to `on`, as with the
    whole market's list. It waits only for another stock's, never for that one.

    Example: 100 TCS bought in January 2018. Its 20 newest rows begin in May
    2022, so NSE is asked again with dates, and the 1:1 bonus of 31 May 2018 is
    there."""
    def reaches(starts: str) -> bool:
        return not starts or since is None or starts <= since.isoformat()

    def on_hand() -> list[dict] | None:
        read_on, rows, starts = _kept_own.get(code, ("", [], ""))
        return rows if read_on >= on.isoformat() and reaches(starts) else None

    if not ask:                                # FIX-101: what is on hand, or nothing
        found = on_hand()
        return found, "" if found is not None else f"NSE's own list for {code} is not read yet"

    def read() -> list[dict]:
        from services.data.fetchers.corporate_events import read_corp_actions
        today = datetime.now(IST).date()
        rows = [r for r in read_corp_actions(code) if isinstance(r, dict)]
        starts = _starts(rows)
        _kept_own[code] = (today.isoformat(), rows, starts)
        if not reaches(starts):                # kept all the same: it answers for a later purchase
            rows = _read_whole(code, rows, today)
            _kept_own[code] = (today.isoformat(), rows, "")
        return rows

    return _ask_once(f"NSE's own list for {code}", on_hand, read, _own_lock)
