# PR-021 resume (decision path; store, dated reader and shadow block only)

**Done:** on `story/PR-021`, `e57d548e`: all code (read whole again on 30 Dec, nothing to change), its tests, the documents, the map's written parts
(`tools/architecture_map/model/curated/`) and the watch `PR-021-W1` (`config/milestones.yaml` and its STATE row, on the branch). Nothing uncommitted.
Facts and choices: [receipt](PR-021-implementation.md).

**Not run on this code:** any test. 115 passed on `44db1853`; `cc0b6a6a` added 6 cases (renamed companies, an empty old list) that have never run.

**Next step**, in this order, when `autopilot.sh pushing` says no push test runs (the paper's planting may hold the lock:
`touch /home/coder/project/paper/experiment/planting.pause`, remove it after). Merge main first if its code moved.

1. **Tests:** `tests/unit/test_reported_financials{,_store,_shadow}_pr021.py`. The renamed-company and empty-list cases must fail on `44db1853`'s `shadow.py`.
2. **Map:** `python tools/architecture_map/model/generate.py`, then `npm ci && npm run build` in `tools/architecture_map/atlas` (it also embeds
   TECHNICAL_DESIGN); the map logic, docs and watch tests. Never beside a suite. The curated text has not been through the generator: expect a complaint
   about a source name or a line's form. Commit what they write.
3. **`autopilot.sh proof main..story/PR-021`**, then the packet, on that branch.
4. **Suite** in the clean copy (`autopilot.sh suite start <commit>`), its `waits_for_run` in STATE.
5. When it passes: results in the receipt, `review_required`, and the next session is the fresh review (Opus).

**Opus check:** none owed (Opus wrote it); the fresh review is.
