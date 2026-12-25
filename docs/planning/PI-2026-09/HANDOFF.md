# Current handoff - 2026-12-25 (FIX-073 to 075 wait for tonight's suites; build FIX-076)

## Now

- **Watch paths are on since 25 Dec 11:00** (`SA-037-W1` step 2; [read](evidence/SA-037-review.md)): after the next push
  that holds code, `railway deployment list` must show its last commit deployed; if not, empty the paths and redeploy.
- **Watches, 25 Dec:** 32 passed today, 43 open. Due: `FIX-014-W1` (after the 26 Dec 12:30 run), `FIX-067-W1` (a, c),
  both by 27 Dec. Filed: B-357 to B-360.
- **PR-038 closed, "no benefit"** (25 Dec; [receipt](evidence/PR-038.md), phase 4): the 2% entry band stays. In the paper
  lane the BUY dives trail the NIFTY 50 by 14 points over 30 sessions even inside the band (26 buys).
- **SA-041 rolled out** (25 Dec 10:40; [receipt](evidence/SA-041-implementation.md), "Rollout"): `. ~/.ops_env; python
  scripts/ops/fetch_status.py` reads production's status (AMBER at 10:55). Left of `SA-041-W1`: the 06:30 ping on 26 Dec.
- **PR-032 done: industry lenses on in the code** (24 Dec 23:19, light; [receipt](evidence/PR-032-implementation.md), "Switched on"),
  at your word. Live since 25 Dec 02:20, before Saturday's run. The bench did not measure the model's own
  conviction, which sets the 0.55 buy floor: `PR-032-W1` (27 Dec on) reads it. Back: `lenses.enabled: false`.
- **CLEAN-003 step B's light half done** (25 Dec 01:15; [receipt](evidence/CLEAN-003-B-implementation.md)): the daily weight
  proposal and the monthly forecast scorecard are off (`rl.learning_diagnostics_enabled: false`); the 1st's mail is the money
  audit alone. Live. The story is blocked on PR-048. Watch `CLEAN-003-W1` (1 Jan).
- **Money fixes filed** (25 Dec): B-314's 21 findings all hold by reading the code; FIX-073 to 090, first in the queue.
- **FIX-073 in progress** ([receipt](evidence/FIX-073.md), [resume](evidence/FIX-073-resume.md)): built and self-reviewed on
  `story/FIX-073` (`3d4f6266`). Proof, guards and full suite owed **from 25 Dec 20:30**, then a fresh review. Filed: B-361.
- **FIX-074 in progress** ([receipt](evidence/FIX-074.md), [resume](evidence/FIX-074-resume.md)): built on `story/FIX-074`
  (`79b360ba`). Proof and full suite owed, **after FIX-073's**, then a fresh review.
- **FIX-075 in progress** ([receipt](evidence/FIX-075.md), [resume](evidence/FIX-075-resume.md)): built on `story/FIX-075`
  (`c22b7ec6`). The same owed, **after FIX-074's**. B-362.
- **Seven stories promoted** (25 Dec, the owner: "check if they can be used now"): PR-025, 024, 021, 026, 023, 022, SA-028, in that
  order, after the money fixes. Each only records or measures (`scope_note`); a switch-on keeps its rule.
- **HARNESS-12 built and pushed** (25 Dec, light; [receipt](evidence/HARNESS-12.md)): the runner records what it does
  and `decide.py` answers beside it (agent-harness `92520d1`). Waits for five nights, from the runner's next start.
- **PAPER-3 in progress** (24 Dec; [receipt](evidence/PAPER-3.md), [resume](evidence/PAPER-3-resume.md)): the main run's
  planting runs alone in tmux `-L replay` `plant` (06:20-23:00 IST, account a). 7 of 60 survivors on 25 Dec; look **26 Dec 07:30**.
  It holds the suite lock. **Before a suite or a browser:** `touch paper/experiment/planting.pause`,
  wait for the lock, and remove the file after. Until it ends, a story's suite runs 20:30-06:20 where it can wait (your order).
