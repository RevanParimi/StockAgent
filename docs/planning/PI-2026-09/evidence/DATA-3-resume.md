# DATA-3 resume (2 Jan 2027, autopilot 0102-0236-p9: step 2's code is built, handed over at the context budget)

Lane: decision path, then a fresh review. Branch **`story/DATA-3-step2`** (base `73beb1c9`): `b2a73d6d` (B-429 a), `3b0c9bb5` (the table's
archive). Nothing uncommitted. Detail: [build sheet](DATA-3-implementation.md), its last two sections.

**Built:** `services/data/stores/history.py` (`Moved.is_table`, "a table's rows", `_archive_table`, `_leave_table`, `_table_history`,
`rows_that_left`, `_night`), `scripts/ops/run_cost.py` `_rows_of`, `core/portfolio/provenance.py` `_searches`, `deletions_allowlist.txt`.
Tests: "step 2" in `tests/unit/ops/test_history_data3.py`, 14 cases; seen failing first. With three neighbouring files: 156 passed.

**Not done:** the replay, the timing, documents, map, Atlas, `proof` of `3b0c9bb5`, self-review, the suite.

## Next, in order

1. If it is 4 Jan or later, read `DATA-3-W1` first; a fault in step 1 goes before this.
2. `git switch story/DATA-3-step2`, merge main.
3. The replay on `~/work/data3/copy/restored` (`~/work/data3/part.py` shows how; copy `telemetry.db` too): history, all 390 runs in `run_cost`,
   `walk_back`, the daily figures, before and after the nights of 1 Apr and 1 May 2027. One difference stops the story.
4. Time `_leave_table` on 130,000 rows and read the write-ahead log's size after it: a writer waits at most 5 s, then loses its row.
5. Documents: the sheet's "With it" (B-431 included), `log_store.py`'s "No retention cap", `store_classes.py` `TABLES` and its "(step 2)" lines;
   BACKLOG: B-429 (a) fixed, (b)'s new trigger, one entry for the learning's files.
6. Map, Atlas, guards, self-review of `main...story/DATA-3-step2`, `proof`, the suite in the clean copy, then `review_required`.
