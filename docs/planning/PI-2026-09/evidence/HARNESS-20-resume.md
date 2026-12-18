# HARNESS-20 resume (autopilot 1218-0743-p1, 18 Dec 2026)

**Done:** owner's go-ahead (inbox 18 Dec) recorded; `check_bench.py` built in the harness (`/home/coder/project/autopilot`, commit `7e3d12e`,
pushed): 32 runs (16 planted faults x arm T today's check / arm K `checker` + packet), grader names the fault, own rows
`bench-runs/check-results.jsonl`, $300 stop, pass rule in `evidence/HARNESS-20.md` part 2 (written before any run). Opus check of
the code: findings fixed, tests first; harness suite 973 passed. Two real trials worked ($3.42).

**The driver runs:** tmux `-L replay` session `check-driver` (`next --max 60`), log `bench-runs/check-driver.log`. It stops after any run
that did not count. No full suite, no push while it runs.

**Next step:** wait for it (Monitor/`until` loop on `tmux -L replay has-session -t check-driver`; do not poll per minute), then
`cd /home/coder/project/autopilot && python3 -I check_bench.py report`. If a run stopped it (an excluded row), read the row in
`check-results.jsonl`, fix the cause with a test failing first, and `python3 -I check_bench.py next --max 60` in tmux again. When
`finished` is true: write the verdict (pass or fail by the rule) into the receipt, part 3, with the figures; if K passes, file the
change of the Opus check's rule text (a separate reviewed step, tell the owner); if it fails, today's check stays. Then HARNESS-20
done (light, accepted in its own session after the Opus check, already read), delete this file, next FIX-067.

**Files:** harness `check_bench.py`, `tests/test_check_bench.py`, `bench_run.py` (build_script `agents`).
