# FIX-093: fresh-session review

**Verdict: accepted at `6e33c7f4`.** The one condition was met: the full suite passed on that commit in its clean copy (11,981 and 62 passed; autopilot `1227-0429-p35` read
the result and merged it into `main` as `abe3650f`). No finding blocks it: the medium one, missing tests, was closed in this review by tests alone; the low ones are B-386. Reviewed by autopilot `1227-0337-p33`
(Opus 5.6), a **fresh session** that built none of it. An earlier fresh review (`1227-0333-p32`) was cut off before its verdict, having run nothing; its six leads are
answered below, and the product code, tests and documents were read again. Lane: decision path (which stocks may be bought).

**Closed 27 Dec 2026** as the next lines ask: `autopilot.sh suite result 6e33c7f4`. On exit 0: merge `story/FIX-093` into `main`, take the watch below into STATE and `milestones.yaml`, set the
story done. On anything else: read why; a change to the story is a new commit, a new suite and a look at that change by a session that did not make it.

## Input verified

- The story as built: `393156f6`, 21 files, +1,010 −82, sha256 `517a6904…`; its full suite passed there (11,927 and 62).
- `main` with FIX-080 was then merged in as `2dda315c`. Only the four generated map files conflicted; the map and both pages were made again. The story's
  code and tests are byte for byte the same before and after. `6e33c7f4`, the reviewed commit, adds nine tests of this review to
  `test_pledge_reads_fix093.py` (+93 lines) and changes no product code. The diff from `main` is 21 files, +1,104 −83; its sha256 starts `cdbbcc7efce9f050`.
- Read in full: the diff of the product code, settings, documents and curated map text; the story's tests; `guards.py`, `run_screen`, the list readers under `pledges.py`,
  `discovery_guard_sources`. In part: the weekly cycle and the job. Not read: `model.json` and the generated pages; their generator and guards were run.

## What was checked, and how

Own cases (`analysis_data/fix093/rev/`, git-ignored, not committed):

- **The defect, in both trees, with NSE as it answered on 26 Dec** (`main_guard.py`): two stocks at 42.78% and 40% and one at 0%. Week 1, the table answers: both trees reject the two.
  Week 2, the table is empty: `main` passes all three and records only `promoter_pledge`; the branch rejects the two (one on its filing, one on last week's read) and says so.
- **The whole way** (`test_rr_fix093.py`): a fake NSE through the real screen, its stored file, the Saturday job and the notice after it. IndusInd (its own filing) and GOKEX (a kept read)
  are rejected in the file and never reach the dives; the job is `partial` and its note holds the counts; one notice, and none again later that day or the next morning. With a table that
  answers, the same way gives no pledge note and no notice.
- **80 random runs of 9 screens** (the table, the filings and the documents there, missing, doubled, dated or down) against a separate statement of the rule: of every read ever obtained the
  one of the latest quarter counts while it is at most 200 days old. All as stated: 1,073 rejections, 288 of them on an earlier read; 191 screens with an empty table, 49 with no stock
  checked, 52 stopped after five failures.
- **21 faults planted one at a time in copies**, chosen apart from the builder's lists: the story's file caught 11, an older test one more, and **nine were caught by no committed test**
  (the finding below). With the nine tests added, the story's file catches 20 and the older test the last.

## The earlier review's leads

| # | Lead | Answer |
|---|---|---|
| 1 | The proof fails on `main` by an import error, so it does not show the behaviour | Shown by the two-tree run above. |
| 2 | No upper limit on a read's day | Seen in a test: a row dated 30 Sep 2027 at 0% hides 60% for 31 Dec 2026. B-386, low: it needs a wrong date at NSE. |
| 3 | An older filing is not read when the newest gives nothing | Seen in a test, only with no kept read; the stock is then unknown and named. B-386, low. |
| 4 | The reason a document was refused is dropped | Seen in a test: seven documents on a new host, and the log names no host. B-386, low: the check, the job's note and the notice still tell the owner. |
| 5 | 140 minutes allowed for the job, about 137 expected | Enough; whoever sets it "back to 120" after PR-025 must add the filings' 4 minutes. |
| 6 | "Pledged" or "encumbered" | The rule's own word; the two known differences are rejected either way. No action. |

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Medium | The code was right, but nine faults in it would have passed every committed test: a stock off the shortlist for a week loses its kept read; a revised filing of the same quarter is ignored; a document older than the list says is used; one promoter's figure is taken for the group's; an archive that is down is asked 120 times; the NSE client stays open; a screen without prices breaks; a new fault is not told by the morning run; "empty since" counts past a good screen | Closed here: nine tests in `6e33c7f4`, each seen to fail on its fault. They were written by the reviewer, so no other session has read them; the product code is the builder's, unchanged |
| Low | Leads 2, 3 and 4 | [BACKLOG](../BACKLOG.md) B-386 |

Noted, no action: when the job is `failed` (candidates, and not one dive), its note gives only that reason, as before for errors and dark signals; the notice still tells of the table.

## Commands and results

`bash analysis_data/fix093/rev/go.sh` on `2dda315c`, 04:12 to 04:17 IST: the story's tests 44 passed; the related files (discovery, disclosures, the job, the watchdog, the map) 1,972 passed; own
cases 85 passed and one failed by a mistake in its own fake (no dives given back), corrected and run again with its healthy twin in a copy of the commit: 7 passed.
On `6e33c7f4`, 04:22: the story's file 53 passed; the eight guards pass; proof: "1 fix(es) … 0 not proven"; the 21 faults again, as above. A first form of that commit held a syntax error and was
replaced before anything used it.

**Not exercised in this review:** the full suite (it passed later, above); live answers of NSE (the builder measured 50 stocks on 27 Dec).

## Production verification (once live)

Watch `FIX-093-W1`, read-only, after the screen of Sat 2 Jan 2027 12:30 IST, deadline Sat 23 Jan 2027: the newest file in `data/discovery/screens/` has either no `pledge_table` check, or one with its counts, and at
most 10 stocks `promoter_pledge:<SYMBOL>`; `pledges.json` exists, with no day later than the screen's and none more than 200 days before it; every shortlisted stock whose read there is above 25% is in `rejected` with
`promoter_pledge_high` and none is a candidate. With an empty table `last_runs.discovery_weekly` is `partial`, its note says so, and one notice went out that day. Fail: a FIX card.
