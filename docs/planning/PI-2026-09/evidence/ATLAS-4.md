# ATLAS-4 — receipt: the Atlas's writing for M1 to M4

Lane: **light** (a developer documentation page under `docs/architecture-map`, its curated
text, its two test files and planning records; nothing the app runs, ships or reads; no buy,
sell, size or grade, no ledger arithmetic and no one's access to account data). **Accepted
without a fresh-session review.** Card: [ATLAS-4](../stories/ATLAS-4.md). Profit-path step:
none directly; it makes the system learnable.

## Phase (1 Dec 2026)

Autopilot `1201-1052-p6`, code-server, from 10:52 IST; **Sonnet 5.5 built; two Opus
subagents (xhigh) checked the writing and a third reviewed the code** (the card; owner, 24 Nov). Base **`9bea9d7`**. `origin/main` was
`a1fab4c`, whose CI HANDOFF already recorded green; 20 commits waited unpushed. The box check
read "nothing new" at the start and again on resuming; the health line for 30 Nov was
already there; the week's Sunday watch report was already recorded. Both Opus checks stopped
on the account's 5-hour limit and were resumed at 14:10 IST, after its 14:00 reset, from
where they stopped. No production read, write, deploy, variable, flag or job; no model,
search or other paid call by the product; no download.

## What was written

Four files in `tools/architecture_map/model/curated/atlas/` (`M1.yaml` to `M4.yaml`):
**23 chapters** (M1 to M4 and their 19 parts), each with why it exists, a worked example,
three questions to check yourself and **five asked questions** (115 in all, each answer cited
to a function, a setting, a job or a section of the technical design). The page was rebuilt.
Production values come only from KT section 1; the page holds no measured production data.

**The worked examples** use made-up stocks and inputs. Those that show numbers ran the real
code in a clean `git archive` copy of the repository (no `.env`, no `data/`), with socket
connections made to raise, from the session's scratch folder:

| Chapter | Run |
|---|---|
| M1.2 | the review's own outcome and status code on four made-up results |
| M1.3 | `cfg` on the repository's `config.yaml` with made-up variables |
| M1.5 | `class_for` on made-up status codes and messages |
| M2.1 | `close_verifier._compare` |
| M2.3 | `resolve_identity` on the repository's instrument registry |
| M3, M3.3 | the general path's default weights and `verdict_from_composite` |
| M3.2 | the analyst's `_parse_all` on a made-up answer |
| M3.4, M3.5 | `assess_analysis` and `get_graph_sector` |
| M4.1 | `_build_daily_forecasts` with the seasonal calendar; ATLAS-1's checked rows reproduce exactly |
| M4.2 | `classify_direction`, `is_direction_correct`, the re-run skip rule |
| M4.3 | `WeightAdapter.update` on ten made-up graded days, each row with stored dimension scores (after the check, below) |
| M4.4 | `TickerDossier.to_digest` at 1,500 characters |
| M4.5 | `RegimeDetector._classify` and `update_sticky_regime` on a temporary state file |

## The Opus check of the writing (two subagents, xhigh, report only)

Split in two to keep each one's reading manageable. Every `why` line, example note, step,
table row and `after` line, every check question and every asked passage and note was judged
against the code.

| Files | Items | Correct as written | Flagged | Verdict |
|---|---|---|---|---|
| M1, M2 | 251 | 218 | 33 | accept after fixes |
| M3, M4 | 171 | 138 | 33 | accept after fixes |

Both re-ran the examples that claim to come from the code; the numbers reproduced, except
that **M4.3's was wrong in method**: its made-up rows stored no dimension scores, so half of
each hit rate never ran, and "external shocks move no weight" was false for real rows. The
other findings that changed what a reader would believe:

- A failed news search reads `empty`, never `failed`: the search code catches it.
- The model is asked what a day missed on **every** review; only the analysis re-run is skipped.
- An unresolved identity holds a holding only when the gate enforces.
- The repo rate's fallback is not marked in the text the analyst reads, only in the record.
- The chat's news tool does list low-priority headlines (B-115 and the M2 deep dive said not).
- One analysis downloads a stock's price history three times (new **B-141**).
- A paper forecast writes its blindspot hints into the live tree (new **B-142**).
- An abstained analysis blocks no sale that has fired, but it writes no forecast and is no
  research verdict, so the sales that need either cannot come from it.
- The reversion trim needs 12 reviews running and a holding up 25% or more.
- A production claim that is not in KT section 1 (that a deploy turns sign-in on) went.

**All 66 were fixed** before the commit, in the checkers' wording or close to it. The builder
re-read the code behind the main ones before editing, and re-ran M4.3 with stored scores:
the numbers equal the checker's. The rewritten texts were then checked again (below). Each
chapter and asked question shows "Checked by … on 2026-12-01, against 9bea9d7".

## The fresh code review, and the rewritten texts (a third Opus subagent, xhigh)

"Sonnet builds, Opus checks": a fresh subagent reviewed the code diff (the two test files and
the stylesheet) and spot-checked rewritten passages.

- **Code: accept after fixes.** No blocking fault: the table rule cannot widen a page, no
  earlier assertion was weakened beyond what the writing requires, and the hover test's new
  scroll is fair set-up (measured: the line stood at 731 of 800 px, so its hint's link
  opened at 831, below the screen). Fixed: `table.worked code` added to the table rule; the
  slot check fails with a clear message once nothing is unwritten; one test comment; the
  B-142 paragraph's place in the M4 deep dive. The older hint limit is **B-143**.
- **Spot check: 4 of about 23 rewritten items were wrong or incomplete**, all fixed: the
  market regime is also read straight from the learning store; an unresolved identity holds
  even a stop-loss sale; the watchlist refuses an abstained stock in either gate mode; model
  calls also come with each re-forecast, and a thesis review with any wrong direction blamed
  on the model. Four smaller exactness fixes with them.
- **Second pass: accept.** The same reviewer checked every other rewritten passage (49) and
  the 11 new fixes against the code: **60 of 60 correct**. So every rewritten answer has had
  an Opus check. One optional exactness fix was then made ("each trading day", M1.4).

## Usage limit

The first two checkers stopped on the account's 5-hour limit and were resumed after its
14:00 IST reset; nothing else was affected.

## Changes besides the writing

- **Worked tables keep their words whole** (`styles.css`): on a phone, columns split words
  such as "actiona/ble" and "Predicted". A wide table now scrolls in its own box.
- **Tests** (`tests/frontend/atlas.test.mjs`, `atlas_logic.test.mjs`): they expected no
  writing. Now a chapter shows an empty slot exactly for what it lacks, and the page shows
  each chapter's checks and asked questions. New: every written chapter fits 320 px in wider
  letters with its answers and sources opened; and the card's acceptance (all four parts for
  M1 to M4 and each part: three checks, five to ten asked questions) is held on the built page.
