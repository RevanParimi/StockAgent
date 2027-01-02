# DATA-3 resume (2 Jan 2027, autopilot 0102-0533-p18: step 2 is written, documented and replayed; three tests, proof and the suite are left)

Lane: decision path, Opus. Branch **`story/DATA-3-step2`**, tip `9386aa47`; nothing uncommitted. Main's code has not moved since.
**Read** [the receipt](DATA-3-implementation.md), "Step 2, phase 7". The code is right as far as is known: no product change is owed.

## Next
1. Three tests in `test_history_data3.py`, beside `test_the_latest_runs_stay_the_same...` (`:714`). Each compares `latest_runs(TELEMETRY, limit=100)`
   before and after the months have left:
   - `new_runs_last_row`: in December run X writes, run Y writes, X writes again; X still began first.
   - `new_left_last_month`: a run of December asked about again in January; **both** months have left.
   - `new_left_first_month`: two processes at midnight: X's row of January, then Y's row, then X's row of December; both months have left.
   Then `autopilot/runs/DATA-3-step2/mut_p18.sh new_runs_last_row new_left_last_month new_left_first_month`, from the repository's root: all three noticed.
2. Self-review of the whole diff, `proof main..story/DATA-3-step2`, commit, then the suite in the clean copy (`waits_for_run`).
3. A fresh review of the whole diff by a session other than p8, p9, p10, p13, p15, p16, p17, p18 and the finisher. `~/work/data3` is needed until then.

## Leave alone
`_leave_table`, `_closed_months`, `_held`, `_table_history`, `with_rows_that_left`, `_searches`, B-429 (a), the fixes in `52258734`, the watches W2 and W3.

## Ruled out
A symbol's form alone; the check in `run_context` (the shadows pass typed text through `calls_about`); leaving out runs the index names; blanking
text on its way to the bucket.
