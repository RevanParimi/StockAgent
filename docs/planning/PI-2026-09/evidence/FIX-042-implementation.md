# FIX-042 — implementation receipt: the aggregator is told which kind of stock it is judging

**Story:** [FIX-042](../stories/FIX-042.md), P1, found by [MOD-3](MOD-3.md) (1 Dec 2026).
Profit-path step: **invest** (the call writes `final_score`, the shelf's 0.55 floor, and
`model_verdict`, the door every new position needs).

**Lane: decision path** (the card's). **Status: `review_required` since 8 Dec 2026**, when
step 1's replay ran at the owner's word ([its section](#the-replay-step-1-run-8-dec-2026-at-the-owners-word)).
**Status after the implementation phase: `blocked`.** Steps 2 and 3
are built and tested; step 1, the paired replay the card puts before deciding, spends model
calls and waits for the owner's word (the ask is below). Once it has run, its counts go in this
receipt and the story becomes `review_required`; the fresh review follows in a new conversation.

## Phase

- **Implementation** (autopilot `1203-2201-p5`, code-server, Opus 5.5 at xhigh, Thu 3 Dec 2026
  from 22:01 IST). Baseline **`e507553`** (`main`). **Revision: `1024edf`** on `story/FIX-042`
  (local only, one commit). Only a fresh review's acceptance merges it.
- **Production:** nothing read, written, run or spent. The cost estimate below uses MOD-3's
  measured figures (30 days to 1 Dec). Nothing pushed or deployed.
- Box check "nothing new" at the start; the daily health line for 2 Dec was already written.

## What was built

| Where | Change |
|---|---|
| `prompts/signal_aggregator.py` | One template filled by `build_prompts(sector, dimensions, valuation_extras, ...)`: the system prompt names the path's stocks (`SECTOR_LABELS`, the five paths; an unknown one reads "Indian-listed stocks"), lists the path's dimensions and says how many. Instruction 3's automobile example (`sales_demand` against `raw_materials`) is the automobile path's only (`CROSS_AGENT_EXAMPLES`); other paths get a neutral sentence. The `valuation_catalyst` job, instruction 7 and the four valuation keys are asked only where the spec has valuation extras and the path scores that dimension. The answer's shape no longer asks for `weighted_agent_scores` (nine keys × raw, weight, weighted, which the code ignored); every key the parser reads stays. The module imports nothing from the product |
| `pipeline/signal_aggregator.py` | `path_dimensions(sector, outputs)`: the dimensions and extras from `SECTOR_SPECS` (the one list), or the handed outputs' names for a sector without a spec. `run` builds its prompts with them. Nothing else in `run`, the composite, the conflicts, the parser, the shadow log or the hard bind changed |
| `scripts/fix042_replay.py` (new) | Step 1's replay, below |
| `tests/unit/sectors/automobile/test_prompts.py` | The template test fills it through `build_prompts` |
| Docs | `TECHNICAL_DESIGN.md` step 5 (one sentence); `docs/modules/M3-research.md` 1.5 and its two table rows; the Atlas's M3 fault passage; the architecture map's M3.3 (the replay's file, `build_prompts`, one logic line); map and Atlas rebuilt |

**Not folded in:** B-125 (the free-text resolver's automobile prompt): its fix also verifies the
resolved symbol, which is not small. B-123 is not triggered: the parser is unchanged.

## The replay (step 1): built, not run

`scripts/fix042_replay.py`. Without `--yes` it reads production's score history and telemetry
read-only and prints the plan; with `--yes` it makes the calls. Production has the old prompt
until FIX-042 deploys, so `--emit` (run locally on the story's revision) prints one program: the
new prompt module's source at HEAD, the old one's at `e507553`, then the script. It is piped
through the Railway CLI as the read-only probes are (the docstring has the two commands).

- **Sample, fixed before any call:** per path the 20 most recent reports of the last 30 days
  in the live score history, one per stock, whose path is known (the report's data-health
  record, else the run's `data_health` row) and which keep every dimension's output and weight.
  30 days to 1 Dec held 93 to 267 analyses a path, so 20 each is available (100 reports).
- **Arms:** `old` (production's prompt), `old2` (the same again: the model's own noise), `new`.
  Same stored outputs, weights and date; the blocks are rebuilt as `run` builds them (a test
  holds the `new` arm equal to what `run` sends on each path). Production's own `_call_llm` and
  `_parse`; 3 calls in flight.
- **Writes:** each call in the LLM call log as `replay_fix042:<arm>` (never `aggregation:`),
  like any spend. No report, score row, verdict-shadow row or data-health row.
- **Printed per path, counts only (no ticker, no record text):** mean |new − old| and
  |old2 − old| of `final_score`, mean new − old; crossings of the 0.55 floor
  (`discovery.min_conviction`); model verdicts moving in or out of BUY; unusable answers (B-123's
  fallback); answers naming another path's dimension key; output tokens per arm. Then one JSON
  line per report for recounting.

**The ask (owner's word):** 100 reports × 3 calls = **300 calls of `xiaomi/mimo-v2.6-pro`**.
At the last 30 days' median aggregator call (2,434 tokens in, 1,454 out; $0.435 and $0.87 per
million) that is **about $0.70**; at the 95th centile $0.82; even with every answer at the
2,048-token cap, under $1. About 45 minutes at 3 calls in flight (median call 24 s). To run on a
weekday 10:00 to 16:00 or 19:00 to 23:30 IST, not on the 1st, clear of the 16:30 run and of the
push window (a deploy would cut the session). Say **"run the FIX-042 replay"**.

## Tests [local reproduction]

- **New:** `tests/unit/test_aggregator_prompt_paths_fix042.py`, **32 tests**. Each path's
  dimensions are literals (M3-research 1.5's weights table), not read from `SECTOR_SPECS`; the
  prompts are captured from `SignalAggregator.run` at the model call. For each of the five
  paths: the system prompt lists exactly its dimensions and their count; the user prompt scores
  each; no other path's underscore key appears anywhere, and no other path's single-word key is
  listed or asked as an answer key; no automobile word, automobile-only dimension or valuation
  key outside the automobile path; the automobile path keeps its label, example and extras; the
  asked answer has no weighted-score repeat and every key the parser reads; the parser reads
  every field, and with hard-bind on the band's BUY is the verdict while `model_verdict` keeps
  the model's NEUTRAL (off: both NEUTRAL). A run without a path names the outputs it was handed.
- **New:** `tests/unit/test_fix042_replay.py`, **27 tests**: verdicts read as the shelf reads
  them; on each path the rebuilt `new` prompt equals what `run` sends (an errored dimension, two
  far apart, narrative fields set) and `old` fills the old template's seven fields; the
  other-path keys; the unusable answers (fences, `{}`, no verdict, a list, empty); the counts by
  hand (floor crossings, BUY changes, deltas, failed calls); the sample (newest first, one per
  stock, capped, a missing weight skipped, the path from the run, the 30-day edge, bad JSON);
  the plan makes no model client; the run logs 9 calls as `replay_fix042` and prints no ticker;
  the emitted program compiles and carries both sources, and piped (`__file__` "<stdin>" or
  unset) finds the product from the working folder.
- **Against the old code:** the 32 prompt tests on `e507553`: **20 fail** (the listing, other
  paths' keys, automobile wording, the repeat, the labels); the 12 that pass there pin what must
  not change (the scored lines, the automobile wording, the parser and the bind).
- **Near the change:** 19 files (the aggregator, its valuation fields, the model verdict, the
  verdict shadow, the gate, the parity runs, no-analysis, the call log, the orchestrator, score
  history, data health, learning mode, the analyst, the broad-except guard, the nine `test_atlas*` files):
  **677 passed**. The map's generators and guard: **200 passed**.
- **Guards:** broad-except OK (129 grandfathered), deletions OK (44 listed), docs check no
  errors, architecture map regenerated and its check OK.
- **The piped program, end to end [local reproduction]:** `--emit` on the revision, then the
  program on stdin to `python -B - --per-path 2` from the repository, against scratch stores
  of 15 reports (3 a path): the plan picked 2 a path, 30 calls, estimated the cost and made
  no call. Both arms rendered from the emitted sources on every path: the old prompt says
  automobile and asks the repeat on all five; the new one only on the automobile path, and
  never the repeat (its user prompt about 1,400 characters shorter). **Found and fixed on
  the way:** piped, Python 3.13 sets `__file__` to "<stdin>", so the first revision
  (`68e27ce`, amended) looked for the product one folder above the repository and stopped
  with `No module named 'backend'`; in production it would have failed before any call. A
  test reproduces it (it fails on the first revision's script).
- **Full suite** (`scripts/ci/guarded_suite.py`): on `68e27ce` (22:30 to 22:54 IST) **PASS**,
  main step 9,301 passed, 5 skipped, 1 xfailed (464 s, peak anon 1,422 MB); browser step 62
  passed (992 s, peak anon 1,934 MB); none left behind. On `1024edf` (22:58 to 23:24 IST)
  **PASS**, main step 9,303 passed, 5 skipped, 1 xfailed (443 s, peak anon 1,392 MB); browser
  step 62 passed (939 s, peak anon 1,909 MB); none left behind.

## Acceptance

| The card asks | Where |
|---|---|
| Each path's prompt from its own sector and dimensions (`SECTOR_SPECS`, no second list); automobile wording on the automobile path only | `build_prompts`, `path_dimensions`; the per-path tests |
| The repeated weighted scores dropped; every key the parser reads kept | the shape test, the parser test |
| `model_verdict` still kept before the hard bind | the parser test, both flag settings |
| The replay's counts by path in the receipt, with its noise run | **run 8 Dec**: the replay's section, at the end |
| Fresh-session review | after the replay |

## Self-review [code inspection; not the fresh review]

- **The automobile path changes too:** its listing now names the keys (`sales_demand`) instead
  of titles ("Sales & Demand"), and its answer drops the repeat. The replay's automobile row
  measures that; it is not a pure control.
- **Single-word keys are not policed.** "macro", "risk" and "valuation" are plain English and
  every path's instruction 5 says "bullish fundamentals vs bearish macro" (as before). The tests
  and the replay count only other paths' underscore keys.
- **The listing names every dimension of the spec,** including one that errored; the score block
  says EXCLUDED for it, as before.
- **The replay's prompts are rebuilt, not captured.** A test holds the `new` arm equal to `run`'s
  prompt on all five paths; the `old` arm is the old template filled with the same seven fields,
  as `run` filled it at `e507553`. Its date is the run's UTC date, where `run` used the server's
  date (the same day unless a run crossed midnight UTC).
- **No answer-token saving is claimed** before the replay: its output-token rows measure it.
- **Nothing outside the aggregator's prompt moves:** the composite, the conflicts, the gate,
  the band, the parser and every reader of `final_score` are untouched.

## Review input

- Baseline `e507553`, revision `1024edf` (`story/FIX-042`, local only, one commit).
- `git diff e507553 1024edf | sha256sum` =
  `e57c3aa66c6699a9bed256b816e4373d82fd8bddca54770223c73c4ff4fda4ce` (14 files, +1,045 −71).
- Manifest [FIX-042-manifest.json](FIX-042-manifest.json): review-input SHA-256
  `b5314527564b122017ac421f6cad90ecca00471e9d6f2df27eb5bf739918d608`;
  `kt_manifest.py verify … --rev 1024edf`: mismatches [].

## Production watch (proposed, added with acceptance)

`FIX-042-W1`, read-only, from the deploy for 7 days of analyses: counts only. From the score
history, reports by path whose resolved conflicts or top risks name another path's underscore
key; from `llm_calls`, the aggregator's (`aggregation:%`) output tokens, median and largest, and
answers at 2,048 or more. Pass: no non-automobile report names an automobile-only key (MOD-3:
11 of 640 in 30 days before), no answer at the cap, and no more unusable reports than before
(B-123: 2 in 1,070). Fail: any of them, named by number.

## Documents

Above. The PDF is not rebuilt (AGENTS.md). No human testing case covers the aggregator's
prompt; none is added (a person cannot see the prompt).

## The owner's word (8 Dec 2026)

**"run the FIX-042 replay"** (CLAUDE.md section 9, given 8 Dec; about $0.70, 300 model calls), in
its window: a weekday 10:00-16:00 or 19:00-23:30 IST. Recorded by autopilot `1208-0908-p1`; FIX-042
is `todo` again and STATE's `next_task`. The phase that runs it writes the counts here and sets the
story to `review_required`.

## The replay (step 1): run 8 Dec 2026, at the owner's word

**Phase:** autopilot `1208-1103-p4`, code-server, Opus 5.5 at xhigh, Tue 8 Dec 2026 from 11:03
IST, in the card's window (a weekday 10:00-16:00 IST). Box check "nothing new". The code is
unchanged: `story/FIX-042` is still `1024edf`, and the review input below still holds.

**What ran.**

- `--emit` on `1024edf` (a detached worktree): a program of 30,930 bytes. Checked byte for byte
  before the run: its old prompt is production's (`origin/main` `cbc00ed`; the prompt and the
  aggregator are unchanged since `e507553`), its new one `story/FIX-042`'s. Production runs
  Python 3.11 from `/app`.
- **The plan first** (no `--yes`, read-only): **74 reports, not 100**: automobile 19, banking 20,
  IT 11, renewable 4, generic 20. One per stock in the last 30 days (reports of 14 Nov to 7 Dec);
  IT and renewable had fewer distinct stocks. 222 calls; estimate $0.52 at the 30 days' median
  aggregator call, $0.61 at the 95th centile, $0.71 at most.
- **The run, detached** on production instead of the docstring's piped form, so a dropped SSH
  link could not lose a paid run: the program written to `/tmp` and fed on stdin from `/app`
  (`setsid nohup sh -c 'python -u -B - --yes < /tmp/fix042_program.py > /tmp/fix042_out.txt'`),
  so the product is found from the working folder as the tests hold. Progress was read from the
  call log, read-only. Both `/tmp` files were removed once the output was copied.
- **Spend, from the call log:** 222 calls as `replay_fix042:<arm>`, 222 succeeded; 522,713 tokens
  in and 304,859 out, **about $0.49** at $0.435 and $0.87 a million. 11:06 to 11:41 IST (35
  minutes). No report, score row, verdict-shadow row or data-health row was written.
- The output (one row per report, no ticker) is raw production data, so it stays out of git
  (evidence README): `analysis_data/fix042/` on the code-server holds `plan.txt`,
  `run_output.txt`, `analysis.txt` (the recount below), `spend.txt`, `run_times.txt` and the
  program.

**The counts by path** [measured]. `old` is production's prompt, `old2` the same again (the
model's own noise), `new` the per-path prompt. Scores are `final_score`; verdicts are the model's
own, as `_parse` returns them before the hard bind (`run` binds only `verdict`, after
`model_verdict` is kept, and never changes `final_score`).

| Path | n | mean \|new−old\| | mean \|old2−old\| | mean new−old | 0.55 crossings new / old2 | BUY in or out new / old2 | other path's key old / new / old2 | output tokens, mean (largest), old → new |
|---|---|---|---|---|---|---|---|---|
| automobile | 19 | 0.0068 | 0.0025 | +0.0031 | 0 / 0 | 1 / 0 | 0 / 0 / 0 | 1,573 (1,901) → 1,172 (1,485) |
| banking | 20 | 0.0051 | 0.0004 | +0.0001 | 0 / 0 | 1 / 1 | 1 / 0 / 1 | 1,450 (1,659) → 1,097 (1,268) |
| IT | 11 | 0.0044 | 0.0006 | −0.0016 | 0 / 0 | 0 / 0 | 0 / 0 / 0 | 1,383 (1,654) → 1,117 (1,402) |
| renewable | 4 | 0.0050 | 0.0050 | −0.0050 | 0 / 0 | 0 / 0 | 1 / 0 / 0 | 1,615 (1,717) → 1,286 (1,468) |
| generic | 20 | 0.0048 | 0.0028 | −0.0043 | 0 / 0 | 1 / 0 | 0 / 0 / 0 | 1,481 (1,758) → 1,116 (1,397) |
| **all** | **74** | **0.0054** | **0.0019** | **−0.0009** | **0 / 0** | **3 / 1** | **2 / 0 / 1** | **1,489 (1,901) → 1,134 (1,485)** |

No arm had a failed call or an unusable answer (B-123's fallback): 0 of 222.

**What it says** (n = 74; the bootstrap and the verdict table are in `analysis.txt`):

- **The score barely moves** [measured]. The new prompt moves `final_score` by 0.0054 on
  average, the model's own repeat by 0.0019. The excess is real but small (bootstrap 95%
  interval 0.0011 to 0.0061) and has no direction (mean −0.0009, interval −0.0036 to +0.0017).
  The largest single move is 0.050 (noise: 0.023). **No report crosses the 0.55 floor** in
  either arm, though 37 of the 74 sit within 0.05 of it.
- **A few verdicts move** [measured]. 5 of 74 change with the new prompt, all from NEUTRAL: 3 to
  BUY (automobile, banking, generic) and 2 to SELL (banking, generic). The repeat changes 1
  (banking, BUY to NEUTRAL). NEUTRAL falls from 44 (old) and 45 (old2) to 39. Too few to name a
  direction [inferred].
- **The wrong framing reaches the answer rarely** [measured]: 2 of 74 old answers name another
  path's dimension key (1 banking, 1 renewable), 1 of the repeat's, none of the new. MOD-3 found
  11 of 640 in production.
- **The answers are a quarter shorter** [measured]: 1,489 to 1,134 output tokens on average
  (−24%), the largest 1,901 to 1,485, further from the 2,048 cap at which an answer reads 0.5
  and NEUTRAL (B-123). The automobile path shrinks as much as the others, so the saving is the
  dropped repeat's, not the framing's [inferred].
- **Stored against `old`:** the stored `final_score` differs from the `old` arm by 0.0037 on
  average (0.0109 on automobile), the size of the noise: the replay rebuilds production's calls
  faithfully [inferred].

**For the decision.** The card held the change until this measure. It finds no harm: scores move
within a hundredth, nothing crosses the floor, no answer is unusable, and the few verdict changes
go both ways. The change removes the wrong framing (2 leaks in 74 to none) and a quarter of every
answer's tokens. `1024edf` goes to the fresh review unchanged; the story is `review_required`.

**For the reviewer.**

- `story/FIX-042` no longer merges cleanly with `main` (checked with `git merge-tree`): the
  generated map (`docs/architecture-map/TREES.md`, `atlas.html`, `index.html`, `model.json`) and
  `tools/architecture_map/model/curated/atlas/M3.yaml` conflict. `TECHNICAL_DESIGN.md`,
  `M3-research.md` and `M03-research.yaml` merge on their own. Resolve `M3.yaml`, then
  regenerate the map and rebuild both pages (HANDOFF's standing rules).
- FIX-043 (on `main`, `df6f9fa`) changed `unified_analyst.py`: a dimension with no data stays in
  the outputs, errored `no_data`, so the aggregator still writes it EXCLUDED. That is what this
  story's self-review assumed; `SECTOR_SPECS` is unchanged.
