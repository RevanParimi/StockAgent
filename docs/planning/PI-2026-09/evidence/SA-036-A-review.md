# SA-036 step A — fresh-session review receipt

**Story:** [SA-036](../stories/SA-036.md), record durable outcomes for every critical job; **step
A** of the split in STATE (`sequencing_note`): the one outcome contract on every job. Lane:
**decision path, in doubt** (the wrapper runs around the 16:30 review, whose tail is the advisor
and the autopilot; step A edits the code between the reviews and that tail). Implementation
receipt: [SA-036-A-implementation.md](SA-036-A-implementation.md).

**Verdict: ACCEPTED** for revision `927407f`, merged into `main` as `e5326e1`. No critical, high
or medium finding; one low (L1), routed to step D of this card. SA-036 stays open for steps B
to D.

## Review context

- **Fresh session:** autopilot `1128-2359-p4`, code-server, Opus 5.5 at xhigh, from Sat 28 Nov
  2026 23:59 IST into Sun 29 Nov (inside the push window from 00:10). It did not write the code;
  it read the card, the implementation receipt and the diff, not the implementing chat.
- **Production:** nothing read, pushed, deployed, run or sent. No model, search or paid call.

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/SA-036` | `927407f`, three commits on `16476fa` | `927407fb2d7a…`; `55a634f`, `79275ab`, `927407f` |
| `git diff 16476fa 927407f \| sha256sum` | `3b2887ef…f253` (32 files, +2202 −246) | same |
| `kt_manifest.py verify SA-036-A-manifest.json --rev 927407f` | review input `7a9922ae…`, 0 mismatches | 32 files, mismatches [], `7a9922ae…` |
| Drift since | `main` = `c16d825` (records only) | the merge `e5326e1` differs from `927407f` only by `c16d825`'s four record files |

## The contract checked

1. Every registered job runs through one wrapper; a registration any other way, or an id
   outside `JOB_IDS`, fails a test.
2. Each run writes one `job_runs` row and its last-run view entry (status, `scheduled_for`,
   started and finished, counts, error class, the deploy); each write survives the other's
   failure and neither can break the job.
3. A job that raises is recorded `failed` and still raises, so `EVENT_JOB_ERROR` pages.
4. **The 16:30 review's tail runs regardless (AUD-084):** nothing new between the harvest and
   the portfolio pipeline can stop it, and the SA-004 review's F1 is closed.
5. Each job's four-word status says what it did, by counts derived from what was due.

## Adversarial trace: the 16:30 review on the day after a weekday holiday

**Input:** Mon 5 Oct 16:30 IST, reviewing Thu 1 Oct again (Fri 2 Oct a holiday); Friday's record
of Thursday sits in the view with a wrong type (`"runs": "two"`, or `"attempts": [1]`), under the
pre-contract key `daily_review` that both revisions read.

1. **APScheduler** calls `RecordedJob.__call__` (`job_runs.py:192`): `started_at` and
   `scheduled_for` (`latest_fire_time`, guarded, never raises) are taken, then the job runs.
2. **The harvest** (`scheduler.py:1100-1133`) is unchanged; the only `outcome` assigned there is
   `_harvest`'s own local, so the outer `return outcome(...)` is the helper.
3. **The cohort count** (`scheduler.py:1148-1158`): `_previous_review_record()` never raises;
   `summarize` on the bad record raises `ValueError`/`TypeError`, the warning names it, and the
   count is redone with `previous=None`, which reads no file (`review_outcomes.py:113-120`).
4. **The alerts and the portfolio pipeline** (`:1160-1199`) are byte-identical to the baseline
   and run once. The outcome is built only after them.
5. **The record** (`job_outcomes.py:91-141`): the history row, then the view entry under the
   lock; the old `daily_review` key is dropped. `GET /scheduler/status` serves all 26 ids.
6. **Consumers of the view:** `git grep` finds only the status route and the merge itself; no
   open watch, watchdog check or script reads `last_runs.daily_review` or the file.

**On the baseline** (`16476fa`) the same input raises before the alerts and the pipeline
(reviewer case RV1: pipeline calls 0). **On `927407f`** the pipeline runs once.

Further cases traced to the pipeline: the view replaced by a JSON list (RV2), a `telemetry.db`
path that is a folder and a view path that is a folder at once (RV3), and a crash after the
pipeline (`with_pipeline` raising, RV4): the pipeline runs exactly once in each; RV4 is recorded
`failed`, `KeyError`, and raised, so the crash alert fires.

**Other jobs' results spread into `outcome()`:** each `**` spread was read against its source
for a key named like a contract field (`status`, `note`, `detail`, ...), which would raise a
`TypeError` after the job's work was done. None: the backup's summary keys
(`backup.py:301-338`), the deep dive's detail and the rest are disjoint. The two company-event
slots pass `args=[slot]` through the wrapper (RV7). No `EVENT_JOB_EXECUTED` listener reads a
job's return value; nothing outside the scheduler calls a job method.

## Tests: would they fail for the original defect?

- **F1:** the implementation's probe R1 tests run the registered job through its wrapper and
  assert the pipeline ran once; RV1 is the same claim written independently, and it **fails on
  the baseline** (both shapes) and passes on `927407f`.
- **Reviewer mutants** (`analysis_data/sa036/review/mutants.py`, one exact replacement at a time,
  each asserted to occur once, the file restored; the new file and the three SA-004/outcome test
  files): **8 of 10 caught** — the review's `partial` read `ok`; 0 of N read `partial`; the
  legacy record ignored; a gate-withheld forecast counted built; the backup's missing off-site
  copy read `ok`; an undelivered watch report read `ok`; the weekly index failure ignored; the
  legacy key kept. **Not caught:** swapping two names in `_JOB_RUN_COLUMNS` (equivalent: the
  same tuple names the insert's and the select's columns), and dropping the one-minute margin of
  `scheduled_for`'s lookback (no test pins it; a run that late is after APScheduler's own grace,
  and the field is a label no decision reads).
- The implementation's 13 mutants (receipt) were not re-run.
- **Expected values** in the new tests are written out by hand (the 26 ids, IST times, counts
  from fixtures), not read back from the code; the mocked boundaries (run_daily_review, the
  pipeline, the feed, NSE's lists) are stubs with no transport behind them, inside the hermetic
  boundary (`tests/hermetic.py`: no network, a sandboxed `data/`).

## Reviewer cases (`analysis_data/sa036/review/test_reviewer_probe_sa036.py`, ignored; 10 passed on `927407f`)

| Case | What | `927407f` | Baseline `16476fa` |
|---|---|---|---|
| RV1 (×2) | An unmergeable same-session record under the old key | pipeline once | job raises, pipeline 0 |
| RV2 | The view is a JSON list | pipeline once; the view becomes a dict with the run, `ok`, `{"reviews": 2}` | skipped (no contract) |
| RV3 | `telemetry.db` and the view both unwritable | pipeline once; the job returns `ok` | skipped |
| RV4 | `with_pipeline` raises after the pipeline | pipeline once; `failed`, `KeyError`, raised | skipped |
| RV5 (×3) | A restart at 16:44 IST; at 17:30:00; at 17:31:30 (3600 s grace) | `scheduled_for` 16:30, 16:30, none | skipped |
| RV6 | A `produced` with a date and a set, and a circular `detail` | the job's result returned; one history row, `produced.when` = `2026-10-05`; the view not written (logged) | skipped |
| RV7 | `company_events_pm` through its registration with `args` | the feed got `"pm"`; `partial`, `{"symbols": 3, "events": 7}` | skipped |

RV5's first draft expected none at 17:30:30; that is inside grace plus the minute (16:29:30 is
the lookback's start), so the case was corrected to 17:31:30, not the code.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | Low (code inspection; disclosed by the implementer) | `job_runs.py:168-170`, `job_outcomes.py:131-136`, `scheduler.py:139-154` | A daily-review run that raises writes `rl_daily_review`'s view entry with an empty `detail`, which replaces the earlier record of the same session (the history row keeps no `detail`). A later run of that session then counts alone: a ticker the first run completed and this run skips reads missing, and the partial-output alert fires for nothing. Before SA-036 a crashed run wrote nothing. **Trigger:** a third run of one session (two weekday holidays in a row, or an unrecorded self-heal between) after a crashed one. Counts and alerts only; the pipeline still runs; no buy, sell, size or grade changes. | Step D of this card (STATE `sequencing_note`, the card's routed input): keep the earlier `detail` when a failed run has none, with a test. |

Observations, none needing a change:

- **O1:** the audit job reads `ok` with nothing graded and nothing unpriceable (the 7 Aug 0/119
  shape); the watchdog's audit summary still tells them apart, and the KT's limits say a helper
  that swallows its failure is read as its result. SA-034's checks look deeper.
- **O2:** `55a634f`'s message says 23 job methods; there are 24 (26 ids). The receipt says so.

## Commands and environment

- Detached worktrees of `16476fa` and `927407f` (scratchpad), `.stockai` Python 3.13.5,
  hermetic.
- Focused on `927407f`: the new file and the eight changed test files, **729 passed** (11 s).
- Reviewer cases: 10 passed on `927407f`; on `16476fa`: RV1's 2 failed, 8 skipped.
- Mutants: as above (each run with `-x` over four files).
- Guards on `927407f`: `tools/architecture_map/model/check.py` match;
  `scripts/docs/check_kt_docs.py` errors []; `scripts/ci/check_watches.py` 39 open, each with
  its row; `scripts/ci/check_broad_except.py` OK (134 grandfathered).
- **Full suite** on the merge with these records: see "Full suite" below.
- **Not exercised:** production; a real APScheduler fire at 16:30 (the implementation's real
  `BackgroundScheduler` test covers the crash alert); Railway's two variables' values (read from
  its documentation by the implementer, unread here).

## Full suite

On the merge `e5326e1` with these records (the records commit's tree, all but this section's
numbers), through the memory guard (`scripts/ci/guarded_suite.py`, `.stockai` Python 3.13.5,
hermetic), 00:11 to 00:31 IST on Sun 29 Nov: **PASS**. Main step 8,383 passed, 5 skipped,
1 xfailed, 0 failed (416 s, peak anon 1,436 MB); browser step 61 passed (803 s, peak anon
1,977 MB); no process left behind. Anon 1,042 MB at the start, 983 MB between the steps. After
it, only this section's numbers and STATE's history line were filled in; the guards were run
again.

## Documents checked

KT section 9's new "Job outcomes" part (the wrapper, the four words with an example each, the
counts, `scheduled_for`, the deploy fields, the crash path, the hooks, the forecast's withheld
tickers, the backup's rule, the limits), its daily-review outcomes, the data table's `job_runs`
and view rows, section 11's list; `CODEBASE.md`'s status route; `ARCHITECTURE.md`; the testing
guide's 01-A (`last_runs.rl_daily_review.detail`) and new 01-H. They describe the reviewed
behaviour. 01-H's status line is updated with this acceptance. No PDF was built (AGENTS.md).

## Acceptance checklist (step A)

- [x] Every scheduled job records started and finished time, status, counts and an error class
  (`job_runs` and the view; RV2-RV7; the implementation's per-job tests).
- [x] A job that raises still records `failed`; a failed outcome write never breaks the job
  (RV3, RV4, the implementation's real-scheduler crash-alert test).
- [x] `GET /scheduler/status` shows every job's last outcome (all 26 ids, `null` until run).
- [x] An inventory test fails for a registered job id without the wrapper.
- [x] The view and the table survive a restart (the implementation's restart test).
- [x] The card's examples: 0 of 5 ladders `partial`; a gate `skipped_by_gate`; the forecast
  names its withheld tickers and no longer promises a retry.
- [x] SA-004 review F1 closed (RV1 fails on the baseline).
- [x] Living documents describe it.
- [x] Fresh-session review (this receipt).

## Production

**`SA-036-W1`** (added with this acceptance; STATE row and `config/milestones.yaml` entry),
read-only, after the deploy that carries `e5326e1`: `GET /scheduler/status` from an owner
session, or `telemetry.db`'s `job_runs` by a `railway ssh` read (the owner's standing word for
read-only reads, CLAUDE.md section 9). It is due from Wed 2 Dec, so that the reads include two
weekdays and the 1st of the month's jobs (the monthly forecast names any withheld ticker; the
scorecard). **Passes** when every job due since the deploy has one row per run with
`deploy_id` and `git_sha` equal to the deploy's, none reads `InvalidOutcome`, and the 16:30
review's row matches its log line's counts. **Fails** when a due job has no row, or a row's
status contradicts its log (for example `ok` beside a logged "FAILED"). The card's
`production_verification` is `pending_deployment` until the push deploys.

**Read Sun 6 Dec 2026, about 07:45 IST** (autopilot 1206-0732-p2; read-only at the owner's
standing word, CLAUDE.md section 9; probes and counts in [SA-036-B.md](SA-036-B.md)):
**`SA-036-W1` passed.**
- `job_runs` holds 129 rows from 29 Nov 06:30 to 6 Dec 06:30 IST. Every job due in that time has
  one row per scheduled run: 26 job ids, daily, weekday, weekly and month-start (the 1 Dec 02:00
  scorecard and 09:00 forecast). `provider_budget_read` starts 1 Dec 06:25, its first due run after
  the deploy that added it. The 31 Dec calendar update was not due.
- Every row has `deploy_id` and `git_sha`. They form 9 runs of rows, each a `main` commit made
  before its first row, in deploy order (`6315c4e` on 29 Nov to `fa45256` on 6 Dec). No row reads
  `InvalidOutcome`.
- The 16:30 reviews match their count lines (produced of required): 30 Nov 26/41, 1 Dec 41/42,
  2 Dec 41/44 (merged with the 03:35 self-heal run), 3 Dec 42/44, 4 Dec 44/44.
- The 1 Dec monthly forecast reads `ok`, 42 of 42 envelopes; it withheld none.
- No `ok` row sits beside a logged FAILED; the week's console has no FAILED line. Of the 7 other
  jobs' rows that are not `ok`, five name their reason: three IPO refreshes "NSE's IPO lists could
  not be read", the 3 Dec bhavcopy (NSE 403), and the scorecard's email not accepted (BACKLOG
  B-156). The two partial company-event runs (3 Dec 18:30, 4 Dec 08:15) carry counts only.
