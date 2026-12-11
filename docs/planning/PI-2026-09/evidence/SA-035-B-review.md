# SA-035 step B — fresh-session review receipt

**Story:** [SA-035](../stories/SA-035.md), surface LLM and search provider credit exhaustion;
**step B** of the split in STATE (`sequencing_note`): classify provider failures at the one
client factory (auth, credits including the in-flight and "can only afford" forms, rate_limit,
network, invalid_output, other); one labelled line per failure; class and status persisted with
the call in `llm_calls` (additive migration); the deep dive's failed calls recorded; the first
credits failure of a day alerted at once naming step A's latest reading, deduplicated; an
interleaved success/failure sequence still alerts; the ThesisReviewer's truncated JSON counted as
`invalid_output`. Lane: **decision path, in doubt** (STATE `review_lane`: the change sits in the
transport of every model call). Implementation receipt:
[SA-035-B-implementation.md](SA-035-B-implementation.md).

**Verdict: ACCEPTED** for revision `70fc0de`, merged into `main` as `482645a`. No critical, high
or medium finding; two low (L1, L2), written to [BACKLOG](../BACKLOG.md) as B-85 and B-86.
SA-035 stays open for step C (Serper's credits, light).

## Review context

- **Fresh session:** autopilot `1129-0944-p5`, code-server, Opus 5.5 at xhigh, Sun 29 Nov 2026
  from about 09:44 IST. It did not write the code; it read the card, the split, the
  implementation receipt and the diff, not the implementing chat.
- **Production:** nothing read, run or sent. No model, search or paid call. Public pages read
  through the fetch tool: OpenRouter's "Errors and Debugging"
  (`openrouter.ai/docs/api/reference/errors-and-debugging`, about 80% read verbatim, the tail
  summarized) and "Limits" (`openrouter.ai/docs/api-reference/limits`, in full).

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/SA-035` | `70fc0de`, two commits on `0879f0d` | `70fc0de`; `26b1553`, `70fc0de` |
| `git diff 0879f0d 70fc0de \| sha256sum` | `5f677d37…25f0` (26 files, +1,889 −137) | same |
| `kt_manifest.py verify SA-035-B-manifest.json --rev 70fc0de` | review input `678bde62…0b0d`, 0 mismatches | 26 files, mismatches [], `678bde62…0b0d` |
| Drift since | `main` = `11468d7` (records only) | the merge `482645a` holds each of the 26 files byte-identical to `70fc0de` (git blobs compared); it differs from `70fc0de` only by `11468d7`'s five record files |

## The contract checked

1. **What a caller gets is unchanged.** `observe_sync`/`observe_async`
   (`services/clients/llm_failures.py:370-403`) return the SDK's own answer object or re-raise
   the SDK's own exception object (a bare `raise`); every step of the observer is inside its own
   `try` (`_after_exception`, `_after_response`, `note_failure`, `_feed_streak`), and a
   `CancelledError` (a `BaseException`) passes untouched. The three pipeline sites that now log a
   failure (`unified_analyst.py:397`, `signal_aggregator.py:178`, `base_orchestrator.py:551`)
   call `run_logger.log_llm_call`, whose every step is guarded (`failure_fields`, `_append` now
   making its folder inside its guard, the SQLite mirror), then re-raise the same exception into
   the same handler as before. R1 and R8 compare the outcome with the plain SDK client's.
2. **The classes** (`class_for`, `:169`) against OpenRouter's pages: 402 credits (the in-flight
   form, `weight_exceeds_budget`, `openrouter_key_limit`); 403 credits when it names a
   `limit_source` (the pages list a spent key limit under 402 and under 403, and workspace and
   guardrail budgets under 403: both are credits here); 403 moderation (`reasons`,
   `flagged_input`) other; 401 auth; 429 rate_limit; 408/504 network; 5xx other; an error in a
   200 body by its code (the pages: "a `200 OK` whose JSON body holds only an `error` object and
   no `choices`", or `finish_reason: "error"` with partial content). One gap, L2. The "can only
   afford" text is on neither page (it is September's log, as the card says); a 402 is credits
   whatever its text.
3. **One labelled line** per failed call, ERROR for credits and auth; the provider's message
   redacted (the configured key, `sk-…`, `Bearer …`) and cut to 200 characters.
4. **The row:** `error_class` and `status_code`, declared for a fresh database and added by
   `_migrate`; NULL on a success; the INSERT falls back to the old columns when the ALTER lost the
   lock. The class is kept per thread and per asyncio task (`ContextVar`), cleared when each call
   starts and forgotten at each record.
5. **The streak** is fed once per model call by the observer; `record_llm_call` no longer feeds
   it. Every production model call goes through the factory (`git grep` finds no other `OpenAI(`
   construction; the one direct OpenRouter POST, `search_shadow.py:335`, the bench's search tool,
   never fed the streak or recorded a row). No `.parse`, Responses-API or legacy-completions call
   exists that would bypass the wrapped `create`.
6. **The credits alert:** once per IST day (the process's guard, the state file's date under
   `_state_lock`, the alerts layer's date-and-kind dedupe), on its own daemon thread, to the owner
   only (`emit_owner_alerts`, FIX-008), naming the model, the status, where and the last
   `budget_readings` row (newest first: `log_store.budget_reading_rows` orders `ts DESC, id
   DESC`). The card's "Hard review": the read never blocks the call (R4: the async refusal
   returned in under 1 s, the event loop ticked 20 of 20 times, while delivery was held); a dark
   reading says "balance unknown, not $0"; the text says what to do (add credits at
   openrouter.ai/settings/credits, or raise the key's limit at openrouter.ai/settings/keys).
7. **The ThesisReviewer:** `_unreadable_json` uses the same fence-stripping and `json.loads` as
   `_parse`, so the row says `invalid_output` exactly when the review falls back to its safe
   default; the content returned is unchanged (R8).
8. **Nothing bought, sold, sized or graded reads the new columns, lines or alert.** `llm_calls`
   is read only by cost analytics (`log_store.py:52`, seven days' cost by model; `:597`, cost by
   user and day). The streak and the credits alert only alert.
9. **Locks:** `_state_lock` (ops alerts) is taken only around state-file reads and writes; a
   WARNING logged inside it goes to `app_logs` through `log_store._lock`, and no code holds
   `log_store._lock` while taking `_state_lock`: one order only, no deadlock. The streak's alert
   is sent after the lock is released.

## Adversarial trace: a deep-dive fan-out on a low balance (reviewer case R1)

**Input:** eight automobile deep dives (`UnifiedAnalyst.run`) on a pool of three threads, as the
orchestrator's fan-out runs them; the provider answers 402 "requires more credits, or fewer
max_tokens … can only afford 911" for TATAMOTORS, EICHERMOT and TVSMOTOR, and an ordinary answer
for the other five.

1. `_call_llm` (`unified_analyst.py:493`) calls `chat.completions.create` on an
   `ObservedOpenAI` (`llm_client.py:117`). `create_observed` clears the thread's last failure;
   the SDK raises `APIStatusError` 402.
2. `_after_exception` → `classify_exception` → `LLMFailure(credits, 402, status, <redacted
   message>)` → `note_failure`: the `ContextVar` keeps it; one ERROR line `[llm] CREDITS
   class=credits status=402 where=status model=…`; the streak +1 under `_state_lock`;
   `alert_llm_credits`: the first refusal sets the day in the process and the state file and
   starts one thread; the second and third return at the process guard. The same exception is
   re-raised.
3. `_call_llm` catches `APIError` and breaks (a 402 is not retried, as before) and raises
   `ModelCallFailed`; `run`'s new `except` calls `run_logger.log_llm_call(error=…)`;
   `failure_fields` takes the thread's failure: the JSONL line and the `llm_calls` row carry
   `credits`, 402. The exception goes on to `run`'s handler: `{}`, `_last_failure` "the model call
   failed after 3 attempts (APIStatusError)", the same as before step B.
4. **Consumers:** the orchestrator receives `{}` and the CLEAN-005 reason as it did; R1 runs the
   same eight dives with the plain SDK client on the same transport and compares each ticker's
   output and reason: identical. The five successes are rows with no class; the owner received
   one `llm_credits_refused`; three CREDITS lines; no key in any record. Threads were reused
   across tickers, so a later success on a thread that had a refusal stored no class (cleared at
   the call's start).

Then the same body-form refusal through the other kind of caller (R6): L1.

## Findings

| # | Severity | Where | Trigger | Observed / expected | Impact | Fixture | Disposition |
|---|---|---|---|---|---|---|---|
| L1 | Low (pre-existing; not made worse) | the twelve callers that record a success right after `create` returns and read `choices` afterwards: `core/delivery/brief.py:1266`, `core/discovery/bare_judge.py:146`, `core/events/classify.py:119`, `core/intelligence/prompt_enhancer/enhancer.py:441`, `core/intelligence/rl/agents/dossier_curator.py:172`, `event_ingestor.py:203`, `question_researcher.py:154`, `core/intelligence/rl/algorithms/price_interpolator.py:399`, `core/intelligence/rl/workflows/preopen_check.py:86`, `core/portfolio/cases.py:552`, `explain.py:138`, `services/background/macro_news_fetcher.py:417`; and the chat's `_chat_completion` (`services/api/routes/ui_data.py:3394`) | OpenRouter's error after generation started, as an HTTP 200 whose body holds only `error` | The line (`[llm] CREDITS … where=body`), the streak and the credits alert happen, but the row is `success` 1 with no class; the caller then raises on `choices[0]` as before. Expected (the card): the class and status persisted with the call. The ticker resolution logs its success only when `usage` is set, so the same answer leaves it no row. The deep dive, the aggregator, the thesis review, the IPO steps, the weekly review and the narrator read the answer first and store the failure | Telemetry only: `llm_calls` undercounts this form, and `SA-035-W2`'s pass rule cannot see it. Nothing decided reads the row; the owner is still told | R6 (`core/events/classify.py::_call_llm`) | BACKLOG B-85 |
| L2 | Low | `services/clients/llm_failures.py:180-185` (`class_for`, the 403 branch) | A 403 from OpenRouter's guardrails that blocks a prompt (its pages show one with `metadata.patterns`, a prompt-injection block); no `limit_source`, no `reasons` | Class `auth`, an ERROR line ending "check OPENROUTER_API_KEY: the key is missing, wrong or disabled". Expected: `other`, a request refused for its content, as a moderation 403 is | One misleading line and its advice; no alert at once (auth alerts only through the streak); nothing decided changes. Whether a guardrail is set on the production key is not known | R5, case "403 guardrail prompt-injection block" | BACKLOG B-86 |

No other finding. Checked and not a finding: the thread-reuse question (a pool thread's kept
failure borrowed by a later task's record): every production record of a failure follows its own
`create`, which clears it, so a borrow needs an unrecorded failure followed by a record without a
call, which no caller does; the `asyncio.wait_for` question in the implementation receipt holds on
Python 3.11 (production's image and CI), since no caller wraps `create` in its own task; the
receipt's B-84 (a partial choice handed back) is unchanged and already in BACKLOG.

## Tests and checks run

- **Focused, on `70fc0de`:** the new file, step A's, the signal aggregator, PR-047, phase-0
  contract, FIX-008, ops alerts, the LLM client, LLM telemetry (two files), log store, run summary
  mirror, CLEAN-005, chat hardening, Atlas telemetry user, the atomic-write files, the thesis
  reviewer, the orchestrator integration and unified branch, FIX-002's managed resolution, the
  macro fetcher and delivery alerts: **515 passed** (23.5 s).
- **Reviewer cases** `analysis_data/sa035/review/test_reviewer_sa035b.py` (19; real SDK on a mock
  transport, real SQLite, a fake owner entry point): **18 passed, 1 failed as L2**, three runs
  alike. R1 the fan-out above; R2 16 threads × 25 refused calls: a streak of exactly 400 and one
  streak alert; R3 20 simultaneous 402s: one credits dispatch (and, 20 in a row, one streak
  alert); R4 the async refusal returns at once with delivery held; R5 ten cases from the pages; R6
  L1; R7 a copy of a copy is observed once (one line, one count); R8 three thesis answers give the
  plain client's review.
- **Reviewer mutants** `analysis_data/sa035/review/mutants_review.py`, against the implementer's
  test file (and R2 for the lock): **10 of 10 caught**, none of them among the implementer's 14: a
  success row keeping the observer's class; the streak's lock removed; the deep dive's failure
  recorded as a success; a body failure also counted as a success; the async call not clearing
  at its start; Bearer tokens not redacted; auth alerting at once; the alert reading the oldest
  balance row; a body error's code ignored; a `with_options` copy unobserved. Each file restored;
  `git status` clean afterwards.
- **On the baseline `0879f0d`** (a detached worktree, removed afterwards): the implementer's
  probe `analysis_data/sa035/b/test_baseline_probe_sa035b.py`: **4 of 4 fail** there, each for
  its defect, and 4 of 4 pass on `70fc0de`.
- **Guards on `70fc0de`:** `check_broad_except.py` OK (134 grandfathered); the map's `check.py`
  match; `check_kt_docs.py` errors []; `check_watches.py` 42 open, each with its row. The merge
  was checked again with the records (below).
- **Python:** `.stockai` 3.13.5 here; production's image and CI run 3.11. Each changed file was
  parsed with `ast.parse(feature_version=(3, 11))`: no newer syntax. CI reads 3.11 after the push.
- **Not exercised:** a real provider (never provoked: guide 12-P); streaming (no caller streams);
  two processes racing for the day's first alert (the receipt accepts at most two a day); the
  full suite on the merge (it runs before the push; the implementer's full suite passed on
  `70fc0de`, whose files the merge holds unchanged).

## Documents

KT section 10's "Model call failures", its operator-notice and planned lists, section 4's note,
`CODEBASE.md`, `PRODUCT_MAP.md` and the map's M1.5/M12.3 match the code. Guide 12-P said each
failed call's row has its class and status; with the records its expected result now says that a
body error at a caller that records first is stored as a success (B-85), and its status reads
accepted.

## Acceptance checklist

| Criterion (card and split) | Verdict |
|---|---|
| Failures classified: auth (401), credits (402, "can only afford", in-flight), rate limit (429), network, other; invalid_output | Met (L2 one 403 kind mislabelled) |
| One clearly labelled line per class | Met |
| Class and status persisted with the call (additive migration) | Met for every failure the caller records as one; L1 for the body form at record-first callers (pre-existing, telemetry only) |
| The deep dive's failed calls recorded | Met |
| First credits failure of a day alerts at once, names the balance, deduplicated | Met |
| An interleaved success/failure sequence still alerts | Met |
| No key or token logged | Met |
| A balance read never blocks or slows the pipeline; unknown never $0; the text says what to do | Met |

## Production

`SA-035-W2` is added with this acceptance (STATE `pending_production_checks`, `config/
milestones.yaml`): read-only, from the deploy that carries `482645a` (the next window's push),
after 7 days, deadline a week later; the implementation receipt's command and pass rule, and a
`where=body` line whose call stored a success is B-85's (and B-84's) trigger, not a fail. A real
refusal is never provoked. Production verification stays `pending_deployment`.

## Decision

**ACCEPTED**, `70fc0de`, merged as `482645a`. L1 to BACKLOG B-85, L2 to B-86. SA-035 back to
`todo` for step C (light). Not pushed (10:00 IST, outside the window): the next window, 00:10
IST Mon 30 Nov (not 03:00–04:00), after the full suite on the commit pushed.

## `SA-035-W2`: passed, 11 Dec 2026

Read 11 Dec 2026 06:13 IST (autopilot 1211-0611-p7b, read-only at the owner's standing word, CLAUDE.md section 9), all rows since the deploy (30 Nov 15:43 IST): 3,531 model calls, 30 failed, every failed row classed (invalid_output, status none), no success row with a class; 30 [llm] lines, all invalid_output at where=output, none with a key; 0 'NOT observed' lines; no credits row, so no llm_credits_refused alert is expected, and none was sent. PASSED.

Probes and raw output: `analysis_data/watches_20261211/` on the code-server (ignored).
