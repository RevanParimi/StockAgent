# FIX-076 resume (autopilot 1226-1313-p3, 26 Dec 2026)

**State:** built. `story/FIX-076` at `9a01bfb1`, not pushed, nothing uncommitted; FIX-075's `9ad2a98c` is in it. Map, both pages, tests, proof
and the eight guards pass on it ([receipt](FIX-076.md), "Session 6"). **Owed: the full suite, then the fresh review.**

**Decided:** a stock NSE's whole-market list does not name had no change if NSE's stored listing has it as a main-board company
(`core/audit/price_basis.py::_always_listed`); a fund, an SME stock or one in no listing gets no grade (`no_basis`); with no listing it waits.
Earlier decisions stand: the list read again into a temporary file when it is behind; three wrong grades left out by `load_all`; the IPO
lane stays raw (B-363).

**Next, in order:**
1. From 20:30 IST, after FIX-075's suite and with FIX-075 accepted or unchanged, checkout on `main`: `autopilot.sh suite start 9a01bfb1`; put the
   `waits_for_run` it prints in this story's STATE row. If FIX-075's review changes its code, or main's code moved, merge that in first, then
   `bash analysis_data/fix076/after2.sh` again (on this box; set its proof base to FIX-075's new commit).
2. On a pass: status `review_required`; a **fresh** session reviews from `REVIEW.md`.

**Failing tests:** none. **On acceptance:** a watch `FIX-076-W1` (receipt, "After the deploy"). **Deadline:** live before 20 Jan 2027, when
KMEW's 60-session grade falls due.
