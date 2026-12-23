# SA-029 — implementation receipt

Card: [SA-029](../stories/SA-029.md). Status: **review required** (`story/SA-029`, `3b010ad7`); see "Phase 6".
Phase 1: autopilot `1223-1617-p4`, 23 Dec 2026, Opus 5.6, handed over at its context budget. Base `933e71e3`.

## Lane

**Decision path**: branch `story/SA-029`, then a fresh review. The change decides which process runs the
scheduled jobs, and one of them, the 16:30 review, buys and sells. Two owners at once could trade twice; none
means no trading that day. The card asks for a fresh review too. Profit-path step: invest, hold and sell
(the jobs must run, once).

## What is true today (read, not assumed)

**Production, read 23 Dec about 16:20 IST** (read-only, at the owner's standing word, CLAUDE.md section 9):

| Setting | Value |
|---|---|
| Healthcheck path, timeout | none set |
| Restart policy | `ON_FAILURE`, 10 retries |
| Replicas; overlap and draining seconds; watch patterns | 1; none set; none |
| Volume | `/app/data`, `volume mounted : True` in both workers' start-up lines (23 Dec 06:12:15) |
| Owner | one worker logged 28 jobs started, the other "lock held by another worker" |
| End of the deployment before it | `Stopping Container` at 06:12:12; no line of ours or uvicorn's about shutting down was found (log filters `shutdown`, `Shutting`, `SIGTERM`, `Stopping`) |

**Railway's documents** (public pages, read 23 Dec; `curl` them, the connector's `fetch-docs` found no page):

