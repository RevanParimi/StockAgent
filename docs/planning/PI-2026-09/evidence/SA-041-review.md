# SA-041: fresh review, accepted

Card: [SA-041](../stories/SA-041.md). Implementation: [receipt](SA-041-implementation.md), phase 8.

**Verdict: accepted, 14 Dec 2026**, for `story/SA-041` at `ee2190e2` (session 2 below), plus this
review's two test changes (`bb1b8ff9`), merged to `main` as `bbec9617`. No critical, high or medium finding; four low
ones and a wording went to B-277. Not deployed; the rollout and the watch `SA-041-W1` are still to do.

## Session 2, 14 Dec 2026 (autopilot 1214-1525-p4, Opus 5.5 at xhigh): the checks run, the verdict

A fresh session that built none of the story. It used session 1's notes (below) only as leads, read the diff
itself and ran every check itself.

**Input.** `story/SA-041` is `ee2190e2`, merge base `b39dd7cd`. `git diff main...story/SA-041`: SHA-256
`fccecac9aacca07c...`; file list `b07de0db52ba05e8...` (39 files, +3,110 −114), both as the implementation receipt
says. The branch was not changed.

**Read whole:** the product code of the diff, both new test files, SA-035's changed guard, the documents, the
runbooks, the curated map, the watch row. Beyond the diff: `job_runs.py`, the witness's word, the jobs whose runs
the report judges, the balance arithmetic, the watch report's lines. **Not read:** the generated `model.json`,
`TREES.md` and the two pages (the map's guard says they match the code).

### The card's hard questions

| Question | Answer | How it was checked |
|---|---|---|
| Can it say GREEN while a critical job was missed today? | No, for the ten jobs as they are scheduled today. The edges are findings 1 and 3 | The hourly sweep read and run; faults S01 to S06, S18, S19, S22; own replay of every critical job failed, missed and partial |
| Can an anonymous caller learn anything? | Only that the route exists, as `/openapi.json` shows for every route | Real server: 6 methods on 5 spellings of the path, with `AUTH_REQUIRED` on and off. No answer held any of the report; a wrong token, the machine key and no header get the same 28 bytes |
| Can the unset token ever be open? | No | The auth matrix read and run; faults A01 to A06 |
| Is it small and cheap under repeated calls? | Yes | A build takes about 16 ms (26 ms with the scheduler's job times worked out again) on the test stores. With a build slowed to 3 s, 10 callers shared one build; an outsider was refused in 3 ms and `/health` answered in 2 ms meanwhile |

### Findings

| # | Severity | Where | What | Disposition |
|---|---|---|---|---|
| 1 | Low, reproduced (lead L1) | `core/ops/status.py`, `_jobs`, `_judge_runs` | Only runs since the **latest** due time are judged, so a bad run goes quiet when the next due run is stopped by its gate. `config.yaml` (`red_hours`) and TECHNICAL_DESIGN say "AMBER until a good run". Of the ten jobs only the morning brief gates on the calendar. Example: Thursday's brief is built for 1 of 2 users, Friday is a holiday; from Friday 08:50 the report is GREEN until Monday's brief. With no brief file at all the "morning brief" line still says AMBER. The 24 hours after the fault are never hidden, nor is the next 06:30 ping | B-277 |
| 2 | Low, reproduced (lead L2) | the same, `_jobs` | One run whose `started_at` is not a time makes the whole jobs part "could not be read": AMBER, where a missed job would be RED. Never GREEN. The only writer stores `isoformat()` | B-277 |
| 3 | Low, reproduced | the same, `_last_due` | A critical job whose cron is valid but has no time in the last 35 days reads `not_due`, without a colour (`FEEDBACK_CRON="30 16 30 2 *"` is GREEN). A broken cron is AMBER. It needs a wrong setting; today's ten all have due times | B-277 |
| 4 | Low, by reading (implementation receipt, phase 8) | `core/ops/watchdog/engine.py` with `_alerts` | A fault that returns right after its "resolved" notice is not listed until its weekly repeat. Both checks of that kind are standing alerts, which set no colour | B-277 |
| 5 | Wording (lead L3) | `core/ops/witness.py` docstring, `config.yaml` above `ops:` | Both still say Telegram; it is Discord. Older than the story | B-277 |

**The four points left to the reviewer:** (1) reads that wait while a report is built: acceptable, measured above;
(2) exit 3 when a valid report cannot be formatted: right, since 3 says nothing about production; (3) the route in
`/openapi.json`: accepted, it holds nothing of the report; (4) the "resolved" case: finding 4.

### Checks run

- **The story's tests and SA-035's guard:** 232 passed (45 s). **Neighbours** (degradation, after-job, watchdog job,
  witness, job runs, auth, error backlog, API, test boundary, production watches, source health): 631 passed.
- **Deliberate faults**, one at a time in a detached worktree: 44 faults in `status.py`, the gate, the route,
  the job's ping, the command and the IPO rule. 41 were caught at once. One
  changes nothing that can be seen (S21: a read-only open of a missing database refuses it as well). **Two showed gaps in
  the tests, not in the code, now closed (`bb1b8ff9`: one new test, one made stricter, no product code):** a balance last read three days ago
  must show as unknown without its old figure (S23), and an open IPO whose answers never held a total is judged from the
  first of them (D02; untested since SA-034; with that fault the report said GREEN). Both faults are now caught.
- **The real command against the real app** on a local socket, on the test stores: healthy 0, AMBER 1, RED 2; a token
  one letter short, one letter long, in the other case, and the machine key each exit 3 with "HTTP 401"; the token in
  neither output.
- **Guards on `ee2190e2`:** `check_broad_except`, `check_deletions` (44 listed), `check_watches` (61 open),
  `check_handoff_size`, `check_lock`, `check_kt_docs.py`, the architecture map's `check.py`: all pass.
- **Full suite on the merge commit `bbec9617`**, through `scripts/ci/guarded_suite.py`: **PASS**, 14 Dec 15:39 to 16:06 IST: main step 10,387 passed, 5 skipped, 1 xfailed (506 s, peak anon 1,028 MB); browser step 62 passed (1,111 s, peak 1,384 MB); no process left behind.
- **Not exercised:** production (nothing is deployed), a real Healthchecks.io ping, the report on production's own
  stores. `SA-041-W1` covers them.

Reviewer's cases, on this box only: `analysis_data/sa041_review/` (`test_probe_l1.py`, `test_probe_server.py`,
`mutants.py`).

### Acceptance criteria

Auth, read-only, payload, verdict, sanitization, command, witness and documentation: each met, by the tests and checks
above. "HANDOFF says how to run it": with this review's records. The routed input of PR-034 (the watch report) is
served with `?watch_report=true`.

### Still to do

1. Push in a window (next: Tue 15 Dec, 00:10 to 06:20 IST), after the suite on the exact commit.
2. The rollout, in a push window once that deploy is live: a random token of 32 or more characters as `OPS_READ_TOKEN`
   in Railway (a variable change redeploys) and in this box's environment, never in a record; then the check
   `ops_status_green` at Healthchecks.io (cron `30 6 * * *`, Asia/Kolkata, grace 1 h) **before** the first 06:30 after
   it. Steps: [runbook](../../../modules/M12-status-runbook.md), "Switch it on".
3. `SA-041-W1`: due 17 Dec, deadline 31 Dec. Its result goes in a "Production" section here.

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

## Production

**`SA-041-W1` passed.** Read 26 Dec 2026 15:20 IST (autopilot 1226-1514-p8): the 06:30 watchdog logged '[Scheduler] ops status: AMBER' at 06:30:02, and ops_status_green has its first ping, 26 Dec 06:30:03 IST; status up. (a) and (b) passed on 25 Dec 10:55 (evidence/SA-041-implementation.md, 'Rollout').
