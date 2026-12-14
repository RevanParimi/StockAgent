# HARNESS-17 — A short resume file per unfinished story, so the next phase builds instead of reading again

Priority: **P1** · Scope: **planned**, after HARNESS-16 · Estimate: **3 points** (provisional) · Lane: **light**
(phase instructions and a record; no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner, 14 Dec 2026, on the reviewed harness design ("Ya let's finalize"). Design: `/home/coder/project/devops-product/docs/harness-package-design-v2.md`, "AH-10". Where that file and this card differ, this card wins.

## Why

FRESH-1, 14 Dec: two phases used their whole context budget on reading and wrote no code. SA-041 took 10 phases. The phase brief is not the
cause (6,057 bytes on 14 Dec); reading the story, its receipts and the code again is.

## What to build

1. A phase that leaves a story unfinished writes `evidence/<ID>-resume.md`, at most 2 KB: done, decisions, files with line ranges, failing tests, the
   exact next step. It replaces the file, never adds to it. When the story is accepted the file goes; the receipt stays the record.
2. The next **building** phase reads it first and opens the files it names. It reads more when a named file changed since or the work needs it.
3. **A fresh review does not use it as its source:** the reviewer reads the diff and the code itself.
4. `phase_brief.py` names the file when there is one. A check refuses a handover without one, or one over 2 KB.
5. A long design goes to the receipt as a build sheet, as FRESH-1's does; the resume file points to its part.

## Done when

- `behaviour.py`'s set passes after the `protocol.md` change, as before it.
- On the next stories of 3 or more phases, tokens read again per follow-on phase fall by 40% or more against the stories before (the meter, `token_report.py`).
- Quality is no worse (the owner, 7 Dec: parity first): fresh-review findings and proof results of resumed stories against earlier ones. If worse, undo it.
- No phase of those stories ends on reading alone.
