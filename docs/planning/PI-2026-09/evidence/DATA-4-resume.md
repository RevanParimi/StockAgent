# DATA-4 resume (decision path, Opus; autopilot 1231-1112-p12, 31 Dec)

**Partly written, nothing tested.** Section 4 of [the build sheet](DATA-4-implementation.md) is half done; sections 1 to 3 have no code.
The sheet now answers its section 6: build from it, and open only the lines it names.

**Uncommitted on `main` (compiled, no test run):** `services/data/stores/log_store.py`, `services/data/stores/run_logger.py`,
`services/data/fetchers/search_shadow.py`, `services/data/financials/shadow.py`. CI-1 touches none of them, so it can merge over
them; add files by name there, never `git add -A`.

**Decisions**
- `calls_about(ticker, run_id)` stamps the two call logs only, never the error log.
- Ids, versions and time are set in `core/portfolio/pipeline.py` just before `append_advice`, never in `decide`.
- `rationale_hash`, `advice_ref`, `txn_id` and `score_history.run_at` stay as they are.
- `versions` is left out of what a member's API answers show.

**Failing tests:** none written.

**Next, in this order**
1. `git checkout -b story/DATA-4` (the four files come along); `autopilot.sh suite status`: while a suite runs, write but run nothing.
2. Write test 1 (the walk back), then tests for section 4: an old database, a missing column, a call inside a run, one under
   `calls_about`, one outside; `app_logs` stays unstamped.
3. Sections 1, 2, 3, the rest of 4, the walk back, the watch check; then the other tests, map, documents, proof, Opus
   self-review, suite.
4. No Opus check is owed (Opus builds). Stop at `review_required`: a fresh session reviews it.
