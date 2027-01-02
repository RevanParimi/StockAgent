# M12 Operations: deep dive

Card [MOD-12](../planning/PI-2026-09/stories/MOD-12.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured by read-only reads on 3 Dec 2026, 02:21 to 02:27 IST and twice more about 04:30 to 04:55, through `railway ssh`: counts, sizes, dates, status words and logger names (`analysis_data/mod12-reads-1203/`, git-ignored). Production ran `bf9d2d5`, the commit cited here. No product module was imported (one read imported the uvicorn library). Nothing was written or sent. Backlog figures are the issues as stored after the 2 Dec 06:30 run (rows to 04:02 IST; 304 later rows not yet read), judged at 02:21 on 3 Dec by the backlog's own rules copied into the read. Some counts are over Railway's logs saved on the build box on 30 Nov |
| **[C]** | Read from the code at `bf9d2d5` |
| **[L]** | Reproduced on the build box with the real product code, delivery stubbed, in a scratch folder, with one test thread beside the archive's own. Python 3.13 and uvicorn 0.54.0 there; production runs 3.11.18 and 0.55.0, whose logger settings were read and match **[M]** |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

## Read this first

M12 is how you learn that something broke, and what is left to read afterwards. **It places no order
and sizes nothing** **[C]**. The routine side is healthy: of 74 job runs recorded since 29 Nov,
69 read `ok`, 5 `partial` (four daily reviews, one monthly scorecard) and none `failed`; last night's
backup passed its restore drill; the volume is 12% full **[M]**. Six things matter more.

1. **A problem that happens every day is raised for two days, then never again.** The error backlog
   raises a problem while it is new, back after a quiet week, or suddenly more frequent **[C][L]**.
   432 problems were on file after 2 Dec's morning run and **none has ever been triaged**. 62 were
   still happening and not raised; 22 of them were seen on 3 or more of the last 7 days, among them the warnings of the
   email outage that began 26 Nov **[M]**. The daily "needs triage" notice went out on all 32
   days from 1 Nov to 2 Dec and did not close once, so its arrival alone tells you nothing.
   **B-194.**
2. **Two kinds of crash never reach the warning store.** A web request that crashes is kept only in
   the console and its archive; a background thread that crashes is not even in the archive, only in
   Railway's own log (about 30 days) **[L]**. Neither has been seen: no such crash in the saved 30 days, and on 1 and
   2 Dec the console's warnings and errors, leaving out Python warnings, were exactly as many as
   the warning store's rows (180 and 417) **[M]**. **B-95.**
3. **A watchdog notice that fails to send is not sent again.** The code means to retry it; it
   cannot **[C][L]**. A "resolved" notice that fails is lost; a weekly one waits a week. Not seen:
   all 41 watchdog notices since 1 Nov were queued **[M]** (queued is not received, B-173).
   **B-195.**
4. **Silence does not mean healthy.** Until FIX-057 the Sunday heartbeat went by email only: the one
   of 29 Nov failed at the mail server **[M][I]** while the watchdog's run read `ok` (B-156). It now
   goes to the owner by the Inbox, push and email, and a run whose heartbeat no channel could take is
   recorded `partial`. Nothing outside the product watches it yet: the outside witness
   (SA-042, section 1.4) is built and stays off until you follow its
   [runbook](M12-witness-runbook.md) **[C]**.
5. **The low-balance warning for the model provider cannot fire.** The OpenRouter key has no
   spending limit, so what is left reads "unknown" (both readings, 1 and 2 Dec) **[M][C]**.
   **Setting a monthly limit on the key is yours** (SA-035, decision D3). The refusal alert and the
   failure-streak alert work without it. **B-197.**
6. **The nightly archive leaves two things out.** The macro news feed and the monthly scorecards
   are not in it (B-118, B-193) **[C]**. Since 29 Dec an encrypted copy of each night's archive is
   also in a bucket outside the volume (DATA-1) **[M]**.

**What this deep dive found** (no code changed; none of it reaches a buy, a size or a grade):

| Entry | In one line |
|---|---|
| **B-194** | A problem that keeps happening leaves the owner's list after two days (**I would promote this one**) |
| **B-195** | A watchdog notice that is not delivered is not sent again |
| **B-196** | A second model-failure streak on the same day sends nothing |
| **B-197** | The OpenRouter balance warning cannot fire while the key has no limit (yours: set one) |
| **B-198** | The data volume is growing several times faster than LOG-2 estimated |
| **B-199** | The daily cost rollup never counts calls made after 23:15 IST (nothing reads it yet) |
| B-95 (updated) | The crashed web request is now reproduced; a crashed thread reaches only Railway's log |
| B-94 (updated) | One library's warning is most of the console on the volume too |
| B-172 (updated) | The 29 Nov watchdog heartbeat was among the lost emails |
| B-175 (updated) | A deleted account's id would also stay in the warning store |

## 1. In one tree

```
M12 Operations: finds out that something broke, and keeps what is needed to see why
├── 12.1 Watchdog ......... core/ops/watchdog/ : 06:30 daily; the watch report Sunday 20:00
├── 12.2 Error backlog .... core/ops/error_backlog.py : every warning and error, grouped
├── 12.3 Ops alerts ....... core/delivery/ops_alerts.py, core/ops/provider_budget.py (06:25)
├── 12.4 Backups .......... services/data/{backup,restore,offsite}.py : 23:30 daily
├── 12.5 Logs ............. console, console archive, telemetry.db, data/logs/
└── 12.6 Status ........... core/ops/status.py : GET /ops/status, one verdict; asked at 06:30 too
```

TREES.md draws each flow and KT section 10 the rules. What follows is what they do not show.

### 1.1 How a problem reaches you **[C]**

```
something goes wrong
├── a scheduled job raises ................ job_runs "failed" + one critical alert
├── a job catches its error, says failed .. job_runs "failed"; the ERROR line only, via the backlog
├── the worker that runs the jobs dies ..... one critical alert, with the job that was cut
├── a job writes nothing, or only part .... an alert (daily review, discovery, events, audit)
├── 10 model calls fail in a row .......... one critical alert (at most one a day, B-196)
├── a model call is refused for credits ... one critical alert, the first of the day
├── a provider balance runs low ........... one warning a day (OpenRouter: cannot fire, B-197)
├── a check in config/milestones.yaml ..... the 06:30 ladder (1.2)
├── a deployed story acts wrongly ......... its production watch: next 06:30, then every 7 days
├── any other warning or error ............ app_logs ─► backlog ─► daily notice, for 2 days (B-194)
├── a web request crashes ................. console and its archive only (B-95)
├── a background thread crashes ........... Railway's log only (B-95)
└── one of 10 critical jobs does not run,
    does not finish, or ends partial/failed  Healthchecks.io ─► Discord (SA-042; off until
                                             HC_PING_KEY is set)
every notice goes to the owner alone: Inbox record, push, email (email failing since 26 Nov);
the witness's messages come from outside the app, in a Discord channel
```

A job that **catches** its own error and returns `failed` raises no crash alert
(`scheduler.py:696-707` listens for raised errors only). Among them: weekly discovery, the IPO jobs,
the morning brief, the weekly review, the calendar update, both macro news jobs, the nightly audit,
the monthly scorecard, the pre-open check, the balance read, the watchdog and the watch report
(`scheduler.py`, their `return failed(` lines); the price-file sync, the universe recompute and the
cost rollup also report `failed` without raising. The 06:30 watchdog names a job that was due and left no run (SA-034), and the status report colours
one that missed or failed (section 1.7).

### 1.2 The watchdog (12.1) **[C][M]**

The registry, `config/milestones.yaml` (counted 2 Dec; FIX-057 added 4 invariants: the two delivery
channels, the morning brief and the Sunday review, [M9](M9-delivery.md) section 7): 1 dated milestone, 14 invariants and 54 production watches
(3 checked by code, 51 waiting for a person to confirm). The ladder (`engine.py:142`) is a pure
function:

```
satisfied ─► "resolved" once if it was not before, then silent
else unknown (the check crashed) ─► warning every day
else past its deadline ─► critical every 7 days, with no end
else window open, or no window ─► warning every day (a check may ask for weekly;
     a monthly entry warns once a month)
else the window is near ─► info once
else silent
```

- A watch speaks on the daily run only for a **violation**: critical, again when there are more or
  another stock, and every 7 days (`engine.py:103-139`). Everything else waits for Sunday.
- At 06:30 on 2 Dec **[M]**: 11 entries satisfied; 3 warned (`error_backlog_triaged`,
  `backup_recoverable`, `sector_keys_named`); the IPO verdict gate pending, not yet due. 51 watches
  in state, all pending, none ever violated. The 29 Nov watch report: 0 passed, 35 waiting, 6 need
  your eyes, 0 failed, delivered.
- `backup_recoverable` reminds **weekly** while no off-site target exists, daily if the restore
  drill flagged data (`checks.py:434-445`).
- A check can carry a "prep" that does safe work when its window opens (`runner.py::_run_preps`,
  `prep.py`). No entry carries one today.
- `registry_is_current` compares the deployed registry with GitHub's, with `GITHUB_TOKEN`
  (set **[M]**).
- **When the send fails** (`runner.py:216-226`): the state is meant to stay put if delivery raises.
  `emit_owner_alerts` never raises and the runner ignores its answer, so state always advances.
  Reproduced: delivery refused, the "resolved" notice recorded `delivered: false`, the state saved,
  the next day silent **[L]**. The line the product logs then says "will retry on next emit"; there
  is no next emit for a notice that is not due.

### 1.3 The error backlog (12.2) **[C][M]**

```
app_logs rows after the bookmark ─► text normalised (numbers, ids, symbols, paths masked)
  ─► fingerprint ─► one issue: count, daily counts (30 days), last run ids and tickers
state:  back after 7 quiet days, within 2 days ─► regressed
        else first seen within 2 days ─► new
        else seen within 7 days ─► ongoing        else quiet
spiking: today's or yesterday's count >= 10 and above mean + 3 sd of the 14 days before
raised: open and (new or regressed)  |  open or acknowledged and spiking  |  fixed and back
```

- **It reads only when asked**: by the 06:30 check, or `GET /ops/errors` and `/digest`. Those reads
  **write** (they fold new rows into issues), so a read-only probe must not call them.
- A warning once a day, read each morning: raised on days 1 and 2, never on days 3 to 7 **[L]**.
- The watchdog's own text says it "warns once a day while an issue is untriaged"
  (`milestones.yaml:163`). It warns only while some issue is **raised** (`checks.py:724-753`).
- `config.yaml:205` says no registry entry names the `error_backlog` check; one does.

| As stored on 2 Dec, judged 3 Dec **[M]** | Issues |
|---|---|
| On file (all `open`) | 432 (84 of them at ERROR level) |
| Raised (10 new, 2 regressed, 1 spiking) | 13 |
| Still happening, not raised | 62 |
| Quiet | 357 |
| Pruned (unseen 90 days), copies kept | 9 |
| Ever came back after a quiet week | 72 |

The seven seen on 5 or more of the last 7 days and not raised, all warnings: the feedback agent
(since 2 Jul, 2,983 times), the seasonal calendar (18 Jul), the scheduler (21 Aug), the factor
regime (9 Sep), the backup (29 Sep), and the two email-delivery loggers (26 Nov) **[M]**. One
**error** of the daily review, first seen 21 Jul and seen 138 times, last on 1 Dec, is not raised
either: it is the "no forecast for this stock" skip (`daily_review.py:709-716`), which the daily
review's partial-output alert reports too.

### 1.4 Ops alerts (12.3) **[C][M]**

| Alert | When | How often | Since 1 Nov **[M]** |
|---|---|---|---|
| Job crashed | a job raises (`scheduler.py:696-707`) | once a day per job | 0 |
| Zero output | discovery deep dives (`:806`), event ingest (`:1831`), daily review (`:1171`) | once a day per job | 0 |
| Partial output | daily review (`:1178`), nightly audit (`:1568`) | once a day per job | 14, all queued (the daily review's on 8 days from 20 Nov to 2 Dec) |
| Model failure streak | 10 failed calls in a row (`ops_alerts.py:83-104`) | meant: once per 6 h; real: once a day | 0; the last on 22 Oct |
| Credits refused | the first call of a day (IST) refused for credits (`:236`) | once a day | 0 |
| Low balance | the 06:25 read under a threshold (`provider_budget.py:324`) | once a day per provider | 0 |
| Background work lost | the worker that ran the jobs died, or its scheduler stopped (`ops_alerts.py::alert_background_lost`) | once a day per kind; deaths 1, 2 and 3 are kinds of their own, and so is the end of an outage you were told of | added later |

- **Once a day is the sent-log's rule**: an alert's key is date, kind and symbol (`alerts.py:76`),
  and a delivered one is not sent again that day. So a second failure streak seven hours after the
  first passes the 6-hour throttle, **moves its time stamp**, and sends nothing **[L]**. B-196.
- The streak count lives in `data/ops_alerts_state.json` behind a lock held inside one process;
  two web workers run, so counts can be lost and one worker's success resets the other's streak
  **[I]**.
- The day is the process's day; production sets `TZ=Asia/Kolkata`, so it is IST **[M]** (the
  Dockerfile does not set it).
- **Balance read, 06:25**: OpenRouter `GET /key` and Serper `GET /account`, one try, 10 s. A failed
  read is "dark", unknown, never 0. Readings **[M]**: OpenRouter `ok` on 1 and 2 Dec with **no
  limit**, so nothing left to judge (`provider_budget.py:125-146`, `:326-329`); Serper 28,859
  credits, then 28,398.
- **The outside witness (SA-042)** **[C]**: ten jobs (`config.yaml` `ops.witness.checks`) ping
  Healthchecks.io at the start and end of each run, through the job wrapper's hooks
  (`job_runs.py`, `core/ops/witness.py`). `ok` and a gated run ping success (`ok`,
  `skipped:gate`); `partial` and `failed` ping `/fail` with a status word such as
  `partial:ladders 0/5`. Healthchecks.io posts to Discord when a ping is missing or says fail,
  so it works with the app, its scheduler and email all down. Only the check's slug and the
  word leave the app; one sender thread, one try, 3 s, never retried, never in the job's way.
  **Off until `HC_PING_KEY` is set**; the account, the Discord channel and the variable are
  yours: [runbook](M12-witness-runbook.md).

### 1.5 Backups (12.4) **[C][M]**

```
23:30 ─► zip of data/, less: backups, market_cache, tavily_cache, nse, macro_news, eval,
         and today's console file
         SQLite stores copied through SQLite's own backup call
     ─► restore drill on a scratch copy (ledgers compared with the previous archive)
     ─► keep the newest 7, plus the newest that passed and the newest whole one
     ─► off-site copy, encrypted, only if the drill passed ─► ?! no target set: skipped
     ─► status written ─► ?! the drill failed: the job raises ─► critical alert
```

`backup.py:54`, `:68`, `:195-200`, `:342-380`, `:427-478`. On 3 Dec **[M]**:

- 7 archives on the volume, 26 Nov to 2 Dec, 25.5 MB rising to 33.4 MB (200 MB together).
- Last night's: 4,771 files, 233 MB unpacked; nothing left out; drill passed with no warning (4
  ledgers compared, 6 databases, 43,866 rows). The four newest record a passed drill; the three
  older sidecars hold no drill field.
