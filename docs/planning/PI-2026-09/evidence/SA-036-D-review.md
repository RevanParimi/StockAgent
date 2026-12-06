# SA-036 step D — fresh-session review receipt

**Story:** [SA-036](../stories/SA-036.md), record durable outcomes for every critical job; **step
D** of the split in STATE (`sequencing_note`): the daily review records `partial` when holdings
fail inside the portfolio pipeline; manual reruns are recorded; the SA-004 review's I1 and I2;
the step A review's L1. Lane: **decision path, in doubt** (it edits the portfolio pipeline and
the 16:30 job's harvest, between the reviews and the trading tail). Implementation receipt:
[SA-036-D-implementation.md](SA-036-D-implementation.md).

**Verdict: ACCEPTED** for revision `4e3ca2c`, merged into `main` as `fdd0171`. No critical, high
or medium finding; one low (L1), written to [BACKLOG](../BACKLOG.md) as B-80. SA-036 stays open
for steps C and B.

## Review context

- **Fresh session:** autopilot `1129-0228-p6`, code-server, Opus 5.5 at xhigh, Sun 29 Nov 2026
  from about 02:28 IST, inside the push window. It did not write the code; it read the card's
  split, the implementation receipt and the diff, not the implementing chat.
- **Production:** read only, at the owner's standing word (CLAUDE.md section 9): GitHub's CI
  for `76d2fc1` (`check_github_ci.py`). Nothing else read, and nothing run or sent. No model,
  search or paid call.

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/SA-036` | `4e3ca2c`, two commits on `4a6dbf1` | `4e3ca2c40159…`; `1e232b8`, `4e3ca2c` |
| `git diff 4a6dbf1 4e3ca2c \| sha256sum` | `535eb5b9…a34f` (18 files, +1330 −156) | same |
| `kt_manifest.py verify SA-036-D-manifest.json --rev 4e3ca2c` | review input `6cf6ba4a…`, 0 mismatches | 18 files, mismatches [], `6cf6ba4a…` |
| Drift since | `main` = `76d2fc1` (records only) | the merge `fdd0171` holds each of the 18 files byte-identical to `4e3ca2c` (git blobs compared); it differs from `4e3ca2c` only by `5ed5d4d`'s and `76d2fc1`'s record files |

## The contract checked

1. **The trading tail is untouched (AUD-084):** between the harvest and the portfolio pipeline
   the only new code is the budget handler's `cancel()` branch; the pipeline still runs once.
   Inside the pipeline only counters in existing `except` blocks, a log level and three return
   fields changed: nothing a buy, sell, size or grade reads.
2. A completed pipeline run that left a holding unadvised, or a user's autopilot or value point
   undone, makes the 16:30 record `partial` and names them; an older result shape reads as before.
3. A review run by hand (`POST /scheduler/daily-review`, `/backfill`, the startup self-heal) is
   one `rl_daily_review` run per session, with no `scheduled_for` and a `manual:` note; it merges
   into the view's record of the same session, keeps an older session out of the view, and can
   never break the rerun.
4. A crashed run keeps the earlier detail (L1); I1 (an enabled duplicate is not excluded); I2
   (`timeout` against `not started`).

## Adversarial trace: a backfill across the view's session, to the persisted record

**Input:** Fri's 16:30 run reviews Thu 1 Oct, B raises (2 of 3; the view holds Thu). The owner
then calls `POST /scheduler/backfill` for A and B over Wed 30 Sep and Thu 1 Oct; B now completes.

1. **The route** (`scheduler_api.py:246`) runs `_run_reviews` (unchanged order; a raised review
   now carries `error_type`), then the pipeline once for the last date (Thu), and maps its
   result with `pipeline_status` and `pipeline_shortfall`.
2. **`_review_outcomes`** (`:217`) turns the rows into {date: {ticker: outcome}} with
   `ro.classify`, the 16:30 job's own reading; pairs skipped for cadence or existing feedback are
   left out.
3. **`record_manual_reviews`** (`review_runs.py:139`), oldest first. **Wed:** the view holds
   Thu, so Wed is older: a history row only (`update_view=False`, `:186`), status ok,
   `{"reviews": 2}`. **Thu:** the same session: required = Friday's cohort plus the rerun's
   tickers (A, B, C); `summarize(carry_unattempted=True)` (`review_outcomes.py:212`) keeps C's
   record whole (`this_run` null) and counts A and B again (attempts 2 each); `runs` 2; 3 of 3;
   the pipeline's status goes to Thu only.
4. **`record_job_run`** (`job_outcomes.py:96`): the history row, then the view under the thread
   lock and the file lock (`:146`).
5. **Consumers:** `git grep` finds the view read only by `GET /scheduler/status` and the merge
   itself; nothing reads `pipeline_ok` or `pipeline_status`; a pipeline `partial` sends no alert
   (the reviews' own partial alert reads the cohort only, `scheduler.py:1140`).

Reviewer case P1 asserts each step's persisted value (rows `partial`, `ok`, `ok`; the view's Thu
record 3 of 3 with C kept; the pipeline called once by the backfill). P2: a rerun after a crashed
run merges with the kept detail and drops `detail_from`.

**Other paths read:** the self-heal (`server.py:233`) reviews only dates before today, so it can
never write a session newer than the 16:30 run's; a holding with no close is skipped by the
advisor loop, so it is counted once (`pipeline.py:285`, not again at `:442`); the I2 branch
calls `cancel()` before `done()` (`scheduler.py:1081`), and `cancel()` succeeds only for a
pending future, so a finished review is still harvested and a running one is a `timeout`; the
pipeline's result is logged by the portfolio route and returned to no one (owner-only, background).

## Tests: would they fail for the original defect?

- **The implementer's evidence** (not re-run): 30 of 31 then-existing new tests fail on
  `4a6dbf1`, the behaviour cases for the defect; 17 of 17 mutants caught.
- **Reviewer mutants** (one exact replacement at a time, each occurring once, the file restored;
  the new file and the three SA-004/outcome/route test files): **6 of 6 caught** — the value
  point's failure not counted; an older rerun replacing the view; a carried ticker's attempts
  reset to 1; the manual note's pipeline line dropped; a failed run with its own detail keeping
  the earlier one; a pair skipped for cadence counted. (A seventh aimed at a line that is not in
  that file and was not run.)
- **Expected values** in the new tests are written out by hand from the card's five holdings and
  the Thu/Fri/Mon scenario, not read back from the code; the pipeline cases run the real
  `run_post_review_pipeline` with its outside surfaces stubbed as in `test_portfolio_pipeline.py`;
  no transport sits behind any stub (hermetic, `tests/hermetic.py`).

## Reviewer cases (`analysis_data/sa036/d/review/test_reviewer_probe_sa036_d.py`, ignored; 3 passed on `4e3ca2c`)

| Case | What | `4e3ca2c` |
|---|---|---|
| P1 | A backfill of Wed and Thu while the view holds Thu with B failed | Wed history only; Thu merged 3 of 3, C kept, attempts 2; pipeline once |
| P2 | A rerun of B after a crashed second run of Thu | merges with Friday's kept detail: `ok`, `runs` 2, 3 of 3; `detail_from` gone |
| P3 | A hand review of Mon's own session at 15:45 on the Monday after a holiday Friday, then Mon's 16:30 run of Thu fails B | the view held Mon's session, so Thu counts alone: partial alert 2 of 3 (finding L1) |

P1's first draft expected Friday's row to carry a `scheduled_for`; the test world runs the job
outside its cron time, so it has none there either. The case was corrected to read the note,
not the code.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | Low (reviewer case P3; the baseline by code inspection: its `_review_task` records nothing) | `review_runs.py:186`, `job_runs.py:141`, `scheduler_api.py:370` | The view holds one session's record. A hand review of today's own session (the route allows it once the session closes at 15:30) becomes the view's record; on the day after a weekday holiday the 16:30 run then reviews the earlier session again and cannot merge with it, so a ticker the first run completed and this run fails reads missing, and the partial alert pages for nothing. Before step D the hand run left the view alone. **Trigger:** a hand review of today's session between 15:30 and 16:30 IST on the day after a weekday holiday, and a failure on the second run. Counts and alerts only; no buy, sell, size or grade. | [BACKLOG](../BACKLOG.md) B-80, with the fixture and the trigger that promotes it. |

Observations, none needing a change:

- **O1 (limit disclosed):** the file lock guards the view's write, not a session's
  read-merge-write; a hand rerun and the 16:30 run of one session at the same moment can each
  miss the other's merge (both history rows stay). The KT's limits say so.
- **O2:** a holding with no close makes every 16:30 run read `partial` until it has one (a
  suspended or renamed stock). That is the card's intent (it gets no verdict, so no sale even
  past its stop), and the record names it; no alert is sent.
- **O3:** `SA-036-W1`'s pass rule still holds with step D deployed: manual runs add rows of
  their own, and a pipeline `partial` is a status that agrees with its log.

## Commands and environment

- Detached worktree of `4e3ca2c` (scratchpad), `.stockai` Python 3.13.5, hermetic.
- Focused on `4e3ca2c`: the new file, `test_job_runs_sa036.py`,
  `test_daily_review_outcomes_sa004.py`, `test_autopilot_api.py`, `test_portfolio_pipeline.py`,
  `test_scheduler_portfolio_hook.py`, `test_scheduler_news_telemetry.py`: **239 passed** (6 s).
- Reviewer cases: 3 passed on `4e3ca2c`.
- Guards on `4e3ca2c`: `tools/architecture_map/model/check.py` match;
  `scripts/docs/check_kt_docs.py` errors []; `scripts/ci/check_watches.py` 40 open, each with
  its row; `scripts/ci/check_broad_except.py` OK (134 grandfathered).
- **Full suite** on the records commit: see "Full suite" below.
- **Not exercised:** production; a real APScheduler fire at 16:30; two processes writing the
  view at once (the file-lock test holds the lock from a second thread).

## Full suite

Run on the commit that carries this receipt (the merge `fdd0171` with these records), through
the memory guard (`scripts/ci/guarded_suite.py`), before that commit is pushed: a push needs the
full suite on the exact commit (the owner's rule). Its result, and the push, are in the push
record that follows (STATE history, HANDOFF).

**Result** (filled in by that push record): on `70d991f`, `.stockai` Python 3.13.5, hermetic,
02:38 to 02:58 IST on Sun 29 Nov: **PASS**. Main step 8,415 passed, 5 skipped, 1 xfailed,
0 failed (389 s, peak anon 1,383 MB); browser step 61 passed (780 s, peak anon 1,955 MB); no
process left behind. Anon 1,005 MB at the start, 944 MB between the steps, 941 MB after.
Pushed `76d2fc1..70d991f` at 02:58 IST (the box check exit 0 just before); Railway `acaec13c`
SUCCESS at 02:59; `/health` 200 at 02:59. GitHub CI: GREEN (run 46191780423, read 03:09 IST).

## Documents checked

KT section 9 (job outcomes: a manual run's row, a failed run's kept detail, the file lock, the
limits; daily-review outcomes: `timeout` and `not started`, I1, manual reruns with the example,
the pipeline's shortfall with the card's example, the limits), the data table's two job rows,
section 11's list; `RL_DESIGN.md` section 8 and the self-heal; `CODEBASE.md`; the testing
guide's 01-I (its status line updated with this acceptance); the architecture map (M1.1, M1.2,
M5.1). They describe the reviewed behaviour. No PDF was built (AGENTS.md).

## Acceptance checklist (step D)

- [x] The daily review records `partial` when holdings fail inside the portfolio pipeline: the
  card's example (5 of 5 unadvised read `ok` before), a holding with no close, a user's
  autopilot and value point; an older result shape still `ok`.
- [x] Manual reruns are recorded (both routes and the self-heal), one run per session, merged
  into the session's record; an older session writes history only; a failed record never breaks
  the rerun (P1, P2, the implementer's cases).
- [x] SA-004 review I1 (an enabled duplicate is not excluded) and I2 (`timeout` against
  `not started`; the cancelled review never runs).
- [x] The step A review's L1: a crashed run keeps the earlier detail, with `detail_from`.
- [x] The trading tail runs as before; nothing a buy, sell, size or grade reads changed.
- [x] Living documents describe it.
- [x] Fresh-session review (this receipt).

## Production

**`SA-036-W2`** (added with this acceptance; STATE row and `config/milestones.yaml` entry),
read-only, from Tue 1 Dec 2026, the day after the first weekday 16:30 run after the deploy that
carries `fdd0171` (Mon 30 Nov if the Sun 29 Nov push deploys it), deadline a week later; the read
covers every 16:30 run and every manual review run since the deploy: `GET /scheduler/status` from an owner session, or `telemetry.db`'s `job_runs` by a
`railway ssh` read (the owner's standing word for read-only reads, CLAUDE.md section 9), beside
the run's log lines. **Passes** when each 16:30 review's `pipeline_status` is `completed` where
its `[portfolio_pipeline] complete` line says 0 not advised and no failed step, and `partial`,
with `pipeline_shortfall` naming them, where it says otherwise; and any manual review run since
the deploy has one row per session with `scheduled_for` null and a `manual:` note. **Fails** when a run
reads `ok` beside a logged "advisor failed" or "autopilot failed", or a logged manual run has no
row. `SA-036-W1` stays as it is.

**Read Sun 6 Dec 2026, about 07:45 IST** (autopilot 1206-0732-p2; read-only at the owner's
standing word, CLAUDE.md section 9; probes and counts in [SA-036-B.md](SA-036-B.md)):
**`SA-036-W2` passed.** It covers the week's five weekday 16:30 runs (30 Nov to 4 Dec); no 16:30
run falls on Sat 5 or Sun 6 Dec.
- Each run's `[portfolio_pipeline] complete` line reads 0 not advised, autopilot failed for 0
  users and value point for 0 (2 users; 26, 28, 30, 30 and 30 holdings advised), and no row's
  note names a pipeline shortfall: `completed` each day, as the rule asks.
- One manual run since the deploy: the startup self-heal of 2 Dec 03:35, one row for its one
  session (1 Dec), `scheduled_for` null, note "manual: startup self-heal". The other 12 self-heal
  starts reviewed nothing and wrote no row. No `POST /scheduler/daily-review` run is logged.
- No "advisor failed" or "autopilot failed" line in the week.
