# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- All keys written. Second reading done and recorded: 11 changes (1230-2055-p7, 2124-p8; all had left something
  out). Bank: 534 questions, 119 ready, 403 second reading, 12 proofs to rerun.
- 30 Dec (1230-2135-p9): FIX-016's and SA-011's texts completed, leak check clean, committed in `exam`.
  **Opus check owed; not recorded as read.**

## Next

1. Opus `checker` on `exam`'s last commit (FIX-016, SA-011: every hidden-test requirement the old code does not
   make certain is stated; nothing gives away more than needed). Fix, then `python3 mine/asks.py --read FIX-016
   SA-011`, `python3 mine/build.py`, commit.
2. More readings: FLOOR-1, FIX-029, SA-049, PR-002, 004, 006, 007, 009, 011. One or two large ones a phase (each
   costs 50-70K tokens). Read the test diff parent..commit (added lines), not whole test files.
3. `mine/verify.py` keeps only 400 `must_pass` tests (FIX-029, 079, PR-007, PORT-UI-3 cut): lift and rerun.
   Review and test-writing questions need their own reading (patch, `keys/review.json`).
4. More real review faults; diagnosis 52 and test writing 20 of 179: new source or lower target.
5. Proof runs (12), 100 and 0 on all eight papers, fingerprints. Never beside a suite.

## How to read a key

`mine/second.py ID` shows key, unsaid names, diff. Check asserted lines: exact sentences (also f-strings), patched
seams, optional parameters, config, NaN/blank/failed-read cases, private helpers the tests call.
