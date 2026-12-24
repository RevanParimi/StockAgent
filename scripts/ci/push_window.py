"""Is it a job-free window to push main? (HARNESS-1; the owner's rule of 17 and 30 Nov 2026)

Every push to main redeploys the app (one deploy took about 27 minutes), so a push must stay clear
of the scheduled jobs (KT section 9). Main is pushed only:

* 00:10-06:20 IST (the project's "safest" window; 06:20 itself is outside it),
* never on the 1st of the month (the 02:00 scorecard and the 09:00 monthly forecast),
* on a Monday not 03:00-04:00 IST (the 03:30 ledger cleanup).

    python scripts/ci/push_window.py                          # now
    python scripts/ci/push_window.py --at "2026-12-09 00:10"  # a time in IST

It prints one line, open and until when, or closed, why, and when it next opens, and exits 0 when
open, 1 when closed, 2 for an --at it cannot read. The clock is read as UTC and turned into IST
here, so a box whose `date` prints UTC under an IST label cannot mislead it. Standard library only
and no file beside it, so it also runs from its text alone (`python3 -I -c`). The autopilot's
runner reads its copy of the rule from `[push]` in `harness.toml` (HARNESS-10); a change to the
rule goes into both.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))     # India keeps no summer time
OPENS, CLOSES = 10, 6 * 60 + 20                    # minutes after midnight, IST
CLEANUP = (3 * 60, 4 * 60)                         # Monday, around the 03:30 ledger cleanup
LOOK_AHEAD = timedelta(days=8)                     # the longest closed stretch is under 2 days


def in_ist(moment: datetime) -> datetime:
    """The moment in IST; a time without a zone is taken as IST already."""
    return moment.replace(tzinfo=IST) if moment.tzinfo is None else moment.astimezone(IST)


def closed_because(moment: datetime) -> str | None:
    """None when main may be pushed at this moment, else the reason it may not."""
    t = in_ist(moment)
    minute = t.hour * 60 + t.minute
    if t.day == 1:
        return "the 1st of the month (the 02:00 scorecard and the 09:00 monthly forecast)"
    if not OPENS <= minute < CLOSES:
        return "outside 00:10-06:20 IST"
    if t.weekday() == 0 and CLEANUP[0] <= minute < CLEANUP[1]:
        return "Monday 03:00-04:00 IST (the 03:30 ledger cleanup)"
    return None


def is_open(moment: datetime) -> bool:
    return closed_because(moment) is None


def next_change(moment: datetime) -> datetime | None:
    """The first whole minute after this moment at which the window opens or closes."""
    t = in_ist(moment).replace(second=0, microsecond=0)
    now_open = is_open(moment)
    step = timedelta(minutes=1)
    end = t + LOOK_AHEAD
    t += step
    while t <= end:
        if is_open(t) != now_open:
            return t
        t += step
    return None


def describe(moment: datetime) -> tuple[bool, str]:
    """(open, the one line to print)."""
    reason = closed_because(moment)
    change = next_change(moment)
    when = f"{change:%a %d %b %H:%M} IST" if change else "not within 8 days"
    if reason is None:
        return True, f"push window: open until {when}"
    return False, f"push window: closed, {reason}; opens {when}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--at", help='a time in IST, "YYYY-MM-DD HH:MM" (default: now)')
    args = parser.parse_args(argv)
    if args.at:
        try:
            moment = datetime.strptime(args.at, "%Y-%m-%d %H:%M").replace(tzinfo=IST)
        except ValueError:
            print(f'push window: cannot read --at {args.at!r}; give "YYYY-MM-DD HH:MM" (IST)')
            return 2
    else:
        moment = datetime.now(timezone.utc)
    is_open_now, line = describe(moment)
    print(line)
    return 0 if is_open_now else 1


if __name__ == "__main__":
    sys.exit(main())
