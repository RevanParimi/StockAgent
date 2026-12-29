"""
services/data/financials/filings.py
===================================
PR-021: a company's results filing at NSE, read as dated rows. Pure functions:
the caller passes NSE's two lists (services/data/fetchers/nse_disclosures.py)
and a document's text.

A row is one period of one company as one filing gave it:

    {"source": "nse", "basis": "consolidated" | "standalone",
     "kind": "quarter" | "year", "start", "end", "published_at", "document",
     "format", "figures": {field: number}, "missing": {field: why}}

**When it became public.** `published_at` is NSE's own time for the
machine-readable filing (IST): `exchdisstime`, else `broadCastDate`, on the
list that ends with the December 2024 quarter; `creation_Date`, else the later
of `broadcast_Date` and `revised_Date`, on the one after it. A document listed
more than once takes the latest of its times. The results' PDF is often out
earlier (in 2018 by weeks), so this date can be late and is never early.

**Figures** are rupees as filed (whatever `LevelOfRounding` says), and only
what the filing's own lines give. A field it does not give is in `missing`
with the reason; nothing is estimated.

| Field | Ind-AS | Bank | NBFC | Insurer |
|---|---|---|---|---|
| sales | revenue from operations | interest earned | revenue from operations | gross premium |
| operating_profit | sales less expenses, with finance costs and depreciation added back | operating profit before provisions | missing | missing |
| net_profit | the period's profit, minorities included | the same | the same | the same |
| cash_from_operations | year rows only | the same | the same | missing |
| receivables | current and non-current trade receivables | missing | trade receivables | missing |
| debt | current and non-current borrowings | borrowings, never deposits | borrowings, debt securities, subordinated debt and deposits | missing |
| other_income | other income | the same | the same | missing |
| share_count | paid-up capital over face value | the same | the same | missing |

The older non-Ind-AS format is read as Ind-AS, without an operating profit: it
does not tell a lender, whose interest is its cost of goods, from the rest.

**What the documents get wrong, and what is done** (84 real ones read, receipt
PR-021): a column's period is read from its own two date facts, never from its
XBRL context, which repeats the quarter's dates for the year to date; a day the
document leaves out (banks to 2022, the older format) comes from NSE's list
row; a period NSE does not list for the document is refused; a column of zeros
is not given; the column's length, not its name, makes it a quarter or a year.
"""
from __future__ import annotations

import io
import logging
import math
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from core.events.disclosures import day, num
from core.events.sources import nse_stamp

logger = logging.getLogger(__name__)

CONSOLIDATED, STANDALONE = "consolidated", "standalone"
QUARTER, YEAR = "quarter", "year"
FIELDS = ("sales", "operating_profit", "net_profit", "cash_from_operations",
          "receivables", "debt", "other_income", "share_count")

INDAS, NONINDAS, BANK, NBFC, LIFE, GENERAL = (
    "INDAS", "NONINDAS", "BANKING", "NBFC_INDAS", "LI", "GI")
_FORMAT = re.compile(r"^(?:INTEGRATED_FILING_)?(NBFC_INDAS|NONINDAS|INDAS|BANKING|LI|GI)_\d")
UNKNOWN_FORMAT = "not a results format this reads"
_STAMPS = ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M")
_DTD = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)", re.I)

# The quarter's column, the year-to-date column, and the balance sheet's.
_QUARTER_COLUMN, _TO_DATE_COLUMN, _SHEET = "OneD", "FourD", "OneI"
_COLUMNS = (_QUARTER_COLUMN, _TO_DATE_COLUMN)
_START, _END = "DateOfStartOfReportingPeriod", "DateOfEndOfReportingPeriod"


# ---------------------------------------------------------------------------
# NSE's lists
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Listing:
    """One document as NSE lists it. `periods` holds (start, end) days; the
    list since March 2025 gives the end alone."""
    document: str                   # the file's name, without the host
    url: str
    basis: str
    published_at: str               # ISO, IST
    periods: tuple[tuple[str | None, str], ...]


def _text(row: dict, key: str) -> str:
    value = row.get(key)
    return str(value).strip() if value is not None else ""


