# Current handoff - 2026-12-03 (FIX-042 built, its replay waits for your word; TOKEN-1 next; FIX-050 from 10:30 IST 4 Dec; ATLAS-7 waits for your word; email dead since 26 Nov; anonymous reads B-178; IPO gate 31 Dec)

## Now

- **Next: [TOKEN-1](stories/TOKEN-1.md)** (your card of 3 Dec, light). **[FIX-042](stories/FIX-042.md)
  is built** on `story/FIX-042` (`1024edf`); its replay waits for your word (below).
  **From 10:30 IST Fri 4 Dec, [FIX-050](stories/FIX-050.md) goes first** (RBI's 4 Dec decision;
  until it deploys the rate reads "unavailable"). FIX-040 and FIX-041 are done (`5dc6eeb`,
  `c7509c1`; not deployed; `W1`s 7 Dec). [ATLAS-7](stories/ATLAS-7.md) is **blocked on your search bar**.
- **MOD-12 deployed 3 Dec** (`125b673`, CI green run 47000559473): B-194 to B-199.
- **Deep dives (B-152 to B-193):** B-178 and B-156 (below); no alert when a feed or channel dies
  (B-164, B-167, B-172); B-188; 1 matured dive in 4 ungraded ([FIX-049](stories/FIX-049.md)).
- **PR-037's catch-up ran 2 Dec** ([receipt](evidence/PR-037-implementation.md)): the shelf is full
  at 45, about 18 wait to be bought; [FIX-048](stories/FIX-048.md), B-162.
- **Deployed 3 Dec:** [FIX-047](evidence/FIX-047.md) (`W1` from Sat 5 Dec 16:00; no row yet is
  not a fail), [SHADOW-1](evidence/SHADOW-1-review.md) (nothing bought; `W1` 7 Dec, `R1` 4 Apr
  2027; B-151). **Live:** YARD-1 (`W1` 7 Dec; B-150), FLOOR-1 (cash above ₹10,000 in NIFTYBEES;
  `W1` 8 Dec; B-145 to B-147). **FLOOR-2** in shadow (B-149 before its 1 Jan read; `S1` 1 Jan).
  Switching SHADOW-1 or FLOOR-2 on needs your word.
- **[CLEAN-003](evidence/CLEAN-003.md):** the price forecast and learner cannot be switched off
  yet; [PR-048](stories/PR-048.md) waits for your choices. Steps B to E not before 23 Dec.
- **SA-036** (A, C, D deployed): `W3` passed 1 Dec; `W1` from 2 Dec; `W2` after a week of 16:30
  runs. B-80, B-82.
- **Watches not yet read:** `LOG-2-W1`, `W2`, `W3`'s last line. `SA-035-W1` passes so far, not
  closed. `PR-014-D1` needs its own phase, before PR-019 (deadline 15 Dec).
- **Order:** TOKEN-1, FIX-050 (4 Dec), FIX-043 to FIX-045, FIX-048, FIX-049 (FIX-042 once its
  replay has run) and the queue to PR-010 (PR-019 once
  `PR-014-D1` is read, and SA-036 step B, come first); ATLAS-9 at your word (it waits for ATLAS-7
  too); PR-044 and `PR-032-B1` after `PR-043-W2` (4 Dec; B-62 deploys first).
- **Box:** suites only via `guarded_suite.py`; thread tests under 100; after a redeploy read
  `boot.log`.
- **Git:** unpushed on `main`: ATLAS-6 to ATLAS-8, FIX-037 (`6822e26`), FIX-039 (`45852b9`),
  FIX-040 (`5dc6eeb`), FIX-041 (`c7509c1`), records (the runner pushes at 4 Dec 00:10; then
  check CI and the deploy). FIX-042's code stays on `story/FIX-042` until its review.

## Waits for you

