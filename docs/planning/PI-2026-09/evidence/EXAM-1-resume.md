# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- All keys written. Second reading recorded for 14 of 149 texts; every one so far had left out something.
  Bank: 534 questions, **122 ready**, 400 second reading, 12 proofs to rerun.
- 30 Dec (1230-2139-p10): FIX-016, SA-011 and SA-049 read, Opus-checked (all three first failed: 5, 10 and 11
  must-fixes), fixed, recorded as read (`exam` 7bb1c94). No check is owed.

## Next

1. **Decide the cheaper way first.** A large change cost this phase about 60-70K Sonnet tokens to read and about
   200K Opus tokens to check, and the check found 11 gaps the reading left. At 3 a phase the 135 left take some 45
   phases. Try one Opus `checker` as the second reader itself (it reads and proposes the wording, Sonnet applies),
   several small changes in one call; compare tokens per change and gaps found with the numbers above.
2. More readings: FLOOR-1, FIX-029, PR-002, 004, 006, 007, 009, 011, then the rest.
3. `mine/verify.py` keeps only 400 `must_pass` tests (FIX-029, 079, PR-007, PORT-UI-3 cut): lift and rerun.
   Review and test-writing questions need their own reading (patch, `keys/review.json`).
4. More real review faults; diagnosis 52 and test writing 20 of 179: new source or lower target.
5. Proof runs (12), 100 and 0 on all eight papers, fingerprints. Never beside a suite.

## How to read a key

`mine/second.py ID` shows key, unsaid names, diff (`CUT=n FROM=n` for more). Read the hidden test file's added lines
whole. Check asserted lines: exact sentences (also f-strings), patched seams, optional parameters, config, record
keys, rounding, NaN/blank/failed-read cases, private helpers the tests call. Then `mine/asks.py --read ID`,
`mine/build.py`, commit.
