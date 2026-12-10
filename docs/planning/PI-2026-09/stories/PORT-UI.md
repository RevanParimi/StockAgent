# PORT-UI — A Portfolio screen you tap to open, with period filters

Priority: **P1** · Scope: **planned** · Lane: **light** (a read-only screen: no buy, sell, size,
grade, ledger or access change; accepted in its own session after an Opus check of the diff).
Origin: the owner, 9 Dec 2026 ("portfolio seems congested ... click and know the content";
"filters for last 1 month ... to analyse if our new changes are actually working"); CLAUDE.md
section 9 holds the words. Profit-path step: **measure** (the owner reads the record).

Status lives in [STATE.json](../STATE.json), not this card. Split in two (decided 9 Dec, one phase
each): **PORT-UI-1** (part 1) and **PORT-UI-2** (part 2).

## Part 1: PORT-UI-1, tap to open (done 9 Dec, [receipt](../evidence/PORT-UI-1.md))

A phone screenshot on demo data was 3,727 px, about 4.5 screens, everything open, the holdings
table scrolling sideways. Now: each holding is a compact row (name, value, P&L %, our view) that
opens to its figures with their dates, our view, its written case and "Ask why" / Remove; the
other sections (new buys, trade history, closed trades, recent activity, changes of view,
allocation) are folded into rows with a count; the alerts stay open. On a PC the page keeps its
two columns. `sw.js` v18.

## Part 2: PORT-UI-2, period chips and "did the change work" (done 9 Dec 2026, see evidence/PORT-UI-2.md)

Needs a read from the server, so it is its own story. Read first: `/portfolio/performance`
(`ranges`, `range_points`, `vs_nifty`), `core/portfolio/active_share.py` (the yardsticks: the NIFTY
50 and the size-matched bucket index, YARD-1), `DarkRangeTabs` and `ValueChart` in
`portfolio.jsx`. Chips today: 1W, 1M, 3M, 6M, 1Y, and the hero chart is hidden on a phone.

1. **Period chips on every screen size** (1W, 1M, 3M, 6M, All): the return of the portfolio against
   the NIFTY 50 and against YARD-1's size-matched yardstick over the period, as money-weighted
   figures that never read a deposit as a gain (SA-051's rule).
2. **Markers on the curve** for the day each decision change went live (FLOOR-1, SHADOW-1 ...),
   from one dated list kept in the repository (not typed in the screen).
3. **Before vs after** a chosen change, with "too early to judge" below a minimum number of closed
   trades (the minimum stated on the screen and in the card; no verdict from a handful).
4. Screenshots before and after, phone and PC (`autopilot/tools/ui_shots_seed.js`), in the receipt.
   Keep SA-051's figures with their dates; no invented figure (`no_invented_figures.test.mjs`).
