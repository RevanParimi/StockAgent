# CLEAN-003 step B: the learner's parts that stand alone (receipt)

Card: [CLEAN-003](../stories/CLEAN-003.md). Plan: [receipt, section 7](CLEAN-003.md). **Status: built and merged to `main`, 25 Dec 2026** (light lane, accepted without a fresh-session review, with an Opus check; section 4). Designed in autopilot
`1224-2011-p19` (Opus 5.6, base `7a569312`), built in `1224-2016-p20` (Sonnet 5.6), finished in `1224-2324-p2` (Sonnet 5.6).

## 1. Finding: half of step B reaches a buy

Section 7 gave step B the light lane "unless a part is found to move a buy". Four of its parts are. All four only change what
`FeedbackAgent` is told, and its answer moves the forecast's confidence (`daily_review.py`, `_revise_remaining_forecasts`), which ADD
reads, and the dossier, which the deep dive reads (`bundle_builder.py:554`, from section 3 of the plan's receipt).

| Part of step B | How it reaches the decision (code inspection) | When |
|---|---|---|
| Shared-lesson propagation (`daily_review.py:1532-1553`) | the sector and market lessons in the prompt (`build_tiered_lessons_summary`, about `:1076`) | **step C** |
| Prompt enhancer (`generate_forecast.py:577-596`) | its "recurring blindspots" join `market_context` (`daily_review.py:1080-1095`), which the miss analysis, the thesis review and the dossier curator all read | **step C** |
| Month-end validation (`daily_review.py:1840-1855`) | marks lessons invalid or surer; the seasonal text and the prompt read them | **step C** |
| Ledger cleanup's lesson half (`scheduler.py:1517-1600`) | archives and downgrades lessons the prompt reads. Its dossier distillation stays | **step C** |
| Weight proposals and the 2023 factor table (`daily_review.py:1375-1390`, `:1469-1486`) | none: in `observe` they only write `<T>_weight_observations.json`; only the RL Monitor's route returns it, and no screen shows it | **now, light** |
| Monthly forecast scorecard and learning evidence (`scheduler.py:1818-1905`) | none: read by the next month's own deltas and one watchdog check | **now, light** |
| Lesson emphasis | already does nothing in `observe`, production's mode since 26 Sep | deleted with step E |

**Decision (delegated):** the four wait for step C, where they leave together with their one reader. Switching them off now would need its
own decision-path build and review, and would change what ADD and the dossier read inside the 8 weeks `PR-014-R2` measures (11 Jan),
to save about 76 small calls a month (0.03 M of 16.9 M tokens, section 1 of the plan's receipt).

## 2. Build sheet (light lane)

One switch for both: `rl.learning_diagnostics_enabled: false` in `config.yaml` (beside `scorecard_enabled`, `:584`), and
`RL_LEARNING_DIAGNOSTICS_ENABLED` in `settings/base.py` (`:831`, same env name, fallback `False`). Rollback: set it `true`.

1. **`daily_review.py`, step 5.** `adapter_runs = not (paper or absurd_error) and (mode != OBSERVE or
   settings.RL_LEARNING_DIAGNOSTICS_ENABLED)`. Load the factor table only when `adapter_runs` (today it is downloaded on every review,
   the paper lane's too). `if not adapter_runs:` keeps `wm` and its version, as the paper branch does today; the `observe` and `adapt`
   branches stay as they are. **In `adapt` the adapter always runs:** its weights are then the decision's, not a diagnostic.
2. **`scheduler.py`, `_scorecard_monthly_job`.** The job **stays registered**: it also mails the money-side auditor's report, which the card
   keeps. Switch off: build no scorecard and no learning evidence; mail the audit section alone ("Monthly audit <month>: <verdict>"),
   direct, as today. `failed` when the audit report cannot be built, `partial` when the mail is not accepted (it has not left since
   26 Nov, B-156), else `ok`. Job name: "Monthly audit and learning report". `rl.scorecard_enabled` still removes the whole job.
3. **`core/ops/watchdog/checks.py:268`, `monthly_scorecard_written`.** Switch off: `satisfied`, saying it is switched off. Without this the
   watchdog raises a false alarm from 1 January. The `milestones.yaml` entry stays (deleting one needs the owner's word).
4. **Tests that need the switch on set it themselves:** `test_learning_mode_sa039.py` (its `mode` fixture), `test_scheduler_scorecard_job.py`,
   `test_audit_monthly_section.py`, `test_job_runs_sa036.py` (`_scorecard`, `:725`), `test_watchdog_checks_more.py`
   (`TestScorecardWritten`), and look at `test_watchdog_engine.py:156`.
5. **New tests, seen failing first:** a review with the switch off calls neither the adapter nor `get_factor_regime`, writes no observation,
   leaves the weight file byte for byte the same, and gives the same decision weights and forecast revision as with it on; `adapt` with the
   switch off still writes its weights; the job with it off builds no scorecard or evidence and mails the audit section, with its three
   statuses; the check reads `satisfied`; `config.yaml` says `false`.
6. **Documents:** RL_DESIGN (daily flow line 5, the monthly line, 3.5, the settings table, 25), TECHNICAL_DESIGN (`:353`, "Learning mode"
   about `:1558`, the job table `:4473`, `:4901`), AGENTIC_DESIGN (`:32`, `:432`), PRODUCT_MAP (`:326`, `:526`), M4 (`:257`, `:277`), M9 (`:135`,
   `:175`), M11 (11.2, sections 5 and 6), README (`:175`). Then `python tools/architecture_map/model/generate.py` and both page builds.
7. **BACKLOG:** close B-299 (the daily factor-table timeout: nothing asks for it any more) and B-189 (the reports it is about are off).
8. **At the end:** the story becomes `blocked`: step C waits for PR-048, D for C, E four weeks after this deploys. Watch: after the first
   review on the new code, no new observation row, and the 1 January job row reads `ok` or `partial`, with no watchdog alarm.

## Not shown

- Nothing was run or changed: every line above is from reading the code on `7a569312`. Production was not read.
- That the four parts moved a past ADD. They can; how often was not measured.

## 3. Built, then parked unfinished (24 Dec 2026, autopilot `1224-2016-p20`, Sonnet 5.6)

Build sheet items 1 to 7 are on branch `story/CLEAN-003`, commit `3a6a0513` (base `a28d46b2`). **Not accepted:** no full suite, no
proof, no Opus check. `main` holds none of it.

**Targeted run (10 files):** 267 passed, 1 failed; after the fixes below, the new file alone gives 8 passed, 1 failed. Broad-except
guard OK; map and both pages rebuilt. `check_kt_docs.py` showed no errors before the last map edit.

**The three tries at `test_switching_off_changes_no_decision`** (the autopilot's three-tries rule, HARNESS-9, then stopped):

1. `KeyError: 'fb_output'`: the test named an argument the revision function does not have. Fixed (`revised_context`).
2. The two summaries differed: each `data_gate` row carries the time it was made (`ts`). Fixed (the test drops `ts`).
3. Failed again on the next run. **The cause was not read.** It may be a third test mistake or a real difference between a review with
   the switch on and off, so the claim "switching off changes no decision" is **not yet tested**.

Code inspection (not a test): in `observe` the adapter works on a copy, writes only the observation file, and `decision_weights`
returns the sector default whatever is stored.

**Seen on the way:** the watchdog no longer watches that the monthly job ran while the switch is off (its check was the scorecard
file); the job's own run record still shows it. `bundle_builder.py:398`'s docstring names a factor table the code does not read.

## 4. Finished and accepted (25 Dec 2026, autopilot `1224-2324-p2`, Sonnet 5.6)

**The failure of section 3 was the test's.** The shared helper wraps `_revise_remaining_forecasts` again on a second review, so the
switch-off run also appended to the first run's list. The test now copies the first list before the second run. Each run's one
revision is the same, and the stored files of the two runs are the same too (every JSON file but the proposal and the time fields).

**Opus check** (`checker`, Opus, xhigh; three turns: the diff, the fixes, the chart). Found nothing that reaches a buy, sell, size,
confidence, lesson or dossier input. Its findings, all fixed in `c74c935d`:

1. The mail alone named the previous month, but the money audit grades every call to date. Now "Monthly audit, record to date <send
   date>: <verdict>" (the test failed first).
2. Three guard tests ran on the shipped settings, where the adapter no longer runs, so they could not fail. They now run in `adapt`;
   with each guard removed in turn, the `absurd_error` and the paper test each failed.
3. Documents: `config.yaml`, the testing guide (04-F, 09-Q), M11, M4, CODEBASE, RL_DESIGN, TECHNICAL_DESIGN and the curated map.
   The missing failure message for the monthly job is B-353.

**Found by the full suite:** the redrawn measurement chart (M11.2) had neither an order nor a decision (the map logic test, in the
browser step). Redrawn with its decision, `fe0c2385`. **Left for a later touch of that chart:** its last line can read as if the
scorecard is mailed; it is only saved to a file.

**Tests:** full guarded suite on `fe0c2385`: 11,481 passed, 5 skipped, 1 xfailed; browser step 62 passed. Proof: `proven CLEAN-003:
fails without the change (1 error), passes with it (206 passed)`; the new test file against `main`'s product code: 8 of 9 fail (the
ninth is the `adapt` case, which holds on both).

**Not shown:** nothing was run in production. The no-change claim is tested with the dossier and re-forecasts switched off; for those
it rests on reading the code. Watch `CLEAN-003-W1`.

## Production

`CLEAN-003-W1` Passed, read 1 Jan 2027 23:41 IST (autopilot 0101-2337-p1): 53 observation files, newest review_date 23 Dec, 0 rows dated 25 Dec or later; scorecard_monthly 1 Jan ok with audit_emails 1; monthly_scorecard_written satisfied, never notified. Probe and output: `analysis_data/clean003/w1_*` (not in git).
