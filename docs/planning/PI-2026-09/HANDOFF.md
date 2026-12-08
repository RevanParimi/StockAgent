# Current handoff - 2026-12-08 (FIX-056 accepted; FIX-055 and FIX-056 push pending)

## Now

- **FIX-056 accepted 8 Dec** ([review](evidence/FIX-056-review.md)): no session owns nothing:
  `/ui/watchlist` and bootstrap's `WATCHLIST` are empty, `/ui/tickers/managed` answers 401, and a
  member reads it without `origin`, `cadence` or `promoted_at`. Merged as `23079cd`, full suite
  PASS, **push pending** (window 00:10). No medium or higher finding; N1 (CODEBASE.md's route
  table) fixed in the merge; O1 to B-242 (the managed names still reach a visitor through the
  market figures, without origin or date: SA-032's). `FIX-056-W1` after the deploy (9-11 Dec).
  FIX-006 keeps only its sweep.
- **FIX-055 done 8 Dec** ([receipt](evidence/FIX-055.md); light at your word), **push pending**
  (window 00:10): a top-up needs the latest analysis's BUY by band and by model, else HOLD with the
  reason. Expect holds on 9 Dec (8 Dec's analyses likely gated; inferred). Nothing medium or higher
  left; B-239; `FIX-055-W1` from 23 Dec. CI for `dbd6ba2` green.
- **FIX-059 accepted 8 Dec** ([review](evidence/FIX-059-review.md)): revenue is read from
  Yahoo's "Operating Revenue" row, the figure "Total Revenue" held (six listings match exactly).
  Merged as `dbd6ba2`; Pushed at the owner's word 19:46 IST (cbc00ed..dbd6ba2, carrying FIX-042, FIX-057 and FIX-058 too); Railway 136a1e20 SUCCESS by 19:47, /health 200; CI run 48079398613 green. `FIX-059-W1` after the 16:30 review of 9 Dec. No medium or higher
  finding; B-238 (a partial return of "Total Revenue" would gate again).
- **Production triage, 8 Dec** (daily from now): `daily_review` 1/43 = FIX-059; the audit hit-rate
  37.8% = B-193; the error-backlog notice = B-194; one yfinance "possibly delisted" (GULFOILLUB):
  noise.
- **PR-012 stage 2:** R1 to R5 on `story/PR-012` (`89a1892`, full suite PASS, 8 Dec). 9 Dec:
  inputs collected in production (20 explain, 20 briefs, 20 event sets of 153 items; at most 20
  Serper searches, no model call), all 153 items labelled before any output (2 high negative,
  91 routine; [receipt](evidence/PR-012-implementation.md), phase 3). `atlas.db`'s time moved
  at the collector's exit (a checkpoint, no table changed; B-243).
- **Next:** PR-012's run in production over `railway ssh`, as `PR-032-B1` runs (this box has no
  OpenRouter key), after guarding `run`; then your blind scores; then HARNESS-2. After the
  14 Dec review (your 5 Dec order): PR-020, PR-019, PR-044, `PR-032-B1` once `PR-043-W2` is read;
  then STATE order. Parallel phases wait until there is funding (your budget).
- **Reads from 8 Dec 18:00 IST:** `FIX-040-W1`, `FIX-041-W1`, `FIX-050-W1` (due 10 Dec), and
  whether email is delivered again after your `SMTP_PASSWORD` deploy (B-156). Unread: `LOG-2-W2`,
  `W3`. **Passed 8 Dec:** `FIX-054-W1` (FIX-054 verified).
- **Deployed 3 Dec:** FIX-047, SHADOW-1 (nothing bought; `W1` 7 Dec, `R1` 4 Apr 2027;
  B-151). **Live:** YARD-1 (`W1` 7 Dec; B-150),
  FLOOR-1 (cash above ₹10,000 in NIFTYBEES; `W1` 8 Dec; B-145 to B-147). FLOOR-2 in shadow (B-149
  before its 1 Jan read; `S1` 1 Jan). Switching SHADOW-1 or FLOOR-2 on needs your word.
- **[CLEAN-003](evidence/CLEAN-003.md):** the price forecast and learner cannot be switched off
  yet; [PR-048](stories/PR-048.md) waits for your choices. Steps B to E not before 23 Dec.
- **Git:** `origin/main` = `dbd6ba2`, pushed 8 Dec at your word for FIX-059 (Railway 136a1e20 SUCCESS 19:47 IST, /health 200; CI run 48079398613 green). It
  carries FIX-042, FIX-057 and FIX-058 too. The records commits after it and the FIX-056
  merge `23079cd` wait for the 9 Dec 00:10 window.

## Waits for you

- **FIX-059 is deployed (8 Dec):** "rerun the 7 Dec review" (and 8 Dec's, if it was gated too): the
  gated stocks were never reviewed; a rerun writes production. Recommended: yes, oldest first.
- **Email (B-156):** you saved a new `SMTP_PASSWORD` and deploy it after 09:30; a phase then reads,
  read-only, whether email is delivered again.
- **The witness on Discord (SA-042):** the Healthchecks.io account, a Discord channel with its phone
  notifications on all messages, the webhook, the ten checks and `HC_PING_KEY` (the
  [runbook](../../modules/M12-witness-runbook.md); guide 12-X).
- **Account b's sign-in ends 26 Dec** (a's was renewed to 4 Jan 2027): `claude auth login` on the
  box before then, or the autopilot on b stops.
- **PR-012's blind scores:** once its bench has run, you score 10 explanations blind (a phase hands
  you the sheet).
- **[TOKEN-1](evidence/TOKEN-1.md)** (done): open the status page once on your phone,
  `<code-server address>/proxy/8766/` (guide 12-W, `TOKEN-1-E1`).
- **Optional, silence keeps today:** FIX-037, refusing a trade on Yahoo's close alone
  (`close_source`; recommended no). **"raise standing faults"** (B-194: a fault still happening is
  named again each week) and **"fix the audit headline"** (B-188: the advisor's record apart from
  the switch pairs) each become a small card.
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
- **On a phone:** guide 11-M (`PR-040-W1`), 11-N, 11-O, 11-R (`PR-010-W1`), 11-H to 11-J (`PR-001-E1`); PR-007's
  reasons (11-Q: keep three examples; 64 earlier trades worded 2 Dec); the map's walk-through (11-P). Your re-run of FIX-032's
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
