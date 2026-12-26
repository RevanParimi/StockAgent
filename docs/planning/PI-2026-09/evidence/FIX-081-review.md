# FIX-081: fresh-session review (begun, no verdict yet)

**Status, 27 Dec 2026 04:28 IST:** autopilot `1227-0424-p34` (Opus 5.6), a session that built none of it, read the whole change and stopped at the context budget. **No verdict:** none of its
checks has run, because FIX-093's full suite held the box. By reading alone, nothing that blocks the story was found. The next reviewer (not the builder, `1225-1749-p18` and
`1226-1514-p8`) reads the diff again; these notes are leads, not findings.

## Read

- `git diff fbaf6656..story/FIX-081` (`b57e236c`): 10 files, +145 −13, sha256 `5cf15e2e…`, as the receipt says. All of it but `model.json` and the two generated pages.
- `disclosures.py` (insider, Regulation 29 and 31, ownership), the feed's call of it, and every reader of an event's direction: `recent_negative_events`, `exit_evidence`,
  `case_broken_reasons`, `review_pillars`, the case's input bundle, the brief's lines and case clause, `plain_words`. Each acts on "negative" only, so a neutral transfer neither sells nor
  challenges a case. No product code reads `facts` of such an event.
- The builder's rows of the year, counted again by a script of my own: 5,288 filings, one spelling ("Inter-se transfer", 526 rows), 499 of them promoters' (169 sales, 230 purchases,
  100 "Both"). Of the 169 sales, 18 have no promoter's purchase in the same company within 30 days, the receipt's number at 15 days too.

## Leads

| # | Lead | What to do |
|---|---|---|
| 1 | No committed test holds a two-sided ("Both") transfer, 100 of the 499 rows. The code reads them as neutral. FIX-091 will rewrite how "Both" is read, so a slip there would pass | If the planted fault confirms it, add the case: the test's `GIVEN` row with `acqSaleType` "Both" is neutral |
| 2 | One filing has one mode. A filing over many days could mix a transfer with a sale in the market, and now reads neutral. In the year 3 promoter sales by transfer span more than a week: KDDL 2.29% (25 May to 21 Aug), SEPC 20.07%, GENUSPAPER 0% | Likely low: a promoter's market sale is also filed as an insider trade, which is read by itself. Decide: BACKLOG, or a line in FIX-091 |
| 3 | The brief cuts a line at 240 characters, so the sentence that says why it is neutral may be cut there; "by inter-se transfer" comes early enough (no name of the 499 is over 120 characters) | Look at the line the own case prints; no action expected |
| 4 | FIX-093 adds 37 lines above the ownership code in the same file. With both in, M7's `disclosures.py:684-685` must say `721-722` (FIX-093 itself left M7 at `663-664`, 37 lines short) | `go.sh` sets it from the code during the merge; check it |

## Ready to run, not run

In `analysis_data/fix081/rev/` (git-ignored, on this box): `SESSION=<session link> bash analysis_data/fix081/rev/go.sh`, once no suite and no push runs and FIX-093 is on `main`. Only its syntax
was checked. It merges `main` into the branch (a trial merge conflicts only in the four generated map files), makes the map and both pages again, commits, then runs:

- `test_rr_fix081.py`: from NSE's answer through the feed, the store, the 16:30 review and the autopilot's sale, for the transfer, "Open Market" and "Others"; the same on `main`'s code, where
  the transfer must sell; a second feed run; a case's pillar and the brief's line; and the whole year against a separate statement of the rule and against `main`'s code (499 directions move, nothing else).
- `mut2.py`: 14 planted faults chosen apart from the builder's 13. Then the related tests, the eight guards and the proof.

**Then:** the verdict here, the full suite in its clean copy (`autopilot.sh suite start <commit>`), `waits_for_run` in the story's row, and the watch the resume file names.
