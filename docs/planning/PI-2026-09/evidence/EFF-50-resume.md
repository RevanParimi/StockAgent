# EFF-50 resume (after autopilot 1217-1733-p9)

**Done:** steps 1, 2. Step 3: list, `verify`, the run driver (harness `c5adb67`, pushed). Counted: fault 056-b A (caught),
B (not caught as scored; fault fixed), C (caught). **The driver is stopped** (by p9, not a limit).

**Next, in order:**
1. Re-cost the plan before any run (owner's inbox, 17 Dec; no spreading over weeks, that saves nothing): from the three
   rows in `/home/coder/project/autopilot/bench-runs/results.jsonl` and their transcripts, where the tokens go (calls x
   context, re-reads, review rounds, C's 2.5 h fixes); then cut tokens per trial or runs by design. The pass rule was
   written before any run: a change to the rule, the arms or the list is written down with why before the next run.
   Parity first. An Opus check of any code change.
2. Then restart from `/home/coder/project/autopilot`: `tmux -L replay new-session -d -s bench-driver
   'python3 -I bench_run.py next --max 6 >> bench-runs/driver.log 2>&1'`. No suite and no push beside it. Wait without a
   sleep loop that trips the idle alert (HARNESS-19), or end the phase and leave it running.
3. New rows: check `excluded`, `outside`, `prod`, `fault_fixed`, and that a decision review ended on a verdict.

Detail: [EFF-50.md](EFF-50.md), "Step 3, part 7". No StockAgent production.
