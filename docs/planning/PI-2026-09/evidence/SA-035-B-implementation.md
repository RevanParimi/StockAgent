# SA-035 step B — implementation receipt

**Story:** [SA-035](../stories/SA-035.md), surface LLM and search provider credit exhaustion.
**Step B** of the split in STATE (`sequencing_note`): classify provider failures at the one client
factory (auth, credits including the in-flight and "can only afford" forms, rate_limit, network,
invalid_output, other); one labelled log line per failure; class and status persisted with the
call in `llm_calls` (additive migration); the deep dive's failed calls recorded; the first credits
failure of a day alerted at once naming step A's latest reading, deduplicated; an interleaved
success/failure sequence still alerts; the ThesisReviewer's truncated JSON counted as
`invalid_output`. Step A (the daily balance read) is accepted ([SA-035-A.md](SA-035-A.md)).
Profit-path step: **invest**, with hold and sell: every analysis, review and trade needs model
calls, and a balance running low stops them call by call, large ones first, without a word to the
owner (September: $0.97 left, 402s for large requests, small ones succeeding, no alert).

**Lane: decision path, in doubt** (STATE `review_lane`): the change sits in the transport of every
model call, the deep dive's, the aggregator's and the advisor-tail's included, so a mistake there
could stop or change a trading day's decisions. What is bought, sold, sized or graded is meant to
be unchanged; the fresh review is how that is shown. **Status after this phase:
`review_required`.** The next fresh conversation performs the hard review from `REVIEW.md`; this
phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1129-0832-p4`, code-server, Opus 5.5 at xhigh, Sun 29 Nov 2026
  from about 08:33 IST). Baseline **`0879f0d`** (`main` with the in-progress record; `origin/main`
  = `6315c4e`, CI green, run 46206560062). **Revision for review: `70fc0de`** on `story/SA-035`
  (local only, two commits: `26b1553` the code, tests and documents; `70fc0de` the KT header's
  revision). Only a fresh review's acceptance merges it into `main`. (A first pair, `45f7d5c` and
  `28c113d`, failed the full suite once and was rebuilt as these two; see "Tests".)
- **Production:** nothing read, pushed, deployed, run or sent. No model, search or paid call:
  every call in the tests goes through the real OpenAI SDK (`openai==2.32.0`, pinned) over an
  httpx `MockTransport`.
- **OpenRouter's documented errors** (read 29 Nov through the fetch tool, the "Errors and
  Debugging" and "Limits" pages): body `{"error": {"code", "message", "metadata"}}`; 401 invalid
  credentials; 402 insufficient credits, including the in-flight budget (`metadata.reason`
  `in_flight_budget_exhausted`, `limit_source` `openrouter_in_flight_budget`, maybe a
  `Retry-After`); a spent key limit or workspace or guardrail budget is a **403** naming its
  `limit_source` (the pages also list `openrouter_key_limit` under 402: they disagree, so both
  are credits); 403 otherwise permission or moderation (`reasons`, `flagged_input`); 408 timeout;
  429 rate limit; 502 model down; 503 no provider. **After generation starts, the status stays
  200 and the error is in the body**: non-streaming, a body with only `error` and no choices, or
  a choice with `finish_reason` `"error"` and its own `error`. The "can only afford" text is the
  card's (September's log), not on those pages.
- **The SDK, measured** (probe on the mock transport): a 402 raises `APIStatusError` with
  `.body` the inner error object; a 403 `PermissionDeniedError`; a 200 with only `error` returns a
  `ChatCompletion` with `choices=None` and the error in `model_extra` (the caller then fails on
  `choices[0]` with a `TypeError`); a choice ending in error keeps its partial content;
  `chat.completions` is cached on the client; `with_options` builds a copy with the instance's
  own class.

## What changed [code]

1. **The observer** (`services/clients/llm_failures.py`, new). `observe_sync` and
   `observe_async` wrap `chat.completions.create`: each call clears the thread's or task's last
   failure, then on an exception classifies it (`classify_exception`) and re-raises **the same
   exception**; on an answer reads its body (`classify_response`, a `ChatCompletion` only) and
   returns **the same answer**. A failure: kept in a `ContextVar` for the caller's row, one
   labelled line, the streak fed with a failure, and for credits `alert_llm_credits`. An answer
   with no failure feeds the streak a success. Every step is guarded: an error inside the
   observer is logged at DEBUG and never replaces the provider's exception or the answer.
2. **The classes** (`class_for`): 402 credits; 401 auth; 429 rate_limit; 403 credits when it
   names a `limit_source` or its message speaks of credits, a key limit, a budget or a spend
   limit, other when it is a moderation refusal, auth otherwise; 408 and 504 network; any other
   status credits when it names a `limit_source` or its message says the credits ran out ("can
   only afford", "requires more credits", "insufficient credits", "add credits"...), else other.
   No answer (`APITimeoutError`, `APIConnectionError`, `TimeoutError`, `ConnectionError`) is
   network; `APIResponseValidationError` and a `JSONDecodeError` invalid_output; anything else
   other, by its class name only. An error in a 200 body takes its code's class (`where=body`);
   an answer with no choices, or a choice that ended in error without one, is other.
3. **One labelled line per failed call**, ERROR for credits and auth, WARNING otherwise:
   `[llm] CREDITS class=credits status=402 where=status model=qwen/qwen3.7-max: This request
   requires more credits, or fewer max_tokens. You requested up to 4096 tokens, but can only
   afford 1312. ... (add credits at openrouter.ai/settings/credits, or raise this key's limit at
   openrouter.ai/settings/keys)`. The lower-case `class=` keeps each class its own error-backlog
   issue (SA-011's template masks unknown upper-case words to `<sym>`). The provider's message is
   redacted (the configured key, any `sk-...`, any `Bearer ...`) and cut to 200 characters.
4. **The factory** (`services/clients/llm_client.py`): `ObservedOpenAI` and `ObservedAsyncOpenAI`
   (subclasses of the SDK's clients) install the observer in `__init__`, so a `with_options` copy
   (`brief.py`, `explain.py`) is observed too; should the install fail (a later SDK), the client
   still works, unobserved, with a WARNING "model calls NOT observed". `get_llm_client` and
   `get_async_llm_client` return them, with the same key, URL and timeout as before.
   **`FeedbackAgent`** built its own `OpenAI(...)` with the same three settings; it now takes
   `get_llm_client()`.
5. **The row.** `llm_calls` gains `error_class TEXT` and `status_code INTEGER`: declared for a
   fresh database, added to an existing one by `_migrate` (nullable; old rows NULL). When the
   ALTER lost the lock to the other worker, the INSERT falls back to the old columns, so the row
   is still written. `record_llm_call` and `run_logger.log_llm_call` take `error_class` and
   `status_code` (keyword); `failure_fields` decides what is stored: a success neither (whatever
   is passed); a failure the caller's class (an unknown name becomes other), else the observer's
   failure for this call if under 2 minutes old, else other with no status. The kept failure is
   forgotten at each record, so one failure names one row. Both JSONL lines (`outputs/llm_log/`,
   `data/logs/agent_calls.jsonl`) carry the two fields.
6. **Failed calls recorded where they were not:** the deep dive (`UnifiedAnalyst.run`) logs a row
   for `ModelCallFailed` (0 tokens, its CLEAN-005 reason as the error) and re-raises into its own
   handler, so it still returns `{}` with the same `_last_failure`; the aggregator
   (`SignalAggregator.run`) and the ticker resolution (`_resolve_ticker`'s `_llm_call`) log a row
   and re-raise the same exception, so the resolution still falls back to the typed text and the
   aggregator's caller sees the same error. `run_logger._append` now makes its folder inside its
   own guard (a failing `mkdir` raised before; inside those `except` blocks it would have replaced
   the provider's exception).
7. **The streak** (`record_llm_result`): fed by the observer, once per model call, and no longer
   by `record_llm_call`. Its read-modify-write of `data/ops_alerts_state.json` holds a lock (the
   deep dives run on many threads), and its alert is sent after the lock is released. Text,
   threshold (10) and throttle (6 h) unchanged.
8. **The credits alert** (`core/delivery/ops_alerts.py`, `alert_llm_credits`): at the first credits
   failure of an IST day, one critical owner notice (`emit_owner_alerts`, FIX-008), kind
   `llm_credits_refused`, title "OpenRouter credits", sent on its own daemon thread so the refused
   call returns to its caller at once. The headline names the model, the status, where (`in the
   answer's body`), the provider's reason, the IST time and the last balance reading from step A
   (`budget_readings`, read through `log_store`, not through step A's reader module: step A's
   rule that nothing on a model call's path imports the balance reader holds): "$0.42 left of
   the key's $20.00 limit", "the key has no limit set, so what
   is left is unknown", "The last balance read failed (06:25 IST 2 Dec), timeout: balance unknown,
   not $0. The last good reading (06:25 IST 1 Dec) had $1.75 left.", "No balance reading yet".
   The next step says where to add credits or raise the limit. Later failures that day send
   nothing: the process remembers the day, `llm_credits_alert_date` in the state file tells the
   other worker (and a restarted one), and the alerts layer's date-and-kind dedupe is the last
   guard.
9. **The ThesisReviewer** (`_call_llm`): an answer `_parse` cannot read as JSON is recorded as a
   failed call of class `invalid_output` with its tokens, with one labelled line naming the
   caller and the `finish_reason`; the content returned, and so the review (the safe default), is
   unchanged, and the streak is not touched (the provider did not fail). An answer with no
   choices (the 200-with-error form) is recorded as a failed call, of the observer's class, where
   before it was recorded as a success and then raised.

## Decisions (routine choices taken; the reviewer may differ)

| Choice | Taken | Why |
|---|---|---|
| Where to classify | At the factory, by wrapping `chat.completions.create` in client subclasses | One place every call passes, after the SDK's own retries (one outcome per call); copies inherit the class; no edit to the 25 call sites' control flow. An httpx event hook would see each retry and no timeouts |
| Change what callers get? | **No**: same exception, same answer, an observer error swallowed | The decision path's safety: a mistake in monitoring must not change a trading decision. A 200 whose choice ended in error with partial content is still handed back as before (B-84, below) |
| Hand the class to the caller's row | A `ContextVar`, cleared when each call starts, read within 2 minutes, forgotten at each record | No call site has to pass the exception; per thread and per asyncio task, so concurrent deep dives do not mix; a stale or earlier failure is never borrowed (tests) |
| The streak | Fed by the observer, once per call; removed from `record_llm_call` | Counted once whoever records (a caller that records its failure would otherwise count it twice); the deep dive's calls now count; a caller's own parse failure is not the provider failing |
| A spent key limit, 403 | credits | OpenRouter's pages say a spent key limit or budget is rejected with a 403 naming `limit_source`; as auth, the owner would be told to check the key instead of the balance |
| Moderation 403 | other | One request refused for its content, not the key |
| 5xx | other | The provider is down; nothing on this side's network |
| The alert's thread | Its own daemon thread | Push and SMTP are synchronous; a credits failure inside the 16:30 review must not wait on them. The streak's alert stays inline as before (at most once in 6 h, when every call is failing) |
| Once a day | The IST day, as step A's notices | The owner's day; a refusal at 23:59 and one at 00:01 IST are two days (test) |
| A failed delivery | Not retried that day | A retry on every refusal would start a thread per call; the alerts layer logs the undelivered notice at WARNING (an operations-backlog issue), and the `[llm] CREDITS` lines go on |
| The deep dive's retries | One row per logical call (its last attempt's class), one streak count and one line per attempt | Rows match the successes (one per call); the streak and the lines are about the provider |
| A config switch | None; rollback is a revert | The class columns are additive and NULL-safe; the alert is at most daily; a switch in `config.yaml` needs a deploy anyway |
| Upper-case label and lower-case class | Both in the line | The card's `[llm] CREDITS`, and distinct backlog issues |

