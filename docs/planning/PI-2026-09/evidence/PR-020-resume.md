# PR-020 resume (light; parked 23 Dec, second time)

**Done**, on `story/PR-020` (`aeb14eac`, `e4a99ed6`; **Opus check owed**, no suite, no guard):
`core/portfolio/record_page.py` (all, with `n` per money row and `min_n`);
`portfolio_api.py` `GET /portfolio/record`, `_record_of`, `_marked_holdings`;
`record-view.jsx`, the button in `portfolio.jsx` `PortfolioPage`, `styles.css` (end; print), `index.html`,
`sw.js` v24; `tests/unit/test_record_page_pr020.py` (15 pass), its fixture
`tests/frontend/fixtures/record_page.json`, two tests in `no_invented_figures.test.mjs` (pass).
Phone, PC and print screenshots were looked at; phone layout fixed after.

**Decisions** (for the receipt):
- From 16 Nov 2026 for the default account, first deposit for others; whole-life figures stand beside the
  period's, so the start hides nothing (the book was down before it).
- Read-only: `build_row` / `scorecard_lines` functions, never `weekly_scorecard` (it writes). Executable
  prices are the stored rows; breadth over time is each stored week's `breadth`; worst fall is
  `loss_limit.walk`; conviction is the newest stored check; dive grades: default account only.
- n under 30 valuations or closed trades reads "too few to judge"; the figure still shows.
- Opened from the Portfolio screen (no new nav entry). Scorecard lines are split into bullets.

**Next, in order:**
1. KT section 10 (`docs/TECHNICAL_DESIGN.md`, by `/portfolio/buys`, line ~3140); `docs/TEAM_TESTING_GUIDE.md`
   HT-08 (line ~273); `src/frontend/UI_SPEC.md` file list; map model + `generate.py` (new module, route,
   screen), `check.py`; Atlas build (`npm ci && npm run build` in `tools/architecture_map/atlas`);
   `evidence/PR-020-implementation.md`.
2. Suite (guarded, background) beside the Opus check (packet from `e798334c`), guards,
   `npm run test:frontend:screens`, `autopilot.sh proof main..HEAD`, merge to main.
3. After the deploy: open the live page as a phone and compare a figure with the weekly scorecard.
