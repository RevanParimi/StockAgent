# FIX-090: fresh-session review

**Verdict: accepted at `c4ccceed` (`story/FIX-090`), and the one condition was met: the full suite passed (bcfb59ce, 12,732 and 62 passed); merged as `50a79a05`**. No suite was started: by day the box is the paper's. Two fresh sessions, neither a builder (Opus 5.6 at xhigh, 27 Dec 2026):
autopilot `1227-1332-p13` read the change and its callers and stopped at its context budget with nothing run; `1227-1337-p14` read the whole diff and its callers again, ran the checks and gives the verdict. Lane: decision path (the loss limit,
off today, stops new positions by these figures).

## Input

`git diff fe9d75c9..853d4d63` (sha256 `d34ae53c3b0002e4`, first 16; `core src tests` alone `c80711a2b3d07474`), 14 files, five of them product files. `story/FIX-089` (`fe9d75c9`, with FIX-083 to 088 and `main`) is in it, and `main` has no newer code.
Added by the review: four test cases (`8e948c04`), then the map and both pages made again (`c4ccceed`). No product code changed.

## Contract, and what was traced

- **The rule:** what arrived since the last valuation (deposits, withdrawals, holdings added without cash at the day's close and at the shares they are by then) is no gain. One arithmetic, `results.capital_flows`, gives it to the day's change, "You vs
  the Nifty", the period view, the record page, the weekly scorecard and the loss limit.
- **From the add to the screen,** through the real 16:30 run (sync, executor, valuation): ₹9 L of cash and 1,000 shares at ₹100; 100 shares of June with a 1:1 bonus since are added, ₹1 L at the close of ₹500; the 1,000 close at ₹110. The point
  and `/portfolio/performance` say +1.00% for the day; the same page and the week's scorecard row say 0.91% since the start against a level Nifty. The same when that run sells the added stock.
  The record page was read, not run: it takes the same flows from the same stored points.
- **Whose shares a bonus reaches:** `ex_date > buy date` is `Holding.multiply`'s own rule. The ledger row's time and `applied_at` are both taken under the user's lock, so a purchase merged with a bonus already in has the later time and is not multiplied
  again. A bonus applied before this deploys has no time and is read as already in: right, for the merge multiplied the new shares by it.
- **Sold by hand the day it arrives:** the sale books the bonus first, 200 shares; ₹1 L in, nothing made. The run asks no close for a stock no longer held, so that day shows no "% today" (before: a wrong one).
- **Real charges on:** an added holding costs its own purchase charges that day and nothing more, as SA-048 set it.
- **A day with no valuation, a second run of one day, a renamed stock:** the next valuation holds the purchase; nothing is written twice; no figure where it cannot be told.
- **40 random histories of the reviewer's own,** each purchase followed by itself: ratios 1:1, 1:3, 3:2, 1:10 and 10 to 5, up to four actions on a stock, buy days before, on and after ex-dates, merges, trims, days left out. What arrived is right to
  6 paise and the day's change to 0.0002 points.

## On the copied production books (a script that only reads)

Both copies (1 and 22 Dec; 95 and 109 valuations, 88 and 137 ledger rows): every stored day's change is the same by the new arithmetic, but the one day a deposit came in, which it now reads as under 5%. No holding in them arrived without cash, and
none has had a bonus or a split. Stored points are not rewritten.

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Test | Seven of 17 extra planted faults were missed by the story's own file. Five were gaps: a bonus with no time counted as later, whole shares only, two decimals, only one of two actions counted, a book worth exactly what arrived read as -100%. None is in the code | Four cases added; all five are caught now. The sixth changes no answer (only the point that first holds a purchase is read); the seventh is older code, tested in `test_equity_curve_labels.py` |
| Low | A stock added and sold by hand on one day leaves that day without "% today": the run asks no close for it. The comparison and the limit's later readings have the close | None: no figure is better than a wrong one, and it lasts a day |
| Low | `record_value_point` now reads the whole history and ledger, so a history line that is JSON but no object would cost the day's valuation (counted as `value_point`). One function writes that file, and writes objects | None |
| Low | The two old-purchase cases of B-376 and the past dividends of B-393 are as described: a gain that is none, up to the bonus or the dividends | [BACKLOG](../BACKLOG.md) B-376, B-393; both wait for the first hand add or import |

## Commands and results, 27 Dec 2026, planting paused throughout

- `rev/run1.sh`, `run3.sh`: the reviewer's own 52 cases pass (two failed at first, by mistakes in the test itself); `rev/run2.sh`: the 17 faults on the story's file as built (10 caught); `rev/replay.py`: the copied books.
- `check_story.sh 090 fe9d75c9` on `8e948c04`, map and pages committed as `c4ccceed`: the story's file (55) passes; all 24 planted faults caught (the builder's 19 and these five); 106 test files, 4,244 tests, the map's four browser runs among them; 148 page tests; the eight guards; proof ("FIX-090: fails without the fix, passes with it", 0 not proven).
- **Not run:** the full suite, and no browser look at the Portfolio screen (its code did not change, and it hides an empty figure). Nothing was read in production.

## Acceptance

The card's two points are met: a deposit with no price move says 0%, and the 100 shares of June are ₹1,00,000 of money in. Its care is met: stored points keep their figures (a point without `arrived` is read at the shares typed). The builder saw the first
cases fail on the old code, and `proof` shows it again.

## Production verification

Pending, once merged and deployed: watch `FIX-090-W1` (`rev/acc090.py` writes the records). No holding was ever added by hand, so the first deposit is what shows it; until then the plain days show that every valuation is still written.
