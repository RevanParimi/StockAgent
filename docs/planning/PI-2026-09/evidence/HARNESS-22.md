# HARNESS-22 — The Opus check starts from the `checker` agent and the packet

Autopilot `1219-1104-p2`, 19 Dec 2026, Sonnet 5.5 at high; light. Accepted without a fresh-session review (a fresh Opus subagent checked the change).

## What changed (harness repo)

- `agents.json` (new): the `checker` definition exactly as `check_bench.CHECKER` measured it, plus `model: opus`, `effort: xhigh`.
- `autopilot.sh`: every phase is started with `--agents`; a file `claude` would refuse is logged and the phase starts without it.
- `protocol.md`: the check is a `checker` subagent started from the packet; how to build the packet; general-purpose as the fallback.
- `bench_packet.py --keep-html`: leaves out only the map's built pages and `model.json`. Without the flag it is unchanged, because
  EFF-50's remaining runs copy this file and the measured arm must stay the same.
- "Where else the check is named" (the card): the other mentions are general ("the Opus check is still owed") and need no change.
  A fresh review is its own session and reads the diff itself; unchanged.

## Proof

- `tests/test_harness22.py`: 7 tests, 5 subtests. Each was seen failing first, apart from the two that hold what must not change
  (the check's coverage, the bench's packet).
- All non-UI harness tests: 855 passed in three parallel groups (92, 216, 547), before the last change (the flag's name); after it
  `test_harness22` and `test_bench_run` again, 95 passed. StockAgent's record tests: 403 passed; watch, resume, handoff and deletion guards OK.
- The first single-process run had 3 failures. One was real: `test_bench_run`'s guard (nothing a measured session can read may say it
  is measured) caught the new docstring, since the bench copies this file beside its sessions; reworded, and the flag, first `--live`,
  renamed. The other two, in `test_proof`, did not come back and their cause is not known (B-308).
- Live, on `claude` 2.1.353 (account b, one tiny session, about $0.03 at API prices): `checker` registered; a spawn with no model or effort
  named ran on Opus 5.5 at `xhigh` with exactly Bash, Read, Write, Edit.

## The Opus check of this change

general-purpose (this runner has no `checker` yet), Opus at `xhigh`, from the packet. No instruction of the old rule is lost. Found and fixed, tests first:

1. **Medium:** the packet silently left out every `.html` file, the app shell `src/frontend/prototypes/index.html` among them (`--keep-html`).
2. A new, untracked module passed the broad-except guard in the packet (`git add -N` first; then `git reset`, which the re-check found
   was needed: intent-to-add entries break `git stash`).
3. The card path failed from the harness repo (absolute now).
4. The runner passed definitions `claude` exits 1 on, which would have stopped the runner after two phases (tighter check).
5. A change in two repositories gets one packet each. 6. The packet runs only `test_*.py`: the brief names other tests.

The fixes, the docstring and the rename were each given back to the same checker; nothing is left open.

## Cost before (the watch compares against this)

92 Opus subagents under Sonnet phases, 5-19 Dec (`logs/harness.db`, `token_report` prices; a few may not be checks):
median $3.03, mean $3.13, median 5.46M tokens, median first context 35.9K. HARNESS-20's bench: $2.67 a check today, $1.71 with the packet.

## Open

- **Reaches phases from the next `autopilot.sh start`:** a runner keeps the launch function it started with; `protocol.md` is read per
  phase, so the running runner's next phase gets the new rule and uses the fallback (general-purpose with the packet: not measured).
- **`HARNESS-22-W1`** (deadline 31 Dec): the first live checks, read for misses and cost.

## Observed

**25 Dec 2026, `HARNESS-22-W1` passed** (autopilot `1225-1107-p18`, Sonnet 5.6; read-only on the build box).
Since the first start after the commit (19 Dec 10:57 IST), Sonnet sessions ran **67 Opus checks: 65 by
`checker`**, 2 by the `general-purpose` fallback (both on 19 Dec). Cost at API prices (`logs/harness.db`):
`checker` median **$1.92**, mean $2.35, median 1.74M tokens, first context 15.7K; first checks alone (48, no
re-checks) median $2.10, mean $2.57. Before: median $3.03, so 37% lower (31% for first checks). The count
includes account b's lane sessions, and the model moved from 5.5 to 5.6 (same prices). **Misses:** none found:
no BACKLOG entry from B-308 on, failed watch or history event since 19 Dec names a fault a later review,
watch or production failure added to a change a `checker` had passed. A fault not yet seen would not show.
