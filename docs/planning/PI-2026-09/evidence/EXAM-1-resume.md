# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- **Bank: 555 questions, 527 ready** (exam `eeaab4c`, 31 Dec; 425 of 534 before).
- Old-code proofs corrected, 53 run again: a test file that could not be imported, and a new `conftest.py` naming what
  the old code lacks, each made tests that already held look like the change's own. 5,832 left `must_pass`; the 400-test
  cap is gone. Checked by an Opus `checker`, its findings fixed.
- All 89 review and test-writing questions read a second time (`mine/READER_OWN.md`, `packet_own.py`): 81 fine, 7 reworded,
  1 planted fault that changed nothing replaced.
- With honest counts 27 new questions appeared. FIX-075, SA-037, SA-029, SA-036 are pinned to the commit their texts were
  written for (`build.py` `PINNED`); their bigger commits are unused and could give harder questions.

## Next

1. New questions without a key: diagnosis `cause` for FIX-084, 079, 045, 034, 031, 029, 023; gap hunt keys for FIX-045,
   034, 031, 029, 023. Then the Opus second reading (`mine/READER.md`).
2. FIX-033 (4 questions): its start holds most of the fix. Move its parent to `2cf3eee4` with both commits' tests, rewrite and
   prove it; or drop its diagnosis and planning questions.
3. 12 proofs to run again: 10 gap hunt (`mine/hunt_proof.py`, now on corrected lists) and 2 review (PR-005 M1, FIX-094 F1).
4. More real review faults; diagnosis 63 and test writing 20 of 179: new source or lower target.
5. Proof runs (12), 100 and 0 on all eight papers, fingerprints. Never beside a suite. A reader doubts LOG-1's two-thread order
   test and PR-003's strict xfail. `escape_proof.py` still lays a new conftest over old code (can miss a proof, not invent one).
6. PR-007, PR-011, SA-041, PR-018, PR-044 and others: `facts` close to a specification.
