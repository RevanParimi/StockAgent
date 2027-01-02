# EXAM-2 resume (2 Jan 2027, autopilot 0102-0900-p2: in progress, handed over)

Detail: [receipt](EXAM-2.md), last two sections. Code: `/home/coder/project/exam`, branch **`story/EXAM-2`**, **uncommitted**
changes on top of `5525869` (`master` is `262d310`). 173 tests pass:
`<StockAgent>/.stockai/bin/python -m pytest -q -p no:cacheprovider tests/` from the exam folder. `sittings/smoke` is
untracked smoke output (leave it).

## Next, in order

1. Finding 4 of the second Opus check (receipt: the plan and the fault split table): `keys/faults.json` for the 12
   diagnosis and the 10 finding-gaps questions, read in `mine/freeze.py` `_marking`; the judge grades exactly that many
   (`room/judge.py` `prompt`, `parse`, `known_cases`, `digest`; `room/mark.py` `judged`: leave `half` out, send all claims
   once one passes the file filter); a judge case with 3+ faults. Tests first.
2. `mine/freeze.py`, `room/judge.py test` (no sitting before it passes).
3. Opus check of everything since `5525869` (packet with `bench_packet.py`, base `262d310`); then merge to `master`.
4. Haiku smoke: `room/sitting.py run smoke2 --models haiku --tries 1 --ids LO-e5a7894 DI-5b21122 CO-c75396a --read-jobs 2`
   (watch the token ceiling: the first coding try used 10.99M of 12M).
5. The same ~12 test-running questions with `--jobs 1` and `--jobs 2`: same marks; note peak anon and `pids.current`.
6. Full dry run detached (`tmux -L exam`), 3 to 4 hours, never beside a suite: `sitting.py dry dry-empty empty`, then
   `dry dry-right right --read-jobs 2`, write `sittings/dry.done`, set `waits_for_run`. `dry.json` of both lists nothing;
   accept.
