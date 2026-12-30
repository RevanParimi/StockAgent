# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- Second reading of the texts (batched Opus `checker`s with `mine/READER.md`): **142 of 149** recorded, all it covers but FIX-033.
  30-31 Dec read 77 (`exam` 3295713 to 02f6558; about 71K tokens a text). No check is owed.
- Bank: 534 questions, **425 ready**, 97 second reading, 12 proofs to rerun.
- Six tests that need a story ID are not asked (`NOT_ASKED`). The marking copy's needs: `docs/BLUEPRINT.md`, under EXAM-2.

## Next

0. **Proofs may overstate** (Opus check, 31 Dec): `mine/verify.py` lets one missing module stop the whole old-code run, so
   tests that pass on old code can sit in `must_pass`. 30 changes show it (several test files, `p2p` 0). Add
   `--continue-on-collection-errors` there (and in EXAM-2's marker), drop FIX-045's `test_fix045_replay.py` from `tests`, rerun.
1. 89 review and test-writing questions need their own reading (patch, `keys/review.json`); `asks.py` records none yet
   (`READ_PAPERS`): build that first.
2. FIX-033 (4 questions): its start holds most of the fix. Move its parent to `2cf3eee4` with both commits' tests, rewrite and
   prove it; or drop its diagnosis and planning questions.
3. `mine/verify.py` keeps 400 `must_pass` tests (FIX-029, FIX-079, PORT-UI-3, PR-007 held): lift and rerun.
4. PR-036's `blocking`/`also` miss two extra limits; PR-012 and FIX-084 lack `blocking` or `cause`.
5. More real review faults; diagnosis 52 and test writing 20 of 179: new source or lower target.
6. Proof runs (12), 100 and 0 on all eight papers, fingerprints. Never beside a suite. A reader doubts LOG-1's two-thread order
   test and PR-003's strict xfail.
7. PR-007, PR-011, SA-041, PR-018, PR-044 and others: `facts` close to a specification.
