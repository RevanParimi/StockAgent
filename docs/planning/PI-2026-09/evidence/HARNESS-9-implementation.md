# HARNESS-9 receipt: after 3 failed tries at the same error, stop and ask the owner

Built 23 Dec 2026 by the chain session on account a. Code: agent-harness branch `chain/harness`. **Not switched on**: MERGE.md has the settings change.

## What was built
`three_tries.py`, a hook on Claude Code's `PostToolUse` (Bash, file tools) and `PostToolUseFailure` (Bash), with `tests/test_three_tries.py` (invented data) and one README bullet. After a tool call it counts tries **per error** in `runs/<id>.tries.json`, per phase. On the third try it tells the phase to stop, names the error, gives a recommended option and says how to ask (blocked_reason, "Needs you", phone push, end the phase). Later tries of that error get a three-line reminder. It blocks nothing and always exits 0.

## "Done when", line by line
| Line | Proof |
|---|---|
| The rule is code (a hook or the runner) | `three_tries.py`, a hook. |
| Its tests pass | 66 tests in `test_three_tries.py` pass. Each group failed before its code: all 34 first ones with no hook there, then 19, 7 and 3 new ones for the checker's findings. Whole set: see below; not every test passes outside the live folder. |
| The stop's message names the error and the recommended option | `TheCard.test_three_failures_of_one_error_stop_and_the_message_names_it_and_an_option`. Also seen in a real session (cheap model, the exact settings entry of MERGE.md): after the third failure the session quoted the message with the error in it and did not retry. |
| Card's four cases | Three failures of one error stop; three different errors do not; a long wait does not count; a fix that passes resets (class `TheCard`). |

## Measured on past phases (counts only)
- What Claude Code sends a hook, probed on 2.1.357: a non-zero exit arrives as `PostToolUseFailure` with the output; a success with stdout; a timeout moves the call to the background and is no failure.
- Most test runs in the log are piped (1,212 of 1,695), so they exit 0: the hook reads successful output too.
- Replayed over 375 past phases (30,887 tool calls), the rule would have **stopped 7** (8 stop messages), all on a test still red after three code changes. A first rule counting every failure would have stopped about 30 phases.
- **Read this before switching on:** all 7 of those phases went on (10 to 45 more tool calls) and ended DONE, and in 6 the same test file passed later. So the rule, as the card asks it, will sometimes stop work that the fourth try would have finished (about 1 phase in 50).
- One hook call: 0.2 s median, 0.3 s max.

## Decisions (by the card's recommendation; owner away)
- A hook, not the runner: only a hook sees each tool call. It tells and does not block, like the context-budget hook.
- A failing test or a crash counts again only after code changed. Looking at one failure twice is not a second try. A refused login retried as it is does count.
- A deliberate red (test written first) counts like any other try: the card says three failures of one error stop.
- The recommended option is picked from the error: login or access → the owner does it; host not answering → later phase; else → park the story. It says "end the phase", never "start the next story".

## Check
The `checker` agent, on Opus at xhigh, looked four times. First: 7 defects to fix (false stops, wrong resets, a slow pattern, part of a secret kept) and 5 lesser; second: 5 more opened or left by the fixes; all taken. Third: accepted, with one small crash and two cheap edges, fixed. Fourth: acceptance stands, no new finding.

## Whole harness set (1,117 tests)
| Where | Result |
|---|---|
| The chain's worktree | 70 failures, 9 errors. Every one in `test_behaviour`, `test_pretool_secretscan` and `test_token2`; the same list at the base commit `f3293bf` in the same folder. They expect the live folder's path. |
| A clone laid out like the live folder (paths rewritten), **with the switch-on applied** | 5 failures, 0 errors, 16 skipped. Four also fail at the base commit (a relative `../autopilot` path, one task-guard name check); the fifth is a timing test that ran at load 70 and passed alone (2.5 s). |

So no failure is from this story, but the set has not been seen fully green; the merge phase runs it in the live folder (MERGE.md step 3).

One thing this found: `test_token2` allowed only one `PostToolUse` entry, so the switch-on would have broken it. The test now allows others beside the context budget's.

## Limits (the hook's blind spots)
- **A failed command that runs no test or script, piped into another** (`deploy | tail` exits 0) is not seen. This is the largest gap.
- A background run's result; a log only read with `tail` or `grep`; a whole-folder run that shows only "FAILED".
- Extra stops possible: a scratch file named through a variable is taken for a code change; a deliberate mutation check counts.
- Two failures that print the same words are one error.
- Tries are counted per phase: a story picked up again starts at 0.

## Merge (HARNESS-32, 24 Dec 2026)

Brought into the live autopilot folder by HARNESS-32 ([receipt](HARNESS-32.md)); the statements above about the branch not being merged or switched on were true when written.
