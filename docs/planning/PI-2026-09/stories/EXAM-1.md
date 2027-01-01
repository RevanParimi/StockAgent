# EXAM-1 — Finish and freeze the model exam's questions

Priority: **P2** · Scope: **planned**, after PAPER-3 and ahead of HARNESS-23; it does not wait for EFF-50 · Estimate: **5 points** · Lane:
**light** (a private folder, `/home/coder/project/exam`; no app code, no buy, sell, size, grade, ledger or access change). Status lives in
[STATE.json](../STATE.json). Origin: the owner's inbox, 29 Dec 2026 ("create a corpus which needs questionair for all - logical, planning,
coding, review, bug fixing, finding gaps ... 10 point story of 2 five star stories, i happy to take").

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| EXAM-1 (planned) | finishes and freezes the exam's questions | 30 Dec: 94 of 482 ready, 193 answer keys not written, no test-writing question | every question ready; the real solution scores 100 and an empty answer 0 on all eight papers | 1 Jan: 715 of 715 ready and frozen; five papers stay under 100; 100 and 0 shown for five papers (two of them by rule), three wait for EXAM-2's judges |

## Read first

`/home/coder/project/exam/README.md` and `docs/BLUEPRINT.md` (section 3: what is in the bank; section 13: what is left). Look at that
folder's `git log` and `git status` before editing: the chat that built it may still have a proof run going (tmux `-L exam`).

## Done when

- The owed keys are written; every text is read for leaks; more real review faults; 100 or more questions a paper; a second reading.
- Every question is `ready`; the real solution gets 100 and an empty answer 0 on all eight papers; fingerprints are written.

## Rules

- **The folder is private:** never push it, never copy it into `agent-harness`, which is public.
- No model sits the exam and nothing is paid. StockAgent code goes to an outside model only at the owner's word.
- Its proof runs run tests in a scratch clone: one at a time, never beside a full suite.
