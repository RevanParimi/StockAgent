# Current handoff - 2026-12-24 (PR-032's bench runs; the paper's planting is paused for a suite)

## Now

- **PAPER-3 in progress** (24 Dec; [receipt](evidence/PAPER-3.md), [resume](evidence/PAPER-3-resume.md)): the main run's
  planting runs alone in tmux `-L replay` `plant` (06:20-23:00 IST, account a). Look **25 Dec 07:30**.
  It holds the suite lock. **Before a suite or a browser:** `touch paper/experiment/planting.pause`,
  wait for the lock, and remove the file after.
- **HARNESS-31 is in** (24 Dec; [receipt](evidence/HARNESS-31.md)): `autopilot.sh suite start|result` tests a commit in a
  clean copy. **Until the autopilot is restarted** no `suite start` from 23:20 to 06:20, and `suite status` before a test.
- **HARNESS-34 done** (24 Dec, light; [receipt](evidence/HARNESS-34.md)): main is pushed when no job runs or is due in
  40 minutes (`scripts/ci/push_window.py`). The runner uses it **from its next start**; until then 00:10-06:20. Watch
  `HARNESS-34-W1`.
- **HARNESS-35 done** (24 Dec, light; [receipt](evidence/HARNESS-35.md)): a task warning with nothing refused holds
  nothing; `autopilot.sh seen` lifts a hold at once (the runner's part from its next start); a finished story holds no push.
- **HARNESS-24 done** (24 Dec, light; [receipt](evidence/HARNESS-24.md)): from the next phase a hook says whether a test
  run, push or deploy really happened (`EFFECT CHECK:` lines).
- **HARNESS-33 in progress** ([resume](evidence/HARNESS-33-resume.md)): its suite on `93ff40c4` is queued behind the
  paper's survivor check by `autopilot/runs/harness33-suite.sh`, with the planting paused: **no suite or browser until
  `autopilot/runs/harness33-suite.done` is there**; merge on a pass. **Next:** HARNESS-25. **Account b's lane** (your order, 24 Dec 10:10) has HARNESS-36,
  CLEAN-008, HARNESS-26 and -8: leave them; with no line from it by 26 Dec 23:59, the undone go back to todo.
- **PR-032 in progress** ([resume](evidence/PR-032-resume.md)): its bench runs in production since 24 Dec 17:58, once (it spends:
  **never start it again**); read it when `autopilot/runs/pr032-bench.done` is there. The lenses stay off until your word.
- **SA-025 done** (24 Dec, light; [receipt](evidence/SA-025-implementation.md)): every model, search and market-data request is one row, and
  `scripts/ops/run_cost.py` reads one run's requests and cost. Steps A, B are live; C waits for the push. Watch `SA-025-W1` (24 Dec 17:00 on).
- **SA-037 accepted** (23 Dec; [review](evidence/SA-037-review.md)), merged as `37b004ed`: a critical job missed while
  the app was away runs once if not too late, else you are told; one that was cut is never repeated. Watch `SA-037-W1`.
- **SA-029 accepted** (23 Dec; [review](evidence/SA-029-review.md)), merged as `82d04d7c`: if the worker that runs the jobs
  dies, the other takes over in about 5 seconds and you are told. Watches `SA-029-W1` (after the deploy), `SA-029-W2`.
- **MODEL-1 accepted** (23 Dec; [review](evidence/MODEL-1-review.md)), merged as `0dbd8644`: the chat, pre-open check, brief,
  purchase sentence and filings move to 1214; the analyst, verdict and bulk stay. Watch `MODEL-1-W1` (30 Dec).
- **Pushed 24 Dec 06:08** up to `00999d5` (CI green); later commits wait.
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
- **HARNESS-27 stopped at its first gate, nothing built** ([receipt](evidence/HARNESS-27.md)): one filing note would save
  1.3% of phase cost by the rule written first, about 3.5 to 5% counting the receipt too (borderline, lower lately).
  Say "reopen HARNESS-27" for a new rule on fresh phases; silence keeps the stop.
- **Your review ideas** (buys and sells, 22 Dec) are BACKLOG B-318 to B-325: no story until you pick one (after the paper).
- **B-285 still open:** your book's first open after a deploy took 11.3 s on 18 Dec, with the fix live.
- **EFF-50 planned again (part 10;** [resume](evidence/EFF-50-resume.md)**):** 39 runs left, about $343 (estimate), stop $1,029. The driver
  stopped at account a's limit (18 Dec 20:17 IST); tmux `bench-starter` (`-L replay`) starts it again after 23:10 and tonight's
  push (or once the runner is gone), `next --max 6`. No suite, no push beside it; the next phase reads `bench-runs/results.jsonl`.
- **EFF-50 waits for PAPER-3** (owner, 21 Dec); no longer pinned to account a; a task's arms run on one account.
- **Next, in a push window (its code is live): SA-041's rollout** ([runbook](../../modules/M12-status-runbook.md),
  "Switch it on"): a random `OPS_READ_TOKEN` in Railway (a variable change redeploys) and on this box, never in a record;
  then the check `ops_status_green` at Healthchecks.io before the next 06:30. The Railway connector can set it while the
  CLI is logged out. Then the watch `SA-041-W1` (due 17 Dec).
- **Yours to say:** SERP-1's rerun with names (812 searches, [receipt](evidence/SERP-1.md)); SERP-2.
- **Live:** YARD-1 (B-150), FLOOR-1 (B-145 to B-147); SHADOW-1 and FLOOR-2 in shadow (B-149, B-151); switching
  either on needs your word. **[CLEAN-003](evidence/CLEAN-003.md):** [PR-048](stories/PR-048.md) waits for your
  choices; steps B to E not before 23 Dec.

## Waits for you

- **PR-025** (two runs must agree before a buy) can start: MODEL-1 is done. Say "start PR-025"; silence leaves it paused.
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
- **Also optional:** lenses after the bench, at your word (B-61); removing the weekly
  off-site-copy watchdog line; anything to keep on LOG-2's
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
