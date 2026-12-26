# FIX-088 resume (autopilot 1225-2117-p28, 25 Dec 2026)

**Done:** built, documented, checked by Opus by reading; map model regenerated. Light lane. On `story/FIX-088` (from `main`
`2e11b8d4`), tip `b755d5af`, not pushed, nothing uncommitted. Detail: [FIX-088.md](FIX-088.md).

**Tests run 25 Dec 22:25** (autopilot 1225-2215-p33): the new ones fail on the old code and pass with the fix; the list in step 2 passes, of the
node screens only the brief's cases. Results: the receipt.

**Next, when no suite runs, on the branch:**
1. Merge `main` in. `npm ci && npm run build` in `tools/architecture_map/atlas` and `viewer` (the design text changed); commit.
2. Again after the merge: `tests/unit/test_brief_gain_fix088.py`, `test_delivery_brief.py`, `test_role_bench_pr012.py`, `test_portfolio_pipeline.py`,
   `test_portfolio_digest_text.py`, `test_chat_brief_tool.py`, `test_brief_your_stocks_pr008.py`, `test_park_idle_cash_floor1.py`,
   `test_loss_limit_pr028.py`, `test_autopilot_pipeline.py`, `test_deploy_idle_cash_sa049.py`, `test_review_runs_sa036_d.py`,
   `test_ui_no_invented_figures_pr001.py` (the node screens).
3. `autopilot.sh proof main..HEAD`; also put only `pipeline.py` back and see the mid-run deposit test fail.
4. `npm run ui:screens` before and after. Before: `git checkout main -- src/frontend/prototypes/brief-view.jsx
   src/frontend/prototypes/digest-view.jsx`, run, restore. Read the Today images; name folder and scores in the receipt.
5. Guards, full suite. Self-review the whole diff, accept, merge to main, records, `check_watches.py` (a watch for the
   production check in the receipt), delete this file.
