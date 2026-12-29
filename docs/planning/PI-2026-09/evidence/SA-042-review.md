# SA-042 — fresh-session review

**Verdict: accepted.** Fresh-session review by autopilot `1206-0836-p5` (code-server, Opus 5.5 at
xhigh, Sun 6 Dec 2026 from 08:36 IST), a session that implemented none of the story (it was built by
`1206-0752-p3` and `1206-0808-p4`). Merged to `main` as `0a39fc7`. Not deployed: it goes out with
the runner's next push of `main` in a job-free window, after the full suite on that commit.
Deployed, it stays off until the owner sets `HC_PING_KEY`.

## Review input, verified

- Baseline `e821ac1`, revision `539d33b` (`story/SA-042`, one commit).
- `git diff e821ac1 539d33b | sha256sum` = `9b221497…6a10`, as the receipt says (17 files, +940 −49).
- `kt_manifest.py verify SA-042-manifest.json --rev 539d33b`: review-input `6229b643…2c74`,
  mismatches [].
- `main` had moved since the baseline by records only (`a49bd0d`: STATE, HANDOFF, the receipt, the
  manifest, SA-037's card). The merge was clean; `git diff 539d33b 0a39fc7` lists only those five
  files, so the 17 reviewed files are byte-identical on `main`.

## Contract checked

The card's acceptance criteria and its three hard-review questions. Code read in full:
`core/ops/witness.py`, `services/scheduler/python/job_runs.py` (`_start`, `_finish`,
`run_recorded`, `RecordedJob`), the settings and `config.yaml` block, the 31 story tests and the
runbook. Read to check the claims: `record_job_run` (returns its record for the hooks even when
both writes fail), `_add_job` (every scheduled job goes through `RecordedJob`), the ten jobs'
triggers and outcomes in `scheduler.py` and `review_runs.review_outcome`, the log handlers
(`RingBufferHandler`, `SQLiteLogHandler`, `ConsoleArchiveHandler`) and `/logs` (owner only).

**One run traced end to end** (the card's 23 Sep example): `_ipo_refresh_job` returns `partial`,
`expected {"ladders": 5}`, `produced {"ladders": 0}` and a free-text note. `RecordedJob` →
`run_recorded` → `_start` → `job_started("ipo_refresh_pm")`: key and slug checked, `put_nowait`,
the sender started once. The job runs. `_finish` → `record_job_run` (the `job_runs` row and the
view, unchanged) → `job_finished(record)` → `status_word` = (`fail`, `partial:ladders 0/5`) →
the sender POSTs `https://hc-ping.com/<key>/ipo_refresh_pm/fail` with that body. Its other
consumers are untouched: the job's return value, the recorded outcome, `GET /scheduler/status`
and the scheduler's error listener (a raising job is still raised again).

**Independent of the implementer's claims:**

- **The ten cron times** in the runbook match `scheduler.py` and `base.py`: `FEEDBACK_CRON`
  `30 16 * * mon-fri`; `IPO_REFRESH_HOUR` 8:00 and `IPO_REFRESH_HOUR_LIVE`/`MINUTE_LIVE` 17:45,
  daily; `IPO_DEEP_DIVE` 19:00 daily; watchdog 06:30 daily; morning brief 08:50 Mon-Fri; bhavcopy
  19:00 Mon-Fri; backup 23:30; audit 23:45; weekly review Sunday 18:00; all `Asia/Kolkata`.
- **What a status word can carry:** every count unit the jobs use is a code constant (`ladders`,
  `issues`, `briefs`, `reviews`, `graded`, `evaluated`, `archives`, `days_synced`, …); every
  `error_type` is `type(exc).__name__`, including the per-ticker `failures` maps (their values are
  class names, their ticker keys never reach the word). Notes and details are never read.

## The card's hard-review questions

- **Can a slow or dead Healthchecks.io delay or fail a job?** No. Reviewer case 1, below: against
  a real loopback server that reads the request and never answers, with the real `requests`
  transport, the job returned in under 0.5 s and was recorded `ok`; the two pings then took one
  3 s read timeout each (about 6 s on the sender thread), were not retried, and were logged as
  `ReadTimeout` without the key. A sender thread that cannot start (case 4) costs the job nothing.
- **Can a ping leak data?** No, at the default log level. Case 2 reads the bytes on the wire: the
  request line is the base, the key and the slug; the body is the word alone; the headers are
  only `requests`' own (Host, User-Agent, Accept-Encoding, Accept, Connection, Content-Type,
  Content-Length). A note, detail, count key and `error_type` holding a ticker, an email and a
  key-like string, and a crash whose message holds them, sent none of them. At `LOG_LEVEL=DEBUG`
  the key reaches a log line: finding L1.
- **SA-037's double ping:** documented where a reader meets it: the module docstring, the
  runbook's "What the messages mean" ("Two messages for one late run are expected") and SA-037's
  card. A manual rerun of the daily review records itself outside the wrapper and sends nothing,
  also documented.

## Independent checks

1. **Old code.** On the baseline's code the 31 witness tests cannot be collected (no
   `core/ops/witness.py`), and the changed wrapper test fails
   (`test_only_the_sa042_witness_hooks_are_registered_until_sa034`: 1 failed, 115 passed).
