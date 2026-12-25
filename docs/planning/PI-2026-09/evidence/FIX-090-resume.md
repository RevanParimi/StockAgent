# FIX-090 resume (autopilot 1225-2143-p30, 25 Dec 2026)

**Done:** the design only, as a build sheet with the code to write: [FIX-090.md](FIX-090.md), "Build sheet". No branch, no code, no
test, nothing uncommitted. **Lane changed to decision path:** the loss limit reads `capital_flows`; the reason is in the receipt.

**Decisions:** the share count comes from the ledger's `holding_qty_after`, not NSE's list; the value point stores it (`arrived`);
a change that cannot be told is None, not a guess; stored points are not touched (production has no holding added by hand).

**Files:** `core/portfolio/results.py` (`_arrival_point`, `capital_flows`), `core/portfolio/autopilot.py` (`record_value_point`),
`core/portfolio/loss_limit.py` (`for_run`); templates in `tests/unit/test_portfolio_vs_nifty_sa051.py` and
`test_loss_limit_pr028.py`.

**Next:**
1. `git switch -c story/FIX-090` from main. Write the tests (sheet, 5), then the code (1 to 4), then the documents (6).
2. When no suite runs: the tests on the old code (they must fail) and the new, then those two template files,
   `test_equity_curve_labels.py`, `test_autopilot_executor_switch.py`, `test_autopilot_api.py`, `test_trading_costs_sa048.py`,
   `test_period_view_portui2.py`.
3. `generate.py`, both page builds, `autopilot.sh proof main..HEAD`, guards, full suite, self-review; then `review_required`: a fresh
   session reviews it.
4. FIX-089 also changes `results.py` and FIX-077 the ledger rows of a merged purchase: when they are in main, merge main in, and
   check B-376's second case against FIX-077's `lots`.
