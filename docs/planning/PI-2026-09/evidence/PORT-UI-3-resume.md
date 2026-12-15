# PORT-UI-3 resume (autopilot 1216-0112-p4, Sonnet; context budget hit, built part way)

Branch main, **the code is uncommitted** (15 files in the tree; commit after checks): new `core/portfolio/compare_view.py`
and `src/frontend/prototypes/portfolio-compare.jsx`; edits to `period_view.py` (size_equivalent, Saturday = Friday close),
`portfolio_api.py` (`_sensex` seam, `compare` key), `portfolio.jsx` (answer card, chart, matrix, `MoneyCard`, plain labels in
before/after), `styles.css` (`pf-cmp-*` at the end), `index.html`, `sw.js` v21; unit tests: `test_compare_view_portui3.py`
(15 pass), +2 Saturday tests (seen failing first), four files patch `papi._sensex`; `no_invented_figures.test.mjs`
rewritten for the new screen: **it does not run yet** (`node --test` says 1 file-level failure; `node --check` is clean).

Done: server comparison (4 periods 1W/1M/3M/Start, lines you/nifty/sensex/size, last point = matrix cell =
`results.vs_nifty`, a test), Saturday close fix, frontend written, unit tests green.

Next, in order:
1. `node --test --test-concurrency=1 tests/frontend/no_invented_figures.test.mjs 2>&1 | head -60`; read the first
   error (browser launch? a fixture const used before defined?); fix; make the new and old portfolio cases pass
   (other cases in that file may have used the dark hero: `pf-hero`, "Capital added").
2. Screenshots (UI-1 script, phone and PC, light and dark), look at them against DESIGN.md.
3. Not done: **B-285** (settled closes on disk; failing test first); docs (UI_SPEC, TECHNICAL_DESIGN, KT, guide row,
   curated map for compare_view.py, regenerate map, rebuild map and Atlas). Demo mode keeps the old hero.
4. Opus check (Agent, model opus, xhigh) of the whole diff; fix findings; guarded suite; `autopilot.sh proof`;
   receipt `evidence/PORT-UI-3.md`; commit; open the screen on a phone-size browser after the deploy.
Owed: the Opus check (Sonnet built this).
