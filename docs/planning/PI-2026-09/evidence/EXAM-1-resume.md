# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- **Bank: 555 questions, 542 ready** (31 Dec, autopilot 1231-0135-p14; 527 before). Second reading and coding, bug fixing,
  planning, diagnosis, logic, test writing are complete.
- 12 cause keys written; FIX-033 moved to start at `2cf3eee4` (both commits, `history.py` `MERGED`) and re-proven. Opus
  second reading: 19 fixes applied.
- Opus check of the script changes: 6 findings, fixed (false gap-hunt proofs refused, `HUNT_REFUSED` in `build.py`; two
  stamps with no reading removed; FIX-033 not asked as clean, B-155).

## Next

1. 2 review questions to read: `mine/packet_own.py DIR RE-5b6dd94 RE-2a511ca`, `mine/READER_OWN.md` (Opus `checker`).
2. 11 gap-hunt questions lack a real proof (`items/bank.json`, `proof to rerun`): prove each by its own `test` line in
   `keys/hunt.json` run on `9bdf39b5` (their fixes' tests fail only by missing names, or for another behaviour), or
   drop it. Read what failed: a swallowed TypeError looks like a wrong result.
3. More real review faults; diagnosis 63 and test writing 20 of 179: new source or lower target.
4. Proof runs (12), 100 and 0 on all eight papers, fingerprints. Never beside a suite. A reader doubts LOG-1's two-thread
   order test and PR-003's strict xfail. `escape_proof.py` still lays a new conftest over old code.
5. PR-007, PR-011, SA-041, PR-018, PR-044 and others: `facts` close to a specification.
6. Small, from the check: drop the orphan stamp `RE-340c260` in `keys/read.json`; say B-155 beside the FIX-033 exclusion in
   `build.py`; refused hunts still say `proof: fault present` in `bank.json`.
