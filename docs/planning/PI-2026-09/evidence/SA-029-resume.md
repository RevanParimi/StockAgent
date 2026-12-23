# SA-029 resume (23 Dec 2026, after phase 2, `1223-1624-p5`)

**Done:** part A, parked on `story/SA-029` (`da051706`): `core/ops/background_owner.py` (whole), its process test and fixture app.
2 process tests pass; each fails when its protection is taken out. **Nothing calls it yet. The suite has not run.**

**Read next:** the module, then [the receipt](SA-029-implementation.md): "Phase 2" (it wins over the build sheet), parts B to G.

**Decisions:** the build sheet's, with the changes listed in "Phase 2".

**Files to open**
- `services/api/server.py`: 78-90 scheduler getter, 263-300 volume check, 332-358 calendar, 366-485 lock and lifespan, 537 `/health`
- `services/scheduler/python/scheduler.py`: 188-190, 2119-2143 start and stop
- `services/scheduler/python/job_runs.py`: `run_recorded`
- `core/ops/status.py`: `build_status`; `tests/unit/ops/test_ops_status_sa041.py`: `World`, the `world` fixture
- `core/delivery/ops_alerts.py`: `_send_credits_alert` (the form of a message), `_dispatch`

**Failing tests:** none. Unwritten: every unit test of part F, the real `server.lifespan` test, `/ready`.

**Exact next step:** `git checkout story/SA-029`, `git merge main`; read the module once as a reviewer; write its unit tests
(fake lock, `clock`, calls to `check()`); then B (server, `AutomobileScheduler.alive()`, `start()` returns a bool, the two job
hooks), the message, C, D, G; suite with the checker's rules, guards, `autopilot.sh proof main..HEAD`, self-review of the whole
diff, `review_required`.
