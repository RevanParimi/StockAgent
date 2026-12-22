# PAPER-2 resume (after autopilot 1221-2312-p2, Sonnet)

**Done, outside git in `/home/coder/project/paper/experiment/`:** `live.py` (`run_review` finished, `harden` switches the advisor off with `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`),
`netguard.py`, `tests/test_live.py` (162 tests green); trials A ($0.29) and D ($0.14) clean after the fixes. Receipt: [PAPER-2.md](PAPER-2.md) (both Opus checks).
`AMENDMENT-1-FILED` NOT created yet; no draw.

**Amendment 1b is filed** (the owner's inbox, 22 Dec): on OSF, approved 22 Dec, response `6b29dc7f9812997016e9f752`, text checked by script against
`prereg/AMENDMENT-1b-PASTE.txt` with rule (8), 72 lines, pool list SHA-256 `502c23dc...`. Nothing waits for the owner until amendment 2.
**Models:** opus and sonnet are pinned to 5.6 since 22 Dec, while the card still names Opus 5.5 as judge: record the model ID each pilot review really ran on; amendment 2 names it.

**Exact next step:** (1) a third narrow Opus check (checker, xhigh) of this phase's fixes: `harden` env and deny split, `run_review` limit rule, SIGINT, new tests;
(2) create `experiment/AMENDMENT-1-FILED`; (3) draw the pool with the registered seed, plant, survivor-check; (4) 40 pilot reviews through `expt.drive` with `live.review`
(one run at a time, `take_lock`; watch `runs/killed.jsonl`); (5) amendment 2 draft and PAPER-3's estimate. Known gap: raw sockets pass the regex layers (best effort, say so in the paper).
