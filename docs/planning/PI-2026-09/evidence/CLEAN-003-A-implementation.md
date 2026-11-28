# CLEAN-003 step A — implementation receipt

**Story:** [CLEAN-003](../stories/CLEAN-003.md), step 3's first bullet, named step A in the
[plan](CLEAN-003.md) (section 7): `rl.learning_mode: observe` in `config.yaml`; tests that need
`adapt` set it. Profit-path step: **invest** and **hold** (the file's value decides how a buy
and a re-analysis weigh their agents, were the Railway variable ever lost).

**Lane: decision path, in doubt** (the plan's section 7). Reason: `rl.learning_mode` is the
repository's value for whether learned weights weigh a buy's agents (`base_orchestrator.py:363`)
and whether lessons move scores. Production does not change (its variable already says
`observe`), but a review of the value and of the tests that now ask for `adapt` belongs to a
fresh session. **Status after this phase: `review_required`.** The next fresh conversation
performs the hard review from `REVIEW.md`; this phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1128-2129-p1`, code-server, Opus 5.5 at xhigh, Sat 28 Nov 2026
  from about 21:30 IST, outside a push window). Baseline **`0a4caed`** (`main` with the
  in-progress record). **Revision for review: `4882728`** on `story/CLEAN-003` (local only, one
  commit). Only a fresh review's acceptance merges it into `main`.
- **Production:** nothing read, pushed, deployed, run or sent. No model, search or paid call.
- **Estimate:** none was set for step 3's items ("each removal is sized when the owner approves
  it"); this step took one phase.

## What changed [code]

- **`config.yaml`:** `rl.learning_mode: observe`, with a comment: production's value since
  26 Sep 2026 (the Railway variable), so losing the variable changes nothing; `adapt` is a
  decision for the owner.
- **The two code fallbacks follow it** (a routine choice of this phase, below):
  `settings/base.py` `cfg("rl.learning_mode", env="RL_LEARNING_MODE", fallback="observe")`
  applies when the key or the whole config file is missing (the loader's "missing file: all
  fallbacks apply"); `learning_mode.py` reads `getattr(settings, "RL_LEARNING_MODE", OBSERVE)`.
  An unrecognised value already failed closed to `observe`; now a missing one does too.
- **Precedence is unchanged:** variable, then `config.yaml`, then the fallback. Production's
  `RL_LEARNING_MODE=observe` still decides there; the owner can still choose `adapt` by the
  variable or the file.
- **Not changed, on purpose:** `PredictionEnvelope.learning_mode` keeps its schema default
  `"adapt"` (`schemas/feedback.py:135`). It is the value read for an envelope written before
  SA-039 (no field), which was issued in `adapt`; every new envelope sets the field from the
  mode (`generate_forecast.py:620`, `:831`).

## Tests

- **New: `tests/unit/intelligence/rl/test_learning_mode_default_clean003.py`** (8 tests). The
  expected weights are SA-039's hand copies of the sector tables; the composite is worked by
  hand (every agent 0.5, technical 1.0: defaults give 0.5 + 0.5 × 0.12 = 0.56, the learned
  table with technical at 0.0 gives 0.50).
  - `config.yaml` read as plain YAML says `observe`.
  - With nothing set (the suite's boundary removes the variable): the setting is `observe`,
    and `learning_mode_state()` is `("observe", "rl.learning_mode=observe")`, a recognised
    value, not a fail-closed one.
  - With nothing set, a learned table on disk: `decision_weights` gives the default table, and
    the real `/analyse` loader (`_resolve_weights_for`) through the real aggregator gives 0.56.
  - With nothing set, tagged-lesson emphasis and the category micro-adjustment leave scores
    unchanged; the control: the same ledger moves `risk_macro` above 0.5 in `adapt`.
  - A settings module without the name: `observe`.
  - A fresh process on `config.yaml` with the key removed (all else as shipped): `observe` with
    nothing set; `adapt` with `RL_LEARNING_MODE=adapt` (the control that the probe reads the
    setting, and that the variable still decides).
- **Tests that assumed `adapt` now ask for it** (fixture `adapt_mode`, new
  `tests/unit/intelligence/rl/conftest.py`): the whole of `test_lesson_emphasis.py`,
  `test_forecast_emphasis.py` and `test_matching_lessons.py` (each is about what lessons do in
  `adapt`; in `observe` its "no change" cases would pass for nothing), and three tests of
  `test_daily_review_dossier.py` (step 7's emphasis). That file's full-review tests run as
  shipped, in `observe`. Before the fixture, 8 failed on the new value; none other in the 65
  test files that touch weights, lessons or the mode.
- **`test_learning_mode_sa039.py`:** `test_shipped_default_is_adapt` is now
  `test_shipped_default_is_observe`.
- **`test_hermetic_boundary.py`:** its hostile shell and `.env` said `RL_LEARNING_MODE=observe`,
  which would now equal the shipped value and prove nothing. They say `adapt`; the control run
  now also asserts the shell's `adapt` reached the settings; and a precondition fails if a
  hostile value ever equals the shipped one again.
- **Mutants** (each applied, the named tests run, the file restored): five of five caught: the
  file back to `adapt` (8 failures across the three files); the `cfg` fallback back to `adapt`
  (the fresh-process test); the `getattr` default back to `ADAPT`; the hostile value back to
  `observe` (the precondition); lesson emphasis ignoring the mode.
- **Focused:** the 66 test files that touch weights, lessons or the mode (the new one and
  the config loader's among them): 1,386 passed.
- **Guards:** `tools/architecture_map/model/check.py` match; `scripts/docs/check_kt_docs.py`
  errors []; `scripts/ci/check_watches.py` 39 open, each with its row; `check_broad_except.py`
  OK.
- **Full suite on `4882728`: PASS** through the memory guard (`scripts/ci/guarded_suite.py`,
  `.stockai` Python 3.13.5, hermetic), 21:37 to 21:57 IST: main step 8,276 passed, 5 skipped,
  1 xfailed, 0 failed (6m56s, peak anon 1,441 MB); browser step 61 passed (12m50s, peak anon
  1,971 MB); no process left behind. Anon 989 MB at the start, 966 MB at the end.

## Documents

KT section 1 (the learning-mode row: the repository's `config.yaml` says `observe` as well),
section 3's settings table, section 5 ("Learning mode") and section 10's hermetic example;
`RL_DESIGN.md` section 7 and its settings table; `ARCHITECTURE.md`'s learning-mode paragraph.
The architecture map's model and trees regenerated (the setting's repository default now
`observe`) and its page rebuilt, as a change to a setting's default asks. The testing guide's
04-F (prepared store in `observe`) needs no change.

## Self-review [code inspection; not the fresh review]

- **Production is unchanged by the code:** the loader's precedence puts the variable first, and
  production's says `observe`. What changes there: a lost variable, or a deploy without one, now
  means `observe`.
- **Who else runs the code:** a `railway ssh` script shares the service's variables; a laptop's
  `.env` says `observe` (KT section 10's example); the suite strips both and now runs `observe`
  by default, as production does. A local run with no `.env` used to run `adapt`; it now runs
  `observe`.
- **Every reader goes through one function:** `learning_mode_state()` (the orchestrator, the
  forecast, the review, lesson emphasis, the RL Monitor's two routes). No other default for the
  mode exists in `core`, `services`, `src` or `scripts` apart from the envelope schema's (above).
- **What the 16:30 review records** is unchanged in production: the mode and reason in its log
  lines and summary, the envelope's field, the weight observations.

## Review input

- Baseline `0a4caed`, revision `4882728` (`story/CLEAN-003`, local only, one commit).
- `git diff 0a4caed 4882728 | sha256sum` =
  `e3bcd276b6461d6efeb537da486c18b323f6f12b8a64dd13c8e6d149dac6c25a` (17 files, +217 −33).
- Manifest [CLEAN-003-A-manifest.json](CLEAN-003-A-manifest.json) (17 files, git blob and SHA-256
  per file): review-input SHA-256
  `10b2af7c790cbf9be904393273111c7f09c3fc7d06c922680ee656ea23131ca4`;
  `kt_manifest.py verify … --rev 4882728`: mismatches [].

## Limits and what the reviewer should look at

- **Whether the fallbacks belong in this step.** The card names the file's value only; the two
  fallbacks were changed so that "missing" reads as "unrecognised" already did. Reverting them
  leaves the file's value working alone.
- **Whether a test elsewhere relies on `adapt` without saying so** and still passes for the
  wrong reason: the full suite is green, but a test that checked "no change" could now pass in
  `observe` for nothing. The three whole files moved to `adapt` were picked for that reason; the
  reviewer may search for others (for example in `test_shock_path.py`, `test_reforecast.py`).
- **Adversarial checks suggested:** the config file missing in a fresh process (all fallbacks);
  `RL_LEARNING_MODE=""` (unrecognised: `observe` with a warning); the RL Monitor's weights route
  with nothing set.

## Production watch (proposed, added with acceptance)

None needed for behaviour: production's value does not change. Suggested, read-only, after the
deploy that carries it: the next 16:30 review's start line still says `learning_mode=observe`
with reason `rl.learning_mode=observe`, or `production_verification` `not_applicable` with that
reason.
