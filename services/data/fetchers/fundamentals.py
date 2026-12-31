"""
tools/fundamentals_fetcher.py
==============================
Financial statement data via yfinance (no API key needed).
Covers quarterly P&L, margins, shareholding, and order book proxies.

Public API
----------
get_financials(ticker)      → dict   (revenue, EBITDA or a bank's net interest income,
                                      margins, QoQ/YoY)
get_shareholding(ticker)    → dict   (promoter %, FII %, DII %)
get_fundamentals_context(ticker) → str  (formatted for prompt injection)
get_fundamentals_result(ticker)  → FetchResult (the same text + status/as-of, SA-002)
"""

from __future__ import annotations

import logging
import math
from typing import Any

import pandas as pd
import yfinance as yf

from core.config import settings

logger = logging.getLogger(__name__)


def _nse_ticker(ticker: str) -> str:
    t = ticker.strip().upper()
    if t.endswith(settings.YFINANCE_SUFFIX):
        return t
    if t in {"M&M", "MM"}:
        return f"M&M{settings.YFINANCE_SUFFIX}"
    return f"{t}{settings.YFINANCE_SUFFIX}"


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _is_reported(val: Any) -> bool:
    """True when a statement cell holds a finite number.

    SA-002 review M2: yfinance lists an announced quarter before its figures
    are populated, as NaN. `_safe_float` passes NaN through (the prompt shows
    `nan`) and turns None into 0.0; neither is a reported figure.
    """
    try:
        return math.isfinite(float(val))
    except (TypeError, ValueError):
        return False


# FIX-003: a bank's statement reports interest income and net interest income
# and has no operating line at all. That is its format, not a gap. The shape
# decides it, never the ticker or its sector: PAYTM reports EBIT beside its net
# interest income and stays a standard statement.
_OPERATING_ROWS = ("Operating Income", "EBIT", "Gross Profit")
_BANK_ROWS = ("Interest Income", "Net Interest Income")


def _is_bank_format(index: pd.Index) -> bool:
    """Both bank rows present, and none of the rows operating income is read from."""
    return (all(k in index for k in _BANK_ROWS)
            and not any(k in index for k in _OPERATING_ROWS))


# FIX-059: revenue is read from the first of these rows the statement lists.
# Yahoo's statements stopped listing "Total Revenue" for every company by
# 7 Dec 2026 (yfinance 1.3.0) and still list "Operating Revenue": the same
# figure (TCS's June 2026 quarter, ₹72,275 Cr under both, read 2 Oct and
# 8 Dec). A row read in place of "Total Revenue" is named in the
# section's reason. Exact names only: "Cost Of Revenue" is never revenue.
_REVENUE_ROWS = ("Total Revenue", "Revenue", "Operating Revenue")

# FIX-098: the profit line goes by the name of the row it was read from, and
# the first of these with a figure for the newest quarter is read. Until then
# "Operating Income" was printed as "EBITDA": WELSPUNLIV read a 30.6% EBITDA
# margin where the company reported 12.9%, and Yahoo's own EBITDA gives 13.0%.
# "Operating Income" stands after "EBIT" because Yahoo leaves other expenses
# out of it for some companies; EBIT ties to the pre-tax profit plus interest.
_PROFIT_LINES = (("EBITDA", ("EBITDA", "Normalized EBITDA")), ("EBIT", ("EBIT",)),
                 ("Operating income", ("Operating Income",)), ("Gross profit", ("Gross Profit",)))
# Where Yahoo lists no depreciation, its "Normalized EBITDA" is its EBIT again
# (VRLLOG: 16.8% shown, 23% reported), so EBITDA is read only beside this row.
_DEPRECIATION_ROW = "Reconciled Depreciation"
NII_LINE = "Net interest income"

# FIX-098: growth is measured between quarters found by their dates, never by
# their place in the list: Yahoo leaves quarters out (26 of 106 stocks had no
# year-ago column on 31 Dec 2026), and the oldest of four quarters is only
# three quarters back.
_QUARTER_DAYS, _YEAR_DAYS, _DATE_SLACK_DAYS = 91, 365, 20


def _quarter_before(columns, days: int):
    """The quarter end `days` before the newest one, or None when not listed."""
    newest = pd.Timestamp(columns[0])
    return next((c for c in columns[1:]
                 if abs((newest - pd.Timestamp(c)).days - days) <= _DATE_SLACK_DAYS), None)


def _growth_pct(new: Any, base: Any) -> float | None:
    """Growth in %, or None without two figures or from a base of zero or a loss."""
    if not (_is_reported(new) and _is_reported(base)) or float(base) <= 0:
        return None
    return round((float(new) - float(base)) / float(base) * 100, 2)


