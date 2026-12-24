# HARNESS-33: every Claude session at work on the box, in one list (24 Dec 2026)

Light lane (autopilot tooling: no buy, sell, size, grade, ledger or access change). Autopilot session `1224-1545-p10`
(Sonnet 5.6), then `1224-1642-p11` and `1224-1754-p13`. **Accepted without a fresh-session review** (24 Dec, `1224-1942-p16`): merged as `841a6fa3`.
Base `728115e0`, branch head `93ff40c4`, digest of `git diff 728115e0 93ff40c4` `cb582a641be44fbabef6f30ada1ed385db8f1c6c01ad4128133f992cd71ae642`.

## What changed

- **agent-harness** `f93f8ae` (pushed; live in `status` and the status page): new `sessions.py` reads `/proc`, Claude
  Code's `<config>/sessions/<pid>.json` and the end of each transcript; `autopilot.sh status` prints it (10 s limit, a
  failure is said). Sessions grouped by model connection; working, waiting for a test run, idle or stuck; task, starter,
  last write; one line when a run is on and no model works. Titles and tasks only. Tests `tests/test_harness33.py`,
  two in `tests/test_story_suite.py`.
- **StockAgent**, branch `story/HARNESS-33` (`4f068d40`, `39ef3d22`): the phase brief shows the other sessions with the
  files and folders they touched (900 bytes); AGENTS.md step 1 names the part.

## Check

Opus 5.6 at xhigh, subagent `checker`, on the uncommitted diff (no packet: a suite held the box). It ran no code. All
seven defects fixed, each with a test: a checker beside a suite read as "waiting"; `commit -qm` not seen; an unrelated
session given as why the runner stands; a left branch still shown; the brief's cut note pointing nowhere useful; the
second shell form not recognised; `status` untested. Also fixed: a 10 s limit, one unreadable session no longer hides
the rest, quiet headless runs, a test's copy of the runner counted as the runner, both `run.sh` named alike, follow-up
ids cut. **Not re-checked** after the fixes.

Left as is: an app chat with no title shows Claude Code's derived name; "works in" counts folders only read; file paths
and branch names in the brief are not redacted (the brief stays in a phase's context). `rescue.py`'s own shell test
misses the second shell form too: BACKLOG B-350.

## Tests

`autopilot.sh proof main..story/HARNESS-33` (24 Dec, `1224-1642-p11`): `proven  HARNESS-33: fails without the change (1 failed,
17 passed), passes with it (31 passed)`; 0 not proven. Full suite on `39ef3d22` started 16:43 IST in the clean copy.

`test_phase_brief_token1.py` 31 passed (before the last commit's two-line change to the cut note; rerun by the suite).
Harness: `test_harness33.py` 29 passed; with `test_story_suite.py` and `test_token1.py` 78 of 81 passed, the three
failures were test expectations, fixed and rerun (32 passed). Seen live: six sessions listed, 0.2 s.

That run failed (24 Dec 17:23): 1 failed, 11,470 passed; the failure was the map's guard, `model.json` stale for `scripts/docs/phase_brief.py`; the browser step passed (62). `1224-1754-p13` regenerated `model.json` and `TREES.md` (`93ff40c4`, generated files only; the map's `check.py` passes). The paper's survivor check held the suite lock, so `autopilot/runs/harness33-suite.sh` (detached, not committed) pauses the planting, waits for the lock, runs `proof main..93ff40c4` and `suite start`, and writes `runs/harness33-suite.done`.

Suite on `93ff40c4` (clean copy, 24 Dec 18:28 to 19:07 IST): **passed**, 11,471 passed, 5 skipped, 1 xfailed; browser step 62.
`proof main..93ff40c4`: `proven  HARNESS-33: fails without the change (1 failed, 17 passed), passes with it (31 passed)`;
0 fix(es) and 1 other change(s), 0 not proven. No code on `main` had moved since that commit. After the merge the phase
brief listed the other sessions (one idle session of another track, two silent).
