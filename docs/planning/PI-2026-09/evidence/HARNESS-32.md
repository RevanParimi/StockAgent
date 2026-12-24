# HARNESS-32: merge the harness-chain branch (HARNESS-9, 10, 11) into the live autopilot folder

**Done 24 Dec 2026** by autopilot `1224-0800-p3` (Sonnet 5.6, light lane: autopilot tooling, no buy, sell, size, grade, ledger
or access change). **Accepted without a fresh-session review.**

## What changed
| Where | Commit | What |
|---|---|---|
| StockAgent | `f0b22d50` (led `HARNESS-10`) | `harness.toml` (the values the runner had fixed in its code); one docstring sentence in `scripts/ci/push_window.py`; `CODEBASE.md`; the map's `model.json` and `TREES.md` |
| agent-harness | `dd8a629`, pushed | the merge of `chain/harness` (`592975a`) and, in the same commit, the hook switch-on in `settings.json` |

Receipts of the three stories: [HARNESS-9](HARNESS-9-implementation.md), [10](HARNESS-10-implementation.md),
[11](HARNESS-11-implementation.md). The worktree `devops-product/harness-chain/app` is removed; the branch stays
(`chain/harness-31` and `-24` are built on it).

## Checks
- `test_harness10` with the merge uncommitted: 27 of 27, nothing skipped (old and new runner build the same phase script
  and prompt).
- The whole harness set in the live folder, switch-on applied, holding the suite lock: **1,176 tests, OK** (1,096 s).
  This is the first fully green run; the chain's worktree and clones never were.
- StockAgent: push-window and map tests 227 passed; the project guards passed; `config.py` on `main` and on `f0b22d50`
  exit 0; `autopilot.sh proof origin/main..main`: 0 not proven (`HARNESS-10` exempt, a docstring). No StockAgent suite
  (the card); the runner's push runs it on the exact commit.
- `autopilot.sh status`: no `CANNOT START OR PUSH` line. The live hook with no run id exits 0.
- **Opus check** (`checker`, Opus, xhigh, on the integration only): **accept**. Three conditions, all followed:
  StockAgent committed on `main` first (else the running runner's push would exit 9); the switch-on staged into the merge
  commit (else an abort would leave hooks naming a missing file); the `Proof-exempt` line for the docstring. One small
  point fixed after it: a comment in `harness.toml` (comments only; `config.py` run again on the commit). Left: the two
  map pages show the old line count of `push_window.py` until their next rebuild, which the map's README allows.
- **Not yet seen:** the hook in a real phase. The next phase's `autopilot/runs/<id>.tries.json` must appear after its first
  Bash or file edit.

## For the later merges (from the check)
- **HARNESS-24:** its `PreToolUse` entry would pass through `bench_run.py` (`make_settings` keeps `PreToolUse`) into the
  paper's review sessions, which set `AUTOPILOT_RUN_ID=work`. Filter it out there or hold the switch-on while the paper's
  main run is going.
- **HARNESS-34:** `config.py` refuses unknown and missing settings and takes one window. A new format needs a `config.py`
  that reads both for a while, or neither repository can go first.
- **HARNESS-35:** `RULES-CHECK.md` wants `hold_story` empty; `config.py` refuses an empty value.
- **HARNESS-31 and 24:** merge `chain/...` branches as real merges, not squashed; they then merge with each other cleanly.

## HARNESS-36 stage 0 figures
- **The chain lane:** 23 Dec 16:24 to 24 Dec 01:45 IST, three sessions on account a (`1223-162456-h1`, `1223-185533-h2`,
  `1223-214506-h3`), two usage-limit waits. It began after HARNESS-29's session ended.
- **Minutes to settle this merge:** 37 (08:00 to 08:37): 16 waiting for the paper's lock, 18 running the harness set.
- **Extra suites:** no StockAgent suite; one run of the harness set.
- **Faults found only when combined:** none in code; three in the merge steps (the conditions above).
- **One lane held another:** the planting's survivor check held this merge 08:01 to 08:17; this merge then kept the
  planting paused 08:17 to 08:38.
- **Box alerts:** `TASK_LIMIT` 23 Dec 13:43 (700) and 24 Dec 04:01 (704), both with second sessions running.
- **Tokens per hour of each lane:** not taken here; the harness log has them under the session ids above.
