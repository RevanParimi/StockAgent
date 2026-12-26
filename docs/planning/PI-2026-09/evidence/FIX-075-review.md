# FIX-075: fresh-session review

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