2. **The reviewer's own cases** (6 scratch tests, not committed; expected results worked from the
   card and Healthchecks.io's ping API, not from the code; at most 12 threads), all as expected:
   1. a silent loopback server, real transport: the job is not delayed; 2 pings, about 6 s on the
      sender, `ReadTimeout` twice in the log, no key;
   2. an answering loopback server: the four request lines and bodies exactly
      (`rl_daily_review/start` "start", `rl_daily_review/fail` "partial:reviews 13/16",
      `ipo_deep_dive/start` "start", `ipo_deep_dive/fail` "failed:RuntimeError"), no private
      string anywhere in a request, no header outside `requests`' own;
   3. the ten jobs three times each from ten threads at once: 60 pings, each job's sequence
      exactly start, result, start, result, start, result; at most one new sender thread;
   4. `_ensure_worker` raising (a thread that cannot start): the job returns and is recorded
      `ok`, both hooks log "not queued: RuntimeError"; the two pings queued before the failure go
      out in order once a sender runs;
   5. a job ended by `SystemExit`: `start` only (the wrapper catches `Exception`), so the check
      goes DOWN at its grace: a true page, the run did not finish;
   6. the receipt's DEBUG residual: no key in any log line at INFO; at DEBUG the key appears, only
      in `urllib3.connectionpool`'s request line (L1).
3. **Focused tests** on `539d33b` (detached worktree): the witness, the wrapper and every test
   file that runs a job through it, 402 passed in 24.9 s.
4. **Guards** on `539d33b`: `check_broad_except`, `check_kt_docs`, the map's `check.py`,
   `check_watches`, `check_deletions`, `check_handoff_size`: all exit 0. The map's `check.py`
   also passes on the merge `0a39fc7`.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | low, confirmed, latent | `core/ops/witness.py:203` (`_post` through `requests`) | At `LOG_LEVEL=DEBUG`, urllib3's `connectionpool` DEBUG line logs each ping's request path, which holds `HC_PING_KEY`. It would reach Railway's console and the owner-only `/logs` buffer (`RingBufferHandler` keeps DEBUG); the SQLite archive keeps WARNING and up only. Production runs at INFO (`LOG_LEVEL` unset, M12 section 1.6), so nothing is written today. Fixture: reviewer case 6 | [BACKLOG B-214](../BACKLOG.md), with its trigger |
| O1 | observation | `review_runs.review_outcome` → `status_word` | A daily review whose reviews are all done but whose portfolio pipeline is partial or failed sends a bare `partial`/`failed`: no count fell short, and the pipeline's reason is free text that can name tickers or users, so it rightly stays out. The runbook's "First look" sends the owner to `GET /scheduler/status` | none |
| O2 | observation | runbook, section 3 | The grace times are first estimates, not measured run times. The runbook says so and to set about twice the longest run after a week; a grace too short shows as a false DOWN, which `SA-042-W1` fails on, and is fixed in Healthchecks.io without code | none |

No critical, high or medium finding. Nothing in the diff changes what is bought, sold, sized or
graded: the hooks only read the run's record after it is written.

## Commands, environment and results

Code-server box, Python 3.13.5 (`.stockai/bin/python`), detached worktree of `539d33b` in the
session's scratch folder; no network beyond loopback; no production read.

