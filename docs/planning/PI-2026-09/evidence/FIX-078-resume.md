# FIX-078 resume (autopilot 1226-1355-p5, 26 Dec 2026)

**State:** built. `story/FIX-078` at `72c783b7`, not pushed, nothing uncommitted; FIX-077's `cefa18f5` (with FIX-076, FIX-075 and main) is in it. Map, both pages, tests,
proof and the eight guards pass on it ([receipt](FIX-078.md), "Session 2"). **Owed: the full suite, then the fresh review.**

**Decided:** a stored forecast is converted when read, never rewritten (`forecast_basis.rows_on`); what no ratio converts gives no direction (note `FORECAST_BASIS`) and no
grade (gate stage `price_basis`); a stock the whole market's list neither names nor would hold (a fund, an SME stock) is asked for by itself. Left out: B-366, B-367, B-380.

**Next, in order:**
1. From 20:30 IST, after the suites of FIX-075 to 077 and with all three accepted or unchanged, checkout on `main`: `autopilot.sh suite start 72c783b7`; put the `waits_for_run`
   it prints in this story's STATE row. If a review changes one of them, or main's code moved, merge that in first, then `bash analysis_data/fix078/after.sh` again (on
   this box; set its proof base to FIX-077's new commit).
2. On a pass: status `review_required`; a **fresh** session reviews from `REVIEW.md` the diff `git diff cefa18f5..story/FIX-078`.

**Failing tests:** none. **On acceptance:** a watch `FIX-078-W1`: the first reviewed stock with a bonus or split inside its forecast is graded and advised in the new
shares.
