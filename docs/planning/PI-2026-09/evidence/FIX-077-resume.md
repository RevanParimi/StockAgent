# FIX-077 resume (autopilot 1226-1340-p4, 26 Dec 2026)

**State:** built. `story/FIX-077` at `cefa18f5`, not pushed, nothing uncommitted; FIX-076's `9a01bfb1` (with FIX-075's `9ad2a98c`) is in it. Map, both pages,
tests, proof and the eight guards pass on it ([receipt](FIX-077.md), "Session 2"). **Owed: the full suite, then the fresh review.**

**Decided:** a holding keeps its shares by buy day (`Holding.lots`); one merge, `Holding.add_lot`, for manual adds, CSV rows, top-ups and index units; sales take
the oldest shares first; the ledger row of a multiplied lot counts the shares it became; a lot with no readable day is refused; the whole market's list is
asked from the oldest lot's day (`Holding.first_bought`). Left out: B-364, B-365.

**Next, in order:**
1. From 20:30 IST, after FIX-075's and FIX-076's suites and with both accepted or unchanged, checkout on `main`: `autopilot.sh suite start cefa18f5`; put the
   `waits_for_run` it prints in this story's STATE row. If a review changes either one's code, or main's code moved, merge that in first, then
   `bash analysis_data/fix077/after.sh` again (on this box; set its proof base to FIX-076's new commit).
2. On a pass: status `review_required`; a **fresh** session reviews from `REVIEW.md` the diff `git diff 9a01bfb1..story/FIX-077`.

**Failing tests:** none. **On acceptance:** a watch `FIX-077-W1`: the first bonus or split of a holding bought on several days leaves the right share count.
**FIX-079 comes on top:** its `_bought_on` must use `first_bought` too (its own resume file says so).
