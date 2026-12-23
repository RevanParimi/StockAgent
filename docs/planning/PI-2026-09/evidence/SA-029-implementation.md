# SA-029 — implementation receipt

Card: [SA-029](../stories/SA-029.md). Status: **in progress, design done, no code written**.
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

None yet: no code changed in phase 1.