def _profit_row(df: pd.DataFrame) -> tuple[str, str, pd.Series] | None:
    """(line, row name, figures) of the profit line this statement supports:
    the first with a figure for the newest quarter, else the first listed after
    EBITDA (its blank newest quarter is then named). None when none is listed."""
    listed: list[tuple[str, str, pd.Series]] = []
    for line, names in _PROFIT_LINES:
        for name in names:
            if name not in df.index:
                continue
            row = df.loc[name]
            if line == "EBITDA":
                if _DEPRECIATION_ROW not in df.index:
                    continue
                row = row.where(df.loc[_DEPRECIATION_ROW].map(_is_reported))
            if _is_reported(row.iloc[0]):
                return line, name, row
            listed.append((line, name, row))
    return next((x for x in listed if x[0] != "EBITDA"), listed[0] if listed else None)


# ---------------------------------------------------------------------------
# Revenue & EBITDA
# ---------------------------------------------------------------------------

def get_financials(ticker: str) -> dict:
    """
    Fetch quarterly income statement data.

    Returns
    -------
    dict with:
      quarterly_revenue   : list of (quarter, revenue_cr)
      profit_line         : the profit line read: "EBITDA", or "EBIT", "Operating income"
                            or "Gross profit" where Yahoo has no EBITDA (FIX-098)
      quarterly_profit_cr : list of (quarter, that line in crores; None = no figure)
      profit_margin_pct   : its newest margin %; profit_yoy_pct: its growth on a year before
      quarterly_ebitda_cr, ebitda_margin_pct : the same, only when the line is EBITDA
      revenue_qoq_pct     : revenue growth % on the quarter before
      revenue_yoy_pct     : revenue growth % on the same quarter a year before
      year_ago_quarter    : that quarter's end; year_ago_cr: its (revenue, profit line)
                            None wherever the statement has no such figure, never 0.0
      peer_ebitda_margins : dict of peer → margin (requires separate calls)

    A bank-format statement (FIX-003) has `statement_format` "bank", its
    `quarterly_net_interest_income_cr` in place of an operating line, and
    `quarterly_ebitda_cr` and `ebitda_margin_pct` None rather than zeros.
    """
    yf_ticker = _nse_ticker(ticker)
    try:
        stock = yf.Ticker(yf_ticker)
        q_income = stock.quarterly_income_stmt

        if q_income is None or q_income.empty:
            logger.warning("[fundamentals] No quarterly income data for %s", yf_ticker)
            return {"error": f"No financial data available for {ticker}"}

        # yfinance columns are dates (newest first) — take last N quarters
        n = settings.FINANCIALS_LOOKBACK_QUARTERS
        quarters = q_income.columns[:n]

        missing_rows: list[str] = []
        rows_read: dict[str, str] = {}       # FIX-059: label -> the row it was read from

        def get_row(df: pd.DataFrame, label: str, *keys: str) -> pd.Series:
            for k in keys:
                if k in df.index:
                    rows_read[label] = k
                    return df.loc[k]
            # SA-002: the zeros below are a substitute, not a reported figure.
            missing_rows.append(label)
            return pd.Series([0.0] * len(df.columns), index=df.columns)

        revenue_row = get_row(q_income, "revenue", *_REVENUE_ROWS)
        # FIX-003: a bank's earnings line is its net interest income. It has
        # no operating income, so none is substituted.
        bank = _is_bank_format(q_income.index)
        if bank:
            core_label, line = "net_interest_income", NII_LINE
            core_row = get_row(q_income, core_label, "Net Interest Income")
        else:
            core_label, line = "operating_income", "EBITDA"
            found = _profit_row(q_income)
            if found:
                line, rows_read[core_label], core_row = found
            else:                            # named in missing_rows, zeros as before
                core_row = get_row(q_income, core_label)

        def cr(value: Any) -> float | None:  # to Crores; None = not reported
            return round(float(value) / 1e7, 2) if _is_reported(value) else None

        quarter_labels = [str(q)[:10] for q in quarters]

        # SA-002 review M2: a present row can still lack a figure for a
        # quarter. Name those cells, and date the statement by the newest
        # quarter in which every present row reported one.
        missing_values: dict[str, list[str]] = {}
        for label, row in (("revenue", revenue_row), (core_label, core_row)):
            if label in missing_rows:
                continue
            blank = [ql for q, ql in zip(quarters, quarter_labels) if not _is_reported(row[q])]
            if blank:
                missing_values[label] = blank
        reported = [ql for ql in quarter_labels
                    if not any(ql in qs for qs in missing_values.values())]

        # FIX-098: against the quarter before and the same quarter last year,
        # each found by its date among every column listed.
        newest = q_income.columns[0]
        before = _quarter_before(q_income.columns, _QUARTER_DAYS)
        year_ago = _quarter_before(q_income.columns, _YEAR_DAYS)

        def growth(row: pd.Series, base) -> float | None:
            return None if base is None else _growth_pct(row[newest], row[base])

        margin = (round(float(core_row[newest]) / float(revenue_row[newest]) * 100, 2)
                  if _is_reported(core_row[newest]) and _is_reported(revenue_row[newest])
                  and float(revenue_row[newest]) != 0 else None)
        if core_label in missing_rows or "revenue" in missing_rows:
            margin = margin or 0.0           # zeros are substituted and named (SA-002)
        core_cr = [(ql, cr(core_row[q])) for q, ql in zip(quarters, quarter_labels)]
        is_ebitda = line == "EBITDA"

        result = {
            "quarterly_revenue_cr": [(ql, cr(revenue_row[q]))
                                     for q, ql in zip(quarters, quarter_labels)],
            "profit_line": line,
            "quarterly_profit_cr": core_cr,
            # FIX-003: a bank has no margin to show: None, not 0.0.
            "profit_margin_pct": None if bank else margin,
            "profit_yoy_pct": growth(core_row, year_ago),
            # FIX-098: only a line that is EBITDA goes by that name.
            "quarterly_ebitda_cr": core_cr if is_ebitda else None,
            "ebitda_margin_pct": margin if is_ebitda else None,
            "revenue_qoq_pct": growth(revenue_row, before),
            "revenue_yoy_pct": growth(revenue_row, year_ago),
            "year_ago_quarter": str(year_ago)[:10] if year_ago is not None else None,
            "year_ago_cr": ((cr(revenue_row[year_ago]), cr(core_row[year_ago]))
                            if year_ago is not None else None),
            # SA-002 provenance, additive: the newest fully reported quarter
            # end, which statement rows were absent and replaced by zeros, and
            # which present rows had no figure (row -> quarter ends).
            "as_of": reported[0] if reported else None,
            "missing_rows": missing_rows,
            "missing_values": missing_values,
            "statement_format": "bank" if bank else "standard",   # FIX-003, additive
            # FIX-059, additive: the statement row revenue was read from, None
            # when no revenue row was listed (zeros substituted, above).
            "revenue_row": rows_read.get("revenue"),
        }
        if bank:
            result["quarterly_net_interest_income_cr"] = core_cr
        return result

    except Exception as exc:
        logger.error("[fundamentals] get_financials failed for %s: %s", yf_ticker, exc)
        return {"error": str(exc), "error_type": type(exc).__name__}


