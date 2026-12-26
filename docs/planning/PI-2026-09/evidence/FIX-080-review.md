# FIX-080: fresh-session review (not finished, no verdict)

**Status, 27 Dec 2026 02:54 IST:** autopilot `1227-0250-p30` (Opus 5.6 at xhigh), a session that built none of it, read the change and stopped at its
context budget. **Nothing was run on it:** FIX-093's full suite held the box. The next reviewer reads the whole diff again and uses these notes only as leads.

## Input

- `git diff 8dde0da8..story/FIX-080 | sha256sum` starts `460387a7d91bf6d2`, as in the receipt: 24 files, +709 −99, the branch at `fbaf6656`.
- `main`'s product code and tests are byte for byte those of `8dde0da8`. A trial merge of `main` conflicts only in four generated files (`TREES.md`, `atlas.html`, `index.html`,
  `model.json`): take either side, then make them again (the pages only when no suite runs, B-379).
- Read in full: the product code's diff; `_fetch_session_close` and its two helpers; `close_verifier.py`; `corp_actions.py` up to the sync; `corporate_action_list.py`; `pricing.py`; the
  story's test file; the documents' and the curated map's diff. Read in part: the callers (the review, the pipeline, the re-forecast, the exit rule's and the idea lanes' grading, the
  Portfolio screen's marks, the manual add and the file import). Not read: `outcomes.py`'s lanes beyond a search, the generated pages, `model.json`.

## By reading: no fault that blocks it

- The card's case holds: Yahoo 525, NSE's history down, the day's file 1,050 gives 1,050; without the file and with the bonus on NSE's list there is no close, and the pipeline leaves the holding out.
- NSE is asked no more often than before: the row is read again only when NSE has answered, from the same kept answer.
- `known_rows` gives what it gave before `_rows_since` was taken out of it.
- A refused close is never a lasting gap in a grade: the idea lanes count it `pending`, the exit rule's grade `TEMPORARY`; the lanes of `outcomes.py`, by search only, `skipped_unpriceable`.
- The label `yfinance`, now also given to Yahoo's close beside an older NSE row, is read only by the exit rule's grading (`exit_shadow.py`, `results.py`). No trade reads it.
- The reviews run one at a time (`rl.scheduler_max_workers: 1`), so none of them waits on another's read of the list.

## Leads, to be tried

1. **A list on hand that names the change is not heard when it is a day old.** `basis_changed` asks for a list that reaches today. If NSE is down, the stored list of last evening "does not
   answer", even when it names a bonus ex between the close's day and yesterday, and Yahoo's close stands. It needs NSE's history and list both down, and no daily file of that day (550 sessions
   are kept): a holding added with an older buy date, or a review made up later. By reading, not run. Judge: a BACKLOG line, or part of [FIX-094](../stories/FIX-094.md).
2. **One old date silences the list for all.** `known_actions` keeps a failed ask for 60 s under one name, whatever dates were asked. So a question about a day before 1995 (FIX-094) also leaves
   the next stock's Yahoo close unchecked for a minute. Goes with FIX-094, if it can be shown.
3. **The file import** (`/portfolio/import-csv`) prices a blank price through the same reader. Check that a refused close gives one row's error and that the other rows are imported.
4. **The day's value point:** a holding with no close is marked at cost and named (`pipeline.py`, by its comment). Run the card's case (b) and look at the point.
5. **The receipt's "two misses"** of its first 24 planted faults are said to change nothing. Plant them again and see.

## Still owed

`main` into the branch; own examples with figures by hand (the card's 1:10 bonus: 55 shares at ₹909 must not become 60.5); planted faults; the story's and the five changed older test files with
FIX-065's, 075's, 078's and 079's; the map and both pages; `autopilot.sh proof main..story/FIX-080`; the eight guards; the full suite in its clean copy; verdict; the watch `FIX-080-W1`.
`analysis_data/fix079/rev/go.sh` and `mut2.py` (git-ignored) did all of this for FIX-079 in one run and can be adapted.
