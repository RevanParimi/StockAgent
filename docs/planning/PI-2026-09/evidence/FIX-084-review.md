# FIX-084: fresh-session review

**Verdict: accepted at `d47f3c5b` (`story/FIX-084`), and the one condition was met: the full suite passed (bcfb59ce, 12,732 and 62 passed); merged as `50a79a05`**. No suite was started: by day the box is the paper's. Two fresh sessions, neither a builder:
autopilot `1227-0739-p2` read the change and wrote cases and faults, and stopped at its context budget; `1227-0745-p3` (Opus 5.6 at xhigh, 27 Dec 2026) read the whole diff and its callers again, ran everything and
gives this verdict. Lane: decision path (what is bought).

## Input

`git diff 40bc1892..72adcee1` (sha256 `fa0fc7d666e7551c`, first 16), 23 files. `story/FIX-083` (`bca263f0`, with `main`, FIX-082 and FIX-092) was then taken in as `568bcc99`. Only the map's generated files conflicted, and the story's
product lines are the same before and after (sha256 `d143fa3485125816`). Added by the review: test cases (`1c78d3c6`) and the map made again. No product code changed.

## Contract, and what was traced

- **Every path that opens a position** judges the idea by `EntryBands`: a SWITCH's buy, idle cash, and the exit record's test of a SWITCH. Nothing else in `core`, `services`, `src` or `scripts` compares a stored band with a close.
- **One example from input to the ledger**, by the real pipeline: dived at ₹1,000, a 1:1 bonus ex three sessions ago, close ₹500. The list is read before the lock, the BUY is booked at ₹500, and the case written after it says ₹425
  once, not ₹212.50. With a 1:10 bonus and a close of ₹1,000 there is no BUY, and the reason names both bands.
- **A watchlist BUY's band** is made at each review from the closes its analysis could read. The bonus is divided out once when it went ex after the analysis, not at all when before, and an analysis of the ex day itself is refused.
- **Unknown means no buy:** no list, no ratio, an action on the dive day, an empty own list of a small company. The sale goes first and never waits; the reader never raises.
- **A top-up's words:** price and target are divided by what the holding applied. Nothing else quotes a case's price or target.

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Low | The receipt and B-22 said a bonus NSE lists twice "refuses a buy, never makes one". Measured: a 1:10 bonus listed twice makes the idea buyable from ₹702.48 to ₹842.98, where once is ₹772.73 to ₹927.27, so a close of ₹705 to ₹770 would be bought though the case no longer holds | Both sentences corrected. None of the 231 bonuses and splits in a year's list was listed twice (nor of 80 in the newest): stays B-22 |
| Low | A deep dive on Saturday from a price panel that ends on Thursday, with a bonus ex on Friday: the band is in Thursday's rupees and its day is Saturday, so nothing converts it. Measured: ₹1,000 after a 1:10 bonus is bought. Older than this story; the case's level has it too | [BACKLOG](../BACKLOG.md) B-390 |
| Test | Two of ten extra planted faults were missed by the story's own file: the run not reading the list before the lock when the exit record wrote no row, and the exit record asking for its own idea alone. No trade would differ, only when NSE is asked | Two cases added; both are caught now |
| Test | No case with a watchlist BUY | Four added |

**The builder's questions.** Another path: none found. The case writer's prompt gives the dive's prices under the dive's date: unchanged, and code converts the case's own. One more request to NSE a run, before the lock: acceptable.

## Commands and results, 27 Dec 2026, planting paused

- `rev/go084.sh` on `50fe4dbc`: all passed but one of the reviewer's own cases, whose stored time was UTC and not IST; the case was wrong and is corrected.
- `rev/go084b.sh` on `d47f3c5b`: the story's file (132) and the reviewer's own (11) pass; the reviewer's 10 planted faults and the story's 35 all caught; 112 test files, 4,790 tests; 148 page tests; the eight guards; proof ("FIX-084: fails without the fix, passes with it", 0 not proven).
- **Not run:** the full suite. Nothing was read in production; the builder's figures of 25 Dec stand (0 of 61 opening buys, 2 of 111 ideas).

## Acceptance

Both points of the card are met: 1 (refused as 7.8% above the band's top; the card's 10.0% is measured from the dive's price, the refusal is the same) and 2. A test was seen failing first, and `proof` shows it again.

## Production verification

Pending the merge, the push and the deploy: watch `FIX-084-W1` (`rev/acc084.py` writes it).