- **FIX-042's replay (300 model calls, about $0.70):** say **"run the FIX-042 replay"**. It
  sends the old aggregator prompt, the same again (the model's noise) and each path's own
  prompt on 20 stored reports a path, and counts how many scores cross the 0.55 floor and how
  many verdicts leave or join BUY ([receipt](evidence/FIX-042-implementation.md)). A weekday
  10:00-16:00 or 19:00-23:30 IST, about 45 minutes. Silence leaves FIX-042 waiting.
- **FIX-037, optional:** refusing a trade on Yahoo's close alone (`close_source`) is a rule only
  you can ask for (recommended no). Silence keeps today's trading.
- **ATLAS-7's search bar (your target):** say **"accept ATLAS-7 at 30"** (recommended) or **"keep
  34"** (needs search by meaning, which takes a model: a new card). Silence leaves it blocked.
- **Standing faults (B-194), optional:** say **"raise standing faults"** and it becomes a small
  card (a fault still happening is named again each week). Silence leaves it in the backlog.
- **The audit headline (B-188), optional:** say **"fix the audit headline"** and it becomes a
  small card (the advisor's record apart from the switch pairs). Silence leaves it in the backlog.
- **The anonymous reads (B-178), your scope:** anyone can read your 21-stock watchlist
  (`GET /ui/watchlist`, no sign-in) and the managed list with 33 `held` origins and their dates
  (`GET /ui/tickers/managed`). The fix is small and is [SA-032](stories/SA-032.md)'s, a stretch
  card only you promote. Say **"promote SA-032"**, or **"fix the anonymous reads first"** (a narrow
  FIX: no user means an empty watchlist; the managed list without `origin` and dates for a member);
  silence leaves it open. (The `/analytics` feed's public answer is the one you deferred on 28 Nov.)
- **Email (B-156):** every email since 26 Nov 11:52 UTC is dead (37 rows, both accounts; the
  digests came by push only). MOD-9 read the channel: the drop is at the Gmail
  login. Check the Google account's security alerts, try a new app password (a silent close
  is not the bad-password sign) or set `RESEND_API_KEY` (account B needs a verified sender).
- **Before 31 Dec, 2027's NSE holidays (B-103):** production's 2027 list has only the six fixed
  dates; if the 31 Dec fetch fails, closed days like Holi would count as trading days (inferred).
  When NSE publishes 2027, say "do the 2027 holidays". On 1 Jan, if still six, it becomes a card.
- **The IPO verdict gate (31 Dec)** is yours: 14 gradable claims (strong 4 of 4, weak 5 of 10 right);
  a third of the issues are missing and the sample has not grown since 3 Nov (B-168). Judge it, extend it with a dated reason, or fix B-168
  first; after its deadline it alerts weekly, the first on 7 Jan (B-200).
- **Optional, LOG-2's disposable list** ([DELETIONS.md](../../modules/DELETIONS.md), B-99): say if
  anything on it should be kept.
- **The Atlas:** [atlas.html](../../architecture-map/atlas.html) has all 12 modules, **Ask**,
  **Stories** and the tree's overlays. ATLAS-9 waits for "retire the 3D map".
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
- **The OpenRouter key limit (B-197):** set a monthly credit limit on the production key
  (decision D3, openrouter.ai/settings/keys). Both reads, 1 and 2 Dec, found none, so the low-balance
  warning cannot fire (guide 12-O).

## Watched, and from when

Each open watch's command and pass rule are in STATE `pending_production_checks`; its `since`
date and deadline are in `config/milestones.yaml`. **14 reads were ready** on 29 Nov; the first
deadline is **4 Dec** (`CLEAN-004-W1`, `FIX-017-W1`, `PR-042-W0`), and a watch past it
asks you to extend or close. `PR-014-D1`, `R1`, `R2` keep their dates; their baseline note says
capital changes on the deposit day.

## 3 Dec, late night (autopilot): FIX-042 built, its replay waits

- **Autopilot `1203-2201-p5`** ([receipt](evidence/FIX-042-implementation.md)): each path's
  aggregator prompt names its own stocks and dimensions; the automobile wording stays on the
  automobile path; the unused weighted-score repeat is gone. 20 of the 32 story tests fail on
  the old code. The card's step 1 replay is built, not run (your word). TOKEN-1's card and
  STATE row added.

## 3 Dec, night (autopilot): FIX-041 accepted

- **Autopilot `1203-2148-p4`** ([review](evidence/FIX-041-review.md)): no critical, high or
  medium finding; merged as `c7509c1`. Low F1: the bucket follows the day's price, so a fall
  widens the stop before it fires (2 of 5 large holdings); B-206 has the trigger and the fix.

## 3 Dec, morning (autopilot): ATLAS-7 built, its search bar not met

- **Autopilot `1203-0708-p2`** ([receipt](evidence/ATLAS-7.md)). Ask is in the page, with a packet
  for Claude Code. The right source is in the top three for **30 of 40** golden questions (card:
  34) and 19 of 30 the Opus check wrote. It read 34 before the check, which found design text
  telling production facts (cut), sources too broad and synonyms tuned to the questions.
- **A change to a technical-design section the writing cites needs the Atlas rebuilt** (a test
  fails until then).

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
