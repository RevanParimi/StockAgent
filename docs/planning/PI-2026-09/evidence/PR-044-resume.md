# PR-044 resume (autopilot 1223-1008-p3, 23 Dec 10:20 IST)

**Done:** build steps 1 to 8, parked as `b1a3222e` on `story/PR-044`. All 65 of its tests and 1,080 in the touched areas
pass. [PR-044.md](PR-044.md) "Phase 3" has the decisions; do not reopen them.

**Failing:** nothing known. The map's guard will fail until step 10.

**Next step:** `git switch story/PR-044 && git rebase main`, then step 10 of the build sheet:
1. `docs/TECHNICAL_DESIGN.md` sections 3 and 4 ("Search shadow", and a new part), 7 (grades), 8 (`dive_reads.jsonl`);
   `CODEBASE.md` (195, 1016: dive_record; add `second_search.py`); `docs/modules/M6-discovery.md` 160.
2. `docs/TEAM_TESTING_GUIDE.md`: a case beside 02-P (112). `BACKLOG.md` B-20 (29) and B-111 (109).
3. The map: M02, M06, M11, `stores.yaml` 103, Atlas pages naming the shadow; `generate.py`; both page builds.

Then self-review the whole diff (three sessions built it; the receipt lists what to look at), `autopilot.sh proof
main..HEAD`, and the full suite through the guard once `flock -n ~/work/q/l true` succeeds. Ends at `review_required`.

**Code, on the branch** (read only what the documents need):
- `services/data/fetchers/second_search.py` (300 lines, new; its docstring says it all)
- `services/data/context/bundle_builder.py` 205-275, 653-684; `services/data/fetchers/search_shadow.py` 28-34, 319-345
- `core/discovery/deep_dive.py` 105-115, 236; `core/discovery/dive_record.py` 51-57, 132-145, 211-232
- `core/audit/ideas.py` 50-70 (the rule), 99-108, 530-660; `config.yaml` `discovery.second_search`
