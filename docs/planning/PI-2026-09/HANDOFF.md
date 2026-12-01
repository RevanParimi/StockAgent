# Current handoff - 2026-12-01 (ATLAS-4 done; next ATTR-1, at the owner's word)

## Now

- **Next: [ATTR-1](stories/ATTR-1.md)** (Opus: where the Sep-Nov gap to the Nifty came from), then [FLOOR-1](stories/FLOOR-1.md) (idle cash in a NIFTY 50 ETF) and [FLOOR-2](stories/FLOOR-2.md) (shadow); then the three queued runs; then [MOD-5](stories/MOD-5.md). Why: [the decision-path audit](../../audit/2026-12-01-decision-path-audit.md).
- **ATLAS-4 done** ([receipt](evidence/ATLAS-4.md); light): M1 to M4's chapters written in the
  Atlas. Opus checks: accept after fixes, fixed; every rewritten answer re-checked. B-141 to
  B-143; **B-142**: a paper forecast's hints reach the live review's prompt.
- **FIX-038 done** ([review](evidence/FIX-038-review.md); merged as `998f50c`, **not
  deployed**: push pending). Stops become 3 × ATR within 12–18%, the trailing stop can fire
  (its peak restarts after a bonus or split), cases get their price. Replay: **no first-run
  sale or trim**. Low: B-121, B-122. Watch `FIX-038-W1` after the deploy. Market-cap stops:
  [FIX-041](stories/FIX-041.md).
- **LOG-2 done** ([C2 review](evidence/LOG-2-C2-review.md); `eb659b3`, **not deployed**: push
  pending). Production keeps step B's records and C1's trims since 30 Nov; it writes over C2's
  files until the push. Watches `LOG-2-W1` to `W4` (`W4` after C2's deploy). B-96 to B-100.
- **LOG-1 done** ([receipt](evidence/LOG-1.md)), deployed (console kept on the volume);
  `LOG-1-W1` passed 1 Dec. B-91 to B-95.
- **Deployed:** `e354050` (30 Nov 10:12 IST: SA-035, the 29 Nov cards, LOG-1; Railway
  `78fee709` SUCCESS, `/health` 200, CI green, run 46354937059). `SA-035-W1` to `W3` run from
  their dates; B-84 to B-90.
- **Box, 30 Nov 07:03 IST:** a thread test filled the 1,000-task cap (fixed in LOG-1); a task
  guard ends a runaway command at 700. `incidents/20261130-0703-root-cause.md` reads "open".
- **Sunday report, 29 Nov:** 0 failed, none overdue.
- **28 Nov reads:** `PR-032-C1` passed (PR-032 waits for its bench, `lenses.enabled` off);
  `PR-038-R1` an early fail, the band stays.
- **[CLEAN-003](evidence/CLEAN-003.md):** the price forecast and learner cannot be switched off
  yet; [PR-048](stories/PR-048.md) waits for your choices. Steps B to E not before 23 Dec.
- **SA-036** (A, C, D done and deployed): `W3` passed 1 Dec; `W1` from 2 Dec; `W2` after a week
  of 16:30 runs. B-80, B-82. Step B: 1 Dec's 09:00 forecast built 42 of 42 (`ok`, 09:59).
- **Watches not yet read:** `LOG-2-W1`, `W2`, `W3`'s last line and `SA-035-W1` are ready after
  06:30 on 1 Dec (read-only, your standing word). `PR-014-D1` is ready too, but its probe is not
  on this box: its own phase, before PR-019 (deadline 15 Dec).
- **Order:** MOD-5 to ATLAS-8, each [deep dive](../../modules/README.md) before
  the writing that draws on it; ATLAS-9 at your word; then FIX-037, FIX-039 to FIX-045 and the
  queue to PR-010. PR-019 (once `PR-014-D1` is read) and SA-036 step B come before PR-010;
  PR-044 after `PR-043-W2` (4 Dec). Left of your 28 Nov order: `PR-032-B1`, after `PR-043-W2`
  and the deploy with B-62.
- **Production reads:** your standing word of 28 Nov (read-only, in their card's times);
  spending, writing or switching still needs your word.
- **Box:** full suite only via `scripts/ci/guarded_suite.py`; a thread test stays under 100
  threads and processes; after a redeploy check `~/devbox/boot.log`.
- **Git:** CI green on `a1fab4c` (run 46397978645; Railway `e394416a` SUCCESS, `/health` 200).
  Unpushed on `main`: from `22095a8` (LOG-2 C2's records) through the merges `eb659b3` (LOG-2)
  and `998f50c` (FIX-038) to FIX-038's acceptance records, MOD-3, MOD-4 and ATLAS-4: push pending, next window **2 Dec
  00:10 IST** (none on 1 Dec, the 1st), after the full suite on that commit. The next session runs `check_github_ci.py` after a push.

## Waits for you

- **Before 31 Dec, 2027's NSE holidays (B-103):** production's 2027 list has only the six fixed
  national dates. If the 31 Dec fetch from NSE fails, closed days like Holi would count as trading
  days (inferred). The fix goes in the code's built-in list; when NSE publishes 2027, say "do the
  2027 holidays". On 1 Jan, if the six are still all, it becomes a card.
- **Optional, LOG-2's disposable list** ([DELETIONS.md](../../modules/DELETIONS.md)): step B
  keeps chat turns past 7 days and a dead message's text (account deletion erases both); C1
  lets working memory and model proposals a cap refuses go, and keeps every trim; C2 lets push
  subscriptions, bookkeeping and caches be written over (B-99). Say if any should change. Price files past 550 sessions stay deleted unless you want them (4 MB a month).
- **The Atlas:** open [atlas.html](../../architecture-map/atlas.html): M1 to M4 are written (two
  chapter screenshots are in your app); the cards go on unless you redirect. ATLAS-9 waits for "retire the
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
- **PR-007:** after its first review, read the reasons (guide 11-Q) and keep three examples; for
  earlier trades say "run the PR-007 backfill" (dry run, then `--apply`).
- **Runs at your word:** "run the PR-037 catch-up" (weekday 09:30–14:00 IST;
  [receipt](evidence/PR-037-implementation.md)) and "run the PR-005 backfill".
- **Lenses** go on only at your word after the bench (B-61). **Optional:** remove the weekly
  off-site-copy watchdog line.
- **Serper's credits may lapse about 13 Dec** (inferred from a repository note; B-88): check the
  expiry on the serper.dev dashboard and buy before it (29,054 left on 29 Nov, about 146 a day).
- **SA-035 A is deployed:** set a monthly credit limit on the production OpenRouter key (decision
  D3, openrouter.ai/settings/keys), or the 06:25 read cannot warn (guide 12-O).

## Watched, and from when

Each open watch's command and pass rule are in STATE `pending_production_checks`; its `since`
date and deadline are in `config/milestones.yaml`. **14 reads were ready** on the 29 Nov report;
the first deadline is **4 Dec** (`CLEAN-004-W1`, `FIX-017-W1`, `PR-042-W0`), and a watch past it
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
