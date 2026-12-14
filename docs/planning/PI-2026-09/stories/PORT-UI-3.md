# PORT-UI-3 — The Portfolio screen answers "are we beating the Nifty?" first

Priority: **P1** · Scope: **planned**, after FRESH-1 · Estimate: **5 points** (provisional) · Lane: **light** (a read-only screen).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 14 Dec 2026: "it looks very confusing to compare our
progress with nifty 50 or sensex ... put some click and open things and comparison matrix much better way, the graph itself is 2 lines without
proper UI ... Lets focus here more". The clickable mock-up with simulated figures is `/home/coder/project/portfolio-ui/mock.html`, pictures in
`shots/` beside it (outside the repository; copy what you need into `docs/` when building). Read the owner's taste first (DESIGN.md, UI checklist).

## What to build (replaces the dark hero and its chart)

1. One sentence: "You are N points behind/ahead of the Nifty 50 <period>", then the value and the date of the prices.
2. The chart: every line starts at 0% at the period's start, with an axis, dates, a touch read-out, lines that switch on and off (you,
   Nifty 50, Sensex, same-size companies) and a second view, the gap in points. Today it draws rupees squeezed to the box with no axis, so a
   2.7 point gap fills the whole chart.
3. Side by side: rows you / Nifty 50 / Sensex / same size (later: the second book, for the owner only), columns 1W, 1M, 3M, start; each cell
   the return and the points you are ahead or behind. Tapping a column sets the chart.
4. "Where the money is", then folded rows: profit, costs and tax; trades; holdings. Nothing is removed, it moves in.
5. No story ids on the screen ("FIX-042 + FIX-055"): numbered dots with plain words from `decision_changes.yaml`.

## Server

- Sensex through the same class as the Nifty (`BenchmarkSeries`, ^BSESN) and the same deposits. Each point of a line is the chip's own
  money-weighted figure to that day, so the **last point equals the chip and the matrix cell (a test).** The main book took a large deposit in
  November: never plot value against a deposit as growth.
- "Size-matched index: unavailable (the NIFTY MIDCAP 150 close for 2026-07-11 is not stored yet)" shows on the owner's phone: 11 Jul is a
  Saturday. Backfill YARD-1's closes from the start, use that day's previous session, or say "from <date>".
- The first open after a deploy takes 9 to 12 s (BACKLOG B-285, read 14 Dec): fix it before or with this card.

## Done when

Light and dark, phone and PC screenshots through UI-1's script, no invented figures, a fresh design reviewer reads them, the full suite and
guards pass, the screen is opened on a phone-size browser after the deploy.
