# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- p13 to p18: tools, 135 changes. p20 (30 Dec): the last 8 (SA-049, PR-009, PR-004, PR-002, SA-011, PR-006, PR-011,
  PR-007). **143 written, none left** (exam `537f67d`); `items/bank.json` rebuilt (`3a6eb29`): 105 ready, 333 second
  reading, 88 text check, 12 proof to run, 1 key owed (finding gaps). `mine/asks.py`: no leak. No test or proof run.
  All unread by a second reader. The last 8 are large changes: their `facts` were written from docstrings and the diff,
  so check them with the large ones.
- One file a change, `keys/asks/<ID>.md`: `report`, `request`, `facts` (a model may see these), `cause`, `half`,
  `blocking`, `also`. `mine/show.py ID`; `--next N` lists what is left. For the large ones: `CUT=1 show.py` (card),
  `mine/names.py ID` (new names the hidden tests use), `mine/outline.py ID FILE...` (changed functions' docstrings).
- A solver's tree is the parent commit: `facts` states config and settings changes too.

## Bank faults, fix before the second reading

- `is_prod` (`mine/history.py`) leaves out `src/` `.py` (`show.py` now adds them; `changes.json` and the proofs do not;
  FIX-045's fix is almost all in `src/`). Diagnosis answers to check: FIX-020 (cause unwritten) and FIX-085 (`sectors/registry.py`); others
  with `src/` files look like schema additions (not read).
- PORT-UI-2: drop the hidden test that wants id FLOOR-1 (`facts` may not name it).

## Next

1. Done (keys).
2. Review and test-writing texts (88 text check: 67 review, 20 test writing, 1 diagnosis); the hunt's 1 open key.
3. Second reading by a session that did not write them, each key against its whole diff and `must_pass` tests (an
   Opus check of 2 keys on 30 Dec found wrong facts in both; fixed, `415578b`): reports that give the cause away (FIX-021, 071, 095);
   `facts` states every new name where `names_to_state` is large (FIX-016 from docstrings only; the last 8; FIX-018, 041, 055,
   083, 011, 008, 029, 079, 023, PR-028, FLOOR-1, HARNESS-34, EXPIRY-1).
4. More real review faults. **Open:** diagnosis has 52 and test writing 20, from 179 proven
   changes; 100 needs a new source or a lower target. Decide and record.
5. Proof runs (12 to rerun), 100 and 0 on all eight papers, fingerprints. Never beside a suite.
