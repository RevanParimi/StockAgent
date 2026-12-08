# HARNESS-1: finished grants retired, and prose rules turned into checks

Autopilot `1208-0922-p2`, code-server, 8 Dec 2026 from 09:22 IST. **Lane: light** (the suite's
guard, the phase brief, the autopilot's runner and the owner's instruction file; no buy, sell,
size, grade, ledger or access change). **Opus 5.5 at `xhigh`** (the runner's pick).
Finished by autopilot `1208-1001-p3` (**Sonnet 5.5 at `high`**) from 10:01 IST: Part A, the
runner, Part C, a self-review of the whole story diff, the suite and the guards.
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
rule for sessions and the brief. The one runner change is below ("The runner's change").

## Part A: the finished grants

Applied by autopilot `1208-1001-p3`. `CLAUDE.md` **19,954 -> 16,498 bytes**: 42 lines in 8 parts
moved word for word to `/home/coder/project/autopilot/CLAUDE-archive.md` (both outside git), each
under a line saying what shows it finished. A pointer sits in section 9, and sections 3 and 8 gained
a pointer to the new checks (nothing of a rule taken out). The Opus check confirmed that every
removed line is in the archive, those two amended in place, and that no live condition left without
standing elsewhere.

| Grant | Finished? | Evidence | Now |
|---|---|---|---|
| Standing authorization, read-only reads (28 Nov) | standing rule | - | stays |
| 28 Nov "go ahead on PR-032, PR-033" | partly | PR-033 done; PR-032-C1 passed 28 Nov (`1128-1229-p4`); PR-032-B1 not run | PR-033 and C1 bullets archived; header and B1 stay |
| 1 Dec "queue the three runs" | yes | both backfills ran 2 Dec (`1202-0736-p1`); PR-037's catch-up run 2 Dec 09:47-11:40 (`1202-0945-p4`) | archived |
| 1 Dec "run the attribution and approve the benchmark floor" | yes | ATTR-1, FLOOR-1, FLOOR-2 done; switching FLOOR-2 on still needs the owner's word (HANDOFF "Now"; AGENTS.md) | archived |
| 1 Dec "act on ATTR-1" | yes | YARD-1, SHADOW-1 done, rows added; switching needs the owner's word (HANDOFF "Now") | archived |
| 3 Dec TOKEN-1 | yes | TOKEN-1 done ([receipt](TOKEN-1.md)) | archived |
| 5 Dec "go ahead on the order" | partly | P0 (FIX-050 done, ATLAS-7 done, FIX-042's word given 8 Dec), P0b (TOKEN-2 done), P2 (SA-036, SA-042 done; channel decided 8 Dec) finished; P1 (FIX-042), P3, the rest and paper step 1 open | P0, P0b, P2 lines archived; header, P1, P3 and the rest stay |
| 5 Dec "write them in stories" (TOKEN-3, TOKEN-4; 6 Dec addition) | in doubt | TOKEN-3 done; TOKEN-4 is paused, not done, and the two share sentences | stays whole |
| 7 Dec TOKEN-5 | yes | TOKEN-5 done | archived |
| 7 Dec owner's priority for token optimization | standing rule | - | stays |
| 7 Dec TOKEN-6 parked | a standing "not queued" | - | stays (in doubt) |
| 7 Dec cautious in development, aggressive in research | standing rule | - | stays |
| 7 Dec lean A/B paused | partly, not separable | `LEAN_START` off until parity is proven is live; its other two sentences are done | stays whole (in doubt) |
| 8 Dec words | mostly open | FIX-042 replay, FIX-055 to FIX-058, PR-012 bench, HARNESS-2, email read are open | stays whole |
| 28 Nov order of the next phases | partly | 0: FIX-035 fixed the red CI, CI green 29 Nov, AGENTS.md has the CI rule; 1: PR-033 done; 3: C1 passed; 4: B-62 closed 28 Nov; 2: `PR-038-R1` still pending; 5: the bench waits for `PR-043-W2` | items 0, 1, 3, 4 archived; header, 2 and 5 stay |

## Part C: the measure

- **Before, live phases:** median context at call 2 **52.5K** over the last 10 `continue` phases
  (7-8 Dec; seven at 52.3-52.6K).
- **The cut, measured** (`claude -p`, Sonnet, the same one-word prompt with no MCP servers, each
  file passed with `--append-system-prompt`): **27,594 -> 26,114 tokens, 1,480 fewer** on every
  call of every session (about 2.8% of a phase's start). A first pair that relied on a scratch
  folder's own `CLAUDE.md` measured nothing (a control showed the file was not loaded there) and
  is not used. No phase has started on the new file yet, so there is no live "after" figure; the
  next phase's call 2 should read about 51.0K.
- **After, live** (autopilot `1208-1103-p4`, the first phase on the new file, read with
  `autopilot/token_report.py`'s session reader): **call 1 47.5K**, against 48.9K-49.1K in the four
  8 Dec phases before the cut, about 1.5K lower, as measured above. **Call 2 64.0K**, not the
  51.0K expected. Account b's `continue` phases: on 7 Dec nine read 52.3K-52.6K at call 2 and
  three 65.8K-71.3K (two early ones 38.9K-39.3K); all four 8 Dec phases before this one read
  65.2K-70.2K. Inferred, not measured: about 13K comes from whether the claude.ai connectors'
  tools (artifacts, docs, Railway) are announced before call 2, which varies by phase. The cut
  holds; call 1 is the clean comparison.
- **Parity (the owner's rule):** the cut removes only finished grants; standing rules and live
  grants are unchanged, and a doubtful one stayed.

## The runner's change (outside git)

`prepush-suite.sh`'s exit 6 is no longer read as a failed suite: `maybe_push` logs "another guarded
run held the box", sends no note and hands 6 back, and `push_wait` (the wait at a run's end) sleeps
and tries again instead of ending. **It takes effect when the runner next starts**: the one running
now keeps its old copy, so until then a refused suite would still be noted as failed (nothing would
be pushed wrongly). Originals: `autopilot/backups/harness1-20261208/`.

## Opus check of the code applied by Sonnet

`1208-1001-p3` ran on Sonnet 5.5, so a fresh Opus subagent at `xhigh` checked the repository diff,
the drafted runner files and the `CLAUDE.md` change, then the fixes. No bug in the repository code.

| Finding | Done |
|---|---|
| Install by a temp file in the same folder, mode 755, then `mv` (the scratch folder is another filesystem) | done so |
| The TOKEN-3/TOKEN-4 grant is not finished | kept whole |
| A refused suite at a run's end ended the wait and dropped the push | fixed, with its test |
| The log said "full suite" when any guarded run may hold the lock | reworded |
| The archive cited HANDOFF, which is rewritten | cites the story cards |
| The running runner keeps the old code | recorded above |
| The lock also covers targeted guarded runs (wider than "a second full suite") | kept: section 8 says nothing heavy while a suite runs |
| The window is coded twice (`push_window.py`, the runner's `in_window`) | not tied by a test; they agree today, and the docstring now says to change both |

Second pass: no problem; one cosmetic point left (a refused first try at a run's end also logs
"waits for a job-free window" while it is open).

## Checks (Part B, autopilot `1208-0922-p2`)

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

## Checks (the finishing session, `1208-1001-p3`)

- **Self-review of the whole story diff:** one wrong claim, corrected: `push_window.py`'s
  docstring and a test's name said the autopilot runs the file; it does not.
- **Autopilot tests** on the installed files: 240 passed. The new runner test fails when the
  refused suite is handed back as 0.
- **Full suite through the guard** on the final tree: PASS (main 9,532 passed, 5 skipped, 1 xfailed, 429 s, peak anon
  1,399 MB; browser 62 passed, 1,079 s, peak anon 1,892 MB). Only this result was written after it.
- **Guards:** broad-except, deletions, watches OK; HANDOFF 7,186 of 8,192 bytes; the architecture map
  regenerated (its own test is in the suite).
