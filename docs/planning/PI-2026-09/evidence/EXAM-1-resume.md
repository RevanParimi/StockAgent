# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- Stages 1 to 3 (p13 to p15): tools, 85 changes.
- Stage 4 (1230-0248-p16, 30 Dec): 20 more (exam at `6e7f544`). **105 written, 38 left.** `mine/asks.py`:
  no leak. No test or proof run. All unread by a second reader.
- One file a change, `keys/asks/<ID>.md`: `report`, `request`, `facts` (a model may see these), `cause`, `half`,
  `blocking`, `also`. `mine/show.py ID`; `--next N` lists what is left.
- A solver's tree is the whole parent commit: `facts` must state config and settings changes too, which `show.py`'s
  diff leaves out.

## Found: a fault in the bank

- `is_prod` (`mine/history.py`) counts only `core/` and `services/` `.py`, not `src/`. FIX-020's diagnosis names
  `services/data/context/peers.py` (a docstring) as the answer; the fix is in `src/backend/sectors/registry.py`. Its
  `cause` is left unwritten. Before the second reading, list every change with `src/` `.py` in its diff and fix the
  miner or drop those diagnosis and gap questions.

## Next, in order

1. The 38 left: FIX-044, 017, 039, 057, 063 first (four papers each), then the two-question ones, then the coding
   ones. For names a large change needs, list the identifiers its hidden tests use that the parent tree lacks, and
   read how the tests call them.
2. Review and test-writing texts (87 text-check), keys for the 21-fault hunt's open ones.
3. Second reading by a session that did not write them: reports that give the cause away (FIX-021, 071, 095); and
   whether `facts` states every new name where `names_to_state` is large (FIX-018, 041, 055, 083, 011, 008, 029,
   079, 023, PR-028, FLOOR-1, HARNESS-34, EXPIRY-1).
4. More real review faults; "100 or more a paper". **Open:** diagnosis has 52 and test writing 20, from 179 proven
   changes; 100 needs a new source or a lower target. Decide and record.
5. Proof runs (10 `proof to rerun` items), 100 and 0 on all eight papers, fingerprints. Never beside a suite.