| Command | Result |
|---|---|
| `git diff e821ac1 539d33b \| sha256sum` | `9b221497fa8aa851ee8dccdc7e43d87e010c0f8e24764325da6ad7c2e5d46a10` |
| `scripts/docs/kt_manifest.py verify docs/planning/PI-2026-09/evidence/SA-042-manifest.json --rev 539d33b` | mismatches [] |
| `pytest -q tests/unit/test_witness_sa042.py tests/unit/test_job_runs_sa036.py test_company_events_pr006.py test_backup_partial_sa036.py test_review_runs_sa036_d.py test_scheduler_delivery_jobs.py test_screen_cut_pr041.py` (all `tests/unit/`) | 402 passed, 24.9 s |
| the same two story files on the baseline's code | witness tests not collectable; the hook test fails (1 failed, 115 passed) |
| the reviewer's 6 cases (scratch, deleted with the worktree) | 6 passed, 8.1 s |
| the six guards above, on `539d33b`; `check.py` again on `0a39fc7` | exit 0 |

**Not exercised:** Healthchecks.io itself, Telegram and the TLS path to `hc-ping.com` (no account,
no network); production. **The full suite** was not re-run here: it passed through the memory guard
on `539d33b` (the implementation receipt: 9,429 + 62 browser), the merge adds only record files,
and the runner runs it on the exact commit before any push.

## Acceptance checklist

- Ping helper: start, success, fail; word at most 100 characters; one daemon sender, 3 s timeout,
  never retried, never raises, never delays the job: **met** (story tests; cases 1, 3, 4).
- Payload only the slug and the word; no user data, tickers or secrets: **met** (case 2; L1 is a
  log line, not the payload, and only at DEBUG).
- `ops.witness.checks` holds the card's ten jobs; the inventory test fails on an unregistered one:
  **met**.
- Status mapping, `skipped_by_gate` as `skipped:gate` success: **met**.
- Off without `HC_PING_KEY`, no connection attempted, the default in tests: **met** (the hermetic
  harness test, both halves).
- Runbook (account, Telegram, each check with cron, `Asia/Kolkata` and grace, where to set the key,
  pausing): **met**; HANDOFF now links it.
- Documentation: KT sections 9 and 10, M12, guide case 12-X, the map and the Atlas describe the
  reviewed behaviour.

## Decision and follow-up

**Accepted** for revision `539d33b`, merged as `0a39fc7`. SA-042 is `done`;
`production_verification` is `pending_deployment`.

- **Rollout is the owner's** (the card; not authorized here): the channel question first
  (Healthchecks.io + Telegram, or the devops product's channel; HANDOFF "Waits for you"), then the
  [runbook](../../../modules/M12-witness-runbook.md): the account, the ten checks, Telegram's
  test message, `HC_PING_KEY` in Railway. Rollback: unset `HC_PING_KEY`.
- **Watch `SA-042-W1`** (added with this acceptance; STATE row and registry entry): from the day the
  key is set, 7 days; every recorded run of the ten jobs has its start and result ping, no false
  DOWN, no `[witness]` warning.
- **B-214** (L1).

## The channel: Discord (8 Dec 2026)

The owner, 8 Dec 2026 (CLAUDE.md section 9): **SA-042's channel is Discord, not Telegram** (it
replaces D2 of 24 Sep). Healthchecks.io stays the witness and posts to a Discord channel webhook,
its own integration. The [runbook](../../../modules/M12-witness-runbook.md)'s section 2 is
rewritten for Discord, with the step that sets the channel's phone notifications to all messages;
guide case 12-X and M12's operations page say Discord. No code change: `core/ops/witness.py`
sends only to Healthchecks.io. The design text (`TECHNICAL_DESIGN.md`), the architecture map's
curated M12 text and `witness.py`'s docstring still say Telegram: they change with the next story
that rebuilds the Atlas or touches the witness (the Atlas embeds the design text). The sign-ups,
the webhook and `HC_PING_KEY` stay the owner's steps; `SA-042-W1` reads after the key is set.
Recorded by autopilot `1208-0908-p1`.

## Production: `SA-042-W1` passed (30 Dec 2026)

Autopilot 1230-0101-p9 (OPS-008), read-only. 22 to 29 Dec: each of the ten jobs has a start and a success ping in Healthchecks.io for every
row in `job_runs` (all `ok` or `skipped_by_gate`), no check went down, and `HC_PING_KEY` is set. The only `[witness]` warnings are four 404s
on 22 to 25 Dec for `ops_status_green`, the status check of SA-041 (not one of the ten), before that check was made.
