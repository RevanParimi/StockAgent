# EFF-50 resume (after autopilot 1217-1045-p7)

**Done:** steps 1, 2. Step 3: list, faults, `verify`, the run driver (harness `188124b`, pushed; two Opus checks; 162 tests).
One uncounted trial (light, arm C) ran end to end: 8 min, $1.60, fault caught. No counted run.

**Next, in order** (from `/home/coder/project/autopilot`):
1. Start the runs, one account for all (the first counted run fixes it; the trial was on a):
   `tmux -L replay new-session -d -s bench-driver 'python3 -I bench_run.py next --max 6 >> bench-runs/driver.log 2>&1'`.
   `bench_run.py order` lists what is done. No suite and no push beside it; check `tmux -L replay ls` first.
2. After the first counted rows (`bench-runs/results.jsonl`): check `excluded`, `refused`, `outside`, and for the first
   decision-lane run that the review ended on a verdict. A wrong exclusion is a driver fault: test, fix, Opus check.
3. 24 builds and 48 fault runs plus reruns, over several phases. Then `bench_run.py report`.

Decisions, checks, the trial: [EFF-50.md](EFF-50.md), "Step 3, part 4" and "part 5". No StockAgent production; no app push.
