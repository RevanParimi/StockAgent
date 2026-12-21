# PAPER-1: the experiment card and the 2-page brief

Story: [PAPER-1](../stories/PAPER-1.md), P1. Lane: **light** (documents and research scripts under
`/home/coder/project/paper/`, outside git; no code on main, no production, nothing spent). Built across two
autopilot sessions, `1221-0811-p1` (Sonnet 5.5, handed over at the context budget) and `1221-0852-p2`
(Sonnet 5.5, finished it). Accepted in its own session after seven Opus checks (below); no
fresh-session review beyond them.

## What exists (all in `paper/`, outside git)
- `experiment/EXPERIMENT-CARD.md`: order of steps, the pool, planting, survivor check (baseline rerun and
  witness), the four arms and the isolated copy, scorer, run driver, cost and time, risks.
- `experiment/expt.py` + `tests/test_expt.py` (61 tests, all pass): pool, seeded stratified order, planting
  attempts (resumable), plant limits, rule scorer, McNemar + Holm, driver (limit, pause/resume, cutoff, cost stop).
  `experiment/lanes.json`: 11 lanes resolved from receipts. `BRIEF.md`: the 2-page brief, no result.
  `prereg/AMENDMENT-1-draft.md`: the seed text, plus a PROPOSED ADDITION (rules 1-7) for the owner to file.
- Read only: the pool is **72 changes** (40 decision path, 32 light; Opus 49, Sonnet 23), list hash
  `502c23dc...1fe32`; the design needs about 100 to 130 draws, so reuse (up to 3 plants a change) is proposed.
- Nothing drawn, planted, reviewed or spent. `AMENDMENT-1-FILED` does not exist: `draw` and `attempts` refuse.

## Checks
Seven Opus checks (`checker`, xhigh): two in session 1 (12 and 10 findings), then in this session
third (wrong lane for CLEAN-003 A, driver wrote off the run at a usage limit, scorer merged lines, amendment gaps),
fourth (a lane wrong for `eee641d3`, a limit contradicting 4.6, driver restarts), fifth (a driver that could never
restart, tables and lists scored as one sentence, `*` dropped from a phrase), sixth (three small things),
seventh (accept; two low cost-handling holes). Every finding was fixed with a test that fails without it (the
checker mutated the code to prove several). **The last edit, `cost_of` (finite non-negative cost), followed the
seventh check's findings and was proven by its own test, not re-read by Opus.**
**Lost and restored:** while fixing the old tests I deleted 7 tests by a bad slice; they were rebuilt from the
earlier session's transcript (39 tests restored exactly) and are in the file.

## Decisions
Builder's model from each commit's own Co-Authored-By; the Fable commit left out; lanes from receipts, not STATE's
text; usage limit is not a try (amendment rule 6); 3 failures in a row pause the driver until a `resume` row.

## Known gaps
A review killed mid-session writes no row (card section 6). The scorer sends wrapped or odd layouts to the
blind judge (a documented limit). The live review session is PAPER-2's step 1.

## Needs the owner
File amendment 1 on OSF (`paper/prereg/AMENDMENT-1-draft.md`, with the proposed rules if agreed, the pool list and
`expt.py`'s SHA-256); PAPER-2 waits for it.
