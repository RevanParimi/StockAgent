# PAPER-2 resume (after autopilot 1221-2312-p2, Sonnet)

**Done, outside git in `/home/coder/project/paper/experiment/`:** `live.py` (`run_review` finished, `harden` switches the advisor off with `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`),
`netguard.py`, `tests/test_live.py` (162 tests green); trials A ($0.29) and D ($0.14) clean after the fixes. Receipt: [PAPER-2.md](PAPER-2.md) (both Opus checks).
`prereg/AMENDMENT-1b-draft.md` and `pool-list-2026-12-21.txt` are ready; OSF version 3 holds the seed only. `AMENDMENT-1-FILED` NOT created; no draw.

**Waits for the owner:** file amendment 1b on OSF (rules 1-8 before any draw; (8) added 22 Dec by PAPER-4, see [its receipt](PAPER-4.md): if the older text is filed, (8) goes in a further amendment). Nothing else of PAPER-2 can start before it; take FIX-068 meanwhile.

**Exact next step once it is filed:** (1) a third narrow Opus check (checker, xhigh) of this phase's fixes: `harden` env and deny split, `run_review` limit rule, SIGINT, new tests;
(2) create `experiment/AMENDMENT-1-FILED`; (3) draw the pool with the registered seed, plant, survivor-check; (4) 40 pilot reviews through `expt.drive` with `live.review`
(one run at a time, `take_lock`; watch `runs/killed.jsonl`); (5) amendment 2 draft and PAPER-3's estimate. Known gap: raw sockets pass the regex layers (best effort, say so in the paper).
