# FIX-087: fresh-session review

**Verdict: accepted at `89086266` (`story/FIX-087`), and the one condition was met: the full suite passed (bcfb59ce, 12,732 and 62 passed); merged as `50a79a05`**. No suite was started: by day the box is the paper's. Two fresh sessions, neither a builder (Opus 5.6 at xhigh, 27 Dec 2026):
autopilot `1227-1010-p7` read the change, measured the rule on NSE's saved lists, took in `story/FIX-086` and stopped at its context budget with no check run; `1227-1019-p8` read the whole diff and its callers again, ran the checks and gives the
verdict. Lane: decision path (the ledger's money).

## Input

`git diff 077fa3bc..580d7737` (sha256 `644904b64e1e1392`, first 16), 10 files, one product file (`core/portfolio/corp_actions.py`, 20 lines). `story/FIX-086` (`5981af56`, with FIX-083 to 085 and `main`) was then taken in (`bb6cb084`, `6926c4a1`). Only the
map's generated files conflicted, and the story's product lines are the same before and after (sha256 `3f5c6c12251c2776`). Added by the review: seven test cases (`ad6849c0`), then the map and both pages made again (`89086266`). No product code changed.

## Contract, and what was traced

- **The rule:** for one ex-date and one amount, a holding is credited as many dividends as NSE lists rows for; the words do not count. The evening sync, the screens' copy and a hand sale all credit through `apply_actions_to_holding`, and no other code
  credits a dividend.
- **One dividend from the row to the sale:** 1,000 shares at ₹1,000. ₹5 ex Wednesday: ₹5,000. New words and a 1:1 bonus on Thursday: 2,000 shares at ₹500, nothing more. New words again, then sold by hand at Friday's ₹520: a gain of ₹45,000,
  one dividend and one sale in the ledger, the cash right to the paisa, `reconcile` clean.
- **Two of one amount** (a final and a special of ₹5): two credits, in any order, also when the first is reworded before the second is listed.
- **Two lists, one dividend:** the stock's own list fails and the whole market's words it differently: one credit.
- **More than one purchase:** shares bought after the dividend do not open it again; an older purchase merged in later gets its dividend once, on its own shares.
- **Two syncs at once** that read two wordings: one credit, by the lock and the fresh load. **A book without cash**, and **two books with different histories**: one each.
- **A new ticker** keeps the holding's credits and buy date (`_successor_holding`), and the rule does not read the ticker.

## Measured on NSE's saved lists (scripts that only read)

| Question | Old code | New code |
|---|---|---|
| One holding of each stock, whole list in one sync (193, 1,976 and 1,675 stocks): dividends credited | 2,685 · 3,891 · 3,608 | the same, stock by stock: **nothing is withheld** |
| The same list first without NSE's "(... Revised)" marks, then with them: credited again | 78 | **0** |
| 180 stocks, synced at each ex-date with the words changed at random: right total | 1 | 179; the last is the script's own rounding (Rs 0.885) |
| The copied production book (review of 22 Dec) against its own list: booked again | 0 | 0 |

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Test | Seven of nine extra planted faults were missed by the story's own file: amounts compared to the rupee, to one or to two decimals; the rule left out after a bonus, or for a holding bought on several days; a row from before the buy, or one still to come, counted as a credit. None is in the code | Seven cases added; all nine are caught now |
| Low | **One key, two amounts.** A row's key is the first 40 characters of its words. Two rows of one day that differ only after that, at ₹5 and ₹6, make one credit: ₹6 now, ₹5 before. One is lost either way, and the log wrongly says the ₹5 was credited already. No such day in the lists | [BACKLOG](../BACKLOG.md) B-392 |
| Low | A credited dividend whose ex-date NSE moves is credited again, like one whose amount changes. Five rows of the long list say "(Date Revised)"; they do not say which date | B-374, widened |
| Low | A save that fails after the ledger row is written, then new words: two rows, one credit, and `reconcile` says "drift". The same before the story, and the receipt says so | None: it takes a failed save and a rewording on one dividend, and the check names it |

If NSE listed the old row beside the revised one, both would be credited, as before. None of its marked rows is listed so.

## Commands and results, 27 Dec 2026, planting paused throughout

- `rev/run3.sh` on `ad6849c0`: the reviewer's own 15 cases pass; the nine faults against the story's file as built (2 caught) and with the cases added (9 caught).
- `check_story.sh 087 story/FIX-086` on it, map and pages committed as `89086266`: the story's file (33) passes; the builder's 13 faults all caught; 137 test files, 5,422 tests; 148 page tests; the eight guards; proof ("FIX-087: fails without the fix,
  passes with it", 0 not proven).
- **Not run:** the full suite, and no browser (no screen's code changed). Nothing was read in production.

## Acceptance

The card's one point is met: "Dividend - Rs 5" and then "Interim Dividend - Rs 5" make one credit, and two amounts on one ex-date make two. Its care is met too: a final and a special of one amount are two rows, so two credits. The builder saw 19 of the
first 24 cases fail on the old code, and `proof` shows it again.

## Production verification

Not applicable once merged: four dividends in both books, none credited twice (the builder's read, 25 Dec), and NSE has marked none as revised in our lists since 2018, so there is nothing to read. B-374 and B-392 hold what is left (`rev/acc087.py` writes
the records).
