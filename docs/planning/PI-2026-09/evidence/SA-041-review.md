# SA-041: fresh review (unfinished, no verdict)

Card: [SA-041](../stories/SA-041.md). Implementation: [receipt](SA-041-implementation.md), phase 8.

## Session 1, 14 Dec 2026 (autopilot 1214-1521-p3, Opus 5.5 at xhigh): the diff read, no check run, no verdict

A fresh session that built none of the story. It met its context budget after the reading and before the first
check, so **it accepts nothing and refuses nothing**. The status stays `review_required`. These notes are leads for
the next reviewer, who reads the whole diff and runs the checks (AGENTS.md, REVIEW.md).

**Input verified.** `story/SA-041` is `ee2190e2`, merge base `b39dd7cd`. `git diff main...story/SA-041` has SHA-256
`fccecac9aacca07c...` and its file list `b07de0db52ba05e8...`, both as the implementation receipt says.
`git merge-tree` finds no conflict with `main` at `b216b53e`. The branch was not changed.

**Read:** `core/ops/status.py`, `scripts/ops/fetch_status.py`, `require_status_reader`, the route, the witness ping,
the scheduler's hook and `registered_triggers()`, `degradation.open_issues`, the settings and `config.yaml`; both new
test files and SA-035's changed guard; the documents, the runbook, the curated map and the watch row. Beyond the diff:
`job_runs.py`, `witness.py`, the watchdog's engine, runner and report, `provider_budget.py`'s arithmetic,
`IpoSignalStore`'s reads and the scheduler's job table (up to the balance read). **Not read:** the generated
`model.json`, `TREES.md` and the two pages.

**Not run:** any test, guard, probe, deliberate fault or suite. Everything below is code inspection or inference;
nothing was reproduced.

### What the reading found

No defect that would hold the story was found by reading. Leads, none confirmed:

| # | Where | What to check | Expected, from reading |
|---|---|---|---|
| L1 | `status.py`, `_judge_runs` and `_jobs` | Only runs since the **latest** due time are judged. A critical job that failed, whose next due run is then stopped by its gate, reads `skipped`, no colour, though `config.yaml` (`red_hours`) says "AMBER until a good run" | Of the ten, the morning brief is the one seen to gate on the calendar, and its late file should still say AMBER (`_freshness`). Replay: brief fails on a Thursday, Friday is a holiday, read on Friday after 08:50. Then look for a critical job that gates and has no such second line (the daily review's `empty`, the deep dive's switch) |
| L2 | `status.py`, `_jobs` | One row with a `started_at` that is not a time stops the whole section: the jobs after it in `JOB_IDS` are not judged, so a RED could read AMBER | Never GREEN, and the one writer stores `isoformat()`. Low |
| L3 | `core/ops/witness.py` docstring, `config.yaml` above `ops:` | Both still say Healthchecks.io messages the owner on Telegram; the story's documents now say Discord | Older than the story, wording only |

The four points the implementers left to the reviewer, with this session's leaning (the next reviewer decides):

1. *Reads wait while a report is built.* Only admitted callers wait, and at most one report is built per 10 s.
   Acceptable if a build is quick: **measure it**, the first build in a process too (it makes a scheduler).
2. *The command exits 3 when it cannot format a valid report.* Safe: 3 says nothing about production.
3. *`/openapi.json` shows the route.* It does so for every route; nothing of the report is in it.
4. *An alert that comes back right after "resolved" is not listed until its weekly repeat.* `engine.evaluate` reads
   as the receipt says. No effect today (both such checks are standing alerts): a BACKLOG entry, not a blocker.

### Exact next step

In a session that built none of it. The diff and its neighbours fill most of one session's budget, so **run the
checks first and read while they run**:

1. `git checkout story/SA-041` (do not rebase), confirm the digest above. Run the story's two test files, SA-035's
   guard and the neighbours (degradation, after-job, witness, job runs, watchdog job, auth).
2. Own probes: L1's replay; a report read through a real server with a right, a wrong and no token; the build time;
   a few deliberate faults in `status.py` and `require_status_reader`, each of which a test must catch.
3. Read the whole diff, then the guards, and the verdict here (REVIEW.md, "Review receipt").
4. Accepted: merge into `main` with a merge commit (it keeps `f3b5105e`, the declared revision, an ancestor), the full
   suite on that commit, the records; then the rollout (receipt, phase 6) in a push window.
