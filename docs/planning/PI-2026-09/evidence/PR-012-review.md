# PR-012 — fresh-session review, stage 1: the bench

Autopilot `1207-1905-p8` (Opus 5.5, xhigh), 7 Dec 2026. **Fresh session**: it did not build the
bench (built by `1207-1723-p7`). Card: [PR-012](../stories/PR-012.md); receipt:
[PR-012-implementation.md](PR-012-implementation.md).

**Reviewed:** `story/PR-012` at `64517c5`, base `a517cff`; diff digest `b177e987432506fc`
(`git diff a517cff 64517c5 | sha256sum`, first 16), the receipt's, recomputed here. No drift.

**Verdict: accepted for stage 1** (the bench as built; nothing was run or spent). No critical or
high finding; stage 1's criteria are met. One medium and four low findings bind stage 2: the
card's "Routed input (PR-012 stage 1's fresh review)" lists them as R1 to R5, to be built with
tests before stage 2's collection, run and `decide`. Stage 2's own fresh review checks them.

## Contract checked

Same input for every model (one inputs file; `decide` refuses another digest). Prices read when
the run starts (`meta.json`). Each role uses production's own prompt, call settings and checks:

| Role | Model today | Production call | Bench call |
|---|---|---|---|
| explain | `advisor.narrate_model` | `explain._call_model`: 0.2, 400 tokens, 45 s, JSON mode, reasoning off, one try | same |
| events | `llm.model_bulk` | `classify._call_llm`: 0.1, 1800 tokens, client timeout 120 s, JSON mode, reasoning off, **client retries (2)** | same, **one try** (R3) |
| brief | `advisor.narrate_model` | `brief._call_narrator`: `llm.temperature`, 400 tokens, 45 s, JSON mode, reasoning off, one try, no system message | same |

"Shown" is production's own acceptance (the tests compare `draft_company` and `_narrate_brief`).
Events are replayed through `classify_items` itself. The sell rule the labels feed:
`advisor.case_broken_reasons`, one `negative`/`high` event from a source in `CASE_EVENT_SOURCES`
(NSE filings) sells a holding under `advisor.exit_rule: evidence` (config.yaml).

## Adversarial examples (fixtures: `analysis_data/pr012_review/rv_pr012.py`, ignored)

- **RV1, the rule on role (b).** 20 event sets, 45 labelled items. The bulk model ($0.091/$0.182
  per million, the cheapest) agrees on 31 (0.689), V4 Pro on 38 (0.844, the best; bar 0.760),
  V4.1 Flash on 35 (0.778). V4.1 Flash calls 3 non-routine filings "high negative" that the labels
  call medium; the others 0. `decide` chooses V4.1 Flash. Each of those NSE filings would sell a
  holding.
- **RV2, the collector's read.** A poisoned learned mapping (`ABB -> INFY.NS`) in the symbol
  cache: `events_inputs` (through `_identity_issue`) rewrites the cache file without it.
- **RV3, cost.** Explain: one model fails 10 of 20 calls, all outside the blind sheet's 10 inputs.
  It costs $0.0015 an answer against $0.0010, but $0.00075 "a call": equal scores, it wins.
- **RV4, zero quality.** Two brief models, no answer of either shown, no grounding violation:
  best 0, bar 0, the cheaper "qualifies" and wins.
- **RV5, FIX-021's T1.** Under the mutant (no `key_of_link.setdefault(link, key)`) the article
  is listed twice, under the code once: the new test catches it.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| F1 | medium (inference; decision path) | `scripts/role_bench.py` 373-412, `quality`/`decide` | Role (b)'s quality is exact agreement, blind to the error that sells: past the card's routine gate, a model with more false "high negative" labels than today's can win (RV1). The card left role (b)'s quality open; the owner's 24 Oct addition was about false high negatives. | **R1**, before `decide`: a role (b) model that has more false high negatives than the model in use does not qualify (the current model stays), with a test. |
