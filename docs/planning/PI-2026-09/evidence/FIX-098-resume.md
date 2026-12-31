# FIX-098 resume (31 Dec 2026, after its fresh review: changes requested)

Branch `story/FIX-098`, head `7a80a019`, nothing uncommitted, not merged. Read first: [the review](FIX-098-review.md), F1 and F2.

**Done and kept:** steps 1 and 2, the replay, the documents, the map ([receipt](FIX-098-implementation.md)). The review found no fault in
growth, the profit line, the amount limit or the reading of NSE's list.

**To fix** (`services/data/context/buyback_check.py`, called in `bundle_builder.py` by `_fetch_company_news` and `_second_search`)
1. The title goes with the text's first sentence: EMCURE and GULFOILLUB lose their own headline, SHARDAMOTR its dividend yield.
2. "buy back Warburg Pincus' stake" (METROPOLIS) is a verb, not a share buyback.
3. "[left out: not this company's]" is false in those cases: leave words that claim nothing unchecked (and give no reason to score).
4. "Dec. 1" ends a sentence (ALIVUS).

**Next, in this order**
1. Tests on the real lines, seen failing (`test_buyback_claims_fix098.py`); then the fix. DALMIASUG and VRLLOG must still pass.
2. Run `analysis_data/fix098-review/replay.py` again (ignored; needs the branch in a worktree): read every removal.
3. Correct the documents that quote the note: TECHNICAL_DESIGN "A buyback in the news", TEAM_TESTING_GUIDE 02-Y, the module's text.
4. `proof main..story/FIX-098`, guards, receipt; `review_required`; a new session reviews the whole diff.
5. CI-1 lands first: before the last suite merge main in and make the three map files again (`generate.py`, then the Atlas).

At landing, note in the receipt (owner, 31 Dec): minutes from bringing main in to landed, clashes, repeated suites (main brought in three times so far).
Watch to add on acceptance: 02-Y's first Saturday read.
