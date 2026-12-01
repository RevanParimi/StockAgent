# Decision-path audit: screen → deep dive → shelf → buy, hold, sell (1 Dec 2026)

Asked by the owner on 1 Dec 2026: is every limit and rule in the path that picks, buys and sells
stocks a deliberate, tested choice, and what is missing? The owner's bar: a loss is acceptable if
it is smaller than the market's; trailing the general market after all these ideas is not.
Sources: TREES.md (the code's own logic and config values), evidence/PR-014-rollout.md,
PR-038.md, PR-041.md, stories/PR-017.md. No production read for this audit.

## 1. Which choices are tested and which are not

| Stage | The choice | Tested? | What the evidence says |
|---|---|---|---|
| Screen | Cut of 60 from ~1,100 | **Yes** (PR-041) | The cut beat the rest by +2.3 points at 30 sessions, in 12 of 14 weeks |
| Screen | Six signal weights (0.30 / 0.15 / 0.15 / 0.15 / 0.10 / 0.10) | No | Hand-set; which signal earns the money is the paused PR-030 |
| Deep dive | One model call, sector default weights, composite band ≥ 0.55 = BUY | **No** | Whether the dive beats simply taking the screen's top ranks is unmeasured; PR-017 began grading on 28 Nov |
| Deep dive | Conviction as a ranking | Read, not shown | Split at the median, the higher half did not beat the lower half consistently (30 vs 60 sessions reverse; small n) |
| Deep dive | One run per stock, no challenge | No | Model variance uncontrolled; "two runs must agree" (PR-025) and "challenge every BUY" (PR-024) are paused |
| Deep dive | Financial data depth | Partly | Statements via the bundle; reported financials with dates and full results documents (PR-021, PR-022) are paused |
| Shelf | Floor 0.55, 6 per sector, 45 ideas, 60 days | No | Thresholds hand-set; the floor relies on a conviction not yet shown to rank |
| Buy | Entry band close −3% to +2% | **Yes** (PR-038) | Refusing risen stocks did not cost: early fail, the band stays |
| Buy | Equal size 3.2%; 80% invested when calm; 20% idle cash | No | Idle cash earns nothing while the benchmark is fully invested |
| Hold | ADD needs the 30-day forecast path UP and 60% direction accuracy | No | Rests on the forecast, whose value is unproven (CLEAN-003, PR-048 deferred by the owner) |
| Sell | Stop 3×ATR clamped 8-22%; trailing stop after +10%; evidence exit | Partly | Evidence exit switched 23 Nov without waiting for its gate (owner, 14 Nov); judged at 8 weeks; "sold too early" is measured |
| Results | Against the NIFTY 50 only | Gap | Ideas are mostly mid and small companies; no size-matched benchmark exists in the code |

## 2. What the results say so far

- BUY ideas from September to November trailed the NIFTY 50 badly: at 30 sessions inside the band,
  own −7.3%, 13.0 points behind the Nifty (8% of sessions beat it, n 24), while the NIFTY
  50 rose 12.7% (9 Oct to 17 Nov). July and August ideas beat it, in falling months.
- In the same months the screen's cut beat the rest of the screen. So the loss happened **after**
  the screen, or comes from what the whole universe did against large caps. Which one is unknown.

## 3. The gaps, in order of how much money they can cost

1. **No stage attribution.** No one knows where the September-November gap came from: the universe
   (size against the Nifty 50), the deep dive's choices, the entry, or the exits. Every other fix
   is a guess until this is measured.
2. **No benchmark floor.** Nothing structural keeps the book near the market. 20% idle cash lags
   any rising market by design, and the active picks carry the whole book's risk before any
   evidence says they have an edge.
3. **The deep dive is unvalidated.** It is the most expensive step and the one that turns 60
   ranked stocks into buys; its conviction does not yet rank winners.
4. **Wrong yardstick for skill.** A mid and small-cap selection judged only against 50 large caps
   mixes skill with a size bet.
5. **Rules that rest on the forecast** (ADD, two exits, TRIM's confidence drop) use a signal whose
   value is unproven.
6. **Hand-set thresholds** (screen weights, shelf floor, stops) were never fitted or tested.

## 4. Recommended plan (measure first, then change)

| # | Step | Kind | Needs |
|---|---|---|---|
| 1 | **Attribution study** of Aug-Nov: universe vs NIFTY 50 and vs a size-matched index; screen cut vs rest; dived BUY ideas vs the screen's top ranks that were not dived or not shelved; the book vs its ideas (entry and exit timing) | Read-only analysis of stored screens, dives, trades and public NSE prices | Owner's word (an analysis read of production records) |
| 2 | **Benchmark floor:** idle cash held in a NIFTY 50 ETF (NIFTYBEES) instead of cash; active picks earn a bigger share only when a pre-declared rule says they beat the index | Design, decision path | Owner's approval (changes how money is held) |
| 3 | **Size-matched benchmark** beside the NIFTY 50 in the scorecard and the auditor (Nifty 500 or Midcap 150) | Measurement | — |
| 4 | **Fix what step 1 finds:** if the dive loses value, rework it (two runs must agree, a challenge to every BUY, a prompt that does not punish momentum) or rank by the screen with the dive as a veto only; if exits lose, revisit the stops; if size explains it, cap small caps or widen the universe to large caps | Decision path | Evidence from step 1 |
| 5 | Retire forecast-based rules once a replacement is tested (PR-048, deferred by the owner) | Decision path | Owner's choices |

What can honestly be promised: no system can guarantee beating the market every month. What the
design can do is bound how far the book can trail it (step 2) and let active picks grow only on
measured edge (steps 1, 3 and 4).
