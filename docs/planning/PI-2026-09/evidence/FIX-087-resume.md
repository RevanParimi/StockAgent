# FIX-087 resume (autopilot 1226-1937-p18, 26 Dec 2026)

**State:** built, self-reviewed, its checks passed; `580d7737` on `story/FIX-087`, which holds `story/FIX-086` (`077fa3bc`) and so FIX-075
to 086 and 092. Not pushed, nothing uncommitted. The [receipt](FIX-087.md) says what was measured, built, decided and run.

**Next, in order:**
1. After FIX-086's suite, on `main`: `autopilot.sh suite start 580d7737`; the `waits_for_run` goes in the STATE row. If a review changed an
   earlier fix first, merge the new `story/FIX-086`, pause the planting (HANDOFF) and run `analysis_data/checks/check_story.sh 087
   <the new 086 commit> tests/unit/test_reworded_dividend_fix087.py` on the branch again.
2. On a pass: `review_required`; a **fresh** session reviews `git diff 077fa3bc..story/FIX-087` from `REVIEW.md`. 1225-2109-p27,
   1225-2215-p33 and 1226-1937-p18 built it and do not review it.

**Files:** `core/portfolio/corp_actions.py` (`apply_actions_to_holding`: `listed`, `credited`); `tests/unit/test_reworded_dividend_fix087.py`;
the documents (case 07-AR); the map's generated files.

**On acceptance:** no watch: a rewording may not come for years. Close on the tests and the deploy.

**Failing tests:** none known.
