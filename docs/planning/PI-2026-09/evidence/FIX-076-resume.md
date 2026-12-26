# FIX-076 resume (autopilot 1225-1417-p10, 25 Dec 2026)

**Done:** built on `story/FIX-076` at `d9504042` (4 commits, not pushed); nothing uncommitted. Code, 83 new test cases, documents, map and
both pages. The whole diff was read by the session that finished it. [Receipt](FIX-076.md): "Session 4" (tests, the production count, what
was not run), "Session 3" (where the code differs from the design), "Settled in session 2".

**Decided:** NSE's stored whole-market list, read again into a temporary file when it is behind; no price read before the basis is known;
a lasting refusal is `no_basis`, outside the job's shortfall; three wrong grades left out by `load_all`; the IPO lane stays raw (B-363).

**Files:** `core/audit/price_basis.py` (new), `outcomes.py`, `store.py` (`WRONG_GRADES`, `load_all`), `schemas/audit.py`;
`tests/unit/audit/test_price_basis_fix076.py`, `conftest.py`.

**Next, in order (after FIX-073's, 074's and 075's, from 25 Dec 20:30 IST):**
1. If any of them is on `main` by then, merge `main` into this branch first (the map and `TECHNICAL_DESIGN.md` overlap), rerun
   `generate.py` and both page builds, commit. With FIX-075 in, use its `_lists_rows_to` in `price_basis._behind`.
2. `autopilot.sh proof main..story/FIX-076`, then the guards.
3. `git switch main`, `autopilot.sh suite start <commit>`; put its `waits_for_run` in STATE (a new commit has a new file name).
4. On a pass: status `review_required`, a fresh session reviews from `REVIEW.md`.

**On acceptance:** a watch `FIX-076-W1` (receipt, "After the deploy"). **Deadline:** live before 20 Jan 2027, when KMEW's 60-session
grade falls due.
