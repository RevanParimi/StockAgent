# Current handoff - 2026-12-11 (night's deploy live; SA-034 and five more wait for the push)

## Now

- **Deployed 11 Dec 01:10 IST** (`8bf4d1b`, Railway `fdf3c450`, `/health` 200, CI green): FIX-014,
  FIX-062, FIX-063, FIX-064, PR-012, EXPIRY-1, HARNESS-4. Rollback of PR-012: `events.model: ""`,
  `advisor.narrate_model: ""`. B-261 (the screen ranks tiny insider nets) came from FIX-014's review.
- **The missed IPO verdicts are rebuilt** ([receipt](evidence/FIX-063.md), "Production"): 20 rows
  written 01:11 IST after a backup (the 18, and two that closed 10 Dec); six had not listed yet.
  A second dry run finds none. `FIX-063-W1` stays open from Sat 12 Dec.
- **A deploy now reaches phones, seen live** (`FIX-062-W1` passed): an old phone profile upgraded
  itself on first open and showed the app.
- **Triage 10 Dec, 12 causes, no P0:** `GET /portfolio` slow x2 (FIX-061, deployed since); SBIN.NS
  no data from Yahoo for 3 minutes x3 (noise); ACE skipped by the 9 Dec review, added the evening
  before, x2 (B-253); one feedback lesson with an unknown category (B-254); sector keys missing
  (B-13); weekly reminders (SA-007, B-193, B-194). **18:30 read: 1 cause**, the daily error-backlog
  notice with a new count (B-194 again).
- **SA-042's witness works:** `rl_daily_review` pinged 9 Dec 17:37 IST (a fail ping, 42/43: ACE,
  B-253), which closes your setup step; `SA-042-W1` keeps its 7 days.
- **SERP-1** ([receipt](evidence/SERP-1.md)): a rerun with names for 29 stocks (812 searches) is
  yours to say; SERP-2 waits for your word.
- **Six watches passed 11 Dec:** `LOG-2-W2`, `W3`, `SA-035-W2`, `W3`, `PR-007-W1`, `EXPIRY-1-W1` (results
  in their receipts). SA-035 and EXPIRY-1 are verified. B-257 seen again (a case's warning sign already
  true when bought).
- **FIX-020 done** ([review](evidence/FIX-020-review.md)), merged as `c8af88f8`, **not pushed**: seven wrong
  stock codes are now NSE's, MAZDA is MAZDOCK (inference), AAVAS counts as a lender. 31 stocks are
  compared with other companies, and three cement makers have peers again; no stock joins the daily run.
  **After the deploy:** its line in `config/decision_changes.yaml` (the review's last paragraph) and
  `FIX-020-W1`, from Sun 13 Dec.
- **OPS-007 done** ([receipt](evidence/OPS-007.md)), not pushed: a test run clears killed runs' temp
  folders. On the box, the cache sweep also covers `/tmp`.
- **FIX-022 done** ([review](evidence/FIX-022-review.md)), merged as `618a3420`, **not pushed**: the tax
  estimate prices each purchase at its own cost, oldest first. No tax is owed in production either way.
  B-264 filed (the weekly report's buy-backs are read by date). `FIX-022-W1` from Sun 13 Dec.
- **SA-033 done** ([receipt](evidence/SA-033-implementation.md)), **not pushed**: every package is now
  locked at the version production runs (`requirements.lock`), so a rebuild can no longer upgrade
  anything by itself. This box's environment was brought to the same versions. After the deploy:
  `SA-033-W1` (the build log and the container's packages match the lock). B-265 filed.
- **SA-040 done** ([receipt](evidence/SA-040-implementation.md)), not pushed: the app now counts each
  day whether its 11 outside sources worked, and notes each new kind of warning. SA-034 now
  alerts on both. `SA-040-W1` from Tue 15 Dec. B-266 to B-269 filed. `UI-1` and `CTX-1` (your inbox) are
  filed, after the planned work.
- **SA-034 done** ([receipt](evidence/SA-034-implementation.md)), not pushed: new alerts for what
  used to fail silently (a missed job, unread or stale IPO bids, a failing source, the Tavily plan at
  80%, an unreadable balance, a new kind of warning), at 06:30 and, for some, minutes after the job.
  Opus checked both steps; its findings are fixed. B-270 to B-273 filed. `SA-034-W1` from Sun 13 Dec.
- **`FIX-064-W1`:** (a) passed 11 Dec; no IPO was closed, so read (b) from Sat 12 Dec 08:05 IST.
- **Box restart** 11 Dec 14:03 IST, no OOM kill; the owner marked it as seen.
- **SA-041 in progress** ([receipt](evidence/SA-041-implementation.md), phase 2): one page that says
  whether production is healthy. The code is written and **uncommitted on `story/SA-041`**; its tests,
  documents and suite are not done. Waiting commits are pushed only once the checkout is clean.
- **Next:** SA-041's tests, from phase 2's "Next step"; `FIX-064-W1` (b), `FIX-063-W1` and
  `FIX-061-W1` from Sat 12 Dec.
  After the 14 Dec review: PR-020, PR-019, PR-044, `PR-032-B1` once `PR-043-W2` is read.
- **Watches:** `FIX-061-W1` (Portfolio p50 under 2 s) from 12 Dec. `FIX-032-W1` (your probe) to
  31 Dec.
- **Deployed 3 Dec:** FIX-047, SHADOW-1 (nothing bought; `W1` 7 Dec, `R1` 4 Apr 2027; B-151).
  **Live:** YARD-1 (`W1` 7 Dec; B-150), FLOOR-1 (`W1` 8 Dec; B-145 to B-147). FLOOR-2 in shadow
  (B-149 before its 1 Jan read). Switching SHADOW-1 or FLOOR-2 on needs your word.
- **[CLEAN-003](evidence/CLEAN-003.md):** the price forecast and learner cannot be switched off
  yet; [PR-048](stories/PR-048.md) waits for your choices. Steps B to E not before 23 Dec.
- **Git:** `origin/main` = `0555ea6`, pushed 06:11 IST 11 Dec, records only on top of `8bf4d1b`; CI
  green. FIX-020, FIX-022, OPS-007, SA-033, SA-040, SA-034 and the records wait on `main`, push pending (next
  window Sat 12 Dec 00:10).

## Waits for you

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
