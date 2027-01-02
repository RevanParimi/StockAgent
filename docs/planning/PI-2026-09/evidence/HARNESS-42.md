# HARNESS-42 — receipt (in progress, not accepted)

Autopilot 0102-0432-p14, 2 Jan 2027, Sonnet 5.6, **light** lane (harness tooling and planning checks).
Base `fa551bc2`. Code: `story/HARNESS-42` (`d2292602`, `ec449abb`); agent-harness `aac74aa` (pushed).

## Built

- `scripts/ci/check_reviewed_code.py`: repeats the merge of the reviewed commit and names code files that differ;
  reports until 15 Jan, fails from 16 Jan 2027. In CI, the phase brief and the push gate. Baseline: 139 rows.
- AGENTS.md step 4 and REVIEW.md: `git merge --no-ff`, `reviewed_revision` and `merged_revision`, one hash each.
- agent-harness: the review packet shows the card's acceptance as first written against now.

"Done when", on the real history: it names FIX-097 (`scripts/reword_reasons.py` and its test) and passes
FIX-099 and FIX-104.

## Opus check (first diff): changes requested; dispositions

| # | Finding | Now |
|---|---|---|
| 1 high | a repair made in the merge could never be cleared | fixed: a review of the merge records it in both fields |
| 2 high | stacked stories all named but the top one | fixed: one comparison a merge, at the commit holding the rest |
| 3 | a field with several hashes took the first | fixed: one hash and nothing else |
| 4 | no way to record a story with no merge | fixed: `"none: <why>"` |
| 5 | it blocks by date alone | **open**: add watch `HARNESS-42-W1` (due 13, deadline 15 Jan) |
| 6, 7 | no lane passed silently; light rows compared | fixed |
| 8 | the brief could cut the story ids | fixed |

The harness side had no finding. Its tests fail without the change and pass with it. Fixing 3 found one more fault
of my own (a refused field left a blank second fault), fixed.

## Replay of past merges (60 that name both commits)

52 clean, 8 named: FIX-070, PR-028, FIX-063, SA-041 (a test file), DATA-4, PR-021 (main merged in), FIX-042,
FIX-059 (a comment fixed while merging). Each is a change after the commit its row names; the new definition of
`reviewed_revision` (the last commit the review read) covers the reviewer's own commits. FIX-042 and FIX-059 were
read here; the other six are the Opus check's reading.

## Run

New and sibling tests 80 passed (after the fixes). Harness: 181 passed, 6 skipped, and 79 passed. A full StockAgent
suite was stopped when the check asked for changes. **Owed:** the watch, `proof main..story/HARNESS-42`, a new Opus
check of the StockAgent diff, the full suite, the merge.
