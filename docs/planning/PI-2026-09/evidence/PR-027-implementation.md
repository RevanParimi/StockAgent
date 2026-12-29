# PR-027 — implementation receipt

**Status: done, 23 Dec 2026.** Accepted without a fresh-session review (light lane). Built in autopilot
`1223-0009-p2`, finished and accepted in `1223-0114-p3`; push pending (00:10-06:20 window).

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

## Phase 2: autopilot `1223-0114-p3`, 23 Dec 2026, Sonnet 5.6

Self-reviewed the whole story diff (nothing found), then a second Opus 5.6 check (xhigh) of the fixes.

**It confirmed, by running the pipeline with the record on, off and raising, that every other portfolio
file is identical**, on a buying day and on a day with a sell; and the bets, groups and Nifty figures
matched an independent calculation over 200 random books. Fixes 1 to 6 held. Its seven further
findings (none high or medium):
1. Low-medium: a week's last session is reviewed on the next trading day, after that Sunday's report,
   so no report named its candidates. **Fixed** (`after`: each report starts after the previous week's
   last row).
2. Low: a stock sold that day was recorded as an idea candidate. **Fixed.**
3. Low: ideas were tried for a book the autopilot cannot buy for. **Fixed** (the executor's three
   conditions).
4. Low: the tests did not pin linkage, the 0.5 line, the bets weighting, the NSE code or parts of the
   wiring. **Tests added** (33 in the file); 13 deliberate breaks of the code, all caught.
5. Low: two stale texts (module docstring, M5 file table). **Fixed.**
6. Low, latent: `_is_past` sees a past day only when something later is on file. Added to B-327.
7. Low, latent: slow on very large books. B-328.

**Third pass, on these fixes: no real defect** (22 breaks, all caught; 591 tests in the map, scorecard
and active-share files pass). Left as is: when the previous week has no `together` block (the first
report, or a skipped Sunday) the report starts on Monday, so the Friday before it is not named; the raw
rows keep it, so the 8-week read is unaffected.

### Results

- `test_together_pr027.py`: 33 passed. broad-except guard, `check_kt_docs.py`, map `check.py`: pass.
- The first full suite failed 13 older pipeline tests (`test_analysis_time_fix024`,
  `test_idea_supply_pr004`): the new step's Nifty read reached Yahoo, which the suite refuses. A
  `conftest.py` stub answers it, as for the market cap read; the Opus check read that change (no real
  defect; production's read is once a run, after the trades, and a failure only leaves the figure
  empty) and asked for two tests of the stored `nifty_move`, added (35 in the file) and read by it.
- **Full suite on the accepted code** (23 Dec, 02:20-03:16 IST): main step **10,953 passed**, 5
  skipped, 1 xfailed; browser step 61 passed, **1 failed**:
  `test_architecture_map_browser_suite`, the load flake of B-83. It passed in the run an hour before
  and alone on the same tree (612 s; its 25 browser checks and 83 logic checks all pass). The
  runner runs the suite again before the push.

## Production verification (after acceptance and deploy; rows to add to STATE and milestones.yaml)

- `PR-027-W1`: the first review after the deploy: one row in the primary's
  `holdings_together.jsonl`, `checks` empty, `book.measured` near the holdings held, `nifty_move` a number; the next
  Sunday scorecard shows both lines. Fail: no row, or the pipeline's "holdings-together record
  failed" warning.
- `PR-027-R1`: 8 weeks of rows: flagged buys' results beside unflagged, then the owner decides on a
  rule (decision path).

## Production: `PR-027-W1` passed (30 Dec 2026)

Autopilot 1230-0101-p9, read-only. one holdings_together row for each review day 22, 23, 24 and 28 Dec, checks empty, 25 of 25 holdings measured, nifty_move 0.61 to 0.63; the 27 Dec scorecard shows 'Moving together' and 'Moves with the Nifty'; no 'holdings-together record failed' since 25 Dec.
