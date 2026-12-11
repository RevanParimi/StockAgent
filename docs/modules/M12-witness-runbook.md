# Runbook: the outside witness (Healthchecks.io → Discord)

Card [SA-042](../planning/PI-2026-09/stories/SA-042.md); the operations deep dive is
[M12-operations.md](M12-operations.md) (section 1.4). Owner decisions D1 (Healthchecks.io, free
tier), 24 Sep 2026, and D2, the channel: **Discord** (owner, 8 Dec 2026; it replaces Telegram of
24 Sep). **Every step here is yours**: an account, a Discord channel and a production variable. No
session does them for you.

## What it is

The watchdog lives inside the app, so it cannot say that the app, its scheduler or its alert path
is gone. The witness is a machine outside: ten jobs check in with Healthchecks.io at the start and
end of each run (`core/ops/witness.py`), and Healthchecks.io posts to your Discord channel when a
check-in is **missing** (the job never ran, or never finished) or **says it failed**. An eleventh
check, `ops_status_green`, is not a job: the 06:30 watchdog pings it as it ends, unless the
[status report](M12-status-runbook.md) is RED (SA-041).

- **What leaves the app:** the check's name and one status word, nothing else: `start`, `ok`,
  `skipped:gate`, `partial:ladders 0/5`, `failed:ValueError`, and `GREEN` or `AMBER` for the status
  check. Never a ticker, a user or a note.
- **A gated run does not page:** a holiday or a switch sends `skipped:gate` as a success.
- **It cannot slow or break a job:** one background sender, one try per ping, 3 seconds, never
  retried; while Healthchecks.io is unreachable the pings are dropped and logged.
- **Off until you set `HC_PING_KEY`.** Rollback: delete the variable.

## 1. Create the account

1. Sign up at **healthchecks.io** (the free "Hobbyist" plan allows 20 checks; this needs 11).
2. Create a project, for example "StockAgent".
3. Project **Settings** → **Ping key** → **Create**. Copy the key; it goes into Railway in step 4.

## 2. Connect Discord

Healthchecks.io posts to a Discord channel through a channel webhook, its own Discord integration:
no bot to run and no code here.

1. **A channel of your own.** In Discord (the phone app or discord.com), sign in, then **+** (Add a
   Server) → **Create My Own** → **For me and my friends**, named for example "StockAgent
   alerts". Its `#general` channel will do, or add a text channel `#witness`. You need to be able
   to manage the server's webhooks, which the server's creator can.
2. In the Healthchecks.io project: **Integrations** → **Discord** → **Add Integration** →
   **Connect Discord**. Discord asks which server and channel the webhook posts to: choose the
   channel from step 1 and **Authorize**. Back on Healthchecks.io the integration's row names it.
3. **Phone notifications for every message.** A webhook's message mentions nobody, so a channel
   left at "Only @mentions" stays silent on the phone. In the Discord app on the phone, long-press
   the channel (or open it and tap its name) → **Notification Settings** → **All Messages**. Make
   sure the server is not muted and the phone's own settings allow Discord's notifications.
