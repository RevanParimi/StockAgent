# FIX-086: fresh-session review

**Verdict: accepted at `5981af56` (`story/FIX-086`), and the one condition was met: the full suite passed (bcfb59ce, 12,732 and 62 passed); merged as `50a79a05`**. No suite was started: by day the box is the paper's. Two fresh sessions, neither a builder (Opus 5.6 at xhigh, 27 Dec 2026):
autopilot `1227-0936-p5` read the diff, wrote its own cases and faults, ran nothing and stopped at its context budget; `1227-0943-p6` read the whole diff and the price readers again, ran the checks and gives the verdict. Lane: decision path (the price a hand trade books).

## Input

`git diff 40676850..077fa3bc` (sha256 `b020c2ec00853a45`, first 16), 18 files, one product file (`services/api/routes/portfolio_api.py`). `story/FIX-085` (`bb134a73`, with FIX-083, FIX-084 and `main`) was then taken in as `112ef1ec`. Only
the map's generated files conflicted, and the story's product lines are the same before and after (sha256 `01c3ca23c4bb251c`). Added by the review (`244296f6`): ten test cases and one corrected sentence in the design; then the map and pages made
again. No product code changed.

## Contract, and what was traced

- **The rule:** a sale by hand, and an add or an imported row without a price, book the close of the newest session that has closed (an add: of its buy date), or nothing. Remove, Add holding and the import are the only routes that book a price
  by hand; the autopilot's own trades do not pass through the changed code.
- **The card's case:** at 11:00 the sale is refused (409) before any price is asked for, outside the handler that books the average cost, and no file changes.
- **One trade from the add to its result:** 10 shares added on Wednesday at a typed ₹800; the sale is refused on Friday at 11:00 and at 16:00 with nothing written; at 19:10, the daily file in, it books Friday's ₹900. One buy and one sale in the
  ledger, `reconcile` clean, the closed trade reads +12.5%, and the book is up by the ₹1,000 less both trades' charges. A second removal is a 404.
- **Each mix of the two sources at 16:00:** Yahoo alone with the day, NSE alone with the day: booked. Either one a day behind with the other silent, or another company's price from Yahoo against NSE's older row: refused.
- **Price and share count belong together:** a 1:1 bonus ex Friday. At 08:30 the sale is 10 shares at Thursday's ₹1,000; at 16:00 refused; at 19:10 it is 20 at ₹480.
- **An answer kept from the afternoon:** NSE's answer of 16:00 is kept in the process for the day, so its own row at 18:00 is not seen and the sale waits for the 19:00 file or midnight. It never sells at the older price.
- **A holiday in the week, a weekend, a buy date to come, a file with mixed rows:** each books its own session's close or says which day is missing.
- **The clock:** the 20 test files that trade by hand (1,436 tests) pass at 08:00, 11:00 and 16:00 of a trading day, so none goes red by day only.

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Low | **The daily file vouches for more than the reader reads.** `_daily_file_in` asks only whether the day's file is there; `bhavcopy_session_close` reads the series EQ, BE, BZ, SM and ST. Measured: a REIT (series RR) that closed at ₹900 on Friday, with Yahoo a day behind, is sold at Thursday's ₹1,000 at 19:10. The same on the code before this story. A dive never picks a trust, so it takes one added by hand | [BACKLOG](../BACKLOG.md) B-391; the design's sentence corrected |
| Low | No price at all, or a fault inside the new functions, is still a sale at cost. Older than the story, and what the card describes. The builder asks whether B-373 is enough: yes, nobody sells by hand today (one sale in all) | B-373, unchanged |
| Low | Between 15:30 and NSE's listing, a Yahoo price dated today and within 1% of yesterday's NSE close is booked; it can be the last trade and not the official close. As the 16:30 review does | None: under 1% from a close, for a sale the person asked for then |
| Test | Three of eight extra planted faults were missed by the story's own file: a buy date on a holiday in the week, an add at the weekend without Friday's close, a file's row with a buy date to come. None is in the code | Ten cases added; all eight are caught now |

An add dated in the year 1 is a server error, as before the story; a buy date to come was priced at today's close before, and is now refused.

## Commands and results, 27 Dec 2026, planting paused in each run

- `rev/run.sh` on `d4b70b13`: the reviewer's own 38 cases pass; the 8 faults are all caught with those cases in, 5 of 8 by the story's file alone.
- `rev/go2.sh` on `244296f6`, map and pages committed as `5981af56`: the story's file (49) passes; the reviewer's 8 faults and the builder's 23 all caught by it; the three clocks; 69 test files, 3,393 tests; 148 page tests; the eight guards; proof ("FIX-086: fails without the fix, passes with it", 0 not proven).
- **Not run:** the full suite, and no screen in a browser (no frontend file changed; both screens show the server's `detail`, read in the code). Nothing was read in production.

## Acceptance

The card's one point is met: at 11:00, Yahoo 900 dated today and NSE 1,000 dated yesterday, the sale is refused until the close. Its care is met too: the refusal is raised outside the handler that books the average cost. The builder saw 23 of the
first 37 cases fail on the old code, and `proof` shows it again.

## Production verification

Not applicable once merged: one hand sale in all, at the right close, and no hand add or imported row (the builder's read of both ledgers, 25 Dec), so there is nothing to read. B-373 and B-391 are triggered by the next hand trades (`rev/acc086.py`
writes the records).
