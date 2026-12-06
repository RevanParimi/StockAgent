# SA-042 — implementation receipt: an outside witness for missed jobs

**Story:** [SA-042](../stories/SA-042.md), P1, design §5.4 of the
[production observability design](../../../superpowers/specs/2026-09-24-production-observability-design.md);
owner decisions D1 (Healthchecks.io) and D2 (Telegram), 24 Sep 2026. Profit-path step:
**measure** (it tells the owner when the jobs that invest, hold, sell and measure did not run).

**Lane: decision path, in doubt** (AGENTS.md step 4), as SA-036: the hooks run inside the one
wrapper around every job, the 16:30 review among them, whose tail is the advisor and the
autopilot (buys and sells); the card also asks for a fresh-session hard review. **Status after
this phase: `in_progress`, handed over at the context budget (TOKEN-2).** The next session
finishes the implementation (Handover, below); the fresh review follows in another one.

## Handover (6 Dec, 08:06 IST)

**Done, uncommitted, in `main`'s working tree** (the branch `story/SA-042` exists at `57fc969`
with no commit of its own; the records commit for this handover is on `main`):

- new, staged: `core/ops/witness.py`, `tests/unit/test_witness_sa042.py`,
  `docs/modules/M12-witness-runbook.md`;
- modified: `config.yaml`, `services/scheduler/python/job_runs.py`,
  `src/backend/shared/config/settings/base.py`, `tests/unit/test_job_runs_sa036.py`,
  `docs/modules/M12-operations.md`, `docs/TEAM_TESTING_GUIDE.md`,
  `tools/architecture_map/model/curated/{atlas.yaml,modules/M01-platform.yaml,modules/M12-operations.yaml}`,
  `docs/architecture-map/{model.json,TREES.md,index.html,atlas.html}` (regenerated and rebuilt).

**Checks so far:** the two test files, 148 passed; the six guards exit 0. **The full suite has
not passed on this diff:** its run was stopped by this session after 94 s (guard log 08:05:31,
"stopped", not a failure) to take in the KT edit below first.

**Next, in order** (the finishing session self-reviews the whole diff, AGENTS.md step 4):

1. `git checkout -B story/SA-042` from `main`'s head (carries the tree).
2. `docs/TECHNICAL_DESIGN.md` section 9 (about line 4094): "The wrapper's after-run hooks are
   empty; the outside witness (SA-042) and the post-job checks (SA-034) register there" is now
   wrong: the before- and after-run hooks are the witness's start and result pings (ten jobs,
   off until `HC_PING_KEY`); SA-034's checks will join them. Section 10 (about line 4402):
   "**Planned:** a witness outside the app" becomes built and off until the key, with the
   runbook's link. Rebuild the Atlas if a test asks (`npm run build` in
   `tools/architecture_map/atlas`).
3. Optional tidy: `job_runs.py`'s `__all__` line runs past 100 characters.
4. Guards, then the full suite through `scripts/ci/guarded_suite.py` in the background.
5. Commit on `story/SA-042`; `kt_manifest.py write`, the digest; fill "Review input" and the
   suite row below; status `review_required`; on `main`, one line in SA-037's card (a catch-up
   run pings the witness like any late run: DOWN, then UP; see the runbook) and the records.

No Opus check is owed (this session ran on Opus).

## Phase

- **Implementation** (autopilot `1206-0752-p3`, code-server, Opus 5.5 at xhigh, Sun 6 Dec 2026
  from 07:53 IST), handed over at 08:06. Baseline **`57fc969`** (`main`). The revision on
  `story/SA-042` comes with the next session's commit; only a fresh review's acceptance merges it.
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
| `scripts/ci/guarded_suite.py` (full suite, memory guard) | not yet passed on this diff (Handover) |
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

- Baseline `57fc969`; the revision, digest and manifest are written when the code is committed
  (Handover, step 5).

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

Above. The PDF is not rebuilt (AGENTS.md). `TECHNICAL_DESIGN.md` is not changed: KT section 9
lists jobs, and the witness adds none.
