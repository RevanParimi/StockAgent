# EFF-50 resume (after autopilot 1217-0730-p3)

**Done:** step 1 (`token_report.py --cost`), step 2 (paper: 30/37/45%, pass rule fixed). Step 3, first part: 8 tasks and
16 faults listed, arms defined ([EFF-50.md](EFF-50.md), "Step 3"); harness repo `bench.py`, `bench_tasks.py`,
`tests/test_bench.py` (12 OK; `bench.py verify` sound for all 8, about 15 min, run it detached). No bench session run.

**Opus check: accept with fixes.** The table "Opus check of the list and code" in EFF-50.md holds 1 to 15; 1 to 8 are
owed before any run. Decided: fault copies carry none of the story's tests (so `cut`, `cut_tests` and their tests go);
disagreeing faults run twice more on both arms.

**Next, in order:**
1. Fix 1, 3 to 7, 11, 12 in the three files; `python3 -m unittest tests.test_bench`; `python3 -I bench.py verify`.
2. A fresh Opus check of that diff (the fixes only).
3. The run driver (arms A, B, C; packet; names; isolation, finding 2; scoring), with tests and its own Opus check.
4. Runs: 24 builds, 48 fault runs. No production, no push.

Read first: `autopilot/bench.py`, `bench_tasks.py`, and `replay.py` lines 190-360 (the session start and `watch`).
An 8 KB leftover `~/bench-verify-vuxa3914` is the owner's to delete (the safety hook refused).
