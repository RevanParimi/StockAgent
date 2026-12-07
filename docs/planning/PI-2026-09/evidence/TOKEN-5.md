# TOKEN-5: the replay pilot (H3 of the token study): receipt

Status: **done, 7 Dec 2026: parity not proven, the full start is kept.** The pilot did not complete (3 of
12 sessions counted). Light lane (autopilot tooling and runs in a scratch copy; no buy, sell, size, grade,
ledger, access or production change); accepted without a fresh-session review. [Card](../stories/TOKEN-5.md).
Study: `/home/coder/project/paper/token-study/TOKEN-STUDY.md`, section 8. Built and run by autopilots
1207-0853-p2, 1207-0946-p1, 1207-1032-p2 and 1207-1337-p3; closed by 1207-1537-p4.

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

**Revised a fourth time 7 Dec 12:00 IST, still before any counted run**, after the third Opus check
(Phase 3, below); where these lines differ from the text above, these hold:
- **W counts what the session did above its own start.** W = W_main + W_sub. W_main = the main session's calls 2
  to n, each above S (so W_main = R_main - C1 - S x (n-1)); call 1 is left out, because the connectors arrive
  late and C1 differs from S by the start's type (full about 15.7K and 16.0K below S, lean 0.9K and 2.2K in
  the trials), which alone would have moved d by 0.1 to 0.3 against full. W_sub = each subagent's calls above
  its own first call. split.py's R - S x n + R_sub is still recorded as `W_split`. Gates 4 and N use W.
- **FIX-051 is replaced by FIX-048** (`90a747f`, light, accepted in its own conversation; it changes
  `tests/unit/test_discovery_paper_runner.py`, an existing test file). FIX-051's held-back test imports a
  module the real commit added and the card does not name, so every run on both sides would fail it and
  gate 1 could not judge that story (card step 3). Order table: runs 5-8 are FIX-048 (full, lean, lean, full).
- **Both sides refuse every connector tool and the Artifact tools by the hook**, except the read-only
  platform docs and `easel` chart (matcher `^(Artifact.*|mcp__(?!plugin_claude-platform_docs__|easel__).*)$`).
- **Attempts:** a usage limit, an API failure, a harness error, a killed harness and a run refused for the
  wrong account are not attempts; `next` stops on them and on a crash. A killed harness writes a row.
- **One account:** each row records its config folder; a pilot run on another account than the first row's is
  refused (the accounts differ in connectors, so in S).
- **The first counted row of a slot stands;** `run` refuses a counted or given-up slot (trials need `--check`).
  Rows of a story no longer in the plan do not count. A start whose tool list cannot be read is excluded.
- **Expected, written now:** the trials' W spread (log W 0.63 to 1.15 within a side, driven by the number of
  calls) would give sigma near 0.7 and N near 290, over the cap of 23. If the counted runs look like that, the
  rule ends at "parity cannot be proven; the full start is kept" after the 12 runs. The rule is not changed:
  parity first is the owner's priority; a different measure would need his word and a new plan.

