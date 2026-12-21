# PAPER-1 resume (autopilot 1221-0811-p1, Sonnet 5.5; handed over at the context budget)

**Done**, in `/home/coder/project/paper/` (outside git): `experiment/EXPERIMENT-CARD.md`, `experiment/expt.py` + `tests/test_expt.py`,
`BRIEF.md`, a PROPOSED ADDITION at the end of `prereg/AMENDMENT-1-draft.md`. Two Opus checks run; their findings are fixed in the code.
Found: the pool is 72-73 changes, the design needs about 130 draws; reuse up to 3 plants a change is proposed (card section 1).

**Mid-edit:** `expt.py` changed after the last green run: `pool()` takes `ref` (default must be `'HEAD'` for the tests' repos; `main()`
passes `'main'`), drops builders other than opus/sonnet (the tests' commits have no Co-Authored-By line), `attempts(rows, seed, history,
segment)` replays a history, `rule_score` is per sentence with negation, `validate_plant` refuses an AST-identical plant. **10 old
tests fail from those two causes** (tests, not code).

**Next, exact:**
1. Fix those tests; all 39 pass.
2. Write `experiment/lanes.json` (`{full commit: {lane}}`: SA-035 eb980ed7 and 8ef6c9b2 light, eee641d3 decision; LOG-2 f291210e,
   74bb70f2, e2093852 decision; B-62 02a3ba08, B-12 4a9ae8dd, 3f26ae5a light; FIX-032 28ec4c9d decision). Rerun `expt.py pool --list`;
   put the hash in the card and amendment.
3. Card: key-hash amendment 3 before the main reviews; "four rules"; counts 109/82/97, 72 changes; cost by builder (main about $710,
   pilot $95, stop 3 x $800); Bash network cannot be sandboxed (hook, closed proxy, transcript scan); survivor check: baseline rerun
   of failing tests, witness snippet; BRIEF key-hash line; PAPER-3 card waits for amendment 3.
4. Third Opus check (`checker`, xhigh) on the final files, then receipt `evidence/PAPER-1.md`, records, done.
