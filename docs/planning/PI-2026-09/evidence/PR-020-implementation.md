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
- Documents: KT section 10, testing guide 08-J, `UI_SPEC.md`, the map (M5.7) and both built pages.

## Acceptance criteria

| Criterion | Proof (`tests/unit/test_record_page_pr020.py`, 15 tests) |
|---|---|
| Every figure equals the scorecard's | the first-deposit, closed-trades, executable, ideas, fall, breadth, costs and tax tests compare with `results.build_row` or the module's own function on one book |
| A figure that cannot be computed says so | Nifty down, nothing recorded; browser test of a lacking answer and a failed load |
| One week of data works | n below 30 carried; "too few to judge" |
| A member sees only their own | two accounts through the route; the files on disk are unchanged after both |
| Living documents | above |

Two browser tests in `tests/frontend/no_invented_figures.test.mjs` run the screen at phone size and in
print on a fixture that a unit test holds to the server's shape.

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

## Production

Not deployed. After the deploy: open the live page as a phone and compare one figure with the
weekly scorecard.
