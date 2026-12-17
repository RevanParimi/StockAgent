# EFF-50 resume (after autopilot 1217-0701-p1)

**Done:** step 1, the yardstick: `token_report.py --cost` (harness repo `/home/coder/project/autopilot`, `6f5e13c`, pushed;
`tests/test_eff50.py`; Opus-checked). Baseline and caveats: [EFF-50.md](EFF-50.md), "The baseline".

**Decisions:** loaded = all phase spend / accepted stories; watch reads and several-story phases belong to no story; manual
chats stay outside; the origin split is an estimate.

**Next, step 2 (card [stories/EFF-50.md](../stories/EFF-50.md), point 2; no code needed):**
1. Read the `prove-it` skill; run `python3 -I token_report.py --cost --since "2026-12-07 00:00" --each`.
2. On paper, one bundle from the 147 phases since 7 Dec: who builds and who checks, a prepared packet for the check,
   follow-ups on fixes only, unused tools out of the start, fresh context past about 100K, redesign instead of a third
   round on rule-list code. Price each part from the real call series (`logs/token-split/levers.py`), and say which part
   is the harness and which the model choice.
3. Write the pass rule before any run. If the paper cannot come near 50%, say so and stop the story.

Read first: the card, `logs/token-split/` (`a.py`, `levers.py`, `checks.py`), `evidence/TOKEN-5.md` lines 1-90.
