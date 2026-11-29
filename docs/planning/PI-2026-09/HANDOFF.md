# Current handoff - 2026-11-29 (SA-036 step C accepted and merged; step B after 1 Dec's forecast)

## Now

- **Deployed:** `6315c4e`, this phase's push at 05:58 IST Sun 29 Nov after the full suite on it
  (PASS on the rerun, 8,449 + 61 browser; the first run's one map browser check failed under
  load and passed alone, B-83): Railway `9246a6af` SUCCESS, `/health` 200 at 05:59; **CI green (run 46206560062, 06:07)**.
  It carries SA-036 step C (below). Before it `70d991f` (Railway `acaec13c`, CI green) with step
  D, and `37c72a0` (`7c201dcf`; FIX-035 verified). Live since 29 Nov: [FIX-034](evidence/FIX-034-review.md)
  (B-71, B-72), [PR-008](evidence/PR-008-review.md) ("Your stocks"; B-73 to B-76),
  [PR-034](evidence/PR-034.md) (B-77, B-78), [FIX-036](evidence/FIX-036-review.md) (B-79),
  [CLEAN-003 step A](evidence/CLEAN-003-A-review.md) and [SA-036 step A](evidence/SA-036-A-review.md).
- **PR-034:** every open watch is an entry under `watches:` in `config/milestones.yaml`.
  `watch_report` sends you **one report each Sunday 20:00 IST**, the first **tonight, 29 Nov**
  (`PR-034-W1`). A violation alerts at 06:30. **The week's first "continue" records the
  report (AGENTS.md step 1).** CI's guard fails a done story with no watch.
- **Read 28 Nov:** `PR-032-C1` passed (92% of general-path dives have a lens); B-62 closed;
  PR-032 blocked on its bench (`lenses.enabled` off); `PR-038-R1` an early fail, the band stays.
- **[CLEAN-003](evidence/CLEAN-003.md) steps 1 and 2 done** (documents only). The price forecast
  and the learner take about 44% of model calls and 59% of tokens in 30 days (partly by the
  clock). **They cannot be switched off yet:** ADD, TRIM, two exits, SWITCH, the sell rule's
  research, the regime label and the dossier still read them. Removed today, a plain sale could
  become a buy. [PR-048](stories/PR-048.md) fixes that and waits for your choices. Step A is
  done (below); the card stays open for steps B to E, none before 23 Dec.
- **[FIX-036](evidence/FIX-036-review.md)** (merged `92b50d6`): the screen reads insider
  buying again from NSE's `.in` archive host; `FIX-036-W1`, the first Saturday after the
  deploy; B-79. **[CLEAN-003 step A](evidence/CLEAN-003-A-review.md)** (merged `9d14c0a`):
  config.yaml says `rl.learning_mode: observe`; no watch.
- **[SA-036 step A](evidence/SA-036-A-review.md)** (accepted, `e5326e1`): every scheduled job
  records each run (`job_runs` in `telemetry.db`, `/scheduler/status`); the 16:30 review's
  bookkeeping can no longer stop the portfolio pipeline. Watch `SA-036-W1` from Wed 2 Dec.
- **[SA-036 step D](evidence/SA-036-D-review.md) accepted by its fresh review**, merged as
  `fdd0171`, deployed with `70d991f`: a 16:30 run whose portfolio pipeline left holdings unadvised (no
  close, or the advisor raised) or a user's autopilot or value point undone reads `partial` and
  names them; a review run by hand (the two routes, the self-heal) is recorded and merges into
  its session's record; a crashed run keeps the earlier detail. One low finding, **B-80** (a hand
  review of today's session before 16:30 on the day after a holiday can cause one false partial
  alert). Watch **`SA-036-W2`** from Tue 1 Dec.
- **[SA-036 step C](evidence/SA-036-C-review.md) accepted by its fresh review**, merged as
  `3f7303a`, deployed with `6315c4e`: a bad database no longer stops the 23:30 backup. It is
  left out and named; every other file is archived, drilled and (once a bucket exists) sent
  off-site; the job reads `partial`, the watchdog names it daily; rotation keeps the last
  archive that passed. Low finding **B-82** (a ledger left out one night is not checked for
  continuity the next); B-81 stays. Watch **`SA-036-W3`** from Tue 1 Dec (tonight's and Monday's
  23:30 runs). SA-036 stays open
  for step B.
