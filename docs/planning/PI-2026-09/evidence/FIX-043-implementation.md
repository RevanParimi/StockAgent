# FIX-043 — implementation receipt: a dimension with no data is left out, not scored

**Story:** [FIX-043](../stories/FIX-043.md), P1, found by [MOD-3](MOD-3.md) (1 Dec 2026); folds
in BACKLOG B-124.

**Lane: decision path** (the card's): the composite that decides the verdict, and what the data
gate counts. **Status after this phase: `review_required`.** The next fresh conversation does
the hard review (REVIEW.md). Step 1 (read flagged dimensions against fresh bundles) spends model
calls and waits for the owner's word; the card's acceptance does not need it.

## Phase

- **Implementation** (autopilot `1205-1446-p5`, code-server, Opus 5.5 at xhigh, Sat 5 Dec 2026
  from 14:46 IST). Base `main` at `fe73c86`; code on `story/FIX-043` (local, one commit).
- **Production [M]:** the step 4 replay only, read-only, at the owner's standing word (CLAUDE.md
  section 9), Sat 5 Dec 14:54 IST, by the piped-probe pattern (`railway ssh`, SQLite
  `mode=ro`, no product import, counts and scores only). Nothing written, run or spent. Raw
  output on the code-server: `analysis_data/fix043/replay_30d.out` (git-ignored).
- **Order:** the card says after FIX-042; FIX-042 waits for its replay word, and the owner's
  5 Dec order puts FIX-043 next. Both stories touch the same verdicts; their replays are
  separate (FIX-042's spends calls on the aggregator, FIX-043's recomputes stored scores).

## What was built (steps 2 and 3)

- **"No data" is a field, not a sentence.** The generic prompt asks for `"no_data": true` on a
  dimension the bundle does not support (score 0.5, "do not guess"), and `false` otherwise. The
  four sector prompts ask for `"no_data_sub_scores"`: the names of the sub-scores without data
  (each given 0.5), the dimension scored from the rest. All five drop the sentence "no
  real-time data for this dimension". Each sector block's answer shape carries the list.
- **The parser** (`unified_analyst.py::_parse_dimension`): a block with `no_data` exactly
  `true`, or (sector paths) whose every sub-score is named, is errored `no_data`: overall 0.5 as
  every errored output, the model's score not kept, summary "No data in the bundle for this
  dimension — not scored." The existing rules then apply unchanged: the aggregator leaves an
  errored dimension out of the composite, the orchestrator counts it missing for the data
  health row and the gate, and a run whose every dimension is errored is no analysis
  (CLEAN-005).
- **A part-named sector dimension** keeps the model's dimension score; the named sub-scores
  are recorded in a new `AgentOutput.no_data_sub_scores` (list, default empty; also on the
  errored output), so a watch can count them.
- **B-124:** a block with no `score`, or one that is not a number from 0 to 1, is errored
  (`parse_error: score is not a number from 0 to 1 (…)`): `{}`, `"NaN"`, NaN, infinities,
  `true`/`false`, `"true"`, `"high"`, 7, `"7"`, 1.7, −0.1, null, a list or an object. Never 0.5
  or 1.0. A number written as text (`"0.65"`) is still used, as the module doc and the Atlas
  record for a good block.
- **One unreadable sub-score** (absent, null, `"N/A"`, `true`, 7, NaN, 1.7), or `sub_scores`
  not an object, takes the dimension's score; it no longer errors the whole dimension.
  Sub-scores are recorded, not composited (no reader in `src/`, `services/`, `core/`).

**Decisions taken (routine, AGENTS.md / CLAUDE.md section 2):**
- Only JSON `true` marks a dimension (not `"true"`, 1 or `"yes"`): a lookalike leaves it scored,
  which is today's behaviour, never a silent drop. Tested.
- The parser honours `no_data: true` on a sector path too (the prompt asks only for the list):
  one rule for every path; it says the whole dimension has no data, which is all sub-scores.
- Numeric text accepted (above); everything else not a number from 0 to 1 is errored.
- Step 1 is not built: it needs fresh analyses with the bundle kept beside them (model calls,
  searches). Built only at the owner's word.

## The replay (step 4) [M]

