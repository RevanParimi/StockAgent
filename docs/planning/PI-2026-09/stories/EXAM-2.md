# EXAM-2 — The machine that holds a sitting of the model exam

Priority: **P2** · Scope: **planned**, after [EXAM-1](EXAM-1.md), ahead of HARNESS-23 · Estimate: **5 points** · Lane: **light** (harness
tooling and the private `exam` folder; no app code, no buy, sell, size, grade, ledger or access change). Status lives in
[STATE.json](../STATE.json). Origin: the owner's inbox, 29 Dec 2026, the same words as EXAM-1.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| EXAM-2 (planned) | holds a sitting of the exam and marks it | no machine holds a sitting; no model has sat | a dry run with made-up answers gives the marks known beforehand | not built yet |

## Done when

- It does clean copies, the leak search, equal limits (time and tokens), the hidden tests, the judges' own test and the report.
- A dry run with made-up answers gives the marks we know beforehand. Only then is a first model proposed.

## Links

It becomes the core of [HARNESS-23](HARNESS-23.md), and [MODEL-2](MODEL-2.md) can use this exam in place of its own small set.
It uses parts of `autopilot/bench*.py`. The exam folder stays private (EXAM-1, "Rules").
