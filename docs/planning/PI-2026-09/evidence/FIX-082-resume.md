# FIX-082 resume (autopilot 1226-1528-p9, 26 Dec 2026)

**State:** built. `story/FIX-082` at `7eeb8688`, not pushed, nothing uncommitted; FIX-081's `b57e236c` (with FIX-075 to 080 and main) is in it. Map, both pages, tests,
proof and the eight guards pass on it ([receipt](FIX-082.md), "Session 2"). **Owed: the full suite, then the fresh review.**

**Decided:** an event published at or after the buy day's close counts through the 10-session wait, then for 5 closes from session 10 (a review that could not act on
session 10 does not lose it). It goes live with FIX-092, which decides which announcements may sell at all.

**Files:** `core/portfolio/exit_shadow.py` (`recent_negative_events`, `exit_evidence`); `tests/unit/test_early_bad_news_fix082.py`.

**Next, in order:**
1. From 20:30 IST, after the suites of FIX-075 to 081 and with all seven accepted or unchanged, checkout on `main`: `autopilot.sh suite start 7eeb8688`; put the `waits_for_run`
   it prints in this story's STATE row. If a review changes one of them, or main's code moved, merge that in first, then `BASE=<FIX-081's new commit> bash
   analysis_data/fix082/after.sh` again (on this box; pause the planting first, HANDOFF).
2. On a pass: status `review_required`; a **fresh** session reviews from `REVIEW.md` the diff `git diff b57e236c..story/FIX-082`.

**Failing tests:** none. **On acceptance:** a watch `FIX-082-W1`: the first holding with a high negative NSE filing on sessions 1 to 5 keeps its `event_ids` in
`exit_shadow.jsonl` up to session 10.
