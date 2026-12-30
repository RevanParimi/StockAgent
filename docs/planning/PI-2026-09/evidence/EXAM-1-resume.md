# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- **Bank: 555 questions, all 555 ready** (31 Dec, autopilot 1231-0200-p15; 542 before). 53 exam tests pass (`python3 -m
  unittest discover -s tests`). Exam commits `1445edc`, `1ca2b7f`, `24df708`.
- The 2 sent-back review questions read (Opus: both ok). The 11 open gap-hunt faults proven by their own probes
  (`keys/probes`, `mine/probe_proof.py`, `mine/probe_judge.py`): wrong result on `9bdf39b5`, pass on the fix.
- LOG-1's racy order test is not asked; PR-003's strict xfail noted for EXAM-2 (`docs/BLUEPRINT.md` section 13).
- Opus check of this phase's scripts: all 11 probes sound, no wrong mark; 4 gaps in the machinery, all fixed with tests.
  It ran after the first two commits.

## Next

1. **100 or more a paper** (card): diagnosis 63, coding 61, review 71, bug fixing 82, finding gaps 84, planning 87,
   logic 87, test writing 20. `mine/mutants.py` has run 40 of the 42 changes its filter lets in, so more needs wider
   filters (`behaviour>=3`, `secs<20`, 8-600 lines; 179 changes proven), a higher logic cap (`per[fn]<4`), or new
   StockAgent changes since the mine. Say which papers cannot reach 100; a lower target is the owner's.
2. More real review faults.
3. PR-007, PR-011, SA-041, PR-018, PR-044 and others: `facts` close to a specification.
4. Last, after every text change: 100 and 0 on all eight papers, then fingerprints. Never beside a suite.
5. Small: `escape_proof.py` lays a new conftest over old code.
