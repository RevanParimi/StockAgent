# PR-012 — implementation receipt, stage 1: the bench

Autopilot `1207-1723-p7` (Opus 5.5, xhigh), 7 Dec 2026. Card: [PR-012](../stories/PR-012.md).

**Lane: decision path.** Role (b)'s model decides the labels company items get, and a "high"
plus "negative" NSE filing can sell a holding through PR-009's evidence rule; the card asks
for a fresh review. **Profit path:** sell (role (b)'s labels) and measure (what each role
costs). Code on `story/PR-012` (`64517c5`, base `a517cff`); diff digest `b177e987432506fc`
(`git diff a517cff 64517c5 | sha256sum`, first 16).

## Stages

The card's work needs the owner three times: to approve the run (it spends), to read
production for the inputs, and to score 10 explanations blind. So it is built in two stages,
each with its own fresh review:

1. **The bench (this phase, `review_required`).** Built and tested; nothing called, spent or
   read in production. Reviewed before it spends, so the review can still change what is
   measured.
2. **The run and its result**, at the owner's word ("run the PR-012 bench"): collect the
   inputs, a session that did not build the bench labels the event items **before any model
   output exists**, run, the owner scores the blind sheet, `decide`; then config per the
   report, cost rates refreshed with as-of dates, KT section 3, fresh review, merge.

## What was built

- `scripts/role_bench.py`: three roles, each with the **product's own prompt and checks**:
  - explain: `SYSTEM_TRADE` and `trade_prompt`, parsed by `_answer`, checked by
    `check_company_sentence`;
  - events: the classifier prompt, replayed through `classify_items` itself;
  - brief: `_PROMPT`, read as `_narrate_brief` reads it, checked by `_check_narration`.

  Measures per model and role: valid JSON (one object as returned), shown (production
  accepts it), grounding violations, banned-word rate, facts cited per answer, characters per
  answer, latency, cost at OpenRouter's prices read when the run starts (`meta.json`
  records them and the time). Events also: false, missed and routine "high negative" labels
  and agreement with the labelled set. `run` (spends; `--max-usd` required; refuses to start
  when a model has no OpenRouter price), `sheet` (the blind sheet and its key), `decide` (the
  sanitized report: measures only, no model or input text; refuses a labelled set short of
  the card's 40 items and 10 routine ones, and inputs whose digest differs from the run's).
- `scripts/role_bench_collect.py`: the inputs, read-only, where the records live: the newest
  20 purchases' company facts (`company_facts`, one per holding opened), the newest 20 stored
  briefs' facts (`_narration_facts`), and 20 event sets built as the feed builds them (NSE
  filings of 30 days; with `--news N`, the feed's own news search for the first N stocks).
  It calls no model and writes no store; its one write is the Serper quota counter, which each
  `--news` search bumps as every search does (`record_call("serper")`).
- FIX-021's routed **T1**: `test_an_article_without_its_link_then_with_it_twice_is_listed_once`.
  Under the reviewer's mutant (no `key_of_link.setdefault(link, key)`) the article is listed
  twice; under the code, once (checked by exec of the mutated function).
- Map: both scripts in M1.5 (LLM access); `model.json`, `TREES.md` and both pages rebuilt.

## Decisions taken (routine, listed for the owner)

- **Candidates:** the bulk, reasoning and fast tiers and DeepSeek V4 Pro (slug
  `deepseek/deepseek-v4-pro`, confirmed by the run's price read: no price, no run). GLM-5.3 is
  out: its reasoning cannot be switched off (config, 22 Oct), and every call site turns it off.
  A frontier ceiling only if the owner asks.
- **Quality per role.** The card fixes a blind score for explanations only. Events: agreement
  with the labelled set (after the card's zero-routine gate). Brief: the share of answers
  production would show. An explanation production would not show scores 1 (the lowest)
  without going on the sheet.
- **"Within 10% of the best"** is measured against the best model that passed the gates, so a
  model that invents numbers cannot set the bar. No model qualifies: the current one stays.
- **One answer per input per model**, with production's temperature, tokens and timeout; each
  input goes to every model before the next input (same input, same hour). One try per call.
- **Grounding for events** counts what production drops (an item not given, a figure of two or
  more digits the item lacks) and, in stored sentences, one-digit figures and number words the
  item lacks, which the classifier lets through.
- **Inputs and outputs stay under `analysis_data/pr012/`** (ignored); the report carries their
  digests, never their text.

## Tests

`tests/unit/test_role_bench_pr012.py`, 54 tests, no network: invented figures, number and
ratio words, banned words, fences, a missing warning sign; **"shown" equals production's own
acceptance** for 7 explanation answers (`draft_company`) and 6 brief answers (`_narrate_brief`);
the prompts equal the ones production sends (captured from `draft_company`, `classify_items`
and `_narrate_brief`); label counts (routine, false, missed, unrelated, a broken answer); the
rule (margin edge, failed calls, the routine gate, no qualifier, the blind score); the blind
sheet hides models and is fixed by its seed; scores off the scale raise; the labelled-set
check; the collector's selection; `sheet` then `decide` on a recorded run prints no text.
FIX-021's file: 16 pass. Full suite (guarded) on `64517c5`: PASS, 9,502 passed, 5 skipped, 1 xfailed (532 s, peak anon 1,506 MB); browser step 62 passed (1,151 s, peak 2,064 MB). Guards: broad-except, deletions, handoff
size, watches, KT docs, map check: pass.

## For the fresh review

The card's hard review: same input for every model (one inputs file, its digest checked by
`decide`); prices on the bench date (`meta.json`); a model winning by verbosity (characters and
facts per answer in the report). Also: does any score differ from what production shows or
stores; can `run` spend past its cap by more than one call (it checks before each call); does
the collector write anything beyond the Serper counter.

**Self-review notes for the reviewer.** `run` makes one try per call (`max_retries=0`), as the
explanation and brief calls do; production's event call keeps the client's retries, so a
transient error costs the bench model an answer that production might have retried (it shows
as an error in the report, not as a wrong label). A collector read that fails stops the
collection with a traceback; it is run once, by hand, and run again.

## Stage 2 at the owner's word (estimate)

240 calls (60 inputs, 4 models): about $0.50 at 7 Dec list prices, capped at $3; up to 20
Serper searches for news. Commands (production first, then here):

    railway ssh "cd /app && python scripts/role_bench_collect.py --user primary --news 20" > analysis_data/pr012/inputs.json
    python scripts/role_bench.py run --inputs analysis_data/pr012/inputs.json --max-usd 3
    python scripts/role_bench.py sheet --run analysis_data/pr012/run-<stamp>
    python scripts/role_bench.py decide --run ... --labels analysis_data/pr012/labels.json --scores ...

Not accepted: stage 1 awaits its fresh-session review (AGENTS.md step 4, decision path).

## The owner's word (8 Dec 2026)

**"run the PR-012 bench"** (CLAUDE.md section 9, given 8 Dec; about $0.50, capped at $3), by the
card's rules: stage 2 starts with R1 to R5 on `story/PR-012`, then the collection, labels by a
session that did not build the bench, and the run. The owner's blind scoring of the 10
explanations stays the owner's step. Recorded by autopilot `1208-0908-p1`; PR-012 is `todo`.
