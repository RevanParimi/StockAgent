# SA-036 step A — implementation receipt

**Story:** [SA-036](../stories/SA-036.md), record durable outcomes for every critical job.
**Step A** of the split recorded in STATE before any code (the card: "record a split with
acceptance criteria before taking on another scope"): the one outcome contract on every job.
Profit-path step: **measure**, and through it **hold** and **sell**: once money is in stocks, a
16:30 review, a backup or a brief that did not run must show, not hide in a rotated log (the
owner's 14 Nov order: "SA-036, SA-042 and SA-035 catch a missed run once money is in stocks").

**Lane: decision path, in doubt** (STATE `review_lane`). The wrapper runs around the 16:30
review, whose tail is the advisor and the autopilot (buys and sells), and this step edits the
code between the reviews and that tail; a mistake there stops a trading day's trades. The card
also asks for the fresh-session review. **Status after this phase: `review_required`.** The next
fresh conversation performs the hard review from `REVIEW.md`; this phase's self-review does not
count as it.

## Phase

- **Implementation** (autopilot `1128-2242-p3`, code-server, Opus 5.5 at xhigh, Sat 28 Nov 2026
  from about 22:45 IST, outside a push window). Baseline **`16476fa`** (`main` with the
  in-progress record and the split). **Revision for review: `927407f`** on `story/SA-036`
  (local only, three commits: `55a634f` the code, tests and documents; `79275ab` the KT
  header's revision, which must already hold the files the KT links, as PR-034's did;
  `927407f` the map's model regenerated after `check_kt_docs.py`'s change, which the first full
  suite caught). Only a fresh review's acceptance merges it into `main`.
- **Production:** nothing read, pushed, deployed, run or sent. No model, search or paid call.
  One read of Railway's public documentation (its docs search) for the two variable names.
- **Estimate:** the card's 4 points for the whole story; step A took this phase.

## The split (STATE `sequencing_note`)

- **A (this step):** the contract, the wrapper on all 26 job ids, each job's status and counts,
  `/scheduler/status`, the inventory test, the restart test, the SA-004 review's F1.
- **B:** the monthly forecast's bounded same-month retry of a withheld envelope (SA-003 F1).
- **C:** the nightly backup archives every other file when one SQLite file is bad, and never
  prunes the newest archive that passed its drill (SA-007 F2, I1).
- **D:** the daily review records `partial` when holdings fail inside the portfolio pipeline;
  manual reruns are recorded; SA-004 I1 and I2.

## What changed [code]

- **`telemetry.db` gains `job_runs`** (`log_store.py`): one row per run with `job_id`,
  `scheduled_for`, `started_at`, `finished_at`, `status`, `expected` and `produced` (small JSON
  counts), `error_type`, `note`, `deploy_id`, `git_sha`. `CREATE TABLE IF NOT EXISTS` in the
  schema script, so production's existing file gains the table at its next open; the earlier
  tables are untouched. `log_job_run()` and `job_run_rows()`, both never raising.
- **`record_job_run()`** (`job_outcomes.py`) is the one writer: the history row, then the job's
  entry in the last-run view (`data/scheduler_job_outcomes.json`), each in its own guard, the
  view's read-modify-write under a lock (the scheduler's pool can finish two jobs together).
  `deploy_id` and `git_sha` come from `RAILWAY_DEPLOYMENT_ID` and `RAILWAY_GIT_COMMIT_SHA`
  (Railway's docs, "Railway-provided variables" and "Git variables"); empty off Railway.
  `record_job_outcome` is removed: one contract, not two.
- **The wrapper** (`services/scheduler/python/job_runs.py`): `RecordedJob(job_id, func,
  trigger, grace)` is what APScheduler runs. It notes `started_at` and `scheduled_for` (the
  trigger's latest fire time within the job's misfire grace plus a minute; none for a run no
  fire time explains), calls the job, records its outcome, then calls the after-run hooks
  (`AFTER_RUN_HOOKS`, empty: SA-042's witness and SA-034's checks register there). A job that
  raises is recorded `failed` with its error class and raised again, so `EVENT_JOB_ERROR` still
  pages. A job returning `None` is `ok` with the note "the job returned no outcome"; anything
  else that is not an outcome is `failed`, `InvalidOutcome`. `JOB_IDS` is the inventory.
- **Registration:** every one of the 24 registrations calls `self._add_job(scheduler, ...)`,
  the only call to APScheduler's `add_job`, which wraps the function. Nothing else about a job
  (id, trigger, grace, coalescing) changed.
- **Each of the 24 job methods (26 ids) returns its outcome** (four words: `ok`, `partial`, `failed`,
  `skipped_by_gate`). The rule per job, and the routine choices in it:

  | Job | ok | partial | failed | skipped_by_gate |
  |---|---|---|---|---|
  | `rl_daily_review` | SA-004's `ok` | SA-004's `partial` | SA-004's `failed` | SA-004's `empty` (every ticker disabled) |
  | `rl_monthly_forecast` | every envelope built | some | none built | no enabled ticker |
  | `ipo_refresh_am/pm` | every ladder asked for was read | a ladder not read (0 of 5: the card's case) | NSE's lists not read (stale cache) | — |
  | `ipo_deep_dive` | each due issue stored (written or already there; over the cap is not due) | some | none, or the sweep failed | `IPO_DEEP_DIVE_ENABLED` off |
  | `morning_brief`, `weekly_review` | a brief or review per active user | fewer; or an index not read (weekly) | none, or it raised | not a trading day (brief) |
  | `bhavcopy_daily_sync` | days and the action list read | a day or the action list failed | the sync raised | — |
  | `discovery_weekly` | no stage error | a stage error | it raised, or dived none of its candidates | — |
  | `ledger_cleanup_weekly`, `event_ingest_weekly`, `research_loop_weekly` | every ticker | some tickers raised | all did | the switch off, or no ticker |
  | `audit_nightly` | every matured call graded | some unpriceable, or the breach check raised | none graded of those due, or grading raised | — |
  | `data_backup_nightly` | archived and drilled, the off-site copy confirmed or none configured | a configured copy not confirmed | the archive or its drill raised (still raised: it pages) | — |
  | `company_events_am/pm` | the feed's `ok` | its `partial` | its `failed`, any other word, or it raised | the feed off, or an NSE holiday |
  | `preopen_shock_check` | ran | — | raised | its `skipped` reason |
  | `atlas_*` (3) | ran | a store's prune failed (retention) | an error (recompute), no database (rollup) | Atlas off |
  | `ops_watchdog`, `macro_*` (2), `rl_calendar_update` | ran | — | raised | — |
  | `watch_report` | delivered, or nothing to report | watches listed, not delivered | raised | — |
  | `scorecard_monthly` | scorecard saved, evidence emailed | evidence not built or email not accepted | scorecard not saved | — |

  Counts are named by unit (`{"reviews": 16}`, `{"ladders": 5}`); a job with nothing to fall
  short of has `produced` only (news entries, deep dives of discovery). `note` (at most 300
  characters) says what is missing; `detail` keeps the job's own fields (view only).
- **The daily review** (SA-004 review F1): summarize, the missing-detail line and the summary
  log are one helper; when the earlier record of the same session cannot be merged, the job
  logs it and counts this run alone, so the alerts and the portfolio pipeline still run. Its
  SA-004 record is now the `detail` of `rl_daily_review`'s entry; the merge reads it there, or
  once under the old key `daily_review`, which the first new write drops.
- **The monthly forecast** names each withheld ticker (`AnalysisUnavailable` or the gate's
  `InsufficientDataError`) and each failed one. The log text "Will retry on the next scheduled
  run" (twice in `generate_forecast.py`) now says that nothing retries before the caller's next
  run (the monthly forecast on the 1st; a restart's self-heal for a managed ticker).
- **Additive returns:** `refresh_ipo_cache` also returns `ladders` (asked for, read; the cache
  file keeps its shape); `run_morning_brief` and `run_weekly_review` also return `users_due`.
- **`GET /scheduler/status`:** `last_runs` lists all 26 ids, each with its last run or `null`.
- **Guards taught the wrapper:** the architecture map's job reader and `check_kt_docs.py` read
  `_add_job` registrations and skip the wrapper's pass-through.

## Tests

- **New: `tests/unit/test_job_runs_sa036.py`** (107 tests). Expected values are written out
  from the card and the scenario (the 26 ids by hand; times worked in IST).
  - Inventory: the 26 ids; with every switch on, every registered job is a `RecordedJob` for
    its id, trigger and grace; the source registers only through `_add_job` and its ids, slots
    expanded, are the 26.
  - Record: one row and one view entry with every field (Railway variables set, and unset);
    history and view after a restart (connection closed, store reopened); an existing
    `telemetry.db` without the table gains it and keeps its rows; a dead history still writes
    the view and an unwritable view still writes the history; 16 jobs finishing together keep
    every entry; the old `daily_review` key is dropped.
  - Wrapper: a raising job is recorded `failed` and raises; through a real
    `BackgroundScheduler` with the scheduler's own listener, the crash alert still fires; a
    dead recorder or store never breaks the job, and the job's own exception is the one
    raised; hooks get the record and a raising hook is harmless; no hook registered yet; what
    `None`, a bad status and a non-dict prove.
  - `scheduled_for`: 16:33 belongs to 16:30; 12:05 to 12:00 (not 09:00); 12:07 on a 5-minute
    cron to 12:05 (the latest, not the first); on the minute; past the grace, none; Saturday
    for a weekday job, none; a registered run's time is its minute.
  - Each job (all 24 methods, 26 ids): a healthy run, a short run and a crash where the job
    has them; the card's IPO refresh with 0 of 5 ladders through the real `refresh_ipo_cache`
    (`partial`, `{"ladders": 5}` against `{"ladders": 0}`); every gate reads
    `skipped_by_gate` with a note; the monthly forecast names `NOANALYSIS, TATAMOTORS` as
    withheld and `BROKEN (RuntimeError)` as failed; the forecast's source no longer promises a
    retry.
  - Daily review: probe R1's three shapes (`"attempts": [1]`, `"runs": "two"`, an outcome as
    a list with this run failing): the pipeline runs once, the run counts alone, the warning
    says so; a well-formed record still merges; a pre-contract record merges once and its key
    goes; counts, note, `scheduled_for` 16:30 IST and `started_at` with the wrapper's clock
    pinned to Mon 5 Oct 16:31:20 IST.
- **Changed to the contract:** `test_job_outcomes.py` (the view's new shape; the status route),
  `test_daily_review_outcomes_sa004.py` and `test_review_outcomes_feedback_sa004.py` (the
  registered job through its wrapper; the record under `detail`; `empty` is
  `skipped_by_gate` as a run), `test_scheduler_news_telemetry.py`, `test_ipo_deep_dive.py`,
  `test_company_events_pr006.py` (a holiday is now recorded, as its gate),
  `test_brief_your_stocks_pr008.py`, `test_weekly_scorecard_pr002.py` (`users_due`),
  `tests/hermetic.py` (the two Railway variables declared).
- **Mutants** (each applied, three test files run, the file restored): 13 of 13 caught:
  registration unwrapped; a raising job swallowed; `empty` read `ok`; the F1 fallback removed;
  short ladders read `ok`; a dead history skipping the view; the first fire time instead of
  the latest; a gate-withheld ticker not named; a failing hook breaking the job; no deploy
  identity; the view lock removed; the status route listing only recorded jobs; a short audit
  read `ok`.
- **Focused:** every scheduler-related test file (the scheduler, audit, rl, ops, delivery,
  discovery, IPO, architecture-map folders), before the last fixes: 2,800 passed, 4 failed and
  3 errors, all from the old view key and the map's model, then fixed; after: the touched files
  662 passed, the map's guard and generators 200 passed, the new file 107 passed.
- **Guards:** `tools/architecture_map/model/check.py` match (model, trees and page rebuilt);
  `scripts/docs/check_kt_docs.py` errors []; `scripts/ci/check_watches.py` 39 open, each with
  its row; `check_broad_except.py` OK (two new handlers logged or marked, two stale entries
  pruned).
- **Full suite on `79275ab`** through the memory guard (`scripts/ci/guarded_suite.py`,
  `.stockai` Python 3.13.5, hermetic), 23:17 to 23:37 IST: **FAIL**, main step 8,382 passed,
  5 skipped, 1 xfailed, 1 failed (peak anon 1,450 MB): the map's guard,
  `model.json` stale for `check_kt_docs.py`'s line count (edited after the model was
  generated); browser step 61 passed (peak anon 2,033 MB). Fixed in `927407f` (model, trees,
  page regenerated; the guard's file 123 passed).
- **Full suite on `927407f`: PASS** through the memory guard, 23:37 to 23:58 IST: main step
  8,383 passed, 5 skipped, 1 xfailed, 0 failed (6m55s, peak anon 1,401 MB); browser step 61
  passed (13m15s, peak anon 1,927 MB); no process left behind. Anon 986 MB at the start, 946 MB
  at the browser step's start.

## Documents

KT section 9 (a new "Job outcomes" part: the wrapper, the four words with an example each, the
counts, `scheduled_for`, the deploy fields, the crash path, the hooks, the forecast's withheld
tickers, the backup's rule, the limits), its daily-review outcomes (the run's status, the
record under `detail`, the unmergeable record) and limits, the data table (`job_runs`; the
view), section 11's observability list (SA-036's steps B to D) and the header's revision;
`ARCHITECTURE.md`, `CODEBASE.md` (the tree, the status route), `PRODUCT_MAP.md`,
`RL_DESIGN.md`; the testing guide's 01-A and 01-C, and a new case 01-H. The architecture map's
curated M1.2 (files, code, logic), regenerated, its page rebuilt.

## Self-review [code inspection; not the fresh review]

- **The tail still runs regardless (AUD-084):** the only new code between the harvest and the
  pipeline is the guarded cohort count, whose fallback reads no file; the outcome is built
  after the pipeline. If building it raised, the pipeline has already run, and the wrapper
  records `failed` and the crash alert fires.
- **Nothing a buy, sell, size or grade reads changed:** the reviews, the pipeline call and its
  argument, the forecast's generation and the IPO enrichment are as they were; the forecast's
  change is its exception text.
- **A failed run overwrites the view's entry** with an empty `detail`. A later same-session
  review then has no earlier record to merge. Before, a run that crashed wrote nothing, and the
  earlier record stood; it mattered only when a crash fell between two runs of one session.
  The history keeps both runs.
- **APScheduler** sees an object with `__call__(*args, **kwargs)`; its argument check passes
  and the memory store does not pickle it. The two company-event slots pass `args=[slot]`
  through.
- **Volume:** about 20 rows a weekday (the macro news three times, the company events and the
  IPO refresh twice, the rest once or rarer), small text; no retention, like the other
  telemetry tables.

## Limits and what the reviewer should look at

- **A helper that swallows its own failure** is read as its normal result: the cost rollup
  after its first query, `run_watch_report` and `run_watchdog` returning their empty shape. The
  record is as good as what the job can see; SA-034's checks look deeper.
- **Manual reruns** (`POST /scheduler/daily-review`, the startup self-heal) are not recorded
  (step D).
- **The daily review's `last_runs` moved** from `daily_review` to `rl_daily_review.detail`.
  Nothing in the code reads it; the testing guide's 01-A says where it is now.
- **Adversarial checks suggested:** a job that returns its outcome with a non-JSON value in
  `produced`; the view file replaced by a list; two jobs at the same minute (23:00-23:45);
  a restart inside the 16:30 review's misfire grace (`scheduled_for` should be 16:30); the
  probe R1 shapes against the baseline (the pipeline does not run there).

## Review input

- Baseline `16476fa`, revision `927407f` (`story/SA-036`, local only, three commits). The
  message of `55a634f` says "23 job methods"; there are 24 (26 ids).
- `git diff 16476fa 927407f | sha256sum` =
  `3b2887efb3efd614b3ee6bfbd84cb99a660d479162ad9324df41124b13b9f253` (32 files, +2202 −246).
- Manifest [SA-036-A-manifest.json](SA-036-A-manifest.json) (32 files, git blob and SHA-256
  per file): review-input SHA-256
  `7a9922ae6a5da7a68d33c733aa1dd17efff95750d075e727c24430daf1ed72ef`;
  `kt_manifest.py verify … --rev 927407f`: mismatches [].

## Production watch (proposed, added with acceptance)

`SA-036-W1`, read-only, from the first full day after the deploy that carries it, deadline a
week later: `GET /scheduler/status` (an owner session) or `telemetry.db`'s `job_runs` by a
`railway ssh` read. Passes when every job due since the deploy has one row per run with
`deploy_id` and `git_sha` equal to the deploy's, none reads `InvalidOutcome`, and the 16:30
review's row matches its log line's counts. Fails when a due job has no row, or a row's status
contradicts its log (for example `ok` beside a logged "FAILED").
