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
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from core.config import settings

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
_MAX_SPAN_DAYS = 365            # one request covers at most this many days
_SLEEP_BETWEEN_CALLS = 0.5      # same safe margin as nse_announcements.py
_KEPT_FIELDS = ("symbol", "series", "subject", "exDate")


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
