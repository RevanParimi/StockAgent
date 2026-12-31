"""
services/data/context/buyback_check.py
======================================
FIX-098: a buyback in the company's news is checked before the analyst reads it.

Two buys of 23 Dec 2026 and the day before rested on one the company never
made: a headline's misprint (₹2,800 Cr for ₹280 Cr) and a namesake's buyback
in a post about the company. Two checks, on each news line that names a
buyback:

- **Whose it is.** A listed company tells NSE before its board considers a
  buyback. When NSE's list for this company (`nse_data["buyback"]`, set by the
  prefetch) was read and names none in WINDOW_DAYS, the line is marked. It is
  not removed: it may hold other facts. No answer from NSE marks nothing.
- **How large it is.** The law allows a buyback of a quarter of the company's
  capital and free reserves (Companies Act 2013, section 68). An amount over
  the limit below is taken out of the line.

A misprint under the limit, and any other wrong figure in the news, still
passes.
"""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta

logger = logging.getLogger(__name__)

BUYBACK = re.compile(r"\bbuy[\s-]?backs?\b|\bshare repurchase", re.I)
WINDOW_DAYS = 365
# The limit is the larger of two shares. Half the book value: twice what the
# law allows, because a finished buyback has already left the book. A tenth of
# the market value: Yahoo's book value has been in dollars for companies that
# report in them, and is then far too small.
BOOK_SHARE, MARKET_SHARE = 0.50, 0.10

_AMOUNT = (r"(?:(?:₹|\brs\b\.?|\binr\b)\s*)?\b(?P<n>\d[\d,]*(?:\.\d+)?)\s*-?\s*"
           r"(?P<unit>lakh\s+crores?|crores?|crs?|billion|bn)\b\.?")
_IN_CRORE = {"b": 100.0, "c": 1.0, "l": 100_000.0}       # by the unit's first letter
# Only an amount said of the buyback itself: right before the word, or after it
# with no other subject, clause or sentence between.
_BEFORE = re.compile(_AMOUNT + r"(?=[\s-]*(?:(?:share|equity|stock|tender|open[\s-]market|offer|"
                     r"worth of|of)[\s-]+){0,4}(?:buy[\s-]?back|share repurchase))", re.I)
_OTHER = (r"\b(?:and|as|after|while|with|revenue|sales|income|profit|pat|ebitda|capex|orders?|debt|"
          r"dividend|turnover|market)\b")
_AFTER = re.compile(r"(?P<lead>(?:buy[\s-]?backs?|share repurchase)\b"
                    rf"(?:(?!{_OTHER}|{_AMOUNT.replace('?P<n>', '').replace('?P<unit>', '')})"
                    r"(?:[^,;.|•]|[,.](?=\d))){0,60}?)" + _AMOUNT, re.I)
_LEFT_OUT = ("[amount left out: over half the company's book value; the law allows a buyback "
             "of a quarter]")


def _limit_crore(ticker: str) -> float | None:
    """The largest amount a buyback of this company can have, or None when its
    book value is not known."""
    from services.data.fetchers.fundamentals import get_company_info
    info = get_company_info(ticker) or {}
    market, pb = float(info.get("market_cap_cr") or 0), float(info.get("pb_ratio") or 0)
    return max(BOOK_SHARE * market / pb, MARKET_SHARE * market) if market > 0 and pb > 0 else None


def _crore(match: re.Match) -> float:
    return float(match["n"].replace(",", "")) * _IN_CRORE[match["unit"][0].lower()]


def _drop_impossible(line: str, ticker: str, limits: list) -> tuple[str, int]:
    """(the line without amounts over the limit, how many were taken out). The
    limit is asked for once, and only when a line names an amount."""
    if not (_BEFORE.search(line) or _AFTER.search(line)):
        return line, 0
    if not limits:
        limits.append(_limit_crore(ticker))
    if limits[0] is None:
        return line, 0
    dropped = 0

    def judge(match: re.Match) -> str:
        nonlocal dropped
        if _crore(match) <= limits[0]:
            return match[0]
        dropped += 1
        return match.groupdict().get("lead", "") + _LEFT_OUT

    return _AFTER.sub(judge, _BEFORE.sub(judge, line)), dropped


def _filed_none(nse_data: dict, today: date) -> bool:
    """True only when NSE's list was read and has no buyback in the window."""
    seen = (nse_data or {}).get("buyback") or {}
    if not seen.get("filings_read"):
        return False
    oldest = (today - timedelta(days=WINDOW_DAYS)).isoformat()
    return (seen.get("newest") or "") < oldest


def _plural(n: int, what: str) -> str:
    return f"{n} buyback {what}{'s' if n > 1 else ''}"


def check_buybacks(text: str, ticker: str, nse_data: dict, *,
                   today: date | None = None) -> tuple[str, str | None]:
    """(the news text with its buyback lines checked, what was done or None).
    Each result is one line that starts with a bullet; other lines are left.
    Never raises: a failure returns the text as it came."""
    if not text or not BUYBACK.search(text):
        return text, None
    try:
        none_filed = _filed_none(nse_data, today or date.today())
        mark = (f" [Check: NSE has no share buyback filed by {ticker} in the last 12 months, so a "
                "share buyback named here is another company's or was never filed. Do not count it.]")
        limits: list = []
        lines, marked, dropped = text.split("\n"), 0, 0
        for i, line in enumerate(lines):
            if not line.startswith("• ") or not BUYBACK.search(line):
                continue
            line, n = _drop_impossible(line, ticker, limits)
            dropped += n
            if none_filed:
                line, marked = line + mark, marked + 1
            lines[i] = line
    except Exception as exc:
        logger.warning("[buyback_check] %s: the news is read unchecked: %s", ticker, exc, exc_info=True)
        return text, None
    note = "; ".join(filter(None, (
        _plural(marked, "line") + " without an NSE filing by this company" if marked else "",
        _plural(dropped, "amount") + " left out as impossible" if dropped else "")))
    if note:
        logger.info("[buyback_check] %s: %s", ticker, note)
    return "\n".join(lines), note or None
