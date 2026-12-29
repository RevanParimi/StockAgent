# DATA-4 — Every decision says which analysis and which code made it

Priority: **P1** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **decision path** (it writes the advice and trade records; it changes no
buy, sell, size or verdict). Status lives in [STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026, in a manual chat. Facts: [module by module](../evidence/DATA-MODULES-2026-12-29.md).

**Goal.** From any trade made after it is live, one step leads to the advice, one to the analysis, one to its searches and model calls.
**Cost.** One phase and a fresh review. A few bytes a row; no new store, no call to a model.
**Worth it.** Yes, first of the DATA cards. Today 14 of 72 trades made on an advice can be followed back, and a lost link cannot be made later. The learning, the
paper trail a regulator asks for and "did this change help?" all need it.

## What to build

1. **Advice:** always write `source_run_ids`. `core/portfolio/pipeline.py` has them (`signals.forecast_run_ids`) and drops them when the gate did
   nothing. An advice id of its own: today `date|stock|hash` stands for more than one row in 45 of 1,070 cases. The old reference keeps working.
2. **Trades and dives:** the advice id, or the dive's run id. A trade without an advice (parked cash) says so by kind.
3. **Code version:** one small stamp (git commit, model, prompt version, the switches that decide) on analysis, forecast, advice and dive. `job_runs`
   already reads the commit. SA-013 owns the forecast's own identity: use its names, do not build it twice.
4. **Model calls:** `llm_calls` gets the run id and the stock (0 of 28,490 have one); outside requests the same where a run is open (38% now).
5. New times are written with their zone; `scores.db` has none.

## Done when

- A test makes an analysis, an advice and a trade, and walks back from the trade to the searches. It fails today.
- On a copy of a full day's data every verdict, size and price is the same before and after, byte for byte apart from the new fields.
- An old row without the fields still reads. Nothing is filled in by guess: an old link stays "not known".
- **In production, 10 trading days:** every trade made on an advice leads to its analysis.
