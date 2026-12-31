# FIX-098 resume (31 Dec 2026, 05:55 IST)

Branch `story/FIX-098`, `2d823acf`; nothing uncommitted. Findings and figures: [receipt](FIX-098-implementation.md).

**Done:** the four facts checked; step 1 (growth by date, the profit line by its own name) in
`services/data/fetchers/fundamentals.py` with tests; 256 pass in the four files; proven.

**Next, in this order**
1. Read the whole diff again. Weigh: 40 of 106 stocks now read "Revenue YoY: not available". PR-021's store holds the filed
   quarters, but nothing may read it before 100 graded ideas: do not use it here.
2. Step 2, the news figures, test first: a buyback larger than the law allows (25% of capital and reserves; use a share of market
   cap as the bound) must not reach the analyst as a fact, and a buyback NSE's corporate actions do not list for this company must
   be marked so. Data: `data/discovery/corporate_actions.json`, `data/market_cache/corporate_events.json`; company news is built in
   `services/data/context/bundle_builder.py`. If it grows past a small check, make it its own card and say so.
   The undated old article (DALMIASUG's estimate): a BACKLOG entry unless the date is easy to get.
3. Did it change the buys? Replay the three dives with only the fundamentals block changed, old against new, several repeats an
   arm (about $0.007 a run; stop at 3x the estimate). Say plainly if it cannot be told.
4. Documents: TECHNICAL_DESIGN "Revenue rows" (its SUZLON example says 12.7% EBITDA; now EBIT 13.2%), USER_GUIDE, testing guide,
   M2; SA-045's note N1 is answered. Then the map and the Atlas.
5. Commit, proof, full suite in the clean copy, `review_required`. The review is a fresh session's.

**Decisions:** EBIT before "Operating Income" (Yahoo leaves other expenses out of it for WELSPUNLIV); growth from a loss is "not
available"; no operating row at all still gives zeros and `fallback` (SA-002).

Probes: `analysis_data/fix098/` (`get.sh pN`), `survey.json`.
