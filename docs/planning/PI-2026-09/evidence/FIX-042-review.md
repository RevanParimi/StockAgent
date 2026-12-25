# FIX-042 — fresh-session review: the aggregator is told which kind of stock it is judging

**Story:** [FIX-042](../stories/FIX-042.md), P1, decision path (the call that writes
`final_score` and `model_verdict`, which decide what is bought).
**Implementation receipt:** [FIX-042-implementation.md](FIX-042-implementation.md).

## Review context

- **Fresh session** (autopilot `1208-1147-p5`, code-server, Opus 5.5 at xhigh, Tue 8 Dec 2026
  from 11:47 IST). It did not write the code or run the replay, and read no implementing chat:
  only the card, the receipt, the diff, the code it touches and the replay's raw output. Box
  check "nothing new" at the start.
- **Reviewed revision `1024edf`** (`story/FIX-042`, one commit on baseline `e507553`).
  `git diff e507553 1024edf | sha256sum` =
  `e57c3aa66c6699a9bed256b816e4373d82fd8bddca54770223c73c4ff4fda4ce` (14 files, +1,045 −71), as
  the receipt says. No drift: the branch is still `1024edf`.
- **Merged to `main` as `f52475c`** (no fast-forward). `main` had moved 75 commits since the
  baseline. The map's generated files and `M3.yaml` conflicted, as the receipt foresaw; the
  resolution is below. Code outside the reviewed revision in the merge: one docstring path (N1).

## Contract checked

The card: each path's aggregator prompt names that path's own stocks and dimensions from
`SECTOR_SPECS` (no second list), the automobile wording stays on the automobile path, the
answer's shape drops the weighted-score repeat and keeps every key the parser reads, and
`model_verdict` is still kept before the hard bind.

- **One list** [code inspection]. `path_dimensions` reads `SECTOR_SPECS[sector].classes` and
  `has_valuation_extras`; `build_prompts` takes them. All five orchestrators' `SECTOR_NAME`s
  (`automobile`, `banking_bfsi`, `it_sector`, `renewable_energy`, `generic`) are spec keys, and
  both aggregator calls in `base_orchestrator.py` pass `sector=self.SECTOR_NAME`; the forecast
  reaches the aggregator through the same orchestrator. The base class's `"unknown"` gets no
  analysis, so the neutral fallback is never sent in production.
- **Nothing after the prompt moved** [code inspection]. In `run` only the two prompt lines
  changed: the composite, the excluded dimensions, the conflicts, `_parse`, the shadow log,
  `model_verdict` (kept before the bind) and the bind are as before. `_parse` reads
  `final_score`, `verdict`, `conflicts_resolved`, `conviction_drivers`, `top_risks`,
  `executive_summary`, `investment_thesis` and `report_date`; all eight are still asked. It never
  read the model's weighted scores (the report's come from the code), and it never reads the four
  valuation keys either: `extract_valuation_fields` takes them from the analyst's
  `valuation_catalyst` output (O1).
- **No other user of the templates** [code inspection]. `SYSTEM_PROMPT` and `AGGREGATION_PROMPT`
  now carry placeholders; on `main` only `signal_aggregator.py` used them (the two `core/` shims
  re-export the module). Values are substituted once by `str.format`, so braces in a narrative,
  ticker or name are not read as fields (example 2).

## Independent adversarial examples [local reproduction, scratch, not committed]

The real `SignalAggregator.run` on `1024edf`, the model call replaced by a fixed answer, every
dimension list read from the spec by a scratch script of the reviewer's
(`render.py`, scratchpad):

1. **Every path rendered.** Five paths and a spec-less one: each system prompt lists that path's
   dimensions (9, 6, 8, 6, 8; 2 for the spec-less), no field left unfilled, "automobile" only on
   the automobile path, no weighted-score repeat on any, the valuation keys only on the
   automobile path. The automobile user prompt keeps instruction 3's example and instruction 7.
