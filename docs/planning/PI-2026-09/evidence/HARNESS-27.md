# HARNESS-27 — gate 1: how many record edits could one note have made?

Autopilot `1223-0752-p10`, 23 Dec 2026, Sonnet 5.6; accepted without a fresh-session review (light lane), after an
Opus check. No app code, no product change, no paid run.

## Result: stop, nothing is designed or built

By the rule written before the data was read, the saving is too small. **The rule was narrower than the card**, and
counted as the card means it the saving is **borderline**, not "few": read both figures below.

## The rule (written first)

`autopilot/analysis/records-note-2026-12-23/RULES.md` (agent-harness, untracked like the other analyses). 36 story
phases since 8 Dec, 9 in each of light/decision-path by small/large, seed 27, from the harness log and transcripts. A
step is one model call. Go on only if the removable cost is at least 5% of phase cost, at least 3% in each of the four
groups, and at least half the phases have 2 or more removable steps.

## Measured by the rule (`sample.py`, `result.txt`)

| Group | Phases | Filing steps (median) | Removable: 2 kept (1 kept) | Phases with 2+ |
|---|---|---|---|---|
| all sampled | 36 | 2 | 1.3% (2.6%) | 6 |
| light, small / large | 9 / 9 | 2 / 1 | 1.0% (2.0%) / 0.5% (1.1%) | 1 / 1 |
| decision-path, small / large | 9 / 9 | 1 / 2 | 1.0% (1.7%) / 2.2% (4.1%) | 1 / 3 |

All three parts of the rule fail. All 157 phases that qualify give 1.5% (2.2%). Record writing itself is real (filing
4.8%, writing receipts and cards 4.1%, writes inside steps that also run a check or git 4.9%), but phases already put
it in few steps: of a median 38 steps, 2 only file.

The script's sorting was checked by hand on 4 phases and corrected three times before the figures above (a code path
mentioned in a record's text, a receipt named in SESSION_LOG text, and a reading script each counted wrongly).

## The Opus check (xhigh): what it changes

It reproduced both outputs, checked the prices, lanes and draw, and labelled the record steps of all 36 phases by hand
(one reader, after seeing the result; its figures, not re-measured here).

1. **High: the measure is narrower than the card.** The card's note is filed "in STATE, HANDOFF, the receipt and
   SESSION_LOG"; the rule never counts a step that writes a receipt as removable (prose is written either way, which
   saves output but not the step). Counting closing records with the receipt, 2 kept: **3.4%** (groups 2.4–3.9%, 23 of
   36 with 2+); with the records commit and document checks 3.9%; with splice code too **4.8%** (3.5–5.8%); 1 kept 5.9%.
2. **High: the 4.0% of `splice.py` is not a ceiling** (same gap). The broadest count it could build is about 9–10%.
3. **Medium: borderline depends on unsettled choices** (kept steps, whether checks and commits count, the thinking
   inside removed reads). Under some it passes all three tests.
4. **Medium: one cold-cache step** (`1209-0006-p9` step 61, $1.28) lifts 0.9% to the 1.3% above.
5. Low: a handful of sorting slips, none flips the rule.
6. Low: "phase cost" leaves subagents out ($101 main against $61); as a share of the whole phase the 3.4–4.8% is
   about 2–3%.
7. The 18 newest phases (no archived transcript) score lower, 0.2% by the rule and 1.4% with writing added: records
   are already going into fewer steps.

Not fixed: the script's slips (research scratch; none changes the decision).

## Decision

**Stop.** Under the written rule it fails clearly; counted as the card means it, it is at or just under the 5% bar
before the note's own cost and the cost of proving the records identical, and lower in recent phases. Changing the rule
now would fit it to the data. To reopen: write a new rule first and draw fresh phases from 22 Dec on.

The checker's labels and scripts are kept in `autopilot/analysis/records-note-2026-12-23/check/`.
