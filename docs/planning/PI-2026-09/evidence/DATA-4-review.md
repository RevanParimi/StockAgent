# DATA-4 — fresh-session review

Story: [DATA-4](../stories/DATA-4.md) · build sheet: [DATA-4](DATA-4-implementation.md) · lane: decision path (it writes the advice and trade records).
**Fresh session:** autopilot `1231-1221-p18`, Opus 5.6, 31 Dec 2026; it built none of the story.
**Verdict: no critical, high or medium finding. Accepted at `68f11900` on two conditions:** its full suite passes on that commit (queued in the clean copy at
12:22 IST, behind main's push), and the two runs under "Owed" show what they should.

**This review only read.** The runner was testing main's push from start to end, so no test, script or replay was run here. Results quoted from the
build sheet are the builder's, not checked again.

## Input

`git diff 8b0a1357 68f11900 | sha256sum` = `d6a7165ca705fda0…`. Read whole but for the generated map files (`model.json`, `atlas.html`, `TREES.md`): 30
product files, the new test file (43 tests), three older tests, documents, the map's written parts. Main has moved in documents only since `8b0a1357`.

## Contract checked, by reading

| Question | Followed through the code | Result |
|---|---|---|
| Can it change a verdict, size or price? | the four advice fields are set after `gated_decide` and the narration, just before `append_advice`; the trade's three are arguments of the record alone | no reader takes them into a decision; a failure costs only the fields |
| Does `advice_runs` name what the rules read? | set against `holding_score`, `top_up_wait` and the evidence's `research_run_at`: same readers, same cut at the session's close, same guest readers | same rows; an analysis saved after the close is not named |
| The same day reviewed twice | `append_advice` only appends; `make_txn_id` does not hash the new id | a second review writes a new row and books nothing; the first trade's advice is still in the ledger |
| A re-dive with no run id | `apply_redives` always overwrites | no old run beside a new verdict |
| An old telemetry database, or one whose migration met a lock | `_migrate`, then `_insert`, which drops a missing column and tries again | the row is written either way; the loop ends, one column fewer each time |
| Nested stamps and threads | `calls_about` inside a run, a run inside `calls_about`, the shadow's page threads | the open run wins; each page thread has its own copy of the context |
| Who is shown `versions`? | every route that returns a whole report, advice, idea, trade, screen or digest | none; `/discovery/screen/latest` holds candidates, not dives; the digest takes named fields and the trades' ids |
| The stamp's sector and switches | `SECTOR_NAME` of all five paths is a key of `SECTOR_SPECS`; the exit rule is read with the pipeline's own fallback | right prompt text for each |
| Would the tests fail for the original fault? | the walk goes through the real `analyse`, pipeline, advisor and executor; expected ids are planted, not computed by the code under test | yes; the three older tests hold only the id and the time still |

## Findings

| # | Severity | Where | What | Disposition |
|---|---|---|---|---|
| 1 | low | `scripts/ops/run_cost.py:80-111`; `docs/TECHNICAL_DESIGN.md:6286` | The design says a run's own cost leaves the `measure:` rows out. It does not: `run_report` sums every row of the run id. Until now the bare judge's, the challenge's and the two shadows' requests carried no run id; with DATA-4 they do, so a run's requests, cost and credits read higher than before. Its last lines still say the search shadow's requests are in no run. It moves no buy, sell, size or grade | B-418; the design's sentence is put right with the merge |

## Owed, by the session that merges (it did not build the story either)

1. `analysis_data/data4/run.sh 8b0a1357 68f11900`: 0 differences for the mixed, flat and falling prices, and for old against old.
2. On a scratch book: review a day that books a sale, then review the same day again. Expected: two advice rows with two ids, one trade, its
   `advice_id` in the first row, and `walk_back` reaches the analysis.

## Production

Watch `DATA-4-W1` (`trade_leads_to_analysis`, 10 trading days) opens at the merge. One honest failure to expect: a sale of a stock whose only analyses are
from before 16 Oct, which kept no report, names no run and counts as wrong.
