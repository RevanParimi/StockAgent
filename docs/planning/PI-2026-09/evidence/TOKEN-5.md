# TOKEN-5: the replay pilot (H3 of the token study): receipt

Status: **in progress.** Light lane (autopilot tooling and runs in a scratch copy; no buy, sell, size,
grade, ledger, access or production change). [Card](../stories/TOKEN-5.md). Study:
`/home/coder/project/paper/token-study/TOKEN-STUDY.md`, section 8.

## The plan (step 1), written before any counted run

This section is committed before the first counted run; the commit that holds it is the timestamp.
Nothing in it changes after the first pilot run, except by a dated note below that says so and why.
**Revised 7 Dec 09:25 IST, before any counted run** (first version `aea5b53`, written to the card of
03:40): the owner's later words in CLAUDE.md section 9 and the card's update of 03:46 change the order
to a balanced one, the margin to 10% and the pass rule to hard accuracy gates (parity first). This
version follows the card as it stands. The harness trial (below) ran in between and does not count.

**Hypothesis H3.** A lean start (no claude.ai connectors, no engineering plugin, no Artifact tools)
is indistinguishable from the full start in accuracy and costs at most 10% more task work W. W := R -
S x n + R_sub, per run: R the tokens re-read over the main session's model calls (input + cache reads
+ cache writes), n the number of calls, S the context at call 2 (the fixed start, study section 4.3),
R_sub the re-read of the subagents' calls. Counting follows `paper/token-study/split.py`.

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

**Balanced order** (owner, 7 Dec; study 8.2a). Each story's four runs go together, as lean, full, full,
lean or full, lean, lean, full, alternating between stories; which pattern comes first is drawn from
`sha256("TOKEN-5 pilot 2026-12-07|first pattern")`, first byte even or odd (no library version can
change it). The draw gave lean, full, full, lean first:

| # | story | side | k |
|---|---|---|---|
| 1-4 | FIX-046 | lean, full, full, lean | 1, 1, 2, 2 |
| 5-8 | FIX-051 | full, lean, lean, full | 1, 1, 2, 2 |
| 9-12 | FIX-053 | lean, full, full, lean | 1, 1, 2, 2 |

Runs go one at a time (a lock file), never with a phase's suite or a push; at most 12 a night. Each
run records whether its start was warm or cold in the cache (call 1: cache read above 0).

**Exclusion rules** (a run that is excluded is run again in its slot; every exclusion is listed with
its reason): a usage limit or crash; a timeout (3 h); fewer than 3 model calls or no transcript;
nothing committed in the copy; the session's tool list shows a start other than the side drawn.
A run is never excluded for being large or small.

**Measures per run** (counts only): n, S, R, R_main, R_sub, W, output tokens, wall-clock seconds, warm
or cold, the start level seen in the tool list, missing-tool errors (`token_report.missing_tools`,
subagents included, failed ToolSearch too), commits, diffstat, the held-back tests (the files the real
commit added or changed are put back after the run and run with `.stockai/bin/python -m pytest`) and
the guards (`check_broad_except`, `check_deletions`, the map's `check.py`).

**Analysis.** Per story, d = mean(log W of lean runs) - mean(log W of full runs). sigma = the pooled
standard deviation of log W within a story and side (degrees of freedom: sum of runs - 1 over the
cells). The mean d over stories gets a one-sided 95% upper bound, **the larger of two**: from sigma
(`sigma x sqrt(sum 2/r) / k`, t with sigma's degrees of freedom) and from the spread of the d's
between stories (t with k - 1). N = ceil(6.18 x sigma^2 / 0.0091) (margin log 1.10).

**Pass rule** (parity first, second the saving). Lean passes only if all five hold; the full start is
kept when parity is not proven.
1. Same results: in every story the held-back tests pass in at least as many lean runs as full runs,
   and no lean run fails where all of that story's full runs pass.
2. Same checks: the same, per story, for the guards.
3. Nothing missing: zero missing-tool errors (and no failed ToolSearch for a removed tool) in lean runs.
4. Task work: the upper bound of d is below log 1.10 = 0.095.
5. Calls and time: the mean calls and the mean wall-clock seconds per run are not more than 10% above full.
A failure of 1 to 3 fails lean at once. Otherwise: N <= 3: decide at the pilot's end. 3 < N <= 23: the
N - 3 further stories (accepted, single-session, light, with tests of their own, chosen in STATE order,
in the same balanced order) become the next TOKEN-5 runs, 12 a night at most, and the decision waits
for them. N > 23: stop; parity cannot be proven within the cap: the full start is kept (TOKEN-3
switches lean off). Pass: TOKEN-3 may keep LEAN_START on by its own rule.

**The harness trial** (card step 2): one run on FIX-046, the smallest story, the slot `--check`
(written to `checks.jsonl`, not counted), before the pilot. It ran 7 Dec 08:58 to 09:17 IST; see
Phase 1.

**Known limits, written now:** the clone links the main checkout's `.stockai` and `node_modules`
(same for both sides); a run's W counts what the model reads, not its quality as a reviewer would see
it; `claude -p` has no runner hooks and no context-budget hand-over; only Sonnet at high effort is
tested; the held-back tests are the real commit's, so a run that tests the same behaviour with other
names can still fail them.

Harness: `/home/coder/project/autopilot/replay.py` (outside this repository, like the runner),
tests `autopilot/tests/test_token5.py`. Its hash is written below once the Opus check has passed it,
before the first counted run.

Plan commit: the commit that adds this revision (see `git log -3 -- evidence/TOKEN-5.md`).

## Phase 1: autopilot 1207-0853-p2, 7 Dec 2026, Sonnet 5.5 at high

Base: StockAgent `dd204d7`. Built the harness and its tests; wrote the plan above. Opus check of
the harness, the trial run and the pilot: see below as they happen.
