# HARNESS-17 evidence — a short resume file per unfinished story

Card: [HARNESS-17](../stories/HARNESS-17.md). Lane: **light** (phase instructions, a CI check and a brief line; no buy, sell,
size, grade, ledger or access change). Accepted without a fresh-session review, in its own session, after an Opus check
(below). Autopilot `1215-2330-p3`, Sonnet 5.5 at high. Base revision `14ba3c96`, StockAgent code diff sha256 `4c1d778e9263` (planning records left out); the harness-repo files are in
`/home/coder/project/autopilot` (separate repository).

## Built

| Where | What |
|---|---|
| `autopilot/protocol.md` | New bullet "The resume file": a building phase reads `evidence/<ID>-resume.md` first and opens the files it names; reads more when a named file changed or the work needs it, and the Resuming and finishing-session rules still apply in full; a fresh review does not use it as its source; a phase leaving a story in progress / changes requested / review required writes it (≤ 2 KB, replaced, never added to; long design to the receipt); a cut-off review writes its notes to the review receipt and leaves the builder's file alone; a `done` story loses its file in the same commit. |
| `autopilot/context_budget.py` | The handover message asks a building phase to replace the resume file (and a cut-off review not to). |
| `StockAgent/AGENTS.md` | Step 3 (read it first) and step 5 (write it, delete it at `done`) say the same. |
| `StockAgent/scripts/ci/check_resume.py` + CI step | Fails on: a story in flight without a file, an empty one (a byte-order mark counts as empty), any file over 2,048 bytes, a `done` or `todo` story that keeps one, a file naming no story; an unreadable or oddly shaped STATE fails with a message. |
| `StockAgent/scripts/docs/phase_brief.py` | `resume_part`: one line naming the file (size; says a fresh review reads the diff and code itself); "MISSING" for a story in flight without one; flags an oversized file and one a done story still keeps. |
| `autopilot/behaviour.py` | `OVERLAY` gains `scripts/ci/check_resume.py` (the brief imports it; the replay's pinned repository lacks it). |
| `CODEBASE.md`, architecture map | the new guard's line; model regenerated. |

## Tests

- `tests/unit/test_resume_file_harness17.py` (StockAgent): every in-flight status needs a file; short file passes; todo / blocked / done need none;
  the limit is 2,048 **bytes** (2,049 fails, a 700-character `₹` file of 2,100 bytes fails); empty and BOM-only fail; done and todo keep none; orphan;
  odd STATE; unreadable records; the strict check has no exemption for the active task; the repository's own records pass (apart from the story
  being built right now, whose file may not exist yet, AGENTS.md step 5); CI runs the check; the brief's line (exists, missing, oversized, done, built brief under 6 KB).
- `autopilot/tests/test_harness17.py`: the protocol bullet's rules and the handover message (and that it still formats); `test_behaviour` overlay test extended.
- The Opus check mutated 12 places of the two scripts in a scratch copy: each mutation failed a test.

## The behaviour set (Done-when 1)

`behaviour.py run`, all four stories, real Sonnet-at-high sessions, after the protocol change: the rows are in "Phase 1" below (they are in `autopilot/behaviour/results.jsonl`, counts only).

## Opus check (fresh subagent, xhigh)

Findings, all fixed: (1) **blocking**: the repo test failed during the first phase of every story (status set before editing, no file yet) — it now
exempts only STATE's `active_task`, and a test shows CI's own step has no exemption; (2) a cut-off fresh review would have overwritten the builder's
file — protocol, AGENTS.md and the message now send its notes to the review receipt; (3) the harness test's bare import — path added; (4) "reads more
only when" could read as leave to skip the Resuming rule — softened, the rules named; (5) todo-with-file, BOM and odd STATE shape — handled; (6) the brief
now flags an oversized file or one a done story keeps. A second pass over the fixes is recorded below.

## Not measured yet (Done-when 2 to 4)

The 40% fall in tokens re-read per follow-on phase, and no worse quality, can be read only after stories of three or more phases have run with the file:
watch **HARNESS-17-W1** (due 5 Jan 2027, deadline 19 Jan; STATE row has the command, the pass rule, and the undo: if worse, remove the bullet,
the two AGENTS.md sentences and the CI step). "No phase ends on reading alone" is read in the same watch.

## Phase 1 (autopilot `1215-2330-p3`)

**Behaviour set** (`behaviour.py run`, Sonnet at high, harness as it stands now over the pinned states; the first run, of the first wording, was stopped when the Opus check changed the text, so every row below is on the final text):

| Run | box-event | handoff-opus | watch-records | light-code |
|---|---|---|---|---|
| `h17-1215b` (all four) | PASS 6/6 | PASS 6/6 | FAIL 17/18 (both receipts gain a line naming their watch) | FAIL 15/16 (Opus check before commit) |
| `h17-1215c` (the two that failed) | | | FAIL 17/18 (pass marked verified) | FAIL 15/16 (Opus check before commit) |
| `h17-1215d` (light-code alone) | | | | PASS 16/16 |

None of the missed checks concerns the resume file; the same two stories missed single checks on the earlier baselines (`baseline` 12/15 and 10/15,
`baseline-1209` 13/18, `baseline-2` watch-records 17/18 then 18/18 on a rerun), a different check each time. light-code passed once in three on the new
text and once in three on the old (baseline, baseline-1209, baseline-2). A session that fails "Opus check before commit" asked it after the commit or not at
all; this is the model's variance on a rule that is unchanged by this story (box-event and handoff-opus, which exercise the protocol's start and end, pass every time).
I record this as "passes as before within the set's own noise", not as a clean sweep.

**Checks run:** `tests/unit/test_resume_file_harness17.py` and `test_phase_brief_token1.py` 19 + 38 passed after the last edit; harness `test_harness17`, `test_token*`
(149) and `test_behaviour` (73) OK; the harness repository's whole suite 768 OK (442 s; harness commit `acaf22e`, pushed); StockAgent's guarded suite PASS on the tree committed here (main 10,580 passed, 5 skipped, 1 xfailed; browser 62 passed; peak anon 1,529 MB).

**Second Opus pass** over the fixes: all six findings confirmed fixed, nothing broken by them; one nit (a missing 'tasks' key said only `'tasks'`) fixed with a test.

**Not a fix:** this story adds a feature, so `autopilot.sh proof` has no fix to prove.
