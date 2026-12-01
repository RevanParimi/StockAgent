# FLOOR-2 — The active share grows only on measured edge (in shadow first)

Priority: **P1** · Scope: **owner decision** of 2026-12-01 ("approve the benchmark floor") ·
Estimate: **3 points** · Lane: **decision path** (Opus, fresh-session review)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: **ATTR-1** (its
recommendation), **FLOOR-1**.

## Why

The active picks carry the whole book's risk before any evidence says they have an edge. A rule
fixed in advance should size them by measured edge against the index, so the book cannot drift
far behind the market for long.

## What it does

1. A rule, written before any data is read for it: the active share's target moves between a
   floor and a ceiling (for example 40% to 80% of equity), stepping up when the active picks beat
   the NIFTY 50 and the size-matched index over a rolling window, and down when they trail; the
   rest sits in the ETF (FLOOR-1). Exact values come from ATTR-1's recommendation.
   *From ATTR-1's fresh review (F1):* the active picks are companies only. The FLOOR-1 ETF
   and any other fund the book holds are never counted as picks, nor bucketed by size.
2. **Shadow first:** each day the rule's target is computed and recorded beside the current one;
   nothing is traded on it. The scorecard shows what the book would have held.
3. Switching it on needs the owner's word, after at least four weeks of shadow rows.

## Acceptance

- The rule stated in plain words and pre-registered in the receipt before any shadow row exists.
- Tests on made-up markets: a leading active sleeve grows, a trailing one shrinks, within limits.
- A fresh-session review; production check FLOOR-2-S1 after four weeks of shadow rows.
