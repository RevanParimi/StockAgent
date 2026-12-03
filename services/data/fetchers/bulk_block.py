"""
Compass Phase B — NSE bulk/block deals over a trailing window (spec §6.1:
"repeated same-side bulk/block deals" = institutional accumulation).

FIX-039: NSE's JSON answer for this report stops at 70 rows, oldest first
(measured 3 Dec 2026: one day of bulk deals answered 70 of its 115 rows, four
weeks of bulk deals 70 rows of the first day). The fetch reads the report's
CSV download instead, which answered all 2,134 bulk rows of a four-week window,
and calls a kind whole only when it can show it: it asks again for the days up
to the first day present and from the last day present, and an answer cut at
either end, by a row limit of any size, shows there as more rows. A kind not
shown whole keeps the deals of the days it does show whole and says which
those are; the screen and the IPO tracker read it through `usable_bulk_block`,
which records it and leaves the signal out when less than three quarters of
the window is covered. A cache written before FIX-039 has no such record and is
never read as whole.

Degraded mode (spec §8): on fetch failure the previous cache is kept and
flagged degraded; the screen uses it while it covers enough, and says so.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import pathlib
import tempfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone

logger = logging.getLogger(__name__)

_DEFAULT_CACHE = "data/market_cache/bulk_block.json"

# NSE bulk/block rows use several key spellings across report vintages; the
# last of each is the CSV download's column (its headers end in a space).
_SYMBOL_KEYS = ("BD_SYMBOL", "symbol", "SYMBOL", "Symbol")
_SIDE_KEYS = ("BD_BUY_SELL", "buySell", "BUY_SELL", "Buy / Sell")
_QTY_KEYS = ("BD_QTY_TRD", "qty", "QTY_TRADED", "noOfShareTraded", "Quantity Traded")
_DATE_KEYS = ("BD_DT_DATE", "date", "DEAL_DATE", "mDate", "Date")

_NSE_DATE_FMTS = ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d")

_REPORT_PATH = "/historicalOR/bulk-block-short-deals"
_CSV_COLUMNS = frozenset({"Date", "Symbol", "Buy / Sell", "Quantity Traded"})
_KINDS = (("bulk_deals", "bulk"), ("block_deals", "block"))

# FIX-039: the share of the window's days a kind must show whole for the
# bulk_block signal to be read; below it the signal is dark that week.
MIN_COVERED_SHARE = 0.75


def _make_nse_client():
    from nse import NSE
    return NSE(download_folder=pathlib.Path(tempfile.mkdtemp()))


def _first(item: dict, keys: tuple[str, ...]) -> str:
    for k in keys:
        v = item.get(k)
        if v is not None and str(v).strip():
            return str(v).strip()
    return ""


def _parse_date(raw: str) -> str:
    for fmt in _NSE_DATE_FMTS:
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def _normalise(rows: list[dict], kind: str) -> list[dict]:
    out: list[dict] = []
    for item in rows or []:
        if not isinstance(item, dict):
            continue
        symbol = _first(item, _SYMBOL_KEYS).upper()
        side = _first(item, _SIDE_KEYS).upper()
        qty_raw = _first(item, _QTY_KEYS).replace(",", "")
        deal_date = _parse_date(_first(item, _DATE_KEYS))
        try:
            qty = float(qty_raw)
        except ValueError:
            continue
        if not symbol or side not in ("BUY", "SELL"):
            continue
        out.append({"symbol": symbol, "side": side, "qty": qty,
                    "kind": kind, "date": deal_date})
    return out


def _ask(nse, option_type: str, start: date, end: date) -> list[dict]:
    """NSE's deal report for `start`..`end` (both included) as its CSV
    download's rows. Raises on an answer that is not that CSV; a header
    without rows is an empty answer."""
    resp = nse._req(f"{nse.base_url}{_REPORT_PATH}",
                    params={"optionType": option_type,
                            "from": start.strftime("%d-%m-%Y"),
                            "to": end.strftime("%d-%m-%Y"), "csv": "true"})
    reader = csv.DictReader(io.StringIO(resp.content.decode("utf-8-sig")))
    columns = {(name or "").strip() for name in (reader.fieldnames or ())}
    if not _CSV_COLUMNS <= columns:
        raise ValueError(f"{option_type}: not the deal report's CSV")
    return [{(k or "").strip(): (v or "").strip()
             for k, v in row.items() if isinstance(k, str) and isinstance(v, str)}
            for row in reader]


def _days(rows: list[dict]) -> Counter:
    """Rows per deal date (ISO); a row whose date cannot be read counts under ""."""
    return Counter(_parse_date(_first(r, _DATE_KEYS)) for r in rows)


def _iso(d: date) -> str:
    return d.isoformat()


def _fetch_kind(nse, option_type: str, kind: str, start: date, end: date) -> tuple[list[dict], dict]:
    """One kind's deals for the window and what they cover.

    An answer cut by a row limit keeps one end of the true list: oldest first,
    as the JSON answer does, or newest first. Asked again from its last day to
    the window's end, an answer cut oldest first shows more rows on that day or
    rows after it; asked again from the window's start to its first day, one
    cut newest first shows more rows on that day or rows before it. That shows
    the answer whole only when it holds rows of more than one day: an answer of
    a single day may be exactly the limit, and asked again it is cut the same
    way. So a single day's answer is never called whole when the window is
    longer than that day."""
    rows = _ask(nse, option_type, start, end)
    requests = 1
    counts = _days(rows)
    covered: tuple[date, date] | None = None
    why = ""
    if not rows:
        covered = (start, end)                   # an empty answer is not cut
    elif "" in counts:
        why = f"{counts['']} rows without a readable date"
    else:
        first = date.fromisoformat(min(counts))
        last = date.fromisoformat(max(counts))
        head = _days(_ask(nse, option_type, start, first))
        tail = _days(_ask(nse, option_type, last, end))
        requests += 2
        head_ok = dict(head) == {_iso(first): counts[_iso(first)]}
        tail_ok = dict(tail) == {_iso(last): counts[_iso(last)]}
        if head_ok and tail_ok:
            if first < last or (start, end) == (first, last):
                covered = (start, end)
            else:
                why = (f"one day's answer ({counts[_iso(first)]} rows on {_iso(first)}) "
                       "cannot be shown whole")
        elif head_ok:
            # Cut oldest first: every day before the last one present is whole.
            covered = (start, last - timedelta(days=1))
            why = (f"answer cut at {_iso(last)}: asked again from that day, "
                   f"{sum(tail.values())} rows against {counts[_iso(last)]}")
        elif tail_ok:
            # Cut newest first: every day after the first one present is whole.
            covered = (first + timedelta(days=1), end)
            why = (f"answer cut at {_iso(first)}: asked again up to that day, "
                   f"{sum(head.values())} rows against {counts[_iso(first)]}")
        else:
            why = "the answer differs when asked again at both ends"
    if covered is not None and covered[0] > covered[1]:
        covered = None
    parsed = _normalise(rows, kind)
    deals: list[dict] = []
    record = {"rows": len(rows), "requests": requests, "whole": covered == (start, end),
              "covered_from": None, "covered_to": None, "why": why,
              "unparsed": len(rows) - len(parsed)}
    if covered is not None:
        lo, hi = _iso(covered[0]), _iso(covered[1])
        deals = [d for d in parsed if lo <= d["date"] <= hi]
        record.update(covered_from=lo, covered_to=hi)
    record["kept"] = len(deals)
    return deals, record


def load_bulk_block(cache_path: str | None = None) -> dict:
    path = pathlib.Path(cache_path or _DEFAULT_CACHE)
    if not path.exists():
        return {"fetched_at": "", "degraded": True, "deals": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("[bulk_block] cache unreadable %s: %s", path, exc)
        return {"fetched_at": "", "degraded": True, "deals": []}


def refresh_bulk_block(weeks: int = 4, cache_path: str | None = None) -> dict:
    """Fetch the trailing `weeks` of bulk + block deals to today, both ends
    included: at most six requests to NSE. Never raises."""
    path = pathlib.Path(cache_path or _DEFAULT_CACHE)
    previous = load_bulk_block(cache_path=str(path))

    end = datetime.now().date()
    start = end - timedelta(weeks=weeks)
    try:
        nse = _make_nse_client()
        try:
            deals: list[dict] = []
            kinds: dict[str, dict] = {}
            for option_type, kind in _KINDS:
                kind_deals, kinds[kind] = _fetch_kind(nse, option_type, kind, start, end)
                deals += kind_deals
        finally:
            from services.data.fetchers.nse_client import close_nse
            close_nse(nse)  # exit() + rmtree(download_folder) — AUD-017
        complete = all(k["whole"] for k in kinds.values())
        result = {
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "degraded": not complete,
            "complete": complete,
            "window": {"from": _iso(start), "to": _iso(end)},
            "kinds": kinds,
            "deals": deals,
        }
        for kind, rec in kinds.items():
            if rec["whole"]:
                logger.info("[bulk_block] %s deals whole for %s..%s: %d rows in %d asks",
                            kind, _iso(start), _iso(end), rec["rows"], rec["requests"])
            else:
                logger.warning("[bulk_block] %s deals not shown whole for %s..%s: %s",
                               kind, _iso(start), _iso(end), rec["why"])
    except Exception as exc:
        logger.warning("[bulk_block] fetch failed — keeping stale cache: %s", exc)
        result = dict(previous, degraded=True,
                      refresh_failed_at=datetime.now(timezone.utc).isoformat(),
                      refresh_error=str(exc)[:200])
        result.setdefault("deals", [])

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, indent=2), encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:
        logger.error("[bulk_block] cache write failed %s: %s", path, exc)
    return result


def _window_days(lo: str | None, hi: str | None) -> int:
    try:
        return max(0, (date.fromisoformat(str(hi)) - date.fromisoformat(str(lo))).days + 1)
    except ValueError:
        return 0


def usable_bulk_block(cache: dict | None) -> tuple[dict | None, list[str]]:
    """(the cache, its checks) when the bulk_block signal may read it, else
    (None, why not). A cache that does not say what it covers (no deal cache,
    or one written before FIX-039) is never read; a kind not shown whole is
    read while it covers at least MIN_COVERED_SHARE of the window's days, and
    named either way."""
    if not cache or (cache.get("degraded") and not cache.get("deals")
                     and not cache.get("kinds")):
        return None, ["bulk_block: no deal cache"]
    window = cache.get("window") or {}
    kinds = cache.get("kinds")
    span = _window_days(window.get("from"), window.get("to"))
    if not isinstance(kinds, dict) or span == 0 or not all(
            isinstance(kinds.get(kind), dict) for _, kind in _KINDS):
        return None, ["bulk_block: the deal cache does not say what it covers "
                      "(written before FIX-039)"]
    checks: list[str] = []
    dark = False
    for _, kind in _KINDS:
        rec = kinds[kind]
        if rec.get("whole") is not True:
            covered = _window_days(rec.get("covered_from"), rec.get("covered_to"))
            if covered < MIN_COVERED_SHARE * span:
                dark = True
            what = (f"{rec.get('covered_from')} to {rec.get('covered_to')}"
                    if covered else "no day")
            checks.append(f"bulk_block: {kind} deals cover {what} of {window.get('from')} "
                          f"to {window.get('to')} ({rec.get('why') or 'not shown whole'})"[:200])
        if rec.get("unparsed"):
            checks.append(f"bulk_block: {rec['unparsed']} {kind} rows unreadable")
    if cache.get("refresh_error"):
        checks.append(f"bulk_block: refresh failed, deals of {window.get('from')} to "
                      f"{window.get('to')} kept"[:200])
    return (None if dark else cache), checks


def net_accumulation(cache: dict) -> dict[str, float]:
    """Per-symbol net BUY quantity over the cached window, floored at 0.
    (Spec §6.1 wants same-side ACCUMULATION — net sellers are simply 0.)"""
    net: dict[str, float] = {}
    for d in cache.get("deals", []):
        sign = 1.0 if d.get("side") == "BUY" else -1.0
        net[d["symbol"]] = net.get(d["symbol"], 0.0) + sign * float(d.get("qty", 0.0))
    return {s: max(0.0, q) for s, q in net.items()}
