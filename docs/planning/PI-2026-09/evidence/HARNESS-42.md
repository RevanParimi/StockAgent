# HARNESS-42 — receipt (done, 2 Jan 2027; light lane, accepted without a fresh-session review)

Lane: **light** (harness tooling and planning checks, no app code; nothing deploys differently). Built by autopilot
`0102-0432-p14`, finished by `0102-0551-p20`, both Sonnet 5.6. Code: `story/HARNESS-42`, last commit `9a927a6d`, merged
`--no-ff` as `1ffcdcf2`; main before it `527ede3a`; `git diff 527ede3a 1ffcdcf2 | sha256sum` begins `85a9ad4e857a74fd`.
agent-harness `aac74aa` (pushed).

## Built

- `scripts/ci/check_reviewed_code.py`: repeats the merge of the reviewed commit and names code files that differ;
  reports until 15 Jan, fails from 16 Jan 2027. In CI, the phase brief and the push gate. `reviewed_code_baseline.txt`
  holds the stories accepted before 2 Jan.
- AGENTS.md step 4 and REVIEW.md: `git merge --no-ff` (every story branch), `reviewed_revision` and `merged_revision`.
- agent-harness: the review packet shows the card's acceptance as first written against now.
- Watch `HARNESS-42-W1` (13 to 15 Jan): no false alarm, and no record edited only to quiet it.

Changed files: `.github/workflows/ci.yml`, `AGENTS.md`, `CODEBASE.md`, `config/milestones.yaml`, `docs/TECHNICAL_DESIGN.md`,
the architecture map (3), `REVIEW.md`, `STATE.json`, the script, its baseline, `scripts/docs/phase_brief.py`,
`tests/unit/test_reviewed_code_harness42.py`.

## Checks (Opus 5.6, agent `checker`)

First diff (p14): changes requested, 8 findings; 7 fixed with tests (a repair made in the merge could never be cleared;
stacked stories all named but the top; a field with several hashes took the first; no way to record a story with no
merge; no lane passed silently; light rows compared; the brief cut story ids). The eighth, blocking by date alone, is the
watch.

Whole diff (p20): changes requested.

| Finding | Disposition |
|---|---|
| FIX-099 and FIX-104, one commit each on main, were refused although identical | fixed: a squash passes when nothing differs and it adds and removes the branch's own lines; a rebase of several commits does not |
| The watch could pass after a silenced false alarm, and named too few true faults | fixed in its check text; the check prints how many merges it compared |
| A fast-forward takes main's commits off its first-parent line | AGENTS.md asks `--no-ff` of every story branch |
| CLEAN-003's lane began "light", so its step C would be skipped | its row now begins "decision path" |
| Two limits unstated | in the docstring |

Second look at the fix: **accept**. Left, low (to weigh at the watch's read): an unchanged squash of a story stacked on
another is refused, and the way out is a review that reads the landed commit; a repair committed straight to main as its own
commit is not seen (PR-028, `1fd7515e`); `_edits` has no test of a binary or re-moded file (read only).

## Done when, on the real history

Names FIX-097 (`d33a5e53`: `scripts/reword_reasons.py` and its test); passes FIX-099 (`39278063`) and FIX-104 (`28a5707a`).
Of 60 past merges naming both commits, 52 were clean and 8 named, each a change after the commit its row names (p14).

## Run

`proof main..story/HARNESS-42`: 1 change, 0 not proven (34 tests). `guarded_suite.py` on `9a927a6d`: PASS (13,556 passed,
5 skipped, 1 xfailed; browser 59 passed). `check_reviewed_code.py` (0 merges compared), `check_watches.py`,
`check_resume.py`, `check_handoff_size.py`: OK on the merge. Harness side: 181 passed, 6 skipped, and 79 passed (p14).
