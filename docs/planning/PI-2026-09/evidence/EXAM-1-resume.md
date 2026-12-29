# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- p13 to p16: tools, 105 changes.
- p17, p18 (30 Dec; budget handovers): 30 more (exam at `ffe3211`). **135 written, 8 left.**
  `mine/asks.py`: no leak. No test or proof run. All unread by a second reader.
- One file a change, `keys/asks/<ID>.md`: `report`, `request`, `facts` (a model may see these), `cause`, `half`,
  `blocking`, `also`. `mine/show.py ID`; `--next N` lists what is left. For the large ones: `CUT=1 show.py` (card),
  `mine/names.py ID` (new names the hidden tests use), `mine/outline.py ID FILE...` (changed functions' docstrings).
- A solver's tree is the whole parent commit: `facts` must state config and settings changes too.

## Faults in the bank, to fix before the second reading

- `is_prod` (`mine/history.py`) leaves out `src/` `.py` (`show.py` now adds them; `changes.json` and the proofs do not;
  FIX-045's fix is almost all in `src/`). Diagnosis answers to check: FIX-020 (cause unwritten) and FIX-085 (`sectors/registry.py`); the other
  diagnosis changes with `src/` files look like settings or schema additions (not read).
- PORT-UI-2: a hidden test wants id FLOOR-1, which `facts` may not name: drop that test.

## Next, in order

1. Left: SA-049, PR-009, PR-004, PR-002, SA-011, PR-006, PR-011, PR-007.
2. Review and test-writing texts (87 text-check); keys for the 21-fault hunt's open ones.
3. Second reading by a session that did not write them: reports that give the cause away (FIX-021, 071, 095);
   `facts` states every new name where `names_to_state` is large (FIX-016 from docstrings only; FIX-018, 041, 055,
   083, 011, 008, 029, 079, 023, PR-028, FLOOR-1, HARNESS-34, EXPIRY-1).
4. More real review faults; "100 or more a paper". **Open:** diagnosis has 52 and test writing 20, from 179 proven
   changes; 100 needs a new source or a lower target. Decide and record.
5. Proof runs (10 to rerun), 100 and 0 on all eight papers, fingerprints. Never beside a suite.
