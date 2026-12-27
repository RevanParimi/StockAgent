# FIX-084: fresh-session review (cut off before its verdict)

**No verdict yet.** Autopilot `1227-0739-p2` (Opus 5.6 at xhigh, 27 Dec 2026), a fresh session that built none of it, read the change and stopped at its context budget. **Nothing was run:** no test, planted fault,
guard, page build or proof. The next reviewer, also not a builder, reads the diff again, runs the checks and gives the verdict; what follows is only leads. Lane: decision path (what is bought).

## Input

`git diff 40bc1892..72adcee1` (sha256 `fa0fc7d666e7551c`, first 16), 23 files. `story/FIX-083` has moved to `bca263f0` since and is not in the branch yet: a trial merge conflicts only in the map's four generated files.

## Read so far, and nothing found that blocks

- **Every path that opens a position:** a SWITCH's buy, idle cash, and the exit record's test of a SWITCH go through `EntryBands`. Nothing else in `core`, `services`, `src` or `scripts` compares a stored band with a close.
- **The band's own day.** A deep dive's band and day are written together, a re-dive's too. A watchlist BUY's band is made again at each review, from closes in the rupees of its analysis: a bonus after it is divided out
  once, one before it not again. Read in the code; my cases check it.
- **Unknown means no buy:** no list, no ratio, an action on the dive day, an empty own list of a small company. The sale is made first and never waits.
- **A top-up's words:** the case's price and target are in the buy day's rupees, and `price_after_buy` divides by what the holding applied. Nothing else quotes a case's price or target in words.

## Leads for the next reviewer

1. **The receipt and B-22 say a bonus NSE lists twice "refuses a buy, never makes one". By arithmetic that is not so.** A 1:10 bonus counted twice lowers the level from ₹772.73 to ₹702.48, and a close
   between them, such as ₹750, would be bought though the case no longer holds. Never seen in NSE's lists; low. My last case prints it. If it holds, correct the sentence in both places.
2. **A price panel that lacks its last session:** a dive on Saturday from Thursday's close, with a bonus ex on Friday, keeps a band in the old rupees with a later day, and is not converted. I saw no check for it in `discovery`.
   Older than this story, and the case's level has it too. Confirm, then a BACKLOG entry.
3. The builder's question on one more request to NSE: one a run, before the lock, beside the sync's own. I saw no objection.
4. The story's file has no case with a watchlist BUY, a re-dived idea, a review caught up late, or a switch when the exit record wrote no row. Mine do; keep the useful ones in the story's file.

## Ready to run

`SESSION=<your link> bash analysis_data/fix084/rev/go084.sh`, with the planting paused (HANDOFF) and the pause removed after. It merges `story/FIX-083`, runs my cases (`test_rr_fix084.py`) and 10 planted faults (`mut2.py`),
then `check_story.sh`. **None of it has run:** the files parse and each fault's text is found once in the branch, no more. Git-ignored, on this box only.
