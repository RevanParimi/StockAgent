# TOKEN-3: cost per accepted story, and a smaller fixed start (lever A): receipt

Status: **done, 7 Dec 2026: lever A (the lean start) stays off** (see "Close", at the end). Accepted
without a fresh-session review (light: autopilot tooling, no buy, sell, size, grade, ledger or access
change), after the Opus checks; built by 1205-2337-p6 and 1206-0642-p1, closed by 1207-1607-p5. [Card](../stories/TOKEN-3.md).

## Phase 1: autopilot 1205-2337-p6, 5 to 6 Dec 2026, Sonnet 5.5 at high

Base: StockAgent `90a747f`. The code is in `/home/coder/project/autopilot`, outside this repository.
A usage limit stopped the phase at 23:54 IST; the runner resumed it at 00:24.

### Step 1: the per-story meter (built)

`token_report.py --stories [--since "YYYY-MM-DD HH:MM"]` adds up every `continue` phase of a story
(story: the phase's last `SESSION_LOG.md` header), sizes it from its commits on `main` (planning
records and the generated map left out) and calls it accepted when STATE says `done`.

Backfill from 1 Dec against the card's 5 Dec table (millions re-read, card / meter): FIX-037
37.2 / 37.3, FIX-039 33.9 / 33.9, FIX-040 33.6 / 33.6, FIX-041 37.5 / 37.5, FIX-050 12.7 / 12.8,
FIX-043 22.5 / 22.5, FIX-045 27.4 / 27.4, FIX-044 24.4 / 24.5. All within 0.1M.
From 1 Dec: 39 accepted stories, median 32.9M a story, 3.7M per file changed. From 5 Dec 00:00:
8 accepted, median 18.2M, 2.1M per file.
Limits: subagents are not counted; a phase cut off before its summary names no story and is listed
apart (3 Dec, `efa92786`, 24.2M, mostly ATLAS-8, whose line therefore reads far too cheap); a story
whose code is outside this repository has no size.

### Step 2: the fixed start, measured

Tiny sessions in tmux, in the StockAgent folder, flags as a phase's (without the protocol prompt),
two messages each: the first call, and the second, after connectors have connected. Tokens read:

| variant | model | call 1 | call 2 |
|---|---|---|---|
| as today | Haiku | 41,595 | 46,375 |
| no connectors, no engineering plugin | Haiku | 44,579 | 45,142 |
| as today | Sonnet | 41,100 | 45,861 |
| no connectors, no engineering plugin | Sonnet | 44,084 | 44,630 |
| the same, also without the Artifact tools | Sonnet | 34,018 | 34,560 |

One earlier Haiku session (as today; my script passed the prompt as a folder, so its first call came
60 s in) read 45,413.

