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

## Opus check 2 (opus, xhigh; autopilot `1224-1357-p9`, Sonnet 5.6, which finished the story)

On the whole diff of both repositories: nothing blocking; one medium, five low. All fixed:
- PR-018's question (keep the conviction rule, count one dive per stock, or cap the looks) still waits for the owner and had
  been archived with the finished items: it is back under "Waits for you".
- `box_events.py --runner-down seen` passed the hook: `seen` is now refused anywhere after that script (test red first).
- README: a held usage-limit retry does not go on (only a held reminder does); two stale lines.
- `harness.toml` says to clear a later `hold_story` in the commit that closes its story; AGENTS.md step 1 sends a phase back
  to "Now" where the brief cut it; two stale sentences in `NEW-DEVICE.md`.
The same checker then read only those fixes: all six closed, nothing new.

Also a change in behaviour beyond the card: a hold because the events log could not be read now lifts by itself once the
log reads clean.

## Tests

- agent-harness, whole suite on the diff before check 2's fixes: 1,255 passed, 6 skipped. After them, the two hook files: 101 passed.
- StockAgent, full suite through the guard, 24 Dec 14:58-15:42 IST, in the checkout with the planting paused: 11,469 passed,
  5 skipped, 1 xfailed; browser 62.
- A first suite run was stopped by the session to take in check 2's findings.
- A fresh reader of the old and new rule texts (card, part C): both Opus checks.

Accepted without a fresh-session review (light lane). Both sessions: `1224-1310-p8` built it, `1224-1357-p9` self-reviewed
the whole diff and ran the checks. agent-harness commit `c84e721` (pushed). StockAgent base `1b238c78`, diff digest
(sha256, first 16) `3a8e7c003ee6a1c3` of the rule, setting, script and test files.
- The new hold-story test run with the old `hold_story = "OPS-002"` put back (a detached worktree): 1 failed.
- `autopilot.sh proof`: HARNESS-35 is exempt. It does not count `harness.toml` as a product file, so the one file left is
  `scripts/setup_dev.sh`, where only a comment changed (the `Proof-exempt` line in the commit's body).
- Guards: handoff size, resume, watches, deletions, broad except, KT documents: OK.
