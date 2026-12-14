# PORT-UI-4 — "Are the newer picks better than the Nifty?"

Priority: **P1** · Scope: **planned**, after PORT-UI-3 · Estimate: **3 points** (provisional) · Lane: **light** (a read-only screen).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 14 Dec 2026: "are the newer picks better than the Nifty?"

## What to build

Every buy, grouped by the month it was bought, against the Nifty 50 over the same days with the same money. **Sold stocks stay in** (leaving them
out flatters the result). The screen opens to the stocks. Under 30 buys of 30 sessions each: "too early to judge".

Reuse `results.py`, `idea_quality` and PR-019's grading. It is near PR-020 (the record page): build the figures once, for both, and read
PR-020's card before starting so the two do not duplicate.

## Done when

Tests on invented buys (a sold stock stays in; fewer than 30 buys says "too early"; the same money and days as the index); screenshots at phone
and PC size, light and dark; a fresh design reviewer; the suite and guards pass; opened after the deploy.