- **HARNESS-31 is in** (24 Dec; [receipt](evidence/HARNESS-31.md)): `autopilot.sh suite start|result` tests a commit in a
  clean copy. **Until the autopilot is restarted** no `suite start` from 23:20 to 06:20, and `suite status` before a test.
- **HARNESS-34 done** (24 Dec, light; [receipt](evidence/HARNESS-34.md)): main is pushed when no job runs or is due in
  40 minutes (`scripts/ci/push_window.py`). The runner uses it **from its next start**; until then 00:10-06:20. Watch
  `HARNESS-34-W1`.
- **HARNESS-25 done, switched off** (24 Dec, light; [receipt](evidence/HARNESS-25.md)): a script answers `autopilot status`
  and `push window` with no model. Do not run `answer.py on` before your trial (Waits for you).
- **Pushed 25 Dec 02:03** up to `faf433b` (37 commits; deployed, CI green).
- **PR-028 accepted** (a loss limit for the whole book, **off**; watches `PR-028-W1` 27 Dec, `PR-028-R1` 8 weeks; before you
  switch it on: a stopped book's idle cash still goes into the index fund).
- **PR-044 accepted** (23 Dec, `1223-1233-p8`; [review](evidence/PR-044-review.md)), merged as `4d387976`: from Sat 26 Dec half
  the deep dives also read Exa's excerpts, half do not. Watches `PR-044-W1` (26 Dec), `PR-044-R1` (1 Mar: does it help?).
- **PAPER-2 done** (23 Dec, [receipt](evidence/PAPER-2.md)); **amendment 2 is on OSF** (yours, approved 23 Dec 12:03 IST), so
  PAPER-3's main reviews wait for amendment 3 (the key's hash); ends **11 Jan**.
  [PAPER-4](evidence/PAPER-4.md)'s draft waits for your read.
- **FIX-070 and FIX-071 are live** (accepted 22 and 23 Dec; [070](evidence/FIX-070-review.md), [071](evidence/FIX-071-review.md)):
  on **Sat 26 Dec 12:30** the deals are fresh or you are told. Watches `FIX-070-W1`, `FIX-071-W1`, read together.
- **Box alert, 24 Dec 04:01 IST:** `TASK_LIMIT` at 704 tasks, no single runaway command to end (second sessions were
  running); report `autopilot/taskguard/incidents/20261224-040104-TASK_LIMIT.txt`. HARNESS-35 part A.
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
- **[TOKEN-1](evidence/TOKEN-1.md)** (done): open the status page once on your phone,
  `<code-server address>/proxy/8766/` (guide 12-W, `TOKEN-1-E1`).
- **Optional, silence keeps today:** **"raise standing faults"** (B-194: a fault still happening is
  named again each week) and **"fix the audit headline"** (B-188: the advisor's record apart from
  the switch pairs) each become a small card.
- **PR-018, before its first look** (6 Dec at the earliest; none recorded yet): it counts dives, not stocks, and looks
  never stop. Keep it, count one dive per stock a look, or also cap the looks (B-54, B-55); silence
  keeps it.
- **On a phone:** guide 11-M (`PR-040-W1`), 11-N, 11-O, 11-R (`PR-010-W1`), 11-H to 11-J (`PR-001-E1`); PR-007's
  reasons (11-Q, `PR-007-E1`: keep three examples); the map's walk-through (11-P). Your re-run of FIX-032's
  probe (`FIX-032-W1`). ATLAS-9 waits for "retire the 3D map".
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
  (MAP-001; MAP-005 adds the AGENTS.md rule). **And rebuild both pages** after a change to the
  curated model, a setting's default or a scheduled job: `npm ci && npm run build` in
  `tools/architecture_map/viewer` and in `tools/architecture_map/atlas` (ATLAS-2); the Atlas
  also after a Python file moves or goes, since it links to files. Tests fail otherwise.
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
- **Owner setup waits for rollout:** Railway alerts, the OpenRouter key limit (parked, B-197) and SA-007's backup
  bucket. Remind the owner then. Alerts go to Discord through Healthchecks.io (owner, 8 and 9 Dec).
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
