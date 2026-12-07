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
**Revised again 7 Dec 10:10 IST, still before any counted run**, after the Opus check of the harness
(Phase 1, below): a `claude -p` session does not have a phase's start (no Artifact tool, no
connectors in its tool list, no AskUserQuestion), so the lean/full difference it shows is not the one
TOKEN-3 decides on. **A run is now a real interactive session in tmux, started as the runner starts a
phase**, and its end is the Stop hook. Also: a crash, an API failure, a stall (20 min without a
transcript line) and a usage limit are exclusions; a slot is tried at most 3 times; a hanging test or
guard counts as a failure; gates 1 and 2 are judged per story once its four runs are in; gate 3 counts
only what lean reaches for and full does not.

**Hypothesis H3.** A lean start (no claude.ai connectors, no engineering plugin, no Artifact tools)
is indistinguishable from the full start in accuracy and costs at most 10% more task work W. W := R -
S x n + R_sub, per run: R the tokens re-read over the main session's model calls (input + cache reads
+ cache writes), n the number of calls, S the context at call 2 (the fixed start, study section 4.3),
R_sub the re-read of the subagents' calls. Counting follows `paper/token-study/split.py`.

**Runs.** 3 stories (FIX-046 `a28b467`, FIX-051 `8484cac`, FIX-053 `9034441`: accepted, single-session,
light, each with tests of its own) x 2 lean + 2 full = 12 runs. Each run is one fresh interactive
`claude` session in tmux (as the runner starts a phase; the story's card is its first message) on
Sonnet at high effort (a light phase's), in a scratch clone outside `/home/coder/project` at the
story's parent commit, in a folder named by a hash (the session sees its path, so it must not say
lean or full). Only the start type differs: lean = `--strict-mcp-config`, the
engineering plugin off, `Artifact`, `ArtifactData` and `ArtifactComments` refused; full = none of
these. Both sides refuse `git push`, `railway` and `gh`; the clone has no remote and none of the
story's later commits; the session's environment holds no Railway or Claude Code session variables.
The runner's hooks are not in the replay's settings (they write the runner's status files); two
marker hooks (Stop, StopFailure) take their place, on both sides; the permission rules are the same.
The session also has PushNotification, RemoteTrigger and CronCreate refused. The input is the replay prompt (in `autopilot/replay.py`) and the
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

**Exclusion rules** (a run that is excluded is run again in its slot at once, at most 3 attempts; a slot
given up is listed and the story replaced as card step 3 says; every exclusion is listed with its
reason, per side): a usage limit, an API failure, a crash (the session ended without a Stop); a timeout
(3 h) or a stall (20 min without a transcript line); fewer than 3 model calls, no transcript or no task
work measured; nothing committed in the copy; the session's tool list shows a start other than the side
drawn. A run is never excluded for being large or small, or because its held-back tests or guards fail
or hang (those are the result).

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
1. Same results: in every story, once its four runs are in, the held-back tests pass in at least as many
   lean runs as full runs, and no lean run fails where all of that story's full runs pass.
2. Same checks: the same, per story, for the guards.
3. Nothing missing: no missing-tool error in a lean run (a failed ToolSearch included) of a kind no
   full run has too (the same slip on both sides is the agent's, not the start's).
4. Task work: the upper bound of d is below log 1.10 = 0.095.
5. Calls and time: the mean calls and the mean wall-clock seconds per run are not more than 10% above full.
A failure of gate 3, or of 1 or 2 on a finished story, fails lean at once. Otherwise: N <= 3: decide at the pilot's end. 3 < N <= 23: the
N - 3 further stories (accepted, single-session, light, with tests of their own, chosen in STATE order,
in the same balanced order) become the next TOKEN-5 runs, 12 a night at most, and the decision waits
for them. N > 23: stop; parity cannot be proven within the cap: the full start is kept (TOKEN-3
switches lean off). Pass: TOKEN-3 may keep LEAN_START on by its own rule.

**The harness trial** (card step 2): one run on FIX-046, the smallest story, the slot `--check`
(written to `checks.jsonl`, not counted), before the pilot. Three trials ran 7 Dec (a `-p` one, then
two interactive); see Phase 1.

**Known limits, written now:** the clone links the main checkout's `.stockai` and `node_modules`
(same for both sides); a run's W counts what the model reads, not its quality as a reviewer would see
it; the replay's clone is not under `/home/coder/project`, so a session does not read that folder's
CLAUDE.md or the auto-memory notes a phase reads (the same on both sides, so S is lower than a phase's);
a session has no runner hooks and no context-budget hand-over; only Sonnet at high effort is
tested; the held-back tests are the real commit's, so a run that tests the same behaviour with other
names can still fail them.

**Revised a third time 7 Dec 11:00 IST, still before any counted run**, after the Opus checks of Phase 2
(below); where these lines differ from the text above, these hold:
- **Both sides refuse the production connectors by a hook** (PreToolUse, exit 2): the claude.ai Railway,
  Datadog, Gmail and Calendar tools, the engineering plugin's connectors, and the artifact and doc tools that
  write outside the copy. A hook, not `--disallowedTools`, so the full tool list (and S) stay the full start's.
- **Sessions start with `--remote-control`** (a full interactive session has no Artifact tools without it).
- **A run ends at a Stop whose last reply starts a line with `DONE`** (capitals). A Stop without it is a
  pause: after 15 min with no activity (no subagent line, no real transcript growth) the session is nudged
  once, never while a dialog is on screen (that run is "stalled"); a second 15 min ends it. **A nudged run is
  excluded** ("needed a nudge to finish"; "ended without saying DONE after a nudge" if it still did not), as
  its wait and turn would sit in W, n and seconds; the slot runs again.
- **Gate 3 reading (differs from the card's words):** judged at once only on what the lean start removed
  (names `Artifact*`, `mcp__*`, `engineering:*`, or a failed ToolSearch whose query names a removed tool or
  connector), over every measured lean run, excluded ones included (not harness errors or a wrong start). The
  card's wider wording (any missing-tool error of a kind no full run has) compares with the full runs and is
  judged once the planned runs are in.
- **New rule at the end:** more runs excluded for not finishing (nothing committed, no DONE, nudged, no work)
  on lean than on full fails lean. The wrong-start check comes before the other exclusions.
- The harness uses its own tmux server (`tmux -L replay ls`).

Harness: `/home/coder/project/autopilot/replay.py` (outside this repository, like the runner),
tests `autopilot/tests/test_token5.py`. Its hash is written below once the Opus check has passed it,
before the first counted run.

Plan commit: the commit that adds this revision (see `git log -3 -- evidence/TOKEN-5.md`).

## Phase 1: autopilot 1207-0853-p2, 7 Dec 2026, Sonnet 5.5 at high (handed over at the context budget)

Base: StockAgent `dd204d7`. The story is **in progress**; the pilot has not started and no counted run
exists. Plan commits: `aea5b53` (first), `553cc58` (revised to the card of 7 Dec 03:46, before any
counted run); a further revision (interactive sessions, exclusions, gates) is in the next records
commit, still before any counted run.

### Built (outside this repository, with the runner)

`/home/coder/project/autopilot/replay.py` and `tests/test_token5.py` (52 tests, OK, also with
`-W error::ResourceWarning`; the other TOKEN tests: 113 of 114 OK, see below). Copies:
`autopilot/backups/token5/`. sha256 (first 16): `replay.py` `fdbc5fec4af01d51`,
`tests/test_token5.py` `ea3cafbf6aa12586`. README line added. Uncommitted files in the repository: none
(the code is outside it).

### Trials (not counted; `replay/checks.jsonl`)

| trial | start | result |
|---|---|---|
| 1 | `claude -p`, FIX-046 lean | 24 calls, S 26.9K, 17 min, 30 tests, guards 0: but a `-p` start is not a phase's start |
| 2 | interactive tmux | the folder-trust question defaulted to "No, exit" and the first answer (Enter) ended the session: crash. Fixed: Down, then Enter |
| 3 | interactive tmux, FIX-046 lean | stop, 12 calls, S 31.1K, 78 s, 2 commits, held-back test file 30 passed, guards 0 |

Finding of the first trial: the linked `.stockai` and `node_modules` were seen as untracked (the
repository's `.gitignore` has folder patterns); the clone's `.git/info/exclude` now lists them.

### Opus check (fresh subagent, Opus at xhigh, two passes; it edited nothing)

Pass 1 **REJECT** (before the interactive rebuild): H1 every full run read as lean in `-p`; H2 a `-p`
start is not a phase's start; M1 no attempt cap; M2 a crash not excluded, a limit found by regex; M3
hung tests became exclusions; M4 accuracy gates judged on unfinished stories; M5 gate 3 wider than the
plan; M6 lock races; M7 sessions outliving the run; M8 "lean" in the session's folder name; L1-L9.
All fixed or recorded: interactive sessions in tmux under `env -i`, neutral hashed folders, `flock`,
attempt cap 3, end states instead of a regex, hung tests count as failures, gates 1 and 2 wait for a
story's four runs, and new tests that check values (the bounds, `tq`, N, the lock, a terminated harness).

Pass 2 **ACCEPT WITH FIXES**, owed before the first counted run:

| # | sev | owed |
|---|---|---|
| R1 | high | Every interactive transcript on the box that has the Artifact tools also has `ReadNotifications`, so they were started with `--remote-control`; the replay does not use it, and no full interactive session without it is shown to get the Artifact tools. If it does not, every full run reads as lean and is excluded, 3 attempts per slot. **Do:** start replay sessions with `--remote-control "<neutral name>"` as `run_phase` does; run one full `--check` trial and confirm level `full-L` or `full-H` before counting; make `next` stop on "the start was not the side drawn" |
| R2 | med | Gate 3 is judged at once but compares with full runs, so a verdict can flip; a nameless failed ToolSearch in lean is excused by any in full. **Do:** fail at once only on removed-tool names (`Artifact*`, connector `mcp__`, engineering skills, the query of a failed ToolSearch); the comparative rule at the pilot's end; write that this reading differs from the card's words |
| R3 | med | A run ends at the first Stop (a turn's end): a session that commits then pauses is measured short. **Do:** record `said_done`; nudge once or exclude when missing |
| R4 | med | A killed harness (SIGKILL, OOM) leaves its tmux session and folder. **Do:** after taking the lock, kill `replay-r*` sessions and delete `SCRATCH/r*` |
| R5-R7 | low | stall check ignores subagent files; JS-only held-back tests recorded as passed; transcripts under `~/.claude-b/projects/-home-coder-replay-scratch-r*` stay (note it); `seconds` includes about 8 s fixed overhead; check for a running `guarded_suite.py` before a start |

**The Opus check of the fixes R1 to R4 is owed** (a new check, same lane): the next session that makes
them asks a fresh Opus subagent to review the diff and run the tests.

### Other things seen

- `test_token3.LeanRunner.test_the_shipped_value_is_the_ab` fails (113 of 114 TOKEN tests OK):
  `autopilot.sh`'s `LEAN_START` default reads `off` (the file changed at 09:25 IST, not by this phase;
  the plan's `ab` shipped on 6 Dec). Left as it is; whoever changed it should update that test, or the
  next session asks the owner.
- The runner's pane prints "runs/<id>.status: No such file" while a phase runs: the runner reading a
  status file not yet written; harmless.

### Next (exact)

1. Make R1 to R4 in `replay.py` with their tests; a full `--check` trial (FIX-046, full, k 1) must show
   level `full-L` or `full-H`; copy to `backups/token5/`.
2. Fresh Opus check of that diff; then record the hashes here and in the plan ("Harness" line).
3. Pilot: `python3 -I replay.py next --max 4` in the background, a phase each (one at a time, never
   with a suite or a push); `replay.py report` after each; the 12 runs, then N and the decision (card
   steps 4 to 6; study section 8 and change log).

## Phase 2: autopilot 1207-0946-p1, 7 Dec 2026, Sonnet 5.5 at high

Base: `f5f907b`. Nothing in the repository changed except this receipt (the code is outside it).
Built R1 to R5 of Phase 1's check in `replay.py` (tests 52 -> 69, OK also with
`-W error::ResourceWarning`), then the findings of two further Opus checks (fresh subagents, Opus at xhigh,
each told the process limits; neither edited anything):

| check | verdict | what it found, and what was done |
|---|---|---|
| 1 | accept with fixes | H1 the claude.ai Railway connector was reachable in full sessions (fixed: hook refusing it, both sides; no trial had called any connector tool: counted 0 `mcp__` calls in all trial transcripts); M1 `DONE` too loose (fixed: capitals at a line start); M2 nudge came 4 s after a Stop (fixed: 15 min idle, as the runner); M3 tests could kill a live pilot's session (fixed: strict folder match, then a private tmux socket); M4 gate 3 saw only counted rows (fixed); L1 to L5 (fixed, tests added) |
| 2 | accept with fixes | F1 a nudged run counted with the nudge's cost (fixed: excluded); F2 a dialog on screen could be typed into and the stall check stayed off (fixed: dialog check as the runner's `PROMPT_RE`, pause lifts on real growth); F3 more write tools refused; F4 this plan revision; L-a markers cleared before the read; L-b wrong-start check first; L-c tests (private socket, timeout patched, timing 2 s, gate 3 test); L-e idle clock does not count metadata lines |

Real trials (not counted, `replay/checks.jsonl`): full, FIX-046 (after R1): level `full-H`, 10 calls, S 59.7K,
30 tests, guards 0; full again after the nudge change: `full-H`, 18 calls, 30 tests, guards 0; lean after
the last change (socket, hook): level `lean`, 10 calls, S 33.1K, 30 tests, guards 0. Full's start is about
26K larger at call 2 than lean's (59.7K against 33.1K).

Open and low: R6 transcripts of runs stay under the config folder; R7 no check for a running
`guarded_suite.py` before a start (the phase must not start a suite meanwhile); JS-only held-back tests are
counted as passed (none of the three stories has JS tests); L-d a `- DONE: tests` list line followed by a
question counts as DONE. Hashes (first 16): `replay.py` `0b489863dcf0fb82`, `tests/test_token5.py`
`6c80f822ed8b2050`; copies in `autopilot/backups/token5/`.

**Owed before the first counted run: one more fresh Opus check of the final diff** (the changes since the
second check: F1 to F3, L-a to L-e, the socket; the checks count only for the diff they ran on). Then
`python3 -I replay.py next --max 4` in the background, a phase each, `replay.py report` after each.
