# HARNESS-22 — The Opus check starts from the `checker` agent and the packet

Priority: **P1** · Scope: **planned** · Estimate: **2 points** (provisional) · Lane: **light** (the autopilot's rule text and agent definition;
no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: HARNESS-20's pass ([receipt](../evidence/HARNESS-20.md), part 3, 18 Dec 2026):
16 of 16 planted faults caught by both arms, the checks 36.2% cheaper with the `checker` and the packet (pass rule: at least 10%).

## Done when

- The phase text in `autopilot/protocol.md` ("Sonnet builds, Opus checks", and where else the check is named: the fresh-review text) says the check
  is a subagent of type `checker` (Opus, `xhigh`) started from the packet `bench_packet.py` builds; the `checker` definition lives in the runner's
  settings (as `check_bench.CHECKER` shows it). The wording changes nothing about what the check must cover (correctness, edge cases, tests that check
  behaviour, AGENTS.md's boundaries, the 100-thread cap rule).
- A test that the phase prompt names `checker` and that the agent definition's tools, model and effort match what the bench measured.
- A fresh Opus read of the change (the rule text is a guard): it checks that no instruction the check had is lost.
- **Watch:** the first live checks after the change are read for what they miss (a finding the builder or a later review has to add); a miss
  sends the story back. Record the check's cost before and after (`token_report.py --cost`).
- Not covered: effort below `xhigh` (needs the owner's word, CLAUDE.md section 7).
