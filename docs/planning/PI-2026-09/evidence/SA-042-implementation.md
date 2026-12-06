# SA-042 — implementation receipt: an outside witness for missed jobs

**Story:** [SA-042](../stories/SA-042.md), P1, design §5.4 of the
[production observability design](../../../superpowers/specs/2026-09-24-production-observability-design.md);
owner decisions D1 (Healthchecks.io) and D2 (Telegram), 24 Sep 2026. Profit-path step:
**measure** (it tells the owner when the jobs that invest, hold, sell and measure did not run).

**Lane: decision path, in doubt** (AGENTS.md step 4), as SA-036: the hooks run inside the one
wrapper around every job, the 16:30 review among them, whose tail is the advisor and the
autopilot (buys and sells); the card also asks for a fresh-session hard review. **Status:
`review_required`.** Built across two sessions (TOKEN-2's hand-over): the second finished it,
self-reviewed the whole story diff and ran the guards and the full suite itself. The fresh review
follows in another session.

## Hand-over, finished (6 Dec)

The first session handed over at 08:06 with the code built and uncommitted in `main`'s tree; its
next steps were (1) the branch, (2) the two KT lines, (3) a long `__all__` line, (4) guards and the
suite, (5) the commit, the manifest and the records. The second session did all five:

- `story/SA-042` reset to `main`'s head `e821ac1` (the hand-over's records commit), which carried
  the tree; the code is one commit on it, `539d33b`.
- `docs/TECHNICAL_DESIGN.md` section 9: the wrapper's before- and after-run hooks are the
  witness's start and result pings, off until `HC_PING_KEY`; SA-034's checks will join them.
  Section 10: the witness is built and off until the key, with the runbook's link (was "Planned").
  Map regenerated, the Atlas rebuilt (it cites section 10).
- `job_runs.py`'s `__all__` wrapped under 100 characters.
- One line in SA-037's card, on `main`: a catch-up run pings like any late run (DOWN, then UP).

