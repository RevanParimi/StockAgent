# DATA-4 resume (decision path, Opus; autopilot 1231-1123-p14, 31 Dec)

**Product code and its test file are written; both compile; no test was ever run** (CI-1's suite held the box).
Design: [the build sheet](DATA-4-implementation.md); section 7 says what was built where and what is checked.

**Uncommitted on `main`, 31 files:** 28 changed, 3 new (`core/portfolio/provenance.py`,
`src/backend/shared/pipeline/versions.py`, `tests/unit/test_provenance_data4.py`); all in `git status` are DATA-4's.
CI-1 touches none, so it can merge over them: add its files by name, never `git add -A`.

**Decisions**
- `rationale_hash`, `advice_ref`, `txn_id` and `score_history.run_at` are unchanged.
- An idea shelved before this keeps no run ("" = not known) until its re-dive.
- The watch judges a trade by its verdict, not by `basis`, and reads all of a stock's analyses, not the newest 90.
- `/history/{ticker}/latest` sent the whole stored report: `versions` is now taken out there too.

**Failing tests:** not known. Expect some of the new file's own stubs to need a correction at the first run.

**Next, in this order**
1. `autopilot.sh suite status`: while a suite runs, run nothing. Then `git checkout -b story/DATA-4`.
2. Run `tests/unit/test_provenance_data4.py`, then the tests of each changed file; read the whole diff once.
3. Time `provenance.advice_runs` on a stock with 90 large rows.
4. Section 5, item 5: a day's data through old and new code (which copy: not settled; `analysis_data/` has 1.3 GB, one
   folder per story; `_pipeline_world` in `test_deploy_idle_cash_sa049.py` runs a day with no network).
5. Architecture map, living documents, `proof`, self-review, suite in the clean copy (not while a push waits in its window).
6. No Opus check is owed (Opus builds). Stop at `review_required`: a fresh session reviews it.
