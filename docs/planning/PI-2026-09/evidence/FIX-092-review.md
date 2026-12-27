# FIX-092: fresh-session review

**Verdict: accepted at `6307dda3`, and the one condition was met: the full suite passed on that commit (12,135 and 62 passed); merged as `1ab943da`** (started in its clean copy on 27 Dec 2026, 06:16 IST). It covers FIX-082 too, which this commit holds (`c07d12a1`).
No finding blocks it: the tests that were missing were added in this review, and the misread words, medium, are the card
[FIX-095](../stories/FIX-095.md). Reviewed by autopilot `1227-0606-p39` (Opus 5.6 at xhigh), a **fresh session** that built none of it. An earlier fresh review (`1227-0557-p38`) was cut off before its
verdict; this one read the change again, ran the checks that one had written, and tested its leads. Lane: decision path (what is sold).

**Closed** as the next lines ask: `autopilot.sh suite result 6307dda3`; the steps are in the resume file, `FIX-092-resume.md`. On anything but a pass: read why; a change to the story is a new commit, a new suite and a
look at that change by a session that did not make it.

## Input verified

- The story as built: `git diff 7eeb8688..fe517257`, 28 files, +1,116 −92.
- `story/FIX-082` and `main` were merged in as `b7875563`; only the map's generated files and the design's "Code inspected" line conflicted, and the map and both pages were made again. The story's product
  lines are the same before and after (compared by hash). `6307dda3` adds this review's tests, ten cases, and changes no product code.
- Read in full: the diff but the generated files; `recent_negative_events`, `case_broken_reasons`, `announcement_items`, `action_record`; the list of every reader of stored events and of the two event
  lists. Not read: `model.json` and the two pages; their generator and guards were run.
- **It only takes away.** Whatever sells after it also sold on the label alone, so a misread word is never worse than today. What it can add is a missed sale. The gaps it writes are only recorded.

## What was checked, and how

Scripts and output, git-ignored: `analysis_data/fix092/rev/`.

- **A holding's first weeks, day by day,** through the real pipeline, autopilot, ledger and an event store on disk; everything is filed on session 2. An auditor's resignation, a managing director's filed twice
  and a sale of 3% given as a count each sell on session 10 (19 Oct) and on no day before. The 0.20% gift, a personnel head's resignation and a sale with no share count are kept, the last with its gap. On
  FIX-082's code alone these cases fail: everything sells.
- **6,000 random lists of real filings:** each event sells or is watched, none is lost; a disclosure typed by rule always counts, news never.
- **NSE's whole list for 2026 to 25 Dec, 181,786 filings;** the builders had not read January to April, 52,739 of them. There the rule names, for each distinct filing (p38 read them all): chief executive 35, 1 wrong
  (BSOFT); auditor 15, 0 wrong; shares sold 25, 1 wrong and harmless (EUROPRATIK, no figure); default 17 and insolvency 77, 0 wrong; no rating cut. This session read every distinct share sale of the year with
  its figure, every named filing that mentions a subsidiary, and the six that read differently when not cut at 600 characters.
- **Planted faults:** 14 of the reviewer's own. The story's file missed **10**; the code was right in each place, but nothing guarded it. After the ten new cases it misses 0 of the 14 and 0 of the builder's 45.
- The slowest made-up text takes 10 ms, a real filing 0.2 ms.

## The builder's questions

- **Bad results, orders and penalties are only watched: right.** The card asks for it, and their text gives no size. The wait for "the next analysis" can be weeks: B-388.
- **A chief executive's death, and one filed as "senior management" only, are watched: right** for the first; the second is right in the words read, and "SMP" is missing (FIX-095).
- **Words fitted to the months they were counted on:** answered by the four unread months above.

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Medium | `core/events/sale_kinds.py`: a region's chief executive (BSOFT, 30 Mar 2026), another company whose name contains the filer's, and "the Company's subsidiary" are read as the company's own; it would sell if the model also says high and negative. 1 real filing in the year; two are made up | Card [FIX-095](../stories/FIX-095.md), cases 1 to 3 |
| Medium | `tests/unit/test_announcement_kinds_fix092.py` missed 10 of 14 planted faults: a sale filed in the first days not sized, a bonus only the holding knows, a split NSE words unreadably, a watched resignation hiding the managing director's, and six more | Closed here, `6307dda3` |
| Low | The text is cut at 600 characters: 6 of 181,786 filings read differently (SKYGOLD's auditor is missed). A company's name with "Sales" in it, or a year before "shares", is read as a sale or a count | FIX-095, cases 4 to 6 |
| Low | A watched filing waits for the forecast of the 1st, and 12% of orders are no longer among the 10 filings that one reads | [BACKLOG](../BACKLOG.md) B-388 |

## Commands and results

`bash analysis_data/fix092/rev/go092.sh`, 06:07 to 06:10 IST, on `b7875563`: own cases 5 passed; the story's file with the exit rule's, FIX-082's, the second book's and the plain reasons' 829 passed; the
investment case's, events', brief's, FIX-075's, FIX-077's, FIX-081's and the map's 529 passed; the eight guards pass. On `6307dda3`: the story's file 107 passed, the map check and the broad-except guard
pass, both sets of planted faults caught; proof of `main..story/FIX-092`: "2 fix(es) … 0 not proven" (FIX-092 fails without the fix, 389 passed with it).

**Not exercised in this review:** the full suite (it passed later, above); production (the builder's read of the 23 stored filings stands); the PDFs behind the filings, which nothing reads.

## Production verification (once live)

Watch `FIX-092-W1`, read-only, first look Sun 31 Jan 2027, deadline Wed 31 Mar 2027 (23 high negative filings were stored by 26 Dec): the first announcement stored high and negative after the deploy keeps
NSE's `text`; if a book holds the stock, its id is in `exit_shadow.jsonl` under `event_ids` when its words name a thing to sell on, else under `watch_event_ids`. No holding is sold with `case_broken` on an
announcement whose words name none. Fail: a FIX card.
