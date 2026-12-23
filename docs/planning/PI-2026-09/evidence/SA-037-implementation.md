# SA-037 — implementation receipt

Card: [SA-037](../stories/SA-037.md). Status: **in progress**. Phase 1: autopilot `1223-1816-p11b`, 23 Dec 2026, Opus 5.6, handed over at its
context budget. Base `f2df3faa`. Design only: no code, no branch, nothing uncommitted.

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

**E. `railway.json` (new):** builder `DOCKERFILE` and `watchPatterns` for the copied paths of point 8 plus `/Dockerfile`, `/.dockerignore`, `/railway.json`. No health check lines (they wait for `SA-029-W2`),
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
