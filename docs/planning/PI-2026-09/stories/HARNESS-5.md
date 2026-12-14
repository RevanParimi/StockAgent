# HARNESS-5 — Only the runner pushes StockAgent's main: a phase's push is refused

Priority: **P1** · Scope: **planned** · Estimate: **2 points** (provisional) · Lane: **light**
(a harness hook in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: The owner's inbox, 14 Dec 2026 (1 of 5). Filed 14 Dec 2026.
The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a
row, a secret or a log line from the harness.

**When:** after the planned work.

## Why

The pre-tool hook (`autopilot/pretool_bash.py`) blocks only force pushes, so a phase can push StockAgent's `main`
directly and skip the proof gate, the full suite and the push window.
## What to build

1. The hook refuses a push to StockAgent's `main` from a phase (every form: `git push`, `git push origin main`, a refspec to
   `main`, `HEAD:main`). Pushes of a story branch and of the `agent-harness` repository stay allowed.
2. A path for a push at the owner's word: a documented, explicit way (for example an environment variable the owner's own
   session sets, never a phase), so the runner's and the owner's pushes still work.
3. Tests that fail without it: each refused form, each allowed one, and the owner's path.

## Done when

A phase cannot push `main`; the runner's window push and an owner's manual push still work; the tests pass; an Opus check reads the hook.
