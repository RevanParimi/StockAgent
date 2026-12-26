# FIX-083 resume (autopilot 1226-1749-p13, 26 Dec 2026)

**State:** built, its checks passed at `40bc1892` on `story/FIX-083` (from `story/FIX-092`, `fe517257`), not pushed, nothing uncommitted. The
[receipt](FIX-083.md) says what was measured, built, decided and checked.

**Next, in order:**
1. After FIX-092's suite, on `main`: `autopilot.sh suite start 40bc1892`; its `waits_for_run` goes in the STATE row. If a review changed FIX-075 to 082 or 092
   first, merge the new `story/FIX-092` and run `analysis_data/checks/check_story.sh 083 <its commit> tests/unit/test_switch_in_a_crisis_fix083.py` again (pause
   the planting, HANDOFF).
2. On a pass: status `review_required`; a **fresh** session reviews `git diff fe517257..story/FIX-083` from `REVIEW.md`; the receipt's "For the reviewer" has
   three questions. 1225-1811-p20 and 1226-1749-p13 built it and do not review it.

**Files:** `core/portfolio/deployment.py` (`switch_closed`), `autopilot.py` (`_execute_buys`), `exit_shadow.py` (`switch_buy_lands`), `pipeline.py`,
`plain_words.py`; `tests/unit/test_switch_in_a_crisis_fix083.py`, `tests/conftest.py` (`_a_calm_day_for_a_switch`).

**On acceptance:** a watch `FIX-083-W1`: the first SWITCH on a day recorded MACRO_CRISIS or without a regime has a SELL, no BUY, and the
reason on its note. No such day in 160 so far, so its deadline has to be long.

**Failing tests:** none known.
