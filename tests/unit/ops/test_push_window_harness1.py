"""The push window as a check (HARNESS-1): scripts/ci/push_window.py.

The owner's rule (17 and 30 Nov 2026): main is pushed only 00:10-06:20 IST, never on the 1st of
the month, and on a Monday not 03:00-04:00 IST. What must hold: each edge to the minute, the clock
read in IST whatever zone it comes in, the next opening named across the 1st, and the file running
as the autopilot runs it (`python3 -I -c`, nothing beside it).
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "ci" / "push_window.py"
_spec = importlib.util.spec_from_file_location("push_window", SCRIPT)
window = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(window)

UTC = timezone.utc


def _ist(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=timezone(timedelta(hours=5.5)))


@pytest.mark.parametrize("at, is_open", [
    ("2026-12-09 00:09", False),     # Wednesday
    ("2026-12-09 00:10", True),
    ("2026-12-09 06:19", True),
    ("2026-12-09 06:20", False),
    ("2026-12-09 12:00", False),
    ("2026-12-09 23:59", False),
    ("2027-01-01 00:10", False),     # the 1st of the month, all day
    ("2027-01-01 02:00", False),
    ("2027-01-02 00:10", True),
    ("2027-02-01 04:30", False),     # a Monday that is also the 1st
    ("2026-12-14 02:59", True),      # Monday
    ("2026-12-14 03:00", False),
    ("2026-12-14 03:30", False),
    ("2026-12-14 03:59", False),
    ("2026-12-14 04:00", True),
    ("2026-12-13 03:30", True),      # Sunday: no ledger cleanup
    ("2026-12-15 03:30", True),      # Tuesday
])
def test_each_edge_of_the_window(at, is_open):
    assert window.is_open(_ist(at)) is is_open
    assert window.main(["--at", at]) == (0 if is_open else 1)


def test_the_clock_is_read_in_ist_whatever_zone_it_comes_in():
    # 18:40 UTC on 8 Dec is 00:10 IST on 9 Dec: a box that prints UTC under an IST label
    # would call it 18:40 and closed.
    assert window.is_open(datetime(2026, 12, 8, 18, 40, tzinfo=UTC))
    assert not window.is_open(datetime(2026, 12, 8, 18, 39, 59, tzinfo=UTC))
    assert not window.is_open(datetime(2026, 12, 9, 0, 50, tzinfo=UTC))      # 06:20 IST
    assert window.is_open(datetime(2026, 12, 9, 0, 10))                       # no zone: IST


def test_a_week_without_a_first_has_seven_windows_less_mondays_hour():
    # Counted minute by minute, apart from the code's own arithmetic: 00:10-06:20 is 370 minutes.
    start = _ist("2026-12-08 00:00")                                          # Tue 8 to Mon 14 Dec
    minutes = [start + timedelta(minutes=m) for m in range(7 * 24 * 60)]
    assert sum(window.is_open(t) for t in minutes) == 7 * 370 - 60


@pytest.mark.parametrize("at, line", [
    ("2026-12-08 09:22", "push window: closed, outside 00:10-06:20 IST; opens Wed 09 Dec 00:10 IST"),
    ("2026-12-09 00:10", "push window: open until Wed 09 Dec 06:20 IST"),
    ("2026-12-14 02:00", "push window: open until Mon 14 Dec 03:00 IST"),
    ("2026-12-14 03:30", "push window: closed, Monday 03:00-04:00 IST (the 03:30 ledger cleanup); "
                         "opens Mon 14 Dec 04:00 IST"),
    ("2026-11-30 07:00", "push window: closed, outside 00:10-06:20 IST; opens Wed 02 Dec 00:10 IST"),
    ("2027-01-01 03:00", "push window: closed, the 1st of the month (the 02:00 scorecard and the "
                         "09:00 monthly forecast); opens Sat 02 Jan 00:10 IST"),
])
def test_the_line_says_why_and_when_it_next_changes(at, line, capsys):
    window.main(["--at", at])
    assert capsys.readouterr().out.strip() == line


def test_an_unreadable_time_is_refused_not_guessed(capsys):
    assert window.main(["--at", "9 Dec 00:10"]) == 2
    assert "cannot read" in capsys.readouterr().out


def test_it_runs_as_the_autopilot_runs_it_from_mains_text_alone(tmp_path):
    source = SCRIPT.read_text(encoding="utf-8")
    for at, code in (("2026-12-09 00:10", 0), ("2026-12-09 06:20", 1)):
        done = subprocess.run([sys.executable, "-I", "-c", source, "--at", at], cwd=tmp_path,
                              capture_output=True, text=True, timeout=60)
        assert done.returncode == code, done.stdout + done.stderr
        assert done.stdout.startswith("push window: ")
    now = subprocess.run([sys.executable, "-I", "-c", source], cwd=tmp_path,
                         capture_output=True, text=True, timeout=60)
    assert now.returncode in (0, 1), now.stdout + now.stderr
