# FIX-075: fresh-session review (the second)

**Verdict: accepted** at `68640118`, merged as `6592f2c6`. No finding. Reviewed by autopilot `1226-2146-p20` (Opus 5.6 at xhigh, Sat 26 Dec
2026, 21:47 to 22:45 IST), a **fresh session** that built none of it. Lane: decision path (what is sold). The first review is below.

## Input verified

- `story/FIX-075` at `9ad2a98c`, then `main` merged in here (`68640118`: records, and five passed watches gone from `milestones.yaml`). The map
  generator changed only its "code inspected" stamp, which was put back, so the pages were not built again. `git diff main...story/FIX-075 |
  sha256sum` = `f79a74dd…` before and after, as the receipt says: 30 files, +1079 −116.
- **Full suite** on `68640118` in its clean copy, 21:49 to 22:34: 11,610 passed, 5 skipped, 1 expected failure; 62 browser tests passed. The merge
  into `main` has the same tree.

## Contract checked

A close is set against a holding's cost only when it is known whether a bonus or split went ex since the buy. Read in full: the code diff, the
sync, both NSE readers, `decide`, `gated_decide`, the pipeline to its value point, the executor, the index sleeve, `level_in_basis`,
`exit_evidence`, `retry_invalidation`, NSE's client call, the story's tests and the changed ones. Read as a diff: the guides, the design, M5, the
curated map. Not read: the generated pages.

- **The first review's three findings are closed.** The whole market's list answers only for a stock it names (`_rows_of`), asked for a year or
  from the first buy, whichever is earlier; the stored list follows the same rule. Its two test gaps now have tests that fail without the code.
- **No other way to a sale.** A TRIM rests on profit, never on a weight, so an unread stock's false value cannot trim another. A weight stops or
  allows a top-up only. Stock trades follow the held advice; the index's units are blocked in the one quote every unit trade reads.
- **An unreadable buy date** holds that position every day, not one. It was so before: `age_days` raises on it and it is not advised.

## Examples worked out here (`analysis_data/fix075/test_rr2_fix075.py`, git-ignored; all 8 pass)

- The card's example with the advisor's **real** signals (the story's tests use stand-ins): silent, HOLD; a bonus, 200 shares at ₹500 and HOLD; no
  action, sold.
- **One book over two days,** NSE silent for every single stock on the first. A stock the market's list does not name (₹900, close ₹91) waits; one
  it gives a bonus gets it; one it names by a meeting alone is sold at a real loss; 100 index units at ₹25 wait. The next day NSE answers: both
  10:1 splits are applied, nothing is sold falsely, and the units sell as 1,000, not 100.
- Two books hold one stock and NSE answers only the second: the first waits, the second sells. The same day run again with an answer: the bonus is
  applied once, nothing is sold. A bonus ex on the review day is applied; one ex the day after is not.

## Findings

None. Known and not this story's: B-362 (a split in words we cannot read), B-380 (an SME stock's own empty answer).

## Tests run here

- The story's file: 52 pass. **29 faults planted** one at a time, 8 of them on the code of session 5: 28 caught. The other is SA-008's `IDENTITY`
  note, which SA-008's own test names (session 5 ran it).
- `autopilot.sh proof main..story/FIX-075`: "proven FIX-075: fails without the fix (1 error), passes with it (223 passed)", 0 not proven. The eight
  guards pass on `68640118`.
- **Not run:** `ui:screens` (the changed words show only on an unread day, which the demo data has not). **Not exercised:** production, and how
  often NSE's reads fail at 16:30, which nobody knows yet.

## Production verification

Watch `FIX-075-W1`, after the deploy that carries `6592f2c6`.

# The first review (26 Dec 2026, `7b3b2e73`)

