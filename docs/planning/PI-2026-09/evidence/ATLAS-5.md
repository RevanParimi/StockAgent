# ATLAS-5 — receipt: the Atlas's writing for M5 to M8

Lane: **light** (a developer documentation page under `docs/architecture-map`, its curated
text, its test files and planning records; nothing the app runs, ships or reads; no buy, sell,
size or grade, no ledger arithmetic and no one's access to account data). **Accepted without a
fresh-session review.** Card: [ATLAS-5](../stories/ATLAS-5.md). Profit-path step: none directly;
it makes the system learnable.

## Phase (2 Dec 2026)

Autopilot `1202-1553-p2`, code-server, from 15:53 IST; **Sonnet 5.5 built; three Opus passes
(xhigh) checked the writing** (the card; owner, 24 Nov). Base **`0f85ec2`**. `origin/main` was
`040f217`, an ancestor of the base, so nothing to rebase (14 commits waited unpushed). The box
check read "nothing new" at the start and again at 18:08. The first two Opus checks stopped on
the account's 5-hour limit and were resumed after its 17:50 IST reset, from where they
stopped. It is outside the push window, so **push pending (next window 00:10 IST)**. No
production read, write, deploy, variable, flag or job; no model, search or other paid call by
the product; no download.

## What was written

Four files in `tools/architecture_map/model/curated/atlas/` (`M5.yaml` to `M8.yaml`): **19
chapters** (M5 to M8 and their 15 parts), each with why it exists, a worked example, three
questions to check yourself and **five or more asked questions** (107 in all, 113 passages),
each answer cited to a function, a setting, a job or a section of the technical design. The
page was rebuilt. Production values come only from KT section 1; the page holds no measured
production data. Where a fact is the module deep dive's own measurement (the NSE rows'
shape), the text says so.

| Module | Chapters | Asked questions |
|---|---|---|
| M5 Portfolio (M5 and M5.1 to M5.8) | 9 | 49 |
| M6 Discovery (M6 and M6.1 to M6.5) | 6 | 33 |
| M7 Company events (M7 and M7.1) | 2 | 12 |
| M8 IPO (M8 and M8.1) | 2 | 13 |

**The worked examples** use made-up stocks and inputs. Those that show numbers ran the real
code in a clean `git archive` copy of the repository (no `.env`, no `data/`), with socket
connections made to raise, from the session's scratch folder:

| Chapter | Run |
|---|---|
| M5.2 | `compute_stop_pct` and `decide` on six made-up days (stop 12.0%; the six verdicts and rules) |
| M5.3, M5.4 | `size_buy` (29 shares under the position cap, 155 shares for a new position), `trade_costs` (₹75.97 buy, ₹119.08 sale, each component), the deployment target (₹16,00,000 / ₹10,00,000 / none / none) |
| M5.5 | `case_broken_fires` and `case_broken_reasons` on the five situations |
| M5.6 | `parse_action` (ratio 2.0), `apply_actions_to_holding` (200 shares at ₹500), `decide` (HOLD at +2.0%, EXIT at −49% unadjusted); the percent dividend gives nothing, `Rs 4` gives 4.0 |
| M5.7 | `capital_flows` and `vs_nifty` (+0.6% against +5.0%, 4.4 points behind; the second deposit +0.4% against +3.3%) |
| M5.8 | `check_company_sentence` on the five sentences |
| M6 | `budget_split` (28 and 30 re-dive slots), the screen's composite arithmetic (0.777; 0.798 with the insider signal dark), `entry_levels` (₹92.00, ₹89.20, ₹78.00 for a band of ₹97 to ₹102) |
| M6.4 | `resale_wait` on the four cases of the code's docstring |
| M7.1 | `recent_negative_events` (the decision-clock table) and `ungrounded_figures` |
| M8.1 | `score_index` and `decide_verdict` (88.2, 75.6, 65.5, 5.0; lean and evidenced) |

Every example's numbers were reproduced a second time by the Opus checkers from the same
scripts.

## The Opus checks of the writing (three passes, xhigh, report only)

Each reviewer was told: read-only, no production or network, no test suite, under 100 threads
and processes (the box allows 1,000). Every `why` line, example note, step, table row and
`after` line, every check question and every asked passage and note was judged against the
code.

| Pass | Items | Correct as written | Flagged | Verdict |
|---|---|---|---|---|
| 1 · M5.yaml | 188 | 152 | 36 (30 groups) | accept after fixes |
| 2 · M6.yaml | 132 | 100 | 32 | accept after fixes |
| 2 · M7.yaml | 43 | 37 | 6 | accept after fixes |
| 2 · M8.yaml | 46 | 37 | 9 (four wrong statements) | accept after fixes |
| 3 · the 102 rewritten passages (and the four asked questions added to M7 and M8) | 102 | 79 | 23 (6 wrong) | accept after fixes |

