# HARNESS-10 receipt: `harness.toml` per product, read by autopilot.sh in place of fixed values

Built 23 Dec 2026 by the chain session on account a. Code: agent-harness branch `chain/harness`. **Not merged**: MERGE.md has the
order; StockAgent's file (`harness-chain/out/harness.toml`) is committed first, or the runner does not start.

## What was built
- `config.py` (standard library, `tomllib`): reads `harness.toml` as committed on `main`, checks every value, prints shell
  assignments (`CFG_*`). `harness.toml.example` (invented values). README section.
- `autopilot.sh`: the time zone, `--add-dir` workspace, state folder, owner log, push copy and its links, tracker, push window
  with its never-days and blackout, documents-only hour, hold story and the product's Python now come from the file.
- `prepush-suite.sh`: the suite command, its log and time limit come from the file **of the commit being tested**; exit 9 when
  that file is missing or bad.
- `ARCH-STATE.md` (devops-product): D2 records that the brief takes the place of D0 and of AH-1 to AH-8, in the owner's words.

## "Done when", line by line
| Line | Proof |
|---|---|
| First thing: ARCH-STATE says the brief replaces D0 and AH-1 to AH-8 | D2 under "Decisions so far", with the owner's sentence of 14 Dec. |
| The existing tests pass | See "Tests". Three existing tests changed, listed below. |
| Phase script and prompt byte-identical for the same inputs (a test compares them) | `test_harness10.ByteIdentical`: main's runner and the new one in the same sandbox, five cases (light on a, decision path on b with another budget, lean start and its settings, triage with its P0 phase, the run id's zone). A planted one-character change in the launch line failed it. |
| A missing or bad file stops the start with a clear message (tests) | `test_harness10.Refused`: no file, only in the working folder, not TOML, over 30 bad values; the last line says `Not started: <file and reason>`. |
| Push window exceptions (1st, Monday 03:00-04:00) | `SameWindow` (99 moments, old against new) and `TheWindowFromTheFile` (from the file into `in_window`; stays after the merge). |
| Suite command is the memory guard, never bare pytest | StockAgent's file names `scripts/ci/guarded_suite.py`; bare pytest is refused. |
| State folder is a setting, its value today's folder; nothing moves | `paths.state`; any other folder is refused for now. |

## Decisions (by the card's recommendation; owner away)
- Read **as committed on `main`**, not from the working folder: an unfinished edit or a story branch in the checkout changes
  nothing (StockAgent's checkout was on a story branch while this was built).
- Every setting required, no unknown one accepted: a mistyped `blackout` cannot silently drop the Monday gap.
- The repository path is not in the file (the design sketch had it): the runner needs it to find the file. It stays
  `AUTOPILOT_REPO` with the old default.
- A state folder other than the harness's own is refused: the hooks and tools still write beside their code.
- `docs_alone_from` added (HARNESS-30 landed after the card): it belongs to the push window.
- The box check speaks before the file check, as before for a box event.

## Changes to existing tests
- `test_pretool_bash` and `test_expiry`: one quoted line of `autopilot.sh` each, renamed.
- `test_push_copy.test_a_main_or_an_origin_that_cannot_be_read`: `main` is now broken during a phase, not before the start
  (with no readable `main` there are no settings, so nothing starts).
- Shared sandboxes (`test_box_events`, `test_scan_secrets`): they now copy `config.py` and commit a `harness.toml`.

## Check
The `checker` agent (Opus, xhigh). First look: runtime accepted; one test gap to close (nothing carried the never-days and the
Monday gap from the file into the window) and eight lesser findings. Taken: all but one (with a bad file the runner stamps UTC and
`agentlog.py` reads only IST lines: named in the README). Second look: **accepted**; it ran the real `config.py` on StockAgent's file at the gate (in the push copy) and at start, and
found no way a correct file holds the push. Three small remarks: the `MERGE.md` order (moved), and two left as they are: with a
bad file and causes waiting the evening scheduler retries each minute and logs each try; a guard that takes the word `pytest`
as an argument is refused and would need a wrapper.

## Tests
- **Tests first:** all 20 first tests failed with no `config.py`; with `config.py` alone, 31 failures and 2 errors on the runner's
  behaviour. The checker's fixes were added as tests too: the new refusals failed before their code; the tests of behaviour that
  was already right were each proven by breaking it (weekday numbering, never-days, the zone, the owner log, exit 9: all caught).
- **Found by the tests:** `eval` had overwritten an exported `SUITE_LOG` that the suite inherits. Every value `config.py` prints
  is now named `CFG_*`, with a test that exported names reach the suite unchanged.
- **Whole set, 1,144 tests**, in a scratch clone laid out like the live folder (`3044ad2`, 23 Dec 20:24-20:45 IST, no suite
  running): 4 failures, 8 errors, 16 skipped. The 8 errors were my clone lacking the `CLAUDE.md` and `AGENTS.md` that
  `behaviour.py` reads beside the folder: with them, `test_behaviour` is 73 OK. The 4 failures (`../autopilot` path, one
  task-guard name check) happen the same at the base commit `f3293bf` in the same layout. So none is from this story, and the
  set has **not** been seen fully green; the merge phase runs it in the live folder. A first run from a clone under `/tmp` showed
  81, because the safety rails treat `/tmp` as scratch.
- Before this story the runner's test files gave 338 tests, 1 failure (a live-folder path).

## Limits (not from the file yet)
- Other tools keep their own fixed paths: `prod_triage.py`, `proof.py`, `evening.py`, `box_events.py`, `box_health.py`,
  `agentlog.py`, the hooks, `settings.json`; the prompts and account folders too. HARNESS-13 and 14 are where they move.
- `owner_log` moves the runner's notes only; the box tools write to their own default.
- **The push gate's command now lives in the product:** a commit in StockAgent's `harness.toml` changes what gates the next push.
  Refusing bare pytest catches the plain mistake and no more (a script that calls pytest, or `true`, passes).
- The runner keeps what it read until its next start.

## Merge (HARNESS-32, 24 Dec 2026)

Brought into the live autopilot folder by HARNESS-32 ([receipt](HARNESS-32.md)); the statements above about the branch not being merged or switched on were true when written.
