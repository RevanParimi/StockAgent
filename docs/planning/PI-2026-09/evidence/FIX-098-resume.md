# FIX-098 resume (31 Dec 2026, session 2)

Branch `story/FIX-098`: `2d823acf` (step 1), `93d93281` (step 2). Not merged, not reviewed, no full suite.
Findings and figures: [receipt](FIX-098-implementation.md).

**Done:** the facts checked; step 1 (growth by date, the profit line by its own name, `fundamentals.py`); step 2 (a buyback in the
company's news checked against NSE's list and a size limit: `services/data/context/buyback_check.py`, wired in
`bundle_builder.py`, NSE's side in `nse_announcements.py`). Nothing uncommitted.

**Next, in this order**
1. Step 3, did it change the buys? The script is written, not run: `.stockai/bin/python analysis_data/fix098/replay.py 8` from
   StockAgent on the story branch (72 calls of the dives' model, about $0.50 at the $0.007 a run estimated before, stops at 3x; not
   beside a suite). Try `1` first: it has never run. Its rule is in its first lines. It also shows whether the analyst obeys
   the mark: "buyback-texts" for DALMIASUG under NEW should be near 0; if not, take the sentence out instead of marking it.
   Sector and macro news are missing here (no Serper key), the same in every arm: say so.
2. Documents: TECHNICAL_DESIGN "Revenue rows" (its SUZLON example says 12.7% EBITDA; now EBIT 13.2%) and a part on the
   buyback check beside "The deep dive's second search"; USER_GUIDE; TEAM_TESTING_GUIDE; M2; SA-045's note N1 is answered. A
   BACKLOG entry for undated old articles (DALMIASUG's estimate). Then the map (`generate.py`, a new `.py` file) and the Atlas.
3. Read the whole story diff, commit, proof, full suite in the clean copy, `review_required`. The review is a fresh session's.

**Decisions:** a line is marked, not removed (it may hold other facts); an impossible amount is removed; the limit is the larger of
half the book value and a tenth of the market value; no answer from NSE marks nothing.

Probes: `analysis_data/fix098/`.
