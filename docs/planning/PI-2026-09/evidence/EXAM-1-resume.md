# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- Stage 1 (autopilot 1230-0235-p13): the key form and tools, 24 fix changes (exam `cc02584`, `5699ac9`).
- Stage 2 (autopilot 1230-0240-p14, 30 Dec): 29 more (exam up to `4f82160`, bank and counts rebuilt). **53 written, 90 left;
  177 questions await a second reader.** `mine/asks.py`: no leak. No test or proof run (a suite held the box).
- One file a change, `keys/asks/<ID>.md`: `report`, `request`, `facts` (a model may see these), `cause`, `half`, `blocking`, `also`.
  `mine/show.py ID` prints what a key writer reads (set `CUT`, 3000 to 9000); `--next N` lists what is left.
- **Written from the card and a cut diff, not the whole diff or tests, and read by nobody else.**

## Next, in order

1. Keys for the 90 left, by `mine/show.py --next 8` (FIX-031, FRESH-1, FIX-078 first). About 4 a call; commit each batch.
2. Review and test-writing texts (87 text-check), and keys for the 21-fault hunt's open ones.
3. Second reading by a session that did not write them. Look hardest at: reports that may give the cause away (FIX-021,
   071, 095); and whether `facts` states every new name the hidden tests need where `names_to_state` is large (FIX-018, 041,
   055, 083, 011, 008).
4. More real review faults; "100 or more a paper". **Open:** diagnosis has 52 and test writing 20, from 179 proven changes;
   100 needs a new source or a lower target. Decide at this step and record it.
5. Proof runs (the 10 `proof to rerun` gap items are "only by names"), 100 and 0 on all eight papers, fingerprints. Never
   beside a suite.
