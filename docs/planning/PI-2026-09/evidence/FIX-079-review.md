# FIX-079: fresh-session review

**Verdict: accepted at `e94f78a2`.** The one condition was met: the full suite passed on that commit in its clean copy (11,883 and 62 passed, 5 skipped, 1 expected failure; autopilot `1227-0216-p29` read the
result and merged it into `main` as `787b8fd8`). One medium finding, a card of its own ([FIX-094](../stories/FIX-094.md)). Reviewed by autopilot
`1227-0113-p26` (Opus 5.6 at xhigh, 27 Dec 2026, from 01:13 IST), a **fresh session** that built none of it. An earlier fresh review (`1227-0107-p25`) was cut
off before its verdict; its six leads are answered below, and the diff was read again from the start. Lane: decision path (money credited by a hand sale).

**To close it:** `autopilot.sh suite result e94f78a2`. On exit 0: merge `story/FIX-079` into `main`, take the watch below into STATE and `milestones.yaml`, set the
story done. On anything else: read why; a change to the story is a new commit, a new suite and a look at that change by a session that did not make it.

## Input verified

- `git diff 0adb5c06...story/FIX-079 | sha256sum` = `bcc4eed0…`, as in the receipt: 29 files, +1,326 −128, the branch at `8dde0da8`.
- `main` with FIX-078 (`6be0284f`) was then merged in without a conflict: `42115d26`. The map and both pages were built again and committed (`e94f78a2`, the reviewed commit);
  the code and tests of the story are byte for byte the same before and after.
- Read in full: the product code, `corp_actions.py`, the list reader, the hand sale, `/portfolio`, `/performance`, `/buys`, `/record`, `session_close`, the `Holding` model, the story's
  tests, the technical design, the guides and case 07-AK. The generated pages and `model.json` were not read; their generator and guards were run.

## What was checked, and how

- **The count.** 250 made-up books, 631 holdings bought on one to three days, with bonuses, splits, dividends and other rows, at closes of three days: every share count and cost equals a
  separate count written from the rule in words, and with Friday's closes the copy equals what the sync then writes (shares, average, dividends, cash). 360 of the 631 changed count.
- **The sale.** 100 shares at ₹1,000, a 1:1 bonus, a close of ₹520: 200 sold, ₹1,04,000. Two sales at once: one 200, one 404, the money once. A save that fails and is tried again:
  one DIV row, one SELL row, the money once. 30 shares, 1:2 bonus, ₹20 a share before it, ₹700: 45 sold for ₹31,500, result ₹31,500 + ₹600 − ₹30,000.
- **Before the first trade of the ex-date** the price is Thursday's: 100 shares sold at ₹1,040, no dividend, as it should be: the buyer at that price would get it.
- **Every screen agrees:** the Portfolio screen, the record page, the first figures and the Sunday review each count 200, and no file of the book changes.
- **Other readers of the share count, by search:** `/performance` replaces its book by the copy only when there is no valuation, and saves nothing. The pipeline runs after the sync, on the same day's closes.

## The earlier review's leads

| # | Lead | Answer |
|---|---|---|
| 1 | The market's list fails, the stock's own would answer | Seen: the sale is refused, the sync books. Goes with finding 1. |
| 2 | One very old or mistyped buy date | **Finding 1.** A purchase of 1995 or 2008 is counted and sold. |
| 3 | The two lists word a dividend differently | No: 35 stocks at NSE, 57 rows of 2026 (dividends, bonuses, splits), all the same in both lists (`probe_words.py`). |
| 4 | A list read at 10:00 answers all day | True, and harmless: the row must have been corrected that day, and the sync reads the stock's own list. Not a finding. |
| 5 | A code NSE changes between two holdings' closes | At worst the stored count is shown for one session; a sale asks for one holding on one day. Not a finding. |
| 6 | "Every buy" spreads new shares over a purchase on the ex-date | So before this story too; the total is right, the split between two purchases is not. Already B-364 (3). |

## Findings

| # | Severity | Where | What |
|---|---|---|---|
| 1 | medium: [FIX-094](../stories/FIX-094.md) | `corporate_action_list._read_market`, called by `known_actions` with the oldest purchase | NSE's list has no row before 1995 (measured), and a year with no row is a failed read. One holding bought before about 1994, or typed as 0205: its hand sale is refused at every try, and every holding of the book is shown on the old count. Before this story that holding could be removed. |

**Why not held:** nothing is lost or sold wrongly, the other holdings are still sold on the right count, and production has no holding entered with an older date (0 on 25 Dec, both books; B-364). It blocks a user's action for good, so it gets a card, not a backlog line.

**Seen, not of this story:** a dividend ex on the same day as a bonus is paid on the new shares (B-365). NSE's list has it on 3 of the 302 days with a bonus or split since 2024.

## Tests run here

- The story's file: 64 pass. The reviewer's own 12 cases (`analysis_data/fix079/rev/test_rr_fix079.py`, git-ignored) pass. Three of them failed at first on a dividend ex on the bonus's own day (B-365);
  with the dividend on an earlier day they pass, run on the same code.
- The ten changed test files with FIX-017's, FIX-075's, FIX-077's and FIX-078's, the sync's, "Every buy", the record page and the screen's speed: 1,055 pass. The screen's browser file: 69 pass.
- **25 faults planted** one at a time in the count, the sale, the four screens, the Sunday review and the list reader: the story's file catches 24. The last lets a row of the buy day or of a later day through
  the first filter; `apply_actions_to_holding` drops both itself, so no count changes.
- `autopilot.sh proof main..story/FIX-079`: "proven FIX-079: fails without the fix (1 error), passes with it (868 passed)", 0 not proven (the tool kept its result from the builder's run of the same change).
- The eight guards pass on `e94f78a2`.
- **Not run:** `ui:screens` (figures and one message, no layout).

## Production verification

Watch `FIX-079-W1`, to be added with the merge. Read-only: at the first ex-date of a bonus or split of a held stock after the deploy that carries it, the Portfolio screen from 15:30 shows the
new count and `portfolio.json` the old one until the next review, which then books the same count; and the log has no `shares are shown as stored` line on more than one day in twenty.
First look Fri 15 Jan 2027, deadline Wed 31 Mar 2027; no bonus or split by then: close on the tests and the log.