- Switches, all in `claude --help` 2.1.337: `--strict-mcp-config` (drops the claude.ai connectors,
  the plugin's servers and the artifacts server), `--settings` with
  `enabledPlugins: {"engineering@synced": false}`, `--disallowedTools Artifact ArtifactData
  ArtifactComments`.
- The card's variant alone saves about 1.2K at call 2 (under its 5K line): when the artifacts
  server is gone, Claude Code's own large Artifact tool stands in for it. Without that tool too the
  saving is **11.3K** at call 2 (7.1K at call 1). `PushNotification`, `Agent`, `Bash`, `Skill`,
  `SendMessage`, `Monitor` and `ToolSearch` stay.
- Real phases (transcripts, 1 to 5 Dec): when the connectors arrive only after call 1 (34 of 44
  phases with a clear record), they come on top of the Artifact tool already loaded. Since 4 Dec the
  second call then reads about 64K (Sonnet 5.5 and Opus phases alike, around 1205-2337-p6), against
  about 51K when they were there at call 1. So the saving on a typical phase is likely above 11.3K
  (inferred from those two kinds; not measured with a lean phase).

**Decision:** the difference passes the 5K line, so lever A goes to the A/B. Dropping the Artifact
tool goes a step past the card's examples: no phase has ever called it, the protocol does not name
it, and it is what the dropped artifacts server replaces.

### Step 3: the A/B (built, switched off)

- `autopilot.sh`: `LEAN_START` = `off` (as shipped now), `ab` (each story gets a side when its first
  phase starts, lean, full, by turns; `lean-ab.tsv`) or `on`; a phase's side in `runs/<id>.lean`;
  a lean phase's meter line says "lean start". Replaced with `mv`.
- `token_report.py --ab`: per side, phases, missing-tool errors (a tool or skill the session did not
  have, or a tool search that found nothing, subagents included), accepted stories with files,
  re-read per file, tests added per story, and "ready to decide" at 4 a side. `--stories` marks each
  story lean, full or mixed; `--phase` adds missing-tool errors when there are any.

### Checks so far

- `python3 -B -m unittest discover -s /home/coder/project/autopilot/tests -p 'test_token*.py'`: 55 OK
  (TOKEN-1, 2 and 3), on the files below. The box-event, health and guard tests were not run.
- sha256 (first 16): `autopilot.sh` decbf142995837a9, `token_report.py` 2898cdb4a509cfb3,
  `tests/test_token3.py` 68ea86ba42673c91, `README.md` 04f8b21bd76a0e5e. Before copies:
  `autopilot/backups/token3-before/` (with the measuring script).
- Backfill and `--ab` were run on the box before the last label change to `autopilot.sh`.

### Owed, in this order (next phase)

1. **Opus check** (fresh subagent, Opus, xhigh) of the diff of `autopilot.sh` and `token_report.py`
   against the before copies, and of `tests/test_token3.py`. Not done. Leads: a run id repeats on a
   third start within one minute (older than this story; met in the tests); a story's side follows
   STATE's active or next story, so a phase that takes another story makes it "mixed"; `ab` mode
   keeps alternating after 4 a side.
2. The whole autopilot test folder, then the full guarded suite and the guards.
3. Set `LEAN_START=${LEAN_START:-ab}` (replace the file with `mv`; update the test that names `off`
   and the README line), then run the tests again.
4. Watch `TOKEN-3-W1` (STATE row and `config/milestones.yaml`): decide when `--ab` says ready. Until
   then the story is `blocked` with that reason, so the queue goes on to TOKEN-4's turn rule
   (TOKEN-4 waits for TOKEN-3's decision) and SA-036.

## Phase 2: autopilot 1206-0642-p1, 6 Dec 2026 from 06:42 IST, Sonnet 5.5 at high

Base: StockAgent `fa45256` (its changes here are records only). The phase read the whole story diff of
the runner, the meter and the tests itself.

### Opus check (fresh subagent, Opus at xhigh, two passes)

First pass on the files above: the lean phase keeps every tool, hook and permission the protocol
names; the flags are in `claude --help` 2.1.337 and parse as intended; resume keeps the side;
replacing `autopilot.sh` under a running runner is safe; its backfill reproduced all eight figures.

| finding | what | done |
|---|---|---|
| H1 high | a phase run with `LEAN_START=off` wrote "off" and was counted as the A/B's full side | records only in `on`/`ab`, saying `on` or `full`; the meter ignores any other word |
| M1 medium | the card's 10% per file with 4 stories a side is mostly noise | each side now shows the median context at call 2, the lever's direct measure; the card's rule and its every-other-story turns are unchanged (the owner's) |
| M2 medium | the missing-tool count can be tripped by a slip, and cannot see a tool simply absent | names printed per side; the count stays literal, as the card says; the "no phase uses them" wording corrected |
| L1 | the side follows STATE's story, the meter the summary header: inserted work and sub-IDs go "mixed" | recorded: such stories drop out |
| L2 | `ab` never stops by itself | `TOKEN-3-W1` sets `on` or `off` |
| L3 | a run id can repeat (older than this story) | [B-212](../BACKLOG.md) |
| L4 | `LEAN_START` in the environment of `start` does not reach the runner on a live tmux server | recorded: the value in the file counts |
| L5 | a failed settings write leaves the story `on` in `lean-ab.tsv`, so it goes "mixed" | recorded |

M1's figures are the reviewer's, from the 8 stories accepted since 5 Dec, not re-run here: expected
saving 8.1% at 11.3K a call and 9.3% at 13K; per-file cost CV 39% (80% since 1 Dec); in random 4/4
splits "lean passes" 38% of the time with no effect and 47-49% with the real one. Two further skews:
decision-path stories' fresh reviews are counted as phases while subagent checks are not, and account
b has no engineering plugin to drop. Correction to phase 1: the reviewer counted one 28 Nov phase that
called the claude.ai Railway docs connector 4 times; none has called the Artifact tool.

Tests were added for what the reviewer's 24 mutations missed (6 uncaught): a story not yet accepted,
the " · lean start" label, the last header standing, `ab` with an unreadable STATE; and for H1.

Second pass, on the final files: **accepted, no blocking finding**. It ran the new missing-tool reading
over every transcript on the box (4 real errors named, 1 empty search, no false hit); context at call
2 reads 50-52K or 63-65K on the 19 phases since 4 Dec (median 63.3K, re-run here).

### Checks on the final files

- sha256 (first 16): `autopilot.sh` d65351ae712d5535, `token_report.py` 6aea5e276d722c23,
  `tests/test_token3.py` 4ece0f515d75b2a1, `README.md` 0d6b617859b2708a. Story diff (runner and meter
  against `backups/token3-before/`, plus the test file): sha256 9a12f446d061330e.
- `python3 -B -m unittest discover -s /home/coder/project/autopilot/tests`: **151 OK** (box events,
  health, task guard, TOKEN-1 to 3).
- `token_report.py --ab` on the box: no phase on either side yet, "ready to decide: no".
- Full suite and guards: `guarded_suite.py` **PASS** (9,397 passed, 5 skipped, 1 xfailed; browser step 62 passed;
  peak anon 2,196 MB); `check_watches.py`, `check_broad_except.py`, `check_kt_docs.py`, the map's
  `check.py` and `check_handoff_size.py` OK. The suite ran on this tree with this line still empty.

### The A/B from here

`LEAN_START=ab`. The runner that was running this phase loaded the file with `off`, so the turns start
with the next `autopilot.sh start`. Its "off" records count nowhere; a story it begins and a later
runner finishes goes "mixed". **Decision (`TOKEN-3-W1`):** when `--ab` says ready, apply the card's
four conditions; set `LEAN_START` to `on` (all hold) or `off` (any fails), replace the file with `mv`,
update `test_the_shipped_value_is_the_ab` and the README line, run the autopilot tests, record both
sides here, and mark the story `done`. TOKEN-4 waits for that.

## Close: autopilot 1207-1607-p5, 7 Dec 2026, Sonnet 5.5 at high

Base: StockAgent `ac003c0`. The code is in `/home/coder/project/autopilot`, outside this repository.

### Decision: lever A is switched off

`LEAN_START` stays `off`. The owner replaced this card's A/B with the replay on 7 Dec (project CLAUDE.md
section 9: "TOKEN-3's decision now comes from TOKEN-5's replay"), the replay did not prove parity
([TOKEN-5](TOKEN-5.md): 3 of 12 runs counted, none to compare; the pilot did not complete), and the
owner's rule then is to keep the full setup. The card's own pass rule was therefore not applied. This
does not show that a lean start does worse work: nothing showed either.

