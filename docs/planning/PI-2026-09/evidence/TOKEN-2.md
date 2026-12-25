# TOKEN-2: hand over at a context budget, and meter every phase

Autopilot `1205-1355-p4`, code-server, 5 Dec 2026 from 13:55 IST. **Lane: light** (build-box
operations: no buy, sell, size, grade, ledger or access change). **Sonnet 5.5 built at `high`, an
Opus 5.5 subagent checked at `xhigh`** (owner, 24 Nov). **Accepted without a fresh-session review.**
Base `2b43936`. Card: [stories/TOKEN-2.md](../stories/TOKEN-2.md).

## What changed

| Where | Change |
|---|---|
| `autopilot/context_budget.py` (new) | A `PostToolUse` hook. It notes the phase's transcript; once the latest call's context is over the budget it tells the phase, once, to finish its step, write the next into the records and end `DONE`. It waits while a merge or rebase is open or a git commit, merge, pull, push, rebase, cherry-pick, revert, am or the guarded suite runs (the first wait is logged). A subagent's tool calls are ignored. It never blocks a tool |
| `autopilot/autopilot.sh` | `CONTEXT_BUDGET` at the top (200,000; 0 never; checked and passed to the runner at `start`); each ended phase is metered into `autopilot.log`, `runs/<id>.meter` and under its `SESSION_LOG.md` entry; `status` shows the last phases' numbers; **a checkout with untracked files now holds the push** (before, the suite ran on them and the push did not carry them) |
| `autopilot/token_report.py` | Counts once per model call; the report prints the old per-line counting beside it; `--phase <transcript>` |
| `autopilot/hook.sh`, `settings.json` | The Stop hook notes the transcript; the new hook is registered |
| `autopilot/protocol.md`, `README.md` | How to hand over and resume. A suite, guard, Opus check or review counts only for the diff it ran on; a handed-over fresh review is redone on the whole diff by a session that did not implement |
| `AGENTS.md` (light lane) | A handed-over phase goes on in the next conversation, which self-reviews the whole story diff and runs the suite and guards itself |

## When it takes effect

- **From the next `autopilot.sh start`.** The runner running during this phase keeps its old script
  in memory: its phases 5 and 6 get the new hook and protocol but no budget, so no handover and no
  meter line. The hook was seen running in this very phase (`status` showed it, read from the
  transcript).
- A handover counts toward the run's phase limit (6).

## Found: the recorded token figures counted twice

A transcript writes one line per block of a reply, each repeating the call's usage;
`token_report.py` counted every line. Recounted on this box (peak context was right):

| Phases | Per line (as recorded) | Once per model call |
|---|---|---|
| The 3 days to 3 Dec 12:00 (50 phases here) | 260 calls, 335K, 55.5M re-read | 123 calls, 335K, 26.9M |
| 3 Dec 12:00-23:15 (9) | 178, 233K, 28.4M | 90, 233K, 14.2M |
| The card's "after TOKEN-1" (3 Dec 20:28, 22:01, 23:20; **inferred**, the set that reproduces it) | 187, 304K, 40.4M | 87, 304K, 19.4M |
| FIX-050's three phases, 5 Dec 11:58-13:55 | 133, 166K, 15.8M | 64, 166K, 7.7M |

