# DATA-4 resume (decision path, Opus; autopilot 1231-1130-p15, 31 Dec)

**Product code and its test file are written; both compile; no test was ever run.** All on `story/DATA-4`, `120bb17c`
(31 files, cut from main before CI-1 merged). Nothing uncommitted.
Design: [the build sheet](DATA-4-implementation.md); section 7 says what was built where and what is checked.
p15 read the whole diff and the tests once: no fault found. Reading only.

**Decisions**
- `rationale_hash`, `advice_ref`, `txn_id` and `score_history.run_at` are unchanged.
- An idea shelved before this keeps no run ("" = not known) until its re-dive.
- The watch judges a trade by its verdict, not by `basis`, and reads all of a stock's analyses.
- `versions` is taken out of the four member routes, `/history/{ticker}/latest` included.
- Section 5, item 5 replays the review of 29 Dec on OPS-008's copy of production (its last review is 28 Dec).

**Failing tests:** not known. Expect some of the new file's own stubs to need a correction at the first run.

**Next, in this order**
1. `autopilot.sh suite status` and `pushing`: while one runs, run nothing. `git checkout story/DATA-4`, merge main in.
2. Run `tests/unit/test_provenance_data4.py`, then the tests of each changed file.
3. Item 5: `analysis_data/data4/run.sh main story/DATA-4` (never run; ignored by git, this box only). The control must show 0
   differences and the arms must trade, else the replay proves nothing. It also prints the time of `advice_runs`.
4. Architecture map, living documents, `proof main..story/DATA-4`, self-review, then the suite in the clean copy (not while a
   push waits in its window).
5. No Opus check is owed (Opus builds). Stop at `review_required`: a fresh session reviews it.