### The A/B as it stood (`token_report.py --ab`, 7 Dec, about 16:10 IST; not judged)

| | lean | full |
|---|---|---|
| phases | 7 | 8 |
| missing-tool errors | 0 | 0 |
| median context at call 2 | 38.9K | 63.7K |
| accepted stories with files (4 needed) | 1 (FIX-053) | 2 (PR-014, PR-010) |
| re-read per file changed | 3.43M | 2.02M |
| tests added per story | 6.0 | 7.5 |

In neither side: FIX-015, FIX-052, PR-013, TOKEN-5. The lean start is 24.8K smaller at call 2 (the card
asked for 5K), so the saving at the start is real; what is not shown is that the work is the same. One and
two stories say nothing about cost or tests. The per-story meter of step 1 stays in use (`--stories`).

### What changed

- `tests/test_token3.py`: `test_the_shipped_value_is_the_ab` (stale since `off` was shipped; it failed,
  1 of 20, at the start of this phase) is replaced by a test of the behaviour: with nothing set, two
  phases start full and no side is recorded.
- `autopilot.sh`: comment only (why it is off; `on` or `ab` need a new proof and the owner's word).
  Replaced by rename. `README.md`: the lean-start line.
- sha256 (first 16), before -> after: `autopilot.sh` a701e4fb21322115 -> acae727894c88710,
  `README.md` 848eab210250f8e1 -> d6ff7e79aeeb56bc, `tests/test_token3.py` bc51ade93dd967de ->
  cfa90d76e7039ccb. Before copies: `autopilot/backups/token3-close-before/`.

### Opus check (fresh subagent, Opus at xhigh): accepted, no high or medium finding

The runner's change is comments only and the live runner is safe (it holds the old file; the new one came
by rename). The new test fails when the shipped value is `ab` or `on`, and passes with `LEAN_START=ab`
in the caller's shell. Nothing else in the autopilot folder says the A/B is running.

