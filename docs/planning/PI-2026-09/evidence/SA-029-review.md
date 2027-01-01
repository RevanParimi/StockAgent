# SA-029 — fresh-session review

Story: [SA-029](../stories/SA-029.md) · implementation receipt: [SA-029](SA-029-implementation.md) · lane: decision path (which process runs the jobs that
buy and sell). **Fresh session:** autopilot `1223-1801-p10`, Opus 5.6, 23 Dec 2026; it built none of the story (built by `1223-1617-p4` to
`1223-1708-p9`). **Verdict: accepted.** Merged to `main` as `82d04d7c`.

## What was reviewed

- `story/SA-029` at `3b010ad7`, on `dc081e12`. `git diff dc081e12 3b010ad7 | sha256sum` = `d880bc406b94f55e…`, tree `d01a49f07c50`: both as the receipt
  says. This review changed no product code or test. Outside `docs/planning` the merge is identical to the branch.
- Read: the product code, tests, documents and curated map of the diff (the generated map files and pages only through their guards); and around
  them uvicorn's worker supervision and signal handling, APScheduler's background thread, the self-heal, the calendar reload, the atomic write,
  every process-level cache in `core`, `services` and `src/backend`, and every file lock.

## The contract checked

At any moment at most one worker runs the scheduled jobs; when it dies the other runs them within a bound; no due time runs twice; a stop is not a
death; `/ready` tells a worker that can serve from one that cannot. More than one container stays unsupported, in words.

## Independent checks

1. **The real application, which no test of the story ran under real workers** (they use a small stand-in, or the app inside one process). Here: `server.app`
   with `uvicorn --workers 2` in a scratch copy, network blocked, clean environment, the real scheduler and job wrapper; only the job list, the
   self-heal and the mail were replaced by code that writes lines. A tick job every second, and a 6 s "review".

   | What was done | What happened |
   |---|---|
   | SIGKILL to the owner during the review | the other worker owned after 4.2 s, jobs ran after 5.0 s; 63 of 63 `/health` calls meanwhile answered 200 |
   | SIGKILL to that one too | uvicorn's fresh replacement owned after 3.1 s; self-heal left out; message "death number 2", its own kind |
   | both | the message names the cut review and its start; no due time twice in `job_runs` or in the tick file; one scheduler per owner, 28 jobs each |
   | SIGTERM to the parent during the review | app gone after 0.8 s; `stopped_at` written; "Clean shutdown complete" from both workers |
   | started again, same deployment | no message, no loss; one WARNING naming the cut review |

2. **An old standby becomes the owner** (new with this story: before, a freshly started process always did). Of the caches the jobs use, all but one are
   keyed by day, week or hour, or read again when the file changes; the holidays are reloaded by the story. The exception is finding 2.
3. **A lock left behind by the dead owner:** none. Every file lock is a kernel lock (`filelock`, `flock`), freed with the process.
4. **A second scheduler in one process:** no route builds or starts one, so the takeover, which now runs beside requests, has no rival.
5. **A job due during the rebuild** is not run twice: the job store is in memory, and a new scheduler counts from its own start.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low | `docs/modules/M1-platform.md` (two places) | It says Python waits for a running job on a normal stop. Measured above: the job was cut 0.4 s after the signal, since uvicorn ends its process by the same signal once connections are closed. Until now no stop signal reached the app, so this starts with this story. The job is lost either way; a deploy keeps to its job-free window | corrected with this review; SA-037's card and the runbook say that a draining time does not save a running job |
| 2 | low, inferred | `symbol_resolver.py`, `_load_cache` | The learned symbols and company names are read from disk once per process. A standby that takes over uses its older copy, and its first write drops what the dead owner had learned. Stocks in the registry are not affected; the rest are looked up again. Both workers write these files today, so it is not new | **B-339** |
| 3 | low, inferred | `server.py::_start_background_work` | If the self-heal's thread cannot start (the box is at its thread cap), the two sweeps and the outbox sender are skipped too; the scheduler is started again at the next look. Before the story the app would not have started | in B-339 |

No critical, high or medium finding.

Noted, not a finding of this story: KT section 12 still says "Open" for SA-036, SA-040, SA-041 and SA-042, which are done (SA-031's check).

## Commands and results

- Focused, on `3b010ad7`: the story's five files, the status, fetcher, FIX-008, job-run, hermetic and FIX-066 files: 484 passed (115 s). Broad-except and
  deletions guards OK, KT documents without an error.
- On `main` after the merge, with this review's records: the map's guard and generator tests, the watch, record and owner tests, 523 passed; the map matches the code.
- **The full suite was not run again by this review.** The builder's run on `3b010ad7` passed (11,278; browser 62); since then only planning records
  and the document lines above changed. The runner runs the suite on the exact commit before the push.
- Not exercised: Railway itself (its stop signal, its draining time, a crash of the container).

## Acceptance checklist

Readiness tells booting and unusable storage from a working process: yes; while a worker boots nothing answers, which the KT says. Loss of the owner is
detected and recovered within a bound: yes, 5 s and a second, on real processes. Replicas unsupported, in words: yes (KT, runbook). Volume, stale beat,
start-up race, shutdown, health behaviour tested: yes. Railway's health check is prepared and **not** switched on.

B-138's trigger is met: a takeover's self-heal can review yesterday's session as any start does (read in the code by the builder and here: it stops before today).

## Production verification

- **`SA-029-W1`**, read only, after the first deploy that carries `82d04d7c`, and again after the next one. **Pass:** PID 1 is uvicorn; `/ready` says 200
  `ready`, `running`; the record's beat is under 2 minutes old and `losses` is empty. After the next deploy: the old container left `stopped_at`
  and logged "Clean shutdown complete". If only the last part fails, Railway leaves no time to stop: SA-037 sets a draining time.
- **`SA-029-W2`**, before Railway's health check may be switched on: `/ready` every 10 s from 16:25 to 17:15 IST on a trading day. **Pass:** every answer is 200
  and under 2 s.

## Production read, 25 Dec 11:00 IST (autopilot 1225-1058-p17; read-only, CLAUDE.md section 9)

`SA-029-W1` **passed**. PID 1 is uvicorn; `/ready` 200 `ready`, `running` in 0.17 s; the owner record's beat was 2 s old, `losses` empty. The two containers replaced on 25 Dec (02:18:58 and 10:40:36 IST) each logged 'Clean shutdown complete', so no draining time is needed.

## Production read, 1 Jan 2027 (`SA-029-W2`)

Passed, 1 Jan 2027 16:25 to 17:15 IST (timer; read by autopilot 0101-2337-p1): 301 GET /ready, every one 200, median 0.07 s, slowest 0.50 s. The health check settings of the M12 runbook may now be set (B-433); they are not set yet.
