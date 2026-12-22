# PR-028 resume (autopilot 1223-0418-p4, 23 Dec 04:30 IST)

**Done:** the design only. No product code, no branch, nothing uncommitted.

**The design:** [PR-028-implementation.md](PR-028-implementation.md), "Build sheet". Build it as written; it answers the
questions below, so they need no second look.

**Decisions:** money in counts at the end of its step (not `vs_nifty`'s formula); the stop ends when half of the fall is
recovered AND the fall is under X; no state stored; one setting `loss_limit_pct`, 0 = record at 10%; the reading is made
before the day's sells; switches, top-ups and index parking are not stopped (tell the owner before it is switched on).

**Files to open** (at `cbbb1f5a`):
- `core/portfolio/deployment.py` 92-141 (Breadth), 171-210 (target, stop_reason)
- `core/portfolio/autopilot.py` 585-620 (`_deploy_idle_cash`), 815-860 (`execute_advice` under the lock), 922-972 (the value point)
- `core/portfolio/results.py` 460-623 (value points, flows), 993-1190 (`build_row`), 1377-1490 (lines), 1662-1744
- `core/portfolio/pipeline.py` 585-632; `digest.py` whole; `digest_text.py` whole; `explain.py` 659-694
- `config.yaml` 690-727; `src/backend/shared/config/settings/base.py` 903-911, 997-1007
- `src/frontend/prototypes/digest-view.jsx` 37-55
- tests to copy from: `tests/unit/test_deploy_idle_cash_sa049.py` 71-190, 1434-1495
- PR-027's commit `cbbb1f5a` shows every document and map file such a story touches

**Failing tests:** none (none written).

**Next step:** `git switch -c story/PR-028`, write `core/portfolio/loss_limit.py` and tests 1 and 2, then the wiring.
After 06:20 IST PAPER-2 goes first.
