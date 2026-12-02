# Current handoff - 2026-12-02 (MOD-10 done; anonymous reads of the book, B-178; FIX-047 push by 5 Dec; email dead since 26 Nov; IPO gate 31 Dec; next MOD-11)

## Now

- **Next: [MOD-11](stories/MOD-11.md)** (the M11 Measurement deep dive), then MOD-12 and
  [ATLAS-6](stories/ATLAS-6.md). **MOD-10 done, not pushed** ([receipt](evidence/MOD-10.md); an Opus
  check): [M10](../../modules/M10-interface.md), B-178 to B-187, no product code changed (one flaky test fixed: a 1-in-4 failure that would have held the runner's push). **Production demands a
  sign-in, yet 30 of 91 handlers answer anyone, and two name the book**: the owner's 21-stock
  watchlist and the managed list's `held` origin with dates (**B-178**; SA-032 is the stretch
  card). Also: the service worker serves `/auth/me` and `/auth/invites` stale (B-179); no throttle
  or log for wrong passwords, and the first signup on an empty `users.db` is the owner (B-180); a
  failed chat turn shows canned text as the answer (B-181). No signed-in use since 27 Nov.
  MOD-9 done too: email dead since 26 Nov (B-156, at the Gmail login); "delivered" means queued (B-173);
  nobody is told a channel is dead (B-172). ATLAS-5 done: the Atlas writes M1 to M8.
  MOD-5 to MOD-10: B-152 to B-187; **B-164, B-167, B-172** (no alert when a feed or channel dies).
  No NSE label has sold a holding yet.
- **PR-037's catch-up ran 2 Dec** ([receipt](evidence/PR-037-implementation.md)): 24 dives, 9 added, **the
  shelf 39 to 45, full**; 27 of the 45 are held, about 18 wait to be bought (from 3 Dec); 3 re-dives
  skipped as held (B-162); paper stage graded before the close ([FIX-048](stories/FIX-048.md)). `PR-037-W2`: shelf side passes.
- **FIX-047 done, not deployed** ([receipt](evidence/FIX-047.md); Opus checked): the weekly discovery
  job's record took `int()` of two lists. **Push it in a window on 3, 4 or 5 Dec** (the runner's 3 Dec
  00:10 push), or **Sat 5 Dec's run is recorded `failed` with a false "job crashed" alert**. Watch
  `FIX-047-W1` from 5 Dec 16:00 (no row yet is not a fail).
- **SHADOW-1 done** ([review](evidence/SHADOW-1-review.md); `df86e92`, **not deployed**): two
  shadow shelves beside each run's additions; nothing bought. `SHADOW-1-W1` from Mon 7 Dec (if
  deployed by 4 Dec); `SHADOW-1-R1` from 4 Apr 2027; switching needs your word. B-151.
- **YARD-1 done** ([review](evidence/YARD-1-review.md); `de77014`, live): ideas and holdings against
  companies their size. Watch `YARD-1-W1` from Mon 7 Dec. B-150.
- **FLOOR-2 done** ([review](evidence/FLOOR-2-review.md); `0c83f15`, live), shadow only: nothing
  traded. **B-149** before its 1 Jan 2027 read; `FLOOR-2-S1` from 1 Jan; switching on needs your word.
- **FLOOR-1 done** ([review](evidence/FLOOR-1-review.md); `c4e00ac`, **live**): cash above
  the ₹10,000 floor held in NIFTYBEES. The 16:30 review parks about ₹18.8 L (30 Nov's
  figures). Watch `FLOOR-1-W1` from Tue 8 Dec; B-145 to B-147.
- **[CLEAN-003](evidence/CLEAN-003.md):** the price forecast and learner cannot be switched off
  yet; [PR-048](stories/PR-048.md) waits for your choices. Steps B to E not before 23 Dec.
- **SA-036** (A, C, D done and deployed): `W3` passed 1 Dec; `W1` from 2 Dec; `W2` after a week
  of 16:30 runs. B-80, B-82. Step B: 1 Dec's 09:00 forecast built 42 of 42 (`ok`, 09:59).
- **Watches not yet read:** `LOG-2-W1`, `W2`, `W3`'s last line, `SA-035-W1`; `PR-014-D1` needs its
  own phase, before PR-019 (deadline 15 Dec).
- **Order:** MOD-11 and MOD-12, each [deep dive](../../modules/README.md) before the writing that
  draws on it (ATLAS-6; then ATLAS-7 and ATLAS-8); ATLAS-9 at your word; then FIX-037, FIX-039 to FIX-045 and the queue to PR-010
  (PR-019 once `PR-014-D1` is read, and SA-036 step B, come first); PR-044 and `PR-032-B1` after
  `PR-043-W2` (4 Dec; B-62 deploys first).
- **Production reads:** read-only at your standing word; spending or writing needs yours. **Box:** full
  suite only via `guarded_suite.py`; thread tests under 100; after a redeploy read `~/devbox/boot.log`.
- **Git:** live since 2 Dec: `040f217` (Railway `b8643fd5`, `/health` 200 at 11:45), CI green (run
  46762605977). Unpushed on `main`: SHADOW-1's merge `df86e92`, the backfills, MOD-5 to MOD-10, PR-037's
  run, FIX-047 and ATLAS-5 (the runner pushes in the window).

