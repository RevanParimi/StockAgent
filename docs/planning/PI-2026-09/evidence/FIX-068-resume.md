# FIX-068 resume (after autopilot 1221-2356-p3)

**Done:** packages `core/portfolio` (6), `core/audit` (15), `core/ipo` (6); receipt [FIX-068.md](FIX-068.md); tests `tests/unit/test_swallowed_errors_portfolio_fix068.py` (9),
`tests/unit/audit/test_swallowed_errors_audit_fix068.py` (21), `tests/unit/ipo/test_swallowed_errors_ipo_fix068.py` (11); baseline 128 -> 101; Opus checks done, all findings fixed.

**Method per package:** list its entries (`grep services/api scripts/ci/broad_except_baseline.txt`), read each handler, write the failing tests first (warning present with
the error's type only, a planted secret in a WELL-FORMED bad row so pydantic's text would carry it, outcome the same, exact counts), then log. Keep the type NAME, never the
exception object (it keeps the frame alive). A handler that fires in normal use is narrowed or left quiet for that one error (card item 3). A loop over rows: one warning
a run with a count. A handler whose outcome is wrong -> a B-nn. Then `check_broad_except.py --update`, regenerate the map (`tools/architecture_map/model/generate.py`),
Opus check from a packet, suite through the guard, `autopilot.sh proof` after the commit.

**Next:** package `services/api` (auth, log_buffer, routes/analytics, routes/ui_data about 30, server); may take two runs. Last: production read of the first two days'
new warnings (card). STATE stays `in_progress`; when all four are done, becomes `done` and this file goes.
