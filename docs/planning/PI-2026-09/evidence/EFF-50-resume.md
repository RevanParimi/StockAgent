# EFF-50 resume (after autopilot 1217-1251-p8)

**Done:** steps 1, 2. Step 3: list, `verify`, the run driver (harness `c5adb67`, pushed). Counted so far: fault 056-b A
(caught), B (not caught as scored; the fault was fixed, another behaviour changed). C excluded on a usage limit.

**The driver was restarted at the end of p8** (`next --max 6`) and may still be running.

**Next, in order** (from `/home/coder/project/autopilot`):
1. `tmux -L replay ls`. `bench-driver` there: wait for it (a background loop on `bench-runs/driver.log`); no suite and
   no push beside it. Gone: read the log's tail; on a limit or all 6 done, start it again:
   `tmux -L replay new-session -d -s bench-driver 'python3 -I bench_run.py next --max 6 >> bench-runs/driver.log 2>&1'`.
2. New rows (`bench-runs/results.jsonl`): check `excluded`, `outside`, `prod`, `fault_fixed`, and that a decision review
   ended on a verdict. A wrong exclusion or score is a driver fault: test, fix, Opus check.
3. 24 builds and 48 fault runs plus reruns, over several phases. Then `bench_run.py report`.

The pass rule does not change. Detail: [EFF-50.md](EFF-50.md), "Step 3, part 6". No StockAgent production.
