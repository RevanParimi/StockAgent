# FIX-084 resume (autopilot 1225-1849-p22, 25 Dec 2026)

**Done:** built, self-reviewed, documented; map regenerated. On `story/FIX-084`, not pushed: `855295ad`, on `story/FIX-075`
(`c22b7ec6`). Nothing uncommitted. What was measured and built, and the points for the reviewer: [FIX-084.md](FIX-084.md).

**Files (on the branch):** `core/portfolio/entry_basis.py` (new), `sizing.py` (`entry_check`), `autopilot.py`, `exit_shadow.py`
(`switch_buy_lands`), `pipeline.py`, `cases.py` (`price_after_buy`), `explain.py` (`_case_prices_at_add`), `plain_words.py`;
`tests/unit/test_entry_basis_fix084.py`, `tests/conftest.py` (`_no_action_since_a_dive`); `docs/TECHNICAL_DESIGN.md`, `CODEBASE.md`,
`docs/AUTOPILOT_GUIDE.md`, M5, `docs/TEAM_TESTING_GUIDE.md` (case 07-AO); the map's curated M05, `atlas/M5.yaml`, `stores.yaml`.

**Failing tests:** one map page test, until the pages are built. The full suite has not run.

**Next, in the queue's turn, after FIX-083 (pause the planting first, HANDOFF):**
1. Merge `main` in. Tried against the other branches; keep both sides of each conflict: FIX-083 (`switch_buy_lands`'s arguments and its
   call in `pipeline.py`, two fixtures in `tests/conftest.py`), FIX-079 and 080 (the docstring of `corporate_action_list.py`), FIX-073 and
   078 (`NOTE_ORDER`, from FIX-075), documents, the map's generated files. Run `generate.py`, then build both pages (`npm ci && npm run
   build` in `viewer` and in `atlas`); commit.
2. FIX-075 (`9ad2a98c`): NSE's list names no fund and no SME stock; decide what "no row" means in `entry_basis.py::_convert`.
3. Proof, guards, full suite. 4. A fresh review (decision path).

**On acceptance:** a watch `FIX-084-W1`: every review's log has no `[entry_basis] no list of corporate actions`, and the first idea
with a bonus or split since its dive is judged by a converted band. None in 61 buys so far, so its second half needs a long deadline.
