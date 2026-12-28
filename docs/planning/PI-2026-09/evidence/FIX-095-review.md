# FIX-095: fresh-session review

**Verdict: accepted at `bcfb59ce` (`story/FIX-095`), and the one condition was met: the full suite passed (bcfb59ce, 12,732 and 62 passed); merged as `50a79a05`**. Fresh session, neither builder: autopilot `1227-2009-p26`, Opus 5.6 at xhigh, 27 and 28 Dec 2026 (a usage limit cut the night out of it). Lane: decision path (what is sold).

## Input

`git diff a18deb17..3e9a1009` (core and tests: sha256 `1d8a5d85…ff82e`, as the receipt says), 10 files, two of them product files. `story/FIX-091` (`a18deb17`, so FIX-083 to 091 and 094) is in it, and `main` has no newer code. Read in full: the diff but the generated files, `sale_kinds.py`, the classifier, `what_sells` and
`exit_evidence`, the events API, and every reader of an event's text (only the exit rule reads it; the API and the store pass it on, and nothing cuts it). Added by the review, `0f4640d8` and `bcfb59ce`: 45 test cases and one line of the testing guide (07-AN, a region's chief executive). No product code, map or page changed.

## Contract, and what was traced

- **From NSE's text to the verdict:** the story's own test sends the six real filings through the feed's classifier, the exit rule and the advisor. SKYGOLD, both PUNJLLOYD and SITINET sell; BCONCEPTS and AIAENG are kept, with no gap. The model is shown what the store keeps.
- **The year, compared again** (`own1.py`, written without the builder's script): 181,786 filings, old rule at 600 characters against new at 4,000. The same six read differently, each rightly.
- **Each changed pattern alone, over all the year's text, whatever the filing would do** (`own1.py`, `own2.py`): a full stop with no space after it cuts 912 more places, and, read one by one, all are the end of a sentence but "Matrimony.Com", "Sdn.Bhd" and a few web addresses; the year rule takes out three numbers, all of them years,
  and no count; "Sales" is a name only at Euro Pratik; seven regions' heads are known, all seven rightly. 189 pairs of a filer and a named company are judged differently: subsidiaries (NTPC Renewable Energy, Tata Steel Colors), or the filer's own name behind "under" or "between", where nobody leaves and nothing is sold.
- **Every company that filed, 2,497 of them, by its own name** (`names.py`): "Managing Director of" a longer-named company was taken for the filer's own at 2,478 of them before and at 23 now; "Promoter Stake Sale in" one at 2,481 before and 41 now. The company's own chief still sells at all but three, the same three as before, and its own share sale at all but two.
- **20,000 random dates and counts** in 16 ways of writing them, years from 1956 to 2026: no date is read as a count, no count is lost.
- The slowest made-up text of 4,000 characters takes 0.3 s; one like a real filing, 3 ms.

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Low, as before this story | A company with "of" in its name (18 of 2,497: Power Grid Corporation of India, SAIL, CONCOR), or one that starts with a digit or a small letter (10: 360 ONE, 3M India), still takes a longer-named company's promoter sale for its own; the ten also its chief's resignation | [BACKLOG](../BACKLOG.md) B-398 |
| Low, new | "The Company is a subsidiary of the Corporate Debtor", under NSE's insolvency subject, now reads as the company's own insolvency. None in the year | B-398 |
| Low, new | Four wordings that sold before are now only watched: "of the Promoters Hazel Infra Limited" (a capital after "the"), "Hotels Co. Ltd" for "Hotels Company Limited", "Sri.Ramesh", "Stake in Matrimony.Com Limited". None in the year; a watched filing is read by the next analysis | B-398 |
| Low, as before | "CEO & MD, India", "(US)" and "Americas 2 Strategic Market Unit" (Wipro's own words, in an appointment) are the company's chief; "the Company's associate, Y Limited" is the company in a rating cut; "AWL Agri Business" is a division; "ESOP 2021 shares" is a count | B-398 |
| Test | 25 of the reviewer's 28 planted faults were missed by the story's own files. The code was right in each place | 45 cases added; all 28 are caught now |

None is medium: each needs its odd wording and the model's "high" and "negative" too, and no filing of the year has one.

## Commands and results

- `mut_rv.py`: 27 of the 28 faults caught on `0f4640d8`; the last was written wrongly (it let any word stand before the filer's name). Both forms of it are caught on `bcfb59ce`. `analysis_data/fix095/mut.py`: all 62 of the builder's caught.
- On `bcfb59ce`: the story's file and FIX-092's, 256 passed (149 are the story's). On `0f4640d8`, with six files of the feed, the exit rule, the cases, the second book and the plain reasons: 939 passed.
- `autopilot.sh proof a18deb17..story/FIX-095`: "proven FIX-095: fails without the fix (1 failed, 100 passed), passes with it (256 passed)"; 0 not proven.
- Light guards on `0f4640d8` (only tests changed after it): the map's check, the documents' check and the broad-except guard pass.
- Taken from the builder's run on `3e9a1009`, not run again, since only tests and one line of a guide changed: the 65 files around the change (3,441 passed), the map's browser runs, the eight guards.
- **Not finished:** the full suite, which is the condition; it runs on `bcfb59ce` in its clean copy since 28 Dec, 07:10 IST. Production was not read.

## Acceptance

- Cases 1, 2, 3 and 5 are watched with no gap, case 6 is watched with its gap, SKYGOLD's text sells: met.
- The year's list before and after, with every filing that reads differently named: met, and worked out twice.
- The card's care: AIAENG stays watched, PUNJLLOYD's two still sell, the filer's name in part still matches, TECHNICAL_DESIGN tells of "Cessation": met.

## Production verification

Pending, once merged and deployed: watch `FIX-095-W1` (`analysis_data/fix095/rev/acc095.py` writes the records).
