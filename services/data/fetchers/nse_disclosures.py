"""
NSE's public disclosure endpoints, as raw rows, for the company-event feed
(core/events/disclosures.py) and the discovery screen (core/discovery).

| Data | Endpoint (www.nseindia.com/api/) | One row per |
|---|---|---|
| Insider trades (SEBI PIT, Reg 7(2), 7(3)) | `corporates-pit-gg` | filing: `appId`, `broadcastDateTime`, `xmlFileName` (the XBRL that holds the trades) |
| Substantial acquisitions (SAST Reg 29) | `corporate-sast-reg29` | filing: acquirer, % acquired or sold, % after, `timestamp` |
| Promoter encumbrance events (SAST Reg 31) | `corporate-pledgedata-sast3132` | event: creation, release or invocation, shares, %, `broadcastdate` |
| Promoter pledge, latest quarter | `corporate-pledgedata` | company: promoter shares pledged as % of the promoter holding (`percPromoterShares`) |
| Shareholding pattern | `corporate-share-holdings-master` | quarter: promoter % (`pr_and_prgrp`), `broadcastDate`, `xbrl` (the full pattern) |
| Results to the Dec 2024 quarter | `corporates-financial-results` | document and period: `fromDate`, `toDate`, `consolidated`, `exchdisstime`, `xbrl` |
| Results from the Mar 2025 quarter | `integrated-filing-results` | document: `qe_Date`, `consolidated`, `creation_Date`, `xbrl` |

Field names were recorded from NSE's live responses on 23 Oct 2026. NSE's
older insider endpoint, `corporates-pit`, has had no rows since late April
2026 and is not used.

Every call goes through the client's `_req`, so NSE's process-wide throttle
applies (as in ipo_bids.py). The caller owns the client
(services/data/fetchers/nse_client.py). Dates go out as DD-MM-YYYY. A
document is fetched only from NSE's archive hosts, whatever URL a row carries:
nsearchives.nseindia.com, and nsearchives.nseindia.in, where NSE's lists have
put every document since November 2026 (its certificate names the exchange;
FIX-036). Nothing here raises: each function returns its rows (or text) and an
error string, None when the call worked. A document's error starts with its
kind (`document_error_kind`) and names the document's file and host, nothing
else of the address.
"""
from __future__ import annotations

import logging
import time
from datetime import date
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)

_BASE = "https://www.nseindia.com/api"
# Only these: each ends at the host, so no other host passes as a prefix.
_ARCHIVES = ("https://nsearchives.nseindia.com/", "https://nsearchives.nseindia.in/")
_SLEEP_BETWEEN_CALLS = 0.5          # as nse_announcements.py
_MAX_DOCUMENT_BYTES = 5_000_000     # a shareholding pattern is ~0.6 MB

INSIDER, SAST, PLEDGE, SHAREHOLDING = "insider", "sast", "pledge", "shareholding"

# What a document's error starts with, then ": " (FIX-036).
REFUSED, TOO_LARGE, REQUEST_FAILED = "refused", "too large", "request failed"
_DOCUMENT_ERROR_KINDS = (REFUSED, TOO_LARGE, REQUEST_FAILED)


def _day(d: date) -> str:
    return d.strftime("%d-%m-%Y")


def _rows(raw) -> tuple[list[dict], str | None]:
    """NSE answers a list, or {"data": [...]}; anything else is an error."""
    items = raw.get("data") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return [], f"unexpected response: {type(raw).__name__}"
    return [i for i in items if isinstance(i, dict)], None


def _get(nse, endpoint: str, params: dict) -> tuple[list[dict], str | None]:
    try:
        resp = nse._req(f"{_BASE}/{endpoint}", params=params)
        return _rows(resp.json())
    except Exception as exc:
        logger.warning("[nse_disclosures] %s %s failed: %s", endpoint,
                       params.get("symbol", "market"), exc)
        return [], f"{endpoint}: {exc}"[:200]


def insider_filings(nse, symbol: str | None, since: date, until: date) -> tuple[list[dict], str | None]:
    """Insider-trade filings disseminated from `since` to `until`; every
    company's when `symbol` is None."""
    params = {"index": "equities", "from_date": _day(since), "to_date": _day(until)}
    if symbol:
        params["symbol"] = symbol
    return _get(nse, "corporates-pit-gg", params)


def sast_filings(nse, symbol: str, since: date, until: date) -> tuple[list[dict], str | None]:
    return _get(nse, "corporate-sast-reg29", {"index": "equities", "symbol": symbol,
                                              "from_date": _day(since), "to_date": _day(until)})


def pledge_events(nse, symbol: str, since: date, until: date) -> tuple[list[dict], str | None]:
    return _get(nse, "corporate-pledgedata-sast3132", {"index": "equities", "symbol": symbol,
                                                       "from_date": _day(since),
                                                       "to_date": _day(until)})


