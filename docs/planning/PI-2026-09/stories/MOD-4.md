# MOD-4 — Deep dive: M4 Learning loop

Priority: **P1** · Scope: **owner request** of 2026-11-29 ("lets create new folder, lets add
details of each modules there like this logs etc ... so that we can dig deep on complex
understandings in each module separately") · Estimate: **2 points** · Lane: **light**
(documentation; production read-only at the owner's standing word, CLAUDE.md section 9)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: none (LOG-1 and LOG-2
first in the queue). Its sub-modules: M4.1 Monthly forecast; M4.2 Daily review; M4.3 Weights and learning mode; M4.4 Lessons and company knowledge; M4.5 Regime and the living envelope.

## What it does

Write `docs/modules/M4-learning.md` by the template and rules in
[docs/modules/README.md](../../../modules/README.md): its data, its logs (what survives a
redeploy, what is lost), what it deletes, when it runs, its settings, how it fails, how to
check it in production, and open questions. Start from model.json, TREES.md, KT and CODEBASE.md,
then read the code itself: the deep dive must add what those do not say.

## Acceptance

- Every section of the template is filled, every fact cited (`file.py:line`, setting, job or KT
  section); measured, read-from-code and inferred facts are marked.
- Every delete or log loss it finds is checked against LOG-2's inventory (added there if missing).
- Each open question is a BACKLOG entry. The README's status row links the file.
- An Opus subagent checks the claims against the code; wrong ones are fixed before the commit.
- Doc guards pass; no code changes (a fix it finds becomes a BACKLOG entry or a card).