| F2 | low | `scripts/role_bench_collect.py` 146, and the path through `feed._identity_issue`, `feed._nse_code` | BACKLOG B-41's guard is missing. `logging.disable(WARNING)` lets ERROR rows into production's `telemetry.db` once `core.discovery` is imported (`tracked_symbols` imports its shelf), and `resolve_identity` prunes a poisoned entry from `data/yf_symbol_cache.json` (RV2). The feed makes the same prune daily, so the effect is about nil, but the receipt says the collector writes nothing but the Serper counter, and the owner's word covers a read. | **R2**, before the collection: logging off at CRITICAL before the product imports; the prune switched off for the run, without changing resolution; a test that nothing is written. |
| F3 | low | `scripts/role_bench.py` 536-537 | Every role gets one try. Production's classifier keeps the client's 2 retries. A transient error loses a whole event set for one model: its high negatives count as missed. The receipt names it. | **R3**, before the run: events keep the client's retries; explain and brief stay at one try, as production. |
| F4 | low | `scripts/role_bench.py` 368 | Cost per call counts failed calls at $0, so a flaky model looks cheaper (RV3). | **R4**, before `decide`: cost per answered call. |
| F5 | low | `scripts/role_bench.py` 402-405 | A best quality of 0 lets every gated model qualify (RV4). | **R5**, before `decide`: a role whose best quality is 0 keeps today's model. |
| N1 | nit | receipt | FIX-021's file has 15 tests, not 16. The receipt does not state the documentation impact (`docs/PRODUCT_MAP.md`'s "Benches" line names only the two older benches). | Stage 2's records. |

**Observation for stage 2 (not a defect):** explain and brief share `advisor.narrate_model`, and
events read `llm.model_bulk`, which ten other modules also read (weekly, narrator, IPO, the
ingestor, the curator and others). A different pick for one role needs a setting of its own, not
a change to the shared one, or it moves roles the bench never measured.

