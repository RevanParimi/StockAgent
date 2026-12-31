# FIX-104: fresh review. Verdict: ACCEPTED at `49e3d6f0`

31 Dec 2026, autopilot 1231-1002-p7, Opus 5.6. **Fresh session:** it built nothing of FIX-104 (a cloud session did).
**Reviewed:** `git diff 04907ed5 49e3d6f0` (12 files; sha256 `da8cdcd3...28c6b5`), read whole, in a detached worktree, with its card and
the code that calls it. Nothing was merged, fixed or committed on the branch. The full suite and `proof` here belong to the merge.

## The card, point by point

| Done when | Verdict | Shown by |
|---|---|---|
| Each of the 10 weekday holidays is no trading day, with no file and with the six-date file | met | the story's tests; on the old code 29 of its 35 tests fail |
| In the built-in list, merged with the file; weekend dates and the Muhurat evening as in 2026 | met | the 19 dates equal the circular's, exactly (below) |
| A coming year with only fixed dates warns; the job is not `ok` on that fallback | met | the real fetch code, given NSE's answer of 30 Dec (2026 only) and a blocked call: `partial` both times |
| Live before 10 Mar 2027 | open | merge and deploy |

## What was checked independently

- **The dates at their source.** The builder could not reach NSE. I downloaded circular NSE/CMTR/78111 (22 Dec 2026; PDF sha256
  `67179449...f73a`) and read the dates out of it by script: 10 weekday and 9 weekend, each with the right day name. The built-in
  list for 2027 is that set: none missing, none extra.
- **Nothing else moves.** Old and new `is_trading_day` for every day from 2020 to 2031, with three different files: only the
  circular's weekday dates differ.
- **Counting sessions.** After 9 Mar comes 11 Mar; 60 sessions from 31 Dec 2026 end on 31 Mar 2027 (26 Mar before). The monthly F&O expiry
  the code works out does not move in any month of 2027.
- **Stored dates.** Every reader of a horizon (`outcomes`, `ideas`, `idea_lanes`, `exit_shadow`, `results`, `shadow_shelves`) works
  its end out again at each read and stores a grade only once it has matured, so old and new dates cannot disagree there. The one
  stored future date is a forecast's own rows (`generate_forecast.py::_trading_dates`, 30 sessions).
- **`partial` downstream.** The job is not one of `ops.witness.checks`: no ping, no message; `/ops/status` is AMBER for 7 days. Right:
  the job did not get what it was due.

## Findings: none critical, high or medium

All five low ones were reproduced with a test that failed. None touches 2027, whose list is built in. Together they are BACKLOG B-415.

| # | Severity | Where | What happens |
|---|---|---|---|
| F1 | low, new | `calendar_updater.py:284-288` | The file already holds a full 2028 list and NSE fails on 31 Dec: nothing is lost, but the note says "Moveable holidays are missing". It asks only the built-in list, not the merged one |
| F2 | low, new | `nse_calendar.py:184-193` | One date that is not a fixed holiday counts as a full year. If 2028 has the six dates and one election day in the built-in list, there is no warning and the note says "no holiday is missing" |
| F3 | low, new | `nse_calendar.py:176-181` | A current year with no date at all does not warn; only one with fixed dates does. It needs a missed 31 Dec job, and ends at the next start |
| F4 | low, older | `calendar_updater.py:234-239` | An NSE answer of two dates is `ok` and replaces the year's entry |
| F5 | low, older | `calendar_updater.py::_fetch_from_yfinance` | Yahoo's `end` leaves today out, but today is counted as a weekday, so today becomes a holiday in the file. It needs a start with this year missing from the file and NSE down; that date then also silences the warning (F2) |

Nit: the circular names the moveable days, so the code can too: 10 Mar Id-Ul-Fitr, 22 Mar Holi, 26 Mar Good Friday, 15 Apr Shri Ram
Navami, 19 Apr Shri Mahavir Jayanti, 17 May Bakri Id, 16 Jun Muharram.

## For the merge

1. **Aim to be live before 27 Jan 2027, not 10 Mar:** a 30-session forecast issued from that day has a row for 10 Mar, a closed day. The
   monthly run of 1 Feb is the first big one.
2. Merging into main at `fff5c3b4` clashes only in the three generated files (`TREES.md`, `atlas.html`, `model.json`): take either side, run
   `generate.py`, build the Atlas again. Then the full suite and `proof` on the merged commit. A change to the code beyond that needs a new review.
3. Records: B-103 closed; a watch for the production read (10 Mar 2027 is no trading day; M1 section 8, command 5); M1 section 7 says
   "not deployed yet" until it is.

## Commands and results

On `49e3d6f0`, Python 3.13, this box, 31 Dec 10:30 to 10:32 IST, after the story suite of FIX-098 had ended:

- the story's tests: 35 passed; on the three old product files: 29 failed, 6 passed;
- 13 older test files of the calendar, the job records, the start, the status page, forecasts, exits and idea grades: 485 passed;
- my own 12 checks: 7 that must hold passed; 5 suspected faults confirmed (F1 to F5);
- six faults planted (a date left out, a date one day off, the fallback replacing the year, always `ok`, no warning for this year, no
  reload): all caught;
- guards: broad except, KT documents, architecture map, watches, deletions, handoff size, resume files: all pass.

**Not run here:** the full suite (the cloud's: 12,996 and 59 passed on this branch), `check_lock.py` (no dependency changed), the
browser tests, production.