- **Documents:** the map's and the written folder's READMEs, `tests/TEST_DOCUMENTATION.md`;
  `docs/modules/M2-data.md` and BACKLOG B-115 corrected (the chat's news tool); a paragraph
  in `docs/modules/M4-learning.md` for B-142.
- **BACKLOG B-141, B-142, B-143.** All low: none is shown to change a buy, sell, size or grade.

## Not done, and limits

- No change to the map's trees. One line of M4.2's tree ("every learning write disabled" for
  the paper lane) is loose: a paper run saves its own lesson ledger (noted in B-142).
- The writing cites no production count, so it can go out of date only with the code: the
  build and a test stop on a renamed file, function, setting or job. A sentence whose
  behaviour changes under an unchanged name is not caught.
- Not checked: Firefox, Safari, a real touch screen, a screen reader, GitHub's runner (CI is
  read after the push).

## Tests and guards

- **Atlas tests:** logic 42 of 42; browser 29 of 29 (through the memory guard). The first
  browser run, after the writing, failed one test of 71: the hover test above.
- **A test made to fail:** the worked-table rule removed from the built page (backed up) made
  6 browser tests fail on split words, the new 320 px one among them. The page was restored
  and its SHA-256 checked.
- **Guards, all exit 0:** broad-except (132 grandfathered), deletions (44 listed), watches
  (47 open), the map matches the code, KT docs (no errors); `archive_done_tasks.py --check`
  had nothing left to move.
- **Full suite through the memory guard** (14:52 to 15:13 IST, on tree `febe8e0`: all the
  work and records staged; only this receipt changed after it): **PASS**. Main step 8,994
  passed, 5 skipped, 1 expected failure (peak anon 1,395 MB); browser step 62 passed (peak
  2,014 MB, in the 3D map's browser test); 0 failed; no process left running. Anon 982 MB
  before, 938 MB just after. The box check read "nothing new".
- **UI-CHECKLIST:** the story adds text and one table rule; no new control, motion or colour.
  Layout: every view and every opened written chapter fits (tested, wider letters).

## Screenshots

Two phone screenshots (390 px, twice the pixels), sent to the owner's app: **M3.4's worked
example** and **M4.1 with an asked question opened**. They are kept, with M4.1's example, in
the ignored `analysis_data/atlas-4/shots/`. No console error.

## Manifest

Base **`9bea9d7`**. One commit holds the work and these records (AGENTS.md step 4).

- **New:** `tools/architecture_map/model/curated/atlas/{M1,M2,M3,M4}.yaml`, this receipt.
- **Changed:** `docs/architecture-map/{atlas.html (generated),README.md}`,
  `tools/architecture_map/atlas/src/styles.css`,
  `tools/architecture_map/model/curated/atlas/README.md`,
  `tests/frontend/{atlas,atlas_logic}.test.mjs`, `tests/TEST_DOCUMENTATION.md`,
  `docs/modules/{M2-data,M4-learning}.md`.
- **Planning records:** `docs/planning/PI-2026-09/{BACKLOG.md,HANDOFF.md,HANDOFF-archive.md,STATE.json,STATE-tasks-archive.json}`.

**Diff digest** (sha256 of `git diff --cached --binary 9bea9d7` without this receipt):
`478dc3e28edbc6fbc5acb9fdec624946ca642c602afd8a67de3e1e19fa074d55`.

## Production

Not deployed by this story and nothing for the app to run: developer documentation only. No
watch (`production_verification`: not applicable). The commit waits with the others for the
next push window (2 Dec 00:10 IST); CI is then read with `scripts/ci/check_github_ci.py`.
