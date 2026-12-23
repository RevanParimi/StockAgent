# PR-044 resume (autopilot 1223-1002-p2, 23 Dec 10:10 IST)

**Done:** the design, and the tests, parked as `6ea83050` on `story/PR-044`. No product code. [PR-044.md](PR-044.md): the
build sheet (10 steps), then "Phase 2" (7 additions, and every name the tests fix).

**Failing:** all of `tests/unit/test_second_search_pr044.py` (the import; none has run, so one may itself be wrong).

**Decisions not to reopen:** the receipt's two lists. Half the dives are a control; one Exa call a dive.

**Next step:** `git switch story/PR-044 && git rebase main`, then build steps 1 to 8 in order; run the new tests with
`test_search_shadow_pr043.py`, `test_bundle_builder.py`, `test_idea_lanes_pr017.py`, `test_discovery_deep_dive.py`. Then
step 10 (documents, map). Then `autopilot.sh proof main..HEAD` and the full suite once `flock -n ~/work/q/l true`
succeeds; until then park the code on the branch. Ends at `review_required`.

**Read only these parts** (the last two phases spent their budget on whole files; lines on 50cfe46c):
- `services/data/fetchers/search_shadow.py` 311-370, 401-428, 460-503
- `services/data/context/bundle_builder.py` 187-240, 619-690
- `src/backend/shared/pipeline/base_orchestrator.py` 98-105, 127-130, 198-230, 652-680
- `core/discovery/deep_dive.py` 205-270; `core/discovery/dive_record.py` 105-175; `core/discovery/__init__.py` 211-240
- `core/discovery/bare_judge.py` `evidence_text`; `src/backend/shared/schemas/discovery.py` 61-85
- `core/audit/idea_lanes.py` 352-372; `core/audit/ideas.py` 58-155; `core/audit/report.py` `_ideas`, 280-290
- `config.yaml` 133-148, 842; `settings/base.py` 1041
