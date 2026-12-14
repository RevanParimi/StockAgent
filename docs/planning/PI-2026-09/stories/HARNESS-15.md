# HARNESS-15 — No secret leaves the box: a scan before every commit and push, in both public repositories

Priority: **P1** · Scope: **planned**, after FRESH-1 · Estimate: **3 points** (provisional) · Lane: **light**
(a harness check; no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner, 14 Dec 2026, on the reviewed harness design ("Ya let's finalize"). Design: `/home/coder/project/devops-product/docs/harness-package-design-v2.md`, "AH-16a". Where that file and this card differ, this card wins. The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a row, a secret or a log line from the harness.

## Why

StockAgent and agent-harness are both public, so a committed key is exposed the moment it is pushed. Neither has a secret scan (read 14 Dec).
No leak is known; the risk is the reason.

## What the design missed

- **Light stories commit straight to `main`**, so "scan before the merge" never sees them. The check belongs at the commit.
- **agent-harness is pushed by any session, not by the runner** (CLAUDE.md section 9), so the runner's push gate does not cover it.
- **`pretool_bash.py` sees Bash only** (`settings.json`, matcher `Bash`). An ignore file guarded there can still be changed with Edit or Write.

## What to build

1. `scan_secrets.py`, standard library only: a short list of high-confidence rules (private key headers, the key shapes of the services in use,
   `.env` files). It prints the file, the line and the rule, **never the value**.
2. It runs as a git pre-commit and pre-push hook in both repositories, and once more in `prepush-suite.sh`. A phase cannot skip it (`--no-verify`
   and a changed `core.hooksPath` are refused).
3. First run, once: the full history of both repositories. A real key found: name its service and where it is in the receipt, and ask the owner
   to replace it ("Needs you"). Deleting it from the history does not undo the exposure.
4. An ignore file with a reason and an end date per entry, changed only at the owner's word; phases are refused with Bash, Edit and Write.
5. Read whether GitHub's own secret scanning is on for both repositories, and record it. Switching it on is the owner's login.

## Done when

- A planted invented key is refused at the commit and, with the commit hook bypassed, at the push, in both repositories.
- The history scan is recorded, with each hit judged real or false; a false alarm holds its own commit, not the other stories' push.
- A clean commit adds under 5 seconds; a phase cannot change the ignore file by any of the three tools.
- The way back is one switch, and it is tested.
