# FIX-097: fresh-session review

**Verdict: changes requested at `99428021`.** One finding blocks it: the new "told twice" test also silences second events that the
filings themselves tell apart, so a sale that happened before no longer does (finding 1). One medium finding must be closed before the
script runs with `--apply` (finding 2). The wording part of the story is right and could be accepted as it stands.
Reviewed on 31 Dec 2026 in a cloud session, a **fresh session** that built none of it. Lane: decision path (what is sold).

## Input verified

- `git diff 026df8c2 99428021`, 33 files, +1,366 −133; sha256 of that output `28ff0bcc…256f64`. The card and the diff were read before the receipt.
- Read in full: the product code, the script, the story's tests, the living documents' text; `sale_kinds.py`, `exit_evidence`, `case_broken_*`, `decide`.
  Not read: `model.json` and `atlas.html` (generated).

## The card, point by point

| Point | Verdict | What shows it |
|---|---|---|
| The model gets words, never a code; other codes worded | Met | Own prompts for six states, and the pipeline test. Two sentences can be untrue (findings 3, 4) |
| Older false rows found, counted, corrected | Open | The script works on whole files. Counts need production, and finding 2 comes first |
| 2: far over the goal, "27 of the 25" | Met | "88.4% … above our goal of 50.0%", "27 stocks, 2 more than the 25"; the edge at one position is tested |
| 3: "bought nothing" on a day of top-ups | Met | Card, headline, fold and text digest name them; a switch and a failed step too |
| 4: one event told once; does it count twice in a rule that sells | **Not met** | It did, after a purchase, and that is fixed; but the fix also drops real second events (finding 1) |
| 4: MOTILALOFS judged again on one | Met | HOLD on one filing or both: a whole-time director is not a post that sells |
| Seen in production | Open | Not deployed |
| Care: `plain_reasons`; the over-goal rule read, not changed | Met | `advisor.narrate` governs the false text; `decide` never reads the goal. The question is left to the owner |

## The sell rule, old code against new

A script of this review ran both revisions on the same made-up filings: bought Mon 5 Oct 2026, first filing Fri 2 Oct, second Wed 14 Oct, review on
session 10 (19 Oct), `evidence` rule.

- **6,000 random lists:** 3,094 sell in both, 2,581 hold in both, 325 sold before and hold now, **0 the other way**. No event is lost. So the change only
  takes sales away, and only through `known_when_bought`: in 6,000 more lists with nothing filed before the purchase the verdict never differed.
- **Right to hold now:** the same managing director's resignation filed again.
- **Still sells, as it should:** two people both named with "Mr." and set off by "as"; two different share counts; two insider filings; the same seller's
  two Regulation 29 sales on different days; an event with nothing before it.
- **Wrongly held now (old: EXIT, new: HOLD):** the list in finding 1.

## Findings

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | **High** | `core/events/sale_kinds.py:443,454` (`same_event`) and `:382` (`_people`); `core/portfolio/exit_shadow.py:413,454`. A real second event after the purchase is taken for the known one, and the holding is kept. Details below | Fix before merge |
| 2 | Medium | `scripts/reword_reasons.py:102-106,142`. The shadow row names event ids, but when the event file is missing or damaged the script does not notice. With `--apply` it writes "The record of that day does not say how", which is false. If a SELL verdict was there too, it names only that. The row then has `recorded_as`, so a run after the file is restored never corrects it (reproduced: file removed, applied, restored, applied again) | Fix before `--apply`: ids without their events are counted and left |
| 3 | Low | `core/portfolio/narrator.py:170`: with no trigger the model reads "none: no selling or buying rule was met". Untrue for `IDENTITY`, where no rule was asked, and for `ADD_NEEDS_BUY` and the other withheld adds, where the buying rule was met | With the fix, or BACKLOG |
| 4 | Low | `core/portfolio/narrator.py:38`: a crisis exit on a kept label (FIX-024) tells the model "the whole market is in a severe downturn" beside "Market: not known for this day" | With the fix, or BACKLOG |
| 5 | Low | `scripts/reword_reasons.py:157`: a dry run writes no row, but `PortfolioStore` makes the folder: `--user nobody` left `data/portfolio/nobody/`. With Atlas off, folders are the list of users | Check that the user exists first |
| 6 | Low | `scripts/reword_reasons.py:162`: a digest that is valid JSON but not an object (`[1]`) stops the whole run with `AttributeError`. It stops before anything is written | With finding 2 |
| 7 | Low | `services/api/routes/ui_data.py:3175`: a holding the review has already sold reads "Consider exiting" to the chat's model; it read "EXIT" | BACKLOG |
| 8 | Nit | `src/frontend/prototypes/portfolio.jsx:1214`: a top-up of one share reads "(1 shares)"; the card's own text says "1 share" | With the fix |
| 9 | Nit | No test fails when `_guessed` (`reword_reasons.py:142`) is dropped from the script (a sale told in fixed words would be re-worded), nor when the sale days are dropped from `deal` | Add two cases |

