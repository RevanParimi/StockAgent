# PAPER-6: machine-checked proof in section 2.4

Story: [PAPER-6](../stories/PAPER-6.md), P2. Lane: **light** (words under `/home/coder/project/paper/`, outside git; no product
code, nothing deploys). Autopilot `1230-0058-p8` (Sonnet 5.6, high), 30 Dec 2026. **Accepted without a fresh-session review.**

## What changed

- `paper/draft/01-04-sections.md`, section 2.4: a second paragraph, three sentences: machine-checked proof as another answer to
  who checks the AI, Rattle [35], and its limits (a person still reviews the contracts; the code must be written and proved in such
  a language, which the studied product was not).
- `paper/draft/references.md`: row 35, with what was opened.

## What was opened and checked (30 Dec, through a fetch agent; no code was run)

- `https://github.com/anthropics/rattle` (README) and `.../blob/main/rattle/docs/THREAT_MODEL.md`: both opened.
- Quoted there: "Given a correct trusted base, Rattle is designed so that you can trust a program without reading its proofs";
  "You still need to review the contracts and specifications"; "Research preview. Not maintained and not accepting contributions";
  "Please do not use either for production use cases"; copyright 2026 Anthropic PBC; no publication date stated.
- The draft says less than the pages do: it does not mention that the proofs end at a model of x86 and Linux that is tested, not
  proved, or that the front end is in the trusted part and has had bugs. "If the trusted parts of the toolchain are correct" covers
  both for this paragraph. Read the pages again before submission: a preview can change.

## Checks

No product code: no suite, no proof, no Opus check (none is owed for words). PR-021's suite was running on the box, so nothing
heavy ran. Record guards: `check_handoff_size.py`, `check_resume.py`, `scripts/docs/check_kt_docs.py`.
