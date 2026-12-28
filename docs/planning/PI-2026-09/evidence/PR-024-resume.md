# PR-024 resume (decision path, shadow only)

**Done:** the design ([receipt](PR-024-implementation.md), "Design"; read its "Built so far" too) and, on `story/PR-024` at
`8651a642`, `core/discovery/challenge.py` with `tests/unit/test_challenge_pr024.py`. **Its tests have never run.** Nothing uncommitted.

**Next step** (FIX-096 first if its suite has ended: its own phase, [resume](FIX-096-resume.md)):

1. `git checkout story/PR-024`; merge main if its code moved. No suite running: run the test file, mend what fails.
2. Wire it, tests first (models in `test_second_run_pr025.py:300-393`): `deep_dive.py` `run_deep_dives(..., briefs=None)`, after the
   replays, `brief_of(orchestrator._last_bundle, report)` in a try of its own; `core/discovery/__init__.py`, after the paper reviews and
   before `measure_second_runs`, `challenge` in the summary; `config.yaml` after `second_run_max_minutes`. Test: shelf, memo and
   `dives.jsonl` byte-identical with it on and off.
3. The grades: `core/audit/ideas.py` `challenge_table(rows, challenges)` and `challenge_text`, joined by `dive_ref`, looks at 30 and 100
   as the design says (reuse `_graded_day`, `_group_stats`, `_gap`); `core/audit/report.py` `_ideas` (in a try) and `render_section`.
4. `push_window.py` 140 to 150, the documents, map and both pages, watch `PR-024-W1` (list: receipt, "What to touch").
5. Proof, packet, suite in the clean copy, self-review, `review_required`.

**Decisions:** in the receipt. Open: whether routine filing labels should count (leaning: yes, the watch decides).

**Failing tests:** unknown, none run. **Opus check:** none owed (built on Opus).
