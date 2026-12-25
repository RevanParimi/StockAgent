"""FIX-076: the audit's lanes read NSE's stored whole-market list of corporate actions
(data/discovery/corporate_actions.json) to put both closes of a grade in one price basis.
Every test here starts with a clean one, so none asks NSE."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from services.data.fetchers import corporate_action_list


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


@pytest.fixture(autouse=True)
def action_list(_no_corporate_action_list):
    """A clean list on disk; a test calls it with its own rows to replace it."""
    write_action_list()
    return write_action_list
