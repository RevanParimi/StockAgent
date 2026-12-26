# FIX-076: fresh-session review

**Verdict: accepted** at `33809c3e`, merged as `5e9646a8`. One low finding, on `main` before this story too, to the backlog (B-383). Reviewed by
autopilot `1226-2238-p21` (Opus 5.6 at xhigh, Sat 26 Dec 2026, 22:38 to 23:30 IST), a **fresh session** that built none of it. Lane: decision
path (how a call is graded).

## Input verified

- `story/FIX-076` at `9a01bfb1`, then `main` merged in here (`33809c3e`: FIX-075's acceptance, records, five watches gone from
  `milestones.yaml`). The map generator changed only its "code inspected" stamp, which was put back, so the pages were not built again.
  `git diff main...story/FIX-076 | sha256sum` = `00598dee…` before and after the merge: 20 files, +1183 −106.
- **Full suite** on `33809c3e` in its clean copy, 22:39 to 23:19: 11,736 passed, 5 skipped, 1 expected failure; 62 browser tests passed. The
  merge into `main` has the same tree.

## Contract checked

A grade compares two closes in one price basis, or is not written. Read in full: the code diff, `horizon_in_basis`, `registry_break`,
`_actions`, `action_record`, the whole-market list's reader and writer, `session_close`, the listing's writer, `instrument_kind`, `size_yard`,
the nightly job, the grades' store, the story's tests and the changed ones. Read as a diff: the guides, the design, M11, the curated map. Read
in part: the advice pipeline, the shelf's writer, `_fetch_session_close`. Not read: the generated pages.

- **Every reader is covered.** All go through `load_all`, which leaves the three wrong grades out, but `size_yard.grade_size`: its figure is
  joined onto `load_all`'s rows, so it goes with them. Readers count a grade that never comes and leave it out (shadow shelves, FLOOR-2).
- **A refusal is not kept.** "Lasting" only chooses the count: no row is written, so each night asks again.
- **The rule for a stock the list does not name** (the builder asked for a judgement): right. A main-board company's changes are all in that list,
  measured for the 17 graded ones. Waiting for all of them, as FIX-075 does for a sale, would drop them from the hit rates for good.
- **The listing's age** (the builder's second question) does no harm: a horizon is 10 sessions or more after the call, so a Saturday refresh lies between, and a
  stock not in it yet is graded once it is (tested here).
- **The IPO lane** gets the same number as before: `close_on` and `session_close` read through one function.

## Examples worked out here (`analysis_data/fix076/rev/test_rr_fix076.py`, git-ignored; 11 of 12 pass)

- Through the job's own price reader: ₹1,000, a 1:1 bonus, a 5-for-1 split and two dividends over three horizons: 1,030, 525, 99 read +3%, +5%, −1%.
- A HOLD across a bonus and a HOLD with a real fall, read back as the reports read them: one right, one wrong.
- An idea added on Saturday at Friday's close: a bonus ex on Monday gives no grade, one ex on Tuesday is converted.
- A close carried over the ex day is not multiplied. A grade made three weeks late ignores a bonus after its horizon.
- A consolidation, a capital reduction, a scheme: no grade. One stock's failed read does not stop the others.
- The twelfth is the finding.

## Findings

| # | Severity | Where | What |
|---|---|---|---|
| 1 | low, on `main` before this too: [B-383](../BACKLOG.md) | `outcomes.py::grade_advice_lane`, `price_basis.stored_edges` | A stored close is taken to be from the session before the call at the earliest. When both price sources lag it is older, and the lane cannot tell: the row names the session (`data_gate.price_bar_date`) only when the data gate changed the advice or a sale rested on the price, and the lane does not read it. |

**Finding 1, seen:** a call of Mon 5 Oct on the close of Tue 29 Sep (₹1,000), a 1:1 bonus ex Thu 1 Oct, ₹530 at 10 sessions: graded −47%, not +6%.
It needs both price sources two sessions behind and a bonus or split in just those sessions. **Measured** (production, read only at the owner's standing
word, CLAUDE.md section 9, 26 Dec 23:25; `rev/probe_stale.py`): the exit rule's record names the session of every close; in its 717 rows, two books,
29 Oct to 24 Dec, none is older than its own day. **Why not held:** the card's cases are met, `main` grades it wrong today as well, and it has not happened.

## Tests run here

- The audit folder and `test_size_yard_yard1.py`: 354 pass. **27 faults planted** one at a time over the whole story: 26 caught. The other takes the
  list's last day asked for the day it was read; the only writer always sets both to the same day, so no result differs.
- `autopilot.sh proof main..story/FIX-076`: "proven FIX-076: fails without the fix (1 error), passes with it (212 passed)", 0 not proven. The eight
  guards pass on `33809c3e`.
- **Not run:** `ui:screens` (no screen changed). **Not repeated:** the builder's production count of 26 Dec (three wrong
  grades, no other), which I read.

## Production verification

Watch `FIX-076-W1`, after the deploy that carries `5e9646a8`. It must be live before KMEW's 60-session grade of 20 Jan 2027.