def _published(row: dict):
    """NSE's time for a list row, or None. A revision has no `broadcast_Date`,
    and its `creation_Date` is its own."""
    for key in ("exchdisstime", "broadCastDate", "creation_Date"):
        stamp = nse_stamp(_text(row, key), _STAMPS)
        if stamp is not None:
            return stamp
    late = [s for key in ("broadcast_Date", "revised_Date")
            if (s := nse_stamp(_text(row, key), _STAMPS)) is not None]
    return max(late, default=None)


def listings(rows: list[dict], symbol: str) -> tuple[list[Listing], dict[str, int]]:
    """(the documents NSE lists for `symbol`, latest period first; how many
    rows were left out, by reason). `rows` are both lists' rows, in any order."""
    grouped: dict[str, list[tuple]] = {}
    left_out: Counter = Counter()
    for row in rows or []:
        if _text(row, "symbol").upper() != symbol.upper():
            left_out["another company"] += 1
            continue
        url = _text(row, "xbrl")
        document = url.rsplit("/", 1)[-1]
        if not document.lower().endswith(".xml"):
            left_out["no machine-readable document"] += 1
            continue
        end = day(_text(row, "toDate") or _text(row, "qe_Date"))
        stamp = _published(row)
        if end is None or stamp is None:
            left_out["no period end" if end is None else "no publication time"] += 1
            continue
        basis = (CONSOLIDATED if _text(row, "consolidated").lower() == CONSOLIDATED
                 else STANDALONE)
        grouped.setdefault(document, []).append(
            (stamp, url, basis, (day(_text(row, "fromDate")), end)))
    out = [Listing(document=document, url=found[0][1], basis=found[0][2],
                   published_at=max(f[0] for f in found).isoformat(),
                   periods=tuple(sorted({f[3] for f in found},
                                        key=lambda p: (p[1], p[0] or ""))))
           for document, found in grouped.items()]
    out.sort(key=lambda item: (item.periods[-1][1], item.published_at), reverse=True)
    return out, dict(left_out)


# ---------------------------------------------------------------------------
# One document
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Filing:
    """`refused` says why the whole document was not read; `skipped` why a
    column gave no row."""
    rows: tuple[dict, ...] = ()
    skipped: dict[str, str] = field(default_factory=dict)
    refused: str | None = None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _read(text: str) -> tuple[dict[str, dict[str, str]], str | None]:
    """({column: {line: value}}, the balance sheet's day) of the company-wide
    columns. A context with a dimension (a segment, one expense) is no total.
    Elements are dropped as they are read: some documents are 10 MB."""
    facts: dict[str, dict[str, str]] = {c: {} for c in (*_COLUMNS, _SHEET)}
    parts: set[str] = set()
    sheet_day = None
    root, depth = None, 0
    for event, el in ET.iterparse(io.BytesIO(text.encode("utf-8")), events=("start", "end")):
        if event == "start":
            root = el if root is None else root
            depth += 1
            continue
        depth -= 1
        if depth != 1:
            continue
        ref = el.get("contextRef")
        if ref in facts:
            facts[ref].setdefault(_local(el.tag), (el.text or "").strip())
        elif ref is None and _local(el.tag) == "context" and el.get("id") in facts:
            for inner in el.iter():
                name = _local(inner.tag)
                if name in ("explicitMember", "typedMember"):
                    parts.add(el.get("id"))
                elif name == "instant" and el.get("id") == _SHEET:
                    sheet_day = day(inner.text)
        root.clear()
    return {c: ({} if c in parts else lines) for c, lines in facts.items()}, sheet_day


def _period(column: str, lines: dict[str, str], listing: Listing):
    """((start, end), None) for a column, or (None, why not)."""
    start, end = day(lines.get(_START)), day(lines.get(_END))
    if start is None or end is None:
        # The list's quarter for the quarter's column, its year for the other.
        kind = QUARTER if column == _QUARTER_COLUMN else YEAR
        found = {p for p in listing.periods if p[0] and length(*p) == kind
                 and end in (None, p[1]) and start in (None, p[0])}
        if len(found) != 1:
            return None, "the filing leaves out a day of its period and NSE's list does not settle it"
        start, end = found.pop()
    if end not in {p[1] for p in listing.periods}:
        return None, f"the filing says the period ends {end}, which NSE does not list for it"
    return (start, end), None


