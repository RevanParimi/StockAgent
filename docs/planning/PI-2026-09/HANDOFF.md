# Current handoff - 2026-12-28 (eleven money fixes and FIX-096 merged; next PR-024's fresh review, then PR-021's build)

## Now

- **Live: `ee7a149e`** (pushed 16:37, up since 16:53, `/health` ok; FIX-093 is in it, in time). `SA-037-W1`: the push of 26 Dec deployed its last
  commit, so the watch paths work; left: a push of documents alone must deploy nothing.
- **[FIX-096](evidence/FIX-096.md) accepted and merged** (light; suite on `5ef9cab3`: 12,739 and 62): the app's search counter takes Tavily's
  limit of 500 searches, not 1,000. Live only after the next push and deploy; watch `FIX-096-W1`. The month was at 406 of 500 on 27 Dec.
- **Watches:** 32 passed 25 Dec. `FIX-014-W1`, `067-W1`, `070-W1`, `071-W1`, `SA-041-W1` passed 26 Dec. Sunday report of
  27 Dec (recorded 28 Dec): `FIX-028-W1` passed, none failed; `FIX-019-W1` extended to 27 Feb 2027 (no occasion yet). CI
  green on `ee7a149`.
- **SA-041 is live:** `. ~/.ops_env; python scripts/ops/fetch_status.py` reads production's status.
- **CLEAN-003 step B's light half done** (25 Dec 01:15; [receipt](evidence/CLEAN-003-B-implementation.md)): the daily weight
  proposal and the monthly forecast scorecard are off (`rl.learning_diagnostics_enabled: false`); the 1st's mail is the money
  audit alone. Live. The story is blocked on PR-048. Watch `CLEAN-003-W1` (1 Jan).
- **FIX-075 to 082, 092 and 093 accepted** (reviews in `evidence/`; all live; 078 `6be0284f`, 079 `787b8fd8`, 080 `9148173a`, 093 `abe3650f`, 081 `89da8198`, 082 with 092 `1ab943da`): a failed
  corporate-action read sells nothing; a grade, a forecast, a merged holding, a hand sale and a trade's close allow for a bonus or split; an empty pledge
  table at NSE lets no pledged stock through; a transfer between promoters sells nothing; an announcement sells only when NSE's own words
  name a reason, and bad news of a holding's first days is kept (B-387, B-388). Watches `FIX-073-W1` to `FIX-082-W1`, `FIX-092-W1`, `FIX-093-W1`.
- **B-314's other money fixes, FIX-083 to 091, 094 and 095, are accepted and merged** (`50a79a05`; full suite on `bcfb59ce`: 12,732 and 62 passed;
  reviews in `evidence/`). Live only after the next push and deploy; see them there before calling them fixed. In short: a crisis-day
  switch buys nothing, a bonus or split no longer moves a stored price line, a dividend is credited once, money put in is no gain, and
  NSE's words and promoters' filings are read more exactly. Watches `FIX-083-W1` to `FIX-091-W1`, `FIX-094-W1`, `FIX-095-W1`;
  filed B-371 to B-376 and B-389 to B-398.
- **Next: PR-024's fresh review** (decision path): built and tested on `story/PR-024` (`470051cf`, FIX-096 merged in), its suite in the clean
  copy since 09:26 ([resume](evidence/PR-024-resume.md)). Else [PR-021](evidence/PR-021-implementation.md) (in progress on `story/PR-021`,
  `44047a6c`: the filing parser, **tests never run**; [resume](evidence/PR-021-resume.md)), with no test, proof or packet beside a suite.
  No page build beside a suite (B-379). `pytest` here exits 1 with all passed: a local file ([076](evidence/FIX-076.md), "Session 6").
- **PR-025 step 1 is in** (light; `8ae47ad9`; [receipt](evidence/PR-025-implementation.md)): for 14 days discovery asks up to 20
  analyses twice and records both; nothing acts on it. Must be live before Sat 2 Jan. Watch `PR-025-W1` (3 Jan).
- **Promoted 25 Dec** (yours): PR-025, 024, 021, 026, 023, 022, SA-028, after the money fixes; each only records or
  measures.
- **HARNESS-12 built and pushed** (25 Dec, light; [receipt](evidence/HARNESS-12.md)): the runner records what it does
  and `decide.py` answers beside it (agent-harness `92520d1`). Waits for five nights, from the runner's next start.
- **PAPER-3 in progress** ([receipt](evidence/PAPER-3.md), [resume](evidence/PAPER-3-resume.md)): planting, 35 of 60
  on 28 Dec 07:13, 9 in 24 hours, so a story's suite need not give way by day; next look 29 Dec 07:30. Look-ahead is slowest (3 of 10).
  Running, it holds the suite lock. The pause left for FIX-096's suite was lifted 28 Dec 09:30. **Before a suite, a browser or a page build**: `touch paper/experiment/planting.pause`,
  wait for the lock, and remove the file after.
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
