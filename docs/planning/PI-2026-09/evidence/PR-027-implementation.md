# PR-027 — implementation receipt

**Status: in progress.** Built and checked; the full suite, the second Opus check and the records of
acceptance are owed. Product diff **uncommitted** on `main`.

**Lane: light** (card: "light for the report; a rule that stops a buy is on the decision path").
Nothing built here buys, sells, sizes or grades: the record is written after the day's trades and
only the weekly scorecard reads it.

## Phase 1: autopilot `1223-0009-p2`, 23 Dec 2026, Sonnet 5.6 (base `0aebce2f`)

Built: `core/portfolio/together.py` (measure, candidate flags, the day's row, the two sentences),
`PortfolioStore.append_together_once`/`load_together`, the pipeline step after the active-share row,
the scorecard block and lines, the map entries, AUTOPILOT_GUIDE, TECHNICAL_DESIGN, testing case
07-AD, PRODUCT_MAP, the M5 module page, `tests/unit/test_together_pr027.py` (25 tests).

Decisions (mine; the card does not fix them):
- 60 daily returns; under 30 leaves a stock out and names it.
- Separate bets = diversification ratio squared, by value (identical 1, unrelated about n).
- A group: average linkage, average correlation 0.5 or more; its share is of total equity.
- Nifty pull: measured stocks' beta, index units at 1, cash at 0.
- A candidate is judged by the group it moves with, not the book's largest group (the card says
  "largest"; a second group passing 40% is the same risk). The row keeps `group_pct` and
  `before_pct`, so another line than 40% can be tested later.
- Constants are in the code, not settings. A side file per user; no setting, no kill switch (a
  failure is caught and logged).

### Opus check of the Sonnet diff (checker, Opus, xhigh; on the first diff)

Verdict: nothing in it can change what is bought, sold, sized, graded or booked. Price read about
3 s and 200 MB at peak, once a run. Seven findings, all acted on:
1. Medium: same-day buys were each measured against the pre-day book, so buys that build a group
   read unflagged. **Fixed:** added in ledger order; ideas after them.
2. Medium: a re-run after a lost record had no buys (in-memory `txns`). **Fixed:** read from the
   ledger.
3. Low-medium: a late run for a past day filed today's book under it. **Fixed** (`_is_past`);
   the same gap in `active_share.write_day` is BACKLOG B-327.
4. Low: the flag followed the largest group. **Fixed** (the candidate's own group).
5. Low: two sentences not quite true (unmeasured candidates dropped; "has moved"). **Fixed.**
6. Low: test gaps (index units, top-up label, one price read, autopilot off, nifty returns).
   **Tests added.**
7. Low: PRODUCT_MAP and the M5 page. **Added.**

Left as is: a price read that raises is tried again for each portfolio (a warning each).

### Results so far

- `test_together_pr027.py`: 25 passed (on the final code). With active share, deploy and weekly
  scorecard files: 464 passed, 2 failures that were the new test's own date, then fixed.
- broad-except guard, `check_kt_docs.py`, map `check.py`: pass.
- **Not run:** the full suite; the Opus check of the fixes.

## Production verification (after acceptance and deploy; rows to add to STATE and milestones.yaml)

- `PR-027-W1`: the first review after the deploy: one row in the primary's
  `holdings_together.jsonl`, `checks` empty, `book.measured` near the holdings held; the next
  Sunday scorecard shows both lines. Fail: no row, or the pipeline's "holdings-together record
  failed" warning.
- `PR-027-R1`: 8 weeks of rows: flagged buys' results beside unflagged, then the owner decides on a
  rule (decision path).