- **Next `continue`:** from Mon 30 Nov, first record tonight's Sunday watch report
  (`PR-034-W1`, AGENTS.md step 1). SA-036 step B once 1 Dec's 09:00 forecast outcome is read
  (its `blocked_reason`); until then **SA-035** (credit exhaustion), the next ready card. PR-019
  once `PR-014-D1` is read (from 1 Dec), PR-044 after `PR-043-W2` (4 Dec). Left of your 28 Nov
  order: `PR-032-B1`, after `PR-043-W2` and the deploy with B-62.
- **Production reads:** your standing word of 28 Nov covers read-only checks in their card's
  times; spending, writing or switching still needs your word.
- **Box:** full suite only via `scripts/ci/guarded_suite.py`; after a redeploy check
  `~/devbox/boot.log` (the Chromium reinstall is unproven). A read outside the working folders
  can hold an autopilot phase on a prompt.
- **Git:** `origin/main` = `6315c4e` (this phase's push), CI as above; `main` is ahead by this
  push record only (push pending: the next window or the runner); `story/SA-036` fully merged.

## Waits for you

- **Deferred by the owner, 28 Nov 2026 ("let's decide later"):** do not ask again until the owner
  raises them; carry them in this list without a push or a "Needs you" line.
  - **[PR-048](stories/PR-048.md)'s five choices** (what replaces the price path; each has a
    recommendation). Not urgent: nothing is switched off before 23 Dec.
  - **The analytics feed** (`/analytics`): remove it with the RL Monitor? No screen reads it, and
    it answers without sign-in (SA-032). Until decided it stays.

- **PR-018, before its first look** (6 Dec at the earliest): its rule counts dives, not stocks,
  and looks never stop. Keep it, count one dive per stock a look, or also cap the looks
  (B-54, B-55); silence keeps it.
- **On a phone:** guide 11-M (`PR-040-W1`), 11-N, 11-O, 11-H to 11-J (`PR-001-E1`), and after
  the deploy 12-M (`PR-034-W1`).
- **Your re-run of FIX-032's probe** (`FIX-032-W1`).
- **[The map](../../architecture-map/index.html)'s walk-through** (guide 11-P), also on a laptop.
- **PR-007:** after its first review, read the reasons (guide 11-Q) and keep three examples; for
  earlier trades say "run the PR-007 backfill" (a dry run, then `--apply`).
- **PR-037's catch-up run**, a weekday 09:30–14:00 IST: say "run the PR-037 catch-up", or run
  the command in [its receipt](evidence/PR-037-implementation.md).
- **PR-005's backfill:** say "run the PR-005 backfill" (a dry run, then `--apply`).
- **Lenses** go on only at your word after the bench (B-61).
- **Optional:** remove the weekly off-site-copy watchdog line.

## Watched, and from when

Each open watch's command, pass rule and runner are in STATE `pending_production_checks`; its
entry, `since` date and deadline are in `config/milestones.yaml`. **About 20 reads past their
date are still unread**; the first report lists each as "ready to read since", and from 4 Dec
one past its deadline asks you to extend or close. `PR-014-D1`, `R1` and `R2` keep their dates;
their baseline note says capital changes on the deposit day.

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
  (MAP-001; MAP-005 adds the AGENTS.md rule). **And rebuild its page** after a change to the
  curated model, a setting's default or a scheduled job: `cd tools/architecture_map/viewer &&
  npm ci && npm run build`; a test fails otherwise (MAP-002).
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
  - **Every push to `main` redeploys, docs-only too.** The deploy of 7 Nov took about 27 minutes. Push only at the owner's
    word, about 2 h clear of the jobs in KT section 9; safest 00:10–06:20 IST. Read the IST clock first. On the 1st, never
    before the 09:00 monthly forecast. Push with `git -c credential.username=RevanParimi push origin main`.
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
  card's times, and commit once a phase's checks pass and push `main` without asking,
  only in the overnight window (00:10–06:20 IST, not on the 1st, not 03:00–04:00 on Mondays). Its
  unattended loop runs one `continue` phase per fresh session. On another device, fetch before
  writing STATE or HANDOFF: `main` may have moved overnight. Its own Railway SSH key,
  `railway-devbox`, is registered (the owner's word, 18 Nov), so `railway ssh` probes run from
  the StockAgent folder there, at the owner's word in the same conversation.
