# FIX-068 resume (after autopilot 1221-1129-p6)

**Done:** packages `core/portfolio` (6) and `core/audit` (15); receipt [FIX-068.md](FIX-068.md); tests `tests/unit/test_swallowed_errors_portfolio_fix068.py` (9) and
`tests/unit/audit/test_swallowed_errors_audit_fix068.py` (21); baseline 128 → 107; Opus checks done, all findings (low) fixed.

**Method per package:** list its entries (`grep core/ipo scripts/ci/broad_except_baseline.txt`), read each handler, write the failing tests first (warning present with
the error's type only, a planted secret absent, outcome the same, exact counts), then log. A handler that fires in normal use is narrowed or left quiet for that one
error (card item 3). A loop over rows: one warning a run with a count (see `outcomes._warn_unreadable`), not one per row. A handler whose outcome is wrong → a B-nn.
Then `check_broad_except.py --update`, regenerate the map (`tools/architecture_map/model/generate.py`), Opus check from a packet, suite through the guard,
`autopilot.sh proof`.

**Next:** package `core/ipo` (6), then `services/api` (auth, log_buffer, routes/analytics, routes/ui_data about 30, server). Last run: production read of the first two
days' new warnings (card). STATE stays `in_progress`; when all four are done, becomes `done` and this file goes.
