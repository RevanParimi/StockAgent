# FLOOR-2 — implementation receipt: the active share grows only on measured edge (shadow)

**Story:** [FLOOR-2](../stories/FLOOR-2.md), P1, the owner's decision of 1 Dec 2026 ("approve
the benchmark floor") on [the decision-path audit](../../../audit/2026-12-01-decision-path-audit.md),
gap 2; values from [ATTR-1](ATTR-1.md)'s recommendations R1 to R4 and its
[review](ATTR-1-review.md) (F1: companies only). Profit-path step: **size** (how much of the book
the active picks may hold), in shadow: nothing is bought or sold on it.

**Lane: decision path** (the card's: it sets the share of the book held in stocks against the
index). **Status after this phase: `review_required`.** The next fresh conversation performs the
hard review from `REVIEW.md`; this phase's self-review does not count as it.

## The rule, pre-registered (fixed 1 Dec 2026, before any shadow row exists)

Written before the code, and before any production figure was read for it: no dive grade,
holding or price was read in this phase. Its values are ATTR-1's R1 to R4; where ATTR-1 left a
choice open, the choice is listed under the decisions below.

1. **What it sizes.** The *active share*: the share of the book's total equity held in stocks
   (companies). The rest above the ₹10,000 cash floor sits in the NIFTY 50 ETF (FLOOR-1). The
   target moves between a **floor of 40%** and a **ceiling of 80%**, in **steps of 10 points**,
   and **starts at 40%** (R2).
2. **The picks** (R4, ATTR-1 review F1). Every deep dive the product rated BUY or STRONG BUY at
   or above the shelf's conviction floor: the auditor's `dive` lane (PR-017), "the ideas the
   product would shelve". Companies only, by NSE's listing (an ISIN `INE…`, not a REIT or InvIT
   series): a fund, the index ETF among them, never counts, and a symbol the listing does not
   know is left out. Each is graded **at 30 sessions** from the open of the first session after
   the dive, against the NIFTY 50 over the same days; one value per dive; equally weighted.
3. **The window** (R3). The picks whose 30-session grade matured in the **60 sessions** ending on
   the read day.
4. **The yardsticks** (R1). The NIFTY 50 (each grade's excess) and the size-matched index (the
   figure YARD-1 adds to the same rows; until YARD-1 writes it, it is "not measured").
5. **When it reads** (R3). Once a month: at the **first daily review of each calendar month**
   (IST). The first row ever starts at 40% and counts as its month's read. Between reads the
   target does not move. At most one step a read; a month without a review moves nothing until
   the next.
6. **The step at a read,** in this order, every figure rounded to two places as it is recorded:
   1. **Down** one step (not below 40%) when **fewer than 10** picks are graded in the window
      (no measured edge), or when their **mean excess over the NIFTY 50 is below −1.00 point**.
   2. **Up** one step (not above 80%) when, with at least 10 picks, the **mean and the median
      excess over the NIFTY 50 are both above +1.00 point** and the **mean and the median excess
      over the size-matched index are both above +1.00 point**, every pick in the window
      carrying a size-matched figure.
   3. Otherwise **hold**.
7. **What the book would hold.** The target share of equity in stocks, but never more than the
   market regime's own target (deployment: 80% in calm regimes, 50% in RISK_OFF, none in
   MACRO_CRISIS); the index takes what FLOOR-1's rule allows above it (calm: every rupee above
   the cash floor; RISK_OFF: stocks and the index together at most 50%); cash the rest.
8. **Shadow.** Each review day the target is recorded beside the current one (the regime's
   share) and the book as it is; nothing is traded on it. The weekly scorecard shows what the
   book would have held. Switching it on needs the owner's word after at least four weeks of
   shadow rows (production check `FLOOR-2-S1`).

In plain words: the picks earn a bigger share of the book only when, over the last three months
of graded ideas, they beat both the NIFTY 50 and an index of companies their own size by more
than a point, on the average and on the middle idea; they lose share whenever they trail the
NIFTY 50 by more than a point, or when there are too few graded ideas to tell.

## Phase

- **Implementation** (autopilot `1201-2219-p6`, code-server, Opus 5.5 at xhigh, Tue 1 Dec 2026
  from about 22:19 IST). Baseline **`a28b467`** (`main`). **Revision for review: `d67cbd7`** on
  `story/FLOOR-2` (local only, one commit). Only a fresh review's acceptance merges it.