All the flags of pass 1 (30 groups), pass 2 (34 groups) and pass 3 (23) were **fixed**, with the checkers' own
wording where they gave it (one check of mine on five of them first: they held). The third
pass found that rewriting had itself brought in six wrong statements (a minimum that applies
only to the end-of-run index rebalance; what the startup self-heal makes; which screens call
the scorecard route; what a failed bulk and block fetch adds to the job's errors; a "so" that
blamed the paper results nobody reads for a count that comes from a new idea's envelope; the
milestone's removal rule) and one sentence the rewrite left stale (M6.5's "no learning
writes"). Those were fixed too. **The 26 texts changed after pass 3 were not checked a fourth
time**: they follow the reviewer's wording; a limit, below.

What the checks changed in the writing, in short: the stop is the mid band for every holding
today (the pipeline never passes a company size, FIX-041's card); an unresolved identity holds
even a stop, and the data gate decides only when it enforces (production does, KT section 1);
a SWITCH needs a sector that weighs less in the book and one of the five strongest ideas on the
account's buy list; the index parking is for a calm regime, with a ₹25,000 minimum in the
end-of-run rebalance; the weekly review (Sunday or the owner's manual run) writes the scorecard
and the real-open record; the value history is cut each night to the last 400 points plus the
older points where the money put in changed; a watchlist stock the autopilot sold qualifies
again only from an entry a user made; a restart before the dives end loses the dive record, the
memo and the shelf's additions, re-dives and rotations, but the upkeep's drops and the screen
file were saved first; a bulk and block fetch that fails adds no error to the job; the audit
grades one verdict per issue and the 126 and 252-day grades need the history file only a
manual script writes (B-169); the brief shows only medium and high events not shown before.

**The test change, reviewed by pass 2:** it adds one test and weakens nothing. It first let a
module chapter keep three asked questions; the reviewer pointed out the card asks for five. The
floor is **five for every chapter**, and four questions were added (M7: what the module reads,
when it runs; M8: when its jobs run, what happens at listing).

## Changes besides the writing

- **Tests:** `tests/frontend/atlas_logic.test.mjs` gains the card's acceptance for M5 to M8
  and their 15 parts (all four written parts; three checks; five to ten asked questions, a
  source on every passage, a revision, unique asked ids across the whole Atlas). The
  browser test's comment on the unwritten slots now says ATLAS-6 writes M9 to M12.
- **Documents:** the map's README and the written folder's README (M1 to M8 written, ATLAS-6
  writes M9 to M12) and `tests/TEST_DOCUMENTATION.md`.
- **Two table headers** that held a question mark are quoted, as that README asks (Python's YAML
  reader refuses an unquoted one).
- **No BACKLOG entry.** Every finding was a wording fix; the one fact that matters for money
  (no company size reaches the stop) is FIX-041's card, and B-169 and B-158 already hold the
  others the text cites. The checkers also found that the scorecard and advice routes have no
  screen that calls them (the scorecard reaches people through the inbox's Weekly tab): not a
  fault, written into the answer.

## Not done, and limits

- No change to the map's trees or the page's code or stylesheet; no new control, motion or
  colour.
- The writing cites no production count, so it can go out of date only with the code: the
  build and a test stop on a renamed file, function, setting or job. A sentence whose
  behaviour changes under an unchanged name is not caught.
- The 26 passages rewritten after the third pass were not checked again.
- Not checked: Firefox, Safari, a real touch screen, a screen reader, GitHub's runner (CI is
  read after the push).

## Tests and guards

- **Atlas tests (through the memory guard):** logic **43 of 43**, the browser file with it,
  72 of 72 in all. The first guarded run failed one logic test (the committed page was built
  before two table headers were quoted); the page was rebuilt and the run repeated clean.
  Peak anon 1,290 MB.
- **Guards, all exit 0:** broad-except (132 grandfathered), deletions (44 listed), watches
  (54 open), the map matches the code, KT docs (no errors); `archive_done_tasks.py --check`
  had nothing left to move.
- **Full suite through the memory guard** (18:39 to 19:01 IST, on tree `9a6973b`: all the work
  and records staged; only this receipt and a trim of HANDOFF.md's first bullet, to stay within
  its 8 KB, changed after it): **PASS**. Main step **9,155 passed,
  5 skipped, 1 expected failure** (peak anon 1,221 MB); browser step **62 passed** (peak
  1,871 MB, in the 3D map's browser test); 0 failed; no process left running. Anon 819 MB at the start,
  790 MB after. The box check read "nothing new" before and after.
- **UI-CHECKLIST:** the story adds text only: no new control, motion or colour. The existing
  tests that open every written chapter at 320 px in wider letters, with answers and sources
  opened, now cover M1 to M8 and pass.

## Screenshots

Two phone screenshots (390 px, twice the pixels), sent to the owner's app: **M5.2's worked
example** (the six verdicts of one holding, run on the real advisor) and **M6.3's** (entry band
and invalidation level). They are kept in the ignored `analysis_data/atlas-5/shots/`. No console
error (the browser tests check it).

## Manifest

Base **`0f85ec2`**. One commit holds the work and these records (AGENTS.md step 4).

- **New:** `tools/architecture_map/model/curated/atlas/{M5,M6,M7,M8}.yaml`, this receipt.
- **Changed:** `docs/architecture-map/{atlas.html (generated),README.md}`,
  `tools/architecture_map/model/curated/atlas/README.md`,
  `tests/frontend/{atlas,atlas_logic}.test.mjs`, `tests/TEST_DOCUMENTATION.md`.
- **Planning records:** `docs/planning/PI-2026-09/{HANDOFF.md,HANDOFF-archive.md,STATE.json,STATE-tasks-archive.json}`.

**Diff digest** (sha256 of `git diff --cached --binary 0f85ec2` without this receipt):
`f0f7c2c56fbf557193605c47b0c6860aad0719ee8315c2f39aae8743a2153b30`.

## Production

Not deployed by this story and nothing for the app to run: developer documentation only. No
watch (`production_verification`: not applicable). The commit waits with the others for the
next push window (3 Dec 00:10 IST); CI is then read with `scripts/ci/check_github_ci.py`.
