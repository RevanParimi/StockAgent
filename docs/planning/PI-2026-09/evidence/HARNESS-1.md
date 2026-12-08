# HARNESS-1: finished grants retired, and prose rules turned into checks

Autopilot `1208-0922-p2`, code-server, 8 Dec 2026 from 09:22 IST. **Lane: light** (the suite's
guard, the phase brief, the autopilot's runner and the owner's instruction file; no buy, sell,
size, grade, ledger or access change). **Opus 5.5 at `xhigh`** (the runner's pick).
**Accepted without a fresh-session review.** Base `5173ff9`. Card:
[stories/HARNESS-1.md](../stories/HARNESS-1.md). Taken at 09:22 IST because FIX-042's replay
window (a weekday from 10:00) had not opened; `next_phase` says to take the next ready card then.

## Part B: prose rules turned into checks

| Check | Where | What it does |
|---|---|---|
| **One guarded run at a time** (the owner's first) | `scripts/ci/guarded_suite.py` | Every run holds an `flock` on `~/.cache/stockagent-guarded-suite.lock` (the box's, so a review worktree shares it) for its whole length. A second start exits at once with **exit 6** and one line: "not started: a full suite is already running since HH:MM IST, pid N (repo). One at a time; start again when it has ended." It never waits. The descriptor is not inherited, so pytest and its tests never hold it and the kernel frees it when the guard ends, however it ends. The refusal writes no log line (the log belongs to the holder). `--lock` gives tests their own file. The runner's pre-push suite (`prepush-suite.sh`) already ran through the guard, so it is covered. |
| **The push window** | `scripts/ci/push_window.py` (new); the phase brief's git part | 00:10-06:20 IST, never the 1st, Monday not 03:00-04:00. Prints open until when, or closed, why and when it next opens; exit 0 open, 1 closed, 2 a bad `--at`. The clock is read in UTC and turned into IST (the 2 Dec slip: `date` printing UTC under an IST label). Standard library only, so it runs as `python3 -I -c` from its text alone. The phase brief prints its line, so a session reads the window without a call. |

**Why one more and not two.** The card's other example, refusing a bare full `pytest`, needs a
size threshold to tell a full run from a large targeted one and a marker for "this box"; it could
stop a legitimate run, and no incident of a bare full suite is on record. The push window has one
(2 Dec). Left as an idea, not a BACKLOG entry: nothing has gone wrong.

**The runner keeps its own coded window** (`in_window` in `autopilot.sh`), unchanged. It is
already a check, and its tests drive it through a stubbed `date`; making it run a file of the
checked-out branch would tie a push to whichever branch is out. `push_window.py` follows the same
rule for sessions and the brief. The one runner change, drafted, not yet applied: `maybe_push`
reads exit 6 as "another full suite was running; not pushed, next time", with no "the full suite
failed" note to the owner (`analysis_data/harness1/autopilot.sh.diff`).

## Part A: the finished grants

Not yet applied (handed over at the context budget, TOKEN-2). The checked list and the script
that moves the lines word for word are in `analysis_data/harness1/` (ignored by git; its README
has the steps). Nothing outside the repository has been changed yet.

## Part C: the measure

Before: median context at call 2 **52.5K** over the last 10 `continue` phases (7-8 Dec; seven of
them at 52.3-52.6K). The planned cut of CLAUDE.md is 4,175 bytes. After: not yet measured.

## Checks (Part B)

- **Story tests:** `tests/unit/ops/test_push_window_harness1.py` (new: each edge, 00:09, 00:10,
  06:19, 06:20, the 1st, Monday 02:59/03:00/03:30/03:59/04:00, Sunday; the clock in IST from UTC; a
  week counted minute by minute, 7 x 370 - 60; the line; the run as `python3 -I -c`); three new lock
  tests in `test_guarded_suite_ops002.py` (a second run refused at once, exit 6, naming the first's
  pid, none of its tests run, the first left running, the lock free after it; a SIGKILLed holder
  frees it; the full-suite wording and a holder that wrote nothing); the brief names the window.
  At most 4 processes at once. 50 passed.
- **They test the behaviour:** with the guard's `flock` call taken out, the refusal tests fail
  (`assert 0 == 6`; the second run passed); on the old guard they fail too.
- **Live:** with the full suite running, a second `guarded_suite.py --only main` printed the line
  and exited 6 in 55 ms.
- **Full suite through the guard** on the Part B diff: PASS (main 9,532 passed, 5 skipped, 1 xfailed,
  445 s, peak anon 1,325 MB; browser 62 passed, 1,039 s, peak anon 1,895 MB). The handoff line and
  this receipt changed while it ran (records only; the doc guards ran after).
- **Guards:** broad-except OK, watches OK, KT docs OK, architecture map regenerated and matching,
  HANDOFF 7,219 of 8,192 bytes.
- **Opus check of Sonnet's code:** not owed (built on Opus).
