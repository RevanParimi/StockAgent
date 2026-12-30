# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- All keys written; planted faults carry no mark (autopilot 1230-2017-p5). 30 Dec (1230-2055-p7, Sonnet; Opus check, two
  passes): second reading of FIX-008, 011, 018, 041, 055, 079, 083, EXPIRY-1. **All 8 texts left out something their
  hidden tests require.** 30 Dec (1230-2124-p8, Sonnet; Opus check, one pass): HARNESS-34, PR-028, FIX-023; all 3 left something out (PR-028 could not be passed). Bank: 534 questions, 119 ready, 403 second reading, 12 proofs to rerun.
- `mine/second.py ID` shows the key, unsaid names and the diff; `mine/asks.py --read ID` records a reading (readies bug
  fixing, coding, diagnosis, planning, gap hunt of that version); `mine/build.py` applies it. `tests/test_read.py`.

## How to read a key (what the check caught)

Read the asserted lines of every hidden test and conftest, not the helper's lists alone: exact sentences (also built by
f-strings), patched attributes and seams, optional parameters, config entries, NaN/blank/failed-read cases. State each
sentence only if the old code does not make it certain. A second reader checks what you add before `--read`.
Go through every name and literal `second.py` lists as unsaid before handing over (PR-028's missing sentence was in that list).

## Next

1. More readings (138 files left), about 3 large ones a phase: FLOOR-1, FIX-016, 029, SA-049, SA-011, PR-002, 004,
   006, 007, 009, 011. Nine diagnosis changes also touch config or screens: decide if answers name them.
2. `mine/verify.py` keeps only 400 `must_pass` tests (FIX-029, 079, PR-007, PORT-UI-3 cut; never ready): lift and rerun.
   Review and test-writing questions need their own reading (patch, `keys/review.json`): no record readies them yet.
3. More real review faults; diagnosis 52 and test writing 20 of 179 proven changes: new source or lower target.
4. Proof runs (12), 100 and 0 on all eight papers, fingerprints. Never beside a suite.
