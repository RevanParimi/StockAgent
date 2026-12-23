# PR-020 resume (light; parked 23 Dec)

**Done**, `aeb14eac` on `story/PR-020` (imports; nothing else run; **Opus check owed**):
`core/portfolio/record_page.py` (all); `services/api/routes/portfolio_api.py` `GET /portfolio/record`,
`_record_of`, `_marked_holdings` (shared with `GET /portfolio`).

**Decisions** (for the receipt):
- From 16 Nov 2026 for the default account, first deposit for others; whole-life figures stand beside the
  period's, so the start hides nothing (the book was down before it).
- Read-only: `build_row` / `scorecard_lines` functions, never `weekly_scorecard` (it writes). Executable
  prices are the stored rows; breadth over time is each stored week's `breadth`; worst fall is
  `loss_limit.walk`; conviction is the newest stored check; dive grades: default account only.

**Next, in order:**
1. In `record_page`: `n` (valuations) on each money row, `min_n` (`ideas.MIN_N`, 30) so the
   screen says "too few to judge" on a short period and on closed-trade averages.
2. `tests/unit/test_record_page_pr020.py`: equals `results.build_row` for the same dates (since start,
   closed, by reason, executable, ideas, breadth, loss limit); one week of data; missing figure says so;
   two accounts; route writes no file. Fixtures: `test_weekly_scorecard_pr002.py` 33-95 and
   `test_buys_view_portui4.py` 359-385 (`_client`).
3. Screen: new `src/frontend/prototypes/record-view.jsx` (sections = the card's 8, dates, n, "paper
   portfolio", research-not-advice); button in `portfolio.jsx` `PortfolioPage`; `index.html` script list;
   `sw.js` `SHELL` and `VERSION` v24; print CSS in `styles.css`. `fmtInr`, `fmtSigned`: `portfolio.jsx` 28.
   `window.saPlainWords` on reasons. Check phone and PC.
4. KT section 10 (TECHNICAL_DESIGN near line 3186), testing guide HT-08; map model + generate (new module,
   route), `check.py`; Atlas build; `evidence/PR-020-implementation.md`.
5. Suite beside the Opus check, guards, `npm run test:frontend:screens`, `autopilot.sh proof main..HEAD`,
   merge to main.
