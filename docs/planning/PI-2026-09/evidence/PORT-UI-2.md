# PORT-UI-2: period chips, the size-matched yardstick, change markers, before vs after

Story: [PORT-UI](../stories/PORT-UI.md) part 2, P1. Origin: the owner, 9 Dec 2026 (CLAUDE.md
section 9: period filters "to analyse if our new changes are actually working"). Profit-path step:
**measure**. Lane: **light** (a read-only screen and a read-only endpoint field: no buy, sell, size,
grade, ledger or access change). Built in autopilot `1209-2142-p8` (Sonnet 5.5, high); the seven
fixes of the first Opus check and the closing steps were done in `1209-2203-p9` (Sonnet 5.5, high),
9 Dec 2026. Base revision `60d9861`. **Accepted without a fresh-session review**, after two Opus
checks of the diff (below).

## Change (as shipped)

- `core/portfolio/period_view.py` (new, read only): `load_changes` (the dated list in
  `config/decision_changes.yaml`), `yardstick`, `before_after`, `build`. A bad input reads
  "unavailable" with its reason, never a guess.
- **Yardstick, money-weighted** (the first build used each index's plain move; the first Opus check
  found it misread deposits): the same deposits (`results.capital_flows`) are each put, on their own
  day at that day's stored close, into YARD-1's four size indices in the size mix of today's holdings
  at cost, and the return over the chip's dates uses `vs_nifty`'s formula. A deposit that could not
  be valued, or a day with no stored close in a needed index, makes it unavailable. It reads
  YARD-1's stored closes only; the network is never touched on a page load.
- **Before vs after**: per change, the portfolio against the Nifty (`results.vs_nifty`) before the
  change (told whenever a valuation exists) and from the last valuation before it; the picks' closed
  trades split by closing day; "too early to judge" below `MIN_TRADES` (10) with a recorded cost on
  each side; above it both sides, no cause claimed.
- `portfolio_api.py`: `RANGE_POINTS` gains `All`; `/portfolio/performance` carries `period_view`;
  the deposits are valued once (`results.portfolio_vs_nifty(flows=)`, new optional argument) and
  shared by the comparison and the period view. A failure in the period view leaves it null.
- `portfolio.jsx`, `styles.css`, `sw.js` (v19): chips on every size (type button, `aria-pressed`,
  36 px tall), the yardstick line ("same deposits"), dashed marks on the curve and a "Went live"
  line, the fold "Did a change work? · before vs after" (labels through `saPlainWords`; the After
  side shows the figure's own start date). `demo-fixtures.js`, `UI_SPEC.md`, `TECHNICAL_DESIGN.md`,
  guide row 11-U, the curated map (M5.7) and the rebuilt map and Atlas say what the code does.

## Opus checks (fresh subagents, xhigh), read only

1. First (in p8, on the first build): **FIX FIRST**, seven items: the module missing from the curated
   map, a link in TECHNICAL_DESIGN, a yardstick that was not money-weighted, change dates, the
   "before" figure only when the change preceded the last valuation, deposits valued twice, chip
   markup. All seven applied in p9.
2. Second (p9, whole diff): **ACCEPT**, all seven verified; a scratch cross-check of 300 random accounts
   (deposits, withdrawals, deposits before and on the window's first day, 4 windows, 2 mixes): with
   the size indices given the Nifty's closes the yardstick equals the Nifty figure every time.
   New findings applied: a label with the internal word "regime" reached the screen (labels now plain
   words, passed through `saPlainWords`, a test scans the shipped labels); a test of deposits before
   the window (-12.0% by hand); the After side shows its true start date. The rest is B-252.

## Tests

- `tests/unit/test_period_view_portui2.py`: 25, every figure worked by hand in its docstring
  (the mid-period deposit +8.17% against a plain +10.0%; deposits before the window -12.0%;
  unvalued deposit and missing close unavailable; before and after; too early; the endpoint,
  deposits valued once).
- `tests/frontend/no_invented_figures.test.mjs`: 54 of 54 (chips, yardstick, marks, fold, no sideways
  scroll at 390 px, chip markup).
- Guards: `check_kt_docs`, map `check.py`, broad-except OK.
- Guarded full suite on the final tree: see the end of this file.

## Screenshots (demo data; not committed)

`analysis_data/portui2/chips-390.png` (phone, chips, yardstick, marks, fold open), `chips-390f.png`
(phone, folded), `chips-1280.png` (PC). Phone: the chips are 36 px tall and sit under the return
figure; the dashed Nifty line and the "Went live: FLOOR-1 + FIX-043 (19 Jan)" line show under the curve.

## Not proven on production

The yardstick reads only what YARD-1 stored; between the 16:30 review and the nightly audit it can
read "unavailable" (B-250, B-252 g). The screen needs the owner's walk-through (guide 11-U).
After the deploy, a read-only look at `/portfolio/performance` should show `period_view` with a
yardstick figure for at least one chip (no watch registered: B-250 decides whether the fill is needed).

## Guarded full suite, final tree

`guarded_suite.py`: **PASS (exit 0)**: main 9,788 passed, 5 skipped, 1 xfailed (538 s, peak anon
1,452 MB); browser 62 passed (1,210 s, peak 1,995 MB). Run after every code change of this phase
except the receipt, STATE, HANDOFF, BACKLOG and story-file records, which follow it; the document
checks are re-run on them (below).
