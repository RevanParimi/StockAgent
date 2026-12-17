# EFF-50 resume (after autopilot 1217-0917-p5)

**Done:** steps 1 and 2. Step 3: list, faults, planted copy and `verify`; three Opus checks, their fixes in (harness repo
`40b8f4d`, pushed). `verify` sound for 8 tasks, 16 faults; 25 tests. No bench session run. No check owed on this code.

**Next: the run driver** (in `autopilot/`, the harness repo), with tests and its own Opus check:
- arms A, B, C and the pass rule: [EFF-50.md](EFF-50.md), "Step 3" and step 2's rule; the packet, and the names prompt;
- first check's table there, finding 2: `.stockai` in a copy links to the main checkout (hidden tests, unfaulted code,
  `story/` branches are readable): copy the venv or deny reads, neutral prompt, scan each transcript;
- findings 8 (disagreeing faults run twice more), 9 to 15 (scoring, one commit, `git clean`, FIX-041's conftest fixture,
  fault runs' cost stated, C's check effort xhigh); a fresh copy per planting.

Then the runs: 24 builds, 48 fault runs. No production; no StockAgent push for them.

Read first: `autopilot/bench.py`, `bench_tasks.py`, and `replay.py` lines 130-360 (facts, copy, session start, `watch`).
