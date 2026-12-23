# MODEL-1 resume (23 Dec 2026, after phase 5)

**Done:** judged, built, suite, proof and self-review ([MODEL-1.md](MODEL-1.md), "Phase 5"). `story/MODEL-1` at `410c9940`; nothing uncommitted.
Fast, `advisor.narrate_model` and `events.model` move to 1214. Reasoning (mimo) and bulk (v4-flash) stay. Change no gate after a result.

**Next step:** the fresh review (Opus, `REVIEW.md`), by a session that did not build it: `git diff main...story/MODEL-1`. It reads the diff
and the code itself, not this file.

- **Accepted:** merge to main, before the 00:10 push if possible (the line in `config/decision_changes.yaml` says 24 Dec; set it to the
  first day live). File the watch `MODEL-1-W1` as the receipt words it ("For the fresh review", phase 4). Offer PR-025 to the owner.
  Delete this file.
- **Changes requested:** the files are `scripts/tier_replay.py`, `config.yaml:14-52` and `:62-75`, `base.py:31,46-53`,
  `ui_data.py:3467`, the two `*_model1.py` test files. A code change needs the suite and the proof again.

**After the deploy:** `/tmp/model1` in production should be gone with the old container; look once, read-only.

**Do not run** `pytest tests/unit -k map`: it takes in the browser suite, outside the guard. Pick files by name.

**Failing tests:** none known.
