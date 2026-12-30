# PR-021 — fresh-session review

Story: [PR-021](../stories/PR-021.md) · implementation receipt: [PR-021](PR-021-implementation.md) · lane: decision path (it feeds the analysis later;
now the store, the dated reader and a shadow block). **Fresh session:** autopilot `1230-0139-p10`, Opus 5.6, 30 Dec 2026; it built none of the story.
**Verdict: accepted at `a04edf09`, on the condition that the full suite passes on that commit** (it runs in the clean copy since 01:46 IST).

## Input

- `story/PR-021`: the builder's `95edfead`, then `main` (`7a339362`) merged in by this review as `a04edf09`: no conflict. Outside planning records the merge
  changes only `config/milestones.yaml` (six watches that main closed). The map and the watch guard pass on it.
- `git diff 7a339362 a04edf09 | sha256sum` = `5aae8406bb1cf226…`. The whole diff was read: five modules, the changes to existing files, three test files,
  documents, the map's written parts, settings and the watch.

## Contract checked, with examples of the reviewer's own

| Question | How | Result |
|---|---|---|
| Can a date be too early? | NSE's saved lists: the 1,044 rows of the old list that name a document, 322 of the new, and 1,234 filings of one market week | no row's chosen time is before NSE's own filing time; all 68 revisions of the week carry only their own, later time |
| Is operating profit right? | read again with regular expressions, from the other side of the statement (profit before exceptional items and tax, less other income, plus finance cost and depreciation) | 89 of 89 Ind-AS columns agree |
| Is a quarter ever something else? | the real job, live and read-only, on 10 companies outside the builder's sample (TCS, M&M, BAJAJ-AUTO, RELIANCE, SBIN, ZOMATO, COFORGE, CDSL, IDEA, VEDL), then four stored quarters against the stored year | net profit: 61 of 61 years within 1%; sales 59 of 61; no document gave one quarter twice |
| Does NSE stand the first fill? | the same run | 318 filings, 0 failed, 26 to 39 s a company; 22 to 35 quarters and 5 to 9 years each; block 1,614 to 2,013 characters |
| A renamed company | ZOMATO, live | asked and filed as ETERNAL, 22 quarters |
| Do the tests catch faults? | ten faults of the reviewer's own (dates, bases, Yahoo's day, the block read at the run's end, the old code, the guest lane, a finance cost left out, …) | 10 of 10 caught |
| Can it change an analysis? | read: queued after the analyst returned, one daemon thread, bounded queue, nothing in the product reads the store or the log | no; the prompt test compares bytes |
| Does the rollback work? | the setting read with `REPORTED_FINANCIALS_ENABLED` false, true and empty | off, on, on |

Where sales miss the year by over 5% (M&M 2021, VEDL 2026), net profit still adds up. That fits a filer showing a sold or demerged business apart in the
later filing (inference; the filings' notes were not read). The rows are what was filed.

## Findings

| # | Severity | Where | What | Disposition |
|---|---|---|---|---|
| 1 | low | `filings.py` `parse_filing`, `store.py` `as_known_on` | When a filing's year-to-date column carries the quarter's own dates, its nine-month figures are taken as the quarter's (reproduced: sales 100 filed, 300 answered). Not seen in 402 real filings | B-409 |
| 2 | low | `shadow.py` `to_read` | Only the basis read today is ever asked for. A company that began consolidated accounts lately has no figures for the years before, though it filed standalone ones | B-410 |
| 3 | low | the block | A demerger shows as a fall in sales between two quarters (VEDL, 39,868 to 23,369 crore) with nothing beside it to say so | B-410 |

None critical, high or medium: nothing reads the block or the store, so none can move a buy, sell, size or grade today.

## Commands and results

- Focused, through the guard, on `95edfead`: the three story files and the sector benchmark's, 160 passed.
- `autopilot.sh proof main..story/PR-021` on `a04edf09`: proven (fails without the change, 160 pass with it).
- Guards: map, watches, KT documents, broad except, resume files, HANDOFF size: pass.
- Full suite: passed on `95edfead` (12,956 and 59, 30 Dec 01:26); on `a04edf09` it runs now.
- The reviewer's scripts: `analysis_data/pr021/review/` (this box only).
- **Not exercised:** the first Saturday's fill of about 45 companies beside the dives, and a full live fill of an insurer or an NBFC (the live run was stopped
  before them; their formats were read from saved filings). `PR-021-W1` reads the first.