Two of the three phases in the inferred "after TOKEN-1" set began before TOKEN-1. The three phases
that did run on TOKEN-1's setup re-read much less already (a small sample: one story). So the card's
target (25-35% under 40M) can be met without this story saving anything. The target is unchanged
(the owner's); `TOKEN-2-W1` records the stricter comparisons beside it, and `TOKEN-1-W1` now says
which of the two lines its baselines are in.

## Checks

- **Autopilot tests** (`python3 -B -m unittest discover -s /home/coder/project/autopilot/tests`):
  99 passed before, 129 after (30 new in `test_token2.py`). The handover test runs the real runner
  and the real hook with a stand-in phase: three steps, cut after the second, the third done by the
  next phase; each step once, the uncommitted draft still there, both phases metered.
- **The real CLI (2.1.337), cheap Haiku sessions in scratch folders:** the hook receives the
  transcript path; a subagent's call carries `agent_id`; the hook's note reaches the model. A live
  two-phase run with a budget of 1,000 handed over after step 1 of 4 and the fresh session did steps
  2 to 4 once each; run twice, the second time on the fixed hook.
- **Not checked here:** a handover in a real autopilot phase on a real story; five phases'
  tokens (`TOKEN-2-W1`).

## The Opus check: accept after fixes

Nothing critical or high. All 122 tests of that moment passed for it; its probe of 6 hooks at once
gave one message.

| Finding | Result |
|---|---|
| M1 "what the records say is done is not done again" could skip a re-run of checks after new changes | Fixed: checks count only for the diff they ran on |
| M2 a split fresh review could lose the whole-diff trace; a split light story broke "one conversation" | Fixed: protocol and message; a line in `AGENTS.md` |
| M3 untracked files left by a handover: the pre-push suite would run on them and the push not carry them | Fixed: the push is held and logged; tested |
| M4 the target can be met by the counting and the smaller phases alone | `TOKEN-2-W1` records both countings and per-story totals |
| L5 a wait ("mid step") was silent | Fixed: logged once. Left: the process check covers the whole box, so another session's suite delays the handover (the safe side) |
| L6 an unwritable log swallowed the message | Fixed, tested |
| L7 `CONTEXT_BUDGET=… start` did not reach a runner on a running tmux server | Fixed: passed as an argument, tested; a non-number is refused |
| L8 the meter line could land under the runner's own note | Fixed: metered before it, tested |
| Nits: "push" could read as a git push; `--namespace`, `am`, `revert`; a bad budget value | Fixed |

## Residual

- A subagent's tokens (the Opus check, reviewers) are in their own transcripts and are not counted,
  as before.
- A phase is told once; nothing forces it to hand over. The meter line shows the peak.
- A story too big for one budget goes over several phases; its records are all the next one has.

## Needs the owner

- **Account a's sign-in:** the CLI warned on 5 Dec: "this sign-in ends between 2026-12-07 and
  2026-12-10 ... Run claude auth login before then, or use claude setup-token for unattended jobs".

## Suite and digest

- **Guarded run** (5 Dec 14:21 to 14:45 IST, on the staged content; this section was filled in
  afterwards): **PASS**. Main 9,279 passed, 5 skipped, 1 xfailed; browser 62 passed. Anon peak
  2,012 MB, from 1,025 MB at the start; 1,001 MB just after.
- **Guards:** broad-except, deletions, watches (63 open), KT documents, HANDOFF size: OK.
- **Diff digest** (sha256 of `git diff --cached --binary 2b43936` without this receipt):
  `9390dcdd1346edbe50cbf8fd07aa42c77642577c73cd672b7b867c6c7e0c18ef`.

## Files outside git (first 16 hex of SHA-256, as accepted)

- `autopilot/autopilot.sh` `73ae8fafe668ccc0`
- `autopilot/context_budget.py` `a1b563566e59e4ad`
- `autopilot/token_report.py` `9826c4cdf25db3d6`
- `autopilot/hook.sh` `0c3558180e2b5b29`
- `autopilot/settings.json` `d4d0326eed7f3b32`
- `autopilot/protocol.md` `b930e3c3786df295`
- `autopilot/README.md` `b9ee6c2ac5c88013`
- `autopilot/tests/test_token2.py` `6716778c8150ebd8`
- `autopilot/tests/test_box_events.py` `edfbe7585d1bef4f`
- Backups from before the change: `autopilot/backups/*.bak-20261205`.

## Measured

**25 Dec 2026, `TOKEN-2-W1` passed** (autopilot `1225-1107-p18`; read-only). `token_report.py --since
"2026-12-05 11:58"`: 314 phases, median re-read per phase **12.9M** counted as the card counted (12.8M read
earlier on 25 Dec) against the pass line of 30M; once per model call 5.7M (against 19.4M for the 3 Dec phases
and 7.7M before the budget, both from the card). 200 handovers asked; the runner's log sums 1,986M re-read
over 324 phases, about 20M per story finished since (99, light ones included). **First-try acceptance:** 27
fresh reviews of stories since 5 Dec 11:58 ended accepted at their first verdict, none with changes requested
(three had a session cut off before its verdict); from 14 Nov to then one had (PR-005, 19 Nov). Later
changes count in these figures (model, effort, resume files, packets), so they do not say what the budget
alone saved.
