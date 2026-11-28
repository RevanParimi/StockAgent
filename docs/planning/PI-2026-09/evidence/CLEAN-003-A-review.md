# CLEAN-003 step A — fresh-session review receipt

**Story:** [CLEAN-003](../stories/CLEAN-003.md), step 3's first bullet, named step A in the
[plan](CLEAN-003.md) (section 7): `rl.learning_mode: observe` in `config.yaml`; tests that need
`adapt` set it. Lane: **decision path, in doubt** (the file's value decides how a buy and a
re-analysis weigh their agents, were the Railway variable ever lost). Implementation receipt:
[CLEAN-003-A-implementation.md](CLEAN-003-A-implementation.md).

**Verdict: ACCEPTED** for revision `4882728`, merged into `main` as `9d14c0a`. No critical,
high, medium or low finding; three observations, none of which needs a change. CLEAN-003 stays
open for steps B to E (not before 23 Dec 2026; step C after PR-048 is live).

## Review context

- **Fresh session:** autopilot `1128-2200-p2`, code-server, Opus 5.5 at xhigh, Sat 28 Nov 2026
  from about 22:00 IST (outside a push window). It did not write the code; it read the card, the
  plan's section 7, the implementation receipt and the diff, not the implementing chat.
- **Production:** nothing read, pushed, deployed, run or sent. No model, search or paid call.

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/CLEAN-003` | `4882728`, one commit on `0a4caed` | `48827282c1fd…`, one commit |
| `git diff 0a4caed 4882728 \| sha256sum` | `e3bcd276…c25a` (17 files, +217 −33) | same |
| `kt_manifest.py verify CLEAN-003-A-manifest.json --rev 4882728` | review input `10b2af7c…`, 0 mismatches | 17 files, mismatches [], `10b2af7c…` |
| Drift since | `main` = `0ef1d7f` (records only) | the merge's diff from `0ef1d7f` is byte-identical to the reviewed diff (`e3bcd276…`) |

## The contract checked

1. `config.yaml` says `observe`; production, whose variable already says `observe`, does not
   change.
2. **A lost variable, a lost key or a lost file all mean `observe`** (the card's hazard: adapt
   coming back "without anyone deciding it"); an unrecognised value still fails closed to
   `observe`; the variable still decides when it is set, so `adapt` stays the owner's choice.
3. Every reader of the mode sees it through one function, so every decision path follows it.
4. Tests of what lessons and learned weights do in `adapt` still test it; no test now passes for
   nothing because the suite's default became `observe`.

## Adversarial trace: production loses `RL_LEARNING_MODE`

**Input:** a deploy where the Railway variable is gone, deleted or cleared to `""`, and a stored
learned table on disk (technical trained to 0.0 in the generic graph, `pattern_analysis` 0.0 in
automobile, as production's tables diverged on 23-24 Sep).

1. **Settings** (`loader.py:111-123`): an unset or empty variable is skipped (`raw != ""`), so
   `config.yaml`'s `observe` is the value; without the key, `base.py:326`'s fallback `observe`;
   without any file (`load_yaml` returns `{}`), the same fallback. A blank key (`learning_mode:`)
   is YAML null, which `learning_mode_state` fails closed to `observe` with its warning.
2. **The one reader** (`learning_mode.py:35-49`) reads the setting at call time; `git grep`
   finds no other default for the mode in `core`, `services`, `src`, `scripts` or `config.yaml`
   (the envelope schema's `"adapt"` is the label for envelopes written before SA-039, set by the
   writer on every new one: `generate_forecast.py:620`, `:831`; the eval harness's two
   envelopes are in memory only).
3. **Its consumers**, each re-checked: the analysis's loader (`base_orchestrator.py:362`,
   returns `None`, so the sector default table), the month-start forecast and re-forecast
   (`generate_forecast.py:520`, `:744`), the 16:30 review's re-scoring, weight step, regime base
   and claim record (`daily_review.py:572`, `:814`, `:1356`, `:1394`, `:1636`), lesson emphasis
   and the category micro-adjustment (`lesson_emphasis.py:63`, `generate_forecast.py:143`), the
   RL Monitor's summary and weights routes (`rl_monitor.py:104`, `:147`).
4. **Result, run end to end with nothing set** (RV7): a real `run_daily_review` over a stored
   learned table completes in `observe` (reason `rl.learning_mode=observe`), the weight file is
   byte-identical, the re-scoring got the automobile default table, one diagnostic records the
   adapter's proposal (`applied` false), and no lesson is recorded as fired. Through the
   analysis's loader (RV6) and the RL Monitor (RV5) the live weights are the defaults; the
   monitor shows the stored learned table apart.

Before this change the same lost variable gave `adapt` at every step above: RV1, RV2, RV5, RV6
and RV7 fail on the baseline code (below).

## Tests: would they fail for the original defect?

- **The revision's tests on the baseline code** (`0a4caed`'s code with `4882728`'s `tests/`, in
  a detached worktree): 9 fail — the 7 of `test_learning_mode_default_clean003.py`,
  `test_shipped_default_is_observe`, and the hermetic boundary test (its new precondition: the
  hostile `adapt` equals the old shipped value). `test_a_file_without_the_key` fails there on
  its precondition (the line it removes is `observe`'s); the substance it covers, the code
  fallback, is also RV2's, which fails on the baseline for that reason.
- **Expected values are independent:** the default tables are SA-039's hand copies; the
  composite 0.56 against 0.50 is worked by hand in the test's text (0.5 + 0.5 × 0.12; checked).
- **Did any test lose its power?** The receipt's open question. Seven mutants of the `adapt`
  path, each run over the 116 test files that touch the mode, weights, lessons, the forecast,
  the review or an orchestrator, on the baseline (config `adapt`) and on the revision (config
  `observe`), comparing which tests catch each:

  | Mutant (adapt path only) | Caught on baseline | On revision | Lost |
  |---|---|---|---|
  | M1 lesson emphasis ignores the tag match | 4 | 4 | 0 |
  | M2 emphasis sign flipped | 7 | 7 | 0 |
  | M3 category micro-adjustment sign flipped | 2 | 2 | 0 |
  | M4 the review does not save adapted weights | 6 | 6 | 0 |
  | M5 the analysis's loader ignores learned weights | 3 | 3 | 0 |
  | M6 `decision_weights` in adapt returns `None` | 31 | 6 | 25 |
  | M7 lesson claims never recorded as fired | 0 | 0 | 0 |

  M6's 25 are crashes on the `None` (`generate_forecast.py:526`, `'NoneType' object has no
  attribute 'items'`; a regime step's fallback), not assertions about learning: they test the
  decision gate, re-forecast archiving, issue time, the paper lane's store and CLEAN-005's
  no-analysis path, all of which act the same in either mode (the paper lane's no-write is
  mode-independent, `generate_forecast.py:496-517`). They now run in production's mode. The 6
  left, SA-039's `adapt` cases among them, still assert the learned weights by value.
- **Mocked boundary:** no transport; the fresh-process tests strip the environment to the
  system's paths plus `CONFIG_FILE`, `PYTHONPATH` and `PYTHON_DOTENV_DISABLED`; the full review
  stubs the model agents and blocks NSE as SA-039's harness does.

## Reviewer cases (`analysis_data/clean003/review/test_rv_clean003.py`, ignored; 7 passed on `4882728`)

| Case | What | Revision | Baseline |
|---|---|---|---|
| RV1 | Fresh process, `RL_LEARNING_MODE=""` (cleared, not deleted) | `observe`, recognised (`rl.learning_mode=observe`), no warning | `adapt` |
| RV2 | Fresh process, `CONFIG_FILE` names a missing file (every fallback) | `observe` | `adapt` |
| RV3 | Fresh process, `learning_mode:` blank (null) | `observe`, failed closed | fails on its fixture only (the line it blanks is `observe`'s); fail-closed is unchanged |
| RV4 | Fresh process, `RL_LEARNING_MODE=" ADAPT "` (control) | `adapt`: the variable still decides | same |
| RV5 | RL Monitor weights route, nothing set, learned generic table | `decision_weights` = defaults; stored table shown apart | learned table live |
| RV6 | The analysis's loader, nothing set, learned automobile table; then `adapt` (control) | `None` (defaults); `adapt` reads `pattern_analysis` 0.0 | learned table |
| RV7 | Whole 16:30 review, nothing set | weight file byte-identical; defaults; one diagnostic; no claim fired | adapts and writes |

## Findings

None found (critical, high, medium or low). Observations:

| # | Where | Observation | Disposition |
|---|---|---|---|
| O1 | the implementation receipt, "Adversarial checks suggested" | It expected `RL_LEARNING_MODE=""` to be unrecognised (`observe` with a warning). The loader treats an empty variable as unset, so the file's `observe` applies as a recognised value (RV1). Same mode; only the reason text differs. | none (recorded here) |
| O2 | `daily_review.py:1636` | No test catches lesson claims not being recorded as fired in `adapt` (M7), on the baseline either: a gap that predates this story, in code that runs only in `adapt`. | none: plan step B removes lesson emphasis and its claim record |
| O3 | `ui_data.py:1653` (`_ctx_rl_learning`, the chat's `get_rl_insights` tool) | Lists each ticker's stored learned weights as "top-weighted agents" without saying they are not live in `observe`. Since SA-039 (26 Sep), unchanged by this step; it changes no buy, sell or size. | none: plan step C removes the chat's learning tool |

**The receipt's other question, whether the two code fallbacks belong in this step:** yes. The
card's hazard is the mode going back to `adapt` without anyone deciding it; a lost key or file
is the same hazard one level down, and "unrecognised" already failed closed. RV2 shows the
fallback is what decides there.

## Commands and environment

- Detached worktrees of `0a4caed` and `4882728` (scratchpad), `.stockai` Python 3.13.5,
  hermetic (`tests/hermetic.py`).
- The 116 related test files on `4882728`: **3,204 passed, 1 xfailed** (94 s). Mutants: a
  reviewer script applying one exact replacement at a time (each asserted to occur once) and
  restoring the file; per mutant the full 116 files on the baseline, then the files that caught
  it on the revision; then `comm` of the two lists of failed tests.
- Reviewer cases: **7 passed** on `4882728`; on the baseline code with `4882728`'s tests:
  15 failed (the 9 above, RV1-RV3, RV5-RV7), 71 passed.
- On the merge `9d14c0a`: `kt_manifest.py verify` (above); `tools/architecture_map/model/check.py`
  match; `scripts/docs/check_kt_docs.py` errors []; `scripts/ci/check_watches.py` 39 open, each
  with its row; `scripts/ci/check_broad_except.py` OK.
- **Full suite** on the merge with these records (the records commit's tree), through the memory
  guard (`scripts/ci/guarded_suite.py`, hermetic): see "Full suite" below.
- **Not exercised:** production (its variable's value is KT section 1's, verified 1 Oct, not read
  tonight); a real 16:30 review; the frontend's display of the mode (unchanged).

## Full suite

On the merge `9d14c0a` with these records (the records commit's tree, all but this section's
numbers), through the memory guard (`scripts/ci/guarded_suite.py`, `.stockai` Python 3.13.5,
hermetic), 22:19 to 22:39 IST: **PASS**. Main step 8,276 passed, 5 skipped, 1 xfailed, 0 failed
(363 s, peak anon 1,420 MB); browser step 61 passed (815 s, peak anon 1,994 MB); no process
left behind. Anon 1,002 MB at the start, 972 MB between the steps. After it, only this
section's numbers and STATE's history line were filled in; the guards were run again.

## Documents checked

KT section 1's learning-mode row, section 3's settings row, section 5's paragraph and section
10's hermetic example; `RL_DESIGN.md` section 7 and its settings table; `ARCHITECTURE.md`'s
learning-mode paragraph; the architecture map's model, trees and page (the setting's repository
default now `observe`; the check matches). They describe the reviewed behaviour. The testing
guide's 04-F (a prepared store in `observe`) and 11-M (Agents states the mode) still hold. The
dated walk-through of 26 Nov (`walkthrough-2026-11-26.md:205`, "adapt ─► observe") is a dated
record and stays. No PDF was built (AGENTS.md).

## Acceptance checklist (step A)

- [x] `rl.learning_mode: observe` in `config.yaml` (card, step 3's first bullet).
- [x] Tests that need `adapt` set it themselves (the `adapt_mode` fixture; none lost its power).
- [x] No behaviour change in production: the variable still decides, and it says `observe`.
- [x] A lost variable, key or file means `observe` (RV1, RV2, the fresh-process test).
- [x] Living documents describe it.
- [x] Fresh-session review (this receipt).

## Production

**Step A needs no production watch.** Production's value does not change, and a read could not
tell the file from the variable: the 16:30 review's line and reason read
`learning_mode=observe` / `rl.learning_mode=observe` either way. The card's
`production_verification` stays `not_started`: steps B to E will change production and are
verified then. Nothing about step A is pending deployment beyond the next push (a window from
00:10 IST).