`scripts/fix043_replay.py`, run on production for `score_history` since 5 Nov (30 days, 1,059
rows; the path from `data_health` by the gate's run id). Each report's composite is recomputed
from its stored scores and weights, as scored and with the flagged dimensions left out; bands
are the product's (`SCORE_THRESHOLDS`, a test holds them equal to `verdict_from_composite`). A
report whose stored gate did not abstain reads INSUFFICIENT DATA after when fewer than half of
its expected dimensions stay scored (`min_dimensions_fraction` 0.5, a test holds it equal).

**What was counted as flagged** (before FIX-043 the model wrote a sentence): **exact**, a
`key_risks` item equal to "no real-time data for this dimension" (case and a final full stop
ignored); **broad**, any item containing "no real-time data" (other wordings), as a
sensitivity row. Generic: a flagged dimension is left out. Sector paths: left out only when
every stored sub-score is 0.5 (the prompts' score for a sub-score without data), as the parser
now does with the list; a part-flagged one keeps its score.

| Path (reports) | Exact: reports with one left out / dimensions | Exact: changes | Broad: reports / dimensions | Broad: changes |
|---|---|---|---|---|
| generic (434) | 51 / 99 | **BUY → INSUFFICIENT DATA 6**, BUY → NEUTRAL 3 | 178 / 321 | BUY → INSUFFICIENT DATA 12, BUY → NEUTRAL 8, BUY → SELL 1, BUY → STRONG BUY 1, NEUTRAL → SELL 1 |
| automobile (166) | 28 / 38 | NEUTRAL → SELL 1 | 41 / 52 | NEUTRAL → SELL 2 |
| banking_bfsi (224) | 17 / 17 | **NEUTRAL → BUY 1** | 18 / 18 | NEUTRAL → BUY 1 |
| it_sector (132) | 44 / 52 | NEUTRAL → SELL 2 | 63 / 74 | NEUTRAL → SELL 2, NEUTRAL → BUY 1 |
| renewable_energy (103) | 9 / 9 | none | 15 / 15 | none |
| **all (1,059)** | 149 / 215 | **13 changes: 9 fewer BUYs (6 to INSUFFICIENT DATA), 3 NEUTRAL → SELL, 1 NEUTRAL → BUY** | 315 / 480 | 26 changes |

Gate: on the exact wording 6 generic reports fall under half (all were BUY); none on a sector
path. Both directions are real: one banking NEUTRAL becomes a BUY (exact), one more IT one
(broad), and one generic BUY rises to STRONG BUY (broad).

**Worked example for the owner (generic, the largest move; no name):**

| Dimension | Score | Weight | FIX-043 |
|---|---|---|---|
| business | 0.65 | 0.14 | left out (no data) |
| fundamentals | 0.70 | 0.18 | left out |
| valuation | 0.75 | 0.14 | left out |
| technical | 0.35 | 0.12 | kept |
| macro | 0.55 | 0.12 | kept |
| risk | 0.55 | 0.12 | left out |
| management | 0.65 | 0.09 | left out |
| earnings | 0.70 | 0.09 | left out |

Before: composite **0.617, BUY**. After: the two dimensions with data give **0.450** (NEUTRAL),
and 2 of 8 scored is under half, so the gate reads **INSUFFICIENT DATA**: no verdict, nothing
to shelf or buy. The model's own verdict was not kept (before PR-047). The same case as the
card's.

Not counted: whether the data was truly absent (the bundle is not stored; step 1).

## Tests [local reproduction]

- **New:** `tests/unit/test_no_data_dimension_fix043.py`, **44 tests**: the card's worked
  case through the real analyst parser, the real aggregator (composite 0.6125 → 0.45, BUY →
  NEUTRAL, weighted parts rounded to 4 places) and the orchestrator's own missing count into
  the gate (actionable → abstain, "dimensions scored 2/8"); the other direction (a flagged low
  dimension no longer drags a BUY to NEUTRAL); every dimension without data is no analysis
  (generic and banking); lookalike flags; the card's B-124 literals (no score, `NaN`, 7, `true`
  and 13 more) errored; `"0.65"` and 0/1 scored; sector part-named, all-named, flag, unknown
  names, unreadable sub-scores; each of the five prompts asks for the field, not the phrase.
- **New:** `tests/unit/test_fix043_replay.py`, **10 tests**: bands and floor equal the
  product's; both directions; the half floor and an already abstained gate; errored
  dimensions against the half; sector all-0.5 rule; wordings; `main` on SQLite files prints
  counts and no ticker.
- **Changed:** `tests/unit/test_unified_analyst.py`: the clamp test (1.7 read as 1.0) is
  replaced by two: 1.7 is errored; sub-scores of 1.7 take the dimension's score.
- **Against the old code:** the story's tests with `src/` at `fe73c86`: **31 of 40 fail**
  (before the numeric-text case and the wider literal list were added).
- **Near the change:** 16 files (the analyst and its sector tests, end-to-end parity, the
  orchestrator branch, no analysis, the aggregator, the gate, data health, FIX-026, SA-035 B,
  score history, the weights, `tests/unit/sectors`): 577 passed and 1 failed (the clamp test,
  then replaced), before the replay tests.
- **Guards:** broad-except OK (129 grandfathered), deletions OK (44 listed), watches OK, the
  handoff size OK, docs check no errors; architecture map regenerated (`model.json`,
  `TREES.md`), viewer and Atlas rebuilt.
- **Full suite** (`scripts/ci/guarded_suite.py`) on the tree committed as `df6f9fa` (about 14:56 to 15:18 IST): **PASS** (main 9,334 passed, 5
  skipped, 1 xfailed, 439 s, peak anon 1,468 MB; browser 62 passed, 905 s, peak anon 1,943 MB;
  nothing left running).

## Self-review [code inspection; not the fresh review]

- **What moves once deployed:** a dimension the model marks leaves the composite and counts
  missing at the gate. By the replay, about 13 band or gate readings in 30 days (exact
  wording), mostly fewer BUYs, but not only. How often the model will use the field is not
  known until it runs (`FIX-043-W1`).
- **The learner reads an errored dimension's 0.5 as a bullish lean** (pre-existing; this story
  makes more errored dimensions): a forecast row's `predicted_agent_scores` takes every
  dimension's raw score, errored ones included, and the weight adapter calls 0.5 bullish.
  Before, the same flagged dimensions mostly carried the model's score above 0.5 (68 of 72 on
  generic, MOD-3), so the lean rarely changes. BACKLOG **B-207**.
