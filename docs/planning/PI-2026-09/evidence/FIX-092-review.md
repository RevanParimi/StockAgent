# FIX-092: fresh-session review (begun, no verdict yet)

**Status, 27 Dec 2026:** autopilot `1227-0557-p38` (Opus 5.6 at xhigh), a session that built none of it, read the whole change, measured the rule on four months nobody had read, ran its own cases on a
scratch copy, and stopped at the context budget. **No verdict:** the merge with FIX-082, the related tests, the reviewer's planted faults, the guards and the proof have not run. Nothing found so far
blocks the story. The next reviewer (not the builders, `1226-1614-p10`, `1226-1624-p11` and `1226-1704-p12`) reads the diff again; these notes are leads, not findings.

## Read

- `git diff 7eeb8688..story/FIX-092` (`fe517257`), 28 files: all of it but `model.json` and the two generated pages. The digest was not recomputed.
- What it stands on: `recent_negative_events`, `exit_evidence`, `EvidenceReader`, `_yf_info`, `announcement_items`, `board_meeting_items`, and every reader of the two event lists and of the event store.
- **It only takes away.** What sells after it is part of what the label alone sold before, so a wrong name is never worse than today; what it can add is a missed sale. The gaps it writes are only recorded.
- The four older test files changed only their bad filing's sentence, and the assertion that quotes it.

## Measured on months the builders did not read

NSE's list of 1 Jan to 30 Apr 2026: 52,739 filings, no day failed (`analysis_data/fix092/rev/unseen.jsonl`). Every distinct filing the rule names was read (insolvency: one for each company), and the near misses.

| Kind | Named | Wrong |
|---|---|---|
| Chief executive | 35 (31 companies) | **1**: BSOFT, "Chief Executive Officer Rest of the World & Global Head ..., a SMP of the Company" |
| Auditor | 15 (10) | 0 |
| Rating cut | 0 | |
| Shares sold | 25 (12) | **1**: EUROPRATIK, whose name holds "Sales"; no figure, so it sells nothing and gives a false gap |
| Default | 17 (12) | 0 |
| Insolvency | 77 (16) | 0 |

Near misses: 27 chief, 14 auditor, 2 sale, 0 rating. None names a resignation the rule should have taken.

## Own cases (`rev/test_rr_fix092.py`), run on a copy of `fe517257`: 5 passed

- **Session by session through the real pipeline, autopilot and an event store on disk,** all filed on session 2 (7 Oct): an auditor's resignation, a managing director's filed twice, and a sale of 3% by
  count each sell on 19 Oct, session 10, and on no day before. The 0.20% gift, a personnel head's resignation and a sale with no share count are kept, the last with its gap. On FIX-082's code alone
  (`c07d12a1`) both of these cases fail: everything sells.
- **6,000 random lists of real unseen filings:** each event sells or is watched, none is lost; disclosures always count, news never.
- A bonus already booked on the holding leaves the size unknown. The slowest made-up text takes 29 ms.

## Leads

| # | Lead | Proposed |
|---|---|---|
| 1 | BSOFT above: `_SENIOR_ONLY` knows "senior management", not "SMP", and "Rest of the World" is no known region word. A real filing; it would sell if the model calls it high and negative | Medium: a card (next free number FIX-095), with 2 to 4 |
| 2 | `_same` also accepts a named company whose name contains the filer's: "Shalby Limited ... Chief Executive Officer of Shalby Medtech Limited" reads as `chief` when the word "subsidiary" is missing. Made up; no filing of the builders' eight months has it | In that card: a longer name is another company |
| 3 | The rule reads the first 600 characters; the builders' scans read whole texts. 6 of 181,786 filings read differently. BCONCEPTS (12 May) loses "inter se transfer": now a gap, but cut about 60 characters later its 13.01% would sell | In that card: keep more text for the rule, but read AIAENG, 20 Apr, first: its whole text names `chief`, and the resignation in it looks like another director's |
| 4 | "Sales" in a company's name counts as a sale (EUROPRATIK) | In that card |
| 5 | The design says a watched filing is read by "the next analysis". For a held stock that is the forecast of the 1st or a re-forecast: a held idea is never re-dived (B-162). The forecast reads the company's newest 10 filings; of 1,449 orders filed, 168 (12%) had 10 newer ones by the next 1st; the median wait is 13 days | Low: BACKLOG, next free number B-388, and one clause in TECHNICAL_DESIGN. This also answers the receipt's first question |
| 6 | "Cessation of ... Managing Director" (NSE's subject, 17 or so in the four months) gives no reason and is watched. Right, but the design does not say so | One clause in the design, or the card |

## Ready to run, not run whole

`SESSION=<session link> bash analysis_data/fix092/rev/go092.sh` (git-ignored, on this box), with no suite or push running. Checked: its syntax, the trial merge (conflicts only in the four generated map files
and the design's "Code inspected" line, which it settles), and that each of the 14 planted faults finds its line. It takes `story/FIX-082` and `main` in, sets the revision, makes the map and both pages
again, commits, then runs the cases above, the related tests, `mut2.py`, the eight guards and the proof, and returns the checkout to `main`.

**Then:** a test for any planted fault the story's file misses; the verdict here; the card and the entry; the full suite on the final commit (`autopilot.sh suite start`), which covers FIX-082 too; on a pass,
one merge for both ([FIX-082's resume file](FIX-082-resume.md), steps 2 and 3).