def length(start: str, end: str) -> str | None:
    """"quarter", "year", or None for any other number of days."""
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    if 89 <= days <= 93:
        return QUARTER
    return YEAR if days in (365, 366) else None


def _number(lines: dict[str, str], name: str) -> float | None:
    value = num(lines.get(name)) if lines.get(name) else None
    return value if value is not None and math.isfinite(value) else None


class _Figures:
    """The figures one column gives, and why each other one is missing."""

    def __init__(self) -> None:
        self.given: dict[str, float | int] = {}
        self.missing: dict[str, str] = {}

    def put(self, name: str, value: float) -> None:
        self.given[name] = int(value) if float(value).is_integer() else value

    def line(self, name: str, lines: dict[str, str], *tags: str) -> None:
        """The first of `tags` the filing has."""
        for tag in tags:
            value = _number(lines, tag)
            if value is not None:
                self.put(name, value)
                return
        self.missing[name] = f"the filing has no {' or '.join(tags)}"

    def total(self, name: str, lines: dict[str, str], signs: dict[str, int]) -> None:
        """A sum of lines, given only when the filing has every one."""
        values = {tag: _number(lines, tag) for tag in signs}
        absent = [tag for tag, value in values.items() if value is None]
        if absent:
            self.missing[name] = f"the filing has no {' or '.join(absent)}"
            return
        self.put(name, sum(signs[tag] * value for tag, value in values.items()))


# Non-current financial assets other than trade receivables: with these they
# add up to the sheet's own total.
_OTHER_NONCURRENT = ("NoncurrentInvestments", "LoansNoncurrent", "OtherNoncurrentFinancialAssets")


def _receivables(out: _Figures, sheet: dict[str, str]) -> None:
    """Current plus non-current. A filer with no non-current receivables often
    leaves that line out; it counts as nil only when the sheet's other
    non-current financial assets add up to their total without it."""
    current = _number(sheet, "TradeReceivablesCurrent")
    later = _number(sheet, "TradeReceivablesNoncurrent")
    if current is None:
        out.missing["receivables"] = "the filing has no TradeReceivablesCurrent"
        return
    if later is None:
        total = _number(sheet, "NoncurrentFinancialAssets")
        others = sum(_number(sheet, tag) or 0 for tag in _OTHER_NONCURRENT)
        if total is None or abs(total - others) > 0.002 * abs(total):
            out.missing["receivables"] = ("the filing has no TradeReceivablesNoncurrent, "
                                          "and its totals do not show there are none")
            return
        later = 0
    out.put("receivables", current + later)


def _shares(out: _Figures, lines: dict[str, str], sheet: dict[str, str]) -> None:
    """Paid-up capital over face value, unless the filing's own balance sheet
    shows another share capital (AARON's March 2024 filing has it 100,000
    times too large)."""
    paid_up = _number(lines, "PaidUpValueOfEquityShareCapital")
    face = _number(lines, "FaceValueOfEquityShareCapital")
    capital = _number(sheet, "EquityShareCapital")
    if not paid_up or not face:
        out.missing["share_count"] = "the filing has no paid-up capital or no face value"
    elif capital is not None and abs(capital - paid_up) > 0.01 * abs(capital):
        out.missing["share_count"] = ("the filing's paid-up capital is not the share capital "
                                      "on its balance sheet")
    else:
        out.put("share_count", round(paid_up / face))


