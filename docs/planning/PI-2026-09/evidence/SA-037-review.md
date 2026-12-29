# SA-037 — fresh-session review

Story: [SA-037](../stories/SA-037.md) · implementation receipt: [SA-037](SA-037-implementation.md) · lane: decision path (the catch-up can start the 16:30
review, which buys and sells). **Fresh session:** autopilot `1223-2007-p18`, Opus 5.6, 23 Dec 2026; it built none of the story (built by `1223-1816-p11b` to
`1223-1906-p16`). A first fresh session (`1223-2001-p17`) was cut off before a verdict; its notes were used as leads only (they are in git, `5e176fb8`).
**Verdict: accepted.** Merged to `main` as `37b004ed`.

## What was reviewed

- `story/SA-037` at `c83d039e`, on `83020823`. `git diff 83020823 c83d039e | sha256sum` = `b6d076472182a50e…`, tree `5ed3ed076260`: both as the receipt says.
  This review changed no product code or test. Outside `docs/planning` the merge is identical to the branch.
- Read: all product code and tests of the diff, the documents and the curated map (the generated map files and pages only through their guards); and around them
  the job wrapper, the scheduler's 28 registrations, the self-heal, the brief and weekly review runs, the user list, the run record and the atomic write.

## The contract checked

One due time does its work at most once, whoever starts it and whatever is killed. A critical job that never started runs once inside its grace and on its own
day, else the owner is told. What cannot be known ends in "not run". A cut run is never repeated.

## Independent checks

1. **Random histories against the real `BackgroundOwner`, `gap`, `job_started`, `catch_up.prepare`, `latest_fire_time` and record file.** The clock, the lock,
   APScheduler's loop and its pool were modelled; the due times were worked out by plain arithmetic, not by the trigger. Three hours each, a due time every 10 minutes
   for each of four jobs; kills, stops, a dead scheduler, whole-app crashes, a full disk and runs by hand, mostly within seconds of a due time.

   | Copy | Histories | A due time that worked twice |
   |---|---|---|
   | as built | 2,000, and 500 more with the random order pinned | **0** |
   | as built, the disk failing at most due times | 120 | **0** |
   | the wrapper no longer refuses a started time | 100 | 8 |
   | neither the wrapper nor the decision looks at the starts | 100 | 185 |
   | a start that cannot be written leaves the old record | 120, disk failing | 3 |
   | as built, and the old record cannot be removed either | 120, disk failing | 3: the receipt's known limit 1 |

   No job was caught up after a run by hand. With the gap known, two critical due times in the 2,500 passed without a run or a word. The one traced: the app went away twice, so one gap held two due
   times of the job, and only the last is looked at. That comes from the model's ten minutes between due times; the critical jobs' are a day or more apart. A run that waits in a full pool
   when the app goes away can be lost too (known limit 5).
   Two more broken copies (an unreadable record taken as known; starts allowed while stopping) gave no double run in this model; the story's own tests catch both.
2. **The real application** (the story's process test uses a small stand-in): `server.app` under `uvicorn --workers 2`, network blocked, clean environment, all 28 jobs
   registered; only the job bodies, the self-heal and the mail wrote lines instead.

   | What was done | What happened |
   |---|---|
   | stopped 3 s before the review was due, started again after it | the review ran once, 8 s late; before the self-heal began |
   | stopped in the middle of that review | the record named the run and its start |
   | started again | not run again; one notice, `job_cut_rl_daily_review`, with its time |

3. **Do the story's tests notice a broken line?** Eleven lines changed one at a time, at import: the refusal of a started time, the refusal while stopping, the minute's
   margin, the removal of the old record, the "whole record" rule, `started >= due`, the day rule, the grace's last minute, the doubt about a run by hand, the missed time
   given to the scheduler, the self-heal's wait. **Each made a test fail.**

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low | `catch_up.py::_by_hand` | `active_user_ids()` answers "no users" when `atlas.db` cannot be read, so a brief sent by hand is not seen and a second one goes out. Reproduced here with a locked database: `run=True`, no reason. It needs the scheduler down while the web app answers, a brief sent by hand then, and a failed read at the moment the next scheduler starts. No trade. The card's rule, that a run by the **old container** is never repeated, holds without this check | **B-341** (a) |
| 2 | low | `catch_up.py::_judge` | A weekday job missed past its grace on an NSE holiday is told as critical | B-341 (b) |
| 3 | low, read in the code | `background_owner.py::_inherit` | A cut run is not told when the next owner dies before its first look (5 s). It is not repeated either | B-341 (c) |
| 4 | low | status runbook, "When to push" | No line for a weekday from 09:30 to 16:00 | corrected with this review |

No critical, high or medium finding. **Why finding 1 does not hold the story:** the acceptance criterion is about a job the old container ran, and that is held by two barriers that
do not use the user list. Finding 1 is the third, extra one, and only for a send by hand.

Weighed and left: a start noted before its due time after a clock step backwards (needs a step within the same second; the main book also has `last_autopilot_run`); an
old pool's queued run that starts after the owner was told "not run" (needs a full pool, a dead scheduler and a run by hand).

## Commands and results

- On `c83d039e`: the story's five test files and five it touches: 298 passed (68 s), the two process files included.
- Guards on `c83d039e`: broad-except, deletions, watches, resume, handoff size, KT documents, map: all exit 0.
- **The full suite was not run again by this review.** The builder's run on `c83d039e` passed (11,361; browser 62), and `proof` was 0 not proven; since then only planning
  records and the document lines above changed. The runner runs the suite on the exact commit before the push.
- Not exercised: Railway itself, its watch paths included.

## Acceptance

| Criterion | Verdict |
|---|---|
| A docs-only commit does not deploy | the list is ready and held to the Dockerfile; **open until production shows it** (`SA-037-W1`) |
| A critical job inside its grace with no outcome runs once; outside it is reported | met |
| No double run when the old container ran the job; no duplicate brief | met; finding 1 for a brief sent by hand |
| Deploy-window guidance | met (status runbook) |

## Production verification: `SA-037-W1`

After the deploy that carries `37b004ed`, in this order; deadline 31 Dec.

1. Read-only: `data/ops/background_owner.json` holds `started` and `well_until`. After a day of jobs, no job has one `scheduled_for` twice in `job_runs`, and every `[catch_up]` line in the log is
   explained. The first start after the deploy catches nothing up: the record before it has no such fields.
2. Only then: set the watch paths of the [status runbook](../../../modules/M12-status-runbook.md) in Railway's service settings.
3. The first push that holds code and ends with records **did** deploy its last commit; if not, empty the list at once and redeploy. Then one push of documents alone makes no deployment.

## Production read, 25 Dec 11:00 IST (autopilot 1225-1058-p17)

`SA-037-W1`: step 1 passed (no job's due time ran twice since 24 Dec; the owner record holds started and well_until; no [catch_up] line). Step 2 done about 11:00 IST: the runbook's 11 watch paths are set on the service (empty before; no deploy came of it). Left, step 3: after the next code push, `railway deployment list` must show a deployment of its last commit, else set watchPatterns to [] and redeploy; then one documents-only push must make none. Before: `checkSuites` true, no watch paths; the change was made with the Railway connector's update-service, `staged` false.

**29 Dec 2026, passed.** The push that holds code deployed its last commit (26 Dec, `1a59b52a`), and the documents push of `32636aaf`
(29 Dec 04:48 IST) ended SKIPPED with `0eb29083` still live. The row and its registry entry are closed (autopilot 1229-1304-p2).
