# DATA-3 resume (2 Jan 2027, autopilot 0102-0526-p17: step 2's fixes are written; documents, watch, map, replay and suite left)

Lane: decision path, Opus. Branch **`story/DATA-3-step2`**, tip `52258734`, main merged in; nothing uncommitted. Its map tests fail until step 2 below.
**Read** [the receipt](DATA-3-implementation.md), "Step 2, phase 6" (what is done, where it differs) and "phase 5", points 3 and 4.

## Files
Done: `log_store.py` `_listed_ticker`; `bhavcopy.py` `is_listed`; `history.py` `runs_that_left`, `_archive_table`; `run_cost.py` `latest_runs`,
`_report`; `offsite.py` `_body`; tests in `test_history_data3.py:705-820`, `test_provenance_data4.py`.
To change: `config/milestones.yaml:791`, STATE `DATA-3-W2`; `LEGAL_AND_COMPLIANCE.md:97`, `ARCHITECTURE.md:198`, `TECHNICAL_DESIGN.md:164`, `6742-6765`
("Run logs by month", "Accounts"); `curated/production.yaml`, last entry.

## Leave alone
`_leave_table`, `_closed_months`, `_held`, `_table_history`, `with_rows_that_left`, `_searches`, B-429 (a), and the four fixes in `52258734`.

## Ruled out
A symbol's form alone; the check in `run_context` (the shadows pass typed text through `calls_about`); leaving out runs the index names; blanking
text on its way to the bucket.

## Next
1. `DATA-3-W3` and the documents. 2. `generate.py`, the Atlas, guards.
3. `latest_runs` in the replays (`autopilot/runs/DATA-3-step2/part2.py` plain, straddle; `review/replay.py judged 4`): no difference.
4. Self-review of the whole diff, `proof main..story/DATA-3-step2`, the suite in the clean copy.
5. A fresh review of the whole diff by a session other than p8, p9, p10, p13, p15, p16, p17 and the finisher. `~/work/data3` is needed until then.