def _figures(fmt: str, kind: str, lines: dict[str, str], sheet: dict[str, str]) -> _Figures:
    """One column's figures; `sheet` is empty when the balance sheet is not of
    the column's last day."""
    out = _Figures()
    if fmt in (LIFE, GENERAL):
        out.line("sales", lines, "GrossPremiumIncome", "GrossPremiumsWritten")
        out.line("net_profit", lines, "ProfitLossAfterTaxAndExtraordinaryItems", "ProfitLossAfterTax")
        for name in FIELDS:
            if name not in out.given:
                out.missing.setdefault(name, "not read from an insurer's filing")
        return out

    out.line("sales", lines, "InterestEarned" if fmt == BANK else "RevenueFromOperations")
    out.line("net_profit", lines, "ProfitLossForPeriod", "ProfitLossForThePeriod")
    out.line("other_income", lines, "OtherIncome")
    if kind == YEAR:
        out.line("cash_from_operations", lines, "CashFlowsFromUsedInOperatingActivities")
    else:
        out.missing["cash_from_operations"] = "filed for the year to date, not for a quarter"
    _shares(out, lines, sheet)

    if fmt == BANK:
        out.line("operating_profit", lines, "OperatingProfitBeforeProvisionAndContingencies")
        out.line("debt", sheet, "Borrowings")
        out.missing["receivables"] = "a bank has no trade receivables"
        return out
    if fmt == NBFC:
        out.missing["operating_profit"] = "a lender's interest is its cost of goods"
        out.line("receivables", sheet, "TradeReceivables")
        out.total("debt", sheet, dict.fromkeys(
            ("Borrowings", "DebtSecurities", "SubordinatedLiabilities", "Deposits"), 1))
        return out
    if fmt == NONINDAS:
        out.missing["operating_profit"] = "this older format does not tell a lender from the rest"
    else:
        out.total("operating_profit", lines, {
            "RevenueFromOperations": 1, "Expenses": -1, "FinanceCosts": 1,
            "DepreciationDepletionAndAmortisationExpense": 1})
    _receivables(out, sheet)
    out.total("debt", sheet, dict.fromkeys(("BorrowingsCurrent", "BorrowingsNoncurrent"), 1))
    return out


def _is_blank(lines: dict[str, str], figures: _Figures) -> bool:
    """Every profit-and-loss figure is nil or absent: a column left at zero
    (HINDALCO's year to date of December 2021), not a company with no sales."""
    values = [figures.given.get(name) for name in ("sales", "net_profit", "other_income")]
    values += [_number(lines, tag) for tag in ("Expenses", "OperatingExpenses")]
    return not any(values)


def parse_filing(text: str | None, listing: Listing) -> Filing:
    """The rows of one document that `listing` names. Never raises: a document
    that is not one comes back `refused`.

    The document's own symbol is not held against it: a company that changed
    its name files under the old one (NSE lists ZOMATO's documents under
    ETERNAL), and NSE's list for the company is what names it."""
    match = _FORMAT.match(listing.document)
    if match is None:
        return Filing(refused=UNKNOWN_FORMAT)
    if not text or not text.strip():
        return Filing(refused="an empty document")
    if _DTD.search(text):       # no entity is ever expanded, as in core/events/disclosures.py
        return Filing(refused="the document declares a DTD or an entity")
    try:
        facts, sheet_day = _read(text)
    except (ET.ParseError, ValueError, LookupError) as exc:     # LookupError: an encoding nobody knows
        logger.warning("[financials] %s is not readable XML: %s", listing.document, exc)
        return Filing(refused="not readable XML")
    if not facts[_QUARTER_COLUMN] and not facts[_TO_DATE_COLUMN]:
        return Filing(refused="no company-wide figures")

    first = facts[_QUARTER_COLUMN]
    nature = first.get("NatureOfReportStandaloneConsolidated", "").lower()
    basis = nature if nature in (CONSOLIDATED, STANDALONE) else listing.basis
    if sheet_day is None and first:
        period, _ = _period(_QUARTER_COLUMN, first, listing)
        sheet_day = period[1] if period else None

    rows, skipped = [], {}
    for column in _COLUMNS:
        lines = facts[column]
        if not lines:
            continue
        period, why = _period(column, lines, listing)
        if period is None:
            skipped[column] = why
            continue
        start, end = period
        kind = length(start, end)
        if kind is None:
            skipped[column] = f"{start} to {end} is neither a quarter nor a year"
            continue
        figures = _figures(match.group(1), kind, lines, facts[_SHEET] if end == sheet_day else {})
        if _is_blank(lines, figures):
            skipped[column] = f"{kind} to {end}: the column is blank"
            continue
        rows.append({"source": "nse", "basis": basis, "kind": kind, "start": start, "end": end,
                     "published_at": listing.published_at, "document": listing.document,
                     "format": match.group(1), "figures": figures.given,
                     "missing": figures.missing})
    return Filing(rows=tuple(rows), skipped=skipped)
