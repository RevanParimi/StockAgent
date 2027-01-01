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

## The owed runs, on main merged in (1 Jan 2027, autopilot `0101-0704-p1`, Opus 5.6; it built none of the story)

Main's code had moved (FIX-097, FIX-099, FIX-104, SA-028), so main `17180d90` was merged into the story: **`0a9dd0a5`**. One conflict in code,
`core/portfolio/pipeline.py`: FIX-097 sets `signals.broken` just before the narration, DATA-4 runs the narration inside `calls_about`; both kept, in that
order. The map and the Atlas were made again. The cost sentence of TECHNICAL_DESIGN now says what `run_cost.py` does (B-418).
The story's added and removed lines under `core`, `services`, `src` and `tests` are the same set as at `68f11900` (`a4efee984d093520`, both).
Main's other changes were read for what the review had checked: no new route returns a whole report or advice, and no new code reads the new fields.

| Check | Result |
|---|---|
| `proof main..story/DATA-4` | proven, 0 not proven |
| story tests, the three older ones, FIX-097's and FIX-099's | 302 passed, 0 failed |
| Owed 1: 29 Dec reviewed by main and by the merge, 49 advices, prices mixed, flat and 18% down | every verdict, size and price the same; only the new fields differ |
| the same, old against old | 0 differences |
| time of `advice_runs` on the real-size database | 0.3 s for 49 holdings, slowest 0.03 s |
| Owed 2: the day reviewed twice on one book, prices mixed and 18% down | no trade booked twice (87 stayed 87); every advice row has an id of its own; every trade on an advice names a row of the first review |
| `walk_back` from those trades | 72 of 72 reach their analysis |

`compare.py` counted one difference in the mixed prices: an old console log zipped by the run. Its text is the same in all seven runs; the zip's header
keeps the second it was made. Scripts: `analysis_data/data4/run.sh 17180d90 0a9dd0a5`, `twice.py` (this box only).

**The full suite passed on `0a9dd0a5`** (1 Jan, 07:20 to 07:45 IST, in the clean copy): 13,306 and 59 passed, 0 failed. Main's code had not moved since, so
autopilot `0101-0758-p3` merged it as `21501f9f`: outside `docs/planning` the merge is `0a9dd0a5`, byte for byte. **Accepted; both conditions are met.**

## Production

Watch `DATA-4-W1` opens at the merge, in `config/milestones.yaml` and STATE: check `trade_leads_to_analysis`, `since: 2027-01-04T00:00:00+05:30` (the first
review after the deploy; later if it is not live by then, since a trade of the old code counts as wrong), `needed: 8`, `deadline: 2027-01-22`. Why 8:
December had about 1.3 such trades a trading day, so 8 is some 6 to 10 trading days. One honest failure was expected, a sale of a stock whose only
analyses are from before 16 Oct; on the copy of 29 Dec all 42 held stocks have an analysis that names its run, so none is likely.
