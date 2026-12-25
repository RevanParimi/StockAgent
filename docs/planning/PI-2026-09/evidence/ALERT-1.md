# ALERT-1 — receipt

Lane: **light** (alert and log handling; no buy, sell, size, grade, ledger or access change). Status: done, 18 Dec 2026, accepted without a fresh-session review (light).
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

## Phase 2 (autopilot `1218-0318-p6`, 18 Dec, Sonnet; stopped at its context budget)

- **Triage half (items 1, 5),** harness `96f1d8c`, pushed: the probe reads `GET /ops/errors?include=attention` inside
  the container; `--handled` of a 16-hex cause acknowledges it in the app first (not marked here if refused, exit 1);
  production text reaches a phase only in fenced blocks. Tests first (seen failing), 54 pass; evening tests 29 pass.
- **Production, 18 Dec ~03:30 IST** (the card's item 1, under the beta grant, CLAUDE.md section 9): the read gave 5
  issues needing attention, no notes; a mark of a made-up fingerprint got 404, so the route and key work and nothing
  was marked. The read folds new log rows into the app's backlog. A real mark is first made by the next triage phase.
- **Opus check** (xhigh, both diffs): accept with fixes. Fixed, tests first: backlog issues could push an alert past
  the 30-cause cap for good; the every-night scheduler call had no test; a queued "ended" notice that died was lost;
  a NaN figure read as a breach; the app's fingerprint was unchecked; notes and labels were unfenced; the send-path
  test hid a repeat behind the same-day dedupe; the library's `TimeoutError` was untested.
- **Not done on purpose:** B-193's other four points and B-194's 7-day re-raise (with its two wrong sentences in
  `config.yaml` and `milestones.yaml`) stay in their rows; only the two nightly repeats are this card's. Pre-existing,
  not changed: an alert cut by the 30-cause cap among ERROR causes is not listed again the same day.
- **Owed:** an Opus follow-up on the fixes, the full suite, the watch and STATE.

## Phase 3 (autopilot `1218-0419-p7`, 18 Dec, Sonnet 5.5; finishing session)

- **Self-review of the whole diff:** nothing to change.
- **Opus follow-up** (xhigh, on the fixes): **accept with fixes**. All 8 findings are fixed in code. One fix asked, tests
  only: no test caught a production text that is nothing but a fence. Added (harness `d919818`, pushed); it fails with the
  backtick replacement removed and with the report-failure fence removed. 55 triage tests pass. Low notes: B-303.
- **Correction to phase 2:** a one-off alert cut by the 30-cause cap is not merely late, it is never listed (B-303).
- **Full suite** on the product diff (guarded): 10,673 passed, 5 skipped, 1 xfailed; browser step 62 passed; peak anon
  1,451 MB. Commit `759bdb47`; `autopilot.sh proof`: fails without the fix (1 failed, 1 passed), passes with it (65 passed).
- **Push:** pending, by the runner in a window. **Watch:** `ALERT-1-W1` (production, 20 Dec).

## Production read, 25 Dec 11:00 IST (autopilot 1225-1058-p17; read-only, CLAUDE.md section 9)

`ALERT-1-W1` **passed**. The evening triages of 21 to 24 Dec hold no hit-rate or conviction-spread breach alert. Their three error-backlog notices (21, 22, 23 Dec) named issues those triages listed as new, not ones already handled.
