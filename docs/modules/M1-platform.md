# M1 Platform and runtime: deep dive

Card [MOD-1](../planning/PI-2026-09/stories/MOD-1.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured in production by a read-only read on 1 Dec 2026, about 00:59 to 01:30 IST (deploy `e394416a`, commit `a1fab4c`). Counts, sizes, dates and settings only. |
| **[C]** | Read from the code, or from the code of a library at the version production runs |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

Production runs Python 3.11.18, uvicorn 0.54.0, APScheduler 3.11.3 and openai 2.32.0 **[M]**.

## 1. In one tree

```
M1 Platform and runtime
├── 1.1 Boot .......... each of 2 web workers runs the same start-up; one wins the right to run
│                       background work
├── 1.2 Scheduler ..... 28 timed jobs in that one worker; each run that finishes leaves a record
├── 1.3 Config ........ environment variable > config.yaml > the code's fallback, read at start
├── 1.4 Storage ....... one Railway volume at /app/data: files and SQLite
└── 1.5 LLM access .... two OpenRouter client factories that name each failed call; one other
                        path calls the models directly, unwatched (6.1)
```

**What makes this module hard to see:** two processes run the same code, and only one does the
background work: the one that holds a localhost port (`services/api/server.py::_acquire_singleton_lock`).
The other tries the port every 5 seconds and takes the work over when the first one's process is
gone (`core/ops/background_owner.py`) **[C]**.

### 1.1 Boot: the self-checks and where their lines go

Five checks run in **each** worker, before the lock (`server.py::lifespan`) **[C]**.
`telemetry.db` keeps only WARNING and above (`log_store.py::SQLiteLogHandler`), so a check's
"all good" line reaches only the console. Until LOG-1 (30 Nov) that meant Railway's log, kept
about 30 days.

| Check | Good line | Bad line |
|---|---|---|
| Volume mounted (`server.py::_log_volume_check`) | INFO | in production an ERROR beside it; elsewhere INFO (`volume mounted : False`) |
| `managed_tickers.json` (same function) | INFO, lists every ticker | WARNING (missing or unreadable) |
| Search-call counter (`api_usage.py::log_boot_state`) | INFO | WARNING (file absent) |
| Run history (`run_logger.py::log_boot_state`) | INFO | WARNING (`telemetry.db` holds fewer rows than the file) |
| Industry lens files (`server.py::_log_lens_check`) | INFO | ERROR |

Then the calendar check (`_ensure_calendar_file`) fetches holidays only when the file is missing,
unreadable or **lacks the current year**; it does not judge what a year holds (see 7).
Such a fetch also rewrites **next** year's entry **[C]**.

**The owner worker only** then starts: the self-heal thread, the scheduler, the chat-turn and
login-session sweeps, and the outbox drainer (M9). The other worker serves requests and watches; at a
takeover it runs the same steps (`server.py::_start_background_work`) **[C]**.

**Measured, 30 Nov** (the console file, from LOG-1's deploy at 10:13): 12 start-up sequences for
6 deploys (2 workers each); 12 `volume mounted : True`; 6 `Singleton lock held by another
worker`; 6 scheduler starts, each "27 jobs registered"; 6 self-heals finished **[M]**.

### The self-heal (what boot does to the learning data)

`server.py::_self_heal_rl`, 10 s after start **[C]**:

- For each managed stock, in its own sector: make this month's forecast if it is missing, then
  run a daily review for each trading day of this month that has none.
- A checkpoint, `data/self_heal_checkpoint_<YYYY-MM>.json`, skips stocks already done this month.
- A failed forecast leaves the stock **not** done, so the next start retries it.
- A failed **backfill review** still marks the stock **done** for the month (B-104).
- Its reviews are recorded as manual `rl_daily_review` runs (section 5).
- In production no failed forecast, backfill or self-heal line is in `app_logs` **[M]**. Files
  exist for May to November **[M]**.

## 2. Data it keeps

Everything under `data/` is on the Railway volume and survives a redeploy. **[M]** The volume had
4,290 MB free of 4,838 MB; `data/` held about 509 MB (decimal MB; DELETIONS.md's 4,614 for the
same volume counts 1,048,576 bytes a MB).

### 2.1 Files and databases M1 writes

| Path | What one record is | Who else reads it |
|---|---|---|
| `data/telemetry.db` (12 MB, plus 4 MB WAL **[M]**) | tables below | watchdog, `/ops/errors`, `/scheduler/status`, reports |
| `data/scheduler_job_outcomes.json` | each job's **last** run and its own detail | `GET /scheduler/status`, watchdog |
| `data/self_heal_checkpoint_<month>.json` | stocks the self-heal finished | self-heal only |
| `data/nse_holidays.json` | `{year: [holiday dates]}` | `nse_calendar.py` (every trading-day question) |
| `data/ops_alerts_state.json` | the model-failure streak, last alert times | ops alerts only |
| `data/atlas.db` (2.7 MB, plus 4 MB WAL **[M]**) | the Atlas user plane (below) | outbox, audit, universe |

**`telemetry.db` tables** (`services/data/stores/log_store.py`) **[M]**:

| Table | One row | Rows on 1 Dec | Cap |
|---|---|---|---|
| `llm_calls` | one recorded model call (the analyst's whole retry loop is one row): caller, model, tokens, time, success, failure class and status, the run and the stock it was about (DATA-4; empty on older rows and on calls about no one stock). **No prompt or answer text** | 20,118 since 2 Jul (172 failed) | none |
| `app_logs` | one WARNING or ERROR line, with run id and ticker if inside an analysis | 13,461 since 2 Jul | none |
| `run_summaries` | one finished analysis | 2,152 | none |
| `data_health` | what one analysis received | 2,173 | none |
| `job_runs` | one scheduled run (and each manual review session) | 31 (since 29 Nov) | none |
| `budget_readings` | one provider balance read | 0 (the first read is due 1 Dec 06:25) | none |
| `request_attempts` | one model, search or market-data request sent, retries included (SA-025) | none yet: about 4,400 a day since 24 Dec | 90 days; older months in the backup's bucket (M12, 1.5) |
| `cost_by_user_day` | model calls and tokens per user and UTC day | 101 days from 22 Aug | rebuilt per day |
| `error_issues`, `error_issues_archive`, `error_backlog_cursor` | the operations backlog (M12) | `error_issues`: 426 | 90 days, copy kept |

**`atlas.db`, the user plane** **[M]**: `users` 2, `instruments` 19, `user_instruments` 19,
`user_advice` 210, `outbox` 394, `outbox_archive` 6, `sessions` 2, `ticker_verdicts` 0.

- `ticker_verdicts` is empty because nothing calls `VerdictStore.publish_projection` **[C]**. The
  same class is still the only way the portfolio reads stored forecasts
  (`services/data/verdict_store.py`).
- `users.db` (the account identity: 2 users, 2 sessions), `chat_sessions.db` (2 chat turns) and
  `scores.db` (2,149 score rows, 1 archived) sit beside it **[M]**. M10 and M3 own their detail.

### 2.2 What else is on the volume (sizes) **[M]**

| Folder or file | Size | Owner module |
|---|---|---|
| `backups/` (15 files, 7 archives) | 185 MB | M12 |
| `market_cache/` (555 files) | 110 MB | M2 |
| `predictions/` (2,831 files) | 73 MB | M4 |
| `logs/` | 52 MB | see section 3 |
| `rl/` | 22 MB | M4 |
| `scores.db` | 19 MB | M3 |
| `prediction_quarantine/` | 9 MB | M4 |
| `portfolio/` (304 files) | 5 MB | M5 |

Each other folder or file is under 3 MB.

### 2.3 What is **not** on the volume (gone at a restart) **[C]**

- **The scheduler's job list and next-run times** (APScheduler's in-memory store).
- **The live log view** (`GET /ui/logs`): the newest 1,000 lines, held in memory **per worker**
  (`services/api/log_buffer.py`). It shows whichever worker answers, and the scheduler's lines
  are only in the owner's.
- **The lock** itself: a port held by the process.
- **Settings:** read at start.

### 2.4 How files are written

- `core/utils/atomic_io.py`: temp file then rename, so a reader never sees half a file. Used by
  the job-outcomes view, the holiday file and the alert state **[C]**.
- The self-heal checkpoint uses a plain `write_text` (B-104) **[C]**.
- The outcomes view also takes a file lock, because both workers can write it
  (`job_outcomes.py::record_job_run`). The managed list's lock
  (`log_buffer.py::managed_tickers_lock`) is taken **only by promotion and demotion**; the owner's
  dashboard routes and the re-seed below do not take it **[C]**.
- **The managed list re-seeds itself:** if `managed_tickers.json` is missing, empty or unreadable,
  the first reader writes the `scheduler.tickers` list over it
  (`log_buffer.py::load_managed_tickers`) **[C]** (B-110). That is five automobile stocks:
  `config.yaml`, with `SCHEDULER_TICKERS` not set in production **[M]**.
- SQLite runs in WAL mode (the `-wal` files above); the nightly backup copies each database
  through SQLite (`services/data/backup.py::_snapshot_sqlite`) **[C]**.

## 3. Logs it writes

| Log | Holds | Survives a redeploy? | Read it |
|---|---|---|---|
| Console archive, `data/logs/console/<IST day>.log(.gz)` | every record at INFO and above, uvicorn's access lines and Python warnings; secrets and emails masked | **yes**, never pruned | `railway ssh`, `zcat` |
| `telemetry.db.app_logs` | WARNING and above; **not masked** | yes | SQL, `/ops/errors` |
| `telemetry.db.llm_calls` | one row per recorded model call (not the search shadow's, 6.1), without prompts or answers | yes | SQL |
| `data/logs/llm_log/<day>.jsonl` | **only part of those:** the calls recorded through `record_llm_call`. The research run's ticker lookup, analyst and aggregator calls go through `run_logger.log_llm_call`, which writes `agent_calls.jsonl` and `llm_calls`, not this file | yes | file |
| `telemetry.db.job_runs` | one row per job run: due, started, ended, status, counts, deploy, commit | yes | SQL (`/scheduler/status` shows the last-run view, not this history) |
| `data/logs/run_summaries.jsonl`, `agent_calls.jsonl` (`run_logger.py`) | per analysis and per agent call | yes | file |
| `data/logs/analysis_rich.jsonl` (19 MB **[M]**) | the full record of each analysis (`analysis_logger.py`); closed months move to the bucket after 90 days (M12, 1.5) | yes | file; `scripts/ops/readable_analysis.py` prints it as plain text |
| `data/logs/data_health.jsonl`, `decision_gate.jsonl`, `search_shadow.jsonl` (14 MB **[M]**), `api_usage*.json*` | M2 and M3 records | yes | file |
| `GET /ui/logs` | newest 1,000 lines of one worker | **no** | the app (owner) |
| Railway's own log | the whole console, `print()` and uvicorn's supervisor lines | about 30 days | `railway logs` |

- **Only Railway has** `print()` output and the supervisor's lines (for example `Child process
  died`): the supervisor never imports the app (LOG-1) **[C]**.
- **Lines that are lost or reach fewer places [C]:**
  - The config loader runs before logging is set up. Its `[config] loaded` line is lost (0 in 30
    Nov's file for 12 starts **[M]**). Its warnings ("no config.yaml", a bad `CONFIG_FILE`) would
    reach only Railway's log **[I]**.
  - `app_logs` drops the telemetry store's own warnings (`log_store.py::SQLiteLogHandler`), so
    "job_run write failed", "llm_call write failed" and "telemetry off" are only in the console.
- **A finished day is gzipped when a later record is logged** (and 15 minutes after midnight at
  the earliest). At 00:59 on 1 Dec, 30 Nov was still a plain file (last line 23:54); one
  `/health` request turned it into `.gz` **[M]**.
- **30 Nov's file** (from 10:13): 12,961 lines, 109 KB gzipped, with job, boot and web-access
  lines. About 80% of the lines are yfinance's `Pandas4Warning` and its extra lines (B-94)
  **[M]**.
- **Secrets:** no line of the console files held a configured secret (LOG-1's check, the same
  night), and no `app_logs` row (13,461 checked against 9 configured secret values) held one or
  changed under the console's mask **[M]**. `app_logs` is not masked and is inside the nightly
  backup, so this is today's fact, not a guarantee.

## 4. What it deletes

Checked against [DELETIONS.md](DELETIONS.md) and the guard's list
(`scripts/ci/check_deletions.py --list`): **every delete M1 makes is listed; nothing was
missing.** LOG-2 step C2 (`eb659b3`) is not deployed yet, so on 1 Dec production still wrote over
step C2's files (for M1, `managed_tickers.json`) without keeping the old version **[M: the
deployed commit]**.

| What | When | Where it goes |
|---|---|---|
| Chat turns older than 7 days | each start (owner) | `chat_turns_archive` |
| Expired login sessions | each start, and 23:20 (`retention.py::_prune_sessions`) | deleted (a login, not a record) |
| Delivered messages after 30 days, dead ones after 180; verdict rows after 400 | 23:20 `atlas_retention` | the `_archive` tables; nothing goes if the copy fails |
| Value history beyond 400 points | 23:20 `atlas_retention` | the account's `archive/` |
| One UTC day's cost rows | 23:15 rollup | rebuilt from `llm_calls` in the same call |
| A finished day's plain console file | after its gzip reads back the same | the `.gz` |
| Overwritten in place: the outcomes view, the self-heal checkpoint, the alert state | as written | disposable in DELETIONS.md (each run is in `job_runs`) |
| The holiday file's year, replaced by a fetch | boot or 31 Dec | DELETIONS.md calls it a cache that is fetched again. The fixed dates alone are added to the entry, never put in its place (FIX-104) |
| The live log view's lines past 1,000 | as they arrive | memory only; each is also in the console archive |
| **Account deletion** (`atlas_store.py::delete_user_completely`, `delete_user_turns`, `log_store.py::anonymize_user`) | when an account is deleted | erased: its portfolio folder, user rows (cascading), chat turns and archived rows that name it. Its model-call rows stay, with the user id cleared |
| A stock's `user_instruments` row (`remove_user_instrument`) | when it leaves an account | deleted: an index that `scripts/atlas_etl.py` rebuilds |
| `managed_tickers.json`, re-seeded (2.4) | when it is missing, empty or unreadable | written over; step C2's kept copy is not deployed yet |

## 5. When it runs

**Boot** runs at every deploy, restart and replaced worker. **Every push to `main` redeploys,**
docs-only pushes included, until Railway's watch paths are set
([runbook](M12-status-runbook.md#what-a-push-deploys-and-when-to-push)).

The scheduler (`services/scheduler/python/scheduler.py::_build_scheduler`) uses cron times in
`Asia/Kolkata` (production's `TZ` too **[M]**), merges missed runs into one (`coalesce`), and
runs jobs on APScheduler's default pool of 10 threads, one instance per job (library defaults,
not overridden) **[C]**. `rl.scheduler_max_workers: 1` runs the 16:30 review one stock at a time.

| Grace (late start allowed) | Jobs and times (IST) |
|---|---|
| 15 min | `preopen_shock_check` Mon-Fri 08:45 |
| 30 min | `company_events_am` Mon-Fri 08:15, `company_events_pm` Mon-Fri 18:30, `macro_market_news` Mon-Fri 09:00, 12:00, 15:00, `morning_brief` Mon-Fri 08:50 |
| 1 h | `rl_daily_review` Mon-Fri 16:30, `macro_daily_news` Mon-Fri 07:30, `ipo_refresh_am` 08:00, `ipo_refresh_pm` 17:45, `ipo_deep_dive` 19:00, `bhavcopy_daily_sync` Mon-Fri 19:00, `guest_book_daily` Mon-Fri 20:00, `data_backup_nightly` 23:30, `audit_nightly` 23:45, `atlas_universe_recompute` 23:00, `atlas_cost_rollup` 23:15, `atlas_retention` 23:20, `ledger_cleanup_weekly` Mon 03:30, `event_ingest_weekly` Sat 10:00, `research_loop_weekly` Sat 11:00, `scorecard_monthly` 1st 02:00, `rl_calendar_update` 31 Dec 23:00 |
| 2 h | `rl_monthly_forecast` 1st 09:00, `discovery_weekly` Sat 12:30, `weekly_review` Sun 18:00 |
| 3 h | `watch_report` Sun 20:00 |
| 6 h | `ops_watchdog` 06:30, `provider_budget_read` 06:25 |

**A job that fell due while no scheduler ran** (a deploy, a crash, a stopped scheduler) is caught up or told
**[C]** (`services/scheduler/python/catch_up.py`). The library cannot: the job list is in memory, and a new
scheduler plans from now. So each new one first reads the background owner's record: until when the last
one was seen running, and when each job last started.

| What the record shows | What happens |
|---|---|
| Due since then, never started, still inside its grace and on the same day | it runs at once, once. Example: a deploy from 16:29 to 16:36, and the 16:30 review runs at 16:36 |
| Due since then, never started, too late or on another day | not run; one critical notice names it, its time and why |
| It started, whatever became of it | never run again: it may have traded or sent. One that a stop cut is named in the notice |
| Someone ran it by hand since: a `job_runs` row, or that day's stored brief, weekly review or discovery screen | not run; told. A run by hand that is still going cannot be seen |
| No record, one that cannot be read whole, or our own cannot be written | nothing is caught up, and nothing told but a log line |

- **Which jobs:** the ten of `ops.witness.checks`, and `scheduler.catch_up.also` (`guest_book_daily`,
  `discovery_weekly`), which decide buys. Any other missed job is a WARNING in the log; it waits for its next time.
- **One due time starts once.** The job's wrapper notes each start in the record before the job does anything, and refuses
  a due time that has started before. It also refuses to start a job once the app was asked to stop: that run counts as missed.
- **Not caught up, though it matters:** `rl_monthly_forecast`. The self-heal at a start makes a forecast that is missing.
- The self-heal waits while a review or a forecast runs, so the two do not review one stock side by side.
- **Off:** `scheduler.catch_up.enabled: false`. What was missed is then neither run nor told.

**One record per run** (`job_runs.py::run_recorded`): the job returns `ok`, `partial`,
`failed` or `skipped_by_gate` with counts; a raise is recorded `failed` and raised again. The row
is written **after** the job returns, so a run whose process is killed leaves **no row** **[C]**.
A normal stop does not wait for a running job: uvicorn ends its process by the stop signal once its
connections are closed (the real app on the code server, 23 Dec: the job was cut after 0.4 s) **[C]**.
From 29 Nov to 1 Dec 01:00 there were 31 rows, all `ok` except one `partial` review **[M]**: 30
Nov's 16:30 run reviewed 26 of 41; the other 15 had `no_forecast_row`, because their forecasts
begin on 30 Nov and the session reviewed was 27 Nov.

## 6. Settings

**How a value is chosen** (`src/backend/shared/config/settings/loader.py::cfg`) **[C]**: a named
environment variable that is set and not empty wins; else `config.yaml`; else the code's
fallback.

| Trap | Result |
|---|---|
| An environment variable set to `""` | ignored silently |
| A value that does not parse (`SCHEDULER_ENABLED=enabled`) | `ValueError` at import: the app does not start (reproduced locally, 1 Dec) |
| A key in neither place, with no fallback | the variable's text, unconverted |
| `config.yaml` malformed | refuses to start |
| `config.yaml` missing | one warning (to Railway's log only, see 3); every fallback applies |
| Any change | needs a restart: values are read at start |

| Setting (environment variable) | Repository | Production | Changes |
|---|---|---|---|
| `scheduler.enabled` (`SCHEDULER_ENABLED`) | false | **true** [M] | any job runs at all |
| `scheduler.catch_up.enabled` (`SCHEDULER_CATCH_UP_ENABLED`) | true | default | a job missed while the app was away is run late or told (section 5) |
| `scheduler.feedback_cron` (`FEEDBACK_CRON`) | `30 16 * * mon-fri` | same [M] | the review's time |
| `auth.required` (`AUTH_REQUIRED`) | not set: false | **true** [M] | whether an anonymous request acts as the owner |
| `atlas.enabled` (`ATLAS_ENABLED`, a rollback switch) | true | true [M] | the outbox drainer and the three Atlas jobs |
| `llm.model_fast` (`LLM_MODEL_FAST`) | `deepseek/deepseek-v4.1-flash-1214` | `deepseek/deepseek-v4.1-flash-1017` [M], before MODEL-1 | fast tier |
| `llm.model_reasoning` (`LLM_MODEL_REASONING`) | `xiaomi/mimo-v2.6-pro` | same [M] | reasoning tier |
| `llm.model_bulk` (`LLM_MODEL_BULK`) | `deepseek/deepseek-v4-flash` | same [M] | bulk tier |
| `advisor.narrate_model`, `events.model` | `deepseek/deepseek-v4.1-flash-1214` (both) | set after the reads of this page | the two roles with a model of their own (below); "" gives each its tier again |
| `llm.timeout_seconds` (`LLM_TIMEOUT_SECONDS`) | 120 | 120 [M] | each HTTP step of a model call |
| `agent_execution.max_retries` (`MAX_RETRIES`) | 3 | 3 [M], variable not set | three agents' own retries (6.1) |
| `decision_gate.mode` (`DECISION_GATE_MODE`) | record | **enforce** [M] | M3 |
| `rl.learning_mode` (`RL_LEARNING_MODE`) | observe | observe [M] | M4 |
| `logging.console_archive.enabled` (`CONSOLE_ARCHIVE_ENABLED`, a rollback switch) | true | true [M] | the console archive |
| `SINGLETON_LOCK_PORT` (environment only) | 59321 | not set [M] | the lock's port |

Of a fixed list of platform variable names, these were set in production: `SCHEDULER_ENABLED`,
`AUTH_REQUIRED`, `DECISION_GATE_MODE`, `RL_LEARNING_MODE`, `PORT`, `TZ` **[M]**. Other
variables, such as keys, were not listed.

### 6.1 Model access

Two factories build every SDK client, a sync and an async one
(`services/clients/llm_client.py::get_llm_client`, `get_async_llm_client`) **[C]**. Each of their
calls is observed: a failure gets a class (credits, auth, rate limit, network, unreadable answer,
other), a line `[llm] <CLASS> ...`, and the class and status in `llm_calls` (`llm_failures.py`). Every request that leaves, the SDK's
own retries included, is also one row in `request_attempts` (`llm_attempts.py`, SA-025), as is every
search and market-data request (`request_attempts.py`).
The caller still gets the same answer or error **[C]**.

**One path is not observed:** the search shadow posts straight to OpenRouter's model endpoint
(`services/data/fetchers/search_shadow.py::search_web`, run after analyses, within its weekly
budget). It has no failure class, is not in the failure streak or the credits alert, and writes no
`llm_calls` row, so the cost rollup misses it too. An HTTP error or a timeout logs nothing; it is
only in `search_shadow.jsonl` **[C]** (B-111). Since PR-044 a deep dive's own second search is in
`llm_calls` as `second_search`, with its failure class; the streak and the credits alert still miss it.

| Tier | Used for (see M1.5 in TREES.md) |
|---|---|
| fast | the chat's tool loop, the pre-open shock rating |
| reasoning | the analyst and aggregator, the feedback agent, thesis review, investment case, bare judge |
| bulk | ticker lookup, advice narration, the weekly headline, forecast helpers, dossier, ingestion, research, IPO extraction |
| `advisor.narrate_model` | a purchase's company sentence, the morning brief's words; empty: the reasoning tier |
| `events.model` | typing company filings and news; empty: the bulk tier |

The last two were chosen by `scripts/role_bench.py` on our own data (PR-012, MODEL-1); the fast tier by
`scripts/tier_replay.py` (MODEL-1), which also kept the reasoning and bulk tiers where they are.

**Retries stack** (B-105) **[C]**:

```
one call by the feedback agent, thesis reviewer, forecast path or research analyst
└── the caller's own loop, up to 3 attempts
    │   the three agents: agent_execution.max_retries; again only after a timeout or rate limit
    │   the analyst (unified_analyst.py::_call_llm): its own fixed 3; again after a timeout,
    │   a rate limit or an unexpected non-API error
    │   any other API error ends the loop
    └── inside each attempt, the SDK: 1 try + 2 retries (openai 2.32.0's default; the
        factories set none) on timeouts, connection errors, 408, 409, 429 and 5xx
```

- So it is up to **9 HTTP tries** when each failure is a timeout or a rate limit. A run of 5xx or
  connection errors stops after the SDK's 3.
- **The retries are hidden:** the three agents write one `llm_calls` row per attempt of their own;
  the analyst writes **one row for its whole loop**.
- **Chat** can reach 12 (2 models, 2 tries each, the SDK's 3), held back by a soft 45 s budget a
  turn (`ui_data.py::_chat_completion`).
- Two narrators set `max_retries=0` (one try): `brief.py::_call_narrator` (45 s timeout) and
  `portfolio/explain.py::_call_model`. The advisor's narrator keeps the SDK's 2 retries.
- **120 s is not a total:** httpx applies it to each connect, read and write **[C]**. In
  production, 93 of 20,118 recorded calls took over 120 s in one row (92 succeeded; the longest
  1,811 s) **[M]**. The table cannot say whether those were hidden retries or slow answers
  **[I]**.

**Alerts** (`core/delivery/ops_alerts.py`) **[C]**: the first credits refusal of an IST day tells
the owner at once. Ten failed calls in a row raise a streak alert, at most once per 6 hours,
**and the alerts layer sends one of each kind a day** (`alerts.py::emit_alerts` drops a repeat of
the same date and kind). So a second outage on the same day tells nobody. Since 24 Nov: 1,267
calls succeeded and 2 failed, both unreadable answers **[M]**.

## 7. How it fails

| Failure | What happens | What alerts | What does not |
|---|---|---|---|
| A job raises | `failed` row with the error's class | a critical alert to the owner (`job_crashed_<id>`, once a day) | |
| A job returns `partial` or `failed` | the wrapper writes the row and sends nothing | four jobs send their own: the 16:30 review (zero or partial output), `discovery_weekly` (zero dives; paper reviews: zero, or partial when at least 3 and over a tenth of those due were missed) and `event_ingest_weekly` (zero), `audit_nightly` (partial); the watchdog (M12) judges some stores | the wrapper has no alert for the other jobs |
| A job's time passes during a restart | the twelve jobs of section 5 run late, once, while inside their grace; else not run, **no row** | a critical notice for one of the twelve that is not run; the outside witness, down and then up | another job: a WARNING only |
| A job's process is killed while it runs | work stops, **no row**, and the run is not repeated. A normal stop cuts it too, within a second **[C]** | the notice of the takeover names the job (next rows); a job cut by a deploy is told at the next start, when it is one of the twelve | another job: a WARNING only |
| `telemetry.db` cannot be written | the row is dropped; the last-run view still updates | nothing: the store's own warnings are kept out of `app_logs` | only the console says so |
| A late start inside a running process, past its grace | skipped; the library logs "was missed by" (WARNING, so it reaches `app_logs`) | via the operations backlog | 0 such rows since 1 Oct **[M]** |
| The scheduler fails to start | the owner worker builds a new one at once, then after 5, 30, 60 and 300 s **[C]** | a critical notice when it is back, or at the second failed try; `/ops/status` is RED meanwhile | `/health` stays `ok` |
| The owner worker dies (an out-of-memory kill, say) or misses uvicorn's 5 s ping, which a separate thread answers | the other worker gets the port within seconds and runs the schedule; uvicorn's replacement becomes the standby **[C]** | an ERROR line and one critical notice, with the job that was cut | the supervisor's line reaches only Railway. Not seen: 30 Nov had 2 starts per deploy **[M]** |
| A bad environment value or malformed `config.yaml` | the new process does not start | Railway's deploy view **[I]** | |
| The volume is not mounted | the app writes to the container's own disk, lost at the next deploy; the managed list is re-seeded (next row) and the self-heal spends model calls on it **[I]** | an ERROR at the start; `/ready` answers 503 `storage_unusable` | the ERROR is stored on that same disk; nothing asks `/ready` by itself |
| `managed_tickers.json` is missing, empty or unreadable | the first reader writes five automobile stocks over it, so the 16:30 review's list becomes those **[C]**. Production keeps no old copy until step C2 deploys | one WARNING | no alert (B-110) |
| A model provider fails | calls fail by class | the credits alert and the streak alert (once a day each) | a second outage that day; a streak count lost between the two workers (B-108) |
| **NSE has no list for the coming year on 31 Dec** | only the fixed national dates are written; see below | the job is `partial` with a note, so `/ops/status` is AMBER for 7 days; two WARNINGs at 31 Dec, and one more there and at each start while the year has no moveable holiday | no message is sent |

**A coming year's holiday list** (B-103; FIX-104, built 31 Dec 2026, not deployed yet)

```
31 Dec 23:00, rl_calendar_update asks for the next year (calendar_updater.py::run_dec31_update)
├── NSE's holiday API answers with that year ─► its dates REPLACE the year's entry; ok
├── else yfinance ─► nothing for a future year (_fetch_from_yfinance returns None)
└── else the six fixed national dates only ─► ADDED to the year's entry; partial, with a note
what counts as a holiday: the file's dates and the built-in list's together
```

- **2027 is in the built-in list** (`nse_calendar.py::_HARDCODED_HOLIDAYS`): the 10 weekday and
  9 weekend dates of NSE's circular NSE/CMTR/78111 (22 Dec 2026). The job cannot drop them **[C]**.
  Before FIX-104 production knew 2 of the 10: its file, last written on 5 May 2026, holds only the
  six fixed dates **[M]**.
- **The job's note says which case it is:** the built-in list has the year, so nothing is missing;
  or it does not, and NSE's circular has to be added to it **[C]**.
- **`reload_holidays` warns** while this year or the next holds only fixed dates. It runs when a
  worker takes up the background work, and after each fetch **[C]**.
- **A fetched list still replaces the year's entry,** so a date added to the file by hand gives way
  to NSE's own list. Dates in the built-in list always stay **[C]**.
- **Only the worker that ran the job reloads** the calendar; the other keeps its start-up list
  until it takes the background work over or restarts **[C]**.
- **Every year needs this once:** if NSE's API does not list 2028 by 31 Dec 2027, add its circular
  to the built-in list before the first moveable holiday **[I]**.

## 8. Check it in production

Nothing here changes data; command 1 does write an access line to the console, which can also
gzip the day before. Run `railway ssh` from StockAgent; open databases with `mode=ro` and import
nothing from the product that sets up logging (B-41). Replace `<day>` with an IST date.

```bash
# 1. The web process answers (says nothing about the scheduler)
curl -s https://stockagent-ai.up.railway.app/health
# 1b. Can the worker that answers use its storage, and do the scheduled jobs have an owner?
curl -s -w ' %{http_code}\n' https://stockagent-ai.up.railway.app/ready

# 2. The console archive and the model-call files
railway ssh "ls -l /app/data/logs/console /app/data/logs/llm_log"

# 3. Start-ups in one day's file: expect 2 per deploy. Today's file ends .log, a finished
#    day's .log.gz (a late second part is <day>.2.log.gz)
railway ssh "cd /app && zgrep -c 'StockAgent startup sequence' data/logs/console/<day>.log.gz"

# 4. The last 24 hours' job runs by status
railway ssh "cd /app && python -B -c \"import sqlite3; db=sqlite3.connect('file:data/telemetry.db?mode=ro', uri=True); print(db.execute('SELECT job_id, status, COUNT(*) FROM job_runs WHERE started_at >= strftime(\\\"%Y-%m-%dT%H:%M:%S\\\",\\\"now\\\",\\\"-1 day\\\") GROUP BY 1,2').fetchall())\""

# 5. The 2027 holidays: False when 10 Mar 2027 is not a trading day (file and built-in list)
railway ssh "cd /app && python -B -c \"from datetime import date; from core.intelligence.rl.nse_calendar import is_trading_day; print(is_trading_day(date(2027, 3, 10)))\""
```

- `GET /scheduler/status` (owner session) shows every job's last run and the provider balances.
  It reads files, so either worker answers the same **[C]**.
- A job with `last_runs` null has not run since the outcome contract, or its switch is off.

## 9. Open questions

Each is a [BACKLOG](../planning/PI-2026-09/BACKLOG.md) entry:

| Entry | Question |
|---|---|
| **B-103** | Will 2027's moveable holidays be in the calendar? Yes from FIX-104's deploy: they are in the built-in list. **Due live before 10 Mar 2027** |
| **B-104** | Should a failed backfill review keep the stock open for the next start? |
| **B-105** | Is up to 9 HTTP tries per call wanted, and should the hidden ones be counted? |
| **B-106** | Should the cost rollup count calls from 23:15 to 05:30 IST? It missed 379 of 15,005 (2.5%) over 100 days **[M]**; nothing reads the table yet |
| **B-108** | Should a second model outage in a day be told, and the streak be locked across both workers? |
| **B-110** | Should a lost or unreadable managed list be re-seeded silently? |
| **B-111** | Should the search shadow's model calls be observed and recorded? |

Already listed or carded: B-41 (probes can write), B-92 (nothing stops the console archive
filling the volume), B-94 (the yfinance warning), B-95 (an API crash never reaches the
operations backlog), SA-042 (an
outside witness), SA-025 (count real provider calls).
