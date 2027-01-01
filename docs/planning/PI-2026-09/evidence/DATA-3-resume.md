# DATA-3 resume (2 Jan 2027, autopilot 0102-0513-p15: step 2's second fresh review asks for changes)

Lane: decision path, Opus. Branch **`story/DATA-3-step2`**, tip `77639b8c`; nothing uncommitted. Findings in full:
[the review](DATA-3-review.md), "Step 2, second fresh review". Design: [build sheet](DATA-3-implementation.md), "Step 2".

## To fix, each with a test seen failing first
1. `scripts/ops/run_cost.py` `latest_runs`: an old run the judge asked about again is listed as started last; the list needs the bucket.
2. **Medium.** `log_store.py` `log_request_attempt`: what a user typed is stored as `ticker` when the stock is not resolved, and goes to the bucket.
   Fix at the writer. Count such rows on production (read only).
3. `DATA-3-W2`: its four outputs are needed before 1 April; an entry of its own, due 20 March (STATE row and `milestones.yaml`).
4. Three documents still say no bucket is configured. 5. A download that breaks off is told as telemetry.db's fault. 6. An unused `ts`.

Tests to start from: `/home/coder/project/autopilot/runs/DATA-3-step2/review2/test_zz_p15_*.py` (copy into `tests/unit/ops/`).

## Leave alone (read twice and right)
`_leave_table`, `_closed_months`, `_held`, `_table_history`, `with_rows_that_left`, `_searches`, B-429 (a).

## Ruled out
- Searching by days round a run; `walk_back` answering None for an old run: other answers than before.
- Blanking the text only on its way to the bucket: `history()` would answer differently.
- Moving the learning's files or the full reports: live forecasts read them (B-439).

## Next
1. Fix on the branch, add `latest_runs` to the replay (`autopilot/runs/DATA-3-step2/part2.py`; `review/replay.py judged 4`): no difference.
2. Map and Atlas if touched, guards, `proof main..story/DATA-3-step2`, the suite in the clean copy.
3. A fresh review of the whole diff by a session other than p8, p9, p10, p13 and the fixer. `~/work/data3` is needed until then.
