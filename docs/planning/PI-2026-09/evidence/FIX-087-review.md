# FIX-087: fresh-session review (cut off before its verdict)

**No verdict yet.** Autopilot `1227-1010-p7` (Opus 5.6 at xhigh, 27 Dec 2026), a fresh session that built none of it, read the change, measured the rule on NSE's saved lists and stopped at its context budget. **No test, planted
fault, guard, page build or proof was run:** the runner's push test had the box. The next reviewer, also not a builder, reads the diff again, runs the checks and gives the verdict; what follows is only leads. Lane: decision path
(the ledger's money).

## Input

`git diff 077fa3bc..580d7737` (sha256 `644904b64e1e1392`, first 16), 10 files; one product file, `core/portfolio/corp_actions.py` (20 lines). `story/FIX-086` (`5981af56`) is now taken in: `bb6cb084`, then `6926c4a1` (the design names the
revision). Only the map's four generated files conflicted; the story's product, test and document lines are the same before and after. **The map and both pages are not made again yet:** `check_story.sh` does it and commits them.

## Read so far, and nothing found that blocks

- **The rule sits where all three ways meet.** The evening sync, the screens' copy and a hand sale all credit through `apply_actions_to_holding`; no other code credits a dividend. A failed read that falls back to the whole market's list
  goes the same way, so two lists that word one dividend differently make one credit.
- **A row refused by its date** (before the buy, or still to come) is not counted as a credit, so an older purchase merged in later still gets its dividend.
- **A new ticker** keeps the credits and the buy date; the rule does not read the ticker.
- **The documents** (design, guide, case 07-AR, CODEBASE) say what the code does.

## Measured on NSE's saved lists (scripts that only read, not tests)

| Question | Old code | New code |
|---|---|---|
| One holding of each stock, whole list in one sync (three lists: 193, 1,976 and 1,675 stocks): dividends credited | 2,685 · 3,891 · 3,608 | the same, stock by stock: **nothing is withheld** |
| The same list first without NSE's "(... Revised)" marks, then with them: credited again | 78 | **0** |
| 180 stocks, synced at each ex-date with the words changed at random: right total | 1 | 179; the last, GAIL at Rs 0.885, is my script's rounding |
| The copied production book (review of 22 Dec) against its own list: booked again | 0 | 0 |

The receipt's claims hold in these lists: 97 marked rows in the one long list (the receipt's 101 come from ten reads), each the only dividend of its day, the last on 25 Oct 2018. No day has one amount in two rows of different words, and none has two
amounts under one key.

## Leads for the next reviewer

1. **One key, two amounts.** The key is the first 40 characters, and "Annual General Meeting / Final Dividend - " is longer. If NSE listed two such rows for one day at Rs 5 and Rs 6, `listed` keeps only the last amount: Rs 6 is
   credited, where the old code credited Rs 5, and the log says wrongly that Rs 5 was credited already. One is lost either way. By reading, low: no such day in the lists. My measuring case prints it.
2. **B-374 could name one more way:** NSE moves the ex-date after the credit. "(Date Revised)" is on five rows of the long list; whether it was the ex-date that moved, they do not say.
3. **A failed save, then new words** leaves two ledger rows and one credit (the receipt says so; it was so before). My case prints it with the ledger check's answer.
4. **Amounts close together** (Rs 2.25 and Rs 2.40), a bonus between two wordings, shares bought later, a book without cash and two syncs at once are in no test of the story's file. Mine have them, with nine planted faults;
   keep in the story's file those that catch what it misses.

## Ready to run (git-ignored, on this box only; none of it has run)

1. `bash analysis_data/fix087/rev/run1.sh`, once `autopilot.sh pushing` says no push is running: pauses the paper's planting, runs my cases (`test_rr_fix087.py`) and the nine faults (`mut2.py`) on the story's file alone and with my
   cases. The files parse, and each fault's text is found once in the branch. **It leaves the pause on** (`paper/experiment/planting.pause`): `run2.sh` takes it out; if you stop between the two, remove it by hand.
2. Put the useful cases in the story's file, commit on `story/FIX-087`, stay on that branch, then `bash analysis_data/fix087/rev/run2.sh`: the faults again and `check_story.sh` (the builder's 13 faults, map, pages, 137 test files, guards, proof).
3. After acceptance and tonight's suite: `analysis_data/fix087/rev/acc087.py`, as [FIX-086's steps](FIX-086-resume.md) say (not yet tried on a copy). `lists.py` and `replay.py` repeat the measurements.
