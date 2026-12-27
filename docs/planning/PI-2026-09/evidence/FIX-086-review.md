# FIX-086: fresh-session review (cut off before its verdict)

**No verdict yet.** Autopilot `1227-0936-p5` (Opus 5.6 at xhigh, 27 Dec 2026), a fresh session that built none of it, read the change and stopped at its context budget. **Nothing was run:** no test, planted fault,
guard, page build or proof. The next reviewer, also not a builder, reads the diff again, runs the checks and gives the verdict; what follows is only leads. Lane: decision path (the price a hand trade books).

## Input

`git diff 40676850..077fa3bc` (sha256 `b020c2ec00853a45`, first 16), 18 files; one product file, `services/api/routes/portfolio_api.py`. `story/FIX-085` has moved to `bb134a73` since and is not in the branch yet: a trial merge
conflicts only in the map's four generated files.

## Read so far, and nothing found that blocks

- **The card's case:** at 11:00 the sale is refused before a price is asked for, outside the handler that books the average cost. A refusal writes nothing.
- **Every hand trade:** Remove, Add holding and the CSV import are the only routes that book a price by hand, and all three use the new rule. The autopilot's own trades do not pass through it.
- **The clock:** one moment is read for each trade. From midnight to 09:00 the newest closed session is the day before's, and its actions (a bonus, a split) are counted to that day, so price and share count belong together.
- **The screens:** both show the server's `detail` as it is (`portfolio.jsx`, the add window and Remove); no frontend file changed.
- **The changed older tests** set a clock, or put Friday's daily file in place, where the new rule needs one. No expected figure changed.

## Leads for the next reviewer

1. **The daily file vouches for more than the reader reads.** `_daily_file_in` asks only whether the day's file is there; `bhavcopy_session_close` reads only the series EQ, BE, BZ, SM and ST. A REIT trades as RR, and NSE's history is
   asked for EQ alone, so it has none. If Yahoo is a day behind, the file is in and holds the REIT's trade, yet the older close is booked. The design's sentence ("holds no trade of the stock") says more than the code does.
   By reading, low: it needs such a trust held and Yahoo late, and it is no worse than before. My measuring case prints it. If it holds: a BACKLOG entry (the file vouches only when it has no traded row of the stock in any
   series) and the sentence corrected.
2. **NSE's answer is kept in the process for the day.** After an ask at 16:00, NSE's own row at 18:00 is not seen: the sale waits for the 19:00 file or midnight. Safe; my case checks that it never sells at the older price.
3. **B-373** (no price at all is still a sale at cost) is older than this story and what the card describes. I read nothing in the story that makes it more likely.
4. By reading, the story's file has no holiday inside a week, no add at a weekend while Friday's close is missing, and no file row with a buy date to come. Mine do, each with a planted fault; keep the useful ones in the story's file.
5. **Tests that read the machine's clock** would go red by day only. `clocks.sh` runs every file that trades by hand at 08:00, 11:00 and 16:00 of a trading day; run it on the merged branch (it does not take the box's lock itself).

## Ready to run

`SESSION=<your link> bash analysis_data/fix086/rev/run.sh` pauses the planting and removes the pause after. `go086.sh` merges `story/FIX-085`, runs my cases (`test_rr_fix086.py`) and 8 planted faults (`mut2.py`), then
`check_story.sh` with the builder's 23. It does not run `clocks.sh`. **None of it has run:** the files parse and each fault's text is found once in the branch, no more. Git-ignored, on this box only.
