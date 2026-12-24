# HARNESS-35: trim the box's rules (24 Dec 2026)

Light lane (autopilot tooling and documents: no buy, sell, size, grade, ledger or access change). Autopilot session
`1224-1310-p8` (Sonnet 5.6). Card: devops-product `docs/RULES-CHECK.md` parts A, B and C; D and E are untouched.

## What changed

**A, the box alert** (agent-harness):
- A `TASK_LIMIT` "no single runaway command to end" (700 tasks, nothing refused) is written once in `SESSION_LOG.md`
  and shows in `status`; it holds nothing. A refused start, `TASK_KILL`, `BOOT`, `OOM_KILL` and `ANOMALY` hold.
- `held_now` looks at the box each time, so `seen` lifts a hold in mid-phase; a turn not reminded while held is
  reminded then. `decide.py`, the tested model of the runner, says the same. No reason for the old "held to the phase's
  end" was found in the README, the tests or the git log.

**B:** `hold_story` may be empty and StockAgent's is (OPS-002 is done); the protocol says a phase never pushes main;
AGENTS.md lost "No autonomous creation of new chats"; one start order (the brief first, the setup check only on a fresh
clone, another device or a cloud session); HANDOFF's Telegram and night-window wording corrected. Item 6 (the suite wait
rule) was already settled by HARNESS-31. Also the push hook's message no longer names 00:10.

**C:** the resume-file and read-in-batches rules live in AGENTS.md (protocol.md points there); the triage steps moved to
`triage-steps.md`; HANDOFF's "START HERE" keeps only what is said nowhere else, with the laptop part in
`NEW-DEVICE.md`; what no longer waits for the owner moved word for word to HANDOFF-archive.md.

## Live from

`box_events.py` and `config.py` at once; `autopilot.sh` (the lifted hold, the empty hold story) from the autopilot's
next start. `protocol.md` from the next phase.

## Opus check 1 (opus, xhigh; read only; on the diff before the fixes)

One blocking, one medium, six low. Fixed since, **not yet read by a checker**:
- `test_harness17` pinned the protocol's copy of the resume rule: the words are now tested in AGENTS.md
  (`test_resume_file_harness17.py`), the pointer in `test_harness17`.
- A phase could now run `seen` itself and go on: the hook refuses it in a phase, with a test.
- The protocol's "read it first" no longer tells a fresh review to; the lifted-hold log line says "clear again".
- Instructions restored: HANDOFF's current-section list, `next_phase`, the 40 minutes and `--live`, the branch not to
  delete; the box check before any push; the resume file's commit. Stale pointers in `setup_dev.sh` and `ATLAS-9.md`.
- The hold-story test checks that no finished story holds; `test_taskguard` ties the warning's words to the guard's.

Left: `decide.py` does not model `seen` landing between two looks of one turn (it is not wired in).

## Tests so far

- `test_box_events`, `test_decide`, `test_harness10`: red first, then green (242 with three neighbours).
- After the fixes: nine harness files 195 run, only the new refusal's helper assertion failed, then fixed; that file and
  `test_pretool_bash` 101 OK. StockAgent's two files 21 passed. The record guards and the KT docs check: OK.
- **Not run:** the whole harness suite, the StockAgent suite, `proof`.
