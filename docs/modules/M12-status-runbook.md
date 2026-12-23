# Runbook: is production healthy? (`GET /ops/status`)

Card [SA-041](../planning/PI-2026-09/stories/SA-041.md); the operations deep dive is
[M12-operations.md](M12-operations.md). One command answers the question. It replaces the hand-written
probes through `railway ssh`: use those only for a figure this report does not hold.

## Run it

```
export OPS_BASE_URL=https://<the app's address>
export OPS_READ_TOKEN=<the same value as the app's variable>
python scripts/ops/fetch_status.py                  # a summary
python scripts/ops/fetch_status.py --json           # the whole report
python scripts/ops/fetch_status.py --watch-report   # and the Sunday production-watch report
```

Any Python from 3.11 runs it, with nothing installed. It reads only: no job starts, no row or file
changes, so it may run at any hour, also while a job runs.

| Exit code | Verdict | Means |
|---|---|---|
| 0 | GREEN | nothing known is wrong |
| 1 | AMBER | something is late, partial, under a warning limit, or could not be read |
| 2 | RED | a critical job missed or failed, a source is down, a paid balance is about to end, or nobody runs the scheduled jobs |
| 3 | none | no answer: no network, a refused token, a wrong address. **It says nothing about production** |

An example, made up:

```
StockAgent status, 12-10 22:00 IST, deploy d9c459ae @ e8df088a: RED
  jobs     9 of 10 critical jobs are up to date; last run bhavcopy_daily_sync 12-10 19:00 ok
  owner    scheduler running since 12-10 05:41
  sources  nse.bid_ladder 16/16 · openrouter 131/131 · smtp 0/5
  warnings 1 new kinds in 48 h
  fresh    prices 2026-12-10 · brief 2026-12-10 · IPO captures: VARMORA 12-10 17:45
  budget   openrouter unknown · serper 28,398 credits (~61.5 days) · tavily 40 of 500 searches
  alerts   backup_recoverable (standing)
  RED    job ipo_deep_dive: was due 10 Dec 19:00 IST and left no run
  RED    source smtp: 0 of 5 calls worked today (OSError)
```

The last lines are the reasons, worst first. No reason means GREEN.

## What a reason means, and where to look first

| The line starts with | Means | First look |
|---|---|---|
| `job X: was due ... and left no run` | no run on record 3 hours after its time: the app was down or redeploying, or the job hangs | `/health`; Railway's deploy log; `GET /scheduler/status` |
| `job X: no result yet` | a critical job's time has passed and it has not finished | wait; after 3 hours it turns RED |
| `job X: due ... ended failed:` or `partial:` | it ran; the word says what was short | `GET /scheduler/status`, `last_runs` |
| `job X: not scheduled` | its switch or its cron setting left it out | `config.yaml`; `FEEDBACK_CRON` |
| `scheduled jobs: no sign of life` | no worker has shown for 2 minutes that it runs the jobs | `GET /ready`; Railway's log for `[background]`; if it stays, restart the app |
| `scheduled jobs: the scheduler has stopped` | the worker is there, its scheduler is not; it tries again at least every 5 minutes | the log for `[background]` |
| `scheduled jobs: the worker that ran them died` | another worker took over. A run that was cut is not repeated | the job it names; Railway's memory graph at that time |
| `scheduled jobs: a second container` | two containers ran the jobs at once; trades may be doubled | the number of replicas in Railway (it must be 1); the day's transactions |
| `scheduled jobs: starting`, `switched off` | a restart a moment ago; `SCHEDULER_ENABLED` is false | ask again in 2 minutes; the variable |
| `source X: 0 of N calls worked` | nothing that source was asked for came back | the error's name; the provider's status page |
| `source X: a call was refused today for lack of credit` | the provider refused to serve one for money | its balance |
| `balance X` | under its warning limit, at its end, or not readable | the provider's dashboard |
| `searches X` | near or over the month's budget | `data/api_usage.json` |
| `end-of-day prices`, `morning brief`, `ipo X` | the newest one is older than it should be | the job that writes it |
| `backup: its restore drill flagged` | last night's copy restores, but something in it looked wrong | `data/backups/backup_status.json` |
| `alert X: open` | the 06:30 watchdog told the owner, and it has not closed | the owner's Inbox |
| `... could not be read` | that part of the report is unknown. It is never counted as fine | the app's log, `[ops_status]` |

**Standing alerts** (`ops.status.standing_alerts`) are the few the owner chose to leave open. They are
listed and set no colour, unless they turn critical or cannot be answered.

**A job outside the ten critical ones** is AMBER at most, for 7 days after its time.

## What it does not say

- It is the app's own word. When the app is down there is no answer (exit 3); the
  [outside witness](M12-witness-runbook.md) is what notices that.
- Whether an answer was **right**: it counts calls that worked and jobs that finished.
- OpenRouter's balance, while its key has no limit: `unknown`, never 0.
- Who, or which stock held: an alert's text stays in the owner's Inbox.

## Switch it on

Until `OPS_READ_TOKEN` is set, only the owner's own session can read the route.

1. Make a token: `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Never reuse
   `SCHEDULER_KEY`, which can start jobs; the app refuses that, and any token under 16 characters.
2. Railway → project **carefree-renewal** → **production** → **StockAgent** → **Variables** → add
   `OPS_READ_TOKEN`. **Railway redeploys**, so do it in the push window (00:10 to 06:20 IST).
3. Put the same value, with `OPS_BASE_URL`, in the environment of whoever asks. Never in the
   repository, a chat or a log.
4. At Healthchecks.io, add the check `ops_status_green` ([the witness's runbook](M12-witness-runbook.md),
   section 3) **before** the first 06:30 after the deploy.

**Verify:** the command prints a report and leaves with 0, 1 or 2; with a wrong token it leaves with 3.

**Change the token:** set a new value in Railway; the old one stops working with that redeploy.

**Rollback:** delete the variable (the token way closes), or set `ops.status_enabled: false` (the route
answers 404 and the `ops_status_green` check is not pinged: pause it).

## Railway's own health check: prepared, not switched on

Railway can ask `GET /ready` before it sends visitors to a new deploy. **It goes on asking afterwards** and
restarts an app that fails repeatedly, so a slow answer during the 16:30 review could cut that day's
trades. It stays off until a watch has shown that `/ready` answers 200 and fast through a whole review.
Then this goes into `railway.json`, which Railway applies at the next push:

```json
{"$schema": "https://railway.com/railway.schema.json",
 "deploy": {"healthcheckPath": "/ready", "healthcheckTimeout": 300, "drainingSeconds": 30}}
```

`/ready` answers 503 only for a worker that stops or cannot use `data/`; a lost scheduler never makes it
503. The draining time lets open requests
end; it does not save a running job, which a stop cuts at once. **Never raise the replicas above 1:** each container would run every job.

**Rollback:** take the lines out and push.

## Where it lives

| What | Where |
|---|---|
| The report and its colours | `core/ops/status.py` |
| Who runs the jobs, and the record it is read from | `core/ops/background_owner.py`, `data/ops/background_owner.json` |
| The route, its 10-second copy and its limit of 30 calls a minute | `services/api/routes/ops_api.py` |
| Who may read it | `services/api/auth.py`, `require_status_reader` |
| The command | `scripts/ops/fetch_status.py` |
| The limits | `config.yaml`: `ops.status`, and `watchdog.degradation` for those the watchdog shares |
| The 06:30 ping | `services/scheduler/python/scheduler.py`, `_tell_witness_status` |
| Tests | `tests/unit/ops/test_ops_status_sa041.py`, `tests/unit/ops/test_fetch_status_sa041.py` |