**Revised a fifth time 7 Dec (before 14:00 IST, commit `eac6893`), still before any counted run** (F2 and F6 of check 4); where these lines
differ from the text above, these hold:
- **A run counts only with its side's start, as a phase has it** (F2). The connectors announced before call 2 (so
  inside S) must be exactly: lean `easel`; full `claude-artifacts`, `claude_ai_Claude_Docs`, `claude_ai_Datadog`,
  `claude_ai_Gmail`, `claude_ai_Google_Calendar`, `claude_ai_Railway`, `easel`, `plugin_claude-platform_docs`.
  Else it is excluded ("the connectors were not the start's"; trial 7, without claude-artifacts, would be). A name
  announced or taken away after call 2 excludes the run too ("the tool list changed after the start"): it would sit
  in W, not S. A compaction's repeat of the list is no change. Both use an attempt. Each row records the names'
  counts. These eight are account b's: 21 of 24 of its full sessions since 2 Dec had them, 2 lacked
  claude-artifacts (trial 7 one), 1 had Railway arrive late (the reviewer's count). Account a's start differs.
  Caveat: a connector reconnecting in mid-run is likelier in a long run, so this exclusion is not wholly blind to
  size; the report lists exclusions per side.
- **FIX-048 is replaced by FIX-047** (`1b25060`, light, accepted in its own conversation; it changes
  `tests/unit/test_job_runs_sa036.py`) (F6): FIX-048's held-back test calls names its card does not give, while
  FIX-047's calls only what was there before the story. Order table: runs 5-8 are FIX-047 (full, lean, lean, full).
  Checked in scratch clones: each of the three stories' held-back tests fail on the parent's code and pass on the
  real commit (FIX-046 30, FIX-047 116, FIX-053 13 tests), with the three guards at 0 in both.

From the fifth Opus check (also in `eac6893`, still before any counted run; the first pilot run started 14:00 IST):
- **The pilot runs on account b only** (config folder `~/.claude-b`), so its result holds for b only; a run from
  any other account starts nothing. `next` also stops on "the connectors were not the start's".
- **One held-back case of FIX-047 is left out** of its check: `test_discovery_counts_what_the_funnel_returns[None-None-0-0]`
  passes only if a log line the card does not mention is changed too. With card step 1 alone applied, the rest
  of the file passes (115) and without the deselect it fails (1). 115 on the real commit's code is the full set.
- **FIX-053 is decision path, not light** (an error in the plan's "light"; the card names it). It is kept, on Sonnet
  at high like the others, so it shows the start's effect on Sonnet's work on it, not what a live phase of it
  (Opus) would do. The replay prompt now says to commit on the checked-out branch and create no other; a run that
  leaves commits off that branch is excluded ("work committed off the checked-out branch"), uses an attempt and
  counts with the not-finishing exclusions.

Harness: `/home/coder/project/autopilot/replay.py` (outside this repository, like the runner),
tests `autopilot/tests/test_token5.py`. Its hash is written below once the Opus check has passed it,
before the first counted run.

**Harness hash, passed by the fifth Opus check, before the first counted run:** `replay.py` `77cd609b192095a3`,
`tests/test_token5.py` `461721175e1c7a8f` (7 Dec).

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

## Phase 3: autopilot 1207-1032-p2, 7 Dec 2026, Sonnet 5.5 at high

Base: `10af049`. Nothing in the repository changed except this receipt (the code is outside it). Asked a
fresh Opus subagent (xhigh, told the process limits, edited nothing) to check the final diff of Phase 2.

**Check 3: ACCEPT WITH FIXES.** Correct: the seed draw (first byte 210, even: lean, full, full, lean first),
counting against split.py, the analysis (pooled sigma, df, both bounds, t table, N), the gates and their
revised reading, the lock and clean-up, the isolation (`env -i`, neutral names, no remote), the hook matcher on
ordinary tools; 69 of 69 tests, private tmux sockets, process peak +8. Findings and what was done:

| # | sev | finding | done |
|---|---|---|---|
| H1 | high | W included call 1's C1 - S, which differs by start type (full about 14K lower) | W excludes call 1 (plan, 4th revision); `W_split` kept |
| H2 | high | R_sub counted each subagent's own start (full 33.5K, lean 23.7K) | W_sub above each subagent's first call; R_sub kept |
| M1 | med | limits, API failures, harness errors used up the 3 attempts; `next` did not stop on a crash | not attempts; `next` stops |
| M2 | med | hook list missed artifact write tools, Drive; no test that ordinary tools pass | refuse every connector tool but docs and chart; tests with search and fullmatch |
| M3 | med | account not recorded | recorded; another account refused |
| M4 | med | FIX-051's held-back test imports a module of the real commit | story replaced by FIX-048 |
| M5 | med | a re-run replaced a counted result | first row stands; `run` refuses |
| M6 | med-low | SIGTERM left no row | 'harness killed' row, re-raised; `next` is started detached (`setsid`) |
| M7 | med-low | rows of a replaced story entered the analysis | filtered to STORIES; per-story completeness still open |
| L1, L2, L5, L6, L7, L9, L11 | low | wrong-start first; unreadable start; row before lock release; non-object lines; easel is in lean; real checkout state; `order` labels | done, with tests |
| L3, L4, L8, L10 | low | stalled runs outside the not-finishing rule; `seconds` includes the clone; trust-dialog regex runs all session; weak tests | L10 tests fixed; L3, L4, L8 open (noted) |

Tests 69 -> 75 (OK also with `-W error::ResourceWarning`). Hashes (first 16) after the fixes: `replay.py`
`da4769cc0e142ef4`, `tests/test_token5.py` `b634a51a4ccd1ac6`; copies in `autopilot/backups/token5/`.

**Trial 7** (not counted): full, FIX-046, after check 3's fixes: `full-H`, 12 calls, S 62.2K, W 385.6K, 160 s,
30 tests, guards 0, DONE, not excluded. `main_checkout_changed` read True because this phase edited this
receipt during the run: it is a hint, not proof that the session touched the checkout.

**Check 4** (fresh subagent, Opus at xhigh, of the diff from check 3's version): **ACCEPT WITH FIXES.** 75 of 75
tests; the hook matcher verified in node against Claude Code's own matching (ordinary tools pass, every other
connector refused); process peak about +13.

| # | sev | finding | done |
|---|---|---|---|
| F1 | high | Ctrl-C wrote a row with no exclusion, which counted for good | fixed: 'harness killed'; test |
| F2 | high | the full start is not constant (trial 7 never got claude-artifacts: 7 servers, 149 deferred names, against 8 and 190), and a tool-list delta at call 3 or later would add to full's W, which helps lean pass | **open, before any counted run** |
| F3 | med | a harness error after the session ran was never an attempt: unbounded spend | fixed; test |
| F4 | med | `git status` could write the real checkout's index | fixed: `--no-optional-locks` |
| F5 | med | `draw` bound STORIES at import, so the "counted slot" test proved nothing | fixed; control assert |
| F6 | med | FIX-048's held-back test uses names the card does not give (`now=`, `pl.now_ist`) | **open, before its slots (runs 5-8)** |
| F7 | med | dropping a story from STORIES drops its lean evidence; the unfinished-run count is not filtered | open, before any story is replaced |
| F8 | low | a second signal could cut the clean-up or the row | fixed: ignored until the row is written |
| F9-F12 | low | account compared as a string; `main_checkout_changed` is a hint; a few untested paths; MCP resource tools not refused | open |

Its note on the likely result: the trials' W on FIX-046 (full 50K, 157K, 386K; lean 369K, 107K, 57K) puts
sigma(log W) near 1 and N near 700. Unless counted runs are far tighter, the pilot ends "parity cannot be
proven; the full start is kept".

After the fixes F1, F3, F4, F5, F8: 77 tests OK; `replay.py` `dfa8d4fc84f5a8a1`, `tests/test_token5.py`
`9c20796e4d88123a`. **These fixes have not had an Opus check.**

### Next (exact)

1. F2: record each run's connector set and tool-list changes (names and counts only); exclude a full run whose
   set is not the plan's and any run whose tool list changes after call 1, or choose another cure, with a dated
   plan note. F6: replace FIX-048 or record that gate 1 is name-pinned for it.
2. Fresh Opus check of every change since check 4 (F1, F3, F4, F5, F8 and step 1).
3. Pilot: `setsid nohup python3 -I replay.py next --max 4 ... &` (detached, so a phase's end does not kill
   it), one at a time, never with a suite or a push; `replay.py report` after each. Do not edit the repository
   while a run goes if `main_checkout_changed` is to mean anything.

## Phase 4: autopilot 1207-1337-p3, 7 Dec 2026, Sonnet 5.5 at high

Base: `c283cf4`. In the repository only this receipt, STATE and HANDOFF changed (the harness is outside it).
Built F2 and F6 of check 4 (plan, fifth revision). **Check 5** (fresh subagent, Opus at xhigh; it edited
nothing): **ACCEPT WITH FIXES**; F1, F3, F4, F5, F8 correct; `tool_list` right on every real transcript read.

| # | sev | finding | done |
|---|---|---|---|
| A1 | high | the connector set is account b's; `next` did not stop on a mismatch (up to 18 wasted runs) | pilot pinned to b; `next` stops |
| A2 | med | F6 moved to FIX-047: one held-back case asks for a log-line change the card does not | that case deselected |
| A3 | med | FIX-053 is decision path: its build may leave code on a side branch | kept; prompt says one branch; such a run excluded |
| A4 | low-med | the plan note's counts were wrong | corrected |
| A5 | low | a late tool change is judged before "did not finish" (leans against lean) | recorded only |
| A6 | low | a connector removed before call 2 stays in the start's set; only the tool delta is watched | recorded only |
| A7 | low | a killed harness after the session ran is not an attempt; SIGINT is not ignored in clean-up | recorded only |
| A8 | low | missing tests | added with A1 |

The same reviewer then checked the A1 to A4 fix diff: **ACCEPT**, nothing to change before a counted run (one
edge recorded: a discarded experiment committed on a side branch excludes an otherwise good run). Tests 77 -> 88
(OK also with `-W error::ResourceWarning`). Hashes: `replay.py` `77cd609b192095a3`, `tests/test_token5.py` `461721175e1c7a8f`; copies in
`autopilot/backups/token5/`.

### The pilot: 12 sessions, 7 Dec 14:00 to 15:35 IST (account b, Claude Code 2.1.337, all warm starts)

Rows: `autopilot/replay/results.jsonl` (sha256 d5b3b2d73df3033c). First `replay.py next --max 12` (it stopped
at row 2), then a bounded wrapper in the scratch folder that re-ran `next` after a connector stop only, up to 10
more sessions: today's cap of 12 sessions, excluded ones included.

| # | slot (attempt) | counted | calls | S | W | seconds | held-back tests | guards |
|---|---|---|---|---|---|---|---|---|
| 1 | FIX-046 lean 1 (1) | yes | 16 | 40K | 1,038K | 158 | pass (30) | pass |
| 2 | FIX-046 full 1 (1) | no: connectors | 16 | 53K | 858K | 164 | pass (30) | pass |
| 3 | FIX-046 full 1 (2) | no: connectors | 16 | 64K | 625K | 305 | pass (30) | pass |
| 4 | FIX-046 full 1 (3) | no: connectors | 15 | 70K | 603K | 307 | pass (30) | pass |
| 5 | FIX-046 full 2 (1) | no: connectors | 16 | 61K | 824K | 162 | pass (30) | pass |
| 6 | FIX-046 full 2 (2) | no: connectors | 23 | 53K | 1,376K | 201 | pass (30) | pass |
| 7 | FIX-046 full 2 (3) | no: connectors | 18 | 61K | 658K | 171 | pass (30) | pass |
| 8 | FIX-046 lean 2 (1) | yes | 11 | 35K | 439K | 134 | pass (30) | pass |
| 9 | FIX-047 full 1 (1) | no: connectors | 27 | 64K | 6,701K | 749 | pass (115) | pass |
| 10 | FIX-047 full 1 (2) | no: connectors | 27 | 64K | 7,337K | 648 | pass (115) | pass |
| 11 | FIX-047 full 1 (3) | no: connectors | 23 | 60K | 7,173K | 1236 | pass (115) | pass |
| 12 | FIX-047 lean 1 (1) | yes | 26 | 39K | 6,304K | 1306 | pass (115) | pass |

- **Counted: 3 of 12, all lean.** All 9 full sessions were excluded: none was given `claude-artifacts` (7 of the 8
  connectors). Trial 7 (10:53) lacked it too; the trials at 09:48 and 10:04 had it, and so did this live phase
  (13:37). The cause is not known. Slots given up after 3 attempts: FIX-046 full 1 and 2, FIX-047 full 1. Runs 7 to
  12 of the order were not run.
- No lean run reached for a removed tool; no missing-tool error or failed search in any session; none left
  commits off its branch or changed the real checkout.
- **sigma = 0.609** (1 degree of freedom: FIX-046's two lean runs, W 1,038K and 439K), N = 253. No story has both
  sides, so there is no d.
- **The result is already settled, so the pilot stops here (a deviation: 3 counted of 12).** Whatever the unrun
  slots showed, sigma pooled over at most 6 degrees of freedom is at least sqrt(0.3713 / 6) = 0.249, so N is at
  least 43 (0.305 and 64 with the 4 that are still possible), over the cap of 23. The card's rule for that:
  **parity cannot be proven; the full start is kept** (`LEAN_START` is already `off`). TOKEN-3's lever fails by this.
- **Observations only, not evidence (9 of these sessions are excluded):** all 12 built their story with the
  held-back tests passing and the guards clean. The start S was 35K to 40K lean and 53K to 70K full without
  claude-artifacts. W for one story and side ranged up to 2.4 times (FIX-046). Full FIX-047 W 6.7M to 7.3M, lean 6.3M,
  most of it in subagents.
- Cost: 56.1M tokens re-read over the 12 sessions, 92 minutes of session time.

**Not done yet (handed over at the context budget, 7 Dec):** card step 6 (the study, section 8 and change log), the
full guarded suite and guards, and closing the story. No harness code changed after check 5's ACCEPT.

## Phase 5: autopilot 1207-1537-p4, 7 Dec 2026, Sonnet 5.5 at high (closing)

Base: `0bcf7ca`. No code changed, so no Opus check is owed. Harness hashes unchanged since check 5's ACCEPT
(`replay.py` `77cd609b192095a3`, `tests/test_token5.py` `461721175e1c7a8f`); rows unchanged
(`d5b3b2d73df3033c`). Study written: section 8.6, summary item 6, H3's row, change log.

### Self-review of the whole story diff (`replay.py`, its tests, the README line)

- No code defect that changes the result. The card's four harness tests are among the 88 (clone without a
  remote at the parent commit; held-back tests absent, then present; split.py's counting; clone removed).
- `autopilot/README.md` still said a run is a `claude -p`; corrected to the interactive tmux session.
- `replay.py report` itself says **undecided** (3 of 12 planned runs counted). The receipt's Phase 4 did not
  say so; the decision below is this record's, from the card's and the owner's words.

### Correction to Phase 4's "already settled"

Its arithmetic (N at least 43 whatever the unrun slots showed) holds only while FIX-046 stays in the plan.
The plan's rule for a slot given up replaces the story, and a replaced story's rows do not count, so those two
lean runs could have left the analysis. The arithmetic alone therefore does not settle it. What does: no story
has counted runs on both sides, so there is no d and gate 4 cannot pass; lean passes only if all five gates
hold, and **parity not proven keeps the full start** (the owner, 7 Dec). The outcome is unchanged:
`LEAN_START` stays `off`.

**Deviations from the card, in one place:** 3 of 12 runs counted; no replacement stories run for the slots
given up; no d and no interval; sigma has 1 degree of freedom.

### For a later design (not pre-registered, 9 of the 12 rows excluded; a lead, not evidence)

Run-to-run spread of log W by cell: FIX-046 full 0.31 (6 runs), FIX-046 lean 0.61 (2), FIX-047 full 0.05 (3).
Pooled over all 12 sessions: 0.33, which would still ask for N = 73, over the cap. The larger story was far
steadier than the small one, on 3 runs only. A new replay would need a new plan that picks larger stories and
copes with a full start whose connectors are not constant: in this phase's own session `claude-artifacts`
arrived after the start and replaced the `Artifact` tool. None is queued.

### Checks (this phase)

- Harness tests: 88 of 88 OK with `-W error::ResourceWarning` (47.7 s); 84 of 1,000 tasks afterwards; no
  scratch copy left.
- Full suite under the memory guard, 7 Dec 15:40 to 16:06 IST, on `0bcf7ca` plus this phase's records:
  main 9,447 passed, 5 skipped, 1 xfailed (455 s); browser 62 passed (1,104 s); verdict PASS; peak anon
  1,965 MB. Guards, all exit 0: broad-except, deletions, map, handoff size, watches. This line was added
  after the run; the guards and the tests that read the planning records ran again on the final tree.
