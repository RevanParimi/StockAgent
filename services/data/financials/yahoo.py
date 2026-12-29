"""
services/data/financials/yahoo.py
=================================
PR-021: a company's Yahoo statements as rows, for whole periods NSE's filings do
not give. Pure but for `read`, which asks yfinance.

Only lines that agreed with NSE's own filings are taken (43 columns of 30
companies, receipt PR-021): sales, net profit (minorities included), a
quarter's operating profit and other income, a year's cash from operations.
Yahoo's yearly operating and other income, receivables, debt and share counts
did not agree, and a lender's or an insurer's sales are another figure there:
each is named as missing. Yahoo says neither the basis (consolidated or
standalone) nor when it published; the store dates a row by the moment it was
first read.
"""
from __future__ import annotations

import math
from calendar import monthrange
from datetime import date

from services.data.financials.filings import FIELDS, QUARTER, YEAR

UNSTATED = "unstated"
STATEMENT = "YAHOO"
LENDER_STATEMENT = "YAHOO_LENDER"       # no operating line: a bank, a lender or an insurer

_NO_LINE = "Yahoo's statement has no such line"
_DISAGREES = "Yahoo's line did not agree with the companies' own filings"
_DEPRECIATION = "Depreciation And Amortization In Income Statement"


def _cell(frame, line: str, column) -> float | int | None:
    if frame is None or line not in frame.index or column not in frame.columns:
        return None
    value = frame.at[line, column]
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value):
        return None
    return int(value) if value.is_integer() else value


def _start(kind: str, end: date) -> date | None:
    """The first day of the quarter or the year that ends on `end`; None when
    that is not a month's last day."""
    if end.day != monthrange(end.year, end.month)[1]:
        return None
    months = 3 if kind == QUARTER else 12
    first = end.year * 12 + end.month - months      # months since year 0, of the first month
    return date(first // 12, first % 12 + 1, 1)


def _row(kind: str, column, income, cash, lender: bool) -> dict | None:
    end = date.fromisoformat(str(column)[:10])
    start = _start(kind, end)
    if start is None:
        return None
    operating = _cell(income, "Operating Income", column)
    no_operating_line = income is None or "Operating Income" not in income.index
    given = {"net_profit": _cell(income, "Net Income Including Noncontrolling Interests", column)}
    missing = {"receivables": _DISAGREES, "debt": _DISAGREES, "share_count": _DISAGREES}
    if lender or no_operating_line:
        missing["sales"] = "Yahoo's sales of a lender or an insurer are another figure"
    else:
        given["sales"] = next((v for line in ("Total Revenue", "Operating Revenue")
                               if (v := _cell(income, line, column)) is not None), None)
    if kind == QUARTER:
        depreciation = _cell(income, _DEPRECIATION, column)
        if operating is not None and depreciation is not None:
            given["operating_profit"] = operating + depreciation
        given["other_income"] = _cell(income, "Other Non Operating Income Expenses", column)
        missing["cash_from_operations"] = "filed for the year to date, not for a quarter"
    else:
        missing["operating_profit"] = missing["other_income"] = _DISAGREES
        given["cash_from_operations"] = _cell(cash, "Operating Cash Flow", column)
    figures = {name: value for name, value in given.items() if value is not None}
    if not {"sales", "net_profit"} & set(figures):
        return None             # Yahoo lists a period before it has its figures
    return {"basis": UNSTATED, "kind": kind, "start": start.isoformat(), "end": end.isoformat(),
            "document": None, "format": LENDER_STATEMENT if lender or no_operating_line else STATEMENT,
            "figures": figures,
            "missing": {n: missing.get(n, _NO_LINE) for n in FIELDS if n not in figures}}


def rows(quarterly_income, yearly_income, yearly_cash, *, lender: bool = False) -> list[dict]:
    """The rows of yfinance's three statements (a column per period). `lender`:
    the company's own filings are a bank's, a lender's or an insurer's."""
    out = []
    for kind, income, cash in ((QUARTER, quarterly_income, None), (YEAR, yearly_income, yearly_cash)):
        for column in ([] if income is None else income.columns):
            row = _row(kind, column, income, cash, lender)
            if row is not None:
                out.append(row)
    return out


def read(symbol: str, *, lender: bool = False) -> list[dict]:
    """Ask Yahoo for `symbol`'s statements. Raises what yfinance raises."""
    import yfinance as yf

    from services.data.fetchers.fundamentals import _nse_ticker

    stock = yf.Ticker(_nse_ticker(symbol))
    return rows(stock.quarterly_income_stmt, stock.income_stmt, stock.cashflow, lender=lender)