## Acceptance checklist

- Nothing published after D in an answer for D: yes (the invariant test changes the future, and the reviewer's date check above).
- A restated figure is a new row and the old one is kept: yes. A figure not given is named, nothing imputed: yes.
- Coverage is reported: yes, `store.coverage()`; the watch reads it. Living documents: yes, KT 3 and 4, testing guide 02-X, M2, M11, M12, the map.
- The analysis reads the block: not in this story (100 graded ideas first).

## Before the merge: main had moved (autopilot 1230-0231-p12, Opus 5.6, 30 Dec 2026, from 02:31 IST)

- The suite passed on `a04edf09` (12,956 and 59, ended 02:18). After it, OPS-008 changed one file outside the records on `main`: `config/milestones.yaml`,
  8 closed watches taken out. By the rule below, `main` (`130dd50e`) was merged in: `ebae46c5`, no conflict.
- The story's own diff did not change: outside `docs/planning`, `git diff main` without its line numbers has the same digest before and after the merge
  (`636a37588f7b5f06…`). So the review above still holds.
- The map was made again (`0088df03`): only the commit named in it moved. Guards (map, watches, resume files, HANDOFF size, KT documents, broad except) and
  `proof main..story/PR-021` pass.
- The full suite runs on `0088df03` in the clean copy since 02:33. **No result yet.**

## At the merge (the session that takes it up)

1. `autopilot.sh suite result 0088df03`: exit 0. `git diff --name-only 0088df03...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists nothing; else merge
   main in, make the map again and run the suite on that commit.
2. Merge `--no-ff`. In `config/milestones.yaml` set `PR-021-W1`'s `since` to the day of the deploy, if it is not 30 Dec.
3. Status `done`, `production_verification` pending on `PR-021-W1`; delete `PR-021-resume.md`; `archive_done_tasks.py`; HANDOFF's entry to the archive.
4. Live before the discovery run of Sat 2 Jan 2027, 12:30, for the watch's first look on 17 Jan (two Saturdays); else move its dates.

## After the failed suite (autopilot 1230-0311-p19, 30 Dec 2026)

The suite on `0088df03` failed on one browser case, a read before its answer (inferred: [FIX-102](FIX-102.md)). FIX-102, tests only, is on this branch as
`35491096`; the story's own diff is unchanged, so the review holds. At the merge read `35491096` for `0088df03`.

## Main had moved again (autopilot 1230-2012-p4, Opus 5.6, 30 Dec 2026, from 20:13 IST)

- The suite passed on `35491096` (12,960 and 59, ended 04:31). Since it, `main` changed `tests/hermetic.py` and its test (FIX-103) and
  `config/milestones.yaml` (`B-103-W1` closed). So `main` (`09279d1e`) was merged in: `46170b07`, no conflict.
- `975f4b17`: the map made again (only the commit named in it moved), and `PR-021-W1`'s `since` set to 31 Dec, the day the deploy can be. Outside `docs/`
  and the `.md` files the story's changed lines are the same as before but for that date, so the review above still holds.
- The four guards and `proof main..story/PR-021` pass; 731 tests of what the merge touches (watches, the hermetic boundary, FIX-102) pass.
- The full suite runs on `975f4b17` in the clean copy since 20:15. **No result yet.** At the merge read `975f4b17` for `0088df03`; step 2's date is set.

## Merged (autopilot 1230-2051-p6, Opus 5.6, 30 Dec 2026, 20:55 IST)

- `autopilot.sh suite result 975f4b17`: exit 0, 12,961 passed, 5 skipped, 1 expected failure, and 59 browser tests (20:15 to 20:48 IST).
- `git diff --name-only 975f4b17...main` without documents: nothing. Merged `--no-ff` as `8173d67d`, no conflict; outside `docs/planning` its tree is
  `975f4b17`'s, file for file.
- Status `done`. In production: not yet; it goes with the push after 7a7e14d's, at the earliest Thu 31 Dec 00:10. `PR-021-W1` reads it.