| finding | what | done |
|---|---|---|
| L1 low | the test's own tmux server keeps its first environment, so a later `lean=None` run in one test could inherit an earlier value | not changed: the new test calls the helper once, on a fresh server |
| L2 low | `--ab` still prints "ready to decide" | not changed: it reports past phases |

### Left open

- `TOKEN-3-W1` is settled but not removed: deleting its `config/milestones.yaml` entry needs the owner's
  word. The entry and its STATE row now say so (`needs: read` kept: an `eyes` watch must name a guide
  case, and there is nothing to look at).
- **TOKEN-4 is blocked on the owner's word** (a decision of this phase). Its A/B would run live stories
  at a 250K budget, a setup not proven equal, against the owner's 7 Dec rule for every token optimization,
  and 4 stories a side cannot prove it (TOKEN-3's M1 above). Recommended: park it, as TOKEN-6 is.
- `lean-ab.tsv` and the card's text are kept as records.

### Checks

- `python3 -B -m unittest discover -s /home/coder/project/autopilot/tests`: **239 OK** (201.6 s), on the
  files above.
- First full suite under the memory guard, 7 Dec about 16:17 to 16:46 IST: **FAIL**, 1 of 9,447 in the main
  step (`test_the_repositorys_watches_load_and_name_real_checks`: this phase had set the settled watch to
  `needs: eyes` with no guide case). Browser step 62 passed; peak anon 1,962 MB. Fixed in the registry, not
  in the test.
- Full suite under the memory guard again, on the corrected tree, 7 Dec 16:47 to 17:15 IST: **PASS** (main
  9,447 passed, 5 skipped, 1 xfailed; browser 62 passed; peak anon 2,323 MB, in the map's galaxy browser
  test). Guards exit 0: broad-except, deletions, map, handoff size, watches, KT docs. These two lines were
  added after the run; the guards and the tests that read the planning records ran again on the final tree.
- Self-review of the whole diff (tests, comment, README line, records): no further change.


## TOKEN-3-W1 removed (8 Dec 2026)

The owner's word, 8 Dec 2026 (CLAUDE.md section 9): **"remove TOKEN-3-W1"**. Its STATE row moved to
`STATE-history-archive.json` with status `closed`, and its `config/milestones.yaml` entry was
removed in the same commit (autopilot `1208-0908-p1`). Nothing was left to read.
