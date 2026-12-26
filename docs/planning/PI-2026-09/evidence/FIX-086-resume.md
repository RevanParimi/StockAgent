# FIX-086 resume (autopilot 1226-1850-p17, 26 Dec 2026)

**State:** built, self-reviewed, its checks passed; `077fa3bc` on `story/FIX-086`, which holds `story/FIX-085` (`40676850`) and so FIX-075
to 085 and 092. Not pushed, nothing uncommitted. The [receipt](FIX-086.md) says what was measured, built, decided and run.

**Next, in order:**
1. After FIX-085's suite, on `main`: `autopilot.sh suite start 077fa3bc`; the `waits_for_run` goes in the STATE row. If a review changed an
   earlier fix first, merge the new `story/FIX-085`, pause the planting (HANDOFF) and run `analysis_data/checks/check_story.sh 086
   <the new 085 commit> tests/unit/test_hand_trade_close_fix086.py` on the branch again.
2. On a pass: `review_required`; a **fresh** session reviews `git diff 40676850..story/FIX-086` from `REVIEW.md`. 1225-1941-p24,
   1225-1950-p25 and 1226-1850-p17 built it and do not review it.

**Files:** `services/api/routes/portfolio_api.py` (`_daily_file_in`, `_newest_close`, `_sale_close`, `_entry_close` and their callers);
`tests/unit/test_hand_trade_close_fix086.py`, five older test files with the clock pinned; the documents (case 07-AQ); the map's generated files.

**On acceptance:** no watch: production has one hand sale in all. After the deploy, case 07-AQ in a test account.

**Failing tests:** none known.
