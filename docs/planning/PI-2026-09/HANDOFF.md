# Current handoff - 2026-12-23 (PR-044, MODEL-1 and SA-029 accepted, push pending; heavy work first until 24 Dec 06:30; SA-037 in progress)

## Now

- **SA-037 in progress** (decision path; [build sheet](evidence/SA-037-implementation.md), [resume](evidence/SA-037-resume.md)): main part built, on its
  branch, full suite not run. A job missed while the app was away runs once if not too late, else you are told. Owed: redeploy rule, documents, suite.
- **SA-029 accepted** (23 Dec; [review](evidence/SA-029-review.md)), merged as `82d04d7c`, **push pending**: if the worker that runs the jobs
  dies, the other takes over in about 5 seconds and you are told. Watches `SA-029-W1` (after the deploy), `SA-029-W2`.
- **MODEL-1 accepted** (23 Dec; [review](evidence/MODEL-1-review.md)), merged as `0dbd8644`, **push pending**: the chat, pre-open check, brief,
  purchase sentence and filings move to 1214; the analyst, verdict and bulk stay. Watch `MODEL-1-W1` (30 Dec). Not live by
  24 Dec 09:15: correct its date in `config/decision_changes.yaml`.
- **Pushed 23 Dec:** 01:14, 04:18 (`cbbb1f5`, PR-027), 05:09 and 06:01 (`39e79be`): CI green, `/health` ok at 06:50.
- **Push pending (00:10):** PR-028, accepted (a loss limit for the whole book, **off**; watches `PR-028-W1` 27 Dec,
  `PR-028-R1` 8 weeks; before you switch it on: a stopped book's idle cash still goes into the index fund), and a
  one-line fix to a test of it that failed about 1 run in 10.
- **PR-044 accepted** (23 Dec, `1223-1233-p8`; [review](evidence/PR-044-review.md)), merged as `4d387976`, **push pending**: from Sat 26 Dec half
  the deep dives also read Exa's excerpts, half do not. Watches `PR-044-W1` (26 Dec), `PR-044-R1` (1 Mar: does it help?).
- **PR-020 done** ([receipt](evidence/PR-020-implementation.md)), **push pending**: Portfolio has "The record, on one page".
  Watch `PR-020-W1`.
- **PAPER-2 done** (23 Dec, [receipt](evidence/PAPER-2.md)); **amendment 2 is on OSF** (yours, approved 23 Dec 12:03 IST), so
  **PAPER-3 is free**: planting first; its main reviews wait for amendment 3 (the key's hash); ends **11 Jan**.
  [PAPER-4](evidence/PAPER-4.md)'s draft waits for your read.
- **FIX-070 and FIX-071 are live** (accepted 22 and 23 Dec; [070](evidence/FIX-070-review.md), [071](evidence/FIX-071-review.md)):
  on **Sat 26 Dec 12:30** the deals are fresh or you are told. Watches `FIX-070-W1`, `FIX-071-W1`, read together.
- **Your order of 23 Dec, 12:20, is in STATE** (until 24 Dec 06:30): PR-044 is done; **UI-1** (only when no suite and none of
  b's screens uses a browser), SA-037, SA-025; PR-032's bench when its hours allow.
  While these are held: HARNESS-26, then 25 (9, 10, 11 are a second session's until 06:30; 24 waits for 9). Small cards only when
  none can go on. A suite runs as soon as it is due; two finished stories may share one where safe. PAPER-3's planting fills only hours no heavy story needs the lock: in the
  background, `plant.py run --max 1`.
  **At 06:30 on the 24th:** delete PAPER-3's `comes_after`; set HARNESS-31 (a suite in a clean copy) to `todo`.
- **HARNESS-27 stopped at its first gate, nothing built** ([receipt](evidence/HARNESS-27.md)): one filing note would save
  1.3% of phase cost by the rule written first, about 3.5 to 5% counting the receipt too (borderline, lower lately).
  Say "reopen HARNESS-27" for a new rule on fresh phases; silence keeps the stop.
- **14 production watches read and filed** (22 Dec; each receipt's last section): 11 passed, PR-014-R1 and PR-047-S1 read
  (keep option A alone, provisional), **FIX-043-W1 failed** its written rule on the generic path (B-316, probably the rule).
  Freed: **PR-032** (bench PR-032-B1). About 14 past-deadline watches are still unread (B-307); the 20 Dec Sunday report too.
- **Your review ideas** (buys and sells, 22 Dec) are BACKLOG B-318 to B-325: no story until you pick one (after the paper).
- **B-285 still open:** your book's first open after a deploy took 11.3 s on 18 Dec, with the fix live.
- **EFF-50 planned again (part 10;** [resume](evidence/EFF-50-resume.md)**):** 39 runs left, about $343 (estimate), stop $1,029. The driver
  stopped at account a's limit (18 Dec 20:17 IST); tmux `bench-starter` (`-L replay`) starts it again after 23:10 and tonight's
  push (or once the runner is gone), `next --max 6`. No suite, no push beside it; the next phase reads `bench-runs/results.jsonl`.
- **EFF-50 waits for PAPER-3** (owner, 21 Dec); no longer pinned to account a; a task's arms run on one account.
- **Next, in a push window once the 00:10 push is live: SA-041's rollout** ([runbook](../../modules/M12-status-runbook.md),
  "Switch it on"): a random `OPS_READ_TOKEN` in Railway (a variable change redeploys) and on this box, never in a record;
  then the check `ops_status_green` at Healthchecks.io before the next 06:30. The Railway connector can set it while the
  CLI is logged out. Then the watch `SA-041-W1` (due 17 Dec).
- **Yours to say:** SERP-1's rerun with names (812 searches, [receipt](evidence/SERP-1.md)); SERP-2.
- **Live:** YARD-1 (B-150), FLOOR-1 (B-145 to B-147); SHADOW-1 and FLOOR-2 in shadow (B-149, B-151); switching
  either on needs your word. **[CLEAN-003](evidence/CLEAN-003.md):** [PR-048](stories/PR-048.md) waits for your
  choices; steps B to E not before 23 Dec.

## Waits for you

- **PR-025** (two runs must agree before a buy) can start: MODEL-1 is done. Say "start PR-025"; silence leaves it paused.
- **Your word, 10 Dec ~17:10 IST:** 7 Dec review **left as is** (B-256; not rerun); FIX-037's
  `close_source` refusal **not built** (recommended no); Serper's pack **expires 10 Jun 2027**, your
  date (B-88); the OpenRouter limit **not now** (B-197, parked); the 2027 NSE holidays **checked on
  30 or 31 Dec** (`B-103-W1`); the IPO verdict gate **extended to 31 Mar 2027**, verdicts dark,
  B-168 fixed first (FIX-063, done).
- **Email works again (B-156 closed):** all 9 emails of 9 and 10 Dec were accepted. Nothing to do.
- **Claude sign-ins:** a ends 4 Jan 2027, b 7 Jan (read 10 Dec; b was renewed). Nothing to do now:
  you are warned from 28 Dec.
- **[TOKEN-1](evidence/TOKEN-1.md)** (done): open the status page once on your phone,
  `<code-server address>/proxy/8766/` (guide 12-W, `TOKEN-1-E1`).
- **Optional, silence keeps today:** **"raise standing faults"** (B-194: a fault still happening is
  named again each week) and **"fix the audit headline"** (B-188: the advisor's record apart from
  the switch pairs) each become a small card.
- **PR-018, before its first look** (6 Dec at the earliest): it counts dives, not stocks, and looks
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
phase brief lists due ones. `CLEAN-004-W1`, `FIX-017-W1`, `PR-043-W1` run to 18 Dec.
`PR-014-R1`, `R2` keep their dates (capital changes on the deposit day: their baseline note).

## 28 Nov, afternoon (autopilot): PR-038's re-read, an early fail

- **Autopilot `1128-1529-p1`**, read-only. At 10 sessions, buying above the
  band (to 10%) trailed buying inside it: −8.1% against −6.1% vs the Nifty (24 and 26 dives);
  −4.6% against −2.8% without KMEW's unread split (FIX-034). By rule 8 the band stays, nothing
  is built; the 30-session test decides from Tue 22 Dec ([receipt](evidence/PR-038.md), phase 3).

# START HERE — standing rules

These opened the old "START HERE — resume checklist, in order"; its dated entries are in the archive.

**Which file holds what** (AGENTS.md, "Continuing the active PI", step 5):

- **The story's receipt** (`evidence/<ID>.md`) holds the detail of a phase: tests, manifest,
  digests, findings and commands.
- **The current section** (the first `#` section, above these rules) says what is true now and
  what comes next, in at most 8 KB: the next step, what
  is uncommitted or held, what is watched and from when, what waits for the owner, and the dated
  entries of stories not yet accepted, as written on their date (where they differ, "Now" holds).
  When a story is accepted, its dated entry moves word for word to the top of
  [HANDOFF-archive.md](HANDOFF-archive.md).
- **[STATE.json](STATE.json)** holds the status fields and one line of history per event.
  `next_phase` is at most 600 characters: the next first step and a pointer here. History older
  than 14 days and passed production checks move word for word to
  [STATE-history-archive.json](STATE-history-archive.json). A `done` story keeps its card in
  STATE; the rest of its entry moves word for word to
  [STATE-tasks-archive.json](STATE-tasks-archive.json) with `scripts/docs/archive_done_tasks.py`.
- **The archives** are read only when a card points there.

**Working from another device** (the owner, 7 and 17 Nov: a `continue` may start on another laptop or in a cloud
session). Pull `main` first. Git carries the code, the docs, STATE, this file, every card and every receipt, so
`continue` works from a fresh clone. A fresh clone lacks only what follows:

- **Regenerate the architecture map with any code change** (a `.py` under `core/`, `services/`,
  `src/backend/` or `scripts/`, `config.yaml`, or the map's curated files): run
  `python tools/architecture_map/model/generate.py` and commit what it writes, or CI's guard and
  the suite fail with the reason and the fix. A conflict on `model.json` is resolved the same way
  (MAP-001; MAP-005 adds the AGENTS.md rule). **And rebuild both pages** after a change to the
  curated model, a setting's default or a scheduled job: `npm ci && npm run build` in
  `tools/architecture_map/viewer` and in `tools/architecture_map/atlas` (ATLAS-2); the Atlas
  also after a Python file moves or goes, since it links to files. Tests fail otherwise.
- **Setup is automatic.** AGENTS.md's first step runs `bash scripts/setup_dev.sh --check`, and `bash scripts/setup_dev.sh`
  when something is missing. It creates `.venv` with the oldest Python from 3.11 up (the laptop keeps `.stockai`), installs
  the three requirement files, runs `npm ci` and installs Playwright's Chromium. On a new copy that took 5 min 26 s on
  17 Nov; a second run installs nothing. The suite needs no `.env` and no network (`tests/hermetic.py`, SA-005), and
  `.env` is never committed. Node.js itself and, to read production, `railway link` with a Railway login are not
  installed by the script.
- **`analysis_data/` (ignored), only on the device that wrote it:** raw diagnostics, probes and reviewer cases. Open cards name files in it:
  PR-035's `pr035/invest_probe.py`, PR-033's `pr033/watch_probe.py`, and reviewer cases named by PR-005, PR-007, PR-012,
  FIX-014, FIX-020, FIX-022, SA-031, SA-033, SA-041 and BACKLOG B-6. Where one is missing, write it again from the card's
  description and examples.
- **The assistant's notes on the laptop** (its memory folder, which no clone carries). What they hold that the
  repository's rules do not:
  - **Every push to `main` redeploys, docs-only too.** The deploy of 7 Nov took about 27 minutes. **Pushes go in the
    overnight window, 00:10–06:20 IST** (not on the 1st of the month; on Mondays not 03:00–04:00), once the full suite
    passes on that exact commit; outside it only at the owner's word (owner, 30 Nov 2026 17:45, which ended that
    morning's "push after every phase"). A push near a job in KT section 9 can disturb it (SA-037 is open), so read the
    IST clock first. Push with
    `git -c credential.username=RevanParimi push origin main`.
  - **KT, ARCHITECTURE and CODEBASE describe the current design:** no story notes, no commit, review or deploy history.
    Production facts go only in KT section 1.
  - **The owner decides from plain worked examples.** Optional technical calls are delegated: decide, record, tell.
  - **STATE.json is spliced, never re-dumped,** and repository files are written as LF bytes.
  - **Deleting lines from `milestones.yaml`** needs the owner's approval each time, except a watch's own entry
    leaving with its recorded result (AGENTS.md step 1: passed becomes `verified`, failed becomes a card or a B-nn;
    the STATE row and the registry entry leave together). That is a record, not a deletion.
  - **Owner setup waits for rollout:** Railway alerts, the OpenRouter key limit, Healthchecks.io with Telegram, SA-007's
    backup bucket. Remind the owner then.
  - **Run the full suite before any push** (about 26 minutes on the laptop; on the code-server
    only through `scripts/ci/guarded_suite.py`, its memory guard). On 17 Nov a push of documents and the docs
    check went without it, at the owner's "now", and its record says so.
  - **Other sessions may share a checkout** (eight on the laptop on 17 Nov). Before writing STATE or HANDOFF, list them
    and compare file times; run review tests in a detached `git worktree`. On any device, pull before committing and
    check `origin/main` again just before pushing.
  - **Look before calling something missing.** Search the code, the paused and removed cards and
    `docs/superpowers/specs` before saying a feature does not exist or writing a card for it. On 14 and 15 Nov three
    "missing" items already existed.
  - **Production is read only at the owner's word in the same conversation** (`railway ssh` probes). Otherwise hand
    the owner the command to run.
  - **When the owner asks to be walked through the product:** one point per reply, plain and exact, ending with "Next:"
    and the next topic.
  - **The unattended `continue` loop** (`scripts/devbox/auto_continue.sh`, a briefings file, waits at usage limits) is
    a draft on the branch `claude/serene-pascal-hm7lek`, not merged. It is the owner's tooling awaiting review: do not
    delete it.
- **The code-server** (added 17 Nov): the owner's standing instructions there, kept outside the
  repository, let its sessions (since 28 Nov) run pending read-only production checks within their
  card's times, and commit once a phase's checks pass. Its unattended loop runs one `continue`
  phase per fresh session, and its runner pushes waiting `main` commits in the overnight window,
  once the full suite passes on that commit (the owner, 30 Nov 17:45; phases do not push, and a
  manual session pushes its own only in the window or at the owner's word). On another device, fetch before writing
  STATE or HANDOFF: `main` may have moved. Its own Railway SSH key,
  `railway-devbox`, is registered (the owner's word, 18 Nov), so `railway ssh` probes run from
  the StockAgent folder there, at the owner's word in the same conversation.
