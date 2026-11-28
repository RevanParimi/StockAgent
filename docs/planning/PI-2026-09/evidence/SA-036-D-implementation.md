# SA-036 step D — implementation receipt

**Story:** [SA-036](../stories/SA-036.md), record durable outcomes for every critical job.
**Step D** of the split in STATE (`sequencing_note`): the daily review records `partial` when
holdings fail inside the portfolio pipeline; manual reruns (`POST /scheduler/daily-review`, the
startup self-heal) are recorded; the SA-004 review's I1 and I2; the step A review's L1.
Profit-path step: **measure**, and through it **hold** and **sell**: a 16:30 run that advised
none of a user's holdings (so sold none of them, even one past its stop) read `ok`; a hand
rerun that completed the day left the day reading `partial`, and the next run of that session
paged for nothing.

**Lane: decision path, in doubt** (STATE `review_lane`). This step edits the portfolio
pipeline (`core/portfolio/pipeline.py`, the advisor and the autopilot) and the 16:30 job's
harvest, between the reviews and the trading tail; a mistake there stops a trading day's
trades. **Status after this phase: `review_required`.** The next fresh conversation performs
the hard review from `REVIEW.md`; this phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1129-0052-p5`, code-server, Opus 5.5 at xhigh, Sun 29 Nov 2026
  from about 00:52 IST, inside the push window). Baseline **`4a6dbf1`** (`main` with the
  in-progress record). **Revision for review: `4e3ca2c`** on `story/SA-036` (local only, two
  commits: `1e232b8` the code, tests and documents; `4e3ca2c` the KT header's revision, which
  must already hold the files the KT links, as step A's did). Only a fresh review's acceptance
  merges it into `main`.
- **Production:** read only, at the owner's standing word (CLAUDE.md section 9): GitHub's CI for
  `37c72a0` (`check_github_ci.py`, GREEN), Railway's deployment list (`7c201dcf` SUCCESS for
  `37c72a0`) and `/health` (200 at 01:46 IST). Nothing pushed, deployed, run or sent by this
  phase. No model, search or paid call.

## What changed [code]

1. **The pipeline counts what it left undone** (`core/portfolio/pipeline.py`). It still returns
   `completed`, and adds `holdings` (the holdings it was due to advise), `not_advised` (one
   `{"symbol", "why"}` per holding with no close for the session, `no close <Error>`, or whose
   advisor step raised, `advisor <Error>`) and `steps_failed` (`autopilot`, `value_point`: users
   whose step raised). Only counters in the existing `except` blocks and the return; the
   closing log line is a WARNING when anything is undone. No user id is kept.
2. **`review_outcomes`**: `pipeline_shortfall(result)` writes the line ("5 of 5 holding(s) not
   advised (advisor RuntimeError: …); autopilot failed for 1 user(s)"), at most 300 characters,
   `""` for an older result shape or counts it cannot read; `pipeline_status` reads a completed
   run with a shortfall as `partial`, so `with_pipeline` makes the run `partial` and
   `pipeline_ok` false. `not_run` (a run that was not due to run the pipeline: the self-heal, a
   backfill's earlier dates) leaves the cohort alone to decide. `summarize(...,
   carry_unattempted=True)`: a ticker a rerun did not review keeps its earlier record whole
   (`this_run` null); an earlier outcome it cannot read raises, and the caller counts the run
   alone. `excluded` drops a symbol that is also required (I1). `not_started(sym)` (I2).
3. **`services/scheduler/python/review_runs.py`** (new): the daily review's run record, whoever
   ran it. The 16:30 job's helpers moved here unchanged (`previous_review_record`,
   `count_review_cohort`, the status words) with `review_outcome` (the job's outcome, now with
   `trigger`, `pipeline_shortfall`, `not_started`). `record_manual_reviews(trigger, started_at,
   by_date, pipeline_date, pipeline, …)` records each session a manual run reviewed, oldest
   first, as an `rl_daily_review` run with no `scheduled_for` and a note `manual: <who>`:
   - the view holds the same session ─► merge: its tickers counted again (a feedback entry from
     either run stands), the others carried, `excluded` and `duplicates` kept;
   - a later session, or none ─► its record becomes the view's;
   - an older session ─► the history row only (`record_job_run(update_view=False)`), so the next
     scheduled run still finds the latest session.
   It never raises; it does not call the after-run hooks (those are for scheduled runs).
4. **Who records:** `scheduler_api._review_task` (both routes pass their name as `trigger`;
   `_run_reviews` adds `error_type`; `_review_outcomes` maps the results in SA-004's words,
   leaving out the pairs it skipped for cadence or existing feedback) after the pipeline, whose
   status and shortfall go to its last date only; `server._self_heal_rl` (its reviews, no
   pipeline). Each call is guarded: a failed record never breaks the rerun.
5. **The 16:30 job** (`scheduler.py`): at the harvest budget a review not yet started is
   cancelled there (`Future.cancel()`; `executor.shutdown(cancel_futures=True)` did the same a
   moment later) and reads `not started`; a running one reads `timeout` as before (I2). The
   pipeline's shortfall is logged and passed to the outcome. The record is built by
   `review_outcome`; the scheduled note is unchanged in form.
6. **`record_job_run`** (`job_outcomes.py`): a `failed` run with no detail of its own keeps the
   earlier entry's `detail`, with `detail_from` (that run's start, or the one it carried), or the
   pre-contract record under the old key (L1). The view's read-modify-write also takes a file
   lock (`scheduler_job_outcomes.json.lock`, 10 s): a manual run may write from the API-only
   worker while the scheduler writes from the primary.

## Routine choices (recorded for the reviewer)

| Choice | Taken | Why |
|---|---|---|
| Which pipeline failures count | holdings not advised (no close, advisor raised); a user's autopilot or value point raised | They lose a decision, a trade or the value record; digest, delivery, reconciliation, case upkeep and plain words cost words, and stay logs (SA-034 looks deeper) |
| A holding with no close | not advised, counted | It gets no verdict, so no sale even past its stop |
| Where `partial` is decided | derived in `review_outcomes`; the pipeline keeps `completed` | The portfolio route and the tests read the pipeline's word; additive fields only |
| A manual run's job id | `rl_daily_review`, `scheduled_for` null, note `manual: <who>` | One record per session, whoever ran it; SA-036-W1 can tell them apart |
| One row per session | yes (a backfill of 5 days writes 5) | Each row's counts are one session's cohort, like a scheduled row |
| An older session's rerun | history only | The view must keep the latest session for the next merge |
| L1's scope | every job, not only the review | A crash should not wipe any job's last known detail; marked `detail_from` |
| I1 | `excluded` lists disabled symbols not required, in `summarize` | Both paths get it; completion was already right |
| I2 | cancel at the budget and say `not started` | The label is exact (cancel succeeds only for one that never started) |
| An alert for a pipeline `partial` | none | The card asks for the record; alerts are SA-034's |

## Tests

- **New: `tests/unit/test_review_runs_sa036_d.py`** (32 tests). Expected values are written out
  from the card and the scenario (Mon 5 Oct reviewing Thu 1 Oct after Fri 2 Oct; the card's
  five holdings).
  - The pipeline, through the real `run_post_review_pipeline` (outside surfaces faked as in
    `test_portfolio_pipeline.py`): the card's example (5 holdings, every advisor call raises:
    `completed`, 0 advice, 5 not advised, `partial`, the line written out); a holding with no
    close plus a user's autopilot and value point raising; a clean run with no shortfall.
  - `pipeline_shortfall`: grouping by reason, steps, unreadable counts, an older shape, a
    non-completed run, the 300-character cut; `with_pipeline` with `not_run` and `partial`.
  - The 16:30 job: a completed pipeline with five holdings unadvised reads `partial` with its
    note while the reviews' own partial alert stays silent (3 of 3); an older result shape
    still reads `ok`.
  - Manual reruns, through `_review_task` and the registered job's wrapper: **the merge** (Fri's
    run fails B, the owner reruns B, Mon's run fails B again: `ok`, B `from_earlier_run`, the
    partial alert silent; the rerun's row has `scheduled_for` null and the note); a rerun that
    fails again; an older session (history only, the view byte-equal); a backfill of two days
    (two rows, oldest first; only the last ran the pipeline); skipped pairs not counted; probe
    R1's shape met by a rerun (counted alone); a dead recorder never breaks the rerun; the
    backfill route names itself; the daily-review route's stub takes the trigger
    (`test_autopilot_api.py`).
  - The self-heal, through `server._self_heal_rl` with its stores faked: its reviews are one row,
    `manual: startup self-heal`, no pipeline (`not_run`); **a self-heal between two runs of a
    session** (the step A review's trigger): Mon's run reads `ok`, alerts `[(2, 3), (3, 3)]`.
  - L1: a crashed run (the outcome raising after the pipeline) keeps Friday's detail and
    `detail_from`; the third run reads `ok`; generic: a second crash keeps the first
    `detail_from`, a run with its own detail or another status replaces it, the pre-contract
    record is kept on the first crash after the deploy; `update_view=False` leaves the view.
  - The file lock: a second holder of the lock makes the view write wait.
  - I1: `summarize` and the job (`B` enabled and disabled: `excluded` `["OFF"]`, required 3).
  - I2: one worker; A done, B running, C waiting when the budget runs out: B `timeout`
    (`stragglers`), C `not started` (`not_started`), C never runs, the pipeline runs once.
- **On the baseline `4a6dbf1`** (the new file copied into a detached worktree, the new module's
  import made optional): 30 of 31 then-existing tests fail. The behaviour cases fail for the
  defect, not only for missing names: the I1 job case (`['B', 'OFF']`), the pipeline-partial
  job case (`ok`), the I2 case (no `not_started`), the self-heal-between case (the view still Friday's run:
  `partial`, `runs` 1, 2 produced); the crash case fails at the empty detail (L1 reproduced); a probe of the merge
  scenario without the new keyword fails with the partial alert `(2, 3)` (the false page).
- **Mutants** (`analysis_data/sa036/d/mutants.py`, one exact replacement at a time, each
  asserted to occur once, the file restored; the new file, `test_job_runs_sa036.py`,
  `test_daily_review_outcomes_sa004.py`, `test_autopilot_api.py`): **17 of 17 caught** — the
  advisor's, the no-close and the autopilot's failures not counted; the shortfall ignored by the
  status; an older rerun replacing the view; a rerun not carrying the others; the pipeline status
  on every date; a crash wiping the detail; a second crash re-dating it; `not started` read as
  `timeout`; an enabled duplicate still excluded; `not_run` unhealthy; the route's trigger
  dropped; the self-heal not recorded; the manual note unnamed; an unreadable carried outcome
  accepted; the file lock removed.
- **Focused:** the 68 test files that touch the pipeline, the scheduler routes, the scheduler,
  the review outcomes, the job outcomes or the server: 2,863 passed, then the map guard's 2
  failures and 3 errors (the new module in no module), fixed in the model.
- **Guards:** `tools/architecture_map/model/check.py` match (model, trees and page rebuilt);
  `scripts/docs/check_kt_docs.py` errors [] at `4e3ca2c`; `scripts/ci/check_watches.py` 40
  open, each with its row; `check_broad_except.py` OK (134 grandfathered; the new handlers log).
- **Full suite on `4e3ca2c`:** **PASS** through the memory guard (`scripts/ci/guarded_suite.py`,
  `.stockai` Python 3.13.5, hermetic), 01:46 to 02:06 IST on Sun 29 Nov: main step 8,415
  passed, 5 skipped, 1 xfailed, 0 failed (447 s, peak anon 1,455 MB); browser step 61 passed
  (799 s, peak anon 1,903 MB); no process left behind. Anon 1,013 MB at the start, 955 MB after.

## Documents

KT section 9 (job outcomes: a manual review run's row, a failed run's kept detail, the file
lock, the limits; daily-review outcomes: `timeout` and `not started`, an enabled duplicate not
excluded, manual reruns with an example, the pipeline's shortfall with the card's example, the
limits), the data table's two job rows, section 11's list (step D gone), the header's revision;
`RL_DESIGN.md` sections 8 and the self-heal; `CODEBASE.md` (the tree, `review_outcomes`,
`pipeline`, `scheduler_api`, `server`); the testing guide's new case 01-I. The architecture
map's M1.1 (the self-heal records), M1.2 (files, code, the budget's two words, the pipeline's
partial, a review run by hand) and M5.1 (what the pipeline returns), regenerated, page rebuilt.

## Self-review [code inspection; not the fresh review]

- **The tail still runs regardless (AUD-084):** between the harvest and the pipeline the only
  new code is the `cancel()` branch inside the budget handler (no I/O, cannot raise). After the
  pipeline, `pipeline_shortfall` runs inside the existing guard: if it raised, the pipeline has
  already run once, and the run would read `failed` (no rerun).
- **Nothing a buy, sell, size or grade reads changed:** in the pipeline, counters in existing
  `except` blocks, a log level and three return fields; the advisor, the autopilot, the value
  point and the digest are as they were. The reviews' learning writes are unchanged; I2 cancels
  at the budget what `shutdown(cancel_futures=True)` cancelled a moment later.
- **The manual paths:** the routes' and the self-heal's reviews, pipeline call and order are
  unchanged; the record comes after them, guarded.
- **Volume:** one more history row per session a manual run reviews (a first-of-month self-heal
  after a dead scheduler: about 20).

## Limits and what the reviewer should look at

- **Merge across processes:** the file lock guards the view's write, not the read-merge-write of
  a session's record. A manual rerun on the API worker and the 16:30 run of the same session at
  the same moment can each miss the other's merge (the later write wins; both history rows
  stay).
- **A manual run that reviewed nothing on its pipeline's date** (all skipped) records no row, so
  that pipeline run is in the logs only. The portfolio route's own pipeline run, `POST
  /scheduler/forecast` and the CLI's `daily-review` (automobile store only) are not recorded.
- **The cohort summary line** ("[Scheduler] Daily review … required outcomes …") now logs from
  `services.scheduler.python.review_runs`, not the scheduler's logger; its text is unchanged and
  nothing reads it by logger name (`git grep`).
- **A pipeline `partial` sends no alert;** it is in the record, the note and the log.
- **Adversarial checks suggested:** a manual rerun with a `ticker` the managed list lacks (it
  joins that session's cohort as required); a backfill across a month boundary; a view whose
  `review_date` is not an ISO date (the rerun replaces the view); the pipeline returning
  `not_advised` with a non-dict row; two self-heals in one month (the checkpoint skips done
  tickers, so the second records nothing).

## Review input

- Baseline `4a6dbf1`, revision `4e3ca2c` (`story/SA-036`, local only, two commits).
- `git diff 4a6dbf1 4e3ca2c | sha256sum` =
  `535eb5b9c18f03d545fd3154aa6f3d4a429abc38e216ad3fbecb57634c71a34f` (18 files, +1330 −156).
- Manifest [SA-036-D-manifest.json](SA-036-D-manifest.json) (18 files, git blob and SHA-256 per
  file): review-input SHA-256
  `6cf6ba4aa022f5db3e279baf0d53f6c8e23e8a0f905e5680c9655428b88036b6`;
  `kt_manifest.py verify … --rev 4e3ca2c`: mismatches [].

## Production watch (proposed, added with acceptance)

`SA-036-W2`, read-only, from the first weekday 16:30 run after the deploy that carries step D,
deadline a week later: `GET /scheduler/status` (an owner session) or `telemetry.db`'s `job_runs`
by a `railway ssh` read, beside the run's log lines. **Passes** when each 16:30 review's
`pipeline_status` is `completed` where its `[portfolio_pipeline] complete` line says 0 not
advised and no failed step, and `partial`, with `pipeline_shortfall` naming them, where it says
otherwise; and any manual review run in the week has one row per session with `scheduled_for`
null and a `manual:` note. **Fails** when a run reads `ok` beside a logged "advisor failed" or
"autopilot failed", or a logged manual run has no row.
