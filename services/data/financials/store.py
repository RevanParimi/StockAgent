"""
services/data/financials/store.py
=================================
PR-021: every reported figure this product has read, and what was known of a
company on a given day.

One file per company, `data/financials/<NSE CODE>.json` (market facts, no user):

    {"v": 1, "symbol",
     "rows": [...],            rows as services/data/financials/filings.py makes them
     "listed": {document: {url, basis, published_at, periods}},   NSE's lists, as last read
     "lists": {"to_2024": day read, "since_2025": day read},
     "documents": {document: {read_at, rows, why}},               read once, never again
     "failed": {document: times},                                 asked, not had: tried again
     "yahoo_asked": time}

**Rows are only added.** A corrected filing is a new row beside the old one, so
a read "as known" on a day before the correction gives the old figure. Every
NSE document gives its rows even when an earlier one gave the same figures:
documents are read newest first and some a day late, so only the full set gives
the same answer whatever the order.

`as_known_on(rows, moment)` is the only reader. It sees rows published at or
before the moment (a day means its end, IST) and gives, per period, each figure
from the newest of them that has it: a later filing that leaves a line out does
not take it back. One basis per answer: consolidated while the company files
it, else standalone. A Yahoo row counts only for a period NSE's rows do not
give, and only from the moment this product first read it, since Yahoo does not
say when it published. Nothing is imputed: a figure no row has is named in
`missing` with the reason.
"""
from __future__ import annotations

import json
import logging
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import date, datetime, time, timedelta
from pathlib import Path

from filelock import FileLock

from core.config import settings
from core.events.sources import IST
from core.events.store import valid_symbol
from core.utils.atomic_io import atomic_write_text
from services.data.financials.filings import CONSOLIDATED, FIELDS, QUARTER, STANDALONE, YEAR

logger = logging.getLogger(__name__)

NSE, YAHOO = "nse", "yahoo"
FILE_VERSION = 1
MANY_QUARTERS, MANY_YEARS = 12, 5       # the card's two coverage counts
# Two quarters and a little: a company that stops filing consolidated results
# is read as standalone after that.
_BASIS_DAYS = 200


def instant(moment: date | datetime) -> datetime:
    """A day is its last moment in India; a time must say its zone."""
    if not isinstance(moment, datetime):
        return datetime.combine(moment, time.max, tzinfo=IST)
    if moment.tzinfo is None:
        raise ValueError("a time without a zone does not say what was known")
    return moment


def _stamp(row: dict) -> datetime:
    return datetime.fromisoformat(row["published_at"])


# ---------------------------------------------------------------------------
# What was known
# ---------------------------------------------------------------------------

def chosen_basis(filed: Iterable[tuple[str, str]]) -> str | None:
    """The one basis to read, from (basis, period end) pairs: consolidated when
    the newest consolidated period is within 200 days of the newest of all."""
    newest: dict[str, str] = {}
    for basis, end in filed:
        newest[basis] = max(end, newest.get(basis, ""))
    if not newest:
        return None
    if CONSOLIDATED in newest:
        gap = date.fromisoformat(max(newest.values())) - date.fromisoformat(newest[CONSOLIDATED])
        if gap <= timedelta(days=_BASIS_DAYS):
            return CONSOLIDATED
    return STANDALONE


def _merge(rows: list[dict]) -> dict:
    """One period from its rows, oldest first."""
    newest = rows[-1]
    figures, dated, restated, missing = {}, {}, {}, {}
    for name in FIELDS:
        having = [row for row in rows if name in row["figures"]]
        if not having:
            missing[name] = newest["missing"].get(name, "not in the filing")
            continue
        figures[name], dated[name] = having[-1]["figures"][name], having[-1]["published_at"]
        # The day the figure became what it is, when it was another before.
        for earlier, later in zip(having, having[1:]):
            if earlier["figures"][name] != later["figures"][name]:
                restated[name] = {"was": earlier["figures"][name], "since": later["published_at"]}
    return {"kind": newest["kind"], "start": newest["start"], "end": newest["end"],
            "source": newest["source"], "format": newest["format"],
            "published_at": rows[0]["published_at"], "figures": figures, "dated": dated,
            "restated": restated, "missing": missing}


def as_known_on(rows: Iterable[dict], moment: date | datetime) -> dict:
    """{"basis", "quarters": [period], "years": [period]}, newest first, from
    the rows published at or before `moment` and no other. A period has
    `figures`, the time each was published (`dated`), what was `restated`, what
    is `missing` and why, and `published_at`, when it was first known."""
    limit = instant(moment)
    known = sorted((row for row in rows if _stamp(row) <= limit),
                   key=lambda row: (_stamp(row), row.get("document") or ""))
    basis = chosen_basis((row["basis"], row["end"]) for row in known if row["source"] == NSE)
    periods: dict[tuple[str, str], list[dict]] = {}
    for row in known:
        if row["source"] == NSE and row["basis"] == basis:
            periods.setdefault((row["kind"], row["end"]), []).append(row)
    filed = set(periods)
    for row in known:
        if row["source"] == YAHOO and (row["kind"], row["end"]) not in filed:
            periods.setdefault((row["kind"], row["end"]), []).append(row)
    merged = [_merge(periods[key]) for key in sorted(periods, key=lambda key: key[1], reverse=True)]
    return {"basis": basis, "quarters": [p for p in merged if p["kind"] == QUARTER],
            "years": [p for p in merged if p["kind"] == YEAR]}


