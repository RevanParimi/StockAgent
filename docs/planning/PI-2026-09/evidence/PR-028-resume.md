# PR-028 resume (autopilot 1223-0509-p5, 23 Dec 05:20 IST)

**Done:** the code and its 49 tests, **uncommitted** on the `main` checkout (no branch yet). Off by default.
Uncommitted: `config.yaml`, `core/portfolio/{autopilot,deployment,digest,digest_text,explain,pipeline,results}.py`,
`src/backend/shared/config/settings/base.py`, `src/frontend/prototypes/digest-view.jsx`,
`tests/unit/test_deployment_follows_money_fix025.py`; new `core/portfolio/loss_limit.py`,
`tests/unit/test_loss_limit_pr028.py`.

**Decisions beyond the build sheet:** the receipt, "Built".

**Failing tests:** none in the files run. The full suite was **not** run; the map guard will fail until the map
is regenerated.

**Next step, in order:**
1. `git switch -c story/PR-028` (the diff comes along); read the whole diff and self-review it.
2. Living documents and the map: the receipt's "Then" list. Places: AUTOPILOT_GUIDE 7 (after line 696) and 13
   (line 1002); TECHNICAL_DESIGN after line 2832; TEAM_TESTING_GUIDE after line 265 (07-AE); M5-portfolio.md 67, 273;
   PRODUCT_MAP after "Holdings that move together"; `M05-portfolio.yaml` 138-196; `atlas.yaml` near line 90. Then
   `generate.py`, both viewer builds. The guide says a stopped book's idle cash is still parked in NIFTYBEES.
3. Evidence for X: `loss_limit.scorecard_block` on production's history at 5, 8, 10, 12, 15%, read only, counts and
   percentages; check no early point lacks `capital_in` (such points are left out).
4. BACKLOG: the value history keeps 400 points, so an older peak is lost.
5. The digest screen at phone size, the full suite through the guard, the guards; commit to `story/PR-028`,
   `review_required`, records on `main`.

After 06:20 IST PAPER-2 goes first: it leaves these files alone and commits only its own.
