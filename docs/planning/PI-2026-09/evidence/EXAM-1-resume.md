# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- Stages 1 and 2 (autopilot 1230-0235-p13, -0240-p14): the key form and tools, 53 changes.
- Stage 3 (autopilot 1230-0244-p15, 30 Dec): 32 more (exam up to `1752837`). **85 written, 58 left; 241 questions await a
  second reader.** `mine/asks.py`: no leak. No test or proof run (a suite held the box).
- One file a change, `keys/asks/<ID>.md`: `report`, `request`, `facts` (a model may see these), `cause`, `half`, `blocking`, `also`.
  `mine/show.py ID` prints what a key writer reads (set `CUT`; two a call above 4000); `--next N` lists what is left.
- **Written from the card, a cut diff and a list of the new names, not the whole diff or tests; read by nobody else.** For
  names: `git diff -U0 parent commit -- core services backend src` and grep the added `def`, `class` and constants.

## Next, in order

1. Keys for the 58 left, by `mine/show.py --next 8` (FIX-013, FIX-062 first of the two-question ones, then the one-question
   coding changes). About 4 a call, `| cut -c1-150`, `CUT=2000`; commit each batch.
2. Review and test-writing texts (87 text-check), and keys for the 21-fault hunt's open ones.
3. Second reading by a session that did not write them. Look hardest at: reports that may give the cause away (FIX-021,
   071, 095); and whether `facts` states every new name the hidden tests need where `names_to_state` is large (FIX-018, 041,
   055, 083, 011, 008, and stage 3's FIX-029, 079, 023, PR-028, FLOOR-1).
4. More real review faults; "100 or more a paper". **Open:** diagnosis has 52 and test writing 20, from 179 proven changes;
   100 needs a new source or a lower target. Decide at this step and record it.
5. Proof runs (the 10 `proof to rerun` gap items are "only by names"), 100 and 0 on all eight papers, fingerprints. Never
   beside a suite.
