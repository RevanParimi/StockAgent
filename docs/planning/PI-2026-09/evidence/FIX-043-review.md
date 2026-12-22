# FIX-043 — fresh-session review: a dimension with no data is left out, not scored

**Verdict: accepted.** Merged to `main` as `f414cdd`; not deployed (push pending, next window
00:10 IST Sun 6 Dec 2026). No critical, high or medium finding. Step 1 of the card (fresh
analyses read against their bundles) spends model calls and stays at the owner's word; the
card's acceptance does not need it.

## Review context

- **Fresh session:** autopilot `1205-1522-p6`, code-server, Opus 5.5 at xhigh, Sat 5 Dec 2026
  from 15:22 IST. It did not write the change; the implementing session was `1205-1446-p5`.
- **Reviewed:** `story/FIX-043` = `df6f9fa` on baseline `fe73c86`.
  `git diff fe73c86 df6f9fa | sha256sum` = `e71c970f…a36e8`, as the receipt says;
  `kt_manifest.py verify FIX-043-manifest.json --rev df6f9fa`: 18 files, mismatches `[]`,
  review input `3746828e…4f65`. No drift. `main` had moved only by the records commit
  `10ddeb6` (planning files); the merge was clean and its code equals `df6f9fa`'s.
- **Production:** not read, nothing written, run or sent. The implementer's replay output was
  not re-read (it lives in an ignored file); its logic was read instead (below).

## Contract checked

The card's acceptance: a no-data dimension is outside the composite and missing to the gate;
with every dimension missing there is no analysis; a block with no score, `NaN` or 7 is
errored; the replay's counts by path are in the receipt. Traced through every consumer of an
errored output's `error`:

| Consumer | What it does with `error = "no_data"` |
|---|---|
| `signal_aggregator.py:131` | left out of the composite, weights renormalised over the rest |
| `signal_aggregator.py:152` | the aggregator's own model is told "EXCLUDED (no data / parse error — not scored)" |
| `signal_aggregator.py:238`, `:264` | left out of the narrative block and the conflict check |
| `base_orchestrator.py:769` | counted in `dimensions_missing`, so the data-health row and the gate's half floor see it |
| `no_analysis.py:60` | a run whose every output is errored is no analysis: no verdict, no score-history row |
| `score_store.py` (`report_json`), `analysis_logger.py:121` | the output is stored with its `error` and `no_data_sub_scores`, so `FIX-043-W1` can count both |
| sub-scores | read only by the analysis log; nothing composites them |
| the learner (`generate_forecast.py:208`) | still reads the errored 0.5 (B-207); production runs `learning_mode: observe` (`config.yaml:369`, Railway `RL_LEARNING_MODE`), so learned weights decide nothing today |

`AgentOutput` has no `extra="forbid"` and is never rebuilt from stored JSON in `src/`,
`services/` or `core/`, so the new field cannot break reading old rows, nor a rollback reading
new ones.

## Independent adversarial examples [local reproduction, scratch, not committed]

`analysis_data/fix043/review_adv.py` and `review_names.py` (ignored), run in a detached worktree at
`df6f9fa` through the real `UnifiedAnalyst._parse_all` (no model call). Expected results written
from the card, not from the code:

