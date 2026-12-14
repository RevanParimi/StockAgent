# Current handoff - 2026-12-14 (FRESH-1 designed, no code yet; SA-041, FIX-065, PR-019, HARNESS-5 done, not deployed)

## Now

- **FRESH-1 in progress, design final, no code (autopilots `1214-1822-p9`, `1214-1827-p10`, Opus; [receipt](evidence/FRESH-1.md)):** no branch,
  nothing uncommitted. The receipt holds a **build sheet** in four parts (A marker and shared readers, B guest review lane, C the job, D the script).
  **Next (Opus):** branch `story/FRESH-1`, part A's two-book tests (seen failing), then part A; commit each part there. Build from the
  sheet, do not read it all again: two sessions went on reading. Cost: about $10 a month more in reviews (an estimate).
- **Inbox of 14 Dec filed (autopilot `1214-1819-p9`, docs only, nothing built):** the order is now **FRESH-1** (decision path; the
  owner's "first in the queue"; a second paper book of 1 crore on the existing member account), **PORT-UI-3**, **PORT-UI-4**, **ALERT-1**,
  **FIX-066** (sign-in on in production, one-time owner token, login limit, password change; decision path), **FIX-067** (push hosts, the chat's
  reversion prior), then PR-020 and the rest as before; HARNESS-6 to 9 stay in the queue; **HARNESS-10 to 14** (harness package: toml,
  `decide.py`, beside, takeover, SplitFamilia) go last, one after another (brief `devops-product/docs/HARNESS-PACKAGE-BRIEF.md`). The code review's
  other rows are B-279 to B-282. The Portfolio mock-up is `portfolio-ui/` (outside the repo). FRESH-1's production
  steps need the Railway login (Waits for you).
- **HARNESS-5 done 14 Dec** ([receipt](evidence/HARNESS-5.md); autopilots `1214-1721-p7`, `1214-1800-p8`, light): a phase's push of StockAgent's
  `main` is refused by the hook; committed `d90ad35` in the autopilot repo and pushed there (deploys nothing). Six Opus checks; the low items
  left are named in the receipt. **`PR-014-R1` is due and not read:** it needs a production read and the Railway CLI is logged out (see
  Waits for you), so PR-020 waits. **Next: HARNESS-6** (light, harness repo; cards HARNESS-6 to 9 in `stories/`), unless PR-014-R1 is read first.
- **Next, in a push window once the 00:10 push is live: SA-041's rollout** ([runbook](../../modules/M12-status-runbook.md),
  "Switch it on"): a random `OPS_READ_TOKEN` in Railway (a variable change redeploys) and on this box, never in a record;
  then the check `ops_status_green` at Healthchecks.io before the next 06:30. The Railway connector can set it while the
  CLI is logged out. Then the watch `SA-041-W1` (due 17 Dec).
- **PR-019 done 14 Dec** (light, [receipt](evidence/PR-019-implementation.md); autopilots `1214-1607-p5`, `1214-1624-p6`): the monthly
  scorecard line "What the refusals cost", a report only. Committed on `main`, **not deployed**: push pending (Tue 15 Dec 00:10).
  Two Opus checks, findings fixed with failing tests first; the rest in B-278. Watch `PR-019-W1` (scorecard of Sun 3 Jan 2027).
  **Next: PR-020** if `PR-014-R1` is read (its gate; the brief lists it), else the next ready story. The inbox of 14 Dec is filed as
  `HARNESS-5` to `HARNESS-9` (cards in `stories/`).
- **SA-041 accepted 14 Dec** ([review](evidence/SA-041-review.md)), merged to `main` as `bbec9617`; **not deployed**, push
  pending (next window Tue 15 Dec 00:10). Once live with its token, `python scripts/ops/fetch_status.py` answers "is
  production healthy?": exit 0 GREEN, 1 AMBER, 2 RED, 3 no answer. Until then, the Railway connector. Low findings: B-277.
- **FIX-065 accepted 14 Dec** ([review](evidence/FIX-065-review.md)) and merged to `main` as `4f57c25e`: the
  Saturday paper review grades on the session's own close (NSE's row of the session, else its bhavcopy) and
  the job's row says reviewed of due, with an alert on a large shortfall. **Not deployed:** push pending
  (next window Tue 15 Dec 00:10). Watch `FIX-065-W1` from Sat 19 Dec. L2 went to B-274.
- **CI:** `383f4a8` (at `origin/main`) is green (run 49151650653, read 14 Dec 11:50 IST).
- **Sunday watch report of 13 Dec recorded** (14 Dec, read-only, from the job's log line): 59 listed, 0 passed, 51 waiting,
  8 for your eyes, 0 failed, none past its deadline; no watch changes state.
- **Watches due:** `FIX-063-W1`, `FIX-064-W1` (b), `FIX-061-W1` from 12 Dec. `FIX-032-W1` (your probe) to 31 Dec.
- **Yours to say:** SERP-1's rerun with names (812 searches, [receipt](evidence/SERP-1.md)); SERP-2.
- **After the 14 Dec review:** PR-020, PR-019, PR-044, `PR-032-B1` once `PR-043-W2` is read.
- **Live:** YARD-1 (B-150), FLOOR-1 (B-145 to B-147); SHADOW-1 and FLOOR-2 in shadow (B-149, B-151); switching
  either on needs your word. **[CLEAN-003](evidence/CLEAN-003.md):** [PR-048](stories/PR-048.md) waits for your
  choices; steps B to E not before 23 Dec.

## Waits for you

- **Railway CLI login (14 Dec):** the code-server's Railway CLI answers "Unauthorized", so read-only
  probes (`railway ssh`) and production verification wait. Run `! railway login` here when you are at the
  keyboard (no device code while away). The Railway connector still reads logs. **Triage of 14 Dec
  (`1214-1851-p1`, records only):** the 18:30 read failed on this login (1 cause, not a P0, no task); production was healthy
  (/health 200, deploy SUCCESS, the 18:30 jobs done); `evening_triage` at Healthchecks.io stays down until the login is back
  and `autopilot.sh triage --force` is run; the alerts of 14 Dec stay unread until then (B-284).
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
