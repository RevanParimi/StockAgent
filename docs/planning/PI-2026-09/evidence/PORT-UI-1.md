# PORT-UI-1: the Portfolio screen you tap to open

Story: [PORT-UI](../stories/PORT-UI.md) part 1, P1. Origin: the owner, 9 Dec 2026 (CLAUDE.md
section 9: "portfolio seems congested ... click and know the content"). Profit-path step:
**measure** (the owner reads the record). Lane: **light** (a read-only screen: no buy, sell, size,
grade, ledger or access change). Built in autopilot `1209-2015-p6` (Sonnet 5.5, high) and finished
in `1209-2047-p7` (Sonnet 5.5, high), 9 Dec 2026. Base revision `8d22530`. **Accepted without a
fresh-session review**, after three Opus checks of the diff (below); the finishing session did not
write the first build's code but did write the later fixes.

## Before

A phone screenshot on demo data (5 holdings, everything open), Pixel 7 size: **3,727 px**, about 4.5
screens; the holdings table (seven columns, 640 px wide) scrolled sideways. PC: 2,391 px, with
the "Our view" column clipped at the card's edge.

## Change (as shipped)

- `portfolio.jsx`: `HoldingRow` replaces the table. The closed row shows name, value, P&L % and our
  view (and the "no shares bought" note on a top-up that bought nothing). A tap opens the holding: its
  full symbol and sector, quantity, average buy and current price with their dates (SA-051), the profit
  or loss in rupees, our view (the review's tooltip as before), the written case (`.sa-holding-case`,
  PR-010), **Ask why** ("Why do we hold X, and what would change our mind?") and **Remove** (the same
  confirm and the same DELETE). `Fold` wraps new buys, trade history, closed trades, recent activity,
  changes of view and allocation in one row with its count; the alerts stay open on load. Folded cards
  stay mounted and `hidden`, so their state (a chosen stock in the trade history) survives a fold.
  The Trade history count is buys and sells only (deposits and dividends are not trades); the changes
  row reads "N changes · M misses" when forecast misses are in the card.
- `styles.css`: from 1024 px a five-column row with a header; **up to 1023 px a two-line row**
  (name and value, then view and P&L %), with no fixed widths and the header hidden, so a symbol is
  never cut and a large value cannot run into its neighbour (first built with fixed columns; the
  Opus check showed the name shrank to about 42 px at 360 px and on a tablet). Fold rows; the
  table's scroll rules removed; a fold's inner card has no second border or heading (the row names it).
- `sw.js` v18 (phones drop the cached screen and stylesheet). `UI_SPEC.md`, `TECHNICAL_DESIGN.md`,
  `TEAM_TESTING_GUIDE.md` (rows 11-J, 11-N, 11-O, 11-Q, 11-R changed to "tap"; **11-T** is the owner's
  walk-through of this story) say what the code does now; the Atlas page was rebuilt.

## After (demo data, same viewports, final tree)

Phone **1,743 px** (from 3,727; 47%); PC 1,037 px (from 2,391). Images (not committed):
`analysis_data/portui1/{before,after,final}-{phone,pc}.png`; `final-*` is the shipped tree. The phone
rows read, closed, one stock to two lines; the alerts card is the one open section.

## Tests

- New browser cases (`no_invented_figures.test.mjs`, 49 of 49 in all): the phone
  page loads shut (detail, written case and trade history not visible, a count on the row), no
  sideways scroll, a tap opens and shuts a holding and a section; a holding's Ask why sends its own
  question once; the closed row's name, value, P&L % and view; every section shut except the alerts;
  "no shares bought" on a closed ADD row; at **360 and 768 px** a 10-letter symbol and a
  ₹12,34,76,360 value keep every cell's text whole (each cell's `scrollWidth` within its box; this
  failed, as it should, when the value cell was squeezed to 40 px); the Trade history row does not count a
  deposit; Remove: dismissed sends nothing, accepted sends one DELETE for that holding.
- `member_screens.test.mjs`: the internal-word scan opens every holding and section on the Portfolio
  screen first, and requires the written case on screen. 17 of 17.
- **Guarded full suite on the final tree: PASS (exit 0)**: main 9,763 passed, 5 skipped, 1 xfailed
  (522 s, peak 1,431 MB); browser 62 passed (1,186 s, peak 1,989 MB). Both frontend node files pass
  (49 of 49; 17 of 17).

## Opus checks (fresh subagents, xhigh), all read-only

1. 9 Dec, `p6`: "fix first", 2 medium, 6 low: phone columns overlapped for a holding of ₹1 lakh or
   more; a top-up that bought nothing showed only ADD on the closed row; Allocation lost "share of the
   holdings"; focus ring clipped; test and doc gaps. All fixed.
2. 9 Dec, `p7`: "fix first": **medium**, the stock name was cut to about 4 letters at 360 px and
   unreadable on a 768 to 1023 px tablet, and the opened detail never repeated it (fixed: two-line row,
   `.pf-hold-title`); **medium**, the 360 px test compared fixed-width boxes and could not fail (fixed:
   text-fit per cell, 360 and 768 px, a long symbol); **low-medium**, "N trades" counted deposits
   (fixed); "0" over a changes row that held only misses (fixed); doc gaps (fixed); AllocationCard's
   0.0% for an unpriced holding was there before (B-246). Deferred as BACKLOG B-247 (no sign of an
   old price on the closed row), B-248 (test helper gaps).
3. 9 Dec, `p7`, on the fixed diff: **accept**, no high finding. One medium (this receipt described the
   old fix; rewritten here). Low items B-249: a 320 px date overlap in the opened detail, no test for the
   changes-and-misses label, the desktop value column's width at ₹100 crore, UI_SPEC wording.

## Not done

PORT-UI-2: period chips on every size (the hero chart is hidden on a phone), the yardstick, the
markers and the before-vs-after: [PORT-UI](../stories/PORT-UI.md), part 2. No production check: a
read-only screen; the owner's first look on a phone after the deploy is row 11-T of the guide.
