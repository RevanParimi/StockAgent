# TOKEN-5: the replay pilot (H3 of the token study): receipt

Status: **in progress.** Light lane (autopilot tooling and runs in a scratch copy; no buy, sell, size,
grade, ledger, access or production change). [Card](../stories/TOKEN-5.md). Study:
`/home/coder/project/paper/token-study/TOKEN-STUDY.md`, section 8.

## The plan (step 1), written before any run

This section is committed before the first run; the commit that holds it is the timestamp (its hash
is in the line "Plan commit" at the end of this section). Nothing in it changes after the first
pilot run, except by a dated note below that says so and why.

**Hypothesis H3.** A lean start (no claude.ai connectors, no engineering plugin, no Artifact tools)
leaves the agent's task work W unchanged by more than 20%. W := R - S x n + R_sub, per run: R the
tokens re-read over the main session's model calls (input + cache reads + cache writes), n the number
of calls, S the context at call 2 (the fixed start, study section 4.3), R_sub the re-read of the
subagents' calls. Counting follows `paper/token-study/split.py`.

**Runs.** 3 stories (FIX-046 `a28b467`, FIX-051 `8484cac`, FIX-053 `9034441`: accepted, single-session,
light, each with tests of its own) x 2 lean + 2 full = 12 runs. Each run is one fresh `claude -p`
session on Sonnet at high effort (a light phase's), in a scratch clone outside `/home/coder/project`
at the story's parent commit. Only the start type differs: lean = `--strict-mcp-config`, the
engineering plugin off, `Artifact`, `ArtifactData` and `ArtifactComments` refused; full = none of
these. Both sides refuse `git push`, `railway` and `gh`; the clone has no remote and none of the
story's later commits; the session's environment holds no Railway or Claude Code session variables.
The runner's hooks are not in the replay's settings (they write the runner's status files); the
permission rules are the same. The input is the replay prompt (in `autopilot/replay.py`) and the
story's card. The session is told not to run the whole suite (the box's memory rules) but its own
tests and the guards.

**Seed and order.** Seed `TOKEN-5 pilot 2026-12-07`. The 12 slots are sorted by
`sha256(seed|story|side|k)` (hex), so no library version can change the order:

| # | story | side | k |
|---|---|---|---|
| 1 | FIX-051 | full | 1 |
| 2 | FIX-053 | lean | 2 |
| 3 | FIX-053 | full | 2 |
| 4 | FIX-051 | full | 2 |
| 5 | FIX-046 | full | 2 |
| 6 | FIX-053 | lean | 1 |
| 7 | FIX-053 | full | 1 |
| 8 | FIX-046 | lean | 1 |
| 9 | FIX-051 | lean | 1 |
| 10 | FIX-046 | full | 1 |
| 11 | FIX-046 | lean | 2 |
| 12 | FIX-051 | lean | 2 |

Runs go one at a time (a lock file), never with a phase's suite or a push; at most 12 a night.

**Exclusion rules** (a run that is excluded is run again in its slot; every exclusion is listed with
its reason): a usage limit or crash; a timeout (3 h); fewer than 3 model calls or no transcript;
nothing committed in the copy; the session's tool list shows a start other than the side drawn.
A run is never excluded for being large or small.

**Measures per run** (counts only): n, S, R, R_main, R_sub, W, output tokens, the start level seen in
the tool list, missing-tool errors (`token_report.missing_tools`, subagents included), commits,
diffstat, the held-back tests (the files the real commit added or changed are put back after the run
and run with `.stockai/bin/python -m pytest`) and the guards (`check_broad_except`, `check_deletions`,
the map's `check.py`).

**Analysis.** Per story, d = mean(log W of lean runs) - mean(log W of full runs). sigma = the pooled
standard deviation of log W within a story and side (degrees of freedom: sum of runs - 1 over the
cells). The mean d over stories gets a one-sided 95% upper bound, **the larger of two**: from sigma
(`sigma x sqrt(sum 2/r) / k`, t with sigma's degrees of freedom) and from the spread of the d's
between stories (t with k - 1). N = ceil(6.18 x sigma^2 / 0.033).

**Pass rule.** All three: (1) the upper bound is below log 1.20 = 0.182; (2) lean passes the held-back
tests and the guards at least as often as full; (3) zero missing-tool errors in the lean runs.
**Then** H3 holds and TOKEN-3 may keep LEAN_START on by its own rule. Otherwise it fails and
TOKEN-3 switches it off. N <= 3: decide at the pilot's end. 3 < N <= 23: the N - 3 further stories
(accepted, single-session, light, with tests of their own, chosen in STATE order) become the next
TOKEN-5 runs, 12 a night at most, and the decision waits for them. N > 23: stop, record that the
agent varies too much to show it this way, and leave the decision to TOKEN-3's own A/B.

**The harness trial** (card step 2): one run on FIX-046, the smallest story, the slot `--check`
(written to `checks.jsonl`, not counted), before the pilot.

**Known limits, written now:** the clone links the main checkout's `.stockai` and `node_modules`
(same for both sides); a run's W includes only what the model reads, not wall-clock time; the pilot
shows task work and tests, not the quality of the code a reviewer would see; `claude -p` has no
runner hooks and no context-budget hand-over; only Sonnet at high effort is tested.

Harness: `/home/coder/project/autopilot/replay.py` (outside this repository, like the runner),
tests `autopilot/tests/test_token5.py`, 31 tests, OK. sha256 (first 16): `replay.py`
`ab616a9893b1f7e0` (before any run), `tests/test_token5.py` `7b9ea8acb3ddfe36`.

Plan commit: the commit that adds this file (see `git log -1 -- evidence/TOKEN-5.md`).

## Phase 1: autopilot 1207-0853-p2, 7 Dec 2026, Sonnet 5.5 at high

Base: StockAgent `dd204d7`. Built the harness and its tests; wrote the plan above. Opus check of
the harness, the trial run and the pilot: see below as they happen.
