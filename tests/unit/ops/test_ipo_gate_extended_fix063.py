"""FIX-063: the IPO verdict gate's date, as the 06:30 watchdog will act on it.

The owner moved the gate from 31 Dec 2026 to 31 Mar 2027 (10 Dec 2026), so that it is
judged after the missing post-close rows are back (B-168). With the old date the
watchdog warned from 26 Dec and then sent a critical "LAPSED" every week through the
first quarter. These tests run the real registry through the real engine, a morning at
a time, with the check pending (what a manual confirmation always answers).

Once the gate is judged its entry is deleted: the first test then still holds, and the
second has nothing left to say.
"""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from core.ops.watchdog.checks import CheckResult
from core.ops.watchdog.engine import evaluate
from core.ops.watchdog.registry import load_registry

IST = ZoneInfo("Asia/Kolkata")
GATE = "ipo_verdicts_visible_gate"


def _mornings(first: date, last: date) -> dict[date, str]:
    """{day: level} for every morning the gate speaks, its state carried over."""
    entries = [e for e in load_registry("config/milestones.yaml") if e.id == GATE]
    state: dict = {}
    said: dict[date, str] = {}
    day = first
    while day <= last:
        notes, state = evaluate(entries, {GATE: CheckResult("pending", "not judged")},
                                datetime(day.year, day.month, day.day, 6, 30, tzinfo=IST), state)
        for note in notes:
            said[day] = note.severity
        day += timedelta(days=1)
    return said


def test_the_gate_is_quiet_until_its_lead_days_in_march():
    assert _mornings(date(2026, 12, 11), date(2027, 3, 25)) == {}


def test_an_unjudged_gate_still_warns_and_then_lapses():
    """Moved, not silenced: it warns before 31 Mar 2027 and turns critical after it."""
    if GATE not in {e.id for e in load_registry("config/milestones.yaml")}:
        pytest.skip("the gate was judged and its entry deleted")
    said = _mornings(date(2027, 3, 20), date(2027, 4, 14))
    assert said.get(date(2027, 3, 31)) == "warning"
    assert "critical" in {level for day, level in said.items() if day > date(2027, 3, 31)}
