# HARNESS-31: a story's full suite runs in a clean copy (merged into the live autopilot folder)

**Done 24 Dec 2026** by autopilot `1224-0840-p4` (Sonnet 5.6, light lane: autopilot tooling, no buy, sell, size, grade,
ledger or access change). **Accepted without a fresh-session review.** Built on branch `chain/harness-31` by a second
session on account a (Opus-checked there three times); this phase merged it, showed line 4 and recorded it.

## What changed
| Where | Commit | What |
|---|---|---|
| agent-harness | `4c60a97`, pushed | the merge of `chain/harness-31` (`63ea84c`) onto `dd8a629`; clean, nothing edited |
| autopilot run files | not in git | `flags/push_held` set (see "Until the restart") |

`autopilot.sh suite start|result|status|stop` runs a named commit's full suite in a clean copy of its own, so the checkout
stays free; the next phase starts while the runner tests a push; `autopilot.sh pushing [wait]`. The builder's receipt,
with the tests and the accepted limits: `devops-product/harness-31/out/HARNESS-31-receipt.md`. The worktree
`devops-product/harness-31/app` is removed; the branch stays.

## Done when
1 to 3: the builder's tests (stand-in suite), and line 4's run below was the real suite in the real copy.
**4, the same counts, holds.** Commit `9d523008`, 24 Dec, both through the memory guard, the paper's planting paused:

| Where | Main step | Browser step | When (IST) |
|---|---|---|---|
| Clean copy (`suite start`) | 11,434 passed, 5 skipped, 1 xfailed (880 s) | 62 passed (1,824 s) | 09:19 to 10:04 |
| Checkout (`guarded_suite.py`) | 11,434 passed, 5 skipped, 1 xfailed (955 s) | 62 passed (1,601 s) | 10:05 to 10:48 |

## Checks of the merge
- The whole harness set on the merged, uncommitted tree: **1,232 tests, OK, 6 skipped** (1,590 s).
- The changed tests again, in the checker's packet: 212 passed, 23 subtests.
- **Opus check** (`checker`, Opus, xhigh, on the integration only): **accept**, nothing to fix before the commit. It read
  only. Its findings:
  1. **Until the restart** the running runner keeps its old functions but phases read the new `protocol.md`: its push does
     not wait for a story's suite (nothing wrong could be pushed; the night's push could be lost, and the proof could run
     beside the suite and add a false "not proven" line). Handled: `flags/push_held` set, so `suite start` is refused
     while the window is open and commits wait; the note in HANDOFF.
  2. Until the restart, `pushing`, `status` and the `proof` refusal do not see an old-runner push (manual sessions only).
  3. Small, with HARNESS-9 (confirmed here): a red `suite result` counts as a try on each read, and a passing one clears
     no earlier error. BACKLOG B-347.
  4. `MERGE.md` step 1 ("NOT RUNNING") does not appear while commits wait: `stop`, wait for "a start takes it over", `start`.

## Until the restart
The running runner started before the merge. No `suite start` from 23:20 to 06:20 IST; run `autopilot.sh suite status`
before any test. A restart (`autopilot.sh stop`, then `start`) switches on the push beside a phase. Not yet seen: a
phase's suite outliving its phase window, and a push beside a phase.
**Over since 24 Dec 22:25 IST** (read 25 Dec): a start took over the waiting runner, which loads the script afresh (`exec`); again 25 Dec 11:52.

## HARNESS-36 stage 0 figures
- **Minutes to settle this merge:** about 45 (08:41 to about 09:25 IST): 27 the harness set, 11 the packet, 5 the check.
- **Extra suites:** two StockAgent full suites (line 4, 89 minutes) and one run of the harness set.
- **Faults found only when combined:** none in code; one in the switch-over (finding 1).
- **One lane held another:** this phase paused the paper's planting 08:41 to 10:48 (its running attempt ended 08:52, so
  the harness set ran beside it for about 10 minutes). Account b's lane ran beside both suites with documents only.
