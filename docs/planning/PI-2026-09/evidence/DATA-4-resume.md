# DATA-4 resume (decision path, Opus; autopilot 1231-1118-p13, 31 Dec)

**All product code is written and compiles; no test exists and none was run** (CI-1's suite held the box).
Design: [the build sheet](DATA-4-implementation.md); its section 7 lists what was built where, and what to check.

**Uncommitted on `main`, 29 files:** 27 changed, 2 new (`core/portfolio/provenance.py`,
`src/backend/shared/pipeline/versions.py`); `git status` lists them, all are DATA-4's. CI-1 touches none, so it can
merge over them: add its files by name, never `git add -A`.

**Decisions**
- An advice's fields are set in `pipeline._say_what_it_rests_on`, after `decide`, just before `append_advice`.
- `rationale_hash`, `advice_ref`, `txn_id` and `score_history.run_at` are unchanged.
- An idea shelved before this keeps no run ("" = not known) until its re-dive.
- The watch judges a trade by its verdict, not by `basis`.

**Failing tests:** none written.

**Next, in this order**
1. `autopilot.sh suite status`: while a suite runs, write but run nothing. Then `git checkout -b story/DATA-4`.
2. Write `tests/unit/test_provenance_data4.py`: section 5 of the sheet, items 1 to 4, and the watch's check. Fixtures to
   reuse: `db` in `test_request_attempts_sa025.py`, `_store` and `_switch` in `test_autopilot_executor_switch.py`, the
   fakes of `test_pipeline_end_to_end` in `test_portfolio_pipeline.py`, `_history` in `test_top_up_needs_buy_fix055.py`.
3. Run them and the tests of each changed file; read the whole diff once, with section 7's list.
4. Item 5 of section 5: a day's data through old and new code.
5. Architecture map, living documents, `proof`, self-review, suite in the clean copy.
6. No Opus check is owed (Opus builds). Stop at `review_required`: a fresh session reviews it.
