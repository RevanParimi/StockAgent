# FIX-081: fresh-session review

**Verdict: accepted at `8895247e`.** The one condition was met: the full suite passed on that commit in its clean copy (12,000 and 62 passed), and it was merged into `main` as `89da8198`.
No finding blocks it: the medium one, missing tests, was closed in this review by tests alone; the low one is with
FIX-091. Reviewed by autopilot `1227-0429-p35` (Opus 5.6 at xhigh), a **fresh session** that built none of it. An earlier fresh review (`1227-0424-p34`) was cut off before its verdict,
having run nothing; its four leads are answered below, and the diff and its readers were read again. Lane: decision path (what is sold).

**Closed 27 Dec 2026** as the next lines ask: `autopilot.sh suite result 8895247e`. On exit 0: merge `story/FIX-081` into `main`, take the watch below into STATE and `milestones.yaml`, set the
story done. On anything else: read why; a change to the story is a new commit, a new suite and a look at that change by a session that did not make it.

## Input verified

- The story as built: `git diff fbaf6656..b57e236c`, 10 files, +145 −13, sha256 `5cf15e2e…`, as the receipt says.
- `5891e310` adds this review's tests to `test_promoter_transfer_fix081.py` (6 cases, +17 −1) and changes no product code. `main` with FIX-080 and FIX-093 was then merged in as `8895247e`,
  the reviewed commit: only generated map files conflicted; the map and both pages were made again, and M7's two references to the ownership lines were set to `721-722`, checked. The story's
  own lines of `disclosures.py` are the same before and after. The diff from `main` is 10 files, +161 −13; its sha256 starts `665de98c855f4224`.
- Read in full: the diff but the generated files; `sast_events` and the insider rules beside it; the feed's call; every reader of an event's direction or size
  (`recent_negative_events`, `exit_evidence`, `case_broken_reasons`, `build_bundle`, `review_pillars`, the brief's lines and case clause); KT's rules for a direction; guide case 02-V.
  Not read: `model.json` and the two pages; their generator and guards were run.

## What was checked, and how

Own cases (`analysis_data/fix081/rev/`, git-ignored, not committed):

- **From NSE's answer to the sale, on both trees.** A promoter's 3.22% goes through the 08:15 feed, the store on disk, the 16:30 review and the autopilot, for a stock held 20 sessions.
  Filed as "Inter-se transfer": `main` sells all 10 shares; the branch holds, with no reason to sell. Filed as "Open Market" or "Others": both trees sell.
- **The other readers.** The same transfer challenges a pillar that watches deals on `main`, and none on the branch; a sale still does. The brief shows it as neutral and high, with
  "by inter-se transfer" in the line. A second feed run stores nothing twice.
- **The whole year, 5,288 filings,** against a separate statement of the rule (none differs) and against `main`'s code: 499 directions move, every one a promoter's transfer, all to
  neutral (169 sales from negative; 230 purchases and 100 two-sided filings from positive). Nothing else about any event changes but the sentence and the kept mode.
- **14 faults planted one at a time in copies,** chosen apart from the builder's 13: the story's tests caught 9, and **five were caught by no committed test** (the finding below). With this
  review's tests added, all 14 are caught by the story's own file.

## The earlier review's leads

| # | Lead | Answer |
|---|---|---|
| 1 | No committed test holds a two-sided ("Both") transfer | Confirmed by the planted fault; test added. |
| 2 | One filing has one mode, so one that spans weeks could hide a market sale | Low: 3 promoter sales by transfer in the year span more than a week, and none carries a remark. A promoter's market sale is also filed as an insider trade, which is read by itself. A line in [FIX-091](../stories/FIX-091.md). |
| 3 | The brief cuts the sentence that says why it is neutral | Seen: the cut falls after "Shares moved inside one group of holders, so…". What matters is said before it. No action. |
| 4 | M7's line references after FIX-093 | Set to `721-722` and checked. |

The receipt's question, whether neutral is right for the 18 sales with no promoter's purchase on the list: yes. The filing itself says the shares stayed in the group, and a sale on that
alone would act against the company's own statement. The builder's 151 of 169 pairs support it.

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Medium | The code was right, but five faults in it would have passed every committed test: a two-sided transfer read as before; a transfer neutral only from 2%, or only under Regulation 29(2); any mode with "transfer" in it, or starting with "inter", taken for one | Closed here: 6 test cases in `5891e310`, each fault seen to be caught. They were written by the reviewer, so no other session has read them; the product code is the builder's, unchanged |
| Low | 43 of the 100 two-sided transfers hold only a sale, and their sentence says "acquired shares". The direction is right (neutral) and nothing acts on the words | The same cause as FIX-091's second point; added to its card with lead 2 |

## Commands and results

`bash analysis_data/fix081/rev/go.sh`, 05:08 to 05:11 IST, on `8895247e`: own cases 6 passed, and on `main`'s code the two that must fail did; the story's, the disclosures', the events', the exit
rule's, the cases', the brief's, FIX-093's and the map's tests 921 passed; the eight guards pass; proof: "1 fix(es) … 0 not proven" (fails without the fix, 19 passed with it).

**Not exercised in this review:** the full suite (it passed later, above); a live answer of NSE (the builder read the year on 25 Dec).

## Production verification (once live)

Watch `FIX-081-W1`, read-only, first look Sun 31 Jan 2027, deadline Wed 31 Mar 2027 (production stored 2 such events up to 25 Dec): every stored `nse_sast` event fetched after the deploy whose
`facts.mode` is "Inter-se transfer" is neutral and says "by inter-se transfer", at least one of them a promoter's; a promoter's sale with another mode is still negative; and
no `exit_shadow.jsonl` row names a transfer's id. None by the deadline: close on the tests. Fail: a FIX card.
