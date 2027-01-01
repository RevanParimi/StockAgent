# DATA-3 resume (2 Jan 2027, autopilot 0102-0403-p12: step 2's fresh review asks for changes)

Lane: decision path, Opus. Branch **`story/DATA-3-step2`**, tip `7f3988ce`; nothing uncommitted. Findings in full:
[the review](DATA-3-review.md), "Step 2, fresh review". Design: [build sheet](DATA-3-implementation.md), "Step 2".

## To fix, each with a test seen failing first
1. **Medium.** `services/data/stores/history.py:638` `rows_that_left` (callers `scripts/ops/run_cost.py:88` `_rows_of`,
   `core/portfolio/provenance.py:84` `_searches`) searches a day either side of one time; the reason judge uses a run's id again weeks later.
   Suggested: the month's run ids in its manifest (`_archive_month`, `_archive_table`), no day at all.
2. **Low.** `history.py:246` `_in_table` trusts the first id: half a month put back reads as the whole. Raise, or join by id.
3. **Five tests missing** (the code is right): named in the review's finding 3.

Tests to start from: `/home/coder/project/autopilot/runs/DATA-3-step2/review/test_zz_*.py` (copy into `tests/unit/ops/`).

## Leave alone (checked and right)
The archive, `_leave_table` and its two tries, `_closed_months`, `_table_history`, B-429 (a), the documents, `DATA-3-W2`.

## Ruled out
- `walk_back` answering None for an old run: another answer than before. Counting after the delete: same transaction.
- Moving the learning's files or the full reports: live forecasts read them (B-439).

## Next
1. Merge main into the branch (HARNESS-41 changed code), fix, update the build sheet and TECHNICAL_DESIGN "Run logs by month" if the manifest changes.
2. `proof main..story/DATA-3-step2`, the replay (`part2.py`, and `review/replay.py judged 4`: no difference), the suite in the clean copy.
3. A new fresh review of the whole diff. `~/work/data3` is needed until then.