- **Production:** nothing read, written, pushed, deployed, run or sent. No paid call. Box check
  "nothing new" at the start; the daily health line for 30 Nov was already written. GitHub CI for
  `a1fab4c` (origin/main) was already recorded green in HANDOFF.

## Decisions taken in this phase (routine, listed for the reviewer)

- **D1. The picks are the auditor's `dive` rows** (BUY or STRONG BUY at the shelf's floor,
  `ideas.is_buy_dive`), not the shelf's events ATTR-1 read, nor the book's holdings. They are
  graded nightly in production already, from the open of the first session after the dive (the
  first price anyone could act at; ATTR-1 entered at that session's close), in the entry's price
  basis across bonuses and splits, and they are the scorecard's own "Every deep dive" figures, so
  the owner reads the same numbers in both places. YARD-1 adds its size-matched figure to the same
  rows. The holdings were not used: the rule asks whether the ideas have an edge, and the book
  mixes in sizing and timing (ATTR-1: entries cost nothing measurable, exits were mixed).
- **D2. The window is the 30-session grades that matured in the last 60 sessions.** R3's 60
  sessions are read as the pooling window, 30 sessions as the horizon (ATTR-1's per-screen
  horizon and the scorecard's line). 60-session grades matured in 60 sessions would judge dives
  three to six months old; a month's window alone would chase the size cycle (R3).
- **D3. Asymmetric steps.** Up needs the mean **and** the median ahead of **both** yardsticks
  (ATTR-1 review F3: one stock can carry a mean; SHADOW-1's rule asks the same). Down needs only
  the mean behind the NIFTY 50 (an equal-weight sleeve's money is its mean; R1: "down whenever
  they trail"), or fewer than 10 picks: a share above the floor needs evidence to stay there.
  10, not PR-017's 30: at a few BUY ideas a week (ATTR-1: 1 or 2 shelved a week in September and
  October), 30 in the window would rarely be reached and the rule could never step.
- **D4. The size-matched figure is read, not built.** `size_excess(row)` reads
  `size_excess_pct` from the auditor's row, YARD-1's to write (its card: "FLOOR-2 can read the
  size-matched figure"). The schema is not changed here: the auditor's schema allows no field
  without a writer. Until YARD-1, every read lacks it, so the share cannot step up; a step up
  also needs it on every pick in the window.
- **D5. The first row counts as its month's read** (R2: start at the floor). After a December
  deploy, the first possible step is at the first review of January 2027.
- **D6. Rows only for a portfolio that parks its idle cash** (`parking.active`): only there does
  the rest sit in the index. `portfolio.active_share_shadow` (default on) stops the rows without
  touching parking.
- **D7. A read whose inputs fail writes no row**, and the next review reads again: a failure
  never steps the share. No NSE listing is such a failure (companies cannot be told from funds).
  The auditor's file is read only on a read day (once a month); other days read only the shadow
  file.
- **D8. "What the book would hold" is the target picture**, not a trade plan: stocks at the
  target, never above the regime's own share; the index as FLOOR-1's rule allows above them; no
  regime counts as calm. How a live rule would reach it (stop buying, or sell down) is the
  switch-on story's question.
- **D9. The rule's values are constants in the code, not settings** (PR-018's precedent: a
  setting may never move the rule a result is judged by).
- **D10. The suite runs with the shadow off** unless a test switches it on (`tests/conftest.py`,
  beside FLOOR-1's parking switch): the shadow reads the box's NSE listing cache and the auditor's
  rows. The shipped value is pinned from `config.yaml`.

## What was built (on `story/FLOOR-2`)

| Where | Change |
|---|---|
| `core/portfolio/active_share.py` (new) | The rule (`step`, `read_due`, `rule_for`, `clamp`), the picks and the window (`picks`, `measure`, `window_after`, `size_excess`), the book (`book_split`, `would_hold`), the day's row (`enabled`, `build_row`, `write_day`), the scorecard (`scorecard_block`, `line_text`) |
| `core/portfolio/store.py` | `append_active_share_once` (one row a date, under a lock; a stored row wins), `load_active_share` |
| `core/portfolio/pipeline.py` | After the value point: `active_share.write_day`, non-fatal |
| `core/portfolio/results.py` | `build_row(active_share_rows=)` adds `active_share`; the line "Active share (shadow)"; `weekly_scorecard` passes the stored rows |
| `config.yaml`, `settings/base.py` | `portfolio.active_share_shadow: true` |
| `tests/conftest.py` | The shadow off by default in the suite (D10) |
| `tests/unit/test_active_share_floor2.py` (new) | 41 tests (below) |
| Docs | `AUTOPILOT_GUIDE.md` (section 7's new part, the configuration row), `TECHNICAL_DESIGN.md` (section 6), `PRODUCT_MAP.md` (a row), `TEAM_TESTING_GUIDE.md` (case 07-Z) |
| Architecture map | M5.4 lists `active_share.py`, its setting and logic; store `S.active_share`; `model.json`, `TREES.md`, `index.html`, `atlas.html` regenerated and rebuilt |

## Acceptance and where each is met

| Card acceptance | Where (`tests/unit/test_active_share_floor2.py`; figures worked by hand in each docstring) |
|---|---|
| The rule stated in plain words, pre-registered before any shadow row | This receipt's first section, written before the code; no production figure read in this phase |
| A leading active sleeve grows, within limits | `test_a_leading_sleeve_grows_a_step_a_month_up_to_the_ceiling`: 40 (start), carried twice, then 50, 60, 70, 80, 80 at the first reviews of January to June |
| A trailing one shrinks, within limits | `test_a_trailing_sleeve_shrinks_a_step_a_month_down_to_the_floor`: from 80, 70, 60, 50, 40, 40, though ahead of the size-matched index (R1) |
| Both yardsticks (R1) | `test_ahead_of_the_nifty_on_size_alone_holds`, `test_without_the_size_matched_figure_the_share_cannot_grow` (none, 11 of 12, all 12) |
| The dead band and the median (R3, F3) | `test_the_dead_band_and_the_median`: −1.00 holds, −1.004 recorded −1.00 holds, −1.01 steps down; +1.00 holds; mean +1.01 with median +1.00 holds; one stock carrying the mean holds, on either side |
| Too few picks | `test_too_few_picks_steps_down` (9 picks; none at the floor) |
| Companies only, the window, one value a dive | `test_the_picks_are_buy_dives_at_the_floor_companies_only_in_the_window` (fund, unknown, REIT, a non-number left out and counted; under the floor, NEUTRAL, abstained, 10-session, shelf lane, the window's edge, after the read day left out; the first row of a dive wins), `test_the_index_fund_is_never_a_pick`, `test_without_a_listing_the_window_is_not_read` |
| Read monthly | `test_it_reads_once_a_month_at_the_first_review` (a measure asked only on 4 Jan and 1 Mar; no February review: one step), `test_read_due_and_the_latest_row_before_a_day`, `test_a_stored_target_out_of_range_is_carried_within_limits` |
| What the book would have held | `test_what_the_book_would_hold_in_each_regime` (calm, RISK_OFF at 40 and 60, MACRO_CRISIS, no regime, an unknown label), `test_the_scorecard_shows_the_target_the_book_and_the_last_read` (the line, word for word), `test_the_weekly_scorecard_reads_the_stored_rows` |
| Nothing traded; written once | `test_the_pipeline_writes_one_row_and_trades_the_same_as_without_it` (ledger and value points identical with the shadow on and off; the row's book equals the value point), `test_the_day_is_written_once_and_a_failed_read_waits_for_the_next_review` (a re-run reads nothing), `test_the_store_keeps_the_first_row_of_a_day`, `test_no_row_unless_the_portfolio_parks_and_the_shadow_is_on`, `test_a_failure_in_the_shadow_never_stops_the_run` |
| Property | `test_random_reads_keep_every_limit`: 500 random reads from random stored targets: within 40 and 80, at most one step, up only with 10 or more picks ahead of both on the mean and the median and every pick sized, down only with fewer than 10 or a mean below −1.00; every branch reached |

## Tests [local reproduction]

- **New:** `tests/unit/test_active_share_floor2.py`, **41 tests**, expected figures worked by
  hand from the fixtures (SA-049's harness `_pinned`, FLOOR-1's pipeline book). On the baseline
  the file does not import (`core.portfolio.active_share` is new).
- **Planted bugs:** 31 one-line bugs in `active_share.py` (each constant of the rule, each
  comparison, the median and size conditions, the window's edges, companies only, the first row
  of a dive, the rounding, the floor and ceiling clamps, the monthly read, the carried read date,
  the regime cap, the calm cap, the scorecard's week, the switch), each run against the file:
  the first round caught 28. Of the three survivors, one was a redundant filter (removed: the
  window's check covers it), and two got a test: a re-run reads nothing, and a grade that is not
  a number is left out and counted. Then **30 of 30** caught, and the store's one-row-a-day
  guard removed is caught too.
- **Existing tests near the change** (15 files: the autopilot pipeline and settings, the weekly
  delivery, SA-049, PR-009's exit evidence, FLOOR-1, the portfolio pipeline, settings and store,
  the scorecards of B-12, PR-013 and PR-002, `tests/unit/pipeline`): **614 passed**; with the
  conftest switch, FLOOR-1, SA-049 and PR-002 again: 471 passed.
- **Guards:** broad-except OK (132 grandfathered, none added), deletions OK (44 listed), watches
  OK, docs check errors `[]`, architecture map regenerated and matching; map and Atlas pages
  rebuilt.
- **Full suite** (`scripts/ci/guarded_suite.py`) on `d67cbd7`: **PASS**, 22:39–23:00 IST. Main step 9,080 passed, 5 skipped, 1 xfailed (397 s, peak anon 1,427 MB); browser step 62 passed (875 s, peak anon 1,838 MB, the map's browser suite); no process left behind. Start anon 950 MB, 900 MB between the steps.

## Self-review [code inspection; not the fresh review]

- **Nothing is traded.** `active_share` writes only its own file; it imports no trade path. The
  pipeline test runs the same book with the shadow on and off: identical ledgers and value points.
- **Every limit.** `clamp` bounds a stored target to 40-80 (a non-number reads 40); `step`
  moves at most one step and clamps; the property test checks the bounds and each branch's
  conditions independently of the code's order.
- **The evidence cannot be stretched.** Funds never count (NSE's ISIN), the window is closed at
  the read day, one value a dive, figures rounded to two places before they are compared and as
  they are stored, so the record and the decision agree. No step up without the size-matched
  figure on every pick.
- **Failures.** A read that cannot see the listing writes no row; any other error in the shadow
  is caught in the pipeline and logged, and the run goes on (tested).

## Limits and what the reviewer should look at

- **Until YARD-1 the share cannot step up.** The four weeks of shadow will most likely show 40%
  against the book's current 81% in stocks: that gap is the rule's first message.
- **The measure is of ideas, not of the book.** The book's own entries, exits and sizing are not
  in it (ATTR-1 stage 4 measured them separately).
- **The dives in the first windows are mostly from before 23 Oct** (PR-004, companies only):
  funds there are left out by today's listing; a company delisted since is left out as unknown
  and counted.
- **No counterfactual P&L in the row.** The row holds the book's split and the target's each day;
  `FLOOR-2-S1` can price the difference from the value points at its read.
- **The dives are read from the default user's auditor file for any portfolio** (the grades are
  kept for that user alone, as PR-018 notes); today only `primary` parks.
- **The row is written after the value point, outside the user's lock**: a manual add between the
  two would show in the row's book. Shadow only.
- **The weekly scorecard's new line** reaches the owner's weekly email and the app with the other
  lines.

## Review input

- Baseline `a28b467`, revision `d67cbd7` (`story/FLOOR-2`, local only, one commit).
- `git diff a28b467 d67cbd7 | sha256sum` =
  `22f5210ec7e2295269755f56e543adef2ec7f4ceb3ea47572b5dd4cb2dc224a8` (18 files, +1,226 −23).
- Manifest [FLOOR-2-manifest.json](FLOOR-2-manifest.json) (git blob and SHA-256 per file):
  review-input SHA-256 `430c774419b01a91b686810e8dcfb01e9f2e4ab618708f9cbd10a1be02f95fe0`;
  `kt_manifest.py verify … --rev d67cbd7`: mismatches [].

## Production check (proposed, added with acceptance)

`FLOOR-2-S1`, read-only, after at least four weeks of shadow rows (20 review days from the first
16:30 review after the deploy): from the primary book's `active_share_shadow.jsonl`, the ledger
and the value points, counts and amounts only. Pass: one row per review day; the first row
`start` at 40%; every target within 40% and 80% in steps of 10; a read only at the start or a
month's first review; each read's step re-derived from its recorded measure by the rule above;
no ledger row from the rule; each weekly scorecard since carries the line "Active share
(shadow)". The read prices the difference between the target and the book over the period, and
the owner then decides whether to switch the rule on.