## Tests

- **New: `tests/unit/test_llm_failures_sa035b.py`** (65 tests). Expected values are written out
  by hand from OpenRouter's pages, the card and the sequencing note; calls go through the real SDK
  on a mock transport; telemetry is a real SQLite file in the test's folder.
  - The class of 17 HTTP errors (402 four ways, including a bare "Payment Required"; 403 four
    ways; 401, 429, 408, 504, 400 two ways, 404, 502, 503), and for each: the **same exception
    class, status and body as the plain SDK client**, one labelled line, its level. The in-flight
    reason kept. Three transport errors are network with no status. A 200 with only `error`
    returned identical to the plain client's, classified credits in the body; a choice ending in
    error returned with its partial content, classified by its code; an ordinary answer no
    failure and no line; only a chat completion inspected.
  - The observer never changes the outcome: a classifier that raises, a body reader that raises
    and an alert that raises leave the provider's exception or the answer intact. The factory's
    sync and async clients and a `with_options` copy are observed; an SDK that refuses the wrap
    still gives a working client and says so; the feedback agent's client is observed. Async: the
    awaiting caller sees the class; a cancelled call is no failure.
  - No key, when the provider's message echoes it and a `Bearer` header: not in any log line,
    `llm_calls` row, JSONL line or alert.
  - The row: four callers' outcomes (credits 402, rate_limit 429, network none, success) stored as
    such; a success stores no class even when given one; the caller's class wins, an unknown one
    is other; a failure the observer did not see is other; an earlier call's failure and one over
    2 minutes old are never borrowed; one failure names one row; an existing database gains the two
    columns and keeps its rows; a migration that lost the lock still writes the row.
  - The deep dive's failed call is a row (`unified_analyst:MARUTI`, credits, 402, in both stores)
    and it still returns `{}` with its CLEAN-005 reason; the aggregator's (auth, 401) with its
    exception unchanged; the resolution's (network) with its fallback query unchanged.
  - The streak: ten refused calls whose caller also records each is a streak of ten, the alert at
    the tenth (not the fifth); the deep dive's three attempts count three; a success resets it.
    **September's pattern**: 12 calls alternating 4,096 tokens (402 "can only afford") and 300
    (200): one credits alert, at the first refusal, while the streak never passes 1.
  - The alert: its headline written out for an ok reading; dark (unknown, never $0, the error
    class), dark with the last good reading, no limit, no reading; a body refusal names where and
    why; once per IST day and again after IST midnight (18:29 and 18:31 UTC); another worker's
    alert counts; a restarted worker does not alert again; **the refused call returns in under 2 s
    while delivery is held**, and delivery happens on another thread; other classes never alert at
    once.
  - The ThesisReviewer: a truncated JSON answer (`finish_reason` length) is a failed row of class
    invalid_output with its 250 and 300 tokens, one labelled line naming the caller and the finish
    reason, the streak untouched, and the review the same safe default; a fenced valid answer is a
    success and is read; a 200 with only an error is a failed row (credits, 402), not a success.