- **The automobile `valuation_catalyst` marked no data** loses its price target and the other
  extras (they attach only to a scored block). An errored block lost them before too.
- **Output size:** each sector block gains a short list (mostly `[]`), about 70 tokens on the
  nine-dimension path; the largest answer in 30 days was 3,356 of 6,000.
- **Merge with FIX-042** (`story/FIX-042`, not merged): both edit `docs/modules/M3-research.md`
  (other sections), the Atlas's M3 file (the faults list: FIX-042's line sits next to the
  removed FIX-043 line) and the generated map pages. Whichever merges second regenerates the
  map and rebuilds the pages; a text conflict in `M3.yaml` is resolved by hand.
- **Unchanged:** the aggregator, the gate, data health, no analysis, the composite's formula,
  `_missing_output` (still names the old phrase in its risks; it is errored anyway).

## Review input

- Baseline `fe73c86`, revision `df6f9fa` (`story/FIX-043`, local only, one commit).
- `git diff fe73c86 df6f9fa | sha256sum` =
  `e71c970f0d6aa83db6abce13748a003223322b73c963084f016d28a3fa4c36e8` (18 files, +867 −64).
- Manifest [FIX-043-manifest.json](FIX-043-manifest.json): review-input SHA-256
  `3746828ed2add0db6a258bef69debcb295409ccb2d90d0b445e4fef741c44f65`;
  `kt_manifest.py verify … --rev df6f9fa`: mismatches [].
- For the reviewer: the replay's raw output is on the code-server only
  (`analysis_data/fix043/replay_30d.out`); rerun it read-only with the command in its docstring.

## Production watch (proposed, added with acceptance)

`FIX-043-W1`, read-only, from the deploy, 7 days of analyses, counts only. From the score
history by path: dimensions errored `no_data`, part-named sub-scores (`no_data_sub_scores`),
dimensions errored `parse_error`, and reports whose gate abstained on "dimensions scored".
**Pass:** the field is used on each path with 20 or more reports (at least one mark), and
gate abstentions on "dimensions scored" stay under 5% of a path's reports (replay: generic 6
of 434 exact, 12 broad). **Fail:** a path with 20 or more reports and no mark, more
`parse_error` dimensions per report than the 30 days before, or abstentions above 5%, each
named by number.

## Documents

`docs/modules/M3-research.md` (the parser table and the no-data section: the new rule, the
old one's measurements kept as before), the Atlas's M3 file (the parser example's rows, the
no-data answer, the fault removed), the map's M3.2 file list (the replay script). KT,
ARCHITECTURE and TECHNICAL_DESIGN do not describe the no-data rule. The PDF is not rebuilt.
No human testing case covers the analyst's answer shape; none is added.
