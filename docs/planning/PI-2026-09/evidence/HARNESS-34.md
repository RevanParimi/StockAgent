# HARNESS-34: push in any job-free window (24 Dec 2026)

Light lane (operations and tooling). Two sessions, both Sonnet: `1224-1051-p5` (the rule) and `1224-1058-p6` (the rest).
Card: devops-product `docs/RULES-CHECK.md` part F (476 recorded job runs and 9 deploys).

## What was built

- **One copy of the rule**, `scripts/ci/push_window.py`: the windows come from the app's own job timetable (the
  scheduler, built and not started) plus how long each job runs; closed before the 16:30 review and on the 1st until the
  monthly jobs are over. `--for MIN` asks that it stays open; `--live` asks the running app (`railway ssh`, read-only)
  for a job that runs now or a run started by hand. Anything that cannot be read means closed.
- **Runs started by hand leave a mark** while they go (`core/ops/background_owner.py` `manual_run`): the daily review and
  backfill, the forecast, the advisor, discovery, the brief, the weekly review, the audit backfill, a new stock's envelope
  and the start-up self-heal. The one new delete (the mark itself) is listed in `deletions_allowlist.txt`.
- **The runner** (agent-harness): `[push] check` in `harness.toml` replaces the fixed window. It asks `--for 45 --live`
  before the suite and `--live` in the copy just before the push; "no" is asked again; one push a window; documents alone
  go only in the four hours from `docs_alone_from` (now 04:00) or once a day old; the prepush gate exits 6 when another
  guarded run holds the box, so no proof runs beside a suite in a daytime window.
- Records: M12 "When to push", CODEBASE, HANDOFF's rule, the owner's CLAUDE.md section 3.

## Checks

- Replayed over the recorded runs (29 Nov to 23 Dec, 476): 12.3 open hours a day; no scheduled run met. The two it would
  have met are reviews started by hand (2 and 18 Dec), which `--live` now sees once this is deployed.
- `--live` against production on 24 Dec 11:03 IST: project carefree-renewal, health 200, heartbeat 13 s, nothing running.
- Tests (24 Dec 11:19-11:40): StockAgent's related files 1,142 passed (one old expectation of the window's line in
  `test_phase_brief_token1.py` updated, then its 29 passed); agent-harness 273 passed, then `test_harness34.py` 14.

## Opus check (opus, xhigh; session `1224-1140-p7`, Sonnet, which finished the story)

Verdict: fix three before commit. All fixed, each with a test unless said:

1. A hand-started run over 6 hours stopped holding the push: the age rule is gone; a mark carries its process's start time, so a reused number is told apart.
2. The check read the new commit's timetable, not production's: the probe now builds the deployed app's own timetable (its settings too) and holds the push for a job due in 40 minutes.
3. `ssh` could read the runner's terminal and hang: no stdin in either place, its own session, the whole group ended on timeout.
4. A stale `flags/push_held` would refuse `suite start` in daytime windows under the old runner: removed once, by hand, after the commit. The flag is now set only when the push could have gone.
5. An unfinished checkout could answer the check: it is asked in the clean copy of the commit that goes out.
6. One lost ssh answer threw away a passed suite: asked up to 3 times.
7. A held box lock (the paper's planting) is seen before the app is asked or a copy made, and said once.
8. The runner's scan-secrets tests used the real home's suite lock: a home of their own (test-only).

Low findings: an empty timetable now means closed; `ask_app` and `_checkout` have tests; M12 names the runs that are marked;
old texts corrected. Left: B-348 (unmarked analyses and scripts; `decide.py`). Documents alone: about one hour a night.

The checker asked for two live runs; done 24 Dec 12:05 IST from a worktree, in a tmux terminal: `open until 14:20`, rc 0, 5 s.

**Second check** of the fixes (same checker): fine to commit; nothing can push while a job the app knows of runs or is due.
It found three smaller runner faults from asking in the copy, all fixed with tests: the running app was asked every 5 minutes
after a window's push; one failed fetch or copy ended the waiting runner; `push_held` was set when the push could not have
gone. Its fourth (a fresh copy every 5 minutes while closed) is B-349. The last three runner fixes are read by no checker.

## Tests and proof

- Full suite through the guard, 24 Dec 12:23-13:02 IST, on the committed app code: 11,467 passed, 5 skipped, 1 xfailed; browser 62.
- Runner: all 1,244 tests once (one protocol sentence restored after), then, after the last fixes, the seven files that cover
  pushing: 209 passed. `test_harness34` against the runner without the change: 16 failed, 3 passed.
- `autopilot.sh proof`: `proven  HARNESS-34: fails without the change (1 failed), passes with it (89 passed)`.
- Guards: handoff size, resume, watches, deletions, broad except, KT docs: OK. Not pushed by the phase (the runner's job).
- To go live: restart the autopilot (`stop autopilot`, `start autopilot`); `flags/push_held` removed by hand after the commit.

## Production read, 25 Dec 11:00 IST (autopilot 1225-1058-p17; read-only, CLAUDE.md section 9)

`HARNESS-34-W1` **passed**. The runner's push of 25 Dec 02:03 IST (faf433b) fell in a window `push_window.py --at` calls open; the new version took over about 02:18; no job was due from the push to 06:25, and the jobs after it ran `ok` or were skipped by their gate on faf433b; no 'job timetable cannot be read' line in the log.
