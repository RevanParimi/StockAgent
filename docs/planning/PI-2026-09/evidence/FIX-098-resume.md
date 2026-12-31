# FIX-098 resume (31 Dec 2026, session 3)

Branch `story/FIX-098`, head `ee905251` (main merged in at `76c6e3ea`). Nothing uncommitted. Not merged, not reviewed, no full suite.
Findings and figures: [receipt](FIX-098-implementation.md).

**Done:** the facts checked; step 1 (growth by date, the profit line by its own name: `services/data/fetchers/fundamentals.py`);
step 2 (a buyback in the news: `services/data/context/buyback_check.py`, wired in `bundle_builder.py`, NSE's side in
`nse_announcements.py`); step 3, the replay (no sign that the wrong figures made the buys); the documents, map and Atlas; proof.

**Next, in this order**
0. Main moved during session 3 (DATA-1, `2a313de5`): merge main into the branch. Only the generated map files conflict: rebuild them
   (`generate.py`, then the Atlas), and run `proof` again.
1. Read the whole story diff once (`git diff main...story/FIX-098`, without `docs/architecture-map`): it was built in three sessions.
   The newest part is `_drop_sentences` and `_SENTENCE_END` in `buyback_check.py`.
2. The guards on the branch, then the full suite in the clean copy: `autopilot.sh suite start <head>`, `waits_for_run` in the STATE row.
3. When it passes: status `review_required`. The review is a fresh session's.

**Decisions:** a sentence that names another company's buyback is taken out, the line's others stay; an impossible amount reads
"[amount unclear]"; neither note gives a reason, because the analyst scored the reason; the limit is the larger of half the book value
and a tenth of the market value; no answer from NSE takes nothing out.

Watch to add on acceptance: test case 02-Y's first Saturday read. Probes and the replay: `analysis_data/fix098/` (ignored).