# ---------------------------------------------------------------------------
# Margins vs peers
# ---------------------------------------------------------------------------

def get_peer_margins(peers: list[str] | None = None) -> dict[str, float]:
    """
    Fetch latest EBITDA margin for a list of peer OEM tickers.
    Returns {ticker: ebitda_margin_pct}. A bank-format statement has no
    margin (FIX-003) and is left out.
    """
    if peers is None:
        peers = settings.PEER_TICKERS[:5]  # limit to avoid rate limits

    result: dict[str, float] = {}
    for p in peers:
        fin = get_financials(p)
        if "error" not in fin and fin.get("ebitda_margin_pct") is not None:
            result[p] = fin["ebitda_margin_pct"]
    return result


# ---------------------------------------------------------------------------
# Shareholding (FII / DII / Promoter proxy via institutional holders)
# ---------------------------------------------------------------------------

def get_shareholding(ticker: str) -> dict:
    """
    Returns institutional (FII+DII proxy) and major holder breakdown.
    yfinance does not separate FII from DII — returns combined institutional %.
    """
    yf_ticker = _nse_ticker(ticker)
    try:
        stock = yf.Ticker(yf_ticker)
        info = stock.info or {}

        institutional_pct = _safe_float(info.get("heldPercentInstitutions", 0)) * 100
        insider_pct = _safe_float(info.get("heldPercentInsiders", 0)) * 100

        major_holders = stock.major_holders
        promoter_pct = 0.0
        if major_holders is not None and not major_holders.empty:
            # Row 0: % shares held by insiders; Row 2: % held by institutions
            try:
                promoter_pct = float(str(major_holders.iloc[0, 0]).strip("%"))
            except Exception:
                pass

        return {
            "promoter_insider_pct": round(insider_pct, 2),
            "institutional_pct":    round(institutional_pct, 2),
            "note": "yfinance combines FII+DII into institutional_pct. "
                    "For split, use NSE bulk deal data.",
            # SA-002, additive: fields yfinance omitted, shown above as 0.0.
            "missing_fields": [k for k in ("heldPercentInsiders", "heldPercentInstitutions")
                               if info.get(k) is None],
        }
    except Exception as exc:
        logger.warning("[fundamentals] get_shareholding failed for %s: %s", yf_ticker, exc)
        return {"error": str(exc)}


