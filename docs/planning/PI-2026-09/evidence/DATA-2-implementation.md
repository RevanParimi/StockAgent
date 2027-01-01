# DATA-2 implementation (light lane with a fresh review; [accepted 1 Jan](DATA-2-review.md))

**Commit:** `71aaa784` on `story/DATA-2`, base `3a65e2ab`. Built in phase 6 of `0101-0846-p6` and finished for review in
phase 7 of `0101-0854-p7` (both Sonnet). Not merged, not pushed, not live.

**Self-review before the Opus check, fixed with tests seen failing first:** a trade is dated by when it was recorded
(a manual buy may carry an old `date`); an advice day stays open 7 days; the command refuses `days` under 1.

**Checks on `71aaa784`:** proof `proven DATA-2: fails without the change, passes with it (24 passed)`; guards OK
(three replaced derived rows listed in DELETIONS.md); Atlas logic 65/65. Full suite: **not run to its end**.
**Production, read only (1 Jan 08:59, CLAUDE.md section 9):** each card over the real rows: 18 stores understood 100%
(`page_times` is new), no label holds a stock name, about 4 s and 19 MB. Output: `analysis_data/data2/probe-1.txt`.
Small tests and Atlas builds ran beside a PAPER-3 review before its pause rule was read; the pause was then used for
under 3 minutes (09:15:57 to 09:18:38) to start the suite.

## Opus check of `71aaa784` (1 Jan, reading only): changes needed. None fixed yet.

1. **High.** `metrics_bridge.py` `OPEN_DAYS` result 140 is too short: ideas are graded to 180 sessions and IPOs to 252
   from listing (about 370 days), so late grades are never counted. Make it about 450 days and test it exceeds every
   `audit.*horizons_td`; correct the card's "140".
2. **High.** Rows with no readable date are given to the previous row's day: after a log renames its date field, later
   days close at zero. Charge trailing undated rows to every day after the last dated one, so those stay open. In
   `_console`, yield `{"day": ...}` for an unmatched dated line.
3. **High.** `page_timing.py`: the 60 s limit is looked at only when another request comes, so an idle worker's rows
   arrive after their day closed. Flush on a timer (`loop.call_later`). Remove `MAX_HELD` (never reached).
4. **Medium.** "Closed" reads as safe to remove. Say everywhere (store docstring, DELETIONS.md, check action, DATA-3's
   card): only a day closed, known and fully understood; ledger and result files never. Show unread rows in the command.
5. **Medium.** `note_run` is outside the `try`, and the check reads only the newest `ran_on`: a run that stops part way
   reads "satisfied". Guard it per source; the check names every card whose `ran_on` is older or missing.
6. **Low.** A NaN or Infinity value stops its source for good: treat it as not understood.
7. **Low.** An undated first line is carried to the first open day; a failure in `record` would fail the request; an NSE
   holiday reads "0 rows, usually N" and raises a notice (use `nse_calendar.is_trading_day` in `not_known`).

**Tests it asks for:** a second night over a telemetry table with a 01:00 IST row, and one for the console; the write is
off the request thread; `WRONG_GRADES` is filtered; the route template through an included router.

## Phase 8 (1 Jan, autopilot 0101-0921-p8, Sonnet): the findings fixed

- **`15c488c5`, the seven above.** 14 new tests seen failing first, 43 passed after. Result days stay open 450 days; a row
  with no date counts against every day it may belong to; page times also go out on a timer; "closed, known and fully
  understood" said in the store, the check, DELETIONS.md and DATA-3's card; each card's run checked; NaN, NSE holiday and
  recorder faults handled. 1,356 related tests and Atlas logic 65/65 passed. Proof: proven. Its suite was stopped for the fixes below.
- **Second Opus check (`15c488c5`, reading only): changes needed**, one medium, five low.
- **`1ac0513a`** fixes F1 (a low day is named 30 days, not for ever; subjects say the kind of fault, so a failure is told at
  once), F2 (a table row with no readable time is read), F5 (a message line with another day's date is no record) and F6
  (empty sources named). Five tests seen failing first, 48 passed. Proof `proven DATA-2`; guards OK; Atlas logic 65/65.
- **Third pass (the same checker, the delta only): no changes needed**, assuming the suite passes. Left: D1, D2, F3, F4
  (BACKLOG B-429, B-430).
- **Full suite:** passed on `1ac0513a` in the clean copy, 10:07-10:34 (13,354 passed, browser 59).
- **Box:** the paper's run was paused for tests about 09:25-09:56 and 10:05-10:07.
