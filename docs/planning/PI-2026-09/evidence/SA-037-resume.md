# SA-037 resume (23 Dec 2026, after phase 5, `1223-1854-p15`)

**Done, on `story/SA-037` (`6b6361c9`), nothing uncommitted:** all parts: the code, the process test, the watch-path list with its test, the documents, the map and both pages.
Related tests and guards pass; the undo proof ran. **The full suite has not run.**

**Read:** the receipt's ["Phase 5"](SA-037-implementation.md#phase-5-the-watch-paths-the-documents-and-the-map) (tests, known limits, the watch to add at acceptance). Not the build sheet.

**Decisions:** a due time starts once; every doubt ends in "not run, told"; no `railway.json`; the watch paths are a setting of the Railway service, set only after acceptance **and** the
push that carries the story, never in this story's build.

**Files for the self-review:** `git diff main...story/SA-037 -- core services src config.yaml` (about 600 lines): `services/scheduler/python/catch_up.py`, `core/ops/background_owner.py`
(`_inherit`, `_seen_well`, `_gap`, `_may_start`, `_write`), `scheduler.py::start`, `server.py::_start_background_work`, `ops_alerts.py::_missed_notices`.

**Failing tests:** none known.

**Exact next step:** `git checkout story/SA-037 && git merge main` (records only), then
1. start the full suite in the background: `.stockai/bin/python scripts/ci/guarded_suite.py` (about 45 minutes: 16 main, 27 browser);
2. beside it, reading only: the self-review of the whole story diff;
3. both clean: `review_required` in STATE, receipt, HANDOFF, on main; the fresh review is the next conversation's. A fix means a new suite run, and `autopilot.sh proof main..HEAD` again.
