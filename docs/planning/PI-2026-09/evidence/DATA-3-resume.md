# DATA-3 resume (2 Jan 2027, autopilot 0102-0415-p13: step 2's findings are fixed, a fresh review is next)

Lane: decision path, Opus. Branch **`story/DATA-3-step2`**, tip `77639b8c`; nothing uncommitted. What was done and checked:
[build sheet](DATA-3-implementation.md), "Step 2, phase 4". The findings: [the review](DATA-3-review.md), "Step 2, fresh review".

## Done
All three findings, each with tests; replays on the copy show no difference; proof, guards, map and Atlas are in order.

## Next
1. `autopilot.sh suite result 77639b8c`: 0 is a pass. Anything else: read the log it names, fix on the branch, new commit, new suite.
   If main's code moved since (`git diff --name-only 77639b8c...main`, documents left out), merge main and run the suite on that commit.
2. A **fresh review** of `git diff main...story/DATA-3-step2` by a session that built none of step 2 (not p8, p9, p10, p13). It reads the diff itself.
3. Accepted: merge, records, `DATA-3-W2` stays open to 12 Apr. `~/work/data3` is needed until then.

## If changes are requested, leave alone (checked twice)
`_leave_table` and its two tries, `_closed_months`, `_archive_month`'s check, B-429 (a), the documents.

## Decisions
- The index names the month's runs; no day is guessed.
- A part of a month in the table is joined with the bucket by id and time, not refused: readers stay right after a restore.

## Ruled out
- Searching from the run's start to the newest month: right too, but more downloads each month.
- `walk_back` answering None for an old run: another answer than before.
- Moving the learning's files or the full reports: live forecasts read them (B-439).

## Scripts (on the box)
`autopilot/runs/DATA-3-step2/`: `part2.py`, `timing.py`, `mutate_plugin_p13.py`; `review/`: `replay.py` (wants the repository as `wt` beside it),
`test_zz_model_data3s2.py` (runs from `tests/unit/ops/`).
