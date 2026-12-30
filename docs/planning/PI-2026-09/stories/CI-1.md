# CI-1 — Tests on GitHub in five minutes, and as the check before a push

Priority: **P2** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light: CI and scripts; the push gate itself changes only after the trial**. Status lives in
[STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026, in a manual chat. Measured facts and sources: [the research](../evidence/DATA-RESEARCH-2026-12-29.md).

**Goal.** CI's p90 under 5 minutes (last 7 days: 16.2), then the 35 to 47 minute suite on the box no longer precedes each push.
**Cost.** One phase, then a week's trial. Free while the repository is public; it uses GitHub's machines, not production or the box.
**Worth it.** CI alone: little, nobody waits for it. As the check before a push: yes, it frees the box for the paper and the browser work.

## What to try

1. Python tests in 4 parts by time, the browser job's three steps as three jobs. Same tests, none dropped: the counts must add up.
2. **Trial, 10 pushes:** the candidate commit goes to a branch, GitHub runs all of it there; the box suite runs as now. Record both.
3. The two goals (pages under 500 ms, CI p90 under 5 min) are read by a small script in the Sunday slot. It only measures and names a goal
   that is missed; it changes no code by itself.

**Found by the cloud trial, 30 Dec 2026** (the owner's inbox): on a 4-processor cloud machine the non-browser step took 703 s in
one line and 229 s with pytest-xdist `-n 4`, same counts and same failures; `-n` needs the absolute path to `tests`, or it
collects nothing. So one parallel job may do where part 1 plans 4 parts. Its processes peaked at 1,974 MB. The memory guard
needs cgroup v2 and refused to run there.

## Pass rule, set before the trial

- Every fault the box suite found, GitHub found too, in all 10. One miss: the box suite stays, and part 1 still counts.
- p90 under 6 minutes. If parts wait for free machines, use 3.
- Changing the push gate is a card of its own, with the 10 results in it.
