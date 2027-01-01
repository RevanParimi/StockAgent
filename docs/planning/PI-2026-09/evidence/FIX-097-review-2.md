# FIX-097: fresh-session review, second round

**Verdict: accepted at `b2e30e75`.** The high finding of the first review is gone: the story changes no sale. One medium finding is in the
script for old rows, not in the product: it must be closed **before the script runs with `--apply`**, and does not hold up the merge.
Reviewed on 31 Dec 2026 in a cloud session, a **fresh session** that built none of it and did not write the first review. Lane: decision path.

## Input verified

- `git diff 026df8c2 b2e30e75`, 33 files, +1,813 −133; sha256 of that output `de0fd5b7…0558af`. The card and the diff were read first, then the
  first review, then the receipt.
- Read: the product code, the script, the story's tests, the second round's text in the living documents; `decide`, `exit_evidence`,
  `case_broken_*`, `deployment.stop_reason`, the stores. Not read: `model.json`, `atlas.html` (generated).

## The first review's findings

| # | Then | Now |
|---|---|---|
| 1 | High | **Repaired.** `known_when_bought` is gone. Nine of its cases, in words of this review (two cuts, two agencies, two defaults, two posts, two people without "Mr.", post after the name, one surname, one share count, a filing at 14:50 and 18:00 of the purchase day): `026df8c2` EXIT 9 of 9, `99428021` HOLD 9 of 9, `b2e30e75` EXIT 9 of 9 |
| 2 | Medium | **Repaired for what it named** (event file missing or damaged; a damaged shadow line). The same harm is left by another door: finding 1 below |
| 3, 4 | Low | Repaired: "no rule acted today"; "was in a severe downturn when its condition was last known". The plain words still say "is", left for the backlog: sound |
| 5, 6 | Low | Repaired: `nobody`, `U`, `u/`, `./u`, `.`, `..` refused with exit 2 and no trace; a digest that is no object is counted |
| 7 | Low | Left, with a sound reason; needs its BACKLOG entry |
| 8, 9 | Nit | Repaired: "1 share"; the two missing cases exist |

## The claim "nothing that is bought, sold or sized changes"

