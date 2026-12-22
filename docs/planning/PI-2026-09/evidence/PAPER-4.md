# PAPER-4: first draft of the parts that need no results

Story: [PAPER-4](../stories/PAPER-4.md), P2. Lane: **light** (documents under `/home/coder/project/paper/`,
outside git; no code on main, nothing deploys). Autopilot `1222-0601-p6` (Sonnet 5.6, high). Base revision
`10487c36`. **Accepted without a fresh-session review**, after a fresh read by an Opus subagent.

## What exists (all in `paper/`)
- `draft/01-04-sections.md`: introduction, related work, the system and the method as trees, the model
  bench section. `draft/09-threats.md`: threats to validity, first pass. No result is reported.
- `draft/references.md`: 31 references with what was opened for each: arXiv abstracts, four PDFs or pages
  searched, three bibliographic records only (DeMillo 1978, McNemar, Holm). Uncited: sources not opened.
- Found on the way: `MODEL-BENCH-CONTRIBUTION.md` had the arXiv numbers of c-CRAB and CR-Bench swapped (fixed).

## Fresh read (Opus, `checker`): accept with fixes, no unsupported result
24 findings, all applied. The ones that mattered: the draft said the agents built the product from 17 Nov
(it was April); the data gate and shadow rule were overstated; hand actions on the book, daytime pushes and
exceptions to the review lane were missing; rules not yet registered read as registered; the isolation
text claimed a DNS setting that `live.py` does not make. **The fixes were made by Sonnet after the read and
were not re-read by Opus.** Two brief lines with the same overstatement were corrected in `BRIEF.md`.

## For the experiment (PAPER-2)
- **Amendment 1b gained item (8)** (draft and PASTE): how "no network" is carried out, and the plant limit.
  Both are rules the registration lacks. If the older text is already filed, (8) goes in a further amendment.
- **H1's likely outcome:** arXiv 2603.04582 (abstract) reports that saying the monitor wrote the action does
  not by itself make it lenient; arm B is framed that way. The draft says so. The registered design is
  unchanged; any added arm would be the owner's decision, before the pilot's amendment 2.
- `EXPERIMENT-CARD.md`'s DNS sentence corrected.

Digests (sha256, first 16): `0e93e800477f9e0d  draft/01-04-sections.md;b73289b4fd908b54  draft/09-threats.md;e6e4195d8a609e64  draft/references.md;75d99ad529f4bd58  prereg/AMENDMENT-1b-PASTE.txt;47ea36e6b1b227c8  prereg/AMENDMENT-1b-draft.md;`

## Checks

Guarded full suite on the tree of this commit (base `10487c36` plus these records): **PASS** (10855 passed, 5 skipped, 1 xfailed, 248 warnings in 849.85s (0:14:09);62 passed, 4 warnings in 1615.12s (0:26:55);). Guards: HANDOFF size,
watches, resume OK; docs check no errors. The paper scripts were not changed, so their tests were not run again.
