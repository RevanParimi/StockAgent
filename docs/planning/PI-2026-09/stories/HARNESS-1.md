# HARNESS-1 — Retire the finished grants, and turn prose rules into checks

Priority: **P1** · Scope: **planned** · Estimate: **2 points** · Lane: **light** (the autopilot's
harness, the suite's guard and the owner's instruction file; no app code, no buy, sell, size,
grade, ledger or access change). Profit-path step: none directly; the owner's word on the harness
that builds the product.

Status lives in [STATE.json](../STATE.json), not this card. No dependency. Origin: the owner, 8 Dec
2026 (CLAUDE.md section 9): "HARNESS-1 (light): retire the finished grants from this file, and turn
prose rules into checks (first: a lock so guarded_suite.py refuses a second full suite). Measure
the context at call 2 before and after (parity rule)"; at 09:06 IST, "go ahead".

**New conversation? Read first:** `/home/coder/project/CLAUDE.md` (outside git: never committed),
`scripts/ci/guarded_suite.py`, `/home/coder/project/autopilot/prepush-suite.sh` and how
`autopilot.sh` starts a suite, `autopilot/token_report.py` ("context at call 2"),
[TOKEN-3's receipt](../evidence/TOKEN-3.md) (how it was measured).

## Part A: retire the finished grants

Section 9 of CLAUDE.md holds dated grants whose work is done (for example 28 Nov's PR-033 and
PR-032-C1, 1 Dec's three runs, ATTR-1 and FLOOR, 3 Dec's TOKEN-1, 28 Nov's order of the next
phases). Every session carries them in its context.

1. For each dated grant, check in STATE and the receipts whether all it grants is done or decided;
   list each with its evidence in the receipt.
2. Move each finished grant **word for word** to an archive beside the file
   (`/home/coder/project/autopilot/CLAUDE-archive.md`, outside git like CLAUDE.md), with one line in
   CLAUDE.md that points there. A grant partly done keeps its open part word for word. Standing
   rules and every live grant stay as written: nothing is reworded, widened or narrowed.
3. When in doubt whether a grant is finished, it stays.

## Part B: prose rules into checks

1. **The suite lock (the owner's first):** `guarded_suite.py` holds a lock (`flock` on a file, so
   a dead holder frees it) for its whole run. A second start exits at once, non-zero, with one
   plain line ("a full suite is already running since HH:MM IST, pid N"); it never waits
   silently. The runner's pre-push suite goes through it too.
2. **At most two more**, chosen by value and named in the receipt: for example a push-window check
   (the IST clock, the 1st of the month, Monday 03:00-04:00) that the runner and sessions call
   instead of reading the rule, or a refusal of a bare full `pytest`. A prose rule shrinks to a
   one-line pointer only where its check covers all of it.
3. Tests for each check: two suites at once, the second refused; a killed holder frees the lock;
   the window at its edges (00:09, 00:10, 06:20, the 1st, Monday 03:30). Any concurrency test stays
   under 100 threads and processes, including what the code under test starts.

## Part C: measure (the owner's parity rule, 7 Dec)

Context at call 2 (`token_report.py`) for phases before and after the change, in the receipt.
Nothing a phase needs may leave the file: accuracy and efficiency indistinguishable first, the
saving second.

**Order inside the phase:** the repository part (Part B's lock and tests) first and committed;
edits outside the StockAgent folder (CLAUDE.md, the archive, autopilot/) last, since a permission
prompt can hold an unattended phase.

## Acceptance

Part A's list with evidence, the archive and a shorter CLAUDE.md with every live rule intact; the
lock and any other check with their tests; the measure. The full suite through the guard and the
guards pass. Light: accepted in its own session ("accepted without a fresh-session review").