None found on: the same-input check, the price read and the cap (one call can pass `--max-usd`,
at most 1,800 output tokens), the sanitized report (no model or input text, checked by its
test), the blind sheet (models hidden, fixed by its seed), the labelled-set check, hidden network
calls in tests (every answer is a fixed string; the collector's fetchers are stubbed).

## Commands and results

- Focused, in a detached worktree at `64517c5`: `pytest tests/unit/test_role_bench_pr012.py
  tests/unit/test_serper_redirect_fix021.py`: 69 passed (54 + 15), 6.7 s.
- Guards on that tree: `check_broad_except.py` OK, `check_deletions.py` OK,
  `tools/architecture_map/model/check.py`: the map matches the code.
- Fixtures RV1 to RV5: all reproduced (no network, no model).
- Full suite not run here: the implementer's guarded run on `64517c5` passed (9,502 passed). The
  merge adds only records, and the runner's pre-push suite runs on the commit it pushes.
- Not exercised: `run` against OpenRouter (it spends; stage 2), and the collector in production
  (stage 2, at the owner's word).

## Acceptance (stage 1)

- The bench lists every measure per model and role, and the rule's outcome: met (report).
- False and missed "high negative" per model, with the labelled set's digest: met.
- Hermetic suite passes with no network: met (implementer's run; focused here).
- Config matching the report, cost rates with as-of dates: stage 2.

**Decision: accepted** at `64517c5`, merged to `main`. `production_verification`: not started
(stage 2 changes config). Stage 2 waits for the owner's word "run the PR-012 bench" and starts
with R1 to R5.

# Stage 2: the run, the rule's choice and the settings

Autopilot `1210-1157-p8` (Opus 5.5, xhigh), 10 Dec 2026. **Fresh session**: it built none of stage 2
(built by `1208-2322-p7`, `1208-2333-p8`, `1209-0006-p9`, `1209-0528-p10`, `1210-0909-p5`, `1210-0916-p6`
and `1210-0923-p7`; receipt, "Stage 2").

**Reviewed:** `story/PR-012` at `5ccc4ae`, base `main` `cbd37db`. Digest of the story diff without the
planning records, recomputed here: `f7a53c48f2d1ba6e`, the receipt's. No drift. Merged to `main` as
`a6a0e83`; the merged tree differs from `5ccc4ae` only under `docs/planning`.

**Verdict: accepted.** No finding above low. Nothing was called, spent or read in production.

## Contract checked

- **The report follows from the raw answers.** Recomputed without `role_bench.py`: false high negatives
  5, 1, 3, 0 and missed 0, 1, 1, 1 (v4-flash, mimo, v4.1-flash, v4-pro), 153 labels; blind means 2.5,
  2.8, 3.3, 2.7 from the scores and the key. `config.yaml` holds the report's three choices.
- **Only the three roles move.** On `main`, every module but `classify.py` that read
  `LLM_MODEL_BULK` still does; only the three call sites and the bench read the two settings.
- **R1 to R5** of stage 1's review are built, each with a test that fails without it (below).
- **Cost rates** equal OpenRouter's public list, read again today, for the four models dated 10 Dec.
- **Rollback:** an empty `events.model` is the bulk tier, an empty `advisor.narrate_model` the
  reasoning tier (tested). Neither has an environment variable, so a rollback is a push, as for other
  settings of the file.

## Adversarial examples (fixture: `analysis_data/pr012_review2/test_rv2_pr012.py`, ignored; 7 pass)

- **From a filing to a sale.** A CFO's resignation filed 7 Dec 18:10, a holding held over 10 sessions.
  The chosen model answers "negative, high" and the bulk model the opposite: the event is stored on disk
  under the chosen model and the evidence rule EXITs. "Negative, medium" holds. The same "negative, high"
  on a news article holds. With the old wiring put back, two of the three fail.
- **Changing model mid-way.** A filing already typed by the old model is not typed or stored again.
- **A host that ignores JSON mode.** A fenced answer is read. One with words around it is a failed call,
  stores nothing and marks nothing as seen, so the next run asks again.
- **Mutants:** 21 (the wiring, the fallback, R1 to R5, the run's guard, the key in the rows, other inputs,
  the rates); the story's tests catch all 21.
- **The settings reload in a story test** leaves every setting of both modules as it was (checked: a
  reload that undid the suite's sandbox would reach later tests).

## The points the receipt asked to weigh

1. **The missed high negative: accepted.** It is the form filed beside the CFO's resignation; the model
   read the other filing, of the same day, as high and negative, so the exit rule would still have fired.
   Against today's model it has fewer false ones (3 for 5; the same three and two fewer) and reads 9 items as
   high where today's reads 21 and the labels say 5. All three false ones are management changes at
   one company. V4 Pro had none, but the card fixed "cheapest within 10%" before the run, and two true
   cases cannot rank models on misses. `PR-012-W1` reads every new one by eye.
2. **`provider.require_parameters`: not needed.** Today 3 of the model's 60 or so listed host entries do
   not list `response_format`, at 5 times the list price or more, and routing prefers the cheap ones. The
   bench's 60 calls were all valid JSON, and a bad answer is asked again (events) or replaced by words written by code.
3. **One vendor: accepted.** All three roles have a fallback that needs no model, or are asked again.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| S1 | nit | `docs/TECHNICAL_DESIGN.md`, the story table | Nine other finished stories still read "Open" or "Built" (SA-035, SA-036, SA-042, PR-008, PR-015, PR-037, FIX-017, FIX-033, FIX-034). Not this story's. | SA-031, the final consistency check |

None found on: grounding and the blind sheet, the labels made before any model output, hidden network
calls in the tests (fixed strings and a mock transport), the documents and the map against the code.

## Commands and results

- Focused, in a detached worktree at `5ccc4ae`: the role, bench, cost, PR-006, PR-007, PR-008 and PR-009
  files: 676 passed.
- Guards there: broad except, deletions, map, KT documents, watches, handoff size, whitespace: pass.
- Full suite on the merged tree: see "Acceptance" below.
- Not exercised: the new settings in production (the watch).

## Production watch

`PR-012-W1`, from Thu 17 Dec, deadline Mon 21 Dec (STATE has the check and the pass rule): the three
callers on the chosen model, at most 5% of the classifier's calls failed, three of four briefs in the
model's words, and no routine filing read as high and negative.

## Acceptance (stage 2)

- The report lists every measure per model and role and the rule's outcome, with the false and missed
  "high negative" and the labelled set's digest: met.
- Config matches the report; each cost rate carries its date: met.
- The hermetic suite passes with no network: met. Full suite (guarded) on
  the merged tree with these records: main step 9,812 passed, 5 skipped, 1 xfailed (peak anon 1,211 MB);
  browser step 62 passed (1,722 MB); verdict PASS. Only this line was written after it.
- The dated line for members is in `config/decision_changes.yaml` (11 Dec, the first window; correct it
  if the push is later).

**Decision: accepted** at `5ccc4ae`. `production_verification`: `pending_deployment`.

## Production read, 22 Dec 2026: PR-012-W1 (passed)

Pass. 11 to 22 Dec: 207 calls on the benched model (176 company filings, 16 briefs, 15 purchase sentences), 0 of 176 failed or malformed (limit 5%); briefs used the model's words on 8 of 8 weekdays in both books; 2 NSE events read high and negative, one director's resignation twice, not a routine filing. Finding B-317.

Read 22 Dec 2026 by a manual session (read-only, the owner's word); filed by autopilot 1222-1947-p5.
