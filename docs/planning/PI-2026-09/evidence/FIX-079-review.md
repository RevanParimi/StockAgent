# FIX-079: fresh-session review (not finished, no verdict)

**Status, 27 Dec 2026 01:15 IST:** autopilot `1227-0107-p25` (Opus 5.6 at xhigh), a session that built none of it, read the change and stopped at its
context budget. **Nothing was run on it:** FIX-078's full suite held the box. The next reviewer reads the whole diff again and uses these notes only as leads.

## Input

- `git diff 0adb5c06...story/FIX-079 | sha256sum` = `bcc4eed0…`, as in the receipt: 29 files, +1,326 −128. The branch is at `8dde0da8`; FIX-078's `0adb5c06` is not in it yet.
- Read in full: the product code's diff; `corp_actions.py` from its parser to the sync; `known_actions` and `known_rows_of`; the hand sale, `/performance`, `/buys`, `/record`;
  `session_close`; `buys_view.py`; the Sunday review; `Holding`; the story's 64 test cases. Read as a diff: documents, curated map, older tests. Not read: generated pages, `model.json`.

## By reading: no fault that blocks it

- The sale and the sync book through the same `book_actions`; the sale works on the holding loaded again under the lock, so a sync in between is not booked twice.
- The Sunday review values a copy and never saves the book. `/performance`, `/buys` and `/record` write nothing either.
- Other readers of `adj_qty`, by search: the brief's weights use the stored digest's closes and `period_view` uses cost, the same on either count. The digest and the pipeline
  were not opened: that they use the closes of the review the book was synced to is the receipt's word.

## Leads, to be tried

1. **A list that fails refuses more sales than it must.** `known_rows` gives up on every stock when the whole market's list fails; the sync asks for the stock's own list first. For one
   hand sale that would be one more request. Judge: a finding, or a BACKLOG line.
2. **One holding with a very old or mistyped buy date** (1990, 0205) sets the first day asked for everyone (`min(bought.values())`). If NSE has no row there, every holding is shown as stored,
   and that one's sale is refused for good, though the message says "in a few minutes". Test it beside a normal holding.
   Measured at NSE (read only, `analysis_data/fix079/rev/probe_reach.py`): 24 two-month windows from 1996 to 2022 each gave 4 to 718 rows, in 0.4 to 1.4 s. So a purchase of 2008 can be
   answered, at about 18 requests, and that one sale may take 20 to 35 s (an estimate).
3. **The same dividend worded differently** in the stock's own list and in the whole market's: the key holds the first 40 letters. The sync may read one and the sale the other. Compare the
   two lists for a few stocks at NSE.
4. **A list read at 10:00 answers all day,** also after the 19:00 job stored a newer one with a corrected row.
5. **A code changed by NSE between two holdings' closes:** `known_rows` asks for the code on the newest day, `pending_actions` looks under the code on the holding's own day.
6. **"Every buy" after a bonus and a purchase on the ex-date:** `buys_view._fit` spreads the new shares over both purchases. On `main` before this; check that a backlog line holds it.

## Still owed

`main` with FIX-078 merged into the branch; own examples; planted faults; the story's and the ten changed older test files; `autopilot.sh proof main..story/FIX-079`; the eight guards; the full
suite in its clean copy; verdict; the watch.