# ---------------------------------------------------------------------------
# Company info (headcount proxy + basic metadata)
# ---------------------------------------------------------------------------

def get_company_info(ticker: str) -> dict:
    """Fetch basic company info from yfinance."""
    yf_ticker = _nse_ticker(ticker)
    try:
        info = yf.Ticker(yf_ticker).info or {}
        return {
            "company_name":    info.get("longName", ticker),
            "sector":          info.get("sector", ""),
            "industry":        info.get("industry", ""),
            "full_time_employees": info.get("fullTimeEmployees", "N/A"),
            "market_cap_cr":   round(_safe_float(info.get("marketCap", 0)) / 1e7, 2),
            "pe_ratio":        round(_safe_float(info.get("trailingPE", 0)), 2),
            "pb_ratio":        round(_safe_float(info.get("priceToBook", 0)), 2),
            "dividend_yield":  round(_safe_float(info.get("dividendYield", 0)) * 100, 2),
            "description":     (info.get("longBusinessSummary", "") or "")[:400],
            # SA-002, additive: fields yfinance omitted, shown as 0.0 / N/A.
            "missing_fields": [k for k in ("marketCap", "trailingPE", "priceToBook")
                               if info.get(k) is None],
        }
    except Exception as exc:
        logger.warning("[fundamentals] get_company_info failed for %s: %s", yf_ticker, exc)
        return {}


# ---------------------------------------------------------------------------
# Convenience: full fundamentals context string
# ---------------------------------------------------------------------------

def get_fundamentals_context(ticker: str) -> str:
    return get_fundamentals_result(ticker).text


def get_fundamentals_result(ticker: str):
    """
    `get_fundamentals_context` with its outcome (SA-002). The status follows
    the core datum, the quarterly statement, read from `get_financials`'
    structured result — never from the rendered sentence:

    - no statement (`error`): `empty`, or `failed:<Type>` when it raised;
    - a revenue or operating-income row absent, so zeros were substituted:
      `fallback`. A bank-format statement (FIX-003) has no operating line by
      format; its net interest income stands in that rule's place, and
      `reason` names the format. Revenue read from a row other than
      "Total Revenue" (FIX-059: "Operating Revenue" since Yahoo dropped it)
      is named in `reason` without changing the status;
    - the newest listed quarter without a figure in a present row (NaN, as
      yfinance lists an announced but unpopulated quarter): `fallback`, with
      `as_of` the newest fully reported quarter (review M2);
    - newest quarter older than the fundamentals freshness bound: `stale`;
    - otherwise `ok`. Missing shareholding or company info, and an older
      quarter without a figure, are named in `reason` without changing the
      status.
    """
    from services.data.context.fetch_result import (
        STATUS_EMPTY, STATUS_FAILED_PREFIX, STATUS_FALLBACK, STATUS_OK, STATUS_STALE,
        FetchResult, fundamentals_max_age_days, is_stale, join_reasons,
    )

    fin = get_financials(ticker)
    sh = get_shareholding(ticker)
    info = get_company_info(ticker)
    text = _format_fundamentals(ticker, fin, sh, info)

    partial = [
        "shareholding unavailable" if "error" in sh else None,
        ("shareholding fields absent, 0.0 shown: " + ", ".join(sh["missing_fields"])
         if sh.get("missing_fields") else None),
        "company info unavailable" if not info else None,
        ("company info fields absent, 0.0 shown: " + ", ".join(info["missing_fields"])
         if info.get("missing_fields") else None),
    ]
    if "error" in fin:
        status = (f"{STATUS_FAILED_PREFIX}{fin['error_type']}" if fin.get("error_type")
                  else STATUS_EMPTY)
        return FetchResult(text, status, "yfinance",
                           reason=join_reasons([f"financials: {fin['error']}", *partial]))

    as_of = fin.get("as_of")
    listed = [q for q, _ in fin.get("quarterly_revenue_cr", [])]    # newest first
    newest = listed[0] if listed else None
    blank = fin.get("missing_values") or {}
    newest_blank = [row for row, qs in blank.items() if newest in qs]
    older_blank = [f"{row} {q}" for row, qs in blank.items() for q in qs if q != newest]
    statement = [
        ("bank-format statement (interest income and net interest income, no operating-income"
         " row): operating margin not reported" if fin.get("statement_format") == "bank" else None),
        (f'revenue read from the "{fin["revenue_row"]}" row (no "{_REVENUE_ROWS[0]}" row)'
         if fin.get("revenue_row") not in (None, _REVENUE_ROWS[0]) else None),
        ("statement rows absent, zeros substituted: " + ", ".join(fin["missing_rows"])
         if fin.get("missing_rows") else None),
        (f"newest quarter {newest} has no figure for: " + ", ".join(newest_blank)
         + (f"; newest fully reported quarter {as_of}" if as_of else "; no quarter fully reported")
         if newest_blank else None),
        ("older quarters without a figure: " + ", ".join(older_blank) if older_blank else None),
    ]
    if fin.get("missing_rows") or newest_blank:
        return FetchResult(text, STATUS_FALLBACK, "yfinance", as_of=as_of,
                           reason=join_reasons([*statement, *partial]))
    max_age = fundamentals_max_age_days()
    if is_stale(as_of, max_age):
        return FetchResult(text, STATUS_STALE, "yfinance", as_of=as_of,
                           reason=join_reasons([
                               f"newest quarter {as_of} is older than {max_age} days",
                               *statement, *partial]))
    return FetchResult(text, STATUS_OK, "yfinance", as_of=as_of,
                       reason=join_reasons([*statement, *partial]))


