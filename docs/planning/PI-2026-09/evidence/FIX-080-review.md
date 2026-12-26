# FIX-080: fresh-session review

**Verdict: accepted at `deed1bcd`.** The one condition was met: the full suite passed on that commit in its clean copy (11,928 and 62 passed; autopilot `1227-0337-p33` read
the result and merged it into `main` as `9148173a`). No finding blocks it; one low finding is B-385. Reviewed by autopilot `1227-0254-p31`
(Opus 5.6 at xhigh), a **fresh session** that built none of it. An earlier fresh review (`1227-0250-p30`) was cut off before its verdict; its five leads are
answered below, and the diff was read again from the start. Lane: decision path (the price a trade books).

**Closed 27 Dec 2026** as the next lines ask: `autopilot.sh suite result deed1bcd`. On exit 0: merge `story/FIX-080` into `main`, take the watch below into STATE and `milestones.yaml`, set the
story done. On anything else: read why; a change to the story is a new commit, a new suite and a look at that change by a session that did not make it.

## Input verified

- `git diff 8dde0da8..story/FIX-080 | sha256sum` = `460387a7…`, as in the receipt: 24 files, +709 −99, the branch at `fbaf6656`.
- `main` with FIX-079 was then merged in as `deed1bcd`, the reviewed commit. Only four generated map files conflicted; the map and both pages were made again. The code and
  tests are byte for byte the same before and after. The diff from `main` is again 24 files, +709 −99; its sha256 starts `6cd406e9c27d596f`.
- Read in full: the product code's diff, `_fetch_session_close` and its helpers, `close_verifier.py`, `basis_changed` and the list readers under it, `pricing.py`, the price
  history reader, the story's tests, the documents, guide case 07-AL and the map's text. Read in part: the pipeline, the autopilot's buys, the hand add, the file import, the
  screens' marks, the grading's price readers. The generated pages and `model.json` were not read; their generator and guards were run.

## What was checked, and how

Own cases, figures by hand (`analysis_data/fix080/rev/test_rr_fix080.py`, git-ignored, not committed):

- **The card's 1:10 bonus, from the buy to the sync.** ₹66,666.67 to put to work, Monday's close ₹1,000, the bonus ex Tuesday, Yahoo at ₹909.09. With NSE's history or the day's file:
  66 shares at ₹1,000, and 72.6 at ₹909.09 after the sync, still ₹66,000. With neither: no buy, and the cash is untouched. With no bonus listed, Yahoo's ₹1,000 buys the 66.
- **A dividend of ₹8 ex the next day, only Yahoo answering:** booked at ₹1,000, not ₹992, and ₹528 credited once.
- **1,500 random days** (bonuses, splits, rights, demergers, dividends and meetings; Yahoo restating or lagging; NSE's history, the file and the list there or not), against a separate
  statement of the rule. Every result was as stated, and whenever a list answered, a close that was given was the one struck on its own day. 108 were refused.
- **Consumers of the label:** `yfinance` in place of `agree`, for Yahoo's close beside an older NSE row, is read only by the grading of the exit rule, the lanes' shared price basis and the
  results' stored closes; each keeps only NSE's. No trade reads it.
- **21 faults planted one at a time in copies: 19 caught.** The other 2 are the two guards for a close of today (`bar >= today`, `after >= on`): each alone covers the other, so neither can be
  seen from outside. The two misses of the receipt's first 24 are described there the same way.

## The earlier review's leads

| # | Lead | Answer |
|---|---|---|
| 1 | A day-old list that names the change is not heard | Seen in a test: Thursday's close, a bonus ex Friday in Friday evening's list, everything of NSE's down on Monday: Yahoo's 520 for 1,040 stands. **B-385**, low. |
| 2 | One failed ask silences the list for a minute | Seen in a test, with the same result. In B-385; the old purchase date that can cause it is FIX-094. |
| 3 | The file import | One row refused with its reason, the other two imported. |
| 4 | The day's value point | The holding with no close is marked at cost and named in `at_cost`: ₹1,10,000 in all, not ₹62,500. |
| 5 | The receipt's two misses | See the planted faults above. |

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Low | Yahoo's restated close still stands when NSE's history, the day's file and today's list are all missing, though a list one day old names the change (`corporate_action_list._falls_short`), or because another request's ask has just failed or is still running | [BACKLOG](../BACKLOG.md) B-385 |

Noted, no action: if reading a row of NSE's list broke with an error, the error would leave `_fetch_session_close`; the portfolio then skips that stock, which is the safe side. No such row is known.

## Commands and results

`bash analysis_data/fix080/rev/go.sh` on `deed1bcd`, 03:28 to 03:30 IST: own and the story's tests 56 passed; the changed older files with FIX-017's, 037's, 075's, 077's, 078's and 079's, the exit
rule's, the cash deployment's and the audit's 763 passed (exit 1 for the known local holiday file, no test failed); the eight guards pass; proof: "1 fix(es) … 0 not proven" (128 passed with the fix).

**Not exercised:** the full suite (running); live answers of Yahoo and NSE (the builder measured them on 25 and 26 Dec); how often production's `close_source` is `yfinance`.

## Production verification (once live)

Watch `FIX-080-W1`, read-only, first look Fri 15 Jan 2027, deadline Wed 31 Mar 2027: for each reviewed or held stock with a bonus, split or rights issue ex after the deploy, the review of the
session before used NSE's close, or none; no advice row of such a day says `close_source` `yfinance`. Count the log's "only Yahoo has one" and "is Yahoo's alone" lines: more than a few on a day
when NSE answers is a fault. No such ex-date by the deadline: close on the tests and the log. Fail: a FIX card.
