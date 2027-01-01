# Current handoff - 2027-01-01 (026df8c live; DATA-3 built)

## Now

- **Live: `026df8c`** (pushed 31 Dec 12:55; deploy SUCCESS, `/health` 200 at 14:09, CI green): FIX-098, FIX-101, DATA-1, CI-1. PR-024
  (shadow, watch `PR-024-W1`, 3 Jan) is live; FIX-083 to 096 are live since 28 Dec 14:18; of them only 088 and 096 are seen working.
- **Watches:** **Passed 1 Jan:** `MODEL-1-W1`, `FIX-064-W1`,
  `072-W1`, `088-W1`, `096-W1`. **Read today after 17:15:** `SA-029-W2` (its timer runs; STATE row) and `CLEAN-003-W1`.
- **SA-041 is live:** `. ~/.ops_env; python scripts/ops/fetch_status.py` reads status.
- **CLEAN-003 step B's light half done** (25 Dec 01:15; [receipt](evidence/CLEAN-003-B-implementation.md)): the daily weight
  proposal and the monthly forecast scorecard are off (`rl.learning_diagnostics_enabled: false`); the 1st's mail is the money
  audit alone. Live. The story is blocked on PR-048. Watch `CLEAN-003-W1` (1 Jan).
- **PAPER-3's main run is going** on account b since 31 Dec 09:28 (amendment 3 is filed; 316 reviews; ends 11 Jan): start no second one ([resume](evidence/PAPER-3-resume.md)).
- **[FIX-104](evidence/FIX-104.md) done 31 Dec, not live** (NSE's 2027 holidays; `FIX-104-W1`, 4 Jan), nor is
  [FIX-099](evidence/FIX-099.md) (cut thesis reviews; `FIX-099-W1`, 8 Jan), nor [SA-028](evidence/SA-028.md) step 1 (the app compiled ahead; `SA-028-W1`, 8 Jan; B-421),
  nor [FIX-097](evidence/FIX-097.md) (true reasons; `FIX-097-W1`, 8 Jan; B-425 to 427).
- **[PR-021](evidence/PR-021-review.md) and [FIX-102](evidence/FIX-102.md) live since 31 Dec:** each company's reported results are
  kept with the date they became public, beside the analysis; no analysis reads them. `PR-021-W1` keeps its dates.
- `pytest` here exits 1 with all passed: a local file ([076](evidence/FIX-076.md), "Session 6").
- **[HARNESS-38](evidence/HARNESS-38.md) live 1 Jan, with a push runner:** waiting commits go out by themselves; ask nobody. `HARNESS-38-W1`, 31 Jan.
- **[EXAM-1](stories/EXAM-1.md) waits on a re-sit** (1 Jan; all 143, tmux `-L exam`): read it then ([resume](evidence/EXAM-1-resume.md)).
  Then [EXAM-2](stories/EXAM-2.md). [OPS-009](evidence/OPS-009.md) done 1 Jan, not live (`OPS-009-W1`, 4 Jan).
- **[DATA-2](evidence/DATA-2-review.md) done 1 Jan, not live** (`DATA-2-W1`, 4 Jan); B-429, 430.
- **[HARNESS-37](evidence/HARNESS-37.md) part 1 passed** (1 Jan): 31 of 31 cards exact; part 2 from 18 Jan.
- **[HARNESS-39](evidence/HARNESS-39.md) done 1 Jan:** renew a Claude sign-in only with `autopilot.sh login a|b` (the wrong account is
  not put in place). First real use: b, by 28 Jan.
- **[LEARN-1](evidence/LEARN-1-implementation.md) parked, waits for your word:** a new test failed three times (the test's own
  set-up); work on `story/LEARN-1`, not on main. Filed 1 Jan: HARNESS-40, 41, 42, PR-049 (Ateve), and a Haiku test in HARNESS-23.
- **[CI-1](evidence/CI-1-implementation.md) done 31 Dec:** GitHub's tests in 275 s, trialled beside the box suite for ten pushes; `CI-1-W1`, 8 Jan.
- **[FIX-098](evidence/FIX-098-review.md) done 31 Dec, live** (merged `2e865194`): growth is a year's growth, only EBITDA is called EBITDA, and
  a buyback in the news is checked against NSE's list and a size limit. `FIX-098-W1`, 3 Jan. B-416.
- **[PAPER-5](stories/PAPER-5.md)** (the blind scorer) is still queued from 28 Dec.
- **New tasks, 29 Dec** (yours; [research](evidence/DATA-RESEARCH-2026-12-29.md)): **[DATA-4](evidence/DATA-4-review.md) done 1 Jan, not live** (a trade
  names its advice, its analysis and the code; `DATA-4-W1`, 4 to 22 Jan; B-418). Then [LEARN-1](evidence/LEARNING-2026-12-29.md).
  **[DATA-3](evidence/DATA-3-implementation.md) step 1 on `story/DATA-3` (`712b1edb`):** replayed, no difference; proof, suite, review left ([resume](evidence/DATA-3-resume.md)).
  **[DATA-1](evidence/DATA-1.md) done 31 Dec:** the off-site copy restored, 7 of 7 databases readable; `DATA-1-W1`, 8 Jan.
- **PR-025 step 1 is in** (light; `8ae47ad9`; [receipt](evidence/PR-025-implementation.md)): for 14 days discovery asks up to 20
  analyses twice and records both; nothing acts on it. Live. Watch `PR-025-W1` (3 Jan).
- **Promoted 25 Dec** (yours): PR-025, 024, 021, 026, 023, 022, SA-028, after the money fixes; each only records or
  measures.
- **HARNESS-25 done, switched off** (24 Dec, light; [receipt](evidence/HARNESS-25.md)): a script answers `autopilot status`
  and `push window` with no model. Do not run `answer.py on` before your trial (Waits for you).
- **PR-028 accepted** (a loss limit for the whole book, **off**; watches `PR-028-W1` 27 Dec, `PR-028-R1` 8 weeks; before you
  switch it on: a stopped book's idle cash still goes into the index fund).
- **PAPER-2 done** (23 Dec, [receipt](evidence/PAPER-2.md)); **amendment 2 is on OSF** (yours, approved 23 Dec 12:03 IST), so
  PAPER-3's main reviews run; ends **11 Jan**.
  [PAPER-4](evidence/PAPER-4.md)'s draft waits for your read.
- **Box events:** 26 Dec 06:11 `TASK_KILL` at 717 tasks: the harness UI track's touch test left its pages open (587 browser tasks
  ended); that track repaired it, and it was marked as seen at 12:34. 24 Dec 04:01 `TASK_LIMIT` at 704: HARNESS-35 part A.
- **Your review ideas** (buys and sells, 22 Dec) are BACKLOG B-318 to B-325: no story until you pick one (after the paper).
- **[FIX-101](evidence/FIX-101.md) done 31 Dec, live:** Portfolio and Today open from stored prices (first open was 11.3 s, B-285); `FIX-101-W1`, 8 Jan.
- **EFF-50 planned again (part 10;** [resume](evidence/EFF-50-resume.md)**):** 39 runs left, about $343 (estimate), stop $1,029. The driver
  stopped at account a's limit (18 Dec 20:17 IST); tmux `bench-starter` (`-L replay`) starts it again after 23:10 and tonight's
  push (or once the runner is gone), `next --max 6`. No suite, no push beside it; the next phase reads `bench-runs/results.jsonl`.
- **EFF-50 waits for PAPER-3** (owner, 21 Dec); no longer pinned to account a; a task's arms run on one account. Arm A is unchanged by HARNESS-27 and -28.
- **Yours to say:** SERP-1's rerun with names (812 searches, [receipt](evidence/SERP-1.md)); SERP-2.
- **Live:** YARD-1 (B-150), FLOOR-1 (B-145 to B-147); SHADOW-1 and FLOOR-2 in shadow (B-149, B-151); switching
  either on needs your word. **[CLEAN-003](evidence/CLEAN-003.md):** its step C waits for [PR-048](stories/PR-048.md),
  and that for your choices.

## Waits for you

- **Optional, silence keeps them:** five exam papers cannot reach 100 questions from the history (bug fixing 82,
  coding 61, diagnosis 78, finding gaps 84, test writing 55); they grow as stories are accepted.
- **After DATA-3's review:** `! rm -r ~/work/data3` deletes its copy of production data (no session may).
- **Two builders at once (HARNESS-36):** the plan is in `devops-product/docs/PARALLEL-STAGE1-OWNER.md`; nothing to
  say until the paper's main run is over.
- **Optional, silence keeps today:** **"raise standing faults"** (B-194: a fault still happening is
  named again each week) and **"fix the audit headline"** (B-188: the advisor's record apart from
  the switch pairs) each become a small card.
- **PR-018, before its first look** (6 Dec at the earliest; none recorded yet): it counts dives, not stocks, and looks
  never stop. Keep it, count one dive per stock a look, or also cap the looks (B-54, B-55); silence
  keeps it.
- Nothing on the Claude sign-ins: both renewed 1 Jan (a to 31 Jan, b to 28 Jan); `config/expiries.yaml` has the dates (OPS-009).
- The phone checks that were listed here are Claude's now (OPS-008).
- **Optional (FIX-052 step 4):** "restore the paper hint files" (7 restored, 6 removed in
  production); silence leaves them until January's forecast.
- **Deferred by you, 28 Nov:** PR-048's five choices; removing the `/analytics` feed (SA-032).
- **Also optional:** removing the weekly off-site-copy watchdog line; anything to keep on LOG-2's
  [disposable list](../../modules/DELETIONS.md) (B-99).

## Watched, and from when

Commands and pass rules: STATE `pending_production_checks`; dates: `config/milestones.yaml`; the
phase brief lists due ones.
`PR-014-R1`, `R2` keep their dates (capital changes on the deposit day: their baseline note).

# START HERE — standing rules

Which file holds what, and when an entry moves to the archive: AGENTS.md, "Continuing the active PI",
steps 1 and 5. The current section (the first `#` section) holds the next step,
what is uncommitted or held, what is watched and from when, what waits for the owner, and the dated entries of
stories not yet accepted, as written on their date (where they differ, "Now" holds). `next_phase` is the next
first step and a pointer here. **On another device, a fresh clone or a cloud session, read
[NEW-DEVICE.md](NEW-DEVICE.md) first.**

- **Regenerate the architecture map with any code change** (a `.py` under `core/`, `services/`,
  `src/backend/` or `scripts/`, `config.yaml`, or the map's curated files): run
  `python tools/architecture_map/model/generate.py` and commit what it writes, or CI's guard and
  the suite fail with the reason and the fix. A conflict on `model.json` is resolved the same way
  (MAP-001; MAP-005 adds the AGENTS.md rule). **And rebuild the Atlas** after a change to the
  curated model, a setting's default or a scheduled job, or after a Python file moves or goes (it links to files):
  `npm ci && npm run build` in `tools/architecture_map/atlas`. Tests fail otherwise.
- **Every push to `main` redeploys, docs-only too** (owner, 24 Dec 2026: push only when no job of the app runs and none
  is due in the next 40 minutes). The windows are in the M12 runbook, [When to push](../../modules/M12-status-runbook.md#when-to-push);
  `python scripts/ci/push_window.py` says whether one is open (`--live` also asks the app). One push a window, once the full suite passes on that
  exact commit; outside it only at the owner's word.
- **The branch `claude/serene-pascal-hm7lek`** (an unmerged draft of the owner's tooling) is not to be deleted.
- **KT, ARCHITECTURE and CODEBASE describe the current design:** no story notes, no commit, review or deploy history.
  Production facts go only in KT section 1.
- **The owner decides from plain worked examples.** Optional technical calls are delegated: decide, record, tell.
- **STATE.json is spliced, never re-dumped,** and repository files are written as LF bytes.
- **Deleting lines from `milestones.yaml`** needs the owner's approval each time, except a watch's own entry
  leaving with its recorded result (AGENTS.md step 1: passed becomes `verified`, failed becomes a card or a B-nn;
  the STATE row and the registry entry leave together). That is a record, not a deletion.
- **Owner setup waits for rollout:** Railway alerts, and the OpenRouter key limit (parked, B-197). Remind the owner then. Alerts go to Discord through Healthchecks.io (owner, 8 and 9 Dec).
- **Run the full suite before any push** (on the code-server only through `scripts/ci/guarded_suite.py`, its memory
  guard).
- **Other sessions may share a checkout.** Before writing STATE or HANDOFF, list them and compare file times; run
  review tests in a detached `git worktree`. On any device, pull before committing and check `origin/main` again just
  before pushing.
- **Look before calling something missing.** Search the code, the paused and removed cards and
  `docs/superpowers/specs` before saying a feature does not exist or writing a card for it. On 14 and 15 Nov three
  "missing" items already existed.
- **Production is read only at the owner's word in the same conversation** (`railway ssh` probes). Otherwise hand
  the owner the command to run. On the code-server the owner's standing grant for read-only checks applies
  (NEW-DEVICE.md, "The code-server").
- **When the owner asks to be walked through the product:** one point per reply, plain and exact, ending with "Next:"
  and the next topic.
