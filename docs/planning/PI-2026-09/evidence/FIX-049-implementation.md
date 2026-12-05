# FIX-049 implementation receipt (in progress, handed over)

Story: [FIX-049](../stories/FIX-049.md), a stock NSE lists no corporate action for still gets its
idea grade. Lane: **decision path** (it changes how a deep dive, a screen candidate and a
plain-model answer are graded); implementation stops at `review_required` for a fresh-session
review. Profit-path step: **measure**.

## Session 1: autopilot `1205-2138-p1` (code-server, Opus 5.5 at xhigh, from 21:38 IST 5 Dec 2026)

Handed over at the context budget (TOKEN-2). Base: `main` at `15c394b`. Work is **uncommitted on
branch `story/FIX-049`** (made from `15c394b`):

- `core/audit/idea_lanes.py`: the rule below (`SILENT_MAX_MOVE`, `LIST_CUT_ROWS`, `ON_CLOSES`,
  `_silent_since`, `_closes_unbroken`, `_closes_note`; `grade_calls` calls them; summary key
  `graded_on_closes`; the module docstring says the rule).
- `core/audit/ideas.py`: `call_coverage`, `LANE_NOUNS`; `horizon_text` names the screen's and the
  bare model's calls without a grade.
- `core/audit/report.py`: `_ideas` adds `lane_coverage` (`screen`, `bare`); `coverage` (dives)
  keeps its shape.
- `tests/unit/test_idea_lanes_fix049.py` (new, 11 tests).

`core/portfolio/exit_shadow.py` is untouched: the exit rule's grading keeps its own rule (card step 3).

### Step 1, measured (read-only, at the owner's standing word, CLAUDE.md section 9)

Production read about 21:55 IST 5 Dec through `railway ssh` (`analysis_data/fix049/probe_ungraded.py`,
`.out`); NSE's per-stock lists read from the build box as the nightly grading reads them, and the
product's own `horizon_in_basis` run on each pair (`classify.py`, `nse_lists.json`,
`classified.json`; all under the git-ignored `analysis_data/fix049/`).

- Store 4,826 rows; panel 550 files, 16 Sep 2024 to 4 Dec 2026; calls: dive 228, bare 40, screen 1,000.
- Matured (reference, horizon) pairs without a grade, against those graded:
  dive 10/30/60/90: 22, 8, 5, 3 against 86, 20, 18, 7; screen 10/30/60/90: 137, 122, 57, 13 against
  623, 478, 303, 107. No bare answer has reached 10 sessions.
- Causes: **dive** 34 pairs (20 stocks) an empty list, 4 (1 stock) a late list; **screen** 319 (43
  stocks) empty, 4 (1 stock) late, 6 (2 stocks) no bar on the horizon day. No other cause. The late
  list is RISHABH's: one dividend row ex 24 Jul 2026, entry 20 Jul.
- Their closes: a bar on every session of every stretch; the largest move 20.0% (SGMART -20.0%,
  EBGNG -19.9%, BETA +18.4%: band days); none over 21%. So the new rule would grade all 361 empty or
  late pairs (dive 38, screen 323) **[inferred from the read; the production watch confirms]**.

### Step 2, the evidence chosen, checked against known actions

The cached market-wide list (`corporate_actions.json`: 4,867 rows, 16 Sep 2024 to 5 Dec 2026, 229
share-count rows) gives 211 equity bonus or split events with a ratio and both closes in the panel.
A close-to-close move of more than 20% on the ex-day catches **203 of 211** (the same 203 at 21%;
at 25%, 200). The 8 missed are bonuses of ratio 1.333 or less: 1:10 (2), 1:5 (1), 1:4 (3), 1:3 (2).
Every split and every bonus of 1:2 or more is caught. NSE's `prev_close` is not used (FIX-034: it
restates nothing).

**The rule (idea lanes only):** when NSE's list is empty, or starts after the entry and holds fewer
than 20 rows (the per-stock list seems cut at its newest 20), the stretch it does not cover (the
entry session to the horizon's, or to the session before the list's first ex-date) is read as
having no bonus or split when the stock has a close on every session in it and none is more than
21% from the one before (NSE's widest band, 20%, plus a tick's rounding: SGMART's band day read
-20.0%). Then the rest of `horizon_in_basis` applies as before (a listed ratio after the list's
start is applied; a demerger, an unread row, the registry still leave it ungraded). Fails closed: a
larger move, a session with no close, or a late list of 20 rows leaves it ungraded
(`no_exit_price`); a session's file not yet on disk keeps it `pending`; an unread list stays
`pending`. **What it cannot see:** a bonus of 1:3 or smaller moves less than the band; the grade
then rests on NSE's empty list being complete. Each such row carries trigger `basis:closes` (appended
last, so the lanes' other triggers keep their places) and a `basis` naming the stretch.

### Tests so far

- `tests/unit/test_idea_lanes_fix049.py`: 11 passed. On the old code (the three modules stashed)
  **9 of 11 fail**; the two that pass on both are fail-closed guards (an unread list waits; the exit
  rule still reads an empty list as lasting).
- Existing idea-lane tests (`test_idea_lanes_pr017.py`, `_pr017_review.py`,
  `test_shadow_shelves_shadow1_review.py`, `test_size_yard_yard1.py`): 61 passed.

### Decisions taken

- 21%, not the price view's 25% mark or its halve/double break: at 25% three more known bonuses are
  missed, and 21% keeps a stock's real band-day fall graded.
- A close on every session, not a comparison across untraded days: none of the 361 pairs lacks one.
- `lane_coverage` beside `coverage`, so the dive figure's shape and its readers stay as they are.

### Next (the finishing session; it self-reviews the whole story diff, AGENTS.md step 4)

1. `git checkout story/FIX-049` (the work is there, uncommitted); read the whole diff.
2. Docs: KT (`docs/TECHNICAL_DESIGN.md`, "Every deep dive graded", the **Prices** bullet) says the
   rule and the report's screen and bare counts; `docs/modules/M11-measurement.md` section 7's row
   and finding 5; BACKLOG B-34 (now FIX-049); check `docs/TEAM_TESTING_GUIDE.md` for an idea-lane case.
3. `python tools/architecture_map/model/generate.py` (a `core/` change), the pages if its guard says
   so, the Atlas if a test asks; focused tests (`tests/unit -k "idea or audit or report"`), the
   project guards, then the full suite through `scripts/ci/guarded_suite.py`.
4. Commit on `story/FIX-049`; diff digest and manifest here; propose the watch `FIX-049-W1` (the next
   night's `no_exit_price` and `graded_on_closes` for the dive and screen lanes after the deploy, and
   a hand check of one newly graded dive against NSE's closes; STATE row and milestones entry in one
   commit); records to `review_required` on `main`.
