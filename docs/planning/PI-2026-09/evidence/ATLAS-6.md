# ATLAS-6 — receipt: the Atlas's writing for M9 to M12

Lane: **light** (a developer documentation page under `docs/architecture-map`, its curated
text, its test files and planning records; nothing the app runs, ships or reads; no buy, sell,
size or grade, no ledger arithmetic and no one's access to account data). **Accepted without a
fresh-session review.** Card: [ATLAS-6](../stories/ATLAS-6.md). Profit-path step: none directly;
it makes the system learnable.

## Phase (3 Dec 2026)

Autopilot `1203-0537-p1`, code-server, from 05:37 IST; **Sonnet 5.5 built; an Opus subagent
(xhigh) checked the writing, then re-checked what was rewritten** (the card; owner, 24 Nov). Base **`125b673`**, equal to
`origin/main` at the start (the runner had pushed it at 05:36). Its deploy (`acbb48f2`) read
SUCCESS, `/health` 200 at 05:45 IST, and CI run 47000559473 read **green**. The box check read
"nothing new". No production read beyond that deploy status and `/health`; no write, variable,
flag or job; no model, search or other paid call by the product; no download.

## What was written

Four files in `tools/architecture_map/model/curated/atlas/` (`M9.yaml` to `M12.yaml`): **22
chapters** (M9 to M12 and their 18 parts), each with why it exists, a worked example, three
questions to check yourself and **five or more asked questions** (116 in all, 124 passages),
each answer cited to a function, a setting, a job or a section of the technical design. The
page was rebuilt: **all 12 modules and 52 parts are now written**. Production values come only
from KT section 1; the deep dives' measured production figures were not copied.

| Module | Chapters | Asked questions |
|---|---|---|
| M9 Delivery (M9 and M9.1 to M9.5) | 6 | 33 |
| M10 Interface (M10 and M10.1 to M10.4) | 5 | 26 |
| M11 Measurement (M11 and M11.1 to M11.4) | 5 | 27 |
| M12 Operations (M12 and M12.1 to M12.5) | 6 | 30 |

**The worked examples** use made-up accounts, stocks, prices, balances and files, and ran the
real code in a clean `git archive` copy of the repository (no `.env`, no `data/`), with socket
connections made to raise and delivery stubbed, from the session's scratch folder:

| Chapters | Run |
|---|---|
| M9 to M9.5 | the outbox dispatcher (queued, retried, dead), the morning brief's assembly and company items, the weekly review's headline, the index watch, the alert log |
| M10 to M10.2, M10.4 | the real app through its test client: sign-up and sign-in, five routes against four kinds of caller, four paths that are not routes, three chat turns with stand-ins for the model and a price tool |
| M10.3 | the real service worker in Node: which requests are answered from the network or the cache |
| M11, M11.1 | `grade_advice_lane` on three made-up calls (6, then 0, then 3 grades); `build_report` on 40 right advice and 60 wrong switch rows (blend: below coin flip) |
| M11.2 to M11.4 | `classify_direction` over a made-up week; `conviction_check` over three monthly looks; `form` and `verdict` of the shadow shelves |
| M12, M12.5 | `configure_logging`: an ordinary error reaches both stores, a crashed thread neither; `mask` |
| M12.1 to M12.4 | `evaluate` day by day (the lapse gap, B-200); the error backlog's grouping and states; the model-failure streak twice in a day; balance judgements; `run_backup_job` twice on made-up data |

## The Opus check of the writing

Read-only; no production, network or test suite; under 100 threads and processes (the box
allows 1,000). It judged every `why` line, example, step, table cell, `after` line, check
question and asked passage and note of the 22 chapters, and the rest of the diff.

| Pass | Scope | Result | Verdict |
|---|---|---|---|
| 1 | all 22 chapters (251 items) and the diff | 34 findings: 3 wrong, 9 misleading, 3 wrong sources, 19 small | accept after fixes |
| 2 | the rewritten text only | all 34 hold; no new wrong statement; 7 small points and 1 optional | accept after fixes |

All findings were **fixed**, mostly in the checker's own words, after the main ones were
confirmed in the code. **The 8 small fixes after pass 2 were not checked a third time** (a
limit, below). What changed in the writing, in short: opening a page is fetched from the
network, not served from the cache (the other files are); an unknown path answers 200 only to
a GET; **adding a holding or a watched stock also spends model money, with no daily limit for a
member**; the backup rotation holds back the newest passing and newest whole archive (the
example had named the older one); a failed brief note is left out, not replaced; delivery
switched off still sends the Sunday heartbeat, the monthly email and rows already queued;
nothing reads the IPO grades; a few jobs do have a check that they ran; the owner-notice list
was incomplete.

The checker reproduced the numbers of the M10, M11, M11.1 to M11.4, M12.1 to M12.3 and M12.5
examples, the corrected M8 answer and B-200. The `checked` lines now name the check; **M5 to M8
still said "the Opus check follows"**, though ATLAS-5's three passes had checked them, and say
so now. On the tests: the new ATLAS-6 test checks the card's acceptance on the built page; an
assertion on an unwritten part's four empty slots was added at its suggestion.

## Changes besides the writing

- **Two wrong sentences in the map** (found while writing; both curated YAML; the model, the
  trees and both built pages regenerated):
  `M10-interface.yaml` said the machine routes are open while `SCHEDULER_KEY` is unset, which
  describes `check_scheduler_key`, a function with no caller (B-185: with the key unset nothing
  matches), and the part's `code:` list now names `get_current_user_or_machine` in its place;
  `M12-operations.yaml` said a lapsed entry warns "every 7 days", where the first critical comes
  seven days or more after the last notice. `M8.yaml`'s IPO-gate answer, written by ATLAS-5,
  now gives that entry's real days (warnings from 26 Dec, critical from 7 Jan).
- **New BACKLOG B-200:** a lapsed watchdog deadline is silent for up to six days. Reproduced
  offline; no code changed. It matters for the IPO verdict gate of 31 Dec.
- **Tests:** `tests/frontend/atlas_logic.test.mjs` gains the card's acceptance for M9 to M12
  and their 18 parts. `tests/frontend/atlas.test.mjs` loses its check of a chapter nothing is
  written for (there is none now, as its own message asked); empty slots are still tested by
  the made-up fixture of "written parts are drawn".
- **Documents:** the map's README, the written folder's README and
  `tests/TEST_DOCUMENTATION.md`.

## Not done, and limits

- No change to the page's code or stylesheet; no new control, motion or colour.
- The writing cites no production count, so it can go out of date only with the code: the
  build and a test stop on a renamed file, function, setting or job. A sentence whose
  behaviour changes under an unchanged name is not caught.
- The 8 small fixes after the second Opus pass were not checked again.
- The brief's narration check passes an instruction such as "You should buy more today": said
  as a limit in M9.1's answer; no separate backlog entry.
- Not checked: Firefox, Safari, a real touch screen, a screen reader.

## Tests and guards

- **Atlas tests (through the memory guard):** logic and browser files **73 of 73** (peak anon
  1,357 MB), on the Atlas page before pass 2's small fixes; the full suite below ran them on
  the final page.
- **Guards, all exit 0:** broad-except (132 grandfathered), deletions (44 listed), watches
  (54 open), the map matches the code, KT docs (no errors), `archive_done_tasks.py --check`.
- **First full run (06:21 to 06:43 IST) failed one test.** Main step 9,155 passed, 5 skipped,
  1 xfailed; browser step 61 passed, **1 failed** (`test_architecture_map_browser_suite`, "the
  page shows the model as it is now"). **My miss:** after correcting the two map sentences I
  regenerated the model and rebuilt the Atlas, but not the other page built from the model, the
  3D map `docs/architecture-map/index.html`. Rebuilt; its embedded model differs from
  `125b673`'s page only in the two sentences, the M10.2 code entry, one file's line count and
  the build stamp.
- **Full suite through the memory guard, on the final tree** (`0c461afc`, 06:45 to 07:06 IST):
  **PASS**. Main step 9,155 passed, 5 skipped, 1 xfailed (7 min 9 s, peak anon 1,275 MB);
  browser step 62 passed (14 min 5 s, peak anon 1,746 MB); no process left behind; anon 848 MB
  before, 815 MB after; the box check read "nothing new" before and after. After it, only this
  receipt and the time in STATE's `next_phase` changed.
- **UI-CHECKLIST:** the story adds text only: no new control, motion or colour. The tests that
  open every written chapter at 320 px in wider letters, answers and sources opened, now cover
  all 12 modules.

## Screenshots

Two phone screenshots (390 px, twice the pixels), sent to the owner's app: **M11.1's worked
example** (three made-up calls graded) and **M12.1's** (a deadline passes, B-200). Kept in the
ignored `analysis_data/atlas-6/shots/`; no console error.

## Manifest

Base **`125b673`**. One commit holds the work and these records (AGENTS.md step 4).

- **New:** `tools/architecture_map/model/curated/atlas/{M9,M10,M11,M12}.yaml`, this receipt.
- **Changed:** `tools/architecture_map/model/curated/atlas/{M5,M6,M7,M8}.yaml` (the `checked`
  line; in M8 also the IPO-gate answer), `curated/atlas/README.md`,
  `curated/modules/{M10-interface,M12-operations}.yaml`,
  `docs/architecture-map/{atlas.html,index.html,model.json,TREES.md}` (generated) and `README.md`,
  `tests/frontend/{atlas,atlas_logic}.test.mjs`, `tests/TEST_DOCUMENTATION.md`.
- **Planning records:**
  `docs/planning/PI-2026-09/{BACKLOG.md,HANDOFF.md,HANDOFF-archive.md,STATE.json,STATE-tasks-archive.json}`.

**Diff digest** (sha256 of `git diff --cached --binary 125b673` without this receipt):
`62d5aac402bf4c60172469b05406b80822c03fa94a4e8cc1c4b089b86673f498`.

## Production

Not deployed by this story and nothing for the app to run: developer documentation only. No
watch (`production_verification`: not applicable). The commit waits for the next push window
(4 Dec 00:10 IST); CI is then read with `scripts/ci/check_github_ci.py`.
