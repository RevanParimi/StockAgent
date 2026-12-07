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
