# HARNESS-42 — An accepted review counts only for the code it read

Priority: **P2** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light** (harness tooling and planning checks, no app code; a blocking check changes how decision-path stories are accepted).
Status lives in [STATE.json](../STATE.json). Origin: The owner's inbox, 1 Jan 2027 08:15 ("Ya go ahead on the queue and add haiku search test as well"); filed by autopilot 0101-0837-p5.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| HARNESS-42 (planned) | Records the reviewed and merged commits and compares their code; reports for two weeks, then blocks | a verdict is a note only; 1 of 3 comparable stories changed after its review (FIX-097) | names FIX-097 on past stories and passes FIX-099 and FIX-104, with no false alarm in two weeks | live on the box, reporting only: names FIX-097, passes FIX-099 and FIX-104; false alarms being measured until 13 Jan |

## What to build

The section "HARNESS-42" of `devops-product/docs/HARNESS-IDEAS-2027-01-01.md` (cause, draft and "Done when"), outside the repository on the box.
