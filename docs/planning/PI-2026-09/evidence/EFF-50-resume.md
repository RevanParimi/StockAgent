# EFF-50 resume (after autopilot 1217-0717-p2)

**Done:** step 1, the yardstick (`token_report.py --cost`, harness repo `6f5e13c`). Step 2, the bundle on paper:
[EFF-50.md](EFF-50.md), "Step 2": 30% / 37% / 45% with Opus's fresh review kept; harness alone 10% to 21%. The stop
rule is not met. The pass rule for the bench is written there and is fixed.

**Decisions:** three arms (A today; B harness parts, same models; C harness parts, Sonnet builds and checks, fresh Opus
review on the decision path); at least 8 tasks and 16 planted faults; fresh context past 100K is left out (costs more).

**Next, step 3 (card [stories/EFF-50.md](../stories/EFF-50.md), point 3), more than one phase:**
1. Read `autopilot/replay.py` (TOKEN-5's harness: scratch clones, tmux sessions, hidden tests, exclusions) and
   [TOKEN-5.md](TOKEN-5.md) lines 1-90; reuse it. Its pilot lost 9 runs to a missing connector: fix that first.
2. Choose the 8 or more accepted stories (light and decision path, with tests of their own) and the planted faults;
   write the list into the receipt and commit it before any run.
3. Build arm B (packet for the check, follow-ups on fixes only, unused tools out) and arm C, with tests in
   `autopilot/tests/`; the Opus check of the harness before the first counted run. No production, no push.

Read first: the receipt's "Step 2", `autopilot/replay.py`, `TOKEN-5.md`.
