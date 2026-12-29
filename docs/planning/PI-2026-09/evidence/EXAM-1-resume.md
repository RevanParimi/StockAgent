# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- Stages 1 to 4 (p13 to p16): tools, 105 changes.
- Stage 5 (1230-0255-p17, 30 Dec; budget handover): 17 more (exam at `e9dcac6`). **122 written, 21 left.**
  `mine/asks.py`: no leak. No test or proof run. All unread by a second reader.
- One file a change, `keys/asks/<ID>.md`: `report`, `request`, `facts` (a model may see these), `cause`, `half`,
  `blocking`, `also`. `mine/show.py ID`; `--next N` lists what is left.
- A solver's tree is the whole parent commit: `facts` must state config and settings changes too.

## Faults in the bank, to fix before the second reading

- `is_prod` (`mine/history.py`) leaves out `src/` `.py`, so `show.py`'s diff does too (FIX-045's fix is almost all in
  `src/`). Diagnosis answers to check: FIX-020 (cause unwritten) and FIX-085 (`sectors/registry.py`); the other
  diagnosis changes with `src/` files look like settings or schema additions (by name, not read).
- PORT-UI-2: a hidden test wants the id FLOOR-1 in the shipped list, which `facts` may not name: drop that test.

## Next, in order

1. The 21 left (all coding but FIX-026, bug fixing). For new names: words in the hidden tests and the diff's added
   lines that the parent tree (`git archive`) lacks; a `git grep` with hundreds of patterns timed out.
2. Review and test-writing texts (87 text-check), keys for the 21-fault hunt's open ones.
3. Second reading by a session that did not write them: reports that give the cause away (FIX-021, 071, 095);
   `facts` states every new name where `names_to_state` is large (FIX-016 from docstrings only; FIX-018, 041, 055,
   083, 011, 008, 029, 079, 023, PR-028, FLOOR-1, HARNESS-34, EXPIRY-1).
4. More real review faults; "100 or more a paper". **Open:** diagnosis has 52 and test writing 20, from 179 proven
   changes; 100 needs a new source or a lower target. Decide and record.
5. Proof runs (10 `proof to rerun` items), 100 and 0 on all eight papers, fingerprints. Never beside a suite.
