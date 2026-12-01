# ATTR-1 — Where did the September-November gap to the Nifty come from?

Priority: **P0** · Scope: **owner decision** of 2026-12-01 ("run the attribution") · Estimate:
**3 points** · Lane: **decision path** (an analysis that decides the next changes to what is
bought and sold; Opus, fresh-session review of the numbers)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: none. Background:
[the decision-path audit](../../../audit/2026-12-01-decision-path-audit.md), gap 1.

## Why

BUY ideas from September to November trailed the NIFTY 50 by about 13 points at 30 sessions
(PR-038), while the screen's cut beat the rest of the screen (PR-041). The loss happened after the
screen, or comes from what the whole universe did against 50 large caps. Every fix is a guess until
it is known which.

## What it does

Read only: stored screens, dive records (dives.jsonl), the shelf's events, the paper book's trades
and value history (production, read-only, at the owner's word of 1 Dec), and public NSE prices and
index closes (NIFTY 50, NIFTY 500, NIFTY Midcap 150, NIFTY Smallcap 250). No model calls, no writes
to production. Same price view as the screen (FIX-034: splits and bonuses converted).

For each screen from August to the latest one with 30 sessions after it, at 10, 30 and 60 sessions:

1. **Universe:** the screen's whole floor-passing universe against the NIFTY 50 and against a
   size-matched index (the mix of index returns matching the universe's size buckets).
2. **Screen:** the cut against the rest (PR-041's numbers, re-derived).
3. **Deep dive:** dived and shelved BUY ideas against (a) the cut's stocks not dived, (b) dived but
   not shelved, (c) the cut's top N by screen rank, N = the number shelved that week.
4. **Conviction:** returns by conviction band (0.55-0.62, 0.62-0.70, ≥ 0.70) with counts.
5. **The book:** its actual entries and exits against its ideas held for the same windows (timing),
   and the cost of the 20% idle cash against the NIFTY 50.

## Acceptance

- `evidence/ATTR-1.md`: a table per question, counts beside every mean, the median beside it, and
  a plain answer: which stage lost the money, and how sure (small n stated).
- One script re-derives every number from the records; a test on a made-up market.
- A recommendation for FLOOR-2's rule and for the audit's step 4, labelled as recommendations.
- A fresh-session review re-derives the headline numbers.
