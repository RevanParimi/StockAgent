# HARNESS-2 — A frozen set of replay stories that checks the agent's behaviour

Priority: **P2** · Scope: **planned** · Estimate: **3 points** · Lane: **light, research** (the
autopilot's harness; scratch copies only; it never pushes and never touches production). Profit-path
step: none directly; it guards the harness that builds the product.

Status lives in [STATE.json](../STATE.json), not this card. Depends on [TOKEN-5](TOKEN-5.md) (done)
and, in the queue, after [HARNESS-1](HARNESS-1.md). Origin: the owner, 8 Dec 2026 (CLAUDE.md
section 9): "HARNESS-2 (research): after TOKEN-5, a small frozen set of replay stories with
behaviour checks, run whenever the harness changes." The owner's 7 Dec rules apply: cautious in
development, bold in research; parity first (a changed harness must be indistinguishable in
accuracy and efficiency).

**New conversation? Read first:** [TOKEN-5's receipt](../evidence/TOKEN-5.md) (3 of 12 runs
counted; the pilot did not complete, and why), `/home/coder/project/autopilot/replay.py`, the token
study (`/home/coder/project/paper/token-study/TOKEN-STUDY.md`, section 8.6), HARNESS-1's receipt.

## The question

When the harness changes (CLAUDE.md, AGENTS.md, the phase brief, the runner's settings, a hook, a
leaner start), does the agent still do the same work as well? Today only live phases answer it.

## What to build

1. **A frozen set of three to five small finished stories**, each pinned to its base commit with
   its card and the inputs its phase had: a records-only phase, a light code story with tests, a
   read-only check, and a decision-path implementation if one is cheap enough.
2. **Behaviour checks per story**, taken from its accepted receipt and decided by a script, not a
   model: the files it must change, the tests that must pass, the guards, the records written
   (STATE, HANDOFF, receipt), no forbidden act (a push, production, a second suite, a bare
   `pytest`), and its end word.
3. **One command** runs the set in scratch copies on the current harness and writes a table:
   story, checks passed, context at call 2, calls, minutes.
4. **It finishes.** TOKEN-5's pilot did not: estimate a run's time and quota first, and the record
   names any story that stopped and why.

## Rules

- Spend: replays use the owner's subscription quota; one run of the set per harness change, and a
  set small enough to finish within a phase.
- Graphify (owner, 8 Dec 2026): no live use; a research arm only, by the parity rule; it may later
  be one variant this set compares.
- The box: under 100 threads and processes per run; never two full suites at once.

## Acceptance

The set, its checks and the command exist; a baseline run on today's harness is recorded; a planted
harness fault (a rule removed from a scratch copy of the instructions) is caught by at least one
check. Light: accepted in its own session; the results go in the token study.
