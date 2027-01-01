# EXAM-2 resume (2 Jan 2027, autopilot 0102-0142-p6, handed over at the context budget)

Detail and decisions: [receipt](EXAM-2.md). Code: `/home/coder/project/exam`, branch `master` of its own git, base
`262d310`, **all of it uncommitted**: `room/*.py` (6 files, ~1,150 lines), `tests/test_room.py`, `keys/judge_cases.json`,
`items/judge_test.json`, and changes in `mine/freeze.py`, `tests/test_freeze.py`, `items/frozen.json`, `.gitignore`.
153 tests passed, frozen, judges' test passed (100% of 42). Tests: `<StockAgent>/.stockai/bin/python -m pytest -q -p
no:cacheprovider tests/` from the exam folder.

## Next, in order

1. **Opus check (owed)** before any commit: packet from the exam folder (`git add -N` the new files, `bench_packet.py
   HEAD <card> <out> --keep-html`, then `git reset -q --` them); if it cannot be built there, say so in the brief. Fix,
   test, `mine/freeze.py`; if `room/judge.py` changed, `room/judge.py test` again (about 5 minutes). Commit in the exam.
2. **A live smoke run**, Haiku (no candidate), one question each of logic, diagnosis and coding, `sitting.py run
   smoke --models haiku --tries 1 --ids LO-e5a7894 DI-5b21122 CO-c75396a --read-jobs 2`: proves the real session path
   (stream, answer files, no false peek). Not yet run.
3. **Safe number at once:** the same ~12 test-running questions as `dry` with `--jobs 1` and `--jobs 2`: same marks;
   note peak anon and `pids.current`.
4. **The full dry run, detached** (`tmux -L exam`), about 3 to 4 hours, never beside a suite (it waits itself):
   `sitting.py dry dry-empty empty` then `sitting.py dry dry-right right --read-jobs 2`, then write
   `sittings/dry.done`. Give the STATE row `waits_for_run` on that file and end the phase. Any change in a marker file
   after it means a new dry run.
5. Then: `dry.json` of both must list nothing; a few lines in the exam's README and BLUEPRINT (section 13) on `room/`;
   accept. The cloud trial (card) comes with the first sitting, which is not part of this story.
