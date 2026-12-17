# EFF-50 resume (after autopilot 1217-0816-p4)

**Done:** steps 1 and 2. Step 3: list and `verify` built, first Opus check's fixes in (harness repo `8ad9eec`, pushed);
`verify` sound for 8 tasks, 16 faults. No bench session run. Detail: [EFF-50.md](EFF-50.md), "Step 3, part 2".

**Next, in order:**
1. Fix 1 to 6 of the "Second Opus check" table (014-b's docstring is in `bench_tasks.py`, the rest in `bench.py` and
   `tests/test_bench.py`); `python3 -m unittest tests.test_bench`; `python3 -I bench.py verify` (all 8; about 50 min,
   run it in the background and wait on its notification).
2. A fresh Opus check of that diff (owed: it changes code after the last check).
3. The run driver (arms A, B, C; packet; names; isolation, first check's finding 2: `.stockai` links to the main
   checkout; scoring, findings 8, 9, 13, 14), with tests and its own Opus check. Fresh copy per planting.
4. Runs: 24 builds, 48 fault runs. No production, no push of StockAgent for them.

Read first: `autopilot/bench.py`, `bench_tasks.py`, and `replay.py` lines 190-360 (session start and `watch`).
An 8 KB leftover `~/bench-verify-vuxa3914` is the owner's to delete (the safety hook refused).
