# EXAM-1 resume (light; private `/home/coder/project/exam`, own git, never pushed)

Accepted without a fresh-session review (light).

## State (1 Jan 08:00; exam `35fadb3`, all committed but `mine/out/sit.jsonl`)

- Both Opus reads done, findings fixed, 103 tests pass; detail: [EXAM-1.md](EXAM-1.md).
- All 143 sit again since 07:54, each on its change's clock: tmux `-L exam` session `sit`, rows `mine/out/sit.jsonl`
  (`.done` when over), log `~/work/exam/sit.log`. Yesterday's rows: `~/work/exam/sit-31dec.jsonl`.
  It waits while a suite or a paper review holds the suite lock, so by day it may crawl until evening.

## Next

1. In `exam`: `python3 mine/selfcheck.py` (coding and bug fixing run, 0 failed). Every row right 1, empty 0, no `error`.
2. Compare each question's `held` with yesterday's: a test that disappeared is one the clock broke. FIX-079, 084, 083,
   034, PR-007 hold at least 788, 110, 50, 56, 107.
3. After adding an id to `REAL_CLOCK` or `NOT_HELD`, sit it again by name (the row's digest does not cover them).
4. Commit `mine/out/sit.jsonl`. Decide: diagnosis, planning and gap marks need EXAM-2's two judges; proposal: close
   EXAM-1 on the other five and record that.
5. Fingerprints; the card's "After"; delete this file when done. Optional: 9 more real review faults, keys for 8 older
   changes, `facts` near a specification.