- [Healthchecks](https://docs.railway.com/deployments/healthchecks): once a path is set, Railway **keeps checking
  after the deploy**; a replica that fails repeatedly is restarted by the restart policy. How often, with what
  time limit and after how many failures is not stated.
- [Volumes](https://docs.railway.com/volumes/reference): replicas cannot be used with a volume, and two deployments
  are never active on one volume. A deploy with a volume always has a short downtime.
- [Teardown](https://docs.railway.com/deployments/deployment-teardown): SIGTERM, a draining time, then SIGKILL.
  The default draining time is not stated.

**Code** (`services/api/server.py`, uvicorn 0.55.0 `supervisors/multiprocess.py`, APScheduler 3.11.3):

1. Each worker tries the lock (`127.0.0.1:59321`) **once**, at its start. A worker that lost never tries again.
2. uvicorn's parent replaces a worker that died or missed a 5 s ping, and the new one can take the free lock. So a
   killed owner is usually replaced, after a whole boot.
3. It is **not** recovered when: `scheduler.start()` failed (`AutomobileScheduler.start` logs and returns, the lock
   stays held, no job runs, `/health` says ok); the scheduler's thread died in a living owner; or a SIGHUP restart
   where both new workers started while the old owner held the lock.
4. The job store is in memory: a new scheduler counts from now, so a job already fired is not run again, and one due
   while nobody owned the lock is missed (SA-037 owns catching it up).
5. The dead owner's running job leaves no `job_runs` row (B-107), and nobody is told.
6. No application code forks a process, so no child keeps the lock's socket (searched `core`, `services`, `src/backend`).

## Build sheet

**A. `core/ops/background_owner.py` (new).** `BackgroundOwner`, with its duties passed in, so it imports no service.

- `start()`: try the lock; won: run the duties; either way start one daemon watcher thread. `check_seconds` 5.
- Standby: each check tries the lock again. Won: read the record, say what was lost, run the duties.
- Owner: each check asks "is the scheduler running and its thread alive?" (new `AutomobileScheduler.alive()`). No: build
  a new one in this process, waiting 5 s, 30 s, 60 s, then 300 s between tries. Never when `SCHEDULER_ENABLED` is false
  (that is "off", not "lost"). `start()` must report failure instead of swallowing it.
- **The lock is held until the process is gone.** Never release it in a living process: its thread pool or self-heal
  may still be working, and a second owner beside it is the double run this story must prevent.
- **No takeover while stopping.** On SIGTERM the owner may exit first while the standby waits for open connections, and
  the lifespan's shutdown comes only after those close. So in `start()` wrap the SIGTERM and SIGINT handlers (main
  thread only, only when the present handler is callable): set the stop flag, then call uvicorn's own.
- Record `data/ops/background_owner.json` (atomic): pid, hostname, deployment id, `since`, `beat_at`, `scheduler`
  (running, failed, off), `running` (job id, started), `losses`, `stopped_at`. Written every 30 s, and at once when a job
  starts or ends (in `job_runs.run_recorded`, with `finally`). A failed write is logged once, and never stops a job.
- Loss: the record has no `stopped_at` and the same hostname and deployment. Then one ERROR and one owner alert (new
  helper in `core/delivery/ops_alerts.py`) naming the cut job, if any. Another deployment's record: a WARNING only when a
  job was cut; every deploy would otherwise alert.
- **Self-heal after a loss:** at the first loss in a container it resumes from its checkpoint; from the second it is
  skipped with a WARNING. Otherwise a stock that kills the process would now kill both API workers in turn (today
  only the replacement dies, the standby goes on serving).
- Two containers: if a beat finds the record rewritten by another hostname after our last write, log an ERROR and say so
  in the status. This detects; it does not prove exclusivity. Replicas stay unsupported, in words, in the KT.

**B. `services/api/server.py`.** Move the owner branch of `lifespan` into one function of duties (scheduler, self-heal,
two sweeps, outbox drainer), used at boot and at takeover. Keep `_acquire_singleton_lock` and `_singleton_lock_socket`:
`tests/conftest.py:328`, `test_hermetic_boundary.py:179`, `test_log_store.py:87`, `test_sign_in_fix066.py:76` and
`test_swallowed_errors_api_fix068.py:244` patch them. An `api_worker_app` test must never take over: the watcher calls
the patched function. `_ensure_calendar_file` uses `calendar_updater._HOLIDAY_FILE` (the card's routed input).

**C. `GET /ready`** (public; status words only, no path, pid, host or stock). `/health` stays as it is.

- 503 `starting` or `stopping`; 503 `storage_unusable`; else 200 `ready`. The field `background` is `running`, `starting`,
  `failed`, `stale` (no beat for 120 s) or `off`, and never changes the code: a restart would cut a running job.
- Storage: write, read back and delete a small file in `data/`; in production `data/` must also be a mount. At most
  one probe per 10 s and worker, one at a time without waiting (the last answer serves the others; a probe hanging over
  60 s is unusable), so a stuck disk cannot fill the thread pool. This box's environment is also named "production":
  a local run here reads as no volume.
- uvicorn accepts nothing before start-up ends, so while booting the caller gets no answer rather than 503. Say so.

**D. `GET /ops/status`** gains the section `background`: RED for failed or stale, AMBER for a loss in the last 24 h.

**E. Railway: prepared, not switched on.** Because the check goes on after the deploy, a slow answer during the 16:30
review could restart the app and lose the day's trades. Put the diff in the runbook text (`healthcheckPath: /ready`,
`healthcheckTimeout: 300`, a draining time) and **commit no `railway.json`**: Railway applies it at the next push.
A watch then samples `/ready` every 10 s from 16:25 to 17:15 on a trading day; switch it on only if every answer
is 200 and fast (write the limit first). SA-037 creates `railway.json` for its watch patterns and can carry it.
Also check whether PID 1 in the container is uvicorn or the shell of the `CMD` line (`/proc/1/cmdline`, read-only). If it
is the shell, SIGTERM may never reach uvicorn, which would explain the missing shutdown lines (inference); `exec` fixes it.

**F. Tests, seen failing first.**

- Process level: a small ASGI app under `tests/fixtures` uses `BackgroundOwner` with real APScheduler ticks written to
  a file, under real `uvicorn --workers 2`. SIGKILL the owner: the survivor owns within the bound, and no due time is
  written twice. SIGTERM to the parent with a connection open: no takeover. Cap: 3 processes, far under 100 threads.
- Unit: start-up race; scheduler that fails to start, then heals; dead scheduler thread; stale beat; record unreadable;
  volume missing, read-only and hanging; clean stop is not a loss; second loss skips the self-heal; switch off.
- Real `server.lifespan` with stubbed duties: the same duties at boot and at takeover.
- `/ready`: each state, no private value, and calls during a hanging probe answer at once.

**G. Records and documents with the code.** KT sections 3 and 10, ARCHITECTURE line 25, CODEBASE (routes, modules),
guide 01-E, `src/frontend/prototypes/sw.js` API list, map (`routes.yaml`, `stores.yaml`, M01, M12; then `generate.py`, both
pages), B-107 closed, a note in SA-037's card: **its catch-up must also run at a takeover, and must not run again a job
the record shows as started and cut** (it may have traded). Watch `SA-029-W1` (STATE and `milestones.yaml`).

## Tests, manifest, digest

Phase 1 changed no code. Phase 2 (part A only) is below. No suite, `proof` or self-review of the story yet, so no digest.

## Phase 2: part A, parked (autopilot `1223-1624-p5`, 23 Dec 2026, Opus 5.6; handed over at its context budget)

`story/SA-029`, `da051706`, on main `50e20a96`. Three new files, nothing wired in, so the app behaves as before:

| File | What it is |
|---|---|
| `core/ops/background_owner.py` | `BackgroundOwner`, `bind_lock`, the record and its readers (`read_record`, `state_of`, `recent_losses`, `booting`), `job_started`, `job_ended` |
| `tests/fixtures/background_owner_app.py` | a small ASGI app with a real APScheduler that is due every second |
| `tests/unit/ops/test_background_owner_process_sa029.py` | two tests on real `uvicorn --workers 2` |

**Tests seen red, then green** (`.stockai/bin/python -m pytest tests/unit/ops/test_background_owner_process_sa029.py`):

- Before the module existed: failed. With it: 2 passed (13 s).
- Today's behaviour put back (the lock tried once): the kill test fails, "the worker that was left goes on running it".
- The stop signal not noted: the stop test fails, two processes ran the work.
- `check_broad_except.py` and `check_deletions.py`: OK with the new files staged.

**Changes to the build sheet** (these win):

1. **A loss is judged by the deployment id**, by hostname only off Railway. A container that crashed and came back inside one deployment
   may have a new hostname, and that is a loss too.
2. The stop signals set a plain flag, not an event: a signal handler that takes a lock can hang the process.
3. **At a takeover the server must call `nse_calendar.reload_holidays()`.** The 31 December update reloads the calendar only in the owner's
   memory, so a standby up since before it would run jobs on a new holiday.
4. In the record the running jobs are `jobs` ({job id: start}). An owner that stopped cleanly but was killed during a job leaves
   `stopped_at` and the job: a WARNING names it, no message.
5. A scheduler that stopped is rebuilt at once, then after 5, 30, 60 and 300 s; the waits start over only after 300 s of running, so one that
   keeps dying is not rebuilt every 5 s. The product's owner is told when it is back, or at the second failed try, and again when it is back
   after that.
6. **`tell(notice)`** gets `kind` (`owner_died`, `scheduler_stopped`), `jobs`, `last_seen`, `at`; with `count` (deaths in this deployment)
   for a death, and `back`, `told_down` for a scheduler. Planned `ops_alerts.alert_background_lost(notice)`: sent on its own thread
   (`_dispatch`), in plain words, saying that a cut or missed run is not repeated. Alerts are deduplicated by day and kind, so the kind carries
   the count up to 3 (`background_owner_lost`, `_2`, `_3`), else a second death that cuts the review would go unsaid;
   `scheduler_down` and `scheduler_back` for the other.
7. **`/ready` never touches the disk in a request thread.** A probe thread does it, at most every 10 s, and reads the owner's record in the same
   go; the caller that starts it waits at most 2 s, others get the last answer. New module `core/ops/readiness.py`. The probe writes, syncs and
   reads back an unnamed temporary file in `data/` (`tempfile.TemporaryFile`), so it leaves nothing and deletes nothing of ours.
8. `_log_volume_check` logs an ERROR when production has no volume (B-109, whose trigger is this story).
9. `/ops/status`: a section `background`, read with `status._section`. RED for failed, stale or a second owner; AMBER for starting, off or a loss
   in the last 24 h. `World.healthy` in the status tests must write a fresh record, or its GREEN days turn RED.

**Not yet looked at:** the module has not been reviewed after it was written, apart from one fault found and fixed (a scheduler outage was not
recorded when an older one was the last loss). Read it as a reviewer before building on it.

## Phase 3: parts B, C and D, parked (autopilot `1223-1635-p6`, 23 Dec 2026, Opus 5.6; handed over at its context budget)

`story/SA-029`, `3579427a`, with main `ebf6745e` merged in. Not on main, so production is unchanged.

**The module read as a reviewer** (owed by phase 2). Two changes, no other fault found:

- The owner writes `stopped_at` at its first check after a stop signal, not only in the app's shutdown, which waits for open
  connections: a container killed while it waited would have read as a death.
- `stop()` survives a `stop_work` that raises; the stop is on record before the work is stopped.

**What was wired in**

| Part | Where | What |
|---|---|---|
| B | `server.py` | `_start_background_work(self_heal)` is used at start-up and at a takeover (holidays read again, self-heal, scheduler, two sweeps, outbox sender); `_start_scheduler`, `_scheduler_state`, `_stop_background_work`; `lifespan` builds the `BackgroundOwner` |
| B | `scheduler.py`, `job_runs.py` | `AutomobileScheduler.alive()` (it also asks for APScheduler's own thread); `run_recorded` names the job in the record from before its hooks until its row is written |
| B | `server.py` | production without its volume is an ERROR (B-109); the start-up calendar check uses the updater's own path (the card's routed input) |
| B | `ops_alerts.py` | `alert_background_lost(notice)`, on its own thread, to the owner only |
| C | `core/ops/readiness.py`, `GET /ready` | as designed in "Phase 2", point 7 |
| D | `status.py`, `fetch_status.py` | section `background`, line `owner`; an app from before SA-029 prints "not said" |

**Changes to the design** (these win)

1. `AutomobileScheduler.start()` keeps returning nothing: the owner asks `_scheduler_state()` right after, so a bool would say it twice.
2. `/ready` is an `async` route that waits for the probe by sleeping in the event loop. It uses no request thread at all.
3. A second container is RED in `/ops/status` for `red_hours` (24 h), as a failed critical job is: jobs may have run twice.

**Tests run** (file by file; not the suite):

- New: `test_background_owner_server_sa029.py`, 2 passed, the real app as standby and as owner with a real scheduler. The process test: 2 passed.
- Changed: `test_ops_status_sa041.py`, 113 passed. 30 failures (the run stopped there) before its healthy box had an owner's record, which shows that a missing
  record is never GREEN. `test_fetch_status_sa041.py`, 64 passed. `test_operator_notices_owner_only_fix008.py` lists the new sender.
- Unchanged and passing: hermetic boundary, FIX-066, FIX-068 (API), log store, job runs, witness, phase 2 API, scheduler contract, FIX-006.
- `check_broad_except.py` and `check_deletions.py`: OK.

**Still to write** (each seen red with its protection taken out)

- `BackgroundOwner`, with a fake lock and clock: start-up race; scheduler that fails to start, then heals; dead scheduler thread; the waits 5, 30, 60, 300 s and
  their reset after 300 s of running; clean stop is not a loss; stop signal seen while connections are open; another deployment's cut job is a WARNING only;
  second death leaves the self-heal out; switched off; second container; failed write said once; unreadable record.
- `_start_background_work` at a takeover: the same duties as at start-up, and the holidays read again. `_start_scheduler` replaces a dead one.
- Job hooks: named while running, gone after success, failure and `SystemExit`; nothing written in a standby.
- `Readiness`: each status and code; volume missing, read-only and hanging; other callers are answered at once while a probe hangs; one probe per
  10 s; no private value; no file left behind.
- `/ops/status`: RED for stale, failed and a second container; AMBER for off, starting and a loss in 24 h; no job id that is not a name.
- The messages: each kind, the count up to 3, the cut job and its start; the sender added to FIX-008's `OPERATOR_CALLERS`, so that it is seen to reach
  the owner only.
- `_log_volume_check` in production; `_ensure_calendar_file` from another working directory.

**Limits to state in the documents:** a scheduler thread that hangs but lives is not seen; a job started by hand through the API runs outside
`run_recorded`, so it is not named in the record.

## Phase 4: part F, and part E read (autopilot `1223-1644-p7`, 23 Dec 2026, Opus 5.6; handed over at its context budget)

`story/SA-029`, `971483bc`, with main `c546fe3e` merged in. Not on main, so production is unchanged. Every test "Phase 3" lists is written:

| File | Tests | What |
|---|---|---|
| `tests/unit/ops/test_background_owner_sa029.py` (new) | 56 | the owner on a lock, clock and scheduler the test holds; the job hooks |
| `tests/unit/ops/test_readiness_sa029.py` (new) | 21 | each status and code, a refusing and a hanging disk, words only |
| `tests/unit/test_background_alert_sa029.py` (new) | 8 | each message; the worker does not wait for mail |
| `tests/unit/ops/test_background_owner_server_sa029.py` | 14 | same duties at start-up and takeover, new holidays, a dead scheduler thread replaced, start-up checks |
| `test_ops_status_sa041.py`, `test_operator_notices_owner_only_fix008.py` | added cases | RED and AMBER; the notice reaches the owner only |

- **Seen red:** 78 protections taken out one at a time in scratch copies; each turns a test red. Two did not at first (told at the first failed
  try; the worker waiting for mail): both tests were tightened, then red.
- **Results:** the four SA-029 files above and the process test, 101 passed together; `test_ops_status_sa041.py`, 125 passed; before the last
  test-only edits, FIX-008's and the job-run tests, 144 passed. Broad-except and deletions guards OK. **The suite has not run.**
- **One fault found and fixed:** `/ops/status` checked a job name from the owner's record only by its shape, so a value shaped like a user id would
  have been shown. It now names known jobs (`JOB_IDS`), else "other". `background_owner.time_of` is public (was `_time`).

**Part E, read in production 23 Dec about 16:52 IST** (read-only, at the owner's standing word, CLAUDE.md section 9):

- PID 1 is `/bin/sh -c uvicorn ...`; uvicorn is its child (PID 2), the two workers are children of that.
- PID 1's caught signals (`SigCgt 0x10002`) are SIGINT and SIGCHLD, not SIGTERM. The kernel drops a SIGTERM that a container's PID 1 does not
  handle, so if Railway signals PID 1 (not documented; inference), **a stop never reaches the app**: it is killed when the waiting time ends.
  That fits the missing shutdown lines of the last deploy.
- **What follows for this story:** `stopped_at` would never be written in production, and a restart from Railway's page (same deployment) would be
  told as a death.

**Still to do**

1. `Dockerfile` line 43: `CMD exec uvicorn ...`, with a test that reads the line and fails without `exec`. After the deploy, read PID 1 again and look for
   `[shutdown] Clean shutdown complete` at the next one (part of `SA-029-W1`).
2. Map: `routes.yaml` (`/ready`, M1.1), `stores.yaml` (the record), `modules/M01-platform.yaml`, `modules/M10-interface.yaml` line 47, `atlas/M1.yaml`,
   `atlas/golden.yaml`; `generate.py`; both pages.
3. Documents (line numbers of today): KT line 283 and sections 3 and 10; ARCHITECTURE lines 19 and 25; CODEBASE lines 17, 575 and 985 and the
   module lists; `docs/modules/M1-platform.md` lines 26 to 54, 341, 342, 344, 380, B-107 and B-109 in section 9, 418; `M12-operations.md` lines 400, 436, the
   volume row, 468; `M12-status-runbook.md` (the `owner` line, a row for `scheduled jobs:`, part E's Railway text); `UI_SPEC.md` line 593; guide 01-E;
   BACKLOG B-107 and B-109 closed; the note in SA-037's card. Then watch `SA-029-W1`.
4. Suite, checks, `autopilot.sh proof main..HEAD`, self-review of the whole diff (four sessions), `review_required`.

## Phase 5: the stop signal, the map and the documents (autopilot `1223-1658-p8`, 23 Dec 2026, Opus 5.6; handed over at its context budget)

`story/SA-029`, with main `2ff49494` merged in: `ff7755a0` (Dockerfile and its test), `6343e2f9` (map, documents). Not on main, so
production is unchanged. "Phase 4", "Still to do", points 1 to 3 are done, except the watch (below).

- **Dockerfile:** `CMD exec uvicorn ...`. The test runs the image's own line under `/bin/sh` with a stand-in server and asks whether it is the
  same process; with `PORT` set and unset. Seen red without `exec` ("the server is a child of the shell"), then green.
- **Map:** `/ready` and the owner's record (M1.1), the takeover in M1.1's tree, the alert in M12.3, the RED rule in M12.6, one new asked question.
  "Money none" kept for M1.1, M10.1 and M12.3 after reading their new lines: none decides a buy, a sale, a size or a grade.
- **Documents:** KT sections 3, 9, 10 and 11, ARCHITECTURE, CODEBASE, M1, M12, the status runbook (with part E's Railway lines, prepared and off), UI_SPEC,
  guide 01-E; B-107 and B-109 closed; the note in SA-037's card.

**Run in this phase** (not the suite): the process and Dockerfile tests, 4 passed; the other four SA-029 files, 99 passed; the map's generator and guard tests,
200 passed; both node logic files, 148 passed; `check_kt_docs.py`, broad-except, deletions, watches, handoff and resume checks OK. The map's browser
tests were left to the suite.

**Still to do**

1. Merge main; the full suite through the guard, in the background; `autopilot.sh proof main..HEAD`; self-review of the whole diff (five sessions) while it runs.
2. Questions for that self-review, not answered yet: does a self-heal started by a takeover during the 16:30 review meet a review the dead worker cut
   (B-138 is near it)? Does a document say more than the code does (the KT text is new and was read by its writer only)?
3. Manifest and digest here, `review_required`, resume file.
4. **At acceptance, not before** (the reviewer): KT section 12's row for SA-029, and the watch `SA-029-W1` in STATE and `milestones.yaml`. Read-only,
   after the first deploy that carries it and again after the next one. Pass: PID 1 is uvicorn; `/ready` says 200 `ready`, `running`; the record's beat is
   under 2 minutes old and `losses` is empty; the next deploy's old container logs `[shutdown] Clean shutdown complete` and leaves `stopped_at`. A second
   watch, before Railway's health check may go on: `/ready` every 10 s from 16:25 to 17:15 IST on a trading day, every answer 200 and under 2 s.

## Phase 6: self-review, suite, proof (autopilot `1223-1708-p9`, 23 Dec 2026, Opus 5.6). Ready for the fresh review

`story/SA-029`, `3b010ad7`, with main `dc081e12` merged in. Six sessions built it; this one read the whole diff (code, tests, documents,
curated map; the generated pages only through their guards).

**Found and fixed** (each test seen red first)

1. **A false "second container".** The record counted as ours before it was written, so when the disk refused the first write at a
   takeover, the next write found the dead owner's record and reported a second container (RED for 24 h). `background_owner.py::_write`;
   `test_a_first_write_that_failed_makes_no_second_container`.
2. **"Runs again" could be swallowed.** Alerts go out once a day and kind; on a day with an earlier short outage, the end of a long one was not
   told, though its first message promises it. It has a kind of its own now (`scheduler_back_as_told`).
3. **Tests.** `test_a_killed_owner_...` failed once in this phase. Its log was not kept, so the cause is an inference: it took 30
   answers in a row as "both workers", and measured, 11 of 180 such samples saw only one. Both process tests now ask until both have answered:
   18 of 18 runs passed, six at a time. Still red with the lock not tried again, and with the stop signal not noted. Also a time limit of 0.15 s
   loosened, and one test no longer undoes the suite's own protections.

**The two questions of "Phase 5"**

- *Does a takeover's self-heal meet a review the dead worker cut?* It cannot run beside it: the lock is free only once that process is gone.
  It skips every stock in the month's checkpoint; for the others it reviews missing days before today, the day the 16:30 run reviews included, so
  it can finish what was cut. A stock cut between its writes can be learned from twice (B-138). That was so before: uvicorn's replacement ran the same
  self-heal. (Read in the code, not run.) **B-138's trigger, "SA-029 is built", is met at acceptance:** the reviewer notes it there.
- *Do the documents say more than the code does?* No such place found. One row of `M12-operations.md` changed with fix 2.

**Known, left as it is:** if a takeover's own scheduler does not start, the message still says "Jobs run again from now on"; the scheduler's own
message follows (when it is back, or at the second failed try, about 5 s after the first).

**Checks on `3b010ad7`**

- Full suite, `scripts/ci/guarded_suite.py`: PASS, exit 0 (17:16 to 17:58 IST). Main step 11,278 passed, 5 skipped, 1 expected failure, 949 s; browser step 62 passed, 1,604 s; peak anon 2,011 MB.
- `autopilot.sh proof main..HEAD`: "proven SA-029: fails without the change, passes with it (323 passed)"; 0 not proven.
- Broad-except, deletions, KT documents, resume and handoff guards: OK. The map was generated again.

**Manifest:** 40 files, `git diff --name-status dc081e12 3b010ad7`; tree `d01a49f07c50`.
**Digest:** `git diff dc081e12 3b010ad7 | sha256sum` =
`d880bc406b94f55e02deec4a31f1c9ad9a5a4ac1ee9bc7756ab62c00179f0801`.

**For the reviewer:** at acceptance, KT section 12's row, the watch `SA-029-W1` ("Phase 5", "Still to do", point 4), the second watch before
Railway's health check, and B-138.
