# HARNESS-8: an estimate of units and hours, shown before each phase (done 25 Dec 2026)

Light lane: a harness feature in the autopilot's own repository (no app code, no buy, sell, size, grade, ledger or access
change). **Accepted without a fresh-session review** (an Opus check of the runner's call). Built across two sessions,
autopilot `1225-0901-p13` (handed over at its context budget) and `1225-0913-p14`, both Sonnet 5.6.

**Not built:** the card's spending limit (owner, 22 Dec 2026: no spend cap a task does not already have). So "a story over
its limit stops and asks" does not apply. The screens are `harness-ui/TASKS.md` SCR-12R, on the screens' track.

## The estimator (autopilot `1225-0732-p10`)

Built by account b's second lane (EST1 to EST9V) and accepted by a fresh Opus review, second round
(`devops-product/docs/ESTIMATOR-REVIEW.md`, sha256 `69d47d09b714…`). "Accepted" is built and reported truthfully, **not
proven**: its lines for sizes, the split into stories and the range of the estimate are failed. Merged as agent-harness
`5b95c4e` (297 tests passed on the merged tree).

## The runner's call (agent-harness `2e11319`, base `d46f20a`, pushed)

- `autopilot.sh` `estimate_story`, before each phase: `agentlog.py collect`, `est_record.py`, then the phase's story's
  line in `autopilot.log`, `runs/<id>.estimate` and `status`. A step that fails or runs out of time is logged and the phase
  starts. It calls no model and holds no phase. `est_record.py --show ID` is new and read-only.
- **It runs from the runner's next start** (a running runner keeps its code).
- Real config, 25 Dec: collect 6 s, record 15 s. A story already started shows "none was kept before its start";
  HARNESS-23, MODEL-2 and ATLAS-9 each show 2.6 units, up to 6.0, and 1.3 h at work, up to 3.2.

## Tests

- `tests/test_harness8.py` (new). Without the change, 11 failed (p13). The four tests for the check's findings failed
  before the fix (p14). The check's three argument mutations each fail it (7, 8 and 2 failures).
- The harness's whole suite on the committed diff: **1,792 tests, OK, 6 skipped** (behind the suite lock; PAPER-3's
  planting paused from about 09:16 to 09:50 IST for the tests).
- `autopilot.sh proof` counts no file at that repository's root, so the fail-then-pass above is the evidence.

## Opus check (`checker`, xhigh, two passes)

No blocking defect. First pass, six findings:

1. Medium, **fixed**: a failed or hung collect, and a failed look, left no line in the runner's log.
2. Low, **fixed**: the test stand-ins did not check their arguments.
3. Low, **left**: the box check is now as old as the estimate takes (about 21 s; at most 10.5 minutes if both steps hang).
   An event in that time is treated like one just after the phase starts: nothing is typed, and no next phase or push follows.
4. Low, **fixed**: a comment claimed an estimate is never made after a start.
5. Low, **BACKLOG B-357**: a moved lane list silently leaves state-file stories unestimated.
6. Low, **fixed**: wording in two documents; `logs/estimates.log` holds the last phase's output only.

Second pass, on the fixes: no defect.
