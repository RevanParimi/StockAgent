# CLEAN-008: clean-up review of the project folder

## Step 1, the list (24 Dec 2026, account b's second lane; recorded 25 Dec)

Steps C8 (Sonnet) and C8V (a fresh Opus session) of `devops-product/b-24dec/STEPS.md`. Reads only: nothing moved or deleted.
**The list is accepted**, after the reviewer's corrections in the file itself: all 11 "remove" items hold (one smaller); of
5 "archive" items 3 were partly wrong and would have broken CI.

- `devops-product/docs/CLEANUP-LIST.md` (sha256 `801ff5720f48…`), every path in `cleanup-known.json` beside it.
- Size: about 0.56 GB can go, most of it old scratch copies (`analysis_data/kt_20260915/test_checkout_*`).

## R11's first half, done early (25 Dec, autopilot `1225-0732-p10`)

The list's one urgent item: copies of a production read lay untracked and not ignored in the public harness repository.
agent-harness `9b54816` ignores `analysis/` (the tracked `analysis/ctx1/` stays tracked). `git log --all` shows no other
file under `analysis/` was ever committed. **The four copies are not moved yet**: step 2.

## Step 2, the clean-up (25 Dec 2026, autopilot `1225-0743-p11`, Sonnet)

From the accepted list; the "ask" items by its recommendation, at the owner's standing word (CLAUDE.md section 9).

| What | Done |
|---|---|
| In git (R2, R3, R4, A1, A2) | removed: 5 re-export files, the old feedback prompt, 2 NSE probes, 19 finished plans, the FIX-045 replay and its test |
| Q2, in part | removed 4 shims; `test_phase0_llm_migration.py` and `test_prompts.py` now use the real modules |
| Q4 | `.claude/settings.local.json` out of git, the file kept here (a copy in the archive folder) |
| Not in git (R1, R7, R9, R11, A3, A4, A5, Q6) | moved to `/home/coder/project/archive/2026-12-25-clean-008/` (`MOVED.txt`, 558 MB). R1: 35 copies over 24 h old |
| R8 | `.wt/` removed |
| R5, R6 | 57 merged local branches here, 4 in the harness repo deleted |
| Q1 | the 8 merged branches on GitHub deleted; every tip is in the archive's `BRANCHES.txt` |

**The R1 rule, fixed at its source:** `scripts/docs/run_kt_checks.py` now removes its copy of the sources when a run
ends or is interrupted with Ctrl-C; a killed run still leaves it (`tests/unit/test_run_kt_checks_clean008.py`, 3 tests,
failed first). It still cannot start its tests (B-311).

**Where the list was wrong, found at this step, and so left as it was:**

- **`store_migration.py` stays.** Stores were moved aside in production in October and its `rollback` is the way back
  ([M4](../../../modules/M4-learning.md), `prediction_quarantine/`). The list's recommendation was to retire it.
- **Q5 (cards kept twice) untouched.** STATE's `story` field points at `stories/`, not at `autopilot/cards/` as the
  list says, and `cards/TOKEN-5.md` holds a section the `stories/` copy does not.

**Kept:** Q3, Q7, Q8 as recommended. R10: nothing to do. `story/CLEAN-003` and `story/FIX-062`.

**To know:** another checkout loses `.claude/settings.local.json` at its next pull (git refuses the pull if it was
edited). On this box, checking out `story/FIX-062` (it still tracks the file) silently replaces the file with the
branch's old one, and going back to main deletes it: copy it aside first (today's copy is in the archive folder).
`story/CLEAN-003` had no commits of its own, so its pointer was moved to main and it no longer tracks the file.

**Opus check** (`checker`, xhigh, before the commit): no blocking finding. Four low ones, all fixed: a false sentence in
PRODUCT_MAP, the branch warning above, the claim above about a killed run, and a test that another run's copy stays.

**Tests** (25 Dec): the full guarded suite PASS (main and browser) on the tree as committed. Proof:
`proven  CLEAN-008: fails without the change (1 failed, 23 passed), passes with it (26 passed)`; the removals are
`EXEMPT` (refactor, `54a89e77`). One real run of `run_kt_checks.py` after the suite: exit 4 (B-311, as before) and no
copy left behind. Accepted without a fresh-session review (light lane). Code commits `793e8d78`, `54a89e77`.

## Left

- **Step 3:** the monthly check in `evening.py` (a script, no model). It compares with `cleanup-known.json`, written
  before step 2, so it must take the removed and moved paths as gone. Logs and data are never deleted.
- **The owner's yes (Q9):** delete the 35 old copies in the archive folder (534 MB). Moving freed no space.

## Step 3, the monthly check (25 Dec 2026, autopilot `1225-0841-p12`, Sonnet, light)

`autopilot/tidy.py` (no model), agent-harness `d46f20a` (base `fe1089f`), pushed. By hand: `autopilot.sh tidy`
(`--look` writes nothing). `evening.py` calls it from the month's first Sunday, 18:30 IST; **the first scheduled run
is 3 Jan 2027** (December is the review's month). It moves and deletes nothing.

It names only what is new since `cleanup-known.json`: unnamed top-level files and folders, files nothing refers to,
documents whose code is all gone, merged branches, finished work copies, folders grown by 200 MB, unreadable folders.
Each once; a find writes a list in `autopilot/tidy/` and one inbox line.

**Changes to `cleanup-known.json`** (not in git): `kept_at_step3` (10 old designs cited by date, and `cards/TOKEN-6.md`);
four sizes lowered to what step 2 left (`size_mb_at_review` keeps the old); `grows_freely`: `autopilot/logs` counts
in no size (629 MB on 24 Dec, 1,168 MB on 25 Dec; logs are never deleted, and the disk has 2 TB free).

**Real run** (25 Dec 08:59): one find, account b's finished HARNESS-8 copy `devops-product/b-24dec/app`; kept while
b's lanes are open (inbox line taken in this phase). `--look`: 116 MB peak, 12 s. The scheduler was restarted at
08:59 so that it has the new code.

**Opus check** (`checker`, xhigh, before the commit; it read only, as the planting's suite was running, so no packet):
first pass: no way to move or delete, nothing private; to fix: a failing run repeating every 30 minutes, a crash on
an unreadable tracked folder, common folder names never named, a vanishing folder called unreadable, the log folder
named every month, a too wide exemption, and low ones. Second pass: one regression (a partial size could lower a
baseline) and five low ones. All fixed; third pass: nothing broken. **Left, on purpose:** a new work copy with no
commits yet is called finished once; a new folder at the project root counts as named only when written
`project/<name>`.

**Tests:** `tests/test_tidy.py` 33 pass (the card's four cases among them; the tests of the check's findings failed
before their fixes; the two scheduler tests fail without the `evening.py` hook), `tests/test_evening.py` 29 pass.
The harness's whole suite (28 min) was not run beside the planting's suite. No StockAgent code changed, so no
product suite; `autopilot.sh proof` does not cover this repository. Accepted without a fresh-session review
(light lane).

## Left for the owner

Q9, answered 25 Dec 2026 ("Ya go ahead"): the 35 old copies in the archive folder are deleted for good (532 MB on disk; checked first:
no database, log or `.env` file, no link, no worktree). `MOVED.txt` says so. Nothing is left.
