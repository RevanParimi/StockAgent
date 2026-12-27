# FIX-089 resume (autopilot 1225-2129-p29, 25 Dec 2026)

**Done:** built, documented, checked by Opus by reading, findings fixed, map model regenerated. Light lane. On `story/FIX-089`
(from `main` `9713392c`), tip `1c95d6ef`, not pushed, nothing uncommitted. Detail: [FIX-089.md](FIX-089.md).

**Tests run 25 Dec 22:25** (autopilot 1225-2215-p33): both new ones fail on the old code and pass with the fix; the list in step 2 passes.
Results: the receipt.

**Next, when no suite runs, on the branch:**
1. Merge `main` in. `npm ci && npm run build` in `tools/architecture_map/atlas` and `viewer` (the design text changed); commit.
2. Again after the merge, under `tests/unit/`: `test_scorecard_last_session_fix089.py`, `test_weekly_scorecard_pr002.py`,
   `test_scorecard_losses_pr013.py`, `test_deploy_idle_cash_sa049.py`, `test_portfolio_vs_nifty_sa051.py`,
   `test_together_pr027.py`, `test_exit_evidence_pr009.py`, `test_conviction_check_pr018.py`, `test_executable_prices_pr016.py`,
   `test_active_share_floor2.py`, `test_shadow_shelves_shadow1.py`, `test_refusal_cost_pr019.py`, `test_loss_limit_pr028.py`,
   `test_scorecard_gate_b12.py`, `test_size_yard_yard1.py`, `test_delivery_weekly.py`, `test_period_view_portui2.py`.
3. `autopilot.sh proof main..HEAD`.
4. Guards, full suite. Self-review the whole diff, accept, merge to main (FIX-087 and 088 also change the design, the testing
   guide and `model.json`: regenerate and rebuild after a conflict), records, a watch for the receipt's production check
   (`check_watches.py`), delete this file.
