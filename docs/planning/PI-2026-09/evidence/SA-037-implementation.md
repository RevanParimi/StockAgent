# SA-037 — implementation receipt

Card: [SA-037](../stories/SA-037.md). Status: **review required**. Phase 1: autopilot `1223-1816-p11b`, 23 Dec 2026, Opus 5.6, handed over at its
context budget. Phase 2: autopilot `1223-1824-p12`, 23 Dec 2026, Opus 5.6, handed over at its budget too: the design checked against the code and settled in the
[last section](#phase-2-what-the-check-settled), which wins where it differs from the build sheet. Base `f2df3faa`. Phase 3: autopilot `1223-1829-p13`, 23 Dec 2026, Opus 5.6: parts A to D built, tests first,
and parked on `story/SA-037` as `b3ceba31` ([what is built and owed](#phase-3-parts-a-to-d-built)); **the full suite has not run on it**.
Phase 4: autopilot `1223-1845-p14`, 23 Dec 2026, Opus 5.6: the process test, parked as `e09086dd`; Railway's pages read and part E settled ([phase 4](#phase-4-the-process-test-and-part-e-settled)).
Phase 5: autopilot `1223-1854-p15`, 23 Dec 2026, Opus 5.6: the watch paths, the documents and the map, on the branch as `6b6361c9` ([phase 5](#phase-5-the-watch-paths-the-documents-and-the-map)).
Phase 6: autopilot `1223-1906-p16`, 23 Dec 2026, Opus 5.6: self-review, two fixes, full suite, proof, digest, on `c83d039e` (last section).

## Lane

**Decision path**: branch `story/SA-037`, then a fresh review. The catch-up can start the 16:30 review, which buys and sells; run twice it could trade
twice. Profit-path step: invest, hold and sell (the jobs must run, once).

## What is true today (read in the code, 23 Dec)

1. The job list is in memory. A new scheduler plans from now, so a time that passed while none ran is neither run nor recorded.
2. Each job already has a grace: how late APScheduler may still start it in a living process (15 min to 6 h; table in `docs/modules/M1-platform.md` section 5).
   Every job's grace is shorter than the time between its runs. `coalesce` is on, one instance per job.
3. "Critical" is defined once: the ten jobs of `ops.witness.checks` in `config.yaml` (`/ops/status` uses it).
4. `job_runs` rows are written after a run, so a cut run has none. `data/ops/background_owner.json` (SA-029) names what runs **now**; the next owner's
   first write empties it. After a clean stop that cut a job, no lasting trace of the start is left.
5. The outbox's dedupe key holds a hash of the message's text. A brief built again has other words, so **the outbox does not stop a second brief**. The
   catch-up must.
6. Runs by hand: a review leaves `rl_daily_review` rows, written at its end; a brief, a weekly review or a discovery run leaves only its own dated file.
7. The self-heal starts 10 s after a start and reviews missing days up to yesterday, the same session the 16:30 job reviews. Beside a caught-up review it would
   review the same stocks at the same time (B-138's fault, made likelier by this story).
8. No code of ours forces a deploy on each push. The Dockerfile copies: `requirements.txt`, `requirements.lock`, `core/`, `services/`, `src/backend/`,
   `scripts/`, `config.yaml`, `config/`, `src/frontend/prototypes/`.

**Railway's documents** (public pages, read 23 Dec): [watch paths](https://docs.railway.com/builds/build-configuration) are gitignore-style patterns from `/`; changes that
match none "will skip creating a new deployment". In [code](https://docs.railway.com/config-as-code/reference): `build.watchPatterns`. **Not stated in what was read:** whether a
push of several commits is judged by all of them or by the last. Our pushes usually end with a records commit, so "the last" would skip real code.

## Build sheet

**A. `core/ops/background_owner.py`: two more fields in the record, both carried from owner to owner.**

- `well_until`: the last moment the scheduler was seen running, or was switched off on purpose. Not moved while it is stopped or failed. So the gap
  `(well_until, now]` is right for a deploy, a takeover and a scheduler rebuilt in a living process.
- `started`: `{job id: start of its last run}`, written with the job's start, before its hooks. Never emptied.
- `job_started(job_id, started_at, scheduled_for) -> bool`: checked and set under the record's lock. **False when that due time was already started**
  (`started[job] >= scheduled_for`); `run_recorded` then logs a WARNING, runs nothing, and does not call `job_ended`. This is the one place that makes a
  double run impossible, also for a run still queued in an old scheduler's pool. True where no owner exists (tests, a run by hand).
- `gap()`: `(well_until, started)`, or **None = catch nothing up**: no record, an unreadable one, one from before this story (no such fields), or our own first
  write failed. `_own` sets both fields before `start_work`.
- `job_running(*job_ids)` for part D. The header's "a job is never run again" and "it decides nothing" need new words.

**B. `services/scheduler/python/catch_up.py` (new): the decision, a pure function**, over (job id, trigger, grace), the gap and the clock:

- Due = the trigger's last fire time in the gap (`latest_fire_time`). None: nothing missed.
- `started[job] >= due - grace`: it ran, or it was cut. Never again.
- **Run** when the job may be caught up, `now - due` is at least a minute inside its grace, it is still the same IST day (a job that asks "today" after midnight
  works on the wrong day), and nothing shows a run by hand since `due - grace`. Otherwise **report**, with the reason.
- By hand: a `job_runs` row of the job; for the brief and the weekly review also any active user's stored one with `generated_at` since then (a second barrier,
  apart from the record, against a double brief); for discovery the newest screen dated today. A read that raises: report, do not run. A run by
  hand still going cannot be seen; say so in the KT.
- Jobs that may be caught up: the critical ones, and `scheduler.catch_up.also: [guest_book_daily, discovery_weekly]`, which decide buys too. Any other missed job
  is a log line. `scheduler.catch_up.enabled: true` is the rollback line.

**C. `AutomobileScheduler.start(gap=None)`; `server._start_scheduler` passes `background_owner.gap()`** (start-up, takeover and rebuild all go through it).

- Before `self._scheduler.start()`, for every job: `next_run_time = due` for one to run, else `trigger.get_next_fire_time(None, now)`. APScheduler then starts the
  missed run itself: same wrapper, pool, error alert, witness pings, one instance. No second path runs jobs, and no time between "now" and the start is lost.
- An error in the catch-up is logged and the scheduler starts as today.
- Tell the owner only after the start worked: one critical notice for critical jobs not run (one alert kind a job and day, as `job_crashed_<id>`), with due time and
  reason. A caught-up run is an INFO line; the witness already says DOWN then UP. New sender in `ops_alerts.py`, beside `alert_background_lost`, on its own
  thread, owner only (add it to the FIX-008 test's list). SA-029's words "is not repeated" change in `_background_notice`.
- No row is written for a job not run: `/ops/status` reads the missing row as missed, RED for 24 h.

**D. `server._self_heal_rl`:** before each stock, wait while `rl_daily_review` or `rl_monthly_forecast` runs (`job_running`), then read the stock's log.

**E. (Not as written: see phase 2, point 1.) `railway.json` (new):** builder `DOCKERFILE` and `watchPatterns` for the copied paths of point 8 plus `/Dockerfile`, `/.dockerignore`, `/railway.json`. No health check lines (they wait for `SA-029-W2`),
no draining time (it does not save a running job; `SA-029-W1` says if one is needed). Read first whether settings the file does not name keep their dashboard values.

**F. Tests** (each seen red first; deterministic clock, no network)

- Decision: inside grace with no start; inside with a start (finished, and cut); outside; exactly at the edge; gap that ends before the due time; other IST day; job
  moved or newly switched on by the deploy; no record, old record, unreadable, unwritable; evidence by hand, and evidence that raises.
- **The brief is sent once:** real `run_morning_brief` with a recording transport; kill after the send and before the row; the next owner sends nothing. The outbox
  alone would have sent two (show it).
- One due time starts once: two threads, one `job_started` wins; an old pool's queued run is refused.
- Real APScheduler: a missed job runs once, at once, with `scheduled_for` = its due time, and its next run is the normal one; the others' next runs are unchanged.
- Process test (extend SA-029's two-worker one): the owner is killed, a job falls due in the gap, the other runs it once; a job cut by the kill is not run again.
- Self-heal waits for the caught-up review. Switch off = today's behaviour. The scheduler still starts when the catch-up raises.
- `railway.json`: every `COPY` source of the Dockerfile matches a pattern; `docs/`, `tests/`, `*.md` at the root, `tools/` match none.

**G. Documents:** M1 (sections 5 and 7), M12 (failure table, both runbooks), KT sections 3, 9 and 12, TECHNICAL_DESIGN (jobs), the map (`catch_up.py`), guide 01, B-138's row; the
deploy window and critical job times in one place. Rebuild the Atlas after TECHNICAL_DESIGN.

**H. After the merge, watch `SA-037-W1`:** (a) the first push that mixes code and records **did** deploy its last commit; if not, take `watchPatterns` out at once; (b) one real
docs-only push made no deployment; (c) after a deploy, the record holds `started` and `well_until`, and no due time appears twice in `job_runs`. Then the runner's
rule that documents wait for code (HARNESS-30) can be looked at again.

## Left out, and why

- **A list of all 28 jobs to catch up:** the card says critical; the rest are log lines.
- **A persistent job store:** it would start late runs too, but knows nothing of a run that was cut, and could repeat it.
- **Spacing out several caught-up jobs:** few can be due together, and those pairs may overlap today.

## Phase 2: what the check settled

1. **`railway.json` is about to stop working, so part E needs another place.** The search of Railway's own documents returns, from
   `docs.railway.com/infrastructure-as-code`, "IaC vs Config as Code": Config as Code "is still read ... for existing (legacy) services",
   "New services cannot opt into Config as Code. Existing Config as Code files stop being read on 2027-01-01 (hard cutoff)". Only this excerpt was seen: the page
   itself did not open. **Read the page first**, and whether our service counts as existing. Expected choice: the watch paths as a setting of the service itself (a
   production setting, recorded here, covered by the beta grant), with the list in the M12 runbook and a test that every `COPY` source of the Dockerfile is on
   it. The health check lines SA-029 prepared for `railway.json` ([runbook](../../../modules/M12-status-runbook.md)) and `SA-029-W2`'s wording meet the same cutoff: correct
   both here. Do E last; it needs nothing from A to D.
2. **The start mechanism holds** (run on real APScheduler 3.11.3): `scheduler.get_job(id).modify(next_run_time=due)` works before `start()`; the missed job ran once, at once, and
   its next run and the others' were the normal ones. No private call is needed.
3. **Grace against interval:** over 12 fire times from 23 Dec, no one of the 28 jobs has a grace (plus the wrapper's 60 s) as long as the time to its next run. Make it a test: part A rests on it.
4. **`background_owner.gap()` returns a small frozen `Gap(since, started, cut)`** or None. `since` is `well_until`: the time taken just *before* a look that found the scheduler running, less
   60 s (it may not have started yet what was due that minute; `started` prevents a double), or with no such minute when it was switched off. Only a look moves it, never a job's write.
   An unreadable time in either field: None. Our own record not written: None.
5. **A start that could not be written** (a full disk) would leave no trace for the next owner. Then the record file is removed: no record, nothing caught up. The job still runs.
6. **No job starts once the app was asked to stop** (`stopping`, set at the signal). It would be cut within a second and, being on record as started, never run again. Refused, it falls in the gap
   and the next owner runs or tells it. `job_started` logs why it refuses.
7. **A critical run cut by a deploy is told** in the same notice ("it had started and was cut; it is not repeated"): today it is a log line. `_own` keeps the names in `cut` when the stop was no death (a
   death's own message names them); the first look that finds the scheduler running empties it.
8. **By hand, more simply:** any `job_runs` row of the job started since `due` (not `due - grace`: the self-heal writes `rl_daily_review` rows, and an earlier one is no reason to skip the 16:30 run);
   for the brief and the weekly review, the latest stored one of any active user (`load_latest_brief`, `load_latest_weekly`) dated the due day; for discovery, the newest screen's `run_date` (its
   `screen_date` is the session, not the day). `job_run_rows` and those loaders swallow errors and answer "none": read `job_runs` with a query that raises, as `core/ops/status.py::_query` does.
9. **A third barrier exists for the main book:** `autopilot.py` runs no day at or before `last_autopilot_run`. State it in the KT; do not rest on it (the guest book's was not checked).
10. **Settings:** `SCHEDULER_CATCH_UP_ENABLED` and `SCHEDULER_CATCH_UP_ALSO` in `settings/base.py` beside `SCHEDULER_ENABLED`, from `scheduler.catch_up`. Critical = `settings.WITNESS_CHECKS`. With the
    switch off, the messages of `_background_notice` keep today's words.
11. **Tests:** `test_background_owner_sa029.py` has the two-worker machine (`Machine`, `Worker`) to import or copy; its fixture resets `bo._here`. After `owner.stop()` `_here` stays set, so with point 6 a test
    that runs a wrapped job after a real lifespan needs that reset. The process test's app must run its tick through `run_recorded`.

## Phase 3: parts A to D built

Commit `b3ceba31` on `story/SA-037` (base `6a3b5a61`), 16 files. Each test file was seen red before its part was built.

| Part | Where | Tests |
|---|---|---|
| A. The record: `started`, `well_until`, `gap()`, `job_started() -> bool`, `job_running()` | `core/ops/background_owner.py`, `job_runs.py::run_recorded` | `tests/unit/ops/test_background_owner_gap_sa037.py` (26) |
| B. The decision | `services/scheduler/python/catch_up.py` (new), `log_store.job_ran_since`, `PortfolioStore.saved_on`, settings, `config.yaml` | `tests/unit/test_catch_up_sa037.py` (46) |
| C. `AutomobileScheduler.start(gap)`, the owner's message `alert_jobs_not_run`, SA-029's words | `scheduler.py`, `server.py`, `ops_alerts.py` | the same file; `test_background_alert_sa029.py`; one row in the FIX-008 list |
| D. The self-heal waits, and starts after the scheduler | `server.py` | `tests/unit/test_self_heal_waits_sa037.py` (4) |

**Where it differs from the design**

1. "It started" is `started >= due`, the same test as `job_started`, not `due - grace`.
2. After a record that cannot be read whole, `well_until` begins at the takeover and never goes back. Without that, a job the lost list held would have looked missed to the owner
   after this one, and run twice. The same rule keeps it out of a time the switch was off.
3. A run by hand is looked for first and told as the reason, also when it is too late.
4. A stored brief counts by its file's name, so one that cannot be read still stands for the run.
5. The self-heal's thread starts after the scheduler; before, a slow scheduler start could have let it begin a stock first.

**Tests run** (23 Dec, 18:35 to 18:50 IST): the new files and the ones that touch the same code (owner, server, process, status, readiness, job runs, review runs, delivery jobs, portfolio hook,
guest book, watchdog job, owner-only notices): all pass on the parked code. The broad-except guard passes. **Not run: the full suite, the undo proof, the map and document checks.**

**A crash found and explained:** the new catch-up file once ended in a segmentation fault. Its fixture closed telemetry.db while the scheduler's thread still wrote a row (the stack
names `log_job_run` and the fixture). The app never closes that connection. The fixture now waits for the job; 18 repeats in three loops at once passed.

**Owed, in this order**

1. The process test: `tests/fixtures/background_owner_app.py` runs its tick through `run_recorded` and starts through `catch_up.prepare`. Kill the owner; a job due in the gap runs once in the
   other worker; a job cut by the kill is not run again.
2. Part E (phase 2, point 1): read Railway's page first.
3. Part G, the map (`python tools/architecture_map/model/generate.py`; a new module and new settings, so both pages are built again) and `SA-037-W1`.
4. The full suite through the guard with the undo proof (`proof main..HEAD`), then a self-review of the **whole** story diff, phase 3's part too; then `review_required`.

## Phase 4: the process test, and part E settled

**The process test** (`e09086dd`, tests only): `tests/unit/ops/test_catch_up_process_sa037.py`, two real uvicorn workers and a job named and wired as the daily review, due every 6 s.

- **Missed:** supervisor and standby are held (SIGSTOP), the owner is killed, the review falls due, the standby goes on. It runs that review once, late, and the next one at its own time;
  `job_runs` holds the late run under the time it was due.
- **Cut:** the owner is killed in the middle of a review. The other worker never runs that one again, and runs the next.
- **It can fail** (tried in scratch copies): with the missed time not given to the scheduler, the first fails; with the recorded start ignored in `catch_up._judge`, the second fails.
- Both pass, and so do SA-029's four process tests, on the committed files. About 45 s together; each file can run beside the others.

**Part E, from Railway's pages** (infrastructure-as-code, config-as-code and its reference, build-configuration, healthchecks; read whole by a helper, 23 Dec):

1. "Config as Code (`railway.json` / `railway.toml`) is **deprecated**"; "Existing Config as Code files stop being read on **2027-01-01** (hard cutoff)"; "New services cannot opt into Config as
   Code." So no `railway.json`, as expected in phase 2.
2. Watch paths and the health check are settings of the service. The Railway connector's `update-service` takes `watchPatterns`, `healthcheckPath`, `healthcheckTimeout` and `drainingSeconds` (its
   schema was read; nothing was called). It says a change applies at the service's next deployment.
3. **Not stated anywhere read:** whether a push of several commits is judged by all of them or by the last.
4. The list, one pattern a line, from the Dockerfile's `COPY` lines: `/Dockerfile`, `/.dockerignore`, `/requirements.txt`, `/requirements.lock`, `/config.yaml`, `/config/**`, `/core/**`,
   `/services/**`, `/src/backend/**`, `/scripts/**`, `/src/frontend/prototypes/**`. It goes into the M12 status runbook as a block a test reads: every `COPY` source is on it; `docs/`, `tests/`,
   `tools/` and `/*.md` match none.
5. **When it is set:** after the fresh review accepts the story **and** the push that carries it is live, never before: our pushes end with a records commit, and by point 3 the code under it could be
   skipped. Then `SA-037-W1` (build sheet, H) reads the first mixed push and one docs-only push. What the runner's check after a push does when no deployment follows was not looked at: look first.

**Passages to change (part G)**, found by search; line numbers of 23 Dec. "KT" is `docs/TECHNICAL_DESIGN.md`.

| File | Lines | Now says |
|---|---|---|
| `docs/modules/M1-platform.md` | 209-210; 226-228; 339-340; 418-420 | every push redeploys; a time that passed is neither run nor recorded; not run, no row; SA-037 is open |
| `docs/modules/M12-operations.md` | 351-352; 396-398; 439; 442 | a job is lost at a redeploy; that day's run is skipped; not repeated; nothing tells |
| `docs/modules/M12-status-runbook.md` | 48; 54; 97-114 | left no run; the health check goes into `railway.json` (now: service settings); the watch paths and the deploy window go beside it |
| `docs/modules/M12-witness-runbook.md` | 106-108; 120-122 | a deploy can skip a run; "once that exists" |
| `docs/TECHNICAL_DESIGN.md` | 290-291; about 4480-4530; 5975; 6086 | catching up is SA-037's; the wrapper (it can refuse a run now); the plan; the status row |
| `tools/architecture_map/model/curated/` | `atlas/M1.yaml` 168, 180, 220; `modules/M01-platform.yaml` 11, 39, 58-65; `stores.yaml` 230 | a run due in between is not repeated; `catch_up.py` is missing; the record's new fields |
| STATE `SA-029-W2`; BACKLOG B-138 | | names `railway.json`; the self-heal now waits for a running review |

**Read again on the way** (not the self-review, which is owed on the whole diff): only the scheduler goes through `run_recorded`, so a refused run (`None`) reaches no API route. The monthly forecast is
not caught up; a start's self-heal makes a missing one.

## Phase 5: the watch paths, the documents and the map

Autopilot `1223-1854-p15`, 23 Dec 2026, Opus 5.6, handed over at its context budget. On `story/SA-037`: `6b6361c9` (main merged in first as `dc03d631`).

- **Watch paths:** the list is a `watch-paths` block in the [status runbook](../../../modules/M12-status-runbook.md), with when to set it, the rollback, the health check settings (no longer for
  `railway.json`) and the times to push. `tests/unit/ops/test_deploy_watch_paths_sa037.py` (2 tests, seen red first) holds it to the Dockerfile over every tracked file, with git as the judge of the
  patterns: each file that reaches the image deploys, and no other does. Railway's own matcher was not tried.
- **Documents:** every passage of phase 4's table, KT section 9 "A job that was missed", testing guide 12-AB, B-138's row, the card's `railway.json` lines. The map with `catch_up.py`; both pages built.
- **Two guards were red and are green:** `_drop_record`'s delete was not listed (now in the allowlist and DELETIONS.md, class cache); the KT linked a file its declared revision does not have (now plain text).
- **The runner** (`autopilot.sh`) looks for no deployment after a push, so a push that deploys nothing breaks nothing there (searched, 23 Dec).

**Tests run on the committed files** (parts beside each other): owner, gap, server, readiness and watch paths 121; catch-up, self-heal, alerts and job runs 204; the two process files 2 and 4;
map, deletions and KT checks 259; status 125. All pass. Guards: map, watches, resume, deletions, handoff size, lock, KT, broad-except: pass. **The undo proof:** `main..HEAD` 0 not proven (without the change the tests stop at an import error; with it 180 pass).
**The full suite has not run.**

**Self-review** (whole product diff read, and the decision, gap, brief and self-heal tests): no defect found. Known limits, for the reviewer to weigh:

1. When a start can be neither written nor the old record removed (a volume that turned read-only), and the volume works again within the job's grace, the next owner could run that job a second time.
2. A deploy that moves a job to a later time of the same day runs it again at the new time, as a living app would.
3. The self-heal waits before each stock, so the stock it is on when 16:30 comes can still overlap with the review (B-138).
4. `preopen_shock_check` is not caught up: a brief caught up at 08:55 can lack it. A log line says so.

**For the acceptance: the watch `SA-037-W1`** (STATE row and `config/milestones.yaml` in one commit, as `SA-029-W1` was added). After the deploy that carries the story: the record holds `started` and
`well_until`, and no due time is twice in `job_runs`. Then set the watch paths in Railway (beta grant), and read (a) the first push that holds code and ends with records: it did deploy, else take the list
out at once and redeploy; (b) one push of documents alone: no deployment.

**Owed:** the full suite through the guard on the branch's last commit, the finishing session's own self-review of `git diff main...story/SA-037`, then `review_required`.

## Phase 6: self-review, suite, proof (autopilot `1223-1906-p16`, 23 Dec 2026, Opus 5.6). Ready for the fresh review

`story/SA-037`, `c83d039e`, with main `83020823` merged in. Six sessions worked on it; this one read the whole story diff (code, tests, documents, curated map;
the generated pages only through their guards).

**Found and fixed** (`c83d039e`)

1. **An unreadable discovery screen counted as "nobody ran discovery".** `load_latest_screen()` answers None for a screen it cannot read, also for one from before a change
   of its model, and `catch_up._by_hand` took that for "no run": a doubt that ended in "run it". Now `core/discovery/screen.py::screened_on` reads the one field it
   needs and raises when it cannot; the job is then not run, and told. Four test cases seen red first, now on real files instead of a stand-in.
2. **The process test of the cut review failed once in the full suite**, on the test's own race: it read the scheduler's "due" line right after the job's "start" line, which can be
   written first. With that line held back half a second in a scratch copy, the old test fails and the new one passes.

**One more known limit** (beside the four of phase 5)

5. The gap begins 60 s before the last good look. A job that waited in the scheduler's pool for longer than that when the app went away counts as "due before the gap": it is neither
   run nor told by the catch-up, only by the outside witness and `/ops/status`. It needs all 10 threads busy at that minute.

**Checked and found right**

- No two caught-up jobs meet in the wrong order: the guest book (20:00) needs the review of 16:30, and a gap that holds both is past the review's hour of grace.
- A manual run of the trading step (`/portfolio/run-advisor`) leaves no `job_runs` row; the main book is still not traded twice, by `last_autopilot_run`.
- `run_schedule.py` starts a scheduler without a gap: as before this story.

**Checks on `c83d039e`**

- Full suite, `scripts/ci/guarded_suite.py`: PASS, exit 0 (19:15 to 19:59 IST). Main step 11,361 passed, 5 skipped, 1 expected failure, 1,007 s; browser step 62 passed, 1,663 s; peak anon 1,925 MB.
- `autopilot.sh proof main..HEAD`: "proven SA-037: fails without the change (1 error), passes with it (182 passed)"; 0 not proven.
- Broad-except, deletions, handoff, lock, resume and watch guards: OK. The map was generated again; its tests pass.

**Manifest:** 42 files, `git diff --name-status 83020823 c83d039e`; tree `5ed3ed076260`.
**Digest:** `git diff 83020823 c83d039e | sha256sum` =
`b6d076472182a50e326d3a2a6dbd51ccde0704e0ae2a356f206868d7d02611b6`.

**For the reviewer:** at acceptance, the watch `SA-037-W1` ("Phase 5", its last part) in STATE and `config/milestones.yaml`, and KT section 12's row. The watch paths are set in Railway
only after the push that carries the story.
