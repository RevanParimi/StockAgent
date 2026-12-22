# HARNESS-28 — One lookup command instead of several searches

Priority: **P2** · Scope: **planned**, after the paper, before EFF-50 · Lane: **light** (harness tooling).
Status lives in [STATE.json](../STATE.json). Origin: the owner's inbox, 22 Dec 2026, fix 2 of 3.

## The idea

`look NAME`: the definition, its users and its tests, in place of several searches. Tested 22 Dec: Graphify fails (uses
passed or named are missed without a warning); our own script missed none of 3,271 code lines on 200 fresh real
searches (`autopilot/analysis/lookup-test-2026-12-22/RESULTS.md`; `look2.py` beside it). Its ceiling is 18% of phases
and checks together, not a saving.

## Still to prove before it goes live

1. Sessions with it take fewer steps and catch the same, on small and large tasks, with the planted faults.
2. Normal search stays available.
3. It says when a name has several owners.

Any paid run: the estimate goes to the owner first. The same gate as HARNESS-27 (evidence on paper before design).