**Verdict: changes requested** (one finding of medium severity against the story's own rule; two small test gaps). Reviewed by autopilot
`1226-1237-p1` (Opus 5.6 at xhigh, Sat 26 Dec 2026, from 12:37 IST), a **fresh session** that built none of it. Lane: decision path (what
is sold). Nothing merged; no product code changed here.

## Input verified

- `story/FIX-075` at `7b3b2e73`. `git diff main...story/FIX-075 | sha256sum` = `1064eb04…`, as the receipt says. 30 files, +948 −116.
  `main`'s code has not moved since the merge.
- Full suite on that commit in its clean copy, 26 Dec 02:35 to 03:31: 11,602 passed; 62 browser tests passed. Not run again.

## Contract checked

A close is judged against a holding's cost only when it is known whether a bonus or split went ex since the buy. Read in full: the diff of
`core/`, `services/` and `src/`, the sync, both NSE readers, `decide`, `gated_decide`, the pipeline's advice and trading part, the start of the
executor, the index sleeve's sale, `level_in_basis`, `level_after_buy`, `retry_invalidation`, the new tests and the two changed ones. Read
as a diff: the guides, the design, M5, the curated map. Not read: the generated pages.

Holds, for a main-board stock: NSE silent, a bonus after the buy, close ₹520 on a cost of ₹1,000: nothing is sold, the run reads `partial`.
The other holdings still trade. A list that names the bonus applies it once. A failed save, a broken sync and a holding added meanwhile
all wait. An unread day does not clear FIX-073's one-TRIM mark. A renamed stock is safe: NSE lists its old rows under the new code
(LTF, WELSPUNLIV, ADANIENSOL, MOTHERSON, SAMMAANCAP).

## Findings

| # | Severity | Where | What |
|---|---|---|---|
| 1 | **medium, fix here** | `corp_actions.py`, `read(holding, market.get(code, []), covers_from)`; `corporate_action_list.py::_read_span` (`"equities"`) | A stock with no row in the market's list is taken as "no action". That list holds **no fund and no SME stock**: NSE keeps those in its `mf` and `sme` lists. |
| 2 | low, fix here | `test_one_market_read_serves_every_failed_stock` | Its text says a list asked from the newest buy would miss a bonus. It still passes when the code does that (`min` changed to `max`): the fake answers whatever dates are asked, and the buys lie within the 60 days always asked for. |
| 3 | low, fix here | `pipeline.py`, `EvidenceReader(..., actions_unread=unread)` | No test fails when this argument is dropped. It changes the exit record's price level only, no trade. |
| 4 | low, on `main` today, not this story's: [B-380](../BACKLOG.md) | `corporate_events.py::read_corp_actions` | Asked for one SME stock, NSE's default list answers `[]` though the stock had a bonus (ANLON, SHETHJI). So it reads as "no action" on every day, not only a failed one. |

**Finding 1, measured** (NSE, read only, 26 Dec; `analysis_data/fix075/probe*.py`, git-ignored). Five funds with a split since 2019
(NIFTYBEES, BANKBEES, GOLDBEES, HDFCGOLD, MON100): each fund's own list has it, the market's list of those days has none of the five. The
`mf` list has NIFTYBEES's. Of the 23 rows in the `sme` list since 1 Oct 2026, 8 of them a bonus or split, no stock is in the market's list.

**What it costs.** The index units are NIFTYBEES. 100 units at ₹250, a 10:1 split, the close is ₹25; the fund's own list fails and the
market's answers. Through the real sync, pipeline and executor, 100 units are sold for ₹2,500 (they are 1,000 units worth ₹25,000), the run
reads `completed` and names nothing. A held fund or SME stock is sold by the stop the same way. The receipt and guide say the units follow the rule.
The story's own test of the units passes because its market list is silent too.

**Why medium:** it needs a split and a failed read on the same day (NIFTYBEES last split in 2019), and `main` has the same hole today.
**Why not accepted with a follow-up:** the card asks to check what the second source holds and, without one, to let the sale wait; for
units, which the owner's book parks its cash in, this does neither, and the change is small.

## What to change

1. The market's list answers only for a stock it **names**: at least one row, of any kind, in a list asked over a year or more (from the
   earlier of the first such buy and a year before the session). No row at all: unread, and it waits. The stored list by the same rule.
   One rule covers funds and SME stocks, with no need to tell what a holding is. **Its cost:** 2 of the 38 held stocks had no row on 25 Dec, so
   on a day their own list fails they wait too. (Reading `mf` and `sme` as well is the alternative; `mf` has 36 rows a year and whole
   months without one, so an empty answer there cannot be told from a failed one.)
2. Tests: the two cases in `analysis_data/fix075/test_review_fix075.py` (both fail on `7b3b2e73`) go into the story's test file; "no share
   action, a real fall" gets an older row of its own stock; finding 2 with buys more than 60 days apart and a fake that honours the dates;
   finding 3 with the exit record of an unread day.
3. The sentences that say a stock with no row "has fallen for real": TECHNICAL_DESIGN section 6, AUTOPILOT_GUIDE section 4, case 07-AH (c), M5,
   the curated map, `actions_between`'s and `sync_corp_actions`'s own text. Then the map, both pages, proof, guards, suite, and a new fresh review.
4. FIX-076 reads the same stored list for its grades: ask the same question there.

## Tests run here

- The story's file and the nine test files closest to the code: 268 passed (the paper's planting paused meanwhile).
- 21 faults planted one at a time: 18 caught by the story's file. The other three: findings 2 and 3, and a changed `IDENTITY` note, which
  is SA-008's and which SA-008's own tests name (not run against it).
- Reviewer's two cases: both fail, as above.
- **Not run:** `ui:screens` (the changed words show only on an unread day, which the demo data has not), the proof and the guards (session
  4's, same commit). **Not exercised:** production, and how often NSE's reads fail at 16:30, which nobody knows yet.

## Production verification

None yet. On acceptance: watch `FIX-075-W1` (resume file).
