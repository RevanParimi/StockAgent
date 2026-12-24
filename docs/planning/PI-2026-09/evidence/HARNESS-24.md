# HARNESS-24: after a test run, a push or a deploy, check it really happened and say so

**Done 24 Dec 2026** by autopilot `1224-1645-p12` (Sonnet 5.6, light lane: autopilot tooling, no buy, sell, size, grade, ledger
or access change). **Accepted without a fresh-session review.** Built and checked earlier by account a's third session
(`devops-product/harness-24/out/HARNESS-24-receipt.md`: what already existed, what was built, its limits); this session merged it.

## What changed (agent-harness only)
| Commit | What |
|---|---|
| `457b77d` | `bench_run.make_settings` leaves the new hook out of bench and paper-review sessions (HARNESS-32's note) |
| merge of `chain/harness-24` (`3204a82`) | `effect_check.py`, its tests, the shared failure count in `three_tries.py`, one README bullet |
| `d2e3811` | the three `settings.json` entries (switched on); the hook does nothing for run id `work` |
| `decbbf3` | the check's finding: a rail that shares an entry with the hook stays |

The `work` guard is there because the planting (`plant.py keep`) was started before this merge: it holds the old bench code
and copies the new entry into its sessions. In those the hook returns at once, saying and writing nothing.

## Checks
- Each of the three changes of this session had its test fail first, then pass. `autopilot.sh proof` covers only
  StockAgent's folders, so this was done by hand.
- The settings a bench run builds from the new `settings.json` equal the ones from before the switch-on (compared: true).
- The whole harness set in the live folder, holding the suite lock, planting paused: **1,403 tests, OK** (6 skipped, 1,268 s).
- **Opus check** (`checker`, Opus, xhigh; on the merge, my changes and `3204a82`, which no one had read): **accept, no
  must-fix.** No packet: the harness tests had started, so it only read. Four lesser findings:
  1. **Not fixed:** once Railway's watch paths are switched on, a documents-only push deploys nothing and the hook would
     say "no change" for that push for a day. Do it with `SA-037-W1`'s step that switches them on.
  2. Fixed (`decbbf3`).
  3. **Not fixed:** `3204a82` can credit a refused background suite with another run's verdict, when a second guarded run
     starts in the same checkout inside its window. Rare; the push gate still runs the full suite on the exact commit.
  4. Added to the README's "Not seen": a command behind `flock`.
- **Pushed:** agent-harness `decbbf3`; `effect_check.py push` answered "confirmed". Worktree `devops-product/harness-24/app`
  removed (the branch stays). HARNESS-32's "not yet seen" is now seen: this phase wrote `runs/1224-1645-p12.tries.json`.
- **Not yet seen:** the hook in a real phase of the live runner. The next phase's first test run should show a line
  starting `EFFECT CHECK:` and write `autopilot/runs/<id>.effects.json`.

## Undo
Take the three `effect_check.py` entries out of `autopilot/settings.json`.

## HARNESS-36 stage 0 figures
- **Minutes to settle this merge:** 27 (17:24 to 17:51 IST), after 37 waiting for HARNESS-33's suite.
- **Extra suites:** no StockAgent suite; one full run of the harness set, and one stopped part way for the check's fix.
- **Faults found only when combined:** none in code. One in the steps: a filter in `bench_run` alone would not have
  reached the running planting, which had loaded the old module.
- **One lane held another:** this phase waited from 16:46 to 17:23 for HARNESS-33's suite; account b's UI test held the
  harness tests back for a few minutes; the planting was paused while they ran.
