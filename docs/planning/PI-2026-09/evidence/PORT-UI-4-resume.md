# PORT-UI-4: resume (16 Dec, autopilot 1216-0350-p7, Sonnet, handed over at the context budget)

**Uncommitted on `main`, all of it in the tree** (new: `core/portfolio/buys_view.py`, `tests/unit/test_buys_view_portui4.py`).

## Done
- `buys_view.build` + `GET /portfolio/buys` (`portfolio_api.py`, above `/scorecard`); `costs.as_written` rename.
- Folded row `BuysFold` (end of `portfolio-compare.jsx`, mounted in `portfolio.jsx`), styles `.pf-buys-*`, sw v22, 3 browser tests.
- Docs (TECHNICAL_DESIGN, AUTOPILOT_GUIDE, guide 11-W), map + viewer + Atlas rebuilt.
- Opus check (xhigh): CHANGES, 2 must-fix; both fixed in the backend, tests first. 36 unit tests pass.

## Exact next step
1. Screen, for the new fields: `verdict.state == 'unavailable'` -> "The Nifty 50 could not be read" (today it would crash on
   `gap` null in `buysVerdict`); `verdict.left_out > 0` -> "N more could not be valued and are left out"; a buy's `priced_on`
   -> "priced at the close of <day>". Browser tests for them; pin "11.8" (test accepts 11.7 too).
2. Opus's design points: question as a readable title; theme colours for green/orange in dark (3.1:1 now); mute ahead/behind
   colours until matured; "bought at least 30 trading days ago"; footer: dividends are on the stocks only, the Nifty is without.
3. TECHNICAL_DESIGN's paragraph still says "a bar at most 7 days old": the limit is gone. Rebuild Atlas after editing it.
4. BACKLOG: split vs shares with no row in `_fit`; route marks all holdings, not only picks'.
5. Screenshots again (4), then a fresh Opus check of the final diff (**still owed**), guarded full suite, receipt, commit.
