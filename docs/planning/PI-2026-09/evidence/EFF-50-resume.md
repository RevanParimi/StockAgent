# EFF-50 resume (after autopilot 1218-1945-p3) — plan changed, driver running

**Done:** part 10 of [EFF-50.md](EFF-50.md): the remaining runs planned again before any run. HARNESS-20's T (today's check) is A's known fault
result, so A's fault runs are out; 39 runs left (15 C fault runs: 7 decision, 8 light; 24 builds), about $343 (estimate), stop **$1,029** built into
`bench_run.py` (`next`/`run` exit 3; checked before every run). Harness `775e754`, `558e373` (committed, not pushed). Three Opus checks, findings fixed.
The pass rule's quality and saving conditions are unchanged; `report` reads A's fault results from `bench-runs/check-results.jsonl`, only if HARNESS-20
finished and passed. One C miss on a fault is final (no rerun: A has no first runs).

**Running:** tmux `-L replay` session `bench-driver`: `python3 -I bench_run.py next --max 6 >> bench-runs/driver.log` (from 18 Dec ~20:25 IST;
first run 014-a C, which a usage limit cut before). It stops by itself at a limit or a harness fault ("stopping; the next call carries on").
No suite and no push beside a driver.

**Next:**
1. From `/home/coder/project/autopilot`: `tail bench-runs/driver.log`, `python3 -I bench_run.py report` and `order`; a row with `excluded` other than
   a usage limit is looked at before another call. Compare `named`/`caught` against `bench-runs/findings/`.
2. When the driver is not running: `tmux -L replay new-session -d -s bench-driver 'python3 -I bench_run.py next --max 6 >> bench-runs/driver.log 2>&1'`.
   Faults first (cheap), then the 24 builds (about $12, 2 to 3 hours each).
3. At the end: `report`, write the verdict (pass rule: step 2 of the receipt) in part 11; HARNESS-22 and the switch are separate.

No StockAgent production.
