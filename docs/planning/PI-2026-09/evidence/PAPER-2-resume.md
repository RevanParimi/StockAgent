# PAPER-2 resume (after autopilot 1222-0856-p10, Sonnet)

**Done** (receipt [PAPER-2.md](PAPER-2.md), "Phase 3"), outside git in `/home/coder/project/paper/experiment/`: third and fourth Opus checks accepted `live.py` (183 tests green, `tests/`);
Opus 5.6 trials of arms A and D clean; `AMENDMENT-1-FILED` created; the draw is in `draw.json` (10 pilot, 20 controls, 42 left).

**Decisions:** reviews start with the full model ID (`live.MODEL_IDS`, 5.6); every second paid API failure on a slot is a failed try. Amendment 2 names both IDs, says the card's judge (Opus 5.5) and the pool's builder models predate the 5.6 pin.

**Files:** `live.py` (all), `expt.py` (hash filed, do not change: `drive`, `attempts`, `validate_plant`), `EXPERIMENT-CARD.md` sections 2, 3, 6, `draw.json`.

**Exact next step:** (1) write the planting driver: Sonnet session at high effort, one change and one class at a time (`expt.attempts(..., segment='pilot')`), `validate_plant`, a witness script, then the survivor check
(`--only main`, baseline rerun, `--only browser`), ledger rows of kind `planting`; tests first, Opus check (checker, xhigh) before its first paid run. Own guard: see the receipt's last paragraph.
(2) Pilot: run `item_copy` on all 10 items, then `expt.drive` with `live.review`, pilot stop $285, one at a time; have the drive call checked. (3) Amendment 2 draft, PAPER-3's estimate.
No failing tests. Known gap for the paper: raw sockets pass the regex layers (best effort).
