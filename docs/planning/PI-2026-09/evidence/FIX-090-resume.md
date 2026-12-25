# FIX-090 resume (autopilot 1225-2151-p31, 25 Dec 2026)

**Done:** built from the sheet, tests and four documents written. Decision path. On `story/FIX-090` (from `main` `87853d69`), tip
`6b433e89`, not pushed, nothing uncommitted. Detail: [FIX-090.md](FIX-090.md).

**NOT done: no test has run, not even to see them fail** (FIX-073's suite held the box). Map model and pages not regenerated.

**Next, when no suite runs, on the branch:**
1. Merge `main` in. `tests/unit/test_money_in_is_not_a_gain_fix090.py` on the new code; a failure may be the test's own (never run).
2. `python tools/architecture_map/model/generate.py`; `npm ci && npm run build` in `tools/architecture_map/atlas` and `viewer` (the
   design text changed); commit.
3. Under `tests/unit/`: `test_portfolio_vs_nifty_sa051.py`, `test_loss_limit_pr028.py`, `test_equity_curve_labels.py`,
   `test_autopilot_executor_switch.py`, `test_autopilot_api.py`, `test_autopilot_wave1.py`, `test_trading_costs_sa048.py`,
   `test_period_view_portui2.py`, `test_deploy_idle_cash_sa049.py`, `test_park_idle_cash_floor1.py`, `test_autopilot_pipeline.py`.
4. `autopilot.sh proof main..HEAD` (the old code must fail the new tests), guards, full suite.
5. Self-review the whole diff, then `review_required`: a fresh session reviews it.
6. FIX-089 also changes `results.py`, FIX-077 the ledger rows of a merged purchase: when they are in main, merge main in, and check
   B-376's second case against FIX-077's `lots`.

**Code:** `core/portfolio/results.py` (`arrived_shares`, `capital_flows`, `money_in`), `autopilot.py` (`record_value_point`),
`loss_limit.py` (`for_run`).
