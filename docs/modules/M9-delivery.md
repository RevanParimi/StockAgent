# M9 Delivery: deep dive

Card [MOD-9](../planning/PI-2026-09/stories/MOD-9.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured by read-only reads on 2 Dec 2026, about 19:06 to 19:13 IST: production (commit `040f217`, live since 04:12 IST, Railway deploy `b8643fd5`), the console archive on the volume (30 Nov onward) and `telemetry.db`. Counts, dates, status words, setting names and the flags' values only: no address, user id, push endpoint, company name or price was printed; of product text only a few digit-masked words (the stored weekly headlines' words around "advice", and the error-backlog notice's logger names). Accounts are called A (the owner's: only it receives operator notices [I]) and B (the member's). **A connection-only test** went from production to the mail host (section 8, check 10), 3 connections in 2 runs: greeting, STARTTLS and EHLO; no login, no message |
| **[C]** | Read from the code at `a4704a6` (main). Production runs `040f217`; the two differ in no file M9 owns or reads: `git diff --stat 040f217 HEAD` over `core/delivery/`, the delivery route, `retention.py`, `store.py`, `atlas_store.py`, the watchdog, `pipeline.py` and `error_backlog.py` is empty; `config.yaml` (one SHADOW-1 line), `base.py` (SHADOW-1 settings), `scheduler.py` (FIX-047) and `core/discovery/__init__.py` (SHADOW-1) differ in nothing M9 reads. **`scheduler.py` cites are at HEAD: production's are 12 lines earlier from line 89 to the end of the file; `core/discovery/__init__.py:300-314` is 275-289 in production** |
| **[L]** | Reproduced on the build box with the real functions, a temp folder, no network, no production (`analysis_data/mod9-reads-1202/m9_repro.py`) |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

## Read this first

M9 is where the product speaks to a person. It reads what the other modules know, writes two products on a clock (the weekday **morning brief**, 08:50, and the **Sunday review**, 18:00), takes every other module's notices (**alerts**), and sends all of it by **web push and email** through a durable **outbox** with one sender. It reads and sends; **it changes no buy, sell, size, grade or ledger row**. Six things hold the rest together.

1. **Email has been down since 26 Nov, and the owner has not been told in words (B-156).** The last email the transport accepted was at 26 Nov 11:52 UTC; since 18:16 UTC that evening every email has died after three attempts with `SMTPServerDisconnected: Connection unexpectedly closed` (37 rows: 7 on each weekday, 3 and 5 on the weekend) **[M]**. This deep dive narrowed the cause: the drop comes **before the send**, because the send phase starts only after `login()` returns (`channels.py:396-408`) and a drop inside it reads "unknown outcome" (`channels.py:358-361`; 41 such lines exist, daily 28 Sep to 16 Nov, the backup email that CLEAN-007 stopped); the sending code has not changed since before the fault (`channels.py` 17 Nov, a change that only stopped the backup email; `outbox.py` 28 Sep); and a connection-only test from production on 2 Dec at about 19:08 IST got the greeting, STARTTLS and a clean EHLO, with Gmail offering LOGIN, PLAIN and XOAUTH2 (**[M]**; 3 connections in 2 runs: the first run, from a script I did not keep, had no EHLO after TLS and so showed no login mechanisms, and is not counted). `login()` repeats that EHLO itself, so what is left is the **AUTH command: Gmail takes the connection and closes it when the login starts** **[I]**. The one assumption is that a test at 19:08 IST behaves like the failures, the last of which was at 17:41 IST. A wrong or revoked app password would read "permanent: SMTP login rejected" (`channels.py:348-350`), not a silent close, so a new app password may not be the cure **[I]**. Only the owner can read the Google account's security alerts, try a new app password, or set `RESEND_API_KEY` (a verified sender is needed for account B). The same fault stays hidden from the product itself (point 3).
2. **Account B receives nothing but the Inbox today.** B has no push subscription (the file holds one, A's), so each of B's briefs and reviews adds a dead push row (43 since 11 Oct), and its email has died with everyone's since 26 Nov. All of A's 95 alert pushes in the outbox (from 1 Nov) were accepted. B gets no market notice, because those go only to push-subscribed accounts and the default user; it could still get an account notice (lock-in expiries from its own brief, `brief.py:1921-1930`, whose scan includes the shared shelf, `:1390-1397`; index changes on its own stocks, `index_watch.py:138-144`), but the sent-log's lock-in notices are all July's and its index notices 4 Oct, before B's first brief (11 Oct) **[M][C]**.
3. **"Delivered" means "queued".** With the outbox on, `deliver()` answers `delivered = (rows queued) > 0` (`channels.py:633-636`). `emit_alerts` writes that flag into the sent-log; the job rows count a user as built once `deliver()` returns. So 0 of 441 sent-log records are `delivered: false` while 49 alert emails are dead, and the 08:50 job says `ok`, `produced = expected` on days when every email dies **[M][L]**. The retry the flag was made for (AUD-085) fires only when nothing could be queued. **Changed by FIX-058 (8 Dec; as read on 2 Dec above):** a queued message now answers `delivered: false` with `queued` and the row ids; the sent-log records `delivered: null, queued: true`; an alert whose rows all died unsent is queued once more by its next emit; the job rows carry a `queued` count.
4. **Nobody watched the channel (as read on 2 Dec; FIX-057 added the checks of section 7).** No watchdog check read the outbox, the brief's freshness or the dead-letter count; a brief that does not run leaves no row at all; the one thing that reached the owner was the daily error-backlog notice, which named `core.delivery.outbox` on 29, 30 Nov and 1 Dec and said nothing about email **[M][C]**. `GET /delivery/outbox` shows the dead letters, but nothing calls it.
5. **The writing half is sound and checked; one part is not.** The brief's model text is checked for banned words, invented figures and length, and falls back to code-written text (`brief.py:1225-1312`); 6 of 6 recorded narrations were accepted. The **weekly review's headline is not checked at all** (`weekly.py:176`): 4 of 29 said "advice" (26 Jul to 23 Aug, none since) **[M]**.
6. **Deleting an account leaves its push endpoint behind** and its id stays in the alert audience (`delete_user_completely` never touches `push_subscriptions.json`) **[L]**. Only members can delete themselves; none is known to have, which these reads cannot show **[I]**.

**What this deep dive found, each a BACKLOG entry** (nothing reaches a buy, sell, size or grade; no code changed):

| Entry | In one line | Reaches money? |
|---|---|---|
| **B-156** (added to) | Email dead since 26 Nov: the drop is before the send, at the AUTH command; code unchanged since 17 Nov | no (a message) |
| **B-172** | No alert for a dead channel, a dead-letter count, a brief or review that did not run, or a stale queue; the 08:50 row says `ok` when every email dies | no |
| **B-173** | A queued message is recorded as delivered: the sent-log flag, the job counts and the dedupe all treat a dead row as sent; its retry has never fired | no |
| **B-174** | An account with no push subscription gets one dead push row per brief and review (43 of the 141 dead letters), each a WARNING that reaches the error backlog | no |
| **B-175** | Account deletion leaves the push entry (a bearer endpoint) and the id in the audience; the push file is written with no lock | no |
| **B-176** | The weekly headline is the only model text sent without a check | no (research tone, not advice) |
| **B-177** | The index watch has no size check: a short NSE list reads as many exclusions, then many inclusions a week later | no (a false notice) |

## 1. In one tree

```
M9 Delivery: say it to a person, once, and keep the record
├── 9.1 Morning brief ... Mon-Fri 08:50: one brief a user (brief.py:1346-1452, :1899-1935)
│                         inputs: latest digest, the user's portfolio, cases and last 5 briefs, the shelf,
│                         the company-event store, the macro-news cache, IPO cache and ledger, regime file,
│                         earnings calendar, Yahoo bars for "Before the open"
│                         one model call (advisor.narrate_model), checked, with a code-written fallback
├── 9.2 Weekly review ... Sun 18:00: the index watch, then one review a user (weekly.py:219-393)
│                         inputs: results scorecard (M5/M11), portfolio, shelf, advice ledger, EOD parquet
│                         one model call (bulk tier), NOT checked
├── 9.3 Alerts .......... three audiences, one dedupe log (alerts.py, ops_alerts.py, index_watch.py)
│                         operator notice -> the owner; market notice -> push-subscribed accounts + the
│                         default user; account notice -> that account
├── 9.4 Channels ........ web push (VAPID) and email (Gmail SMTP in production; Resend if a key is set)
│                         (channels.py); each send returns a SendResult: accepted? permanent? reason
└── 9.5 Outbox .......... atlas.db `outbox`: a row per message and channel, one sender in the primary
                          worker, five tries, dead letters kept 180 days (outbox.py)
```

TREES.md and the curated map (`M09-delivery.yaml`) have the flow. What follows is what they do not show.

### 1.1 A message's path

```
a job's text (brief, review, EOD digest) ──────────────────────────────────────────┐
a module's event ─► emit_alerts / emit_owner_alerts / emit_alerts_broadcast        │
                    sent-log key "user|date|kind|symbol" seen? ─yes─► dropped      │
                      (queued, and every row died unsent: one more try, FIX-058)   │
                    no ─► deliver() ───────────────────────────────────────────────┤
deliver():  delivery.enabled off ─► nothing (alerts then record delivered=false)   │
            atlas on (production) ─► one outbox row per ENABLED channel ◄──────────┘
                      push row  ─► the account's subscriptions ─ none ─► dead at once
                      email row ─► the account's own address ─► SMTP / Resend
            drainer, every 30 s, claims a row (queued -> sending) ─► send ─► one of
                      accepted (status `delivered`)   transient failure ─► queued again after 1, 5, 30, 120 min
                      permanent failure ─► dead        fifth failure ─► dead ("retries exhausted")
            atlas off: the same fan-out inline, with no retry and no record (not the production path)
```

Cites: `channels.py:612-661`, `outbox.py:92-139`, `:238-295`, `alerts.py:304-372`.

### 1.2 Who gets what **[M]**

| | Account A (owner) | Account B (member) |
|---|---|---|
| Outbox rows (dead ones from 29 Aug, accepted ones only from 1 Nov: older accepted rows were deleted at 30 days, before the archive existed; B from 11 Oct) | 347 (alert 216, brief 58, digest 61, weekly 12; both channels) | 68 (brief 56, weekly 12) |
| Email accepted (1 Nov to 26 Nov 11:52 UTC) | 111 | 20 |
| Push accepted (from 1 Nov) | 143 (alerts 95, digests 23, briefs 21, weekly 4) | 0 |
| Push dead | 0 | 43 (35 briefs, 8 reviews: "no push subscriptions registered") |
| Email dead (61 of A's before 21 Sep, the rest since 26 Nov) | 49 alerts, 20 briefs, 19 digests, 5 reviews | 4 briefs, 1 review |
| Sent-log records | all 441 | 0 |

B gets no alert, no digest and no market notice. Market notices go to push-subscribed accounts and the default user (`alerts.py:381-391`); the EOD digest and the advisor's alerts are written only for an account with holdings, idle cash to deploy or index units (`pipeline.py:230-233`), and B has produced none [M]. Its brief and review are in its Inbox (`GET /delivery/brief/latest`, `/weekly/latest`).

### 1.3 The figures **[M]**

| | |
|---|---|
| Outbox rows (`atlas.db`, 2.8 MB the whole file) | 415 rows: 274 accepted (from 1 Nov; 131 email by `smtp`, 143 push), 141 dead (from 29 Aug; 98 email, 43 push); nothing queued or sending |
| Dead email, by cause | 61 with no recorded reason (29 Aug to 21 Sep: the `Errno 101` era, before Railway Pro); **37 "retries exhausted: SMTPServerDisconnected"** (26 Nov 18:16 UTC to 2 Dec 12:11 UTC) |
| Outbox archive | 14 rows (13 delivered rows past 30 days and 1 dead text), moved at the 23:20 runs of 30 Nov and 1 Dec |
| Sent-log | 441 lines, 500 KB, 10 Jul to 2 Dec, 3.7 a day with an alert; 0 `delivered: false`; 16 old lines lack the key; 1 user id on every line (A) |
| Briefs and reviews on the volume | A: 99 briefs, 21 reviews (0.6 MB); B: 35 briefs, 8 reviews (0.3 MB); newest brief 2 Dec, newest review 29 Nov |
| Push subscriptions | 1 (A; Google's push service; the file was last written 17 Jul); a second copy in `atlas.db`'s own table (1 row, 15 Aug), which only the ETL script writes (`scripts/atlas_etl.py:132-160`) and nothing reads |
| Model calls | brief 133 ok + 2 failed (22 Oct) on `deepseek/deepseek-v4-flash`, then 6 ok on `xiaomi/mimo-v2.6-pro` since 30 Nov; review 29 ok on `deepseek/deepseek-v4-flash` |
| Scheduler record | `morning_brief`: 3 runs, all `ok` (30 Nov to 2 Dec; the table starts 29 Nov); `weekly_review`: 1 run, `ok` |

## 2. Data it keeps

| What | Where | One row is | On the volume? | Others read it |
|---|---|---|---|---|
| The outbox | `data/atlas.db` table `outbox` (`atlas_store.py:194-213`) | one message to one account on one channel: payload JSON (title, body, url, html), status, attempts, `accepted_by`, `last_error`, times. Brief rows average 13 KB, alerts 3.9 KB, digests 0.1 KB | yes | `GET /delivery/outbox` (owner); retention; the watchdog's channel checks |
| Its archive | `atlas.db` table `outbox_archive` | a row as it stood, with the reason it left | yes | the watchdog, for the last delivery time only |
| The sent-log | `data/delivery/alerts_sent.jsonl` | one alert: date, kind, symbol, message, severity, optional card fields, `user_id`, `delivered` (null with `queued` and `outbox_ids` when only queued; `retry` on a second try: FIX-058) | yes | the Inbox (`GET /delivery/alerts`), the `FIX-009-W1` watch (`watches.py:361`) |
| Push subscriptions | `data/delivery/push_subscriptions.json`: `{account: [subscription]}` | a browser's endpoint and keys | yes | the audience (`alerts.py:381`), `send_push_result` |
| A brief | `data/portfolio/<user>/briefs/<date>.json` (`store.py:559`) | the day's brief: sections, headline, `narration`, `overnight_filter`, `your_stocks` | yes | the Inbox, next briefs (repeat check over the last 5), `load_latest_brief` |
| A weekly review | `data/portfolio/<user>/weekly/<date>.json` (`store.py:583`) | the review with the scorecard | yes | the Inbox |
| The ops alerts' state | `data/ops_alerts_state.json` | the LLM failure streak, the last streak alert, the last credits alert day | yes | only `ops_alerts.py`; in `[M]` the streak is 0, the last streak alert 22 Oct 09:30 UTC, no credits alert ever |
| The index watch's snapshot | `data/market_cache/index_constituents.json` | an index's symbols and fetch time | yes, but a cache (not backed up) | only `index_watch.py`; 4 indices, fetched Sun 29 Nov 18:00 IST |
| Telemetry | `telemetry.db` `job_runs`, `llm_calls` (callers `morning_brief`, `weekly_review`), `app_logs` | | yes | M12 |

**What it reads** (all read-only, each failure degrades): the portfolio, digest, cases and advice ledger (M5), the shelf and its events (M6), the company-event store (M7), the IPO cache, ledger and tracker (M8), the macro-news cache and Yahoo bars (M2), the regime file (M3/M4), the results scorecard and benchmark (M11), `users.db` for addresses and owners.

**The Atlas copy of the subscriptions.** `atlas.db` has a `push_subscriptions` table (A1, one row from 15 Aug). The live code reads and writes the JSON file only (`channels.py:60-113`), so a new subscription reaches the table only if `scripts/atlas_etl.py` is run again (the watchdog's Atlas check advises that for missing accounts, `checks.py:355`); an account's deletion erases the table row (by `ON DELETE CASCADE`) but not the file's entry (B-175) **[C][L]**.

## 3. Logs it writes

| Log | What | Survives a redeploy? | Where to read it |
|---|---|---|---|
| Console, prefixes `[delivery]`, `[outbox]`, `[alerts]`, `[brief]`, `[weekly]`, `[index_watch]`, `[ops_alerts]`, `[Scheduler] Morning brief`, `[Scheduler] Weekly review` | each failed send (WARNING, address and endpoint masked), each dead letter (one WARNING naming channel, kind and reason: `outbox.py:283-285`), "queued to outbox" (INFO), the drainer start, the job results | yes since 30 Nov (`data/logs/console/`); 30 Oct to 30 Nov in Railway's saved logs on the build box | the console archive |
| `app_logs` (telemetry) | the same lines, level and message | yes, no cap | `telemetry.db`; 14,049 rows from 2 Jul **[M]** |
| `job_runs` | one row a run: status, expected and produced (`{"briefs": 2}`), the scheduled time | yes | `telemetry.db`; only since 29 Nov |
| `llm_calls` | one row a model call: caller `morning_brief` or `weekly_review`, model, tokens, success | yes | `telemetry.db` |
| The outbox itself | the record of every send: `accepted_by` (`smtp`, `webpush 1/1 subscriptions`, or Resend's id), attempts, the reason a row died | yes, trimmed (section 4) | `atlas.db`; `GET /delivery/outbox` |
| The sent-log | every alert, with its delivered flag | yes | `data/delivery/alerts_sent.jsonl` |
| The brief's own `narration`, `overnight_filter`, `your_stocks` | what the model said and why a fallback was used; what the news filter dropped and why; which stocks and what the feed read | yes (in the brief file) | `briefs/<date>.json` (only 6 briefs, since 30 Nov, carry `narration`) |

**Lost, or never written:**
- **A direct send leaves no row.** The monthly audit email (with the Learning Evidence report when the learning diagnostics are on; `scheduler.py`) and `core/intelligence/rl/eval/learning_evidence.py:726` call `send_email` themselves: no outbox row, no retry, no dead letter; the only trace is the console warning (`scheduler.py`).
- **No receipt, bounce or display is ever recorded.** `accepted` is the transport's word (`channels.py:120-137`, `outbox.py:302-306`).
- **A dead letter's reason does not say where the connection failed** (connect, STARTTLS or login): "transient: SMTPServerDisconnected" is all it keeps (`channels.py:366`), so the cause above had to be found by a test from production.
- **Accepted outbox rows older than about 1 Nov.** They were deleted at 30 days with no copy until LOG-2 step B went live on 30 Nov, so every accepted count here starts at 1 Nov (the oldest delivered row left is 1 Nov 18:15 UTC) **[M]**.
- **A retry's reason.** A retry overwrites `last_error` and a success clears it (`outbox.py:273-275`, `:289-290`): a row that failed once and then went through keeps no trace in the outbox (the console and `app_logs` still show the warning). A field's history, not a delete: not in DELETIONS.
- **An old dead row's text.** 79 dead rows have their text cleared; only 1 reached the archive, the other 78 were cleared before LOG-2 step B went live on 30 Nov **[M]**.

## 4. What it deletes

Every row below is in [DELETIONS.md](DELETIONS.md) except where noted.

| What | When | Kept where | State **[M]** |
|---|---|---|---|
| Delivered outbox rows | at the 23:20 run, once 30 days old (`retention.py:89-141`) | `outbox_archive`, the row as it stood, in one transaction | 13 moved on 30 Nov and 1 Dec; the oldest delivered row left is 1 Nov |
| A dead row's text | at 30 days | copied to `outbox_archive` first (since 30 Nov) | 79 cleared; 78 of them before the archive existed |
| Dead outbox rows | at 180 days | `outbox_archive` | none yet; the oldest (29 Aug) is due 25 Feb 2027 |
| Sent-log lines | past 4,000 lines, cut to the newest 2,000 (`alerts.py:184-214`) | `data/archive/delivery/alerts_sent.jsonl`; no cut when the append fails | not reached: 441 lines, no archive file; about 1.8 years at November's rate of 5.5 a day (the monthly counts rise: 45, 50, 74, 90, 165), 3.2 at the all-time 3 a day **[I]** |
| A push subscription | on unsubscribe, or a send that gets 400, 403, 404 or 410 (`channels.py:566-571`) | not kept (listed as disposable; B-99: a wrong VAPID key would remove all of them) | none seen: the file has not been written since 17 Jul |
| A brief or review written again the same day | `store.py:130-152` | `portfolio/<user>/archive/…dropped.jsonl` for what the new file lacks | none: A's folder has 1 archive file, none for briefs or reviews |
| The index snapshot | each Sunday, written over (`index_watch.py:125-131`) | not kept: a cache of public data (listed under "Caches") | |
| The ops alerts' state | each change (`ops_alerts.py:64-69`) | not kept: bookkeeping (listed) | |
| An account's data on deletion | `delete_user_completely` (`atlas_store.py:419-523`) | nothing kept; erased: the outbox rows (cascade), `outbox_archive`, the sent-log lines and its archive (`alerts.erase_user`), the account's portfolio folder with its briefs, reviews and their archive (`atlas_store.py:489-495`) | **not the push file's entry: B-175** |

**Never pruned:** briefs and reviews on the volume (134 and 29 files, 0.9 MB; one a trading day and a week per account; gone only with an account's deletion), the telemetry rows, the push file.

**Against LOG-2's inventory:** every delete above is listed; DELETIONS' "Push subscriptions" row gets one added sentence (account deletion does not remove the entry). Nothing else was missing.

## 5. When it runs

| Trigger | What | Notes |
|---|---|---|
| Mon-Fri 08:50 IST | `morning_brief`: skips a non-trading day, then one brief, one `deliver`, and lock-in expiry alerts per user (`scheduler.py:439-452`, `brief.py:1899-1935`) | grace 1,800 s; the scheduler's store is in memory, so a restart across 08:50 skips the day **[I]**; no row, no alert |
| Sun 18:00 IST | `weekly_review`: the index watch first, then one review and one `deliver` per user (`scheduler.py:456-466`, `:940-976`) | grace 7,200 s; also the 17:45 IPO refresh just before it (`scheduler.py:571-583`) |
| every 30 s | the outbox drainer, in the primary worker only (`server.py:440-448`, `outbox.py:360-381`) | it restarts with each boot: 6 starts on 30 Nov, 2 on 2 Dec **[M]** |
| 23:20 daily | the outbox prune (`scheduler.py:521-535`) | recorded `ok` 3 days running |
| after the 16:30 review | the advisor's escalations and the EOD digest (`pipeline.py:676-690`) | A only so far **[M]** |
| 08:45 weekdays | a shock re-forecast sends a market notice (`scheduler.py:1977-1990`) | 3 records on 2 days (22 Jul, 3 Sep) |
| Saturday 12:30 | a shelf add sends a market notice (`core/discovery/__init__.py:300-314`) | 99 in the log |
| 06:30 and others | operator notices from the watchdog, the nightly audit, the budget read, the portfolio, the Atlas ETL (`emit_owner_alerts` callers) | the biggest group in the log |
| any model call | a streak of 10 failures, or the first credits refusal of a day (`ops_alerts.py:83-263`) | one streak alert (22 Oct); no credits alert yet |
| 1st of the month 02:00 | the monthly audit email, sent directly (`scheduler.py`) | outside the outbox |
| `POST /delivery/run-brief`, `/run-weekly` | an owner or machine-key rebuild and resend (`delivery_api.py:60-93`) | a changed body is a second message the same day (the dedupe key holds a hash of the text, `outbox.py:131-132`) |

## 6. Settings

| Setting | Default | Production **[M]** | What it changes | If missing |
|---|---|---|---|---|
| `delivery.enabled` (`DELIVERY_ENABLED`) | false in code, `true` in `config.yaml:1037` | true (env unset) | the two jobs register; `deliver()` sends | off: no jobs, `deliver` returns "delivery_disabled" and alerts record `delivered: false` |
| `delivery.email_enabled` (`DELIVERY_EMAIL_ENABLED`) | false | **true by env** | an email row is queued | off: no email rows, no dead letters |
| `delivery.push_enabled` (`DELIVERY_PUSH_ENABLED`) | true | true (env unset) | a push row is queued | off: none |
| `atlas.enabled` (`ATLAS_ENABLED`) | false in code, `true` in `config.yaml:1131` | true (env unset) | the outbox and its drainer; off means inline sends | off: inline, no retry |
| `EMAIL_TRANSPORT` | `auto` | unset: `auto`, so SMTP (no Resend key) | which email transport | |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | unset, 587 | set: Gmail's host, 587, a password | the SMTP path | unset host: "unconfigured", dead at once |
| `RESEND_API_KEY`, `RESEND_FROM` | unset, the shared sender | key unset | the HTTPS path; the shared sender reaches only Resend's account owner | |
| `DELIVERY_EMAIL_TO` | unset | set | the owner's address; the fallback for the single-user path (`channels.py:202-235`) and the recipient of a direct send that names none (`channels.py:436`) | |
| `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`, `VAPID_CLAIM_EMAIL` | keys unset; the claim address a fixed default (`base.py:1212`) | all set | push signing and the public key route | unset private key: push "unconfigured", dead at once |
| `delivery.outbox_max_attempts`, `outbox_backoff_minutes` | 5, `[1, 5, 30, 120]` (FIX-058; 3 and `[1, 5, 30]` on 2 Dec) | the new values after the deploy | five tries at 0, 1, 6, 36 and 156 minutes | |
| `outbox_poll_seconds`, `outbox_sending_stale_minutes`, `outbox_retry_after_cap_minutes` | 30, 60, 360 | the same | | |
| `outbox_retention_days`, `outbox_dead_letter_retention_days` | 30, 180 | the same | section 4 | none: keep all |
| `delivery.push_ttl_seconds` | 43200 | the same | how long a push service holds a message for an offline phone | |
| `delivery.brief_max_company_items`, `brief_company_min_materiality` | 8, `medium` | the same | the "Your stocks" lines | 0 items: none |
| `delivery.brief_html_enabled`, `alert_html_enabled` | true | true | HTML email bodies | off: text only |
| `delivery.index_watch` | four indices | the same | what the Sunday watch diffs | |
| `watchdog.outbox_dead_rows`, `outbox_waiting_minutes`, `delivery_job_grace_hours` | 2, 180, 3 (120 before FIX-058) | the same (yaml) | when the watchdog names a failing or stuck channel, or a missing brief or review (section 7) | |
| `advisor.narrate_model` | `deepseek/deepseek-v4.1-flash-1214` (MODEL-1's bench) | on 2 Dec the reasoning model, `xiaomi/mimo-v2.6-pro` (from the calls) | the brief's narration; the review uses `LLM_MODEL_BULK` | "": the reasoning model, also the rollback |
| `APP_PUBLIC_URL` | falls back to Railway's domain, then to a fixed address | unset: the fallback | the link in every email's footer | |

## 7. How it fails

**What the 06:30 watchdog says, to the owner alone, by the Inbox, push and email (FIX-057):**

| Check | Speaks when | Repeats |
|---|---|---|
| `delivery_email`, `delivery_push` | at least `watchdog.outbox_dead_rows` (2) rows of that channel died after the last one a transport accepted, or one has waited over `watchdog.outbox_waiting_minutes` (180, above the retry window). Refusals about one account's own setup (no push subscription, no email on file) are counted for the owner only. "Push (or email) still works" is added only when that channel sent something after this trouble began | the first morning, then weekly; "resolved" once when it sends again; a fault that returns is told at once |
| `morning_brief_ran` | the newest trading day's 08:50 brief has no `job_runs` row `watchdog.delivery_job_grace_hours` (3) after its time | each morning until a later brief runs |
| `weekly_review_ran` | the same for the newest Sunday's 18:00 review | the first morning, then weekly |

A run by hand leaves no `job_runs` row. A run that is recorded `failed` counts as run (B-233). The notice says the queue's state, not that anyone read a message.

| Failure | What happens | What tells someone | What does not |
|---|---|---|---|
| **Email transport down** | five tries over about 2.6 hours, then a dead row (FIX-058) | a WARNING per try and per dead row; the error-backlog notice names `core.delivery.outbox` | the sent-log and the job say `queued`, which is not sent. An outage longer than the retry window kills the rows of that moment; only an alert raised again is queued once more, and not after a Resend request that got no answer (it may have arrived). The next 06:30 watchdog says "Email is failing" in words (above) |
| An account without a push subscription | one dead row per brief, review or alert, at once | a WARNING ("enable alerts in the PWA") | nothing tells the person; 43 rows so far (B-174) |
| A push service refuses | 400/403/404/410 prune the subscription; 429 and 5xx retry; a drop after the request is an "unknown outcome", dead and never re-sent (`channels.py:564-593`) | the dead-letter WARNING | the person loses that message; no push row has died this way yet |
| The model call fails | the brief falls back to a code-written headline and drops the notes; the review falls back to a short fallback; both recorded in `llm_calls` and the brief's `narration` | a streak of 10 or a credits refusal alerts the owner (`ops_alerts.py`) | one failed call alerts nobody |
| A source the brief reads fails | "Your stocks" says it is unavailable and why; "Before the open" names each figure unavailable; **the others (news, IPO watch, discovery adds, earnings, lock-ins) return an empty list with a WARNING**, which reads like "nothing today" (`brief.py:1018-1100`, `:547-608`, `_ipo_watch` `:1123-1194`; the lock-in scan's WARNING, `ipo_tracker.py:183-185`) | the WARNING | the reader cannot tell empty from failed in those sections |
| One account's brief fails | the others go on; the job records `partial` (`scheduler.py:920-938`) | the `job_runs` row | |
| The 08:50 job does not run (a restart, the gate off) | no brief, no row | nothing **[I]** | no check looks for the missing run |
| The drainer stops or the primary worker is lost | queued rows wait | nothing reads the queue's age | until the next boot |
| The process stops during a send | the row stays `sending`, then after 60 minutes dead as "unknown outcome" and never re-sent (`outbox.py:204-235`) | the recovery WARNING | none seen: no such reason among the 141 dead rows |
| The sent-log cannot be read | `_seen_keys` returns an empty set (`alerts.py:261-263`): the day's alerts send again | a WARNING | duplicates, not loss |
| A short NSE index list | the diff reads the missing stocks as excluded, and the next full list as included (`index_watch.py:106-119`); only an empty list is refused (B-177) | none | never seen: 4 index notices in all (4 Oct) |
| An account deleted | its push entry and id stay; `deliver` for that id queues nothing, the alert records `delivered: false` and tries again at every emit (B-175) **[L]** | a WARNING | |

## 8. Check it in production

Each is read-only. They are in `analysis_data/mod9-reads-1202/m9_checks.sh` (one `railway ssh` from StockAgent, as in the devbox probe pattern); the printed values are those of 2 Dec, 19:11 IST. The masks print no address, id or message text.

| # | Check | Healthy | Read |
|---|---|---|---|
| 1 | The outbox by channel and status, and what waits | nothing queued or sending older than 10 minutes; `dead` not growing | email 131 accepted, 98 dead; push 143 accepted, 43 dead; nothing waiting. **Dead email is growing by 7 on each weekday** |
| 2 | The last accepted message per channel; dead letters of 7 days by channel, kind and reason | both within a day of a job; none except a member without a push subscription | push accepted 2 Dec 12:12 UTC; **email 26 Nov 11:52 UTC**; 37 "retries exhausted" and 7 "no push subscriptions" |
| 3 | `job_runs` for `morning_brief` and `weekly_review` | `ok`, produced = expected; a weekday with no row is a missed brief | 3 `ok` (`{"briefs": 2}`), 1 `ok` (`{"reviews": 2}`) |
| 4 | The newest brief and review per account | the last trading day's brief, the last Sunday's review | both accounts 2 Dec and 29 Nov |
| 5 | Push subscriptions against the accounts that get a brief | every such account has one | 1 of 2 |
| 6 | The sent-log: lines, `delivered: false`, newest date | under 4,000; 0; within a day or two | 441; 0; 2 Dec |
| 7 | The two model callers, last 8 days | 2 calls a weekday, 2 on Sunday, none failed | all 2 a day, all ok |
| 8 | Delivery warnings of the last 3 days, counted and masked | none | 80 SMTP-drop lines, 30 dead-letter lines (26 email, 4 push), 4 no-subscription lines |
| 9 | The switches in force (flags' values; names only for secrets) | email on only if an address and a transport are set | email on, Gmail host and port 587, no Resend key, VAPID keys set |
| 10 | **A connection-only test of the mail path** (`m9_probe5.py`): greeting, STARTTLS, EHLO; no login, no message | all three succeed | all three succeeded at about 19:08 IST (my clock; the script printed no time): the drop is at the login. **Run it only as a read; it does open a connection to the owner's mail host from production** |

`GET /delivery/outbox` (owner session or machine key) gives the same dead letters with their reasons and the last acceptance per channel; it needs a login, so it was not called here.

## 9. Open questions

| # | Question | Entry |
|---|---|---|
| 1 | Why does Gmail close the connection at the login since 26 Nov? Only a login attempt, the Google account's security page, or a Resend key and verified sender can say or end it. The owner's call | **B-156** (added to) |
| 2 | Should the owner be told in words when a channel is dead, when a dead-letter count passes a limit, or when the 08:50 or Sunday job leaves no row? | Yes: **FIX-057** (section 7) |
| 3 | Should "delivered" in the sent-log and the job record mean accepted, or stay "queued"? And should a message that died be tried again on the next emit? | **B-173**, done by **FIX-058** |
| 4 | Should an account with no push subscription get a push row at all? It is the only way B's rows die every day | **B-174** |
| 5 | Should an account's deletion remove its push entry and keep its id out of the audience? Should the push file be written under a lock? | **B-175** |
| 6 | Should the weekly headline go through the brief's check (banned words, figures)? | **B-176** |
| 7 | Should the index watch refuse a list much shorter than the last one? | **B-177** |

Not entered, no trigger: the sent-log's rotation (about two years off) and the brief's `before_the_open` section, empty or absent in 74 of 134 briefs (most were written before it existed [I]).
