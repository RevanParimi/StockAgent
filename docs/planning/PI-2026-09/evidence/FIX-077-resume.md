# FIX-077 resume (autopilot 1225-1456-p12, 25 Dec 2026)

**Done:** built on `story/FIX-077` at `68795c5d` (not pushed); nothing uncommitted. Code, 22 tests, documents, map and both pages. The
whole diff was read by the session that built it. [Receipt](FIX-077.md): what was wrong, production's count, the choices, the tests.

**Decided:** a holding keeps its shares by buy day (`Holding.lots`); one merge, `Holding.add_lot`, for manual adds, CSV rows, top-ups and
index units; sales take the oldest shares first; the ledger row of a multiplied lot counts the shares it became; a lot with no readable
day is refused. Left out: B-364, B-365.

**Files:** `src/backend/shared/schemas/portfolio.py` (`Lot`, `Holding`), `core/portfolio/corp_actions.py` (`apply_actions_to_holding`,
`sync_reading`), `store.py` (`add_holding`, `bought_as`, `import_csv`), `autopilot.py` (`_buy_into_holding`), `parking.py` (`_buy`),
`identity_reconcile.py`, `services/api/routes/portfolio_api.py`; `tests/unit/test_merged_lots_fix077.py`.

**Next, in order (after FIX-073's to 076's, from 25 Dec 20:30 IST):**
1. If any of them is on `main` by then, merge `main` into this branch first (the map, `corp_actions.py`, `autopilot.py` and
   `schemas/portfolio.py` overlap), rerun `generate.py` and both page builds, commit. **With FIX-075 in,** `sync_corp_actions` must take
   `bought` from `holding.first_bought`, not `holding.buy_date`; add a test (an older lot, NSE silent, the market's list answers).
2. `autopilot.sh proof main..story/FIX-077`, then the guards.
3. `git switch main`, `autopilot.sh suite start <commit>`; put its `waits_for_run` in STATE (a new commit has a new file name).
4. On a pass: status `review_required`, a fresh session reviews from `REVIEW.md`.

**On acceptance:** a watch `FIX-077-W1`: the first bonus or split of a holding bought on several days leaves the right share count.
