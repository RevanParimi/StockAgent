# CTX-1 — Fit the context-cost model to the harness log (research)

Priority: **P2** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light**
(research; read-only; no live change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner, 9 Dec 2026 (code-server
CLAUDE.md section 9, bullet CTX-1); filed from the owner's inbox on 11 Dec 2026.

**When:** after the planned work.

## What to do

- Fit the context-cost model (re-read cost = calls × average context; a fixed start of about 46K
  tokens) to the harness log (`autopilot/LOGGING.md`), with that log's prices.
- Test the square-root reset hypothesis on paper first, and check the literature.
- Read-only, no live change. A replay test only by a later card.

## Done when

The receipt gives the fitted model with its error on sessions it was not fitted to, says whether the
square-root hypothesis holds on paper and what the literature says, and proposes (or rejects) the later
replay card.