**Finding 1.** The module says two filings are one event "only when nothing they say tells them apart", and the receipt "if in doubt they are two". The code does
the opposite: it calls them one unless it can read two honorific names. Each pair below sold on session 10 before and is held now:

- *A lower rating again:* CRISIL cuts from A to BBB, then from BBB to D; or CRISIL cuts, then ICRA. No agency or grade is compared. The most likely case.
- *Two defaults* on two different loans. Nothing but the kind is compared.
- *Two posts:* "Resignation of Managing Director", then "Resignation of Chief Executive Officer". Both are the kind `chief`.
- *Two people without "Mr.":* "Resignation of Amit Shah as Managing Director", then "of Ravi Rao as Chief Executive Officer".
- *Two people whose post follows the name:* "Mr. Amit Shah Chief Executive Officer", "Mr. Ravi Rao Chief Executive Officer": `_people` keeps "chief", "executive"
  and "officer" as names, so they match. The same for "Statutory Auditors", and for text all in capitals, where "THE" is kept as a name.
- *Two people of one surname* (Amit Shah, Raj Shah), and an audit firm known by initials ("S R B C & Co"), whose name reads as none.
- *One share count, two sales:* an insider filing of 1,00,000 before the purchase, then another promoter's Regulation 29 sale of 1,00,000; or a sale of 1 Oct, then an
  announced one two weeks later. Neither seller nor day is compared across sources.

"The purchase was made knowing it" is also not so on the day itself: the feed reads NSE at 08:15 and 18:30, and the review buys after the close, before the second.
A resignation filed at 14:50 on the purchase day and again at 18:00 sold on session 10 before; now neither filing ever sells.

*Cost, by example:* ₹3.2 lakh bought on Monday after a cut to BBB; on Wednesday week the rating goes to D. The old code sells on session 10; the new one keeps it until the stop.
*Why high:* FIX-092's misread words were medium since they were never worse than the code before. This is worse than the code before. How often it
happens is **not measured**: these texts are made up, and NSE's list cannot be reached here.

*What would close it (the builder's choice):* for an event known at the purchase, ask for a positive sign of sameness (one name, one post, one agency and grade,
one loan, one seller and day) and otherwise let it sell; or leave the known-event rule out of this story and keep only the telling, which needs no change to
what is sold. Then count the pairs in NSE's 2026 list that it would call one.

## Commands and results

Linux, Python 3.13 from the lock file, plain pytest: the story's file with FIX-092's, PR-009's, FIX-082's, FIX-055's, the brief's, SA-049's and the chat brief's: 360 passed.
`no_invented_figures.test.mjs` in Chromium: 73 passed. The architecture map's check passes. Planted faults: 21, of which 17 were caught; of the 4 missed, 2 change nothing that
can happen (another symbol's events never reach it; an event that does not sell is watched anyway) and 2 are finding 9. All were undone.
The script: no flag, no file changed; a second run changes nothing; ledger bytes the same; a damaged digest, shadow line or explanation row is skipped.

**Not exercised:** the full suite (run elsewhere), `ui:screens`, `check_kt_docs.py` (needs `pypdf`), a real narration, production, NSE.

## What the merge must watch for

- After a fix: a new commit, the suite again, and a fresh look at `same_event` and its callers. `VERSION` in `sw.js` (v26) may collide with another story's.
- Only production can show: the counts of false older rows; the first real narration of a `case_broken` sale; a card above its goal; a day of top-ups.
- Run the script first without `--apply`, with the exact user id, and only once the event files are known to be whole.
