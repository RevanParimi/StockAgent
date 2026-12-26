# FIX-084 resume (autopilot 1226-1819-p15, 26 Dec 2026)

**State:** built, self-reviewed, its checks passed; `72adcee1` on `story/FIX-084`, which holds `story/FIX-083` (`40bc1892`) and so FIX-075
to 083 and 092. Not pushed, nothing uncommitted. The [receipt](FIX-084.md) says what was measured, built, decided and run.

**Next, in order:**
1. After FIX-083's suite, on `main`: `autopilot.sh suite start 72adcee1`; the `waits_for_run` goes in the STATE row. If a review changed
   an earlier fix first, merge the new `story/FIX-083`, pause the planting (HANDOFF) and run `analysis_data/checks/check_story.sh 084
   <the new 083 commit> tests/unit/test_entry_basis_fix084.py` on the branch again.
2. On a pass: `review_required`; a **fresh** session reviews `git diff 40bc1892..story/FIX-084` from `REVIEW.md`. 1225-1842-p21,
   1225-1849-p22, 1226-1810-p14 and 1226-1819-p15 built it and do not review it.

**Files:** `core/portfolio/entry_basis.py` (new), `sizing.py` (`entry_check`), `autopilot.py`, `exit_shadow.py` (`switch_buy_lands`), `pipeline.py`,
`cases.py` (`price_after_buy`), `explain.py` (`_case_prices_at_add`), `plain_words.py`; `tests/unit/test_entry_basis_fix084.py`,
`tests/conftest.py` (`_no_action_since_a_dive`).

**On acceptance:** a watch `FIX-084-W1`: no review's log has `[entry_basis] no list of corporate actions`, and the first idea with a bonus or
split since its dive is judged by a converted band. None in 61 buys so far: a long deadline.

**Failing tests:** none known.