4. On the integration's row, **Test!** sends a test message: it should reach your phone as a
   notification within a minute, with the screen locked. This is the production verification of the
   Discord path (the card's first check). Nothing on the phone means step 3 is not set yet.

## 3. Create the eleven checks

For each row: **Add Check**, set **Slug** to the name in the first column (exactly; it is what the
app pings), choose **Cron**, paste the expression, set the time zone to **Asia/Kolkata**, set the
grace time, and turn on the Discord integration for it.

Cron here is standard cron: the fifth field counts **0 = Sunday, 1-5 = Monday to Friday** (the
app's own scheduler uses named days; the times below are the same).

| Slug | Cron (Asia/Kolkata) | When | Grace |
|---|---|---|---|
| `ops_watchdog` | `30 6 * * *` | 06:30 daily | 1 hour |
| `ops_status_green` | `30 6 * * *` | 06:30 daily, as the watchdog ends | 1 hour |
| `ipo_refresh_am` | `0 8 * * *` | 08:00 daily | 1 hour |
| `morning_brief` | `50 8 * * 1-5` | 08:50 weekdays | 1 hour |
| `rl_daily_review` | `30 16 * * 1-5` | 16:30 weekdays | 3 hours |
| `ipo_refresh_pm` | `45 17 * * *` | 17:45 daily | 1 hour |
| `weekly_review` | `0 18 * * 0` | Sunday 18:00 | 2 hours |
| `ipo_deep_dive` | `0 19 * * *` | 19:00 daily | 2 hours |
| `bhavcopy_daily_sync` | `0 19 * * 1-5` | 19:00 weekdays | 1 hour |
| `data_backup_nightly` | `30 23 * * *` | 23:30 daily | 1 hour |
| `audit_nightly` | `45 23 * * *` | 23:45 daily | 1 hour |

The times are the code's defaults (`services/scheduler/python/scheduler.py`, `config.yaml`
`scheduler`, `ipo`, `watchdog`). If a time is changed there, change the check too.

**The grace** covers the whole run: Healthchecks.io gets `start` when a run begins and expects
the result within the grace. The daily review runs the advisor and the portfolio pipeline after
its review, so it gets the longest. These are first estimates: after a week, each check's page
shows how long its runs took; set the grace to about twice the longest. A job that runs late
inside its misfire grace (up to an hour for most) still checks in, late.

**Skip a check whose job is switched off in production** (its switch is in `config.yaml`:
`delivery`, `discovery`, `ipo`, `audit`, `watchdog`). A job that is never registered never pings,
and its check would page every day.

## 4. Set the key in Railway

Railway → project **carefree-renewal** → environment **production** → service **StockAgent** →
**Variables** → add `HC_PING_KEY` with the key from step 1.3. Railway redeploys; from then on each
run pings. Never put the key in `config.yaml` or a commit: it is a secret, read only from the
environment (`src/backend/shared/config/settings/base.py`).

**This is a production variable change**: a session sets it only at your word.

**Verify:** over the next day every check turns green as its job runs. Its page lists the pings,
each with its status word.

## 5. Planned maintenance

- **Pause a check** (its page → **Pause**) before stopping a job on purpose, or the whole project
  before a long outage. A paused check sends nothing.
- **The next ping resumes it.** So pause after the last run you expect, and expect it back on its
  own when the job runs again.
- **A deploy is not maintenance:** a deploy that lands across a job's time can skip that run (B-107;
  SA-037 is the card that keeps deploys from dropping jobs). The witness telling you about it is
  the point; do not pause for it.

## What the messages mean

| Message | Means | First look |
|---|---|---|
| `<check> is DOWN`, no ping since its time | the job did not run: the app was down or redeploying, or the scheduler was not running | `/health`, Railway's deploy log, `GET /scheduler/status` |
| `<check> is DOWN` after `start` | the run began and did not finish within the grace | the job's entry in `GET /scheduler/status`; the console archive |
| `<check> is DOWN` with a `/fail` ping | the run finished `partial` or `failed`; the status word says why | `GET /scheduler/status` "last_runs"; `job_runs` |
| `ops_status_green is DOWN` | at 06:30 the status was RED, could not be worked out, or the watchdog did not end (then `ops_watchdog` is DOWN too) | `python scripts/ops/fetch_status.py`, or the console archive's `ops status` line; [what each reason means](M12-status-runbook.md) |
| `<check> is UP` | a ping arrived after DOWN: the job ran (late, or the next run passed) | nothing, if the reason for the DOWN is known |

**Two messages for one late run** are expected: when a missed job runs later inside its misfire
grace, or through SA-037's catch-up once that exists, its late `start` and result bring the check
UP again after it said DOWN. The DOWN was true (the job was late), the UP is the recovery.

**Runs that send nothing:** a job not in `ops.witness.checks`, and a manual rerun of the daily
review (it records itself outside the job wrapper).

**When everything goes DOWN together**, the app or its network is down, or the key was removed.
When Healthchecks.io itself is down, no witness messages come that day; the app's own alerts still
work, and both failing together is unlikely.

## Where it lives

| What | Where |
|---|---|
| The pings | `core/ops/witness.py` (`job_started`, `job_finished`, `status_word`, `status_not_red`) |
| The hook into every job | `services/scheduler/python/job_runs.py` (`BEFORE_RUN_HOOKS`, `AFTER_RUN_HOOKS`) |
| Which jobs, which slug | `config.yaml` `ops.witness.checks`; `status_green`, `ping_url`, `timeout_seconds` beside it |
| The key | the `HC_PING_KEY` environment variable only |
| Tests | `tests/unit/test_witness_sa042.py` |
