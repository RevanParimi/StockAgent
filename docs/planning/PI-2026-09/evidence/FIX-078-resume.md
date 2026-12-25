# FIX-078 resume (autopilot 1225-1538-p13, 25 Dec 2026)

**Done:** built on `story/FIX-078` at `7f3e8850` (not pushed); nothing uncommitted. Code, 47 tests, documents, map and both pages. The
whole diff was read by the session that built it. [Receipt](FIX-078.md): what was wrong, production's count, the choices, the tests.

**Decided:** a stored forecast is converted when read, never rewritten; what no ratio converts gives no direction (note
`FORECAST_BASIS`) and no grade (gate stage `price_basis`). Left out: B-366, B-367.

**Files:** `core/intelligence/rl/algorithms/forecast_basis.py` (new), `core/portfolio/advisor.py` (`_drift_direction`, `build_signals`,
`decide`), `core/intelligence/rl/workflows/daily_review.py` (before Step 2), `narrator.py`, `plain_words.py`, `schemas/portfolio.py`,
`tests/conftest.py`; `tests/unit/test_forecast_basis_fix078.py`.

**Next, in order (after FIX-073's to 077's, from 25 Dec 20:30 IST; pause the planting first, HANDOFF):**
1. If any of them is on `main` by then, merge `main` into this branch first (`advisor.py`, `plain_words.py` `NOTE_ORDER`,
   `schemas/portfolio.py`, the map and the testing guide overlap), rerun `generate.py` and both page builds, commit. With FIX-075 in,
   see whether `_reaches` can use its `_lists_rows_to`.
2. `autopilot.sh proof main..story/FIX-078`, then the guards and the map's node tests.
3. `git switch main`, `autopilot.sh suite start <commit>`; put its `waits_for_run` in STATE (a new commit has a new file name).
4. On a pass: status `review_required`, a fresh session reviews from `REVIEW.md`.

**On acceptance:** a watch `FIX-078-W1`: the first reviewed stock with a bonus or split inside its forecast is graded and advised in the
new shares.
