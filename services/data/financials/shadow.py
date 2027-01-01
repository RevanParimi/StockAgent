"""
services/data/financials/shadow.py
==================================
PR-021: after an analysis returns, bring the company's reported figures up to
date and record the block they would have given it. Nothing reads it.

`submit_shadow` returns at once; one daemon thread does the work, as the search
shadow does (services/data/fetchers/search_shadow.py), so it can neither stop
nor slow an analysis, and it never raises. One run:

1. **Lists**, under the code NSE lists the company by today (ZOMATO's filings
   are ETERNAL's), which also names its file. The list to 2024 is asked until it
   has given quarters and years, then never again; while it gives none, once in
   7 days. The one since 2025 at most once a day.
2. **Documents** of the basis the company is read on, not read yet, newest
   period first and those that failed before last, at most
   `reported_financials.max_documents_per_run`, half a second apart. Three
   failures in a row end the reading: NSE is away. What is left waits for the
   company's next analysis.
3. **Yahoo**, at most once in 7 days, and only when NSE's own filings give under
   12 quarters or under 5 years.
4. **The row**, appended to `data/logs/reported_financials.jsonl`: the block as
   known at the analysis's own moment, beside the fundamentals text that
   analysis did read. A figure Yahoo gave for the first time in this very run was not known at
   that moment, so it is first seen in the next row.

    {"v": 1, "time", "run_id", "ticker", "nse", "sector", "status", "reason",
     "seconds", "fill": {asked, read, failed, left, yahoo, errors},
     "basis", "quarters", "years", "newest_quarter", "block",
     "today": {"status", "text"}}

Switch: `reported_financials.enabled`; off is the rollback.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from filelock import FileLock

from core.config import settings
from core.events.sources import IST
from core.events.store import valid_symbol
from services.data.fetchers import nse_disclosures as nse_lists
from services.data.fetchers.nse_client import nse_session
from services.data.fetchers.search_shadow import _Worker
from services.data.financials import store as st
from services.data.financials import yahoo
from services.data.financials.block import render
from services.data.financials.filings import (
    BANK, GENERAL, LIFE, NBFC, QUARTER, UNKNOWN_FORMAT, YEAR, Listing, length, listings, parse_filing,
)
from services.data.stores.log_store import because, calls_about

logger = logging.getLogger(__name__)

# data/logs is on the Railway volume, as for search_shadow.jsonl.
SHADOW_LOG = Path(os.getenv("LOGS_DIR", "data/logs")) / "reported_financials.jsonl"
ROW_VERSION = 1
MAX_DOCUMENT_BYTES = 12_000_000     # KOTAKBANK's and ADANIPORTS's are 7 to 10 MB
PAUSE_S = 0.5                       # as nse_disclosures.py: a dive's own requests go between
FAILURES_IN_A_ROW = 3
YAHOO_EVERY = timedelta(days=7)
EMPTY_PAST_EVERY = timedelta(days=7)
QUEUE_MAX = 200
_LENDERS = {BANK, NBFC, LIFE, GENERAL}


# ---------------------------------------------------------------------------
# Filling the store
# ---------------------------------------------------------------------------

def _past_is_due(company: dict, today: str) -> bool:
    """Whether to ask for the list to 2024. An answer without quarters or
    without years may be a company listed since, or NSE failing to say."""
    asked = company["lists"].get("to_2024")
    if asked is None:
        return True
    # Only this list gives a period's first day.
    given = {length(*p) for item in company["listed"].values() for p in item["periods"] if p[0]}
    return (not {QUARTER, YEAR} <= given
            and date.fromisoformat(today) - date.fromisoformat(asked) >= EMPTY_PAST_EVERY)


def _due_lists(company: dict, today: str) -> dict[str, list[Callable]]:
    """{list: its requests} for the lists to ask today; each takes the client."""
    symbol, asked, due = company["symbol"], company["lists"], {}
    if _past_is_due(company, today):
        due["to_2024"] = [lambda nse: nse_lists.results_filings(nse, symbol, "Quarterly"),
                          lambda nse: nse_lists.results_filings(nse, symbol, "Annual")]
    if asked.get("since_2025") != today:
        due["since_2025"] = [lambda nse: nse_lists.integrated_results(nse, symbol)]
    return due


def _read_lists(nse, store: st.FinancialStore, symbol: str, due: dict[str, list[Callable]],
                today: str, errors: list[str]) -> None:
    """Ask NSE for the lists that are due and keep the documents they name."""
    found, answered = [], {}
    for name, calls in due.items():
        rows, failed = [], None
        for call in calls:
            got, error = call(nse)
            rows += got
            failed = failed or error
            time.sleep(PAUSE_S)
        if failed:
            errors.append(failed)       # half a list is no list: asked again next time
            continue
        answered[name] = today
        found += listings(rows, symbol)[0]

    def change(company: dict) -> None:
        company["lists"].update(answered)
        for item in found:
            company["listed"][item.document] = {
                "url": item.url, "basis": item.basis, "published_at": item.published_at,
                "periods": [list(p) for p in item.periods]}
    store.update(symbol, change)


def to_read(company: dict) -> list[Listing]:
    """The documents to ask for, in order: those of the one basis the company
    is read on, not read yet; those that failed before come last."""
    listed = [Listing(document=name, url=item["url"], basis=item["basis"],
                      published_at=item["published_at"],
                      periods=tuple((start, end) for start, end in item["periods"]))
              for name, item in company["listed"].items()]
    basis = st.chosen_basis((item.basis, item.periods[-1][1]) for item in listed)
    due = [item for item in listed if item.basis == basis and item.document not in company["documents"]]
    due.sort(key=lambda item: (item.periods[-1][1], item.published_at), reverse=True)
    due.sort(key=lambda item: company["failed"].get(item.document, 0))
    return due


def _read_document(nse, listing: Listing) -> tuple[tuple[dict, ...], str | None, bool]:
    """(its rows, why it gave none or left a column out, whether to ask again).
    A page that is no filing (NSE's own error page, an empty answer) is asked
    again; one too large, or in a format this does not read, is not."""
    text, error = nse_lists.fetch_document(nse, listing.url, MAX_DOCUMENT_BYTES)
    if error:
        return (), error, nse_lists.document_error_kind(error) == nse_lists.REQUEST_FAILED
    filing = parse_filing(text, listing)
    if filing.refused:
        return (), f"{listing.document}: {filing.refused}", filing.refused != UNKNOWN_FORMAT
    return filing.rows, "; ".join(filing.skipped.values()) or None, False


def _read_documents(nse, store: st.FinancialStore, symbol: str, limit: int,
                    clock: Callable[[], datetime], out: dict) -> None:
    in_a_row = 0
    for listing in to_read(store.load(symbol))[:limit]:
        name = listing.document
        rows, why, again = _read_document(nse, listing)
        out["asked"] += 1
        if again:
            out["failed"] += 1
            out["errors"].append(why)
            store.update(symbol, lambda company: st.count_failure(company, name))
            in_a_row += 1
            if in_a_row == FAILURES_IN_A_ROW:
                return
        else:
            out["read"] += 1
            in_a_row = 0
            store.update(symbol, lambda company: st.add_document(company, name, rows, clock(), why))
        time.sleep(PAUSE_S)


def _wants_yahoo(company: dict, now: datetime) -> bool:
    if len(company["lists"]) < 2:
        return False                    # what NSE has is not known yet
    asked = company["yahoo_asked"]
    if asked and now - datetime.fromisoformat(asked) < YAHOO_EVERY:
        return False
    known = st.as_known_on([r for r in company["rows"] if r["source"] == st.NSE], now)
    return len(known["quarters"]) < st.MANY_QUARTERS or len(known["years"]) < st.MANY_YEARS


def _ask_yahoo(store: st.FinancialStore, symbol: str, clock: Callable[[], datetime], out: dict) -> None:
    company = store.load(symbol)
    if not _wants_yahoo(company, clock()):
        return
    lender = any(r["format"] in _LENDERS for r in company["rows"])
    try:
        rows = yahoo.read(symbol, lender=lender)
    except Exception as exc:
        out["errors"].append(f"yahoo: {type(exc).__name__}: {exc}"[:200])
        logger.warning("[financials] %s: Yahoo's statements not read: %s", symbol, exc)
        return
    read_at = clock()
    store.update(symbol, lambda current: out.update(yahoo=st.add_yahoo(current, rows, read_at)))


def fill(symbol: str, store: st.FinancialStore, *, limit: int,
         clock: Callable[[], datetime] = lambda: datetime.now(IST)) -> dict[str, Any]:
    """Bring `symbol`'s file up to date; what was asked, read, failed and left.
    A source that fails is named in `errors` and the rest goes on."""
    out: dict[str, Any] = {"asked": 0, "read": 0, "failed": 0, "left": 0, "yahoo": None, "errors": []}
    company, today = store.load(symbol), clock().date().isoformat()
    due = _due_lists(company, today)
    try:
        if due or to_read(company):
            with nse_session() as nse:
                _read_lists(nse, store, symbol, due, today, out["errors"])
                _read_documents(nse, store, symbol, limit, clock, out)
    except Exception as exc:
        out["errors"].append(f"nse: {type(exc).__name__}: {exc}"[:200])
        logger.warning("[financials] %s: NSE's filings not read: %s", symbol, exc)
    _ask_yahoo(store, symbol, clock, out)
    out["left"] = len(to_read(store.load(symbol)))
    out["errors"] = out["errors"][:5]
    return out


# ---------------------------------------------------------------------------
# One analysis's row
# ---------------------------------------------------------------------------

def _append_row(row: dict, path: Path | None = None) -> None:
    path = Path(path or SHADOW_LOG)
    path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path) + ".lock", timeout=60), open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def record(*, run_id: str, ticker: str, sector: str, now: datetime, today: dict,
           store: st.FinancialStore | None = None, log_path: Path | None = None) -> dict:
    """Fill the company's file, then append the block as known at `now`."""
    from backend.shared.data.fetchers.symbol_resolver import nse_symbol

    store = store or st.FinancialStore()
    began = time.monotonic()
    code = nse_symbol(ticker, now.date())
    filled = fill(code, store, limit=int(settings.REPORTED_FINANCIALS_MAX_DOCUMENTS))
    answer = st.as_known_on(store.load(code)["rows"], now)
    block = render(code, answer)
    row = {"v": ROW_VERSION, "time": now.isoformat(timespec="seconds"), "run_id": run_id,
           "ticker": ticker, "nse": code, "sector": sector, "status": "ok" if block else "empty",
           "reason": None if block else "no reported figure was known", "seconds": round(time.monotonic() - began, 1),
           "fill": filled, "basis": answer["basis"], "quarters": len(answer["quarters"]),
           "years": len(answer["years"]),
           "newest_quarter": answer["quarters"][0]["end"] if answer["quarters"] else None,
           "block": block, "today": today}
    _append_row(row, log_path)
    return row


def _job(kwargs: dict[str, Any]) -> None:
    try:
        # DATA-4: as in search_shadow._job.
        with calls_about(kwargs.get("ticker"), kwargs.get("run_id")), because(
                "measure:financials_shadow"):
            record(**kwargs)
    except Exception as exc:
        logger.warning("[financials] %s: row not completed: %s", kwargs.get("ticker"), exc)
        try:
            _append_row({"v": ROW_VERSION, "time": kwargs["now"].isoformat(timespec="seconds"),
                         "run_id": kwargs.get("run_id"), "ticker": kwargs.get("ticker"),
                         "sector": kwargs.get("sector"), "status": "failed",
                         "reason": f"{type(exc).__name__}: {exc}"[:200]})
        except Exception as again:
            logger.warning("[financials] failure row not written: %s", again)


_worker: _Worker | None = None
_worker_lock = threading.Lock()


def _get_worker() -> _Worker:
    global _worker
    with _worker_lock:
        if _worker is None:
            _worker = _Worker(QUEUE_MAX, name="reported-financials")
        return _worker


def submit_shadow(*, run_id: str, ticker: str, sector: str, fundamentals_text: str | None,
                  fundamentals_status: str | None = None) -> bool:
    """Queue one analysis's row and return at once. False, and nothing queued,
    when the switch is off or the ticker is not an NSE symbol. Never raises."""
    try:
        if not settings.REPORTED_FINANCIALS_ENABLED or not valid_symbol(ticker):
            return False
        _get_worker().submit(_job, {
            "run_id": run_id, "ticker": ticker, "sector": sector, "now": datetime.now(IST),
            "today": {"status": fundamentals_status, "text": fundamentals_text or ""}})
        return True
    except Exception as exc:
        logger.warning("[financials] %s: not queued: %s", ticker, exc)
        return False
