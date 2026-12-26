# FIX-083 resume (autopilot 1225-1811-p20, 25 Dec 2026)

**Done:** built, self-reviewed, documented; map regenerated. On `story/FIX-083`, not pushed: `affa20f6`. From `main` at `f3a31136`; it
needs no other story. Nothing uncommitted. What was measured and built, and the points for the reviewer: [FIX-083.md](FIX-083.md).

**Decided:** the executor refuses the buy (the advice stays a SWITCH); MACRO_CRISIS and no recorded regime only.

**Files (on the branch):** `core/portfolio/deployment.py` (`switch_closed`), `autopilot.py` (`_execute_buys`), `exit_shadow.py`
(`switch_buy_lands`), `pipeline.py`, `plain_words.py`; `tests/unit/test_switch_in_a_crisis_fix083.py`, `tests/conftest.py`
(`_a_calm_day_for_a_switch`), one test of `test_deploy_idle_cash_sa049.py`; `docs/TECHNICAL_DESIGN.md`, `CODEBASE.md`,
`docs/AUTOPILOT_GUIDE.md`, M4 and M5 in `docs/modules/`, `docs/TEAM_TESTING_GUIDE.md` (case 07-AN); the map's curated M04, M05,
`atlas/M4.yaml`, `atlas/M5.yaml`.

**Failing tests:** the map's page checks will fail until step 1 is done: the Atlas embeds the technical design. The full suite has not run.

**Next, in the queue's turn, after FIX-082 (pause the planting first, HANDOFF):**
1. Merge `main` in. Tried against the other branches: no conflict in code, only in documents and the map's generated files (07-AF to
   07-AM of the testing guide come before 07-AN). Run `generate.py`, then build both pages (`npm ci && npm run build` in `viewer` and in
   `atlas`); commit.
2. Proof, guards, full suite. 3. A fresh review (decision path).

**On acceptance:** a watch `FIX-083-W1`: the first SWITCH on a day recorded MACRO_CRISIS or without a regime has a SELL, no BUY, and the
reason on its note. No such day in 160 so far, so its deadline has to be long.
