# FIX-076 resume (autopilot 1225-1354-p7, 25 Dec 2026)

**Done:** read and designed. Nothing built: no branch, nothing uncommitted. The design, the production figures and the tests are in the
[receipt](FIX-076.md), "Build sheet".

**Decided:** the stored whole-market list of NSE's corporate actions is the source, not one read per stock. Conversion is the existing
`exit_shadow.horizon_in_basis` and `registry_break`. A change ex on the call's day or the next session: no grade. The three wrong grades
in production (shelf: KMEW 10 and 30, TECHM 30) are left out in `load_all` by key, never rewritten. The IPO lane stays (B-363).

**Read before building:** `core/audit/outcomes.py` (whole, 681 lines), `core/portfolio/exit_shadow.py` (`horizon_in_basis`,
`registry_break`, `_actions`), `core/audit/idea_lanes.py` (`grade_calls`: the same rule in use),
`services/data/fetchers/corporate_action_list.py`, `core/audit/store.py`, `src/backend/shared/schemas/audit.py`.

**Next, in order:**
1. `git switch -c story/FIX-076 main`. Write the tests for the card's HOLD, the switch pair and the shelf split; see them fail.
2. Build by the sheet, then the other tests, the documents, the map (`generate.py`, both pages).
3. Self-review the whole diff; commit on the branch.
4. Proof, guards and full suite after FIX-075's, from 20:30 IST while the paper's planting runs. Then `review_required`.

**Overlap:** FIX-075 adds `_lists_rows_to` to `corporate_action_list.py` and changes the map. If it is on `main` by then, merge `main`
first and use that function.

**Deadline:** live before 20 Jan 2027, when KMEW's 60-session grade falls due and would be wrong again.
