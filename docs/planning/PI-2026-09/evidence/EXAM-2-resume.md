# EXAM-2 resume (2 Jan 2027, autopilot 0102-1054-p5: in progress, waiting on the dry run)

Done: all three Opus checks' findings; judges' test 68 of 68; 187 exam tests; frozen; trial runs ([receipt](EXAM-2.md)).
Code: `/home/coder/project/exam`, `master` = `613579b`, nothing uncommitted (`sittings/` is untracked run output: leave it).
No check of the code is owed.

The full dry run started 2 Jan 10:55 IST, detached (tmux `-L exam`, session `dry`): 715 questions with empty answers,
then with right ones, 3 to 4 hours (longer while a suite holds the box). Log `sittings/dry.log`; end
`sittings/dry.done`. Do not start a second one.

## Next (when `dry.done` is there, or at 17:00 on 2 Jan)

1. Remove `waits_for_run` from STATE's row.
2. No `dry.done`: is tmux `dry` alive? If not, read `dry.log` and run the same command again (a run started again goes
   on with the tries that have no mark).
3. `sittings/dry-empty/dry.json` and `sittings/dry-right/dry.json` must list nothing in `not_as_known` with
   `unmarked` 0 (the file is written even when a pass failed: read both). Then accept (receipt: "accepted without a
   fresh-session review"), delete this file. A mark under 1 in finding gaps: read it before changing anything.
