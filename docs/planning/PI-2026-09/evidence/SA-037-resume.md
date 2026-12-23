# SA-037 resume (23 Dec 2026, after phase 4, `1223-1845-p14`)

**Done:** parts A to D (`b3ceba31`) and the process test (`e09086dd`), parked on `story/SA-037`; nothing uncommitted. **The full suite has not run on it.**

**Read:** the receipt's ["Phase 4"](SA-037-implementation.md#phase-4-the-process-test-and-part-e-settled) (the watch paths, when they are set, every passage to change with its lines) and
"Phase 3" (built, differences). Not the build sheet.

**Decisions:** a due time starts once; every doubt ends in "not run, told"; no `railway.json`; the watch paths are a setting of the Railway service, set only after acceptance **and** the
push that carries the story, never in this story's build.

**Files:** `services/scheduler/python/catch_up.py` and `core/ops/background_owner.py`, for the wording and the self-review; the documents in Phase 4's table.

**Failing tests:** none known. The map's guard and the pages' tests will fail until step 2.

**Exact next step:** `git checkout story/SA-037 && git merge main`, then
1. the watch paths and the health check settings in the M12 status runbook, with the test that reads the list (red first);
2. the documents of the table, the map (`python tools/architecture_map/model/generate.py`), both pages, the watch `SA-037-W1`, `SA-029-W2`'s words;
3. packet and checks, the full suite through the guard, `autopilot.sh proof main..HEAD`, a self-review of the whole diff, `review_required`.

**Test time:** run beside each other `test_ops_status_sa041.py` (31 s in one test) and the two process files (about 15 and 45 s).
