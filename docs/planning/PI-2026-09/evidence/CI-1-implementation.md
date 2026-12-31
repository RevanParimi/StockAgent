# CI-1 implementation receipt (light)

31 Dec 2026. Lane light (CI and scripts; nothing is bought, sold, graded or read by users). **Accepted without a fresh-session review**
(31 Dec 2026, autopilot 1231-1130-p15). Built by autopilot 1231-0850-p2 (code, handed over unrun), finished by 1231-0857-p3 (both Sonnet 5.6). Base `8a2ec6f0`.

## What changed
- `ci.yml`: the Python job runs in four processes (`pytest-xdist==3.8.0`, absolute `tests` path); the browser job is five jobs
  (screens, member, figures, atlas, ui); pushes to `ci-trial/**` also start CI.
- `tests/hermetic.py`, `conftest.py`: what a test process sees outside any test reaches the main process; a process that
  ends unsaid fails the run. `ci_annotations.py`: a `CI counts` notice.
- `scripts/ci/ci_trial.py` (new), `check_github_ci.py --branch`.
- Harness (`agent-harness`): `prepush-suite.sh` runs the trial's two steps around the suite; `goals.py` (new, Sundays) reads the
  two goals and tells the inbox of a miss.

Decisions: xdist instead of four parts (the cloud trial's 229 s against 703 s); five browser groups instead of three steps
(the screens step alone took 397 s); `goals.py` lives in the harness, which already reads production's log; the trial stops
after 15 compared pushes, five more than the rule needs, since GitHub can give a push no verdict.

## Opus check (checker, Opus, xhigh; read only, beside FIX-098's suite, from `git diff` since no packet could be built)
Sound: no browser test dropped, the gate cannot hold a push or change a verdict, publishing comes after the secret scan.
Fixed, each with a test:
1. A partial production read counted as "goal met" and could repeat the inbox line all day: now it judges nothing as met,
   and an unread week is tried once a day.
2. A box run stopped for memory or time was dropped: it is now recorded and can be a MISS.
3. A box failure was not flagged when GitHub was red for another reason: each box test is now looked for by name.
4. A test process dying after its tests left the run green (seen: exit 0 without the fix): it now fails the run.
5. A test that conftest registers every hook; the xdist skip is gone. 6. The trial could stop short of ten. 7. A test that a
   commit with a secret never reaches GitHub. Also: opens not answered 200 are counted out loud; PRODUCT_MAP's CI sentence.
Also found here: a second passing run of a commit forgot the first run's failure (fixed, tested).
Not fixed, with why: a gate run by hand reads an older `last_suite.log` (only the runner runs it); a GitHub re-run by hand
inflates one time (rare, visible); two tight time limits may fail now and then in four processes (the trial will show).

## Tests
Targeted, after the fixes: `test_ci_trial_ci1`, `test_ci_annotations_fix051`, `test_ci_checks_fix035`, `test_hermetic_boundary`,
`test_dependency_lock_sa033` pass; harness `test_goals`, `tidy`, `evening`, `scan_secrets`, `harness10`, `harness34`,
`push_copy`, `box_events`, `est_calib`, `push_beside`, `rescue`, `routines` pass (the harness's whole suite was not run).
Guards pass; map and Atlas rebuilt; `proof main..story/CI-1`: proven. Harness half: agent-harness `f8c66ff`.

**On `210ed1b6`** (main merged in; reviewed diff's digest `42e4f7b4aeca2e53`, planning records left out), 31 Dec 2026:

| | Passed | Skipped | Expected failure | All | Time |
|---|---|---|---|---|---|
| The box (guarded, clean copy) | 13,096 and 59 = 13,155 | 5 | 1 | 13,161 | 32 min |
| GitHub (run 52908874094, `ci-trial/first`) | 13,151 | 9 | 1 | 13,161 | 275 s |

The same number of tests in both places, so none was dropped; four that pass on the box are skipped on GitHub (which four was not
looked up). Main's code had not moved since that commit when it was merged.

## Trial and watch
`CI-1-W1` (in this commit): after 10 compared pushes, `ci_trial.py report` against the card's pass rule.
