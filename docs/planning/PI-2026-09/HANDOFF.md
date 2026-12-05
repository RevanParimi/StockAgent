# Current handoff - 2026-12-05 (FIX-045 built, review next; sign in on account a by 7 Dec)

## Now

- **Next: [FIX-045](evidence/FIX-045-implementation.md)'s fresh review** (below), then the
  order below. **[FIX-043](evidence/FIX-043-review.md) accepted** (`f414cdd`): a dimension the model marks "no data" leaves the composite and counts
  missing at the gate (`FIX-043-W1` 14 Dec; step 1 at your word). **[TOKEN-2](evidence/TOKEN-2.md) done:** a phase hands over past 200,000 tokens and is metered
  (`TOKEN-2-W1` 7 Dec). **FIX-050 accepted** (`adae3d7`): the
  repo rate reads "unavailable" until it deploys.
- **Deployed 5 Dec 00:36** (`45927ab`: ATLAS-6 to 8, FIX-037, FIX-039 to FIX-041, TOKEN-1; `/health`
  200). **CI red** (run 47404832535), not reproduced here ([FIX-051](evidence/FIX-051.md)): the job
  now names each failure.
- **PR-037's catch-up (2 Dec):** the shelf is full at 45, about 18 wait to be bought
  ([receipt](evidence/PR-037-implementation.md); [FIX-048](stories/FIX-048.md), B-162).
- **Deployed 3 Dec:** FIX-047 (`W1` from Sat 5 Dec 16:00; no row yet is not a fail), SHADOW-1
  (nothing bought; `W1` 7 Dec, `R1` 4 Apr 2027; B-151). **Live:** YARD-1 (`W1` 7 Dec; B-150),
  FLOOR-1 (cash above ₹10,000 in NIFTYBEES; `W1` 8 Dec; B-145 to B-147). FLOOR-2 in shadow (B-149
  before its 1 Jan read; `S1` 1 Jan). Switching SHADOW-1 or FLOOR-2 on needs your word.
- **[CLEAN-003](evidence/CLEAN-003.md):** the price forecast and learner cannot be switched off
  yet; [PR-048](stories/PR-048.md) waits for your choices. Steps B to E not before 23 Dec.
- **SA-036** (A, C, D deployed): `W3` passed 1 Dec; `W1` from 2 Dec; `W2` after a week of 16:30
  runs. B-80, B-82.
- **Watches not yet read:** `LOG-2-W1`, `W2`, `W3`'s last line. `SA-035-W1` passes so far, not
  closed. `PR-014-D1` needs its own phase, before PR-019 (deadline 15 Dec).
- **Order (your 5 Dec word, in STATE's rows):** before the 14 Dec review
  FIX-042 (at its replay word), FIX-045, FIX-044, FIX-049, FIX-048; SA-036, SA-042 (ask
  before signing up for its alert channel); after the review PR-020, PR-019, then PR-044 and
  `PR-032-B1` once `PR-043-W2` is read; then STATE order. ATLAS-9 at your word.
- **Git:** `main` is `origin/main` plus FIX-051, FIX-050, TOKEN-2, FIX-043, FIX-045's records:
  push pending (00:10 Sun 6 Dec), then `check_github_ci.py` (`FIX-051-W1`) and the deploy.
  FIX-042's and FIX-045's code wait on `story/` branches.

## Waits for you

- **Sign in again on account a before 7 Dec** (box terminal: `claude auth login`): Claude Code
  warned on 5 Dec that the sign-in ends 7 to 10 Dec; its autopilot then stops.
- **FIX-042's replay** (300 model calls, about $0.70, about 45 min, a weekday 10:00-16:00 or
  19:00-23:30 IST): say **"run the FIX-042 replay"**. It counts the scores crossing the 0.55 floor
  and the BUY verdicts that change ([receipt](evidence/FIX-042-implementation.md)). Silence leaves
  FIX-042 waiting.
- **[TOKEN-1](evidence/TOKEN-1.md)** (done): open the status page once on your phone,
  `<code-server address>/proxy/8766/` (guide 12-W, `TOKEN-1-E1`).
- **ATLAS-7's search bar (your target):** **"accept ATLAS-7 at 30"** (recommended) or **"keep 34"**
  (needs search by meaning, a model: a new card). Silence leaves it blocked.
