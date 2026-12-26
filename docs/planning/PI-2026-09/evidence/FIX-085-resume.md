# FIX-085 resume (autopilot 1226-1836-p16, 26 Dec 2026)

**State:** built, self-reviewed, its checks passed; `40676850` on `story/FIX-085`, which holds `story/FIX-084` (`72adcee1`) and so FIX-075
to 084 and 092. Not pushed, nothing uncommitted. The [receipt](FIX-085.md) says what was measured, built, decided and run.

**Next, in order:**
1. After FIX-084's suite, on `main`: `autopilot.sh suite start 40676850`; the `waits_for_run` goes in the STATE row. If a review changed an
   earlier fix first, merge the new `story/FIX-084`, pause the planting (HANDOFF) and run `analysis_data/checks/check_story.sh 085
   <the new 084 commit> tests/unit/test_import_sector_fix085.py` on the branch again.
2. On a pass: `review_required`; a **fresh** session reviews `git diff 72adcee1..story/FIX-085` from `REVIEW.md`. 1225-1912-p23 and
   1226-1836-p16 built it and do not review it.

**Files:** `src/backend/sectors/registry.py` (`key_for`), `core/portfolio/store.py` (`import_csv`), `services/api/routes/portfolio_api.py`
(`_resolve_sector`); `tests/unit/test_import_sector_fix085.py`; `docs/AUTOPILOT_GUIDE.md`, `CODEBASE.md`, `README.md`,
`docs/TEAM_TESTING_GUIDE.md` (case 07-AP); the map's generated files.

**On acceptance:** no watch: production has no imported row to read. Close on the tests and the deploy.

**Failing tests:** none known.
