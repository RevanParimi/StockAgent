# ALERT-1 — receipt

Lane: **light** (alert and log handling; no buy, sell, size, grade, ledger or access change). Status: in progress.
Phase 1: autopilot `1218-0235-p5`, 18 Dec 2026, Sonnet, base `7027f04`; stopped at its context budget (TOKEN-2).

## Design and decisions

- **Standing breach (item 2):** `core/audit/thresholds.py` keeps what was last told per rule
  (`data/audit_breach_state.json`) and sends on start, on change (severity, or the figure moved a step: hit rate 5
  points, bench lag 5pp, news-blind 10 points, spread 1pp) and on end (`audit_<rule>_cleared`). A breach ends only a
  fifth of a step past its limit, so hovering at the floor does not alternate. State is kept only when the message was
  delivered or queued; a queued message that died is sent again (`emit_alerts` now returns `outbox_ids` when queued).
  A rule with too little data is neither breached nor ended. The job calls `emit_breaches` every night.
- **Levels (items 3, 4, 6):** bias penalty, reforecast cap, `data_health` degraded (hollow stays WARNING) and a
  dropped miss factor log at INFO. Miss factors are counted in `data/logs/miss_factors.jsonl`; the Sunday watch
  report gives the 7-day drop share.
- **One NSE timeout (item 4):** the announcements prefetch logs a single timeout at INFO, a second in a row at
  WARNING. **`close_verifier` is left at WARNING:** B-116 wants the line in `app_logs` (WARNING and above), the open
  watch `FIX-037-W1` counts those lines by ask number, and a signature once seen is not a "new kind" again.
- **B-300** built too (its trigger names ALERT-1): an issue's book is not asked before 10:00 IST on its first day.
- **Item 7** (06:30 status ping): nothing to build; it waits on SA-041's rollout.
- Found on the way: B-302 (backlog).

## Tests (phase 1)

Written first and seen failing: `tests/unit/audit/test_breach_state_alert1.py`,
`tests/unit/ops/test_log_levels_alert1.py` (10 failed, 13 errors before the code). After: 2,556 passed and 1 failed in
the related files; the one was `test_delivery_queued_fix058.py`'s exact return dict, updated for `outbox_ids`, then
that file and the two new ones passed (53). **Not run yet:** the full suite, the guards, the Opus check.

## Still to do

See [ALERT-1-resume.md](ALERT-1-resume.md).