def coverage(companies: dict[str, Iterable[dict]], moment: date | datetime) -> dict:
    """How much the store holds, from {symbol: rows}: the companies with any
    period, with 12 or more quarters and 5 or more years (`_nse`: from NSE's
    filings alone), and how many have no figure at all for each field."""
    out: Counter = Counter()
    without: Counter = Counter()
    empty = []
    for symbol, rows in companies.items():
        rows = list(rows)
        answer = as_known_on(rows, moment)
        if not answer["quarters"] and not answer["years"]:
            empty.append(symbol)
            continue
        for suffix, source in (("", (NSE, YAHOO)), ("_nse", (NSE,))):
            quarters, years = ([p for p in answer[k] if p["source"] in source]
                               for k in ("quarters", "years"))
            out[f"many_quarters{suffix}"] += len(quarters) >= MANY_QUARTERS
            out[f"many_years{suffix}"] += len(years) >= MANY_YEARS
        held = {name for p in (*answer["quarters"], *answer["years"]) for name in p["figures"]}
        without.update(name for name in FIELDS if name not in held)
    return {"companies": len(companies), "with_figures": len(companies) - len(empty),
            "without_figures": sorted(empty), "never_given": {n: without[n] for n in FIELDS},
            **{k: out[k] for k in ("many_quarters", "many_years", "many_quarters_nse",
                                   "many_years_nse")}}


# ---------------------------------------------------------------------------
# The files
# ---------------------------------------------------------------------------

class FinancialStore:
    """Reads are free; a write is one read, change and write under one lock
    (the server has two processes)."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        self._dir = Path(base_dir or settings.REPORTED_FINANCIALS_DATA_DIR)

    def path(self, symbol: str) -> Path:
        if not valid_symbol(symbol):
            raise ValueError(f"not a stock symbol: {symbol!r}")
        return self._dir / f"{symbol}.json"

    def symbols(self) -> list[str]:
        return sorted(p.stem for p in self._dir.glob("*.json") if valid_symbol(p.stem))

    def load(self, symbol: str) -> dict:
        """The company's file, or an empty one. Raises on a file that cannot be
        read, so nothing is ever written over it."""
        path = self.path(symbol)
        company = {"v": FILE_VERSION, "symbol": symbol, "rows": [], "listed": {}, "lists": {},
                   "documents": {}, "failed": {}, "yahoo_asked": None}
        if path.exists():
            company.update(json.loads(path.read_text(encoding="utf-8")))
        return company

    def update(self, symbol: str, change: Callable[[dict], None]) -> dict:
        """Apply `change` to the company's file as it is now, and return it."""
        path = self.path(symbol)
        self._dir.mkdir(parents=True, exist_ok=True)
        with FileLock(str(self._dir / ".lock"), timeout=60):
            company = self.load(symbol)
            change(company)
            atomic_write_text(path, json.dumps(company, ensure_ascii=False, separators=(",", ":")))
        return company


def add_document(company: dict, document: str, rows: Iterable[dict], read_at: datetime,
                 why: str | None = None) -> None:
    """Keep a document's rows, once: a second reading of it changes nothing."""
    company["failed"].pop(document, None)
    if document in company["documents"]:
        return
    rows = list(rows)
    company["rows"].extend(rows)
    company["documents"][document] = {"read_at": read_at.isoformat(timespec="seconds"),
                                      "rows": len(rows), **({"why": why} if why else {})}


def count_failure(company: dict, document: str) -> None:
    """A document asked for and not had; `failed` puts it last next time."""
    if document not in company["documents"]:
        company["failed"][document] = company["failed"].get(document, 0) + 1


def add_yahoo(company: dict, rows: Iterable[dict], read_at: datetime) -> int:
    """Keep the Yahoo rows whose figures are not those the last reading gave,
    each known from `read_at`. Yahoo is asked again and again, in time order."""
    added, stamp = 0, read_at.isoformat()
    for row in rows:
        last = next((r for r in reversed(company["rows"]) if r["source"] == YAHOO
                     and (r["kind"], r["end"]) == (row["kind"], row["end"])), None)
        if last is None or last["figures"] != row["figures"]:
            company["rows"].append({**row, "source": YAHOO, "published_at": stamp})
            added += 1
    company["yahoo_asked"] = stamp
    return added
