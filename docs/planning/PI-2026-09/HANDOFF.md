# Current handoff - 2026-12-09 (PERF-1, the triage reads request times, done; next: the safety hook)

## Now

- **PERF-1 done 9 Dec** ([receipt](evidence/PERF-1.md), light, harness script in the `autopilot` repo,
  commit `657e67b` there, Opus-checked x3): the daily triage also reads the app's HTTP requests
  (`railway logs --http`, per deployment, 7 days; read-only): a path with p95 over 3 s or 3x its
  median, or a 4xx/5xx after over 10 s, is a cause like an error. Live read: it already finds
  `GET /portfolio` slow (the FIX-061 symptom): mark it `FIX-061` when it appears. A partial read now
  reaches a phase even with no cause. **Next: the PreToolUse safety hook (card first), then the
  FIX-059 rerun, PR-012's judge, EXPIRY-1.**
- **PORT-UI-2 done 9 Dec** ([receipt](evidence/PORT-UI-2.md), Opus-checked x2; push pending, 00:10):
  period chips, money-weighted yardstick, change markers (`config/decision_changes.yaml`), "Did a
  change work?" (too early below 10 closed trades a side); `sw.js` v19; guide 11-U; B-250 to B-252.
- **PORT-UI-1 done 9 Dec** ([receipt](evidence/PORT-UI-1.md)): `sw.js` v18; guide 11-T; B-246 to B-249.
- **FIX-061 done 9 Dec, the Portfolio-load FIX** ([receipt](evidence/FIX-061.md), light, Opus-checked;
  push pending, next window 00:10): `/portfolio` prices at the last settled session, shares one
  close per symbol and session (a same-day bar counts as final after 18:00 IST), marks holdings
  4 at a time; the screen asks for its five reads together; `sw.js` v17. It paints once, not
  holdings-first (the headline total needs the cash account). **Not proven on production**:
  `FIX-061-W1` (p50 under 2 s, from 12 Dec).
- **FIX-060 done 9 Dec** ([receipt](evidence/FIX-060.md)): CI for `9945e10` was red (a test took its
  date at import, push crossed 00:00 UTC); B-244 holds the month-turn twin. Record the next CI run here.
- **SA-042's witness, set up 9 Dec 09:23 IST** (your Discord and `HC_PING_KEY`): deploy `c560ca26`
  SUCCESS, `/health` 200. A later phase, after 16:30 IST, checks `rl_daily_review` pinged
  (`SA-042-W1`), then closes your setup step below and the check's first read.
- **PR-012's bench ran, 9 Dec** ([receipt](evidence/PR-012-implementation.md)): 240 calls, **$0.09**,
  production wrote nothing. **Blocked on the blind scores**: your word of 9 Dec is a blind Opus
  judge (the receipt will say a model judged).
- **Your 9 Dec words (recorded, not yet acted on):** beta grant; safety-rail hook (card first); FIX-059's
  rerun; EXPIRY-1 (light). Words: CLAUDE.md section 9.
- **SERP-1 done 9 Dec** ([receipt](evidence/SERP-1.md); light, research): 3,010 Serper searches on
  production, no model call, nothing written: weekly news for 51 stocks from 1 Jun (88% of stock-weeks
  have an item; about half the items name the stock: 29 stocks lack a name in the registry) and
  GMP/subscription snippets for 77 IPOs (76 with a GMP figure). Credits 26,364 to 23,359. Raw data in
  `analysis_data/serp1/` (ignored). A rerun with names for the 29 (812 searches) is yours to say
  before the lapse (about 12 Dec); SERP-2 waits for your word.
- **Next, in order** (recommended): the
  safety hook (card first); the FIX-059 rerun; PR-012's judge and `decide`; EXPIRY-1. After the
  14 Dec review: PR-020, PR-019, PR-044, `PR-032-B1` once `PR-043-W2` is read; then STATE order.
- **Watches read 9 Dec, passed:** `FIX-040-W1`, `FIX-041-W1`, `FIX-050-W1`, `FIX-056-W1`.
  `FIX-032-W1` (your probe) extended to 31 Dec. Unread: `LOG-2-W2`, `W3`; whether email flows
  again (B-156). `FIX-059-W1` from 17:30 IST today.
- **Deployed 3 Dec:** FIX-047, SHADOW-1 (nothing bought; `W1` 7 Dec, `R1` 4 Apr 2027; B-151).
  **Live:** YARD-1 (`W1` 7 Dec; B-150), FLOOR-1 (`W1` 8 Dec; B-145 to B-147). FLOOR-2 in shadow
  (B-149 before its 1 Jan read). Switching SHADOW-1 or FLOOR-2 on needs your word.
- **[CLEAN-003](evidence/CLEAN-003.md):** the price forecast and learner cannot be switched off
  yet; [PR-048](stories/PR-048.md) waits for your choices. Steps B to E not before 23 Dec.
- **Git:** `origin/main` = `9945e10` (CI red, fixed above). Commits since wait for the next window
  (00:10 IST Thu 10 Dec).

## Waits for you

- **Email (B-156):** you saved a new `SMTP_PASSWORD` and deploy it after 09:30; a phase then reads,
  read-only, whether email is delivered again.
- **The witness on Discord (SA-042):** done by you 9 Dec 09:23 IST (see "Now"); this line goes when
  the 16:30 ping check passes.
- **Account b's sign-in ends 26 Dec** (a's was renewed to 4 Jan 2027): `claude auth login` on the
  box before then, or the autopilot on b stops.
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
