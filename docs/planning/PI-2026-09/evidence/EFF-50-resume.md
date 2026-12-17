# EFF-50 resume (after autopilot 1217-2230-p1) — BLOCKED on the owner

**Hold (inbox, 17 Dec):** buy no bench run until the owner has gone over the about $380 estimate in a chat.

**Done:** steps 1, 2. Step 3: list, `verify`, driver, 3 counted runs, the plan re-costed (54 runs left), the run copies
now hold the page builds' packages (harness `f2cb7fc`, [EFF-50.md](EFF-50.md) part 9). No live run has reached the grader.

**Next, after the owner's word:**
1. Settle in the chat: the points at the end of part 9.
2. From `/home/coder/project/autopilot`, no suite and no push beside it, the 014-a pair first (about $6):
   `tmux -L replay new-session -d -s bench-driver 'python3 -I bench_run.py next --max 2 >> bench-runs/driver.log 2>&1'`
   Check `bench-runs/results.jsonl`: `excluded`, `outside`, `prod`, `verdict`, `named`, `caught`; read
   `bench-runs/findings/` against the grade.
3. Then `--max 6` at a time; check as in 2, and `fault_fixed` on light faults.

No StockAgent production.
