# EFF-50 resume (after autopilot 1217-1020-p6)

**Done:** steps 1, 2. Step 3: list, faults, `verify` (harness `40b8f4d`); the run driver built, 150 tests OK, first Opus check's
findings fixed. No counted run.

**Uncommitted**, harness repo `autopilot/`, branch `main`: `bench_run.py`, `bench_packet.py`, `bench_guard.py`,
`tests/test_bench_run.py` (new), `bench.py`, `.gitignore`. (`tools/` was there before; leave it.)

**Next, in order:**
1. Opus check (fresh subagent, xhigh) of those files: the fixes came after the first check, so it is owed. Fix, test, commit, push.
2. One uncounted trial: `python3 -I bench_run.py run fault 046-a C 1 --check` (background). Watch the first minutes with
   `tmux -L replay capture-pane`; no model call has yet been made through the driver. Also try a `build` with arm A if cheap.
3. The runs: `bench_run.py next --max N` in the background, 24 builds and 48 fault runs plus reruns, over several phases, one
   account for all. Then `report`.

Decisions and the check's table: [EFF-50.md](EFF-50.md), "Step 3, part 4". No StockAgent production; no app push for this.
