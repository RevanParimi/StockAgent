# EFF-50 resume (after autopilot 1218-0848-p2) — hold LIFTED

**Owner, 18 Dec:** "we can start eff-50 after harness 20 works" (CLAUDE.md section 9). HARNESS-20 passed ([receipt](HARNESS-20.md) part 3:
16 of 16 faults both arms, checks 36.2% cheaper). The about $380 estimate (54 runs) is **planned again first**, taking the passed brief
(`checker` + packet) as known: fewer runs, about $380 or less expected; HARNESS-22 adopts it in the phase text.

**Done:** steps 1, 2. Step 3: list, `verify`, driver, 3 counted runs, the plan re-costed (54 runs left), the run copies
now hold the page builds' packages (harness `f2cb7fc`, [EFF-50.md](EFF-50.md) part 9). No live run has reached the grader.

**Next:**
1. Re-plan the remaining runs (the packet as the known brief) and write the new estimate in part 10; stop rule at 3x (HARNESS-4).
2. From `/home/coder/project/autopilot`, no suite and no push beside it, the 014-a pair first (about $6):
   `tmux -L replay new-session -d -s bench-driver 'python3 -I bench_run.py next --max 2 >> bench-runs/driver.log 2>&1'`
   Check `bench-runs/results.jsonl` (`excluded`, `outside`, `prod`, `verdict`, `named`, `caught`) against `bench-runs/findings/`.
3. Then `--max 6` at a time. A usage-limit exclusion stops the driver: start it again after the reset.

No StockAgent production.
