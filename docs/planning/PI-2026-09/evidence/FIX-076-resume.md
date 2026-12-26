# FIX-076 resume (autopilot 1226-0237-p40, 26 Dec 2026)

**State:** `story/FIX-076` at `6b5f0359`, not pushed, nothing uncommitted. FIX-075 (`7b3b2e73`, with main's code) is merged in and its
`_lists_rows_to` used; `model.json` and `TREES.md` are made again; the whole diff was self-reviewed, no finding
([receipt](FIX-076.md), "Session 5"). **No test has run on this commit, and both pages are still FIX-075's.**

**Decided:** NSE's stored whole-market list, read again into a temporary file when it is behind; no price read before the basis is known;
a lasting refusal is `no_basis`, outside the job's shortfall; three wrong grades left out by `load_all`; the IPO lane stays raw (B-363).

**Next, in order:**
0. FIX-075 changed after its review: merge `9ad2a98c` in. NSE's list names no fund and no SME stock: decide what "no row" means for a grade in
   `core/audit/price_basis.py` (a test first). `touch paper/experiment/planting.pause` before tests and pages; remove it after.
1. No suite and no push test running (`autopilot.sh suite status`, `pushing`): on `story/FIX-076`, in the background
   `bash analysis_data/fix076/after.sh` (git-ignored, on this box; set its proof base to `9ad2a98c`): map, pages, tests, their commit, proof,
   the eight guards; it stops at the first red step. Without the file: the same steps by hand, FIX-075's receipt "Session 4" names them.
2. From 20:30, after FIX-075's: `git switch main`, `autopilot.sh suite start <commit>`; put its `waits_for_run` in STATE.
3. On a pass: status `review_required`, a fresh session reviews from `REVIEW.md`.

**On acceptance:** a watch `FIX-076-W1` (receipt, "After the deploy"). **Deadline:** live before 20 Jan 2027, when KMEW's 60-session
grade falls due.