## Waits for you

- **The anonymous reads (B-178), your scope:** anyone can read your 21-stock watchlist
  (`GET /ui/watchlist`, no sign-in) and the managed list with 33 `held` origins and their dates
  (`GET /ui/tickers/managed`). The fix is small and is [SA-032](stories/SA-032.md)'s, a stretch
  card only you promote. Say **"promote SA-032"**, or **"fix the anonymous reads first"** (a narrow
  FIX: no user means an empty watchlist; the managed list without `origin` and dates for a member);
  silence leaves it open. (The `/analytics` feed's public answer is the one you deferred on 28 Nov.)
- **Email (B-156):** every email since 26 Nov 11:52 UTC is dead (37 rows, 7 a weekday, both accounts;
  the digests came by push only). MOD-9 read the channel: the drop is at the Gmail
  login. Check the Google account's security alerts, try a new app password (a silent close
  is not the bad-password sign) or set `RESEND_API_KEY` (account B needs a verified sender).
- **Before 31 Dec, 2027's NSE holidays (B-103):** production's 2027 list has only the six fixed
  dates; if the 31 Dec fetch fails, closed days like Holi would count as trading days (inferred).
  When NSE publishes 2027, say "do the 2027 holidays". On 1 Jan, if still six, it becomes a card.
- **The IPO verdict gate (31 Dec)** is yours: 14 gradable claims (strong 4 of 4, weak 5 of 10 right);
  a third of the issues are missing and the sample has not grown since 3 Nov (B-168). Judge it, extend it with a dated reason, or fix B-168
  first; it alerts weekly after its deadline.
- **Optional, LOG-2's disposable list** ([DELETIONS.md](../../modules/DELETIONS.md), B-99): chat
  turns past 7 days, working memory, refused model proposals, push subscriptions and caches. Say
  if any should change; price files past 550 sessions stay deleted unless you want them.
- **The Atlas:** open [atlas.html](../../architecture-map/atlas.html): M1 to M8 are written; the cards go on unless you redirect. ATLAS-9 waits for "retire the
  3D map".
- **[FIX-037](stories/FIX-037.md)** (a failed NSE close kept for the day) stays after the
  Atlas; say "FIX-037 first" to move it up.
- **Deferred by you, 28 Nov** (not asked again until you raise them): PR-048's five choices;
  removing the `/analytics` feed with the RL Monitor (it answers without sign-in, SA-032).
- **PR-018, before its first look** (6 Dec at the earliest): its rule counts dives, not stocks,
  and looks never stop. Keep it, count one dive per stock a look, or also cap the looks (B-54,
  B-55); silence keeps it.
- **On a phone:** guide 11-M (`PR-040-W1`), 11-N, 11-O, 11-H to 11-J (`PR-001-E1`).
- **Your re-run of FIX-032's probe** (`FIX-032-W1`); [the map](../../architecture-map/index.html)'s
  walk-through (guide 11-P).
- **PR-007:** read the reasons (guide 11-Q) and keep three examples; its 64 earlier trades were worded 2 Dec.
- **Lenses** go on only at your word after the bench (B-61). **Optional:** remove the weekly
  off-site-copy watchdog line.
- **Serper's credits may lapse about 13 Dec** (inferred; B-88): check the expiry on serper.dev and
  buy before it (29,054 left on 29 Nov, about 146 a day).
- **SA-035 A is deployed:** set a monthly credit limit on the production OpenRouter key (decision
  D3, openrouter.ai/settings/keys), or the 06:25 read cannot warn (guide 12-O).

## Watched, and from when

Each open watch's command and pass rule are in STATE `pending_production_checks`; its `since`
date and deadline are in `config/milestones.yaml`. **14 reads were ready** on 29 Nov; the first
deadline is **4 Dec** (`CLEAN-004-W1`, `FIX-017-W1`, `PR-042-W0`), and a watch past it
asks you to extend or close. `PR-014-D1`, `R1`, `R2` keep their dates; their baseline note says
capital changes on the deposit day.

## 18 Nov, morning (autopilot): PR-038's rule predeclared; its read waits for your word

- **Autopilot `1118-0848-p5`**, code-server, from about 08:48 IST; no code changed.
- **The receipt** fixes the rule before any data (above the band to 10% against inside it, mean
  30-session return against the Nifty, 15 a side) and holds the read, dry-run on a fixture.

## 19 Nov, morning (autopilot): the PR-038 read, not yet decidable

- **Autopilot `1119-0745-p2`**, from about 07:45 IST, read-only, at your word. Against the NIFTY
  50 at 10 sessions: inside the band −7.9% (n 19), above it to 10% −12.1% (n 14 of 15); likely an
  early fail. A 10% limit adds 5 of 43 BUY dives (about ₹16 L).
- **For `PR-014-R1`:** these Sep-Nov ideas trailed the Nifty wherever the price stood
  (inside the band, 30 sessions: −13.0%) while it rose 12.7% from 9 Oct.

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
  - **Deleting lines from `milestones.yaml`** needs the owner's approval each time.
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
