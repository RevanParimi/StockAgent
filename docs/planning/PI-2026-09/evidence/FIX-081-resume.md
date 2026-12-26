# FIX-081 resume (autopilot 1226-1514-p8, 26 Dec 2026)

**State:** built. `story/FIX-081` at `b57e236c`, not pushed, nothing uncommitted; FIX-080's `fbaf6656` (with FIX-075 to 079 and main) is in it. Map, both pages, tests,
proof and the eight guards pass on it ([receipt](FIX-081.md), "Session 2"). **Owed: the full suite, then the fresh review.**

**Decided:** a promoter's "Inter-se transfer" is neutral on both sides; the size still sets the materiality. "Others" and "Both" are read as before: FIX-091. A promoter's
sale that arrives as an NSE announcement is FIX-092.

**Files:** `core/events/disclosures.py` (`_is_inter_se`, `sast_events`); `tests/unit/test_promoter_transfer_fix081.py`.

**Next, in order:**
1. From 20:30 IST, after the suites of FIX-075 to 080 and with all six accepted or unchanged, checkout on `main`: `autopilot.sh suite start b57e236c`; put the `waits_for_run`
   it prints in this story's STATE row. If a review changes one of them, or main's code moved, merge that in first, then `BASE=<FIX-080's new commit> bash
   analysis_data/fix081/after.sh` again (on this box; pause the planting first, HANDOFF).
2. On a pass: status `review_required`; a **fresh** session reviews from `REVIEW.md` the diff `git diff fbaf6656..story/FIX-081`.

**Failing tests:** none. **On acceptance:** a watch `FIX-081-W1`: the first stored `nse_sast` event with `facts.mode` "Inter-se transfer" is neutral.
