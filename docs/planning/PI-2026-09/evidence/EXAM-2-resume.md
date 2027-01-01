# EXAM-2 resume (2 Jan 2027, autopilot 0102-0157-p7: parked, blocked)

Detail: [receipt](EXAM-2.md), last section. **Blocked** by the three-tries guard: carry on only when the owner has answered
(STATE `blocked_reason`). Code: `/home/coder/project/exam`, branch **`story/EXAM-2`** (`5525869`; `master` is `262d310`).
Tests: `<StockAgent>/.stockai/bin/python -m pytest -q -p no:cacheprovider tests/` from the exam folder. `sittings/smoke`
there is untracked smoke output (a safety rail refuses its removal).

## Next, in order, once unblocked

1. The one failing test, `test_peeks_by_relative_and_linked_routes_are_seen` (`room/solve.py` `outside`): its copy sits
   under `/tmp`, which the search allows outside `/tmp/claude*`. Narrow that allowance or make the test's copy elsewhere;
   an honest `> /tmp/out.txt` must stay clean.
2. `mine/freeze.py`, `room/judge.py test` (prompts and rules changed), then the Opus check of the fix diff (findings in the
   receipt; base `262d310`, packet with `bench_packet.py`).
3. Haiku smoke again: `room/sitting.py run smoke2 --models haiku --tries 1 --ids LO-e5a7894 DI-5b21122 CO-c75396a
   --read-jobs 2`; the coding try must be able to run tests.
4. The same ~12 test-running questions with `--jobs 1` and `--jobs 2`: same marks; note peak anon and `pids.current`.
5. Full dry run detached (`tmux -L exam`), 3 to 4 hours, never beside a suite: `sitting.py dry dry-empty empty`, then
   `dry dry-right right --read-jobs 2`, then write `sittings/dry.done` and set `waits_for_run` on it.
6. `dry.json` of both lists nothing; README and BLUEPRINT section 13 on `room/`; merge to `master`; accept.
