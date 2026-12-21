# FIX-068 resume (after autopilot 1222-0140-p4)

**Done:** `core/portfolio` (6), `core/audit` (15), `core/ipo` (6), and `services/api` part 4 (9 handlers outside `ui_data`: auth, log_buffer, analytics, server; the two `emit` ones silent by design, `swallow-ok`).
Receipt [FIX-068.md](FIX-068.md). Helper `services/api/swallow_log.py::warn_swallowed(log, where, exc_or_class, symbol=None, count=None)`: type NAME only, never the text; takes an
exception or `type(exc)`. Tests: `tests/unit/api/test_swallowed_errors_api_fix068.py` (13) plus the three earlier files. Baseline 128 -> 92; Opus checks done, all findings fixed.

**Method per package:** list entries (`grep services/api scripts/ci/broad_except_baseline.txt`), read each handler, write the failing tests first (warning present with the type only,
a planted secret, outcome the same, exact counts; check EVERY captured record for the secret with `_no_secret`), then log. A handler that fires in normal use is narrowed (e.g. a
bad date `(ValueError, TypeError)` quiet, other errors warn; a missing dir `FileNotFoundError` quiet). A loop over rows: one warning a call with a count (collect, warn after;
`_build_drivers_from_db` has an early return: parse the five rows first, warn, then build). Then `check_broad_except.py --update`, regenerate the map, rebuild both pages if a curated file changed,
Opus check from a packet, suite through the guard, `autopilot.sh proof` after the commit.

**Next (part 5):** `services/api/routes/ui_data.py`, 32 handlers (list in the baseline; `bootstrap._build_suggestion` #1 narrows to `ValueError` quiet, other errors warn; `_yf_lookup`, `_result_age_label`,
`_sector_for_ticker` #1 as above). May need two runs: do half, commit, record. Last: production read of the first two days' new warnings (card). STATE stays `in_progress`; when all done, `done` and this file goes.