**It holds.** By reading: `what_sells` picks the filings that sell with the old tests, and only then groups them. The first filing of each group stays, so the
list is empty exactly when the old one was, and `case_broken` asks only that. `signals.broken` is set after the decision; no rule reads it.
By running: a generator of this review (not the builder's) wrote 30,000 lists of 0 to 6 filings, and both revisions' own code judged them. In it: every source,
news and an empty source; announcements of every kind, one in Hindi, empty texts; filings before and after the purchase, at 15:30 sharp, with a day only,
with no date or a damaged one; facts missing or of the wrong type; repeated ids; unknown share counts; an unreadable buy date; both exit rules; five
review days; a SELL verdict; a grouping that raises (5%).
**0 differences** in verdict, triggers, notes, gaps, sessions held or the set of filings recorded: 13,105 sales and 16,823 holds in each. 72 lists
raise the same `TypeError` in both (a share count that is a word, in code the story does not touch). Only the telling differs, in 86 lists.
The one stored difference: a filing now told as a repetition moves from `event_ids` to `watch_event_ids` in the exit shadow's row. Only
the two scripts read those ids.

## Findings

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | Medium | `scripts/reword_reasons.py:125-128`: a sale whose **exit-shadow row is missing** is re-worded all the same. Details below | Fix before `--apply`; a card or a task named in the receipt at the merge |
| 2 | Low | `core/events/sale_kinds.py:382,434,500`: one event is **told twice** in common wordings of a notice, where the old code told it once. Details below | BACKLOG; trigger: seen on production |
| 3 | Low | `core/events/sale_kinds.py:503,541,575`: two events are **called one** where the filings tell them apart. Details below | BACKLOG, with 2 |
| 4 | Nit | `scripts/reword_reasons.py:75`: a top-up is looked for as a piece of text, so ITC is "found" in a card that names ITCHOTELS, and the day is not counted | With 1 |
| 5 | Nit | The same file: an exit-shadow row whose `evidence` is a list, a shadow file that is not UTF-8, or a stored `why` of `null` stops the run with an error. Nothing is written | With 1 |
| 6 | Nit | No test fails when the figures are not compared (`sale_kinds.py:503`), nor when an insider filing is joined to a Regulation 29 sale by someone who is no promoter (`:541`) | With 2 |

**Finding 1.** `_shadow_is_damaged` answers False when the file is gone, empty, or whole without that sale's row, and `evidence: null` passes too. Reproduced: a sale
on a resignation, `exit_shadow.jsonl` removed, `--apply`. "Details" then reads "The record of that day does not say how", while the "why" above it says "bad
news came out on 15 Dec 2026: The MD resigned". The file put back and the script run again: the text stays, since the row has `recorded_as`.
The pipeline treats a failed shadow write as non-fatal, so a missing row can happen. It is the harm of the first review's finding 2, so it has the same
severity. *What would close it:* a `case_broken` sale with no row, or with no usable evidence in it, is counted under `no_events` and left.

**Finding 2.** Each pair is one departure on one day, and is two pieces of bad news now. Against "Resignation of Mr Amit Shah as Managing Director …":
- "Pursuant to Regulation 30 of SEBI (LODR) Regulations, 2015, … Mr. Amit Shah, Managing Director of the Company, has resigned" ("LODR" is not a known word);
- "… about Change in Management: resignation of Mr. Amit Shah, Managing Director" ("Change" is not);
- "Mr. Amit Shah, Managing Director & CEO, has tendered his resignation" (two posts against one).
- The card's own examples pass. It costs a repetition, never a sale, and the documents say so; but it is point 4's own complaint, so the first such sale should be read.

**Finding 3.** Only words are lost, since the first filing still sells:
- "Resignation of Managing Director **wef October 1**" and "**wef November 1**", nobody named, one day: figures are compared, months are not;
- two filings with the subjects "Resignation of Managing Director" and "Resignation of Chief Executive Officer" and one general text ("about change in management"):
  the same-words test does not look at the subject;
- "**Mr.** A Shah" and "**Ms.** Anita Shah", within 14 days: the title is not compared;
- an insider filing of one promoter's 1,00,000 shares and another promoter's Regulation 29 sale of as many on the same day: the insider filing keeps no name.
- Two defaults filed on one day in one set phrase are one too; nothing in the text could tell them apart.

## What a user reads

Checked against the code's states, and true: far over the goal (`over_goal` needs "target reached" and more than one position); the goal sells nothing; "27 stocks, 2
more than the 25"; a failed buying step (it works on a copy, so no new position goes unmentioned); held-back and never-asked rules; an unread market
mood; ALREADY_TRIMMED and WAIT_FOR_LTCG, whose reasons are still given. The exception is finding 1.

## Commands and results

Linux, Python 3.13 with the lock file, outside the checkout; plain pytest. The story's five changed test files: 239 passed. FIX-092, FIX-095, FIX-082, PR-009, PR-007, the digest
text, the narrator and its cache: 721 passed. The architecture map's check passes.
**Planted faults:** 19 in the changed code, 17 caught, 2 are finding 6. All undone. **The script:** without the flag no file changed (bytes and times); with it only `explanations.jsonl`; a second run changes nothing; the ledger was never touched, also
with a missing or damaged ledger, explanations file, digest folder or event folder.

**Not exercised:** the full suite (run elsewhere), any screen or browser test, `ui:screens`, `check_kt_docs.py`, a real narration, production, NSE.

## What the merge must watch for

- Record finding 1 where the `--apply` step is written, so that nobody runs it first; put 2, 3 and the first review's 7 in BACKLOG.
- The weakness the receipt names stays: news known at the purchase sells when it is filed again. It is the old behaviour, and a story of its own.
- `VERSION` in `sw.js` (v26) may collide with another story's; the map's generated files need a new run after a merge with other changes.
- **Only production can show:** the counts of false older rows, and whether MOTILALOFS's stored sentence is among those the script can read; the first real narration of a
  `case_broken` sale; a card above its goal; a day of top-ups; how often NSE's own wording makes finding 2 or 3 happen.
