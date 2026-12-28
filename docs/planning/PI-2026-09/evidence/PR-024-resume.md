# PR-024 resume (decision path, shadow only)

**Done:** the reading and the design (autopilot 1228-0829-p29, 28 Dec 2026). **No code yet, no branch, nothing uncommitted.** The
whole design is the "Design" part of [PR-024-implementation.md](PR-024-implementation.md): read that, not the card's sources again.

**Next step:**

1. FIX-096 first if its suite has ended ([resume](FIX-096-resume.md)): it also changes the generated map. That is its own phase.
2. `git checkout -b story/PR-024 main`. Write the tests listed in the receipt first and see them fail, then
   `core/discovery/challenge.py` (model: `second_run.py`, 207 lines; the call: `bare_judge.py:132-150`).
3. Wire it: `deep_dive.py` `run_deep_dives` (beside `evidence`, where the result is appended), `core/discovery/__init__.py`
   (after the paper reviews, before `measure_second_runs`), `config.yaml:849-856`.
4. The grades: `core/audit/ideas.py` (model: `second_search_table`, `_search_reading`), `core/audit/report.py` `_ideas` and
   `render_section`.
5. Push window, documents, map and both pages; the watch `PR-024-W1` in STATE and `config/milestones.yaml`.
6. Proof, packet, suite in the clean copy; self-review; status `review_required`. The fresh review is a later session.

**Decisions:** only dives the shelf would take; the code finds the quote's section, not the model; 0.10 once; no new grading lane
(join by `dive_ref`); at most two readings of the rule. Reasons are in the receipt.

**Open:** whether nearly every idea gets challenged (then nothing to compare with): the receipt's "risk" part.

**Opus check:** none owed (no code).
