# FIX-084 resume (autopilot 1226-1810-p14, 26 Dec 2026)

**State:** built and self-reviewed; `171674bc` on `story/FIX-084`, which holds `story/FIX-083` (`40bc1892`) and so FIX-075 to 083 and 092. Not
pushed, nothing uncommitted. The [receipt](FIX-084.md) says what was measured, built and decided; "Session 3" is the newest part.

**Next, in order:**
1. Its checks, one command, all inputs written (`analysis_data/fix084/`: `mut.py`, `files.txt`, `msg_c.txt`). Pause the planting (HANDOFF), then
   `git checkout story/FIX-084` and, in the background, `analysis_data/checks/check_story.sh 084 40bc1892
   tests/unit/test_entry_basis_fix084.py`. It waits for the box, makes the map and both pages again, commits them and runs the proof. A
   planted fault that is missed gets a case. Then back to main; remove the pause.
2. After FIX-083's suite, on `main`: `autopilot.sh suite start <its last commit>`; the `waits_for_run` goes in the STATE row. If a
   review changed an earlier fix first, merge the new `story/FIX-083` and run step 1 again.
3. On a pass: `review_required`; a **fresh** session reviews `git diff 40bc1892..story/FIX-084` from `REVIEW.md`. 1225-1842-p21,
   1225-1849-p22 and 1226-1810-p14 built it and do not review it.

**Files:** `core/portfolio/entry_basis.py` (new), `sizing.py` (`entry_check`), `autopilot.py`, `exit_shadow.py` (`switch_buy_lands`), `pipeline.py`,
`cases.py` (`price_after_buy`), `explain.py` (`_case_prices_at_add`), `plain_words.py`; `tests/unit/test_entry_basis_fix084.py`,
`tests/conftest.py` (`_no_action_since_a_dive`).

**On acceptance:** a watch `FIX-084-W1`: no review's log has `[entry_basis] no list of corporate actions`, and the first idea with a bonus or
split since its dive is judged by a converted band. None in 61 buys so far: a long deadline.

**Failing tests:** none known; the map's page test needs step 1's build.
