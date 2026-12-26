# FIX-080 resume (autopilot 1226-1501-p7, 26 Dec 2026)

**State:** built. `story/FIX-080` at `fbaf6656`, not pushed, nothing uncommitted; FIX-079's `8dde0da8` (with FIX-075 to 078 and main) is in it. Map, both pages, tests,
proof and the eight guards pass on it ([receipt](FIX-080.md), "Session 2"). **Owed: the full suite, then the fresh review.**

**Decided:** NSE's own close of the session comes first, from its history or its daily file. Yahoo's alone stands only when NSE lists no change of share basis after it;
with one there is no close and nothing trades. A fund or an SME stock is asked for by itself. No answer, or an empty one: it stands with a WARNING (FIX-037, the owner).

**Next, in order:**
1. From 20:30 IST, after the suites of FIX-075 to 079 and with all five accepted or unchanged, checkout on `main`: `autopilot.sh suite start fbaf6656`; put the `waits_for_run`
   it prints in this story's STATE row. If a review changes one of them, or main's code moved, merge that in first, then `bash analysis_data/fix080/after.sh` again (on
   this box; set its BASE to FIX-079's new commit).
2. On a pass: status `review_required`; a **fresh** session reviews from `REVIEW.md` the diff `git diff 8dde0da8..story/FIX-080`.

**Failing tests:** none. **On acceptance:** a watch `FIX-080-W1`: on the first evening after an ex-date of a stock we review, its close is NSE's and its `close_source` is
not `yfinance`; and count the closes refused.