2. **A banking run with an errored dimension and hostile narratives.** `institutional` errored
   (`no_data`, as FIX-043 now keeps it) and every narrative `"{ticker} {0} }{"`: the system prompt
   says "Indian banking and financial-services (BFSI) stocks" and "6 specialist agents", listing
   all six; the score block marks `institutional` EXCLUDED and the composite (0.572) is over the
   other five; the narratives come through verbatim; the answer (0.57, BUY) is parsed,
   `model_verdict` BUY is kept and the bind sets `verdict` from the composite (BUY). Downstream,
   `final_score` (the shelf's 0.55 floor, the forecast's starting confidence) and `model_verdict`
   (`verdict_wait`) are read by code this story does not touch.
3. **The replay recounted.** The replay's 74 `row` lines (`analysis_data/fix042/run_output.txt`)
   recounted by the reviewer's own script, not the replay's `summarise`: every figure of the
   receipt's table matches (per path and in all: mean |new−old| 0.0054 against the repeat's
   0.0019, no floor crossing, BUY in or out 3 / 1, verdict changes 5 / 1, other-path keys 2 / 0 / 1,
   no unusable answer, output tokens 1,489 (1,901) to 1,134 (1,485), stored against `old`
   0.0037). Added: the three NEUTRAL-to-BUY answers scored 0.66, 0.557 and 0.66 under the new
   prompt (old 0.62, 0.557, 0.663), all above the floor; and a model verdict sits in its own
   score's band (`SCORE_THRESHOLDS`) in 55 of 74 new answers, 53 old and 52 in the repeat
   [measured]. So the moved verdicts follow their own scores slightly better, not worse
   [inferred; too few to name a direction].

## Tests checked

- `tests/unit/test_aggregator_prompt_paths_fix042.py` (32): each path's dimensions are literals
  (M3-research 1.5), not read from `SECTOR_SPECS`; the prompts are captured at the model call
  through the real `run`; the model client, the call log and the shadow log are patched, so no
  real call. **On the old code `e507553`, 20 fail and 12 pass** (re-run here), as the receipt
  says: the 12 pin what must not change (the scored lines, the automobile wording, the parser and
  the bind).
- `tests/unit/test_fix042_replay.py` (27): scratch stores, the client patched; the run's
  arithmetic is checked against hand counts. The replay has run; these hold the script if it is
  run again.