1. Generic `no_data: true` with score 0.9: errored `no_data`, 0.5, the 0.9 not kept.
   `no_data: "true"`: scored 0.9 (a lookalike leaves today's behaviour, never a silent drop).
2. Score `1e400` (JSON reads it as infinity): `parse_error`. A 401-digit integer score:
   `parse_error` (float conversion overflows; caught by `_parse_all`). `" 0.6 "`: 0.6.
   `0.0`: scored 0.0. `no_data: true` with score `null`: errored `no_data`.
3. Automobile `sales_demand` with all five sub-scores named and no `sub_scores` object:
   errored `no_data`, the five names kept in order. `raw_materials` with four named and one
   unknown name: scored 0.7, the four names recorded. `valuation_catalyst` with all five named
   twice and a price target: errored, no crash. Upper-cased names: ignored, dimension scored
   (conservative; the field-use check of `FIX-043-W1` catches a path that never marks).
   An absent block: `missing_in_unified_response`, as before.
4. Banking with every dimension `no_data: true`: `scored_nothing` true. Generic with seven of
   eight marked: false; the gate then abstains on its half floor (the story's test).
5. The sub-score names in every sector prompt's answer shape match the sub-score models'
   field names on all 30 sector dimensions (`review_names.py`), so "every sub-score named" is
   reachable on every one. Each sector block carries the list (automobile 9, banking 6, IT 8,
   renewable 6); the generic shape carries `"no_data": false`.
6. A no-data output serialises to JSON with `no_data_sub_scores`.

## Tests

- **Against the old code:** the story's file with `src/` at `fe73c86` and the tests at
  `df6f9fa`: **30 of 44 fail**. The 14 that pass hold behaviour the story keeps (lookalike flags,
  numeric text, 0 and 1 scored, unknown names). The receipt's "31 of 40" was counted on an
  earlier version of the file (L1).
- The worked case's expected figures are derivable by hand: equal weights,
  (0.65+0.70+0.75+0.40+0.50+0.55+0.65+0.70)/8 = 0.6125, BUY; (0.40+0.50)/2 = 0.45, NEUTRAL;
  2 of 8 scored is under half. The replay's bands and gate floor are held equal to the
  product's by tests (`test_fix043_replay.py`), not copied.
- **Mocks:** the model client is a `MagicMock` returning a fixed JSON answer; the aggregator's
  model call is patched; no network, SMTP or push path is reachable.
- **Focused, at `df6f9fa`:** the two story files, the analyst (four files), end-to-end parity
  (two), no analysis, SA-035 B, score history, FIX-026, the aggregator (two), the gate (two),
  data health (two), `tests/unit/sectors`: **656 passed** (29 s).
- **Guards at `df6f9fa`:** broad-except OK (129 grandfathered), deletions OK (44), watches OK,
  handoff size OK, KT docs `errors: []`. **On the merge `f414cdd`:** the architecture map check
  "model.json and TREES.md match the code". The full suite passed on `df6f9fa`
  (implementation receipt); the merge adds only planning files to it. The runner runs the full
  suite on `main` before it pushes.
- Not exercised: a live model answer (step 1); the browser pages (no screen reads the field).

## Living documents

`docs/modules/M3-research.md` (the parser table, the no-data section with the old rule's
measurements kept as history) and the Atlas's M3 file (the parser example rows, the no-data
answer, the fault removed) describe the reviewed behaviour. KT, ARCHITECTURE and
TECHNICAL_DESIGN do not describe the rule. No human test case covers the analyst's answer
shape. The PDF is not rebuilt (its source did not change).

## Findings

| ID | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | low (records) | implementation receipt, "Against the old code" | "31 of 40 fail" was counted before the file grew; at `df6f9fa` it is 30 of 44 | recorded here; the receipt keeps its dated figure |
| O1 | observation | `unified_analyst.py:608` | a score out of range (1.7, 7) was clamped silently; it is now a `parse_error` logged at ERROR with its traceback, so it can show in the ops error list. None of 1,070 saved reports scored exactly 1.0 (M3 deep dive), so this should be rare | `FIX-043-W1` fails on more `parse_error` dimensions per report than the 30 days before |
| O2 | observation (pre-existing) | B-207 | the learner reads an errored 0.5 as a bullish lean; more dimensions will be errored | BACKLOG B-207 (its trigger includes `FIX-043-W1` counting many no-data dimensions); no live effect while learning is `observe` |

No change was made to the reviewed code.

## Acceptance checklist

- [x] A no-data dimension is outside the composite and missing to the gate (story tests,
  examples 1, 3, 4, the consumer trace).
- [x] With every dimension missing there is no analysis (generic and banking; example 4).
- [x] A block with no score, `NaN` or 7 is errored, never 0.5 or 1.0 (13 more literals tested).
- [x] The replay's counts by path are in the receipt (exact and broad wordings, both
  directions, a worked example).
- [x] Fresh-session review: this file.
- [ ] Step 1 (fresh analyses against their bundles): at the owner's word, model calls.

## Production check

`FIX-043-W1` (STATE `pending_production_checks`, `config/milestones.yaml`), read-only, from 18:00
IST Mon 14 Dec 2026 if the runner deploys `main` in the Sun 6 Dec 00:10 window (seven days of
analyses, six weekday 16:30 reviews); deadline Thu 17 Dec. A later deploy moves it with a dated
reason. The command and the pass rule are the implementation receipt's "Production watch".
`production_verification`: `pending_deployment`.

## Production read, 22 Dec 2026: FIX-043-W1 (failed)

Fails its written rule on one path: the generic path has 0 marked dimensions in 292 reports (to 22 Dec), the four other paths pass, parse errors 0. Probably the rule and not the code (inference): that path can only mark a whole dimension, and its sections were nearly always filled. Follow-up B-316.

Read 22 Dec 2026 by a manual session (read-only, the owner's word); filed by autopilot 1222-1947-p5.