- Largest inside it, packed: predictions 6.1 MB, the search shadow's log 5.2, `analysis_rich.jsonl`
  5.1, `scores.db` 4.7, `analysis_readable.log` 3.4, `telemetry.db` 2.5.
- The console file of a day goes in the **next** night's archive, after it is gzipped.
- After the backup, the run logs' closed months, and those of `telemetry.db`'s `request_attempts`, go to
  the same bucket and leave the volume at 90 days, each compared there first (`history.py`;
  TECHNICAL_DESIGN, "Run logs by month") **[C]**.
- Off-site: a bucket, in use since 29 Dec (DATA-1) **[M]**. Nothing is emailed (CLEAN-007).
- Restore is by hand: `python -m services.data.restore fetch --dest <empty folder>` or
  `drill <archive>`; neither writes into `data/` (KT section 10, "Backups and recovery").
- A night when the job never runs is not reported until two are missed (the status may be 36 hours
  old, `checks.py:363`; KT section 10).

### 1.6 Logging, the hub (12.5) **[C]**

`configure_logging` (`log_store.py:814`) is called by the server (`server.py:68`) and by each
command-line workflow. It hangs these on the root logger:

```
a log record
├── console (stderr; uvicorn's access lines on stdout), INFO and above ... Railway, about 30 days
├── console archive, INFO and above ............. data/logs/console/<IST day>.log, kept for good
│     masked: keys, tokens, email addresses; plus uvicorn's own lines and Python warnings
├── app_logs in telemetry.db, WARNING and above . message only, cut to 4,000 characters, NOT masked
└── the web page's live view, last 1,000 records  memory only, lost at every restart; owner only
      (server.py:73-74, services/api/log_buffer.py, GET /ui/logs and /ui/logs/stream)
not through logging: print(), uvicorn's supervisor lines, a thread's own crash trace
```

