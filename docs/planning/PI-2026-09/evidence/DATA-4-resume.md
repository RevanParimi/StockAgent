# DATA-4 resume (decision path, Opus; autopilot 1231-1107-p11, 31 Dec)

**Designed, not built.** No code, no test, no branch, nothing uncommitted. The design is
[DATA-4-implementation.md](DATA-4-implementation.md): build from it. Its section 6 lists what was not read.

**Decisions**
- Ids, versions and time are set in `core/portfolio/pipeline.py` just before `append_advice`, never in `decide`.
- `rationale_hash`, `advice_ref` and `txn_id` stay as they are.
- An advice names its forecast's runs and the runs of the analyses it read.
- A trade says what it rests on: advice, idea, parking or corporate action.
- One stamp: code, model, prompt, config. On the report, the envelope (not its rows), the advice and the dive.
- `score_history.run_at` stays naive UTC; the zoned time goes in the report.
- No stock context around the daily review: it can regroup known errors in the backlog.

**Files:** `schemas/portfolio.py`, `schemas/discovery.py`, `schemas/pipeline.py`, `schemas/feedback.py`; `core/portfolio/pipeline.py`,
`autopilot.py` 203 and 732, `parking.py` 233, `corp_actions.py` 446; `core/discovery/deep_dive.py`, `dive_record.py`, `shelf.py`,
`candidates.py`; `base_orchestrator.py` 905; `generate_forecast.py` 626; `log_store.py` 145, 394, 479 to 520; `run_logger.py`;
`llm_client.py` 158; the `_job` of `search_shadow.py` and of `financials/shadow.py`.

**Failing tests:** none written.

**Next, in this order**
1. `autopilot.sh suite status`: while CI-1's suite runs, write code and tests but run none.
2. Branch `story/DATA-4` from main. Read section 6's files. Write test 1 (the walk back) and see it fail.
3. Build sections 1 to 4, then the other tests, map, documents, proof, checker and suite.
4. Stop at `review_required`: a fresh session reviews it.
