"""FIX-076: the audit's lanes read NSE's stored whole-market list of corporate actions
(data/discovery/corporate_actions.json) to put both closes of a grade in one price basis, and
NSE's stored listing (listing.json, beside it) for a stock that list does not name.
Every test here starts with a clean pair, so none asks NSE."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from services.data.fetchers import bhavcopy, corporate_action_list

COMPANY = {"series": "EQ", "isin": "INE000A01010"}
# The made-up and real tickers this folder's tests grade: companies on NSE's main board.
COMPANIES = ("AAA", "AAAX", "NEW", "OLD", "FIVE", "MARUTI", "VARMORA", "KMEW", "TCS", "SUZLON",
             "APOLLOTYRE", "M&M")


def write_action_list(rows=(), *, covers_from="2024-10-04", read_on="2028-12-31",
                      others=True) -> Path:
    """The stored list as the 19:00 job writes it: `rows` of (symbol, ex-date, subject), and,
    unless `others` is off, one meeting a month of another company (the market always has some)."""
    listed = [(s, date.fromisoformat(ex), text) for s, ex, text in rows]
    if others:
        listed += [("OTHERCO", date(year, month, 1), "Annual General Meeting")
                   for year in range(2025, 2029) for month in range(1, 13)]
    path = corporate_action_list._cache_path()       # the suite's own empty folder
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "fetched_at": f"{read_on}T13:30:00+00:00", "fetched_on": read_on,
        "from": covers_from, "to": read_on,
        "rows": [{"symbol": s, "series": "EQ", "subject": text, "exDate": ex.strftime("%d-%b-%Y")}
                 for s, ex, text in listed]}), encoding="utf-8")
    return path


def write_listing(**changed) -> Path:
    """The stored listing as the weekly job writes it: COMPANIES, and `changed` by ticker: a row
    {"series", "isin"}, or None for a stock it does not hold."""
    rows = {**{s: COMPANY for s in COMPANIES}, **changed}
    path = bhavcopy._listing_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"as_of": "2028-12-29", "securities": {
        s: row for s, row in rows.items() if row}}), encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def action_list(_no_corporate_action_list):
    """A clean list on disk; a test calls it with its own rows to replace it."""
    write_action_list()
    return write_action_list


@pytest.fixture(autouse=True)
def listing(monkeypatch, tmp_path):
    """NSE's listing on disk, in the test's own folder; a test calls it to change a stock."""
    monkeypatch.setattr(bhavcopy, "_listing_path", lambda: tmp_path / "nse" / "listing.json")
    write_listing()
    return write_listing
