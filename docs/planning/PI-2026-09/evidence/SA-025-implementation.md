# SA-025 — implementation receipt

**Status: in progress.** Step A (model requests) is on `main`; step B (search and market requests) is not built.
Lane **light**: telemetry only, nothing bought, sold, sized or graded, no ledger arithmetic, no account data (as SA-040).
Accepted without a fresh-session review (the card's "Hard review" text predates the lane rule of 14 Nov).

## Step A, 23 Dec 2026, autopilot `1223-2031-p19` (Sonnet 5.6)

**Built.** The factory wraps the SDK HTTP client's `send` (`services/clients/llm_attempts.py`): one
`telemetry.db` `request_attempts` row per model request sent, the SDK's hidden retries included (B-105), with
run id, host, model, serving upstream, retry number and its cause, outcome, status, latency, and the tokens and
cost the provider reported (NULL = unknown, never a price list). No user id, header, path, prompt or answer.
`with_options` copies are counted once. A failing write never fails a call. No setting: rollback is a revert.

**Split** (the card allows it; one step per phase):
- **B:** search (Serper, Tavily, Exa) and market-data (yfinance, NSE) requests in the same table; fallback cause
  for application retries and model fallbacks (chat's fast to reasoning, the agents' own loops); the search
  shadow's direct model call; tests for cache hit, provider fallback and nested callers.
- **C:** a read of one run's requests and cost (criterion 3 is met by the rows, not yet shown anywhere).

**Manifest** (base `f9a34581`, diff sha256 `07cb4b2b300e6dabf48028baa458d75d2a5085db14c7026f3c833a48e3848d59` over code, tests and design docs):
`services/clients/llm_attempts.py` (new), `llm_client.py`, `services/data/stores/log_store.py`,
`tests/unit/test_llm_attempts_sa025.py` (new), `docs/TECHNICAL_DESIGN.md`, `docs/modules/M1-platform.md`,
`CODEBASE.md`, the map model and both pages, BACKLOG B-342.

**Tests.** 16 written first, 15 failed before the code. After the check, 4 more (20 pass): a 200 with no choices
or an unreadable body; two tasks retrying at once (it fails with a module global in place of the ContextVar); a
key inside the provider's own field.

**Opus check** (subagent `checker`, xhigh): no critical or high finding. Fixed: a 200 the caller cannot use was
recorded `ok`; no test held retry causes apart between tasks; wording on redirects, streams and the search
shadow; the table list in `log_store.py`. Not fixed: telemetry writes run on the event loop (B-342, not
measured); fallback cause (step B). Re-check of the fixes: no new fault.

**TEAM_TESTING_GUIDE:** no case. Nothing is visible on a screen or a phone; step C's read gets one.

**Also fixed (SA-037's test, test only).** The first suite run failed
`test_catch_up_process_sa037.py::test_a_review_due_while_no_worker_ran_the_work_runs_once_in_the_next_owner`:
it read `job_runs`, then re-read the review log, so a review due between the two reads broke it. With a wait
forced between the reads the old assertion fails and the new one passes.

**Suite.** `scripts/ci/guarded_suite.py` on the final code, 23 Dec 22:19 IST: main 11,381 passed, 5 skipped, 1 xfailed
(peak anon 1,553 MB); browser 62 passed (1,829 MB). Guards: broad-except, resume, handoff size, map check OK.

**Production.** After the push: one analysis run should leave `request_attempts` rows under its run id, with
`cost_usd` filled (OpenRouter returns `usage.cost`; not yet seen here). Watch added when the story is accepted.
