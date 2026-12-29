"""
services/data/financials/block.py
=================================
PR-021: what was known of a company's figures on a day (store.as_known_on), as
text: up to 8 years and 8 quarters in ₹ crore, each with the day it was filed,
cash from operations over net profit, and what is missing by name.

Recorded beside today's fundamentals text and read by no analysis.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

from services.data.financials.filings import BANK, GENERAL, LIFE, NBFC
from services.data.financials.yahoo import LENDER_STATEMENT, STATEMENT

PERIODS = 8
RATIO_YEARS = (3, 5)
# Cash from operations moves with loans and premiums here, not with sales.
_NO_CASH_RATIO = {BANK, NBFC, LIFE, GENERAL, LENDER_STATEMENT}
_CRORE = 1e7

_LABELS = {"sales": "sales", "operating_profit": "operating profit", "net_profit": "net profit",
           "cash_from_operations": "cash from operations", "receivables": "receivables",
           "debt": "debt", "other_income": "other income", "share_count": "shares (crore)"}


def _number(name: str, value: float | None) -> str:
    if value is None:
        return "-"
    crore = value / _CRORE
    digits = 2 if name == "share_count" else 0 if abs(crore) >= 1000 else 1
    return f"{crore:,.{digits}f}"


def _table(kind: str, periods: list[dict], fields: list[str]) -> list[str]:
    lines = [f"{kind} to | filed | " + " | ".join(_LABELS[f] for f in fields)]
    for period in periods:
        yahoo = period["format"] in (STATEMENT, LENDER_STATEMENT)
        filed = f"{period['published_at'][:10]}{' (Yahoo, first read)' if yahoo else ''}"
        lines.append(f"{period['end']} | {filed} | "
                     + " | ".join(_number(f, period["figures"].get(f)) for f in fields))
    return lines


def _missing(periods: list[dict], fields: list[str]) -> Iterable[str]:
    for name in fields:
        reasons: dict[str, list[str]] = {}
        for period in periods:
            if name in period["missing"]:
                reasons.setdefault(period["missing"][name], []).append(period["end"])
        for reason, ends in reasons.items():
            which = "every one" if len(ends) == len(periods) else ", ".join(ends)
            yield f"- {_LABELS[name]}, {which}: {reason}"


def _restated(periods: list[dict]) -> Iterable[str]:
    for period in periods:
        for name, change in period["restated"].items():
            yield (f"- {_LABELS[name]} of the {period['kind']} to {period['end']}: "
                   f"{_number(name, change['was'])} until {change['since'][:10]}, then "
                   f"{_number(name, period['figures'][name])}")


def cash_over_profit(years: list[dict], count: int) -> float | None:
    """Cash from operations over net profit, both added up over the last
    `count` years; None unless those years follow one another, give both, and
    add up to a profit."""
    last = years[:count]
    if len(last) < count or any(p["format"] in _NO_CASH_RATIO for p in years):
        return None
    for later, earlier in zip(last, last[1:]):
        if date.fromisoformat(later["start"]) - timedelta(days=1) != date.fromisoformat(earlier["end"]):
            return None
    pairs = [(p["figures"].get("cash_from_operations"), p["figures"].get("net_profit")) for p in last]
    if any(value is None for pair in pairs for value in pair):
        return None
    profit = sum(pair[1] for pair in pairs)
    return sum(pair[0] for pair in pairs) / profit if profit > 0 else None


def render(symbol: str, answer: dict) -> str:
    """The block's text; "" when nothing was known."""
    years, quarters = answer["years"][:PERIODS], answer["quarters"][:PERIODS]
    if not years and not quarters:
        return ""
    fields = list(_LABELS)
    of_quarters = [f for f in fields if f != "cash_from_operations"]
    basis = answer["basis"] or "basis not stated"
    lines = [f"=== Reported financials: {symbol} ({basis}, ₹ crore, '-' is not given) ==="]
    if years:
        lines += _table("Year", years, fields)
    if quarters:
        lines += _table("Quarter", quarters, of_quarters)
    ratios = [f"{ratio:.2f} over {n} years" for n in RATIO_YEARS
              if (ratio := cash_over_profit(answer["years"], n)) is not None]
    if ratios:
        lines.append("Cash from operations over net profit: " + ", ".join(ratios))
    missing = [*(f"{line} (years)" for line in _missing(years, fields)),
               *(f"{line} (quarters)" for line in _missing(quarters, of_quarters))]
    for title, found in (("Not given", missing), ("Restated", list(_restated([*years, *quarters])))):
        if found:
            lines += [f"{title}:", *found]
    return "\n".join(lines)
