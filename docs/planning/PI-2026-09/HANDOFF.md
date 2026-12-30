# Current handoff - 2026-12-30 (0727be08 with PR-024 pushed 00:46; PR-021's last suite runs on 35491096, with FIX-102; next EXAM-1)

## Now

- **Live: `0727be0`** (the runner's push, 30 Dec 00:46; deploy SUCCESS, CI green): PR-024 is in it, shadow only, watch `PR-024-W1` (3 Jan).
  FIX-083 to 096 are live since 28 Dec 14:18: their watches can now be read; none is seen working yet.
- **Watches:** 32 passed 25 Dec. `FIX-014-W1`, `067-W1`, `070-W1`, `071-W1`, `SA-041-W1` passed 26 Dec. Sunday report of
  27 Dec (recorded 28 Dec): `FIX-028-W1` passed, none failed; `FIX-019-W1` extended to 27 Feb 2027 (no occasion yet). CI
  green on `ee7a149`.
- **SA-041 is live:** `. ~/.ops_env; python scripts/ops/fetch_status.py` reads status.
- **CLEAN-003 step B's light half done** (25 Dec 01:15; [receipt](evidence/CLEAN-003-B-implementation.md)): the daily weight
  proposal and the monthly forecast scorecard are off (`rl.learning_diagnostics_enabled: false`); the 1st's mail is the money
  audit alone. Live. The story is blocked on PR-048. Watch `CLEAN-003-W1` (1 Jan).
- **[PAPER-5](evidence/PAPER-5.md) accepted** (29 Dec; light): the second scorer is `tencent/hy4.1-flash`; amendment 3 section 2b
  is filled. You file it when planting ends and the key's hash is in it (PAPER-3). [PAPER-6](evidence/PAPER-6.md) done 30 Dec (Rattle in 2.4).
- **[PR-021](evidence/PR-021-review.md): accepted; its suite runs on `35491096`** since 04:00, 30 Dec (look at 05:45). On `0088df03` one browser
  case failed, read too early: [FIX-102](evidence/FIX-102.md), tests only, on the same branch. Next: [resume](evidence/PR-021-resume.md); live before Sat 2 Jan 12:30.
  ([HARNESS-12](evidence/HARNESS-12.md) done, 0
  differences.) `pytest` here exits 1 with all passed: a local file ([076](evidence/FIX-076.md), "Session 6"). Money fixes 075 to
  095 are live: entries in the archive.
- **[OPS-008](stories/OPS-008.md): every eyes check run** ([receipt](evidence/OPS-008.md)). Passed: `FIX-032-W1`, `PR-010`, `020`,
  `027`, `028`, `040`, `044`, `SA-042`, `TOKEN-1`. Failed: `PR-001-E1` (B-411), `PR-007-E1` and `PR-045-E1` (FIX-097; the reasons
  setting stays on), `PR-046-E1` (B-407), `PR-032-W1` (B-406). `done` waits only for PR-021's suite, which holds
  these records ([resume](evidence/OPS-008-resume.md)). [EXAM-1](stories/EXAM-1.md) all 143 keys written, unread; two faults in the bank ([resume](evidence/EXAM-1-resume.md)); then [EXAM-2](stories/EXAM-2.md), ahead of FIX-097.
- **[FIX-103](evidence/FIX-103.md) done** (30 Dec, tests only): the suite passes in a Claude Code cloud session (0 failed, 3 before).
- **Evening triage, 30 Dec** (7 causes, no P0, all marked): 5 are thesis reviews cut at 300 tokens, 4 of 23 calls
  (`41afeaf9`, `22d1e740`, `6bd576a8`, `96267233`, `db465582`) ─► [FIX-099](stories/FIX-099.md); `7c508ae6` sector keys ─► B-13;
  noise `7ad3b1a8` (the backup watch closed: copy off-site). B-413 new. **FIX-101 is a cloud session's** (blocked here).
- **Your inbox, 28 Dec:** [FIX-097](stories/FIX-097.md) (the reasons users read), [FIX-098](stories/FIX-098.md) (three buy facts),
  [OPS-008](stories/OPS-008.md) (the eyes checks are Claude's), [PAPER-5](stories/PAPER-5.md) (the blind scorer).
- **New tasks, 29 Dec** (yours; [research](evidence/DATA-RESEARCH-2026-12-29.md)): **DATA-4 first** (a lost link cannot be made later; [why](evidence/DATA-MODULES-2026-12-29.md)), then [LEARN-1](evidence/LEARNING-2026-12-29.md), SA-028 step 1
  (phone 21 s to 1.1 s), FIX-101, DATA-1, CI-1, DATA-2, DATA-3, HARNESS-37, in STATE after FIX-099. DATA-1's part 1 works: the first copy (61.8 MB) reached the bucket 29 Dec 23:30.
- **PR-025 step 1 is in** (light; `8ae47ad9`; [receipt](evidence/PR-025-implementation.md)): for 14 days discovery asks up to 20
  analyses twice and records both; nothing acts on it. Must be live before Sat 2 Jan. Watch `PR-025-W1` (3 Jan).
- **Promoted 25 Dec** (yours): PR-025, 024, 021, 026, 023, 022, SA-028, after the money fixes; each only records or
  measures.
- **PAPER-3 in progress** ([receipt](evidence/PAPER-3.md), [resume](evidence/PAPER-3-resume.md)): planting, 51 of 60
  on 29 Dec 12:56 (left: 6 look-ahead, 3 stale-price), on account b since 12:59 (yours); it may end a little under 60. Next look 30 Dec 07:30.
  Running, it holds the suite lock. **Before a test, a suite, a browser or a page build**: `touch paper/experiment/planting.pause`,
  wait for the lock, and remove the file after. Phase 4 ran small tests beside its suite near 14:42 to 14:50 (29 Dec).
- **HARNESS-25 done, switched off** (24 Dec, light; [receipt](evidence/HARNESS-25.md)): a script answers `autopilot status`
  and `push window` with no model. Do not run `answer.py on` before your trial (Waits for you).
- **PR-028 accepted** (a loss limit for the whole book, **off**; watches `PR-028-W1` 27 Dec, `PR-028-R1` 8 weeks; before you
  switch it on: a stopped book's idle cash still goes into the index fund).
- **PAPER-2 done** (23 Dec, [receipt](evidence/PAPER-2.md)); **amendment 2 is on OSF** (yours, approved 23 Dec 12:03 IST), so
  PAPER-3's main reviews wait for amendment 3 (the key's hash); ends **11 Jan**.
  [PAPER-4](evidence/PAPER-4.md)'s draft waits for your read.
- **Box events:** 26 Dec 06:11 `TASK_KILL` at 717 tasks: the harness UI track's touch test left its pages open (587 browser tasks
  ended); that track repaired it, and it was marked as seen at 12:34. 24 Dec 04:01 `TASK_LIMIT` at 704: HARNESS-35 part A.
- **Your review ideas** (buys and sells, 22 Dec) are BACKLOG B-318 to B-325: no story until you pick one (after the paper).
- **B-285 open:** your book's first open after a deploy took 11.3 s (18 Dec).
- **EFF-50 planned again (part 10;** [resume](evidence/EFF-50-resume.md)**):** 39 runs left, about $343 (estimate), stop $1,029. The driver
  stopped at account a's limit (18 Dec 20:17 IST); tmux `bench-starter` (`-L replay`) starts it again after 23:10 and tonight's
  push (or once the runner is gone), `next --max 6`. No suite, no push beside it; the next phase reads `bench-runs/results.jsonl`.
- **EFF-50 waits for PAPER-3** (owner, 21 Dec); no longer pinned to account a; a task's arms run on one account. Arm A is unchanged by HARNESS-27 and -28.
- **Yours to say:** SERP-1's rerun with names (812 searches, [receipt](evidence/SERP-1.md)); SERP-2.
- **Live:** YARD-1 (B-150), FLOOR-1 (B-145 to B-147); SHADOW-1 and FLOOR-2 in shadow (B-149, B-151); switching
  either on needs your word. **[CLEAN-003](evidence/CLEAN-003.md):** its step C waits for [PR-048](stories/PR-048.md),
  and that for your choices.

## Waits for you

- **Two builders at once (HARNESS-36):** the plan is in `devops-product/docs/PARALLEL-STAGE1-OWNER.md`; nothing to
  say until the paper's main run is over.
- **Optional, silence keeps today:** **"raise standing faults"** (B-194: a fault still happening is
  named again each week) and **"fix the audit headline"** (B-188: the advisor's record apart from
  the switch pairs) each become a small card.
- **PR-018, before its first look** (6 Dec at the earliest; none recorded yet): it counts dives, not stocks, and looks
  never stop. Keep it, count one dive per stock a look, or also cap the looks (B-54, B-55); silence
  keeps it.
- **Sign-ins end soon:** a on **4 Jan** (on the code-server: `claude auth login`), b on **7 Jan** (`claude-b auth login`). The
  autopilot on an account stops when its sign-in ends. Then set the new date in `config/expiries.yaml`.
- The phone checks that were listed here are Claude's now (OPS-008).
- **Optional (FIX-052 step 4):** "restore the paper hint files" (7 restored, 6 removed in
  production); silence leaves them until January's forecast.
- **Deferred by you, 28 Nov:** PR-048's five choices; removing the `/analytics` feed (SA-032).
- **Also optional:** removing the weekly off-site-copy watchdog line; anything to keep on LOG-2's
  [disposable list](../../modules/DELETIONS.md) (B-99).

## Watched, and from when

Commands and pass rules: STATE `pending_production_checks`; dates: `config/milestones.yaml`; the
phase brief lists due ones.
`PR-014-R1`, `R2` keep their dates (capital changes on the deposit day: their baseline note).

# START HERE — standing rules

Which file holds what, and when an entry moves to the archive: AGENTS.md, "Continuing the active PI",
steps 1 and 5. The current section (the first `#` section) holds the next step,
what is uncommitted or held, what is watched and from when, what waits for the owner, and the dated entries of
stories not yet accepted, as written on their date (where they differ, "Now" holds). `next_phase` is the next
first step and a pointer here. **On another device, a fresh clone or a cloud session, read
[NEW-DEVICE.md](NEW-DEVICE.md) first.**

- **Regenerate the architecture map with any code change** (a `.py` under `core/`, `services/`,
  `src/backend/` or `scripts/`, `config.yaml`, or the map's curated files): run
  `python tools/architecture_map/model/generate.py` and commit what it writes, or CI's guard and
  the suite fail with the reason and the fix. A conflict on `model.json` is resolved the same way
  (MAP-001; MAP-005 adds the AGENTS.md rule). **And rebuild the Atlas** after a change to the
  curated model, a setting's default or a scheduled job, or after a Python file moves or goes (it links to files):
  `npm ci && npm run build` in `tools/architecture_map/atlas`. Tests fail otherwise.
- **Every push to `main` redeploys, docs-only too** (owner, 24 Dec 2026: push only when no job of the app runs and none
  is due in the next 40 minutes). The windows are in the M12 runbook, [When to push](../../modules/M12-status-runbook.md#when-to-push);
  `python scripts/ci/push_window.py` says whether one is open (`--live` also asks the app). One push a window, once the full suite passes on that
  exact commit; outside it only at the owner's word.
- **The branch `claude/serene-pascal-hm7lek`** (an unmerged draft of the owner's tooling) is not to be deleted.
- **KT, ARCHITECTURE and CODEBASE describe the current design:** no story notes, no commit, review or deploy history.
  Production facts go only in KT section 1.
- **The owner decides from plain worked examples.** Optional technical calls are delegated: decide, record, tell.
- **STATE.json is spliced, never re-dumped,** and repository files are written as LF bytes.
- **Deleting lines from `milestones.yaml`** needs the owner's approval each time, except a watch's own entry
  leaving with its recorded result (AGENTS.md step 1: passed becomes `verified`, failed becomes a card or a B-nn;
  the STATE row and the registry entry leave together). That is a record, not a deletion.
- **Owner setup waits for rollout:** Railway alerts, and the OpenRouter key limit (parked, B-197). Remind the owner then. Alerts go to Discord through Healthchecks.io (owner, 8 and 9 Dec).
- **Run the full suite before any push** (on the code-server only through `scripts/ci/guarded_suite.py`, its memory
  guard).
- **Other sessions may share a checkout.** Before writing STATE or HANDOFF, list them and compare file times; run
  review tests in a detached `git worktree`. On any device, pull before committing and check `origin/main` again just
  before pushing.
- **Look before calling something missing.** Search the code, the paused and removed cards and
  `docs/superpowers/specs` before saying a feature does not exist or writing a card for it. On 14 and 15 Nov three
  "missing" items already existed.
- **Production is read only at the owner's word in the same conversation** (`railway ssh` probes). Otherwise hand
  the owner the command to run. On the code-server the owner's standing grant for read-only checks applies
  (NEW-DEVICE.md, "The code-server").
- **When the owner asks to be walked through the product:** one point per reply, plain and exact, ending with "Next:"
  and the next topic.