- **Optional, silence keeps today:** FIX-037, refusing a trade on Yahoo's close alone
  (`close_source`; recommended no). **"raise standing faults"** (B-194: a fault still happening is
  named again each week) and **"fix the audit headline"** (B-188: the advisor's record apart from
  the switch pairs) each become a small card.
- **The anonymous reads (B-178), your scope:** anyone can read your 21-stock watchlist
  (`GET /ui/watchlist`) and the managed list with 33 `held` origins and their dates
  (`GET /ui/tickers/managed`). Say **"promote SA-032"** ([card](stories/SA-032.md), stretch) or
  **"fix the anonymous reads first"** (a narrow FIX: no user, an empty watchlist; a member, no
  `origin` or dates); silence leaves it open.
- **Email (B-156):** every email since 26 Nov 11:52 UTC is dead (37 rows, both accounts; digests
  came by push only); the drop is at the Gmail login (MOD-9). Check the Google account's security
  alerts, try a new app password (a silent close is not the bad-password sign), or set
  `RESEND_API_KEY` (account B needs a verified sender).
- **Before 31 Dec, 2027's NSE holidays (B-103):** production's list has only the six fixed dates; if
  the 31 Dec fetch fails, closed days like Holi count as trading days (inferred). When NSE publishes
  them, say "do the 2027 holidays"; still six on 1 Jan becomes a card.
- **The IPO verdict gate (31 Dec):** 14 gradable claims (strong 4 of 4, weak 5 of 10 right); a third
  of the issues are missing, none new since 3 Nov (B-168). Judge it, extend it with a dated reason,
  or fix B-168 first; past the deadline it alerts weekly from 7 Jan (B-200).
- **Serper's credits may lapse about 13 Dec** (inferred; B-88; 29,054 left on 29 Nov, about 146 a
  day): check serper.dev and buy before it.
- **The OpenRouter key limit (B-197):** set a monthly credit limit on the production key (D3,
  openrouter.ai/settings/keys); both reads, 1 and 2 Dec, found none, so the low-balance warning
  cannot fire (guide 12-O).
- **PR-018, before its first look** (6 Dec at the earliest): it counts dives, not stocks, and looks
  never stop. Keep it, count one dive per stock a look, or also cap the looks (B-54, B-55); silence
  keeps it.
- **On a phone:** guide 11-M (`PR-040-W1`), 11-N, 11-O, 11-H to 11-J (`PR-001-E1`); PR-007's
  reasons (11-Q: keep three examples; 64 earlier trades worded 2 Dec); the map's walk-through (11-P). Your re-run of FIX-032's
  probe (`FIX-032-W1`). ATLAS-9 waits for "retire the 3D map".
- **Deferred by you, 28 Nov:** PR-048's five choices; removing the `/analytics` feed (SA-032).
- **Also optional:** lenses after the bench, at your word (B-61); removing the weekly
  off-site-copy watchdog line; anything to keep on LOG-2's
  [disposable list](../../modules/DELETIONS.md) (B-99).

## Watched, and from when

Commands and pass rules: STATE `pending_production_checks`; dates: `config/milestones.yaml`; the
phase brief lists the due ones. Past their deadline
since 4 Dec: `CLEAN-004-W1`, `FIX-017-W1`, `PR-042-W0` (extend or close).
`PR-014-D1`, `R1`, `R2` keep their dates (capital changes on the deposit day: their baseline note).

## 5 Dec, evening (autopilot): FIX-045 built, its review next

- **Autopilots `1205-1756-p1`, `1205-1810-p2`** ([receipt](evidence/FIX-045-implementation.md)): the
  analyst's digest has the newest guidance (25 of 25, was 2) and observation (37 of 37, was 3);
  the thesis drops in 3 of 22; the dossier follows the 18,000 cut.

## 3 Dec, late night (autopilot): FIX-042 built, its replay waits

- **Autopilot `1203-2201-p5`** ([receipt](evidence/FIX-042-implementation.md)): each path's
  aggregator prompt names its own stocks and dimensions; the automobile wording stays on the
  automobile path; the unused weighted-score repeat is gone. 20 of the 32 story tests fail on
  the old code. The card's step 1 replay is built, not run (your word). TOKEN-1's card and
  STATE row added.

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