- **Changed tests (seams, not expectations):** the factory now builds `ObservedOpenAI`, so seven
  patches in `test_signal_aggregator.py`, two in `test_model_verdict_pr047.py` and four in
  `test_phase0_llm_migration.py` patch `services.clients.llm_client.ObservedOpenAI`; the feedback
  agent's contract test patches the same seam (it takes the factory's client);
  `test_llm_telemetry_coverage.py`'s fake `record_llm_call` accepts keywords. FIX-008's
  owner-only test gains the credits alert as an operator caller (through the real alerts layer to
  the transports: the owner's devices and mailbox once, the member nothing) and its site
  (`ops_alerts.py::_send_credits_alert`). The map's logic test: M1.5 left the list of plain parts.
- **Mutants** (one exact replacement at a time, each asserted to occur once, the file restored;
  the new test file): **14 of 14 caught**: 402 not credits (caught only after the bare-402 case
  was added: the first run's 402 messages all named credits, so the text rule hid the status
  rule); a 403's `limit_source` ignored; the observer swallowing the exception; the streak fed
  twice; no once-a-day file guard; no key redaction; a stale failure borrowed; body errors
  ignored; the deep dive's failure unlogged; the thesis review's invalid answer recorded as a
  success; the alert sent inline; a dark reading said as $0; no clearing at the call's start; the
  UTC day instead of IST.
- **Focused:** the new file with step A's, the signal aggregator, PR-047, phase-0 contract,
  FIX-008, ops alerts, LLM client, LLM telemetry (two files), log store, run summary mirror,
  CLEAN-005, chat hardening, Atlas telemetry user and the two atomic-write files: 429 passed; the
  map's logic test 82 of 82.
- **Guards:** `check_broad_except.py` OK (134 grandfathered; the new module staged first);
  `tools/architecture_map/model/check.py` match (curated M1.5 and M12.3 changed, model and trees
  regenerated, the page rebuilt); `check_kt_docs.py` errors [] at `70fc0de` (header `26b1553`, no
  linked source changed since it); `check_watches.py` 42 open, each with its row.
- **The first full suite caught one real defect** (on `28c113d`, 08:58 to 09:18 IST): main step
  1 failed, 8,571 passed (415 s, peak anon 1,452 MB); browser 61 passed (791 s, peak 1,993 MB).
  The failure was step A's own guard, `test_provider_budget_sa035.py::
  test_nothing_in_the_pipeline_imports_the_reader`: the credits alert in `ops_alerts.py`, which
  the observer reaches on every model call, imported `core.ops.provider_budget` to call
  `budget_status`. It only read SQLite rows, on the alert's thread, but the rule is that the
  balance reader is never importable from a model call's path, and the guard cannot tell the
  two apart. Fixed in the code, not the guard: `_last_reading` reads `budget_readings` through
  `log_store` (the same rows, the last ok one beside a dark one), and the guard passes unchanged.
  The branch was rebuilt as `26b1553` and `70fc0de`.
- **On the baseline `0879f0d`** (a detached worktree): the new test file cannot be collected
  there (its module does not exist), so a probe of the four defects,
  `analysis_data/sa035/b/test_baseline_probe_sa035b.py` (real SDK, mock transport), was run on
  both revisions. **4 of 4 fail on the baseline, each for its defect:** the deep dive's refused
  call (402 "can only afford") leaves no `llm_calls` row; a failed row has no `error_class`
  column; September's pattern (12 calls, 4,096-token calls refused, 300-token calls succeeding,
  each recorded as the callers do) sends no alert; the ThesisReviewer's truncated JSON is stored
  as `success` 1. **4 of 4 pass on `70fc0de`.** (A first version of the probe built its client
  through the function it patched and recursed; fixed before these runs.) The mutants script is
  `analysis_data/sa035/b/mutants.py`.
- **Full suite on `70fc0de`:** **PASS** through the memory guard (`scripts/ci/guarded_suite.py`,
  `.stockai` Python 3.13.5, hermetic), 09:20 to 09:40 IST on Sun 29 Nov: main step 8,572 passed,
  5 skipped, 1 xfailed, 0 failed (393 s, peak anon 1,410 MB); browser step 61 passed (782 s,
  peak anon 1,955 MB); no process left behind. Anon 976 MB at the start, 1,000 MB after. Only
  this receipt and the manifest (untracked) changed during it.

## Documents

KT section 10's new "Model call failures (SA-035 step B)" (where, the classes, the line, the row,
the streak, the alert with its example), its operator-notice list and planned list (step C left),
section 4's note on model failures, and the header's revision; `CODEBASE.md` (the client, the new
module, `llm_calls`' two columns, the ops alert); `PRODUCT_MAP.md` (the LLM failures row); the
testing guide's new case 12-P (a witnessed faked low balance; never provoked in production). The
map's curated M1.5 (a decision chart now) and M12.3, the model, trees and page.

## Self-review [code inspection; not the fresh review]

- **What a caller gets is unchanged.** Every wrapped `create` returns the SDK's answer object or
  re-raises the SDK's exception object, and the observer's own work is caught. The three pipeline
  sites that now log a failure re-raise the same exception after a log call that cannot raise.
  The ThesisReviewer returns the same content. The one behaviour that moves: a `mkdir` failure in
  `run_logger._append` is now a logged failed write instead of an exception out of the deep
  dive's success path (telemetry must not stop the pipeline).
- **Nothing bought, sold, sized or graded reads the new columns, lines or alert.** The streak's
  input changed (once per call, the deep dive's included; caller-side parse failures no longer
  count); it alerts only.
- **Cost on the call's path:** one `ContextVar` set, an `isinstance` and a dict read per answer,
  and the streak's state-file read (as before for most callers), under a lock. The credits
  alert's SQLite read and delivery are on their own thread.
- **Keys:** the provider's message is redacted before it reaches a line, a row or the alert; a
  non-provider exception is named by class only.

## Limits and what the reviewer should look at

- **B-84 (to BACKLOG with the records):** a 200 whose choice ended in `"error"` with partial
  content is classified and logged, but the caller still receives the partial content as before;
  a JSON caller may parse or salvage it (the deep dive's `_salvage_truncated_json`) and record a
  success. Never seen in production logs; the fix would make the observer raise for it, a
  behaviour change on the decision path.
- **Two workers' first credits failure at the same moment** can both read no date in the state
  file and both send; the alerts layer's sent-log dedupe is checked before delivery, so a
  duplicate is possible within the same second. Accepted: at most twice a day.
- **A caller that wraps `create` in its own task** (`asyncio.wait_for`, `gather` of the bare
  coroutine) does not see the task's `ContextVar`, so its row reads other; the line, the streak
  and the alert are unaffected. No production caller does this today (the chat awaits directly;
  the deep dives call inside their own thread).
- **Streaming** is observed only up to the first status (no production caller streams).
- **After the deploy** the new `[llm]` lines make new operations-backlog issues; the 06:30 triage
  notice will list them once (expected; acknowledge them).
- **Adversarial checks suggested:** the class table against OpenRouter's pages (the 403/402
  disagreement on `openrouter_key_limit`); the `ContextVar` across `asyncio.to_thread` (the deep
  dive's fan-out copies the context into its thread, and the record happens in that thread); a
  `with_options` copy of a copy; the state file's lock against the streak and the alert from many
  threads; a credits failure during a process's shutdown (the daemon thread may not finish: the
  date is already in the state file, so that day's alert is lost); the ThesisReviewer's three
  outcomes against the review it returns.

## Review input

- Baseline `0879f0d`, revision `70fc0de` (`story/SA-035`, local only, two commits).
- `git diff 0879f0d 70fc0de | sha256sum` =
  `5f677d37e1c51e3560c0f2fbd16cec9bf253c50c9e0b6cc0ca3fda36ae5025f0` (26 files, +1,889 −137).
- Manifest [SA-035-B-manifest.json](SA-035-B-manifest.json) (26 files, git blob and SHA-256 per
  file): review-input SHA-256
  `678bde6261e4879effdbb0e881ca432ef5d2ef3cc382d7e19fa766de31f80b0d`;
  `kt_manifest.py verify … --rev 70fc0de`: mismatches [].

## Production watch (proposed, added with acceptance)

`SA-035-W2`, read-only, the first 7 days after the deploy that carries step B, deadline a week
later: a `railway ssh` read of `telemetry.db` (`llm_calls` since the deploy: count by `success`,
`error_class`, `status_code`; `app_logs` lines starting `[llm] ` by class, and any "model calls
NOT observed") and the alerts sent-log for `llm_credits_refused`. **Passes** when every failed row
written after the deploy has an `error_class` and no success row has one, no "NOT observed" line
appears, no `[llm]` line or row holds a key, and `llm_credits_refused` appears at most once per
IST day (and, if a credits row exists, at least once that day). **Fails** otherwise. A real
refusal is never provoked; guide case 12-P witnesses one on a copy.
