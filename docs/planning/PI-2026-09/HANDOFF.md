# Current handoff - 2026-12-27 (FIX-083 to FIX-086 accepted, one suite from 20:30; next: FIX-087's review)

## Now

- **Live: `c7cda08`** (27 Dec 01:00 push, CI green), FIX-073 to 077 and PR-025 in it. `SA-037-W1`: the push of 26 Dec deployed its last
  commit, so the watch paths work; left: a push of documents alone must deploy nothing.
- **Triage of 26 Dec, 8 causes, no new fix:** 4 before FIX-072's deploy; B-133 and B-312 again; 3 are one IPO dived too early (B-382).
- **Watches, 25 Dec:** 32 passed today, 40 open. `FIX-014-W1`, `067-W1`, `070-W1`, `071-W1`, `SA-041-W1` passed 26 Dec.
- **SA-041 is live:** `. ~/.ops_env; python scripts/ops/fetch_status.py` reads production's status.
- **CLEAN-003 step B's light half done** (25 Dec 01:15; [receipt](evidence/CLEAN-003-B-implementation.md)): the daily weight
  proposal and the monthly forecast scorecard are off (`rl.learning_diagnostics_enabled: false`); the 1st's mail is the money
  audit alone. Live. The story is blocked on PR-048. Watch `CLEAN-003-W1` (1 Jan).
- **FIX-075 to 082, 092 and 093 accepted** (reviews in `evidence/`; 075 to 077 live 27 Dec as `c7cda08`, CI green; 078 `6be0284f`, 079 `787b8fd8`, 080 `9148173a`, 093 `abe3650f`, 081 `89da8198`, 082 with 092 `1ab943da` merged, push pending): a failed
  corporate-action read sells nothing; a grade, a forecast, a merged holding, a hand sale and a trade's close allow for a bonus or split; an empty pledge
  table at NSE lets no pledged stock through (**live by Sat 2 Jan 12:30**); a transfer between promoters sells nothing; an announcement sells only when NSE's own words
  name a reason, and bad news of a holding's first days is kept (B-387, B-388). Watches `FIX-073-W1` to `FIX-082-W1`, `FIX-092-W1`, `FIX-093-W1`.
- **B-314's other money fixes, FIX-083 to 090, go first. All are built**, each on `story/<ID>`; resume files:
  [083](evidence/FIX-083-resume.md) (`40bc1892`, on 092; now `bca263f0`; [review](evidence/FIX-083-review.md): **accepted if a suite passes**, from 20:30; B-371, B-389),
  [084](evidence/FIX-084-resume.md) (`72adcee1`, on 083; now `d47f3c5b`; [review](evidence/FIX-084-review.md): **accepted if a suite passes**, the same one; B-390),
  [085](evidence/FIX-085-resume.md) (`40676850`, on 084; now `bb134a73`; [review](evidence/FIX-085-review.md): **accepted if a suite passes**, the same one; B-372),
  [086](evidence/FIX-086-resume.md) (`077fa3bc`, on 085; now `5981af56`; [review](evidence/FIX-086-review.md): **accepted if a suite passes**, the same one; B-373, B-391),
  [087](evidence/FIX-087-resume.md) (now `6926c4a1`; **next: end its [review](evidence/FIX-087-review.md)**, no check run; B-374),
  [088](evidence/FIX-088-resume.md) (`3d0a7db2`, on 087; light; checks pass; **suite after 087's**),
  [089](evidence/FIX-089-resume.md) (`1c95d6ef`, light; B-375), [090](evidence/FIX-090-resume.md) (`6b433e89`).
  **From 20:30, one suite** on the newest accepted commit of the chain, then one merge ([steps](evidence/FIX-086-resume.md)). 089, 090: take main in, checks; a fresh review of each but 088, 089.
  Later: [FIX-094](stories/FIX-094.md), [FIX-091](stories/FIX-091.md), [FIX-095](stories/FIX-095.md).
  No page build beside a suite: one stopped the 02:25 push test (B-379). `pytest` here exits 1 with all
  passed: a local file ([076](evidence/FIX-076.md), "Session 6").
- **PR-025 step 1 is in** (light; `8ae47ad9`; [receipt](evidence/PR-025-implementation.md)): for 14 days discovery asks up to 20
  analyses twice and records both; nothing acts on it. Must be live before Sat 2 Jan. Watch `PR-025-W1` (3 Jan).
- **Promoted 25 Dec** (yours): PR-025, 024, 021, 026, 023, 022, SA-028, after the money fixes; each only records or
  measures.
- **HARNESS-12 built and pushed** (25 Dec, light; [receipt](evidence/HARNESS-12.md)): the runner records what it does
  and `decide.py` answers beside it (agent-harness `92520d1`). Waits for five nights, from the runner's next start.
- **PAPER-3 in progress** ([receipt](evidence/PAPER-3.md), [resume](evidence/PAPER-3-resume.md)): planting, 26 of 60
  on 27 Dec 07:29, 4 in 18 hours, so by day no story suite; next look 28 Dec 07:30.
  Running, it holds the suite lock. **Before a suite, a browser or a page build**: `touch paper/experiment/planting.pause`,
  wait for the lock, and remove the file after. Until it ends, a story's suite runs 20:30-06:20 where it can wait (your order).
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
