# PR-020 implementation: one page that shows the record

Lane: light. Built over three sessions (23 Dec 2026): server half, screen and tests, then documents,
checks and acceptance (autopilot `1223-1323-p14`, which self-reviewed the whole story diff).

## What was built

- `core/portfolio/record_page.py`: `build_record` gathers, for one account up to today, the figures
  the scorecard's own functions already work out; it reads and writes nothing.
- `GET /portfolio/record` (`services/api/routes/portfolio_api.py`): the signed-in user's own record.
  `_marked_holdings` is the holdings marking moved out of `GET /portfolio`, unchanged, so both use it.
- `src/frontend/prototypes/record-view.jsx`, opened by a button on the Portfolio screen (live only);
  print rules in `styles.css`; `sw.js` v24.
- Documents: the KT (beside the picks page), the route table, testing guide 08-J, `UI_SPEC.md`, the map (M5.7) and both built pages.

## Acceptance criteria

| Criterion | Proof (`tests/unit/test_record_page_pr020.py`, 23 tests) |
|---|---|
| Every figure equals the scorecard's | the first-deposit, closed-trades, executable, ideas, fall, breadth, costs and tax tests compare with `results.build_row` or the module's own function on one book |
| A figure that cannot be computed says so | Nifty down, nothing recorded; browser test of a lacking answer and a failed load |
| One week of data works | n below 30 carried; "too few to judge" |
| A member sees only their own | two accounts through the route; the files on disk are unchanged after both |
| Living documents | above |

Three browser tests in `tests/frontend/no_invented_figures.test.mjs` run the screen at phone size and in
print on a fixture that a unit test compares, value for value, with what the server code answers.

## Decisions

- The period starts on 16 Nov 2026 for the default account and at the first deposit for any other;
  whole-life figures stand beside it, so the start date hides nothing (the book was down before it).
- Read only: `build_row` and `scorecard_lines`' functions, never `weekly_scorecard`, which writes.
- Executable prices are the stored rows; breadth over time is each stored week's `breadth`; the worst
  fall is `loss_limit.walk`; conviction is the newest stored check; dive grades: default account only.
- Fewer than 30 valuations or closed trades reads "too few to judge"; the figure still shows.
- No new navigation entry: the page opens from the Portfolio screen. No PDF library: the browser prints.
- Phone, PC and print screenshots were looked at when the screen was built; the phone layout was
  fixed after.

## Checks

**Opus check, first pass** (changes requested; all fixed test-first, 8 unit tests failed first):

| Finding | Fix |
|---|---|
| Whole-life costs and tax under "From 16 Nov" | labelled whole life, with the number of sales |
| A fall rounded unlike the scorecard (10.97% read 11.0%) | the server sends the scorecard's own text |
| No "too few to judge" on the period, reason and fall rows | each row below 30 carries it |
| A renamed holding showed a later add's date, or "Your own holding." | the holding's own date; no buy that day: "No reason was recorded." |
| The ideas line could differ by 0.1 from the scorecard's | rounded before the line, as the row is |
| Left-out days of a fall not said; period exit-reason split not shown | both shown |
| Today's holdings count overwrote a stored week's | the stored one stays |
| A missing close fetched up to three times a request | asked once (`_asked_once`) |
| Position note ignored dividends; dark theme painted the title bar; unused name; route table; fixture compared by shape only | fixed; the fixture is compared by value |

**Opus check, second pass** (all 11 fixed; three small ones, fixed test-first): a period that starts
later than its label says from when; a fall below 0.01% reads "No fall", as the scorecard reads "at
its highest"; a position's buy is the one of the holding's own date, not only the first in the ledger.

**On `ed6c88fa`:** full suite through the memory guard, 11,113 passed, 5 skipped, 1 xfailed, and 62 browser tests (PASS);
`npm run test:frontend:screens` 111 of 111; `autopilot.sh proof main..HEAD`: proven, 0 not proven. The map matches the code.
The Opus check's third pass found all fixed and one nit, filed as B-336. An earlier screens run failed 3 upgrade tests (the
stand-in server did not serve `record-view.jsx`): a real gap too, since the button would have opened a blank screen where
the file did not load.

Accepted 2026-12-23 without a fresh-session review (light lane).

## Production

Not deployed. Watch `PR-020-W1`: the record built by probe on the primary account, compared with the week's
scorecard, and the screen at phone size on that answer.

## PR-020-W1: passed (OPS-008, 30 Dec 2026)

Checked by Claude on the deployed code with a read-only copy of production's data ([how](OPS-008.md)): the record built on the copy as of 27 Dec equals the W52 scorecard: since the first deposit -1.95% against +0.63%, Rs 98,05,495.67; 29 closed trades (21 with a result, -6.32%); deepest fall 4.99%; the ideas line word for word. The scorecard row holds no cost total to compare. The live app serves record-view.jsx (200) and /portfolio/record (401 signed out); the screen draws at phone size with no error.
