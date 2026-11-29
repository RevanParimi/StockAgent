# ATLAS-7 — Ask the Atlas: tier 0 (offline) and tier 2 (Claude Code packet)

Priority: **P1** · Scope: **owner decision** of 2026-11-29 (approved; see ATLAS-1) · Estimate:
**5 points** · Lane: **light** (a developer documentation page; nothing the app runs; no model
call, no network)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: **ATLAS-4, ATLAS-5,
ATLAS-6** (the content it answers from). Read ATLAS-1's shared section first.

## What it does

1. **Tier 0, in the page:** at build time, cut every chapter, logic branch, setting, job, asked
   question and the relevant KT sections into passages and index them (keyword ranking with a
   small synonym list, e.g. "stop" ≈ "invalidation"). A question returns an answer card built
   from the best passages, each with its source link, scoped to the current module or
   sub-module first, then the whole Atlas. The asked questions show as tappable chips. When no
   passage scores well enough, it says so and offers tier 2.
2. **Tier 2:** an "Ask Claude Code" button that copies a context packet: the sub-module, its
   files, functions, settings and jobs, the question, and "answer from the repository; cite
   file:line".
3. **Tier 1 is out of scope** (a live model; it spends): leave a documented hook only.

## Acceptance

- A golden set of 40 questions (10 per module group plus 10 cross-module) with the expected
  source in the top three passages for at least 34 of 40; the test runs offline.
- No network request from the page (a browser test watches). Size of the index stated.
- Opus subagent check of the diff and the golden set.
