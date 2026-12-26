# FIX-079 resume (autopilot 1226-1425-p6, 26 Dec 2026)

**State:** built. `story/FIX-079` at `8dde0da8`, not pushed, nothing uncommitted; FIX-078's `72c783b7` (with FIX-075 to 077 and main) is in it. Map, both pages, tests,
proof and the eight guards pass on it ([receipt](FIX-079.md), "Session 4"). **Owed: the full suite, then the fresh review.**

**Decided:** shares are counted on the day of the close in use, from the first purchase on. The screen gets a copy; the sale books under the lock. A stock the whole
market's list neither names nor would hold (a fund, an SME stock) is asked for by itself. No answer for a position: shown as stored, its hand sale refused (503). Left: B-380.

**Next, in order:**
1. From 20:30 IST, after the suites of FIX-075 to 078 and with all four accepted or unchanged, checkout on `main`: `autopilot.sh suite start 8dde0da8`; put the `waits_for_run`
   it prints in this story's STATE row. If a review changes one of them, or main's code moved, merge that in first, then `bash analysis_data/fix079/after.sh` again (on
   this box; set its proof base to FIX-078's new commit).
2. On a pass: status `review_required`; a **fresh** session reviews from `REVIEW.md` the diff `git diff 72c783b7..story/FIX-079`.

**Failing tests:** none. **On acceptance:** a watch `FIX-079-W1`: on the first ex-date of a held bonus or split, the screen after 15:30 shows the new count.
