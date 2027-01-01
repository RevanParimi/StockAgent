# DATA-3 resume (2 Jan 2027, autopilot 0102-0519-p16: step 2's second review's fixes are designed, none written)

Lane: decision path, Opus. Branch **`story/DATA-3-step2`**, tip `77639b8c`; nothing uncommitted, no code or test written yet.
**Start at the [build sheet](DATA-3-implementation.md), "Step 2, phase 5"**: six fixes, decided, with the traps. Findings: [the review](DATA-3-review.md).

## Files
`history.py:440-455`, `600-670`; `run_cost.py` `run_report`, `latest_runs`; `log_store.py:131-182`, `599-637`; `offsite.py` `S3Store.get`;
`tests/unit/ops/test_history_data3.py:455-790`, `tests/unit/test_provenance_data4.py:44`, `340-420`.
Tests to start from: `/home/coder/project/autopilot/runs/DATA-3-step2/review2/test_zz_p15_*.py` (they fail today).

## Leave alone (read twice and right)
`_leave_table`, `_closed_months`, `_held`, `_table_history`, `with_rows_that_left`, `_searches`, B-429 (a).

## Ruled out
- A symbol's form alone for finding 2: one typed word or a phone number has it.
- Leaving out the runs the index names (finding 1): the list is then short with fewer than 10 recent runs.
- Blanking text on its way to the bucket: `history()` would answer differently.
- Searching by days round a run; `walk_back` answering None for an old run.

## Next
1. Tests, seen failing; the six fixes; `latest_runs` in the replay (`part2.py`; `review/replay.py judged 4`): no difference.
2. Map and Atlas, guards, `proof main..story/DATA-3-step2`, the suite in the clean copy.
3. A fresh review of the whole diff by a session other than p8, p9, p10, p13, p15, p16 and the fixer. `~/work/data3` is needed until then.
