# HARNESS-30 — resume

**Done:** all four parts built, Opus-checked and tested on their own tests. agent-harness committed. StockAgent code
is commit on branch `story/HARNESS-30`; records are on main.

**Owed, in order:** (1) when `flock -n ~/work/q/l true` succeeds: check out `story/HARNESS-30`, `git merge main`,
run `.stockai/bin/python scripts/ci/guarded_suite.py`; (2) merge to main; (3) add watch `HARNESS-30-W1` to STATE
`pending_production_checks` and `config/milestones.yaml`: from 30 Dec, hours per phase waiting for a test run and for
a checker over the next 20 or more phases (before: 0.16 h and 0.10 h, card), and documents-only pushes; (4) mark
done, delete this file.

**Files:** `scripts/docs/phase_brief.py` (`waits_until`, `queue`, `selected`, `queue_part`);
`autopilot/autopilot.sh` (`docs_only`, `docs_wait`, `maybe_push`). Receipt: `evidence/HARNESS-30.md`.