- Expected results are independent of the changed algorithm (literal lists, the card's keys, the
  band's literal BUY range), and a test holds the spec's five keys equal to `SECTOR_LABELS`'.

## Findings

| Id | Severity | Where | What | Disposition |
|---|---|---|---|---|
| N1 | nit | `src/backend/shared/prompts/signal_aggregator.py:15` | The docstring names `scripts/research/fix042_replay.py`; the file is `scripts/fix042_replay.py` (`scripts/research/` does not exist) | Fixed in the merge (a comment) |
| N2 | documentation | `docs/modules/M3-research.md` 1.5 and its failure table; the Atlas's M3 fault passage | They said the framing's effect was not yet measured; the replay measured it on 8 Dec | Updated in the merge with the measured result |
| O1 | low, pre-existing, latent | `prompts/signal_aggregator.py` (`_VALUATION_INSTRUCTION`, `_VALUATION_KEYS`) | The automobile path still asks the model for `price_target`, `recovery_timeline_quarters`, `undervalued_by_pct` and `discount_reason`, which `_parse` never reads (`extract_valuation_fields` takes them from the analyst's output). Answer tokens on one path only; nothing bought or sold differs. The card keeps every read key and drops the repeat; it does not ask for this | [BACKLOG B-232](../BACKLOG.md), with its trigger |
| O2 | observation | the replay | 5 of 74 model verdicts move, all from NEUTRAL (3 to BUY, 2 to SELL); the repeat moves 1. With the hard bind on, a BUY opens a new position only if the band also says BUY. Example 3: the new verdicts agree with their own scores slightly more often | None; `FIX-042-W1` reads the deployed answers |

No critical, high or medium finding.

## Merge

- `M3.yaml`'s fault passage: `main`'s FIX-043 had removed its own line (fixed); the branch had
  rewritten FIX-042's. Kept the removal and the branch's line, with the replay's result (N2).
- The generated map (`TREES.md`, `model.json`, `index.html`, `atlas.html`): `main`'s side taken,
  then `generate.py` and both pages rebuilt (`npm ci && npm run build` in `viewer` and `atlas`);
  `check.py`: matches. `TECHNICAL_DESIGN.md`, `M3-research.md` and `M03-research.yaml` merged on
  their own.

## Commands and results

```
git diff e507553 1024edf | sha256sum                                        -> e57c3aa6… (matches)
# a detached worktree at 1024edf
pytest -q test_aggregator_prompt_paths_fix042 test_fix042_replay sectors/automobile/test_prompts
                                                                           -> 68 passed (1.3 s)
render.py summary / full (scratch, examples 1 and 2)                       -> as above
# a detached worktree at e507553 with the new prompt tests
pytest -q test_aggregator_prompt_paths_fix042                              -> 20 failed, 12 passed
# the replay's raw output, recounted (example 3)                           -> matches the receipt
# main, the merge f52475c
pytest -q <16 files: the 3 above, test_model_verdict_pr047, test_no_analysis_clean005,
  test_no_data_dimension_fix043, test_fix043_replay, test_signal_aggregator_valuation, the 4
  test_unified_analyst*, the 2 test_unified_e2e_parity*, architecture_map/test_generators,
  architecture_map/test_guard>                                              -> 591 passed (19.3 s)
check_broad_except OK (129 grandfathered); check_deletions OK (44); check_kt_docs errors [];
architecture map check.py: matches; check_watches OK (52 open); check_handoff_size OK (7,180)
guarded_suite.py on f52475c with these records in the tree               -> PASS: main 9,591 passed,
  5 skipped, 1 xfailed (451 s, peak anon 1,343 MB); browser 62 passed (1,049 s, peak anon 1,897 MB);
  none left behind
```

Not exercised: production (nothing to read before the deploy); the new prompt on the real model
beyond the replay's 74 reports.

## Documents

`TECHNICAL_DESIGN.md` step 5 and `docs/modules/M3-research.md` 1.5 describe the reviewed
behaviour; 1.5 and its failure row now carry the replay's result (N2). The Atlas's M3 passage
and the map's M3.3 name `build_prompts` and the replay's file. No human testing case covers the
aggregator's prompt (a person cannot see it); none is added. The PDF is not rebuilt (AGENTS.md).

## Acceptance

| The card asks | Verdict |
|---|---|
| Each path's prompt names that path's dimensions, no other path's, no automobile wording outside the automobile path (independent test, five paths) | Met: the 32 tests (20 fail on the old code) and example 1 |
| The parser still reads every field; `model_verdict` kept before the hard bind | Met: the parser test with the bind on and off; example 2 |
| The replay's counts by path in the receipt, with its noise run | Met: run 8 Dec at the owner's word; recounted here (example 3) |
| Fresh-session review | This receipt |

## Production check

`FIX-042-W1`, read-only, 7 days of analyses from the deploy carrying `f52475c` (the runner's
push in the window from 00:10 IST Wed 9 Dec: from 18:00 IST Wed 16 Dec; deadline Fri 18 Dec; a
later deploy moves it with a dated reason). The command and pass rule (the implementation
receipt's proposal) are in STATE `pending_production_checks`. Production verification:
**pending_deployment**.

## Verdict

**Accepted** for `1024edf` (merged as `f52475c`). FIX-042 is done; not deployed.

## Production read, 25 Dec 2026 (B-307; read-only, CLAUDE.md section 9)

`FIX-042-W1` **passed**, about 10:00 to 10:30 IST, autopilot 1225-0952-p15. Since 9 Dec: 661 reports (115 automobile). No non-automobile report names an automobile-only dimension. 669 successful aggregator calls, output median 1,111 tokens, largest 1,583 (cap 2,048). Aggregator parse errors: 0, so no report was read as 0.5 for an unusable answer (B-123: 2 in 1,070 before).