def shareholding_quarters(nse, symbol: str) -> tuple[list[dict], str | None]:
    """Every quarter's pattern NSE holds for `symbol`, latest first (about
    20 KB; NSE takes no date range here)."""
    return _get(nse, "corporate-share-holdings-master", {"index": "equities", "symbol": symbol})


def pledge_snapshot(nse, symbol: str) -> tuple[list[dict], str | None]:
    """The latest quarter's promoter pledge row for `symbol`. Rows carry the
    company name (`comName`), not the symbol."""
    return _get(nse, "corporate-pledgedata", {"index": "equities", "symbol": symbol})


def results_filings(nse, symbol: str, period: str) -> tuple[list[dict], str | None]:
    """Every results filing NSE lists for `symbol` up to the December 2024
    quarter; `period` is "Quarterly" or "Annual" (services/data/financials)."""
    return _get(nse, "corporates-financial-results",
                {"index": "equities", "symbol": symbol, "period": period})


def integrated_results(nse, symbol: str) -> tuple[list[dict], str | None]:
    """The same from the March 2025 quarter on: one page holds 100, and a
    company files about 8 a year."""
    return _get(nse, "integrated-filing-results",
                {"index": "equities", "symbol": symbol, "type": "Integrated Filing- Financials",
                 "page": 1, "size": 100})


def document_error_kind(error) -> str:
    """The kind a `fetch_document` error starts with: refused, too large or
    request failed; "other" for any other text."""
    kind = str(error or "").split(": ", 1)[0]
    return kind if kind in _DOCUMENT_ERROR_KINDS else "other"


def _where(url: str) -> str:
    """The document's file and host, e.g. "IT_1_WebXMLFile.xml on
    https://nsearchives.nseindia.in": no user, port, folder or query."""
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        return "an unreadable address"
    file = parts.path.rsplit("/", 1)[-1] or "no file"
    return f"{file[:80]} on {parts.scheme[:10]}://{host[:80]}"


def fetch_document(nse, url, max_bytes: int = _MAX_DOCUMENT_BYTES) -> tuple[str | None, str | None]:
    """An XBRL document from NSE's archive, as text. Any other host is refused,
    and so is a document over `max_bytes`."""
    if not isinstance(url, str):
        return None, f"{REFUSED}: no document address ({type(url).__name__})"
    if not url.startswith(_ARCHIVES):
        return None, f"{REFUSED}: {_where(url)} is not NSE's archive"[:200]
    try:
        resp = nse._req(url)
        body = resp.content
        if len(body) > max_bytes:
            return None, f"{TOO_LARGE}: {_where(url)}, {len(body)} bytes"[:200]
        return body.decode("utf-8", errors="replace"), None
    except Exception as exc:
        detail = str(exc).replace(url, "").strip()
        error = (f"{REQUEST_FAILED}: {_where(url)}: {type(exc).__name__}"
                 + (f": {detail}" if detail else ""))[:200]
        logger.warning("[nse_disclosures] %s", error)
        return None, error


def fetch_company_disclosures(nse, symbol: str, since: date, until: date,
                              sources: tuple[str, ...]) -> dict:
    """One company's disclosure rows for the event feed.

    Returns {source: rows} for each of `sources` (insider, sast, pledge,
    shareholding) and "errors": {source: message}. A failed endpoint leaves
    its rows empty and names itself; the others are kept."""
    out: dict = {"errors": {}}
    calls = {
        INSIDER: lambda: insider_filings(nse, symbol, since, until),
        SAST: lambda: sast_filings(nse, symbol, since, until),
        PLEDGE: lambda: pledge_events(nse, symbol, since, until),
        SHAREHOLDING: lambda: shareholding_quarters(nse, symbol),
    }
    for source in sources:
        rows, error = calls[source]()
        out[source] = rows
        if error:
            out["errors"][source] = error
        time.sleep(_SLEEP_BETWEEN_CALLS)
    return out


def pledge_snapshots(symbols: list[str]) -> dict[str, list[dict] | None]:
    """Each symbol's promoter pledge rows, with one client; None for a symbol
    whose call failed. {} when no client could be made."""
    from services.data.fetchers.nse_client import close_nse, make_nse

    try:
        nse = make_nse()
    except Exception as exc:
        logger.warning("[nse_disclosures] NSE client unavailable, pledge unchecked: %s", exc)
        return {}
    out: dict[str, list[dict] | None] = {}
    try:
        for symbol in symbols:
            rows, error = pledge_snapshot(nse, symbol)
            out[symbol] = None if error else rows
            time.sleep(_SLEEP_BETWEEN_CALLS)
    finally:
        close_nse(nse)
    return out
