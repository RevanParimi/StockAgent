# FLOOR-1 — Idle cash held in a NIFTY 50 ETF, not in cash

Priority: **P0** · Scope: **owner decision** of 2026-12-01 ("approve the benchmark floor") ·
Estimate: **3 points** · Lane: **decision path** (changes how the book's money is held; Opus,
fresh-session review)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: none (independent of
ATTR-1). Background: [the audit](../../../audit/2026-12-01-decision-path-audit.md), gap 2.

## Why

The book keeps about 20% in cash in calm markets (deployment target 80%), and that cash earns
nothing while the benchmark is fully invested. In any rising market the book trails by design.

## What it does

1. After the 16:30 review's trades, cash above the floor (₹10,000) buys a NIFTY 50 ETF (NIFTYBEES)
   at D's close, in whole units, paying the same costs as any trade.
2. Before any buy needs cash (ADD, SWITCH, idle-cash deployment), ETF units are sold first, at the
   same close, enough to fund it; then the buy runs its usual checks.
3. **Regimes keep their purpose (decision taken 1 Dec, recorded):** in RISK_OFF and MACRO_CRISIS the
   regime's de-risking stands: the share above the regime's target stays in cash, not in the ETF.
4. The ETF is not a stock idea: it is outside the position (10%), sector (30%) and holdings-count
   limits, never advised, never on the shelf; corporate actions and NSE surveillance still apply.
5. The scorecard and digest show it as "parked in the index", and the plain words say why.
6. Switch `portfolio.park_idle_cash_in_index` (default off; on for the owner's book at deploy).

## Acceptance

- Tests: cash above the floor is parked; a buy sells ETF units first; RISK_OFF keeps cash; costs
  are paid; a re-run never trades twice; the ETF never counts toward limits or the advisor.
- The executable-price check covers the ETF trades.
- A fresh-session review; production check FLOOR-1-W1 after the first week.
