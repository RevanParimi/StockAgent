# FIX-068 resume (after autopilot 1221-1041-p5)

**Done:** package `core/portfolio` (6 handlers; receipt [FIX-068.md](FIX-068.md)): advisor.py:484, narrative_cache.py:43 (narrowed: missing file quiet),
narrator.py:151, promotion.py:149, universe.py:48 and :57; test `tests/unit/test_swallowed_errors_portfolio_fix068.py` (9, fail on the old code);
baseline 128 → 122; Opus check done, its 2 low findings fixed. Suite, proof and guards: see the receipt/commit.

**Method per package:** list its entries (`grep core/audit scripts/ci/broad_except_baseline.txt`), read each handler, write the failing tests first
(warning present with the error's type only, a planted secret absent, outcome the same), then log. A handler that fires in normal use is narrowed to
the one error (card item 3). A handler whose outcome is itself wrong → a B-nn, not changed here. Then `check_broad_except.py --update`, regenerate
the map (`tools/architecture_map/model/generate.py`), Opus check from a packet, suite through the guard, `autopilot.sh proof`.

**Next:** package `core/audit` (17: evidence.py, metrics.py, outcomes.py x11, report.py, store.py), then `core/ipo` (6), then `services/api`
(auth, log_buffer, routes/analytics, routes/ui_data about 30, server). Last run: production read of the first two days' new warnings (card).
STATE stays `in_progress`; when all four are done, becomes `done` and this file goes.
