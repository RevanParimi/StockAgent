# HARNESS-6 — The undo test also covers new features, not only fixes

Priority: **P1** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light**
(a harness check in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: The owner's inbox, 14 Dec 2026 (2 of 5). Filed 14 Dec 2026.
The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a
row, a secret or a log line from the harness.

**When:** after the planned work.

## Why

`autopilot/proof.py` (`autopilot.sh proof`) reads only commits named FIX-n or containing "fix". From noon 10 Dec, 5 of 10
product commits were stories it never checked.
## What to build

1. Every story commit that changes product code (anything under `core/`, `services/`, `src/backend/`, `config.yaml`, scripts the
   product runs) needs a test that fails without the product change. Put the product files back, and the test must fail.
2. Decide what happens to pure refactors, documents, generated files and settings: name each case and its rule in the card's
   receipt (a refactor may be exempt with a recorded reason; never silently).
3. The push gate runs it as it runs the fix check today.
4. Tests of the checker itself on invented commits: a feature without a test fails the check, a feature with one passes, a
   document-only commit passes, a refactor follows the rule chosen.

## Done when

`autopilot.sh proof` covers stories as well as fixes, the gate holds a push while one is unproven, and the checker's own tests pass.
