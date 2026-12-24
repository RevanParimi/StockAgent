# CLEAN-003 resume (24 Dec 2026)

**Done:** steps 1, 2 and A (28 Nov). Step B read and designed on 24 Dec; **no code written**, nothing uncommitted.
**Next step:** build step B's light half from [the build sheet](CLEAN-003-B-implementation.md), section 2, items 1 to 8, on main, light lane.

**Decisions:**
- Step B splits. Weight proposals with the 2023 factor table, and the monthly learning reports: now, light. Shared lessons, prompt
  enhancer, month-end validation, ledger cleanup: with step C, since they feed the prompt behind ADD and the dossier. Do not touch them.
- One switch, `rl.learning_diagnostics_enabled: false`. It never stops the adapter in `adapt` mode.
- The job `scorecard_monthly` stays registered: it mails the auditor's report.

**Files:** `core/intelligence/rl/workflows/daily_review.py` 1375-1390 and 1463-1493; `services/scheduler/python/scheduler.py` 343-359 and
1818-1905; `core/ops/watchdog/checks.py` 263-278; `config.yaml` 584; `src/backend/shared/config/settings/base.py` 820-831; tests and
documents in the build sheet.
**Tests:** PAPER-3 may hold the suite lock until 23:00: `touch paper/experiment/planting.pause`, wait for the lock, remove it after.
**Failing tests:** none.
