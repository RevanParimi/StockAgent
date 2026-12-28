# PR-024 resume (decision path, shadow only)

**Done:** all of it is written, on `story/PR-024` at `b76a6714`: the rule and record, the wiring (dive, cycle, settings), the grades in
the audit report, the push window, the living documents, the map's curated entries. **No test has run yet, of any session.** Nothing uncommitted.

**Next step** (FIX-096 first if its suite has ended: its own phase, [resume](FIX-096-resume.md)):

1. `git checkout story/PR-024`; merge main if its code moved (FIX-096 will). No suite running: run `tests/unit/test_challenge_pr024.py`,
   `tests/unit/ops/test_push_window_harness34.py`, then the PR-017, PR-025 and PR-044 tests; mend what fails. Unsure: the `_Orchestrator`
   stub sets `decision_gate` as a dict (the report's type may want its own class); the `cycle` fixture runs the real shelf.
2. The map: `python tools/architecture_map/model/generate.py`, its `check.py` (M11.4's line count in `curated/atlas.yaml` will ask for
   more than 11), then `npm ci && npm run build` in `viewer` and `atlas`. Docs check: `scripts/docs/check_kt_docs.py`.
3. Self-review the whole story diff (three sessions wrote it), proof `main..story/PR-024`, packet, suite in the clean copy.
4. Status `review_required`, tests and digest in the receipt. A fresh session reviews.

**Decisions:** in the receipt ("Built so far", second and third session). Routine filing labels count; the watch's 10% to 90% decides.

**Failing tests:** unknown, none run. **Opus check:** none owed (built on Opus).