- **Why a web crash misses app_logs** **[C][M]**: uvicorn logs it on `uvicorn.error`, which passes
  to `uvicorn`, which passes no further (`propagate: false`, read in production). The warning
  store's handler is on the root only. The console archive attaches itself to `uvicorn` too
  (`console_archive.py:416-429`), so it has the line.
- **Why a thread crash misses both** **[L]**: Python prints it to the error stream
  (`threading.excepthook`), never through logging. The product's own thread bodies are mostly
  wrapped, so this is latent **[I]**.
- `LOG_LEVEL` is read by the forecast and review workflows (`generate_forecast.py:52`,
  `daily_review.py:85`), whose call sets the root level again when the server imports them; the
  server itself passes INFO. Unset in production **[M]**. Setting it above INFO would thin the
  console and its archive **[I]**.
- **What the stores hold of people** **[M]**: of 14,058 `app_logs` rows, none holds an email
  address, a configured secret's value or a key shape; 43 hold one account's id (the "no push
  subscription" warning of B-174). The backlog's normalised text holds no account id.
  `llm_calls` holds a user id on 28 of 21,314 rows, cleared when an account is deleted
  (`log_store.py:742`). The deletion clears neither `app_logs` nor `cost_by_user_day`, which also
  has a user id column (`log_store.py:212-218`) (B-175).

### 1.7 Status (12.6) **[C]**

Added by SA-041 (11 Dec 2026). KT section 10, "Production status", has the rules; the
[runbook](M12-status-runbook.md) how to ask and what each reason means.

- **One question, one colour**, from what the parts above already record. Nothing is fetched: a
  source is judged by the calls the app made anyway.
- **Asked three ways**: `scripts/ops/fetch_status.py` with `OPS_READ_TOKEN`, an owner's session on
  `GET /ops/status`, and the 06:30 watchdog as its run ends, which then pings the witness's
  `ops_status_green` unless the verdict is RED.
- **It sits beside the watchdog, not on it.** They share limits (`watchdog.degradation`) and the
  rule for a stale IPO capture (`degradation.open_issues`), but the report reads the stores itself,
  so a watchdog that died shows as a missed job.
- **It alerts nobody by itself**; only the missing ping does.

## 2. Data it keeps

All under `data/` on the volume, and surviving a redeploy, except the registry, which is in the
repository.

| Path | One record | Now **[M]** | Written by / read by | Backed up |
|---|---|---|---|---|
| `data/watchdog_state.json` | each entry's last state, level and notice day | 15 entries, 51 watches | watchdog / watchdog | yes |
| `data/ops/watch_report.json`, `watch_report_state.json` | the last Sunday report; watches already reported passed | 29 Nov; 0 | report job / sessions, the next report | yes |
| `config/milestones.yaml` | the registry (in the repository) | 15 entries, 54 watches | people / watchdog | git |
| `telemetry.db`: `error_issues` | one problem, normalised | 432 | backlog / watchdog, `/ops/errors` | yes |
| `telemetry.db`: `error_issues_archive`, `error_backlog_cursor` | a pruned or re-triaged copy; the bookmark | 9; 1 | backlog | yes |
| `data/ops_alerts_state.json` | the failure streak; last alert times | streak 0 | ops alerts / ops alerts | yes |
| `data/delivery/alerts_sent.jsonl` | one alert and whether it was sent or queued | 442, 13 Jul on (all kinds) | alerts / Inbox, dedupe | yes |
| `telemetry.db`: `budget_readings` | one provider's balance at one time | 4 | balance job / `/scheduler/status`, the credits alert | yes |
| `telemetry.db`: `job_runs` | one job run | 74, from 29 Nov | every job (`job_runs.py:181`) / the watchdog's missed-job checks, `/ops/status` | yes |
| `data/scheduler_job_outcomes.json` | the latest run per job | 23 | the same wrapper / `/scheduler/status`, the review recorder | yes |
| `data/backups/*.zip` and sidecars; `backup_status.json` | one night's archive; the last run | 7, 200 MB | backup / watchdog, restore | the archives are the backup |

`telemetry.db` is 13.2 MB with a 4.2 MB write-ahead log **[M]**.

## 3. Logs it writes

This section is the product's logging map (12.5). Each module's file says what its own lines mean.

**`telemetry.db`** (`log_store.py:121-247`; kept with no cap but for `request_attempts`, in the nightly
backup):

| Table | One row | Rows, since **[M]** |
|---|---|---|
| `llm_calls` | one model call: caller, model, tokens, latency, success, error class | 21,314, 2 Jul (184 failed) |
| `app_logs` | one warning or error | 14,058, 2 Jul (3,766 errors) |
| `run_summaries` | one analysis run: tokens, cost, errors | 2,383, 26 Aug (51 with errors) |
| `data_health` | one run's data gate | 2,404, 26 Aug |
| `cost_by_user_day` | a UTC day's calls and tokens per account, rebuilt from `llm_calls` at 23:15 IST, so calls after that are never counted (B-199); no product code reads it | 109, 103 days from 22 Aug |
| `job_runs` | one scheduled run | 74, 29 Nov |
| `budget_readings` | one balance read | 4, 1 Dec |
| `request_attempts` | one request sent, retries included: kind, host, model, run id, outcome, tokens, cost. 90 days here, older months in the bucket; `scripts/ops/run_cost.py <run>` reads both | 35,055 on 31 Dec, 24 Dec |
| `error_issues` and its two helpers | section 2 | |

**Files in `data/logs/`** (appended to; in a new month the run logs that no product code reads back are
renamed to `<log>.<month>.jsonl` and go to the bucket; the two counter files are rewritten; `api_usage.json` restarts each month, the old month kept in
`data/archive/logs/api_usage_months.jsonl`, `api_usage.py:83-97`):

| File | One line | Size, lines, since **[M]** | Who reads it |
|---|---|---|---|
| `console/<day>.log`, `.log.gz` | the whole console | 5 files, 0.8 MB, 30 Nov | people |
| `llm_log/<date>.jsonl` | one model call (`llm_client.py:155-210`) | 3 files, 0.2 MB, 30 Nov | local tools only |
| `agent_calls.jsonl` | one model call of an analysis (`run_logger.py:52`) | 2.2 MB, 5,833, 26 Aug | people |
| `run_summaries.jsonl` | the copy of `run_summaries` | 1.4 MB, 2,383, 26 Aug | people |
| `analysis_rich.jsonl` | one analysis, in full | 20.6 MB, 26 Aug | people; as plain text with `scripts/ops/readable_analysis.py` |
| `data_health.jsonl` | the copy of `data_health` | 3.4 MB, 2,404, 26 Aug | people; the app reads the table |
| `api_usage.json`, `api_usage_events.jsonl` | the month's search counters; one run's calls | events: 1.4 MB, 2,778, 31 Jul | counters: the event feed and a watchdog check; events: people |
| `decision_gate.jsonl` | one skipped or flagged decision | 0.2 MB, 356, 28 Sep | people (M3) |
| `search_shadow.jsonl`, `search_shadow_budget.json` | one analysis's shadow searches | 18.5 MB, 578, 20 Nov | people (M11) |
| `reported_financials.jsonl` | one analysis's block of filed figures (PR-021) | not deployed yet | people (M2) |

**The console archive** (LOG-1; `console_archive.py`): a day is gzipped from 00:15 IST by whichever
worker logs first; the plain file goes only after the copy reads back the same; a line for a gzipped
day starts a second part; nothing is ever deleted; its own failures are complained of at most hourly.
Size **[M]**: 30 Nov 0.11 MB gzipped (part of a day), 1 Dec 0.23, 2 Dec 0.40. **Python warnings are
13,090 of 2 Dec's 20,349 records and 78% of its characters**; six places in one library, yfinance's
`Pandas4Warning`, are 71% on their own (B-94). Python warnings go to the archive and not to
`app_logs` (`console_archive.py:393`).

**What is lost at a redeploy** **[C]**: the live view's 1,000 records, a job that runs
when the stop comes, and a job due meanwhile that is not caught up (section 5). The console beyond Railway's 30 days is no longer
lost (LOG-1). **Not in `app_logs` by design:** the store's own warnings, so a failed write of a job
run, a balance reading or the cost rollup shows in the console and its archive only
(`log_store.py:779-780`). **Never written** to a store we keep: `print()`, uvicorn's
supervisor lines (a worker that died), a thread's crash trace, anything logged before logging is set
up (DELETIONS.md, "Outside the code").

LOG-1 gave the archive, verified in production (LOG-1-W1 passed on 1 Dec). [LOG-2](DELETIONS.md)
made every delete of a record archive first; it is deployed, and its watches LOG-2-W1 to W4 are
still open.

## 4. What it deletes

Checked against [DELETIONS.md](DELETIONS.md). Every delete call of these files is listed there
(`scripts/ci/check_deletions.py`). Three things it did not name are added: a thread's crash trace,
the 4,000-character cut, and the backup status written over.

| What | Where | Kept first? |
|---|---|---|
| Local backups beyond the newest 7 and the protected ones | `backup.py:358-380` | copies of live data |
| Off-site copies outside the rota (7 nights, 4 weeks, 12 months); half-made `.part` files | `offsite.py` | copies |
| A day's plain console file | `console_archive.py:212-240` | after its gzipped copy reads back the same |
| A run log's closed month older than 90 days | `history.py::_leave` | after the bucket's copy, fetched again, equals it byte for byte |
| A month of `request_attempts` older than 90 days | `history.py::_leave_table` | the same, all its rows or none |
| A backlog issue unseen for 90 days (never an active one) | `error_backlog.py:822` | copied to `error_issues_archive` |
| A re-triaged issue's old row | `error_backlog.py::_save` | copied first |
| One day's `cost_by_user_day` rows | `log_store.py:605` | rebuilt in the same call |
| The sent-log's older lines (past 4,000, keeping 2,000) | `alerts.py:184-215` | to `data/archive/delivery/` |
| Overwritten in place: watchdog state, ops-alert state, the watch report's state, the job outcomes view | section 2 | bookkeeping (listed); the watch report keeps dropped parts; every run stays in `job_runs` |
| Overwritten each night: `backup_status.json`, and the new archive's sidecar when its drill is marked | `backup.py:324`, `:404` | each night's summary is also a console line (added to DELETIONS.md) |

Not a delete but a cut: `app_logs` keeps the first 4,000 characters of a message (`log_store.py:735`);
the console archive keeps it whole.

## 5. When it runs

| Job | When (IST) | If missed | Writes |
|---|---|---|---|
| `provider_budget_read` | 06:25 daily | runs up to 6 h late | `budget_readings`; maybe a warning |
| `ops_watchdog` | 06:30 daily | 6 h | state; notices; Sunday heartbeat (Inbox, push, email) |
| `watch_report` | Sunday 20:00 | 3 h | the report; one message |
| `atlas_cost_rollup` | 23:15 daily | 1 h | `cost_by_user_day` |
| `data_backup_nightly` | 23:30 daily | 1 h | the archive, drill, status |
| Console gzip | after 00:15, checked every 10 minutes by logging | next record | `.log.gz` |
| Crash, zero, partial, streak and credits alerts | as they happen | | sent-log; message |
| Error backlog refresh | the 06:30 check, or an owner's read | | issues |

"If missed" holds across a restart or a redeploy too for `ops_watchdog` and `data_backup_nightly`, on the same day:
`catch_up.py` runs them late, once, or you are told ([M1](M1-platform.md), section 5). The other jobs of this table
are then skipped until their next time, with a WARNING and no `job_runs` row **[C]**.

`scheduler.py:479-483`, `:511-515`, `:626-674`. The jobs run in one of the two web workers only
(the lock, `server.py::_acquire_singleton_lock`); when that one dies the other takes them over within
seconds and you are told ([M1](M1-platform.md), section 7).

## 6. Settings

| Setting | Default and production | Changes |
|---|---|---|
| `watchdog.enabled`, `.hour`, `.minute` | true, 06:30 | the daily watchdog (`config.yaml:169`) |
| `watchdog.prep_enabled` | true; no entry uses it | safe preparation steps |
| `watchdog.volume_free_warn_mb` | 500 | warn below this free space |
| `watchdog.volume_warn_days_ahead` | 60 | warn this many days before that line is reached, at the last month's pace (DATA-1) |
| `watchdog.outbox_dead_rows`, `.outbox_waiting_minutes`, `.delivery_job_grace_hours` | 2, 120, 3 | a failing or stuck channel; a missing brief or review (FIX-057) |
| `watchdog.degradation.*` | see `config.yaml` | a missed job, unread bid ladders, a stale IPO capture, a failing source, a search budget, an unreadable balance (SA-034) |
| `provider_budget.enabled`, `.hour`, `.minute`, `.timeout_seconds` | true, 06:25, 10 | the balance read (`config.yaml:189`) |
| `.openrouter.warn_below_usd`, `.warn_below_days` | 2, 5 | cannot fire without a key limit |
| `.serper.enabled`, `.warn_below_credits`, `.warn_below_days` | true, 1,000, 7 | Serper's read and warning |
| `error_backlog.new_days`, `quiet_days`, `ack_quiet_days`, `verify_days` | 2, 7, 35, 7 | what is raised (`config.yaml:206`) |
| `error_backlog.spike_*`, `retention_days`, `max_issues`, `daily_days` | 14 / 3.0 / 10; 90; 2,000; 30 | spikes and pruning |
| `logging.telemetry_db_path` | `data/telemetry.db` | the warning and telemetry store |
| `logging.console_archive.enabled` (`CONSOLE_ARCHIVE_ENABLED`), `warn_above_mb`, `stop_below_free_mb` | true, 250, 300 | the archive; its size warning; it stops writing under this free space (DATA-1) |
| `LOG_LEVEL` | INFO; unset | section 1.6 |
| `BACKUP_OFFSITE_TARGET`, `BACKUP_ENCRYPTION_KEY`, `BACKUP_S3_*` | `s3`, set since 29 Dec (DATA-1) | off-site copies and the logs' old months. **Before the key or the bucket is changed:** TECHNICAL_DESIGN, "Owner configuration" |
| `history.enabled` (`HISTORY_ENABLED`), `.volume_days` (`HISTORY_VOLUME_DAYS`) | true, 90 | closed months of the run logs and of `request_attempts` go to the backup's bucket; how long they stay on the volume too (under 30 is taken for 30) |
| `BACKUP_OFFSITE_KEEP` | 7 | the newest nights kept off-site; one a week for 4 weeks and one a month for 12 stay as well (DATA-1) |
| `HC_PING_KEY` | unset (environment only, a secret) | the outside witness: unset, off ([runbook](M12-witness-runbook.md)) |
| `ops.witness.ping_url`, `.timeout_seconds`, `.checks` | `https://hc-ping.com`, 3, ten jobs | where it pings, how long one try waits, which jobs ping which check |
| `ops.witness.status_green` | `ops_status_green` | the check pinged at 06:30 while the status is not RED; empty, none (SA-041) |
| `OPS_READ_TOKEN` | unset (environment only, a secret) | who but the owner may read `/ops/status`: unset, nobody ([runbook](M12-status-runbook.md)) |
| `ops.status_enabled` | true | the status route and its ping; off, 404 and no ping |
| `ops.status.*` | see `config.yaml` | how long a fault is RED, the route's limits, the alerts that stand without a colour |
| In code: 3 local backups, 7 without a confirmed off-site copy; a streak of 10; a 6-hour throttle | `backup.py` `BACKUP_KEEP`, `BACKUP_KEEP_ALONE`, `ops_alerts.py:44-45` | |

The comment above `provider_budget` (`config.yaml:187`) says nothing else reads the readings yet;
the credits alert does (`ops_alerts.py::_last_reading`).

## 7. How it fails

| Failure | What tells you | What does not |
|---|---|---|
| The scheduler does not start, or its worker dies | one critical alert; `/ops/status`, RED while nobody runs the jobs, then AMBER for 24 h; the outside witness for a job that was missed | `/health` stays `ok`; a run that was cut is not repeated |
| A job raises | `job_runs` `failed`; a critical alert | |
| A job catches its error | `job_runs` `failed`; the backlog, for 2 days | no alert of its own (SA-034) |
| A job does not run at all (a redeploy across its time, say) | it runs late, once, while it may ([M1](M1-platform.md), section 5); if not, one critical notice; the witness, for its ten jobs and once its key is set | the jobs that are not caught up: a WARNING, then nothing until an output ages (SA-034) |
| The watchdog itself fails | an ERROR line; no heartbeat on Sunday; the witness's `ops_watchdog` check, once its key is set | |
| Healthchecks.io cannot be reached | a warning per dropped ping (`[witness]`) | its checks go DOWN, a false alarm about the jobs; when Healthchecks.io itself is down, no witness message that day |
| A notice cannot be delivered | a console warning | watchdog notices are not retried (B-195); "delivered" means queued (B-173) |
| Email or push dies | outbox dead letters; the 06:30 watchdog says which channel, how many and since when (FIX-057) | a queued message still reads "delivered" (B-173) |
| The morning brief or Sunday review does not run | the 06:30 watchdog names the job and the day (FIX-057) | a run recorded `failed` is not named there (B-233) |
| A standing fault | the first 2 days | after that, only a spike (B-194) |
| A web request or a thread crashes | the console; Railway's log | the backlog and the watchdog (B-95) |
| `telemetry.db` cannot be opened | console lines; the archive keeps them | `app_logs`, the backlog |
| The volume fills | warnings 60 days ahead and under 500 MB free, or the archive over 250 MB | the console archive stops under 300 MB free, with one marker line; the other stores go on (DATA-1) |
| The volume is not mounted | an ERROR at start; `/ready` answers 503 | everything is written to the container's own disk, that ERROR too, and lost at the next redeploy |
| The volume is lost | | at most one day: the newest encrypted copy in the bucket (restored on 31 Dec 2026, every database readable) |
| An older `telemetry.db` is put back that ends inside a month that had left | the 06:30 check names the month each day ("changed after it was archived") until its rows are deleted from the table by hand | nothing: readers take the whole month from the bucket |
| OpenRouter runs out | the first refused call; the streak | no early warning while the key has no limit (B-197) |

**Space** **[M][I]**: 583 MB of 4,838 MB used, 4,238 MB free (decimal). On 30 Nov DELETIONS.md read
498 MiB used and today reads 556 MiB: about 20 MB a day over under three days. The backups agree:
their contents grew 50 MB in six days (the search shadow's log 9, predictions 12, the learning
loop's files 9, `scores.db` 6), and each of the seven copies grows with them. If that held, the
500 MB warning would come in roughly five to seven months, not the two and a half years LOG-2
estimated. **A short window with one-off additions in it: an inference.** B-198. Since DATA-1 the
nightly `store_sizes` rows measure it, and the 06:30 check names the date.

## 8. Check it in production (read-only)

**Ask `python scripts/ops/fetch_status.py` first** ([runbook](M12-status-runbook.md)): it reads only,
and answers for the jobs, balances, open alerts and the last backup. The steps below are for what it
does not hold (log rows by level, the backlog's counts, free space), or when it has no answer.

Never call `GET /ops/errors` in a read-only check: it writes.

1. `GET /health` (no sign-in): the web app answers. It says nothing about jobs. `GET /ready` (no sign-in
   either): the worker can use its storage, and one word on who runs the jobs.
2. `GET /scheduler/status` with an owner session or the machine key: each job's last run and
   `provider_budget`.
3. Through `railway ssh`, with a script that imports no product module and opens SQLite `mode=ro`:

```
select job_id, status, started_at from job_runs where status != 'ok' order by id desc limit 20;
select provider, ts, status, remaining, limit_amount from budget_readings order by id desc limit 4;
select level, count(*) from app_logs where ts >= date('now','-1 day') group by level;
select status, count(*) from error_issues group by status;
```

4. `data/watchdog_state.json` (`last_run_ts` should be this morning) and
   `data/ops/watch_report.json`.
5. `data/backups/backup_status.json`: `last_run_at` last night, `drill.ok` true, `not_archived` empty.
6. `data/logs/console/`: yesterday's file is a `.log.gz`; today's grows.
7. Free space on `data/`.
8. Healthchecks.io's dashboard, once the witness is on: every check green, each last ping with
   its status word.

## 9. Open questions

| Question | Where it is recorded |
|---|---|
| Should a fault that keeps happening be named again, weekly say, until triaged? | B-194 (SA-034 would add first-time signatures, not this) |
| Who triages, in a product with no hand work? None of 432 has been | B-194 |
| Retry a watchdog notice that was refused | B-195 |
| One streak alert a day, or one per outage | B-196 |
| A monthly limit on the OpenRouter key: yours | B-197, SA-035 D3 |
| How fast the volume really grows | B-198; B-92 (nothing stops writing) |
| The daily cost rollup misses the night's calls | B-199 |
| Put web and thread crashes in the warning store | B-95, SA-034 |
| An outside witness for "the watchdog is dead" | SA-042 |
| `app_logs` is not masked: safe today by what it holds, not by a rule | B-175 |
