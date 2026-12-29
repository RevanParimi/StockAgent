# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done (autopilot 1230-0235-p13, 30 Dec; exam commits `cc02584`, `5699ac9`)

- One file a change, `exam/keys/asks/<ID>.md`: `report` (what was seen), `facts` (what a solver must be told), `cause` and `half`
  (diagnosis and gap key), `blocking` and `also` (planning checklist). Sections a model sees: `report`, `request`, `facts`.
- 24 fix changes written = **96 questions**, state `second reading`: FIX-014, 021, 024, 032, 037, 038, 040, 046, 047, 048, 049,
  052, 056, 058, 065, 068, 069, 070, 071, 072, 091, 094, 095, 096.
- `mine/asks.py` (leak check: story ids in shown text, the answer's file or function in a report): no leak in 24 files.
  `mine/show.py ID` prints what a key writer reads; `mine/show.py --next N` lists what is left. `build.py`, `render.py` count the new state.
- **Written from the card and a cut diff, not from the whole diff or tests, and read by nobody else yet.**

## Next, in order

1. Keys for the 119 changes left: first FIX-030, 022, 028, 011 (big: read their tests too, 15 to 25 names each), then the
   three-paper fixes (059, 089, 077, 088, 086, 074, 073, 090, 080, 085, 087, 081, 075, 076, 082), then the rest by `--next`.
   Features need `request` + `facts` + `blocking`. About 3 changes a `show.py` call.
2. Review and test-writing texts (87 text-check), and keys for the 21-fault hunt's open ones.
3. Second reading by a session that did not write them. Look hardest at reports that may give the cause away: FIX-021, 071, 095.
4. More real review faults; "100 or more a paper". **Open question:** diagnosis has 52 and test writing 20, from 179 proven
   changes; reaching 100 needs a new source or a lower target. Decide at this step and record it.
5. Proof runs (the 10 `proof to rerun` gap items are "only by names"), 100 and 0 on all eight papers, fingerprints. Never beside a suite.
