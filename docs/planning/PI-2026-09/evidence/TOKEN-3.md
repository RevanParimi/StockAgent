# TOKEN-3: cost per accepted story, and a smaller fixed start (lever A): receipt

Status: **in progress**, handed over at the context budget (TOKEN-2). Lane: light (autopilot tooling;
no buy, sell, size, grade, ledger or access change). [Card](../stories/TOKEN-3.md).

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