def _format_fundamentals(ticker: str, fin: dict, sh: dict, info: dict) -> str:
    """The prompt text. The profit line goes by its row's own name, and growth
    on a year before stands beside that quarter's figures or is "not available"
    (FIX-098). A bank-format statement (FIX-003) shows its net interest income
    and says operating margin is not reported, never 0.0."""
    if "error" in fin:
        fin_block = f"Financial data unavailable: {fin['error']}"
    else:
        def money(value: float | None) -> str:
            return "not reported" if value is None else f"₹{value}Cr"

        def table(rows) -> str:
            return " | ".join(f"{q}: {money(v)}" for q, v in rows or [])

        def pct(value: float | None, sign: str = "+") -> str:
            return "not available" if value is None else f"{value:{sign}.1f}%"

        line = fin.get("profit_line") or "EBITDA"
        name = {"EBITDA": "EBITDA ",
                "EBIT": "EBIT (after depreciation; EBITDA not reported)"}.get(line, line)
        margin = ("Operating margin: not reported (bank-format statement, no operating-income line)"
                  if fin.get("statement_format") == "bank"
                  else f"{line} Margin: {pct(fin.get('profit_margin_pct'), '')}")
        year_ago = fin.get("year_ago_cr")
        if year_ago:
            earlier = (f"Same quarter a year earlier ({fin['year_ago_quarter']}): "
                       f"Revenue {money(year_ago[0])} | {line} {money(year_ago[1])}")
        else:
            earlier = ("Same quarter a year earlier: not listed; no quarter above is a year "
                       "before the newest")
        fin_block = (
            f"Revenue (quarterly): {table(fin.get('quarterly_revenue_cr'))}\n"
            f"{name} (quarterly): {table(fin.get('quarterly_profit_cr'))}\n"
            f"{earlier}\n"
            f"Revenue QoQ: {pct(fin.get('revenue_qoq_pct'))} | "
            f"Revenue YoY: {pct(fin.get('revenue_yoy_pct'))} | "
            f"{line} YoY: {pct(fin.get('profit_yoy_pct'))} | "
            f"{margin}"
        )

    sh_block = (
        f"Promoter/Insider: {sh.get('promoter_insider_pct', 'N/A')}% | "
        f"Institutional (FII+DII): {sh.get('institutional_pct', 'N/A')}%"
        if "error" not in sh
        else f"Shareholding unavailable: {sh.get('error')}"
    )

    info_block = (
        f"Employees: {info.get('full_time_employees', 'N/A')} | "
        f"Market Cap: ₹{info.get('market_cap_cr', 'N/A')}Cr | "
        f"P/E: {info.get('pe_ratio', 'N/A')} | P/B: {info.get('pb_ratio', 'N/A')}"
    ) if info else ""

    return (
        f"=== Fundamentals: {ticker} ===\n"
        f"{fin_block}\n"
        f"{sh_block}\n"
        f"{info_block}"
    )
