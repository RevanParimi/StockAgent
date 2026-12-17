# EFF-50 resume (after autopilot 1217-2009-p10)

**Done:** steps 1, 2. Step 3: list, `verify`, driver, 3 counted runs, the plan re-costed and cut (harness `7282ce9`,
pushed; [EFF-50.md](EFF-50.md) "Step 3, part 8"): about $580 to $380, 54 runs left. The 014-a pair was started
(`next --max 2`); C was cut in its fix by the 5-hour limit (to redo), A not run. No live run has reached the grader.

**Next, in order:**
1. See the new path live: the start command of 3 with `--max 2` (the 014-a pair, about $6). Check the rows in
   `/home/coder/project/autopilot/bench-runs/results.jsonl`: `excluded`, `outside`, `prod`, `verdict`, `named`,
   `caught`; read `bench-runs/findings/` against the grade.
2. Before any build run: give a run's copy the Atlas build packages (`tools/architecture_map/atlas/node_modules`;
   without them each arm rebuilds the page by hand, about $1.2-2.4 a session chain; `analysis/bench-cost-2026-12-17.md`
   section 2, untracked, another session's). Test first, Opus check.
3. Then, from `/home/coder/project/autopilot`, no suite and no push beside it:
   `tmux -L replay new-session -d -s bench-driver 'python3 -I bench_run.py next --max 6 >> bench-runs/driver.log 2>&1'`
4. New rows: check as in 1, and `fault_fixed` on light faults.

No StockAgent production.
