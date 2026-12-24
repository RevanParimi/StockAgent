# PR-032 resume (24 Dec, 1224-1945-p17)

**Done:** code accepted and live, setting off; coverage passed (28 Nov); the bench read (24 Dec): B and C ready (receipt,
"PR-032-B1: the result"). **Never run the bench again: it spends.**

**Waits for the owner:** "switch the lenses on". Until then nothing to do here.

**At that word** (light: one setting the owner authorized; branch `story/PR-032`):
1. Test first: `tests/unit/test_lenses_pr032.py` `test_the_setting_ships_off` now expects `True`; see it fail.
2. `config.yaml` `lenses.enabled: true` and its comment.
3. `tests/conftest.py`: an autouse fixture that keeps lenses off in the suite, beside `_no_second_search` (PR-044). Without it other
   suites' general-path bundles change wording. `test_lens_scripts_pr032.py` (about lines 277 and 303) reads the setting as off: check it.
4. Documents that say "off": `docs/TECHNICAL_DESIGN.md` (settings table, "Industry lenses"), `docs/modules/M2-data.md` (1.2, settings table),
   `docs/TEAM_TESTING_GUIDE.md` 02-R, `tools/architecture_map/model/curated/atlas/M2.yaml` (`bundle-lenses`) and `modules/M02-data.yaml`;
   then `generate.py` and both page builds.
5. Proof, full suite, merge. The runner pushes.
6. New watch `PR-032-W1`: after the next Saturday discovery run, the general-path dives' `section_provenance` holds `lens` with a file's id, no
   query says "generic", and the log has "Discovery lenses: ...". Note the switch date in PR-044's receipt.
7. Then `done`: delete this file, run `scripts/docs/archive_done_tasks.py`.

**If the owner says no:** the setting stays off and the card closes `done`.