**Self-review of the whole diff** (the finishing session's own, not the fresh review):

- The job's thread only calls `ping_key()`, a regex, `put_nowait` and, once, `Thread.start()`;
  both hooks and `_start` catch everything; the send is on the `witness-ping` thread. A job cannot
  wait on the network. If `record_job_run` itself raised, `_finish` returns before the hooks: the
  check gets `start` and no result and goes DOWN at its grace, which is the right page.
- Every log line names a class, an HTTP status, a slug or a count; never the URL or an exception's
  text (a `requests` error's text holds the URL, so the key).
- The runbook's ten cron times and days match the code: `FEEDBACK_CRON` `30 16 * * mon-fri`,
  `IPO_REFRESH_HOUR` 8 and 17:45, `IPO_DEEP_DIVE` 19:00, watchdog 06:30, morning brief 08:50
  Mon-Fri, bhavcopy 19:00 Mon-Fri, backup 23:30, audit 23:45, weekly review Sunday 18:00.
- **Residual, for the reviewer (low):** at `LOG_LEVEL=DEBUG`, urllib3's own DEBUG line logs the
  request path, which holds the key. The default is `INFO` (`base.py`), so nothing is written
  today; quieting a library's logger for the whole app was left out of this story.
- `flush()` is for tests and shutdown; nothing in the app calls it. Pings queued at a process's
  exit are lost with the daemon thread: the check then goes DOWN at its grace, a true page.

## Phase

- **Implementation, two sessions** (code-server, Opus 5.5 at xhigh, Sun 6 Dec 2026): autopilot
  `1206-0752-p3` built it from 07:53 IST and handed over at 08:06 (TOKEN-2); autopilot
  `1206-0808-p4` finished it from 08:08. Baseline **`e821ac1`** (`main`), revision **`539d33b`**
  on `story/SA-042`, local only; only a fresh review's acceptance merges it.
- **Production:** nothing read, written, run, sent or spent. No account was created and no
  variable set: those are the owner's (the card's rollout).
- Box check "nothing new" at the start; the daily health line for 5 Dec was already written.

## What was built

| Where | Change |
|---|---|
| `core/ops/witness.py` (new) | `job_started(job_id)` and `job_finished(record)` queue one ping each for a job named in `ops.witness.checks`: `/start` ("start"); success ("ok", or "skipped:gate" for `skipped_by_gate`); `/fail` with the reason for `partial` and `failed` (`status_word`: "partial:ladders 0/5", "failed:ValueError", "failed:reviews 0/16"). The word is built only from the status, an error class name that is an identifier, and counts whose units are code-style names (`[a-z][a-z0-9_]*`) with plain integer values; at most 100 characters. One daemon thread (`witness-ping`) sends them oldest first: one POST of the word, `timeout` 3 s, never retried; a failure is logged by its class or HTTP status, never by its URL (which holds the key). `put_nowait` on a queue of 64: full, the ping is dropped and logged. `HC_PING_KEY` unset or malformed: nothing is queued and no thread starts |
| `services/scheduler/python/job_runs.py` | `BEFORE_RUN_HOOKS = [witness.job_started]`, called by `_start` before the job, each hook in its own `try`; `AFTER_RUN_HOOKS = [witness.job_finished]` (the existing after-run loop). Nothing else in the wrapper changed |
| `src/backend/shared/config/settings/base.py` | `HC_PING_KEY` (environment only, a secret), `WITNESS_PING_URL`, `WITNESS_TIMEOUT_SECONDS`, `WITNESS_CHECKS` |
| `config.yaml` | New `ops.witness` block: `ping_url` `https://hc-ping.com`, `timeout_seconds` 3, `checks` the card's ten jobs, each slug its job id |
| `tests/unit/test_witness_sa042.py` (new) | 31 tests, below |
| `tests/unit/test_job_runs_sa036.py` | `test_no_hook_is_registered_until_sa042_and_sa034` becomes `test_only_the_sa042_witness_hooks_are_registered_until_sa034` |
| Docs | Runbook `docs/modules/M12-witness-runbook.md` (new); `docs/modules/M12-operations.md` (Read this first 4, 1.1, 1.4, 6, 7, 8); `TEAM_TESTING_GUIDE.md` case 12-X; the architecture map's M1.2 hook line and M12.3 (file, code, config, logic), the Atlas's M12.3 line count (11 → 16, no money rule); map and Atlas rebuilt |

**Design choices** (routine, taken): one sender thread rather than a thread per ping, so a fast
run's result can never overtake its start (Healthchecks.io would wait for a success that already
came and page) and threads cannot pile up behind a hanging service; a bounded queue that drops
rather than blocks; no `rid` run ids and no `?create=1` (the owner creates the checks; the
payload stays slug and word); slugs equal to job ids (Healthchecks.io's alphabet allows `_`).
**Not built:** `ops_status_green` (design §5.4), which needs SA-041's verdict; SA-041 adds it.

## Tests

| Command | Result |
|---|---|
| `pytest -q tests/unit/test_witness_sa042.py tests/unit/test_job_runs_sa036.py` | 148 passed (5.5 s) |
| `scripts/ci/guarded_suite.py` (full suite, memory guard), on the tree committed as `539d33b` | PASS (exit 0): main 9,429 passed, 5 skipped, 1 xfailed in 7 min 7 s, peak anon 1,589 MB; browser 62 passed in 15 min 3 s, peak anon 2,221 MB; 08:10 to 08:33 IST |
| Guards: `check_broad_except`, `check_kt_docs`, architecture map `check.py`, `check_watches`, `check_deletions`, `check_handoff_size` | all exit 0 |

What the 31 tests hold, with hand-written expectations from the card:

- **Inventory:** `config.yaml`'s checks are exactly the card's ten, each names a job the scheduler
  registers with every switch on, each slug is in Healthchecks.io's alphabet; the wrapper's hooks
  are the witness's.
- **Status mapping (9 cases):** ok → success "ok"; gated → success "skipped:gate"; the card's
  "partial:ladders 0/5"; partial with a ticker in its note → "partial:reviews 13/16"; failed with
  an error class, with counts only, with nothing; an unknown status → fail.
- **A run end to end** through `run_recorded` with a fake transport: start then result, exact URLs
  and bodies; a crashing job sends "failed:ValueError" and still raises; a job outside the checks
  sends nothing; five runs ping in the order they ran.
- **The four transport answers** (200, HTTP 500, `requests.Timeout`, `requests.ConnectionError`):
  the job's return value and its recorded outcome are identical, one try per ping.
- **A hanging witness:** 60 runs (120 pings) behind a transport that blocks: under 2 s in all, at
  most one new thread, drops logged, at most 65 sent once released.
- **No leak:** a run whose note, detail and counts hold a ticker, an email and a key-like string
  sends only the slug and the word; the real `_post` sends the word as its only body with one
  Content-Type header; a transport error whose text holds the key, and an HTTP 404, are logged
  without the key.
- **Off:** key unset → the transport is never called, `_ensure_worker` never runs, nothing queued;
  three malformed keys → nothing sent; under `tests/hermetic.py`'s network block with the real
  transport, no attempt with the key unset, and exactly one, to `hc-ping.com` from the
  `witness-ping` thread, with it set (so the first half is not vacuous); the key is read from the
  environment only and never appears as a `config.yaml` key.

Threads: every test starts at most the witness's one sender thread (box rule: under 100).

## Hard review questions (the card's), as built

- **Can a slow or dead Healthchecks.io delay or fail a job?** The job's thread only calls
  `put_nowait` and, at the first ping, `Thread.start()`; both hooks catch everything
  (a thread that cannot start, at the box's task cap say, is a logged warning). The send, its DNS
  and its 3 s timeouts are on the sender thread. Tested above.
- **Can a ping leak data?** The body is the status word, built from the status, a class name
  matching an identifier, and counts of code-named units; the URL is the base, the key and the
  configured slug. Notes, details and exception messages never reach it. Tested above.
- **SA-037's double ping:** a late run (APScheduler's misfire grace today, SA-037's catch-up once
  built) goes through the wrapper, so after a DOWN it sends a late start and result and the check
  comes UP: two messages for one late run. Documented in the module docstring and the runbook
  ("What the messages mean"); a line for SA-037's card is the Handover's step 5. A manual rerun of the daily review
  records itself outside the wrapper and sends nothing (documented).

## Review input

- Baseline `e821ac1`, revision `539d33b` (`story/SA-042`, local only, one commit).
- `git diff e821ac1 539d33b | sha256sum` =
  `9b221497fa8aa851ee8dccdc7e43d87e010c0f8e24764325da6ad7c2e5d46a10` (17 files, +940 −49).
- Manifest [SA-042-manifest.json](SA-042-manifest.json) (17 files, git blob and SHA-256 per
  file): review-input SHA-256 `6229b64338f4ed954056a637c9f26cdd75a70ea3701f8d127c8b2a145b002c74`;
  `kt_manifest.py verify … --rev 539d33b`: mismatches [].
- Read first: `core/ops/witness.py`, the `job_runs.py` hunks, `tests/unit/test_witness_sa042.py`,
  then the runbook. The card's three hard-review questions are answered above, as built.
- HANDOFF and SA-037's card name the runbook as a path, not a link, until the merge puts it on
  `main` (a link to it from `main` fails `check_kt_docs`); the acceptance may make them links.

## Rollout (the owner's; not authorized here)

Create the Healthchecks.io account and the ten checks, connect Telegram, set `HC_PING_KEY` in
Railway: the runbook (`docs/modules/M12-witness-runbook.md`). Production verification is
Healthchecks.io's own test message, then one real day of check-ins. Rollback: unset
`HC_PING_KEY`. The owner's 5 Dec word asks first whether the alert channel should come from the
devops product: recorded in HANDOFF "Waits for you". Until then the witness is built and off.

## Production watch (proposed, added with acceptance)

`SA-042-W1`, from the day `HC_PING_KEY` is set, for 7 days, read on Healthchecks.io (the owner)
or by `GET /scheduler/status` beside it: every run of the ten jobs has a start and a result ping,
no check DOWN without a matching `job_runs` row that is late, `partial` or `failed`, and no
`[witness]` warning in the backlog. Fail: a false DOWN, a missing ping for a recorded run, or a
dropped ping.

## Documents

Above. The PDF is not rebuilt (AGENTS.md). `TECHNICAL_DESIGN.md` sections 9 (the wrapper's
hooks) and 10 (the witness, built and off) changed; it adds no job to section 9's list.
