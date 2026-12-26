# PR-025 resume (autopilot 1226-0121-p38, 26 Dec)

**State:** step 1 (the measurement) is accepted and merged as `8ae47ad9` ([receipt](PR-025-implementation.md)). Nothing is uncommitted.
It records for 14 days from the first repeat (the discovery run of Sat 2 Jan 2027). The story waits for its finding.

**Next** (watch `PR-025-W1`, STATE has the check):
1. **3 Jan:** read `second_run.summarise(second_run.load())` in production. Under 15 compared: set `second_run_days` to 21
   before 16 Jan.
2. **11 Jan** (remove `waits_for_run` first): read it again; under 30 pairs is too few, so wait for the next run.
3. "Not needed": close the card. "Needed": build the card's steps 2 to 4 (decision path, `story/PR-025`, a fresh review).
4. Either way: `discovery_weekly` in `scripts/ci/push_window.py` back to 120, with its tests, the M12 runbook's Saturday
   row and CLAUDE.md section 3 (`14:50-17:05` back to `14:10-17:05`).
