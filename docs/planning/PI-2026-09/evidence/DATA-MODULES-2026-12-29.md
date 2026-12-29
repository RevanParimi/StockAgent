# The data layer, module by module (29 Dec 2026)

A second look at [the first plan](DATA-RESEARCH-2026-12-29.md), at the owner's word: one technique will not fit every module. It does not.
**[M]** is measured in production that evening, read only, counts and field names. The rest is read from code.

## What was wrong in the first plan

| # | The first plan said | What the data says | Now |
|---|---|---|---|
| 1 | Treat it all as logs | Six kinds of record, below. Only one is a log | each store is given its kind first |
| 2 | Close a day at night, never count it again | All 9,013 advice results come after their day, 5 to 132 days later at the median, by horizon [M]. Closing at night gets **every one** wrong | a day stays open as long as its kind needs: 140 days for results |
| 3 | Keep a daily p95 | The mean of daily p95s is up to 23% off the true one [M]; countable steps (each 10% wide) are within 5% [M] | store the steps, work out the p95 when asked |
| 4 | Decisions 5 years in the archive; personal data never there | **Contradiction:** every advice, trade and case row names a user [M] | the archive holds a random number per account; the list that says who it is stays on the volume and is erased with the account. Counsel must say which wins, the 5 years or the erasure |
| 5 | Better history helps the learning | A trade can seldom be followed back to its analysis: **14 of 72** trades made on an advice [M] | write the link when the decision is made: DATA-4, first |

## The six kinds

| Kind | What it means | How it becomes a number | Example |
|---|---|---|---|
| **Event** | happens once, never changes | counted the next night, closed | a model call, a request, a warning |
| **Result** | the answer to something earlier | counted on the day of the **question**, which stays open | was this advice right after 30 trading days? |
| **State** | one file, written over | the changes are counted, the state is not | a stock's lessons, the shelf |
| **Ledger** | money or a promise | never summed as a source; a sum must agree with it to the rupee | trades, advice |
| **Copy** | can be fetched or built again | only its size and age | exchange price files (108 MB, the largest store [M]) |
| **Text** | free words | the pattern is counted, the words stay | console lines |

## The twelve modules

| Module | Main records | Kinds | The gap that matters | What to do |
|---|---|---|---|---|
| M1 Platform | accounts, sign-ins, warnings | state, event | 17% of warnings know their analysis [M]; the others come from outside one | count by pattern; accounts never leave the volume |
| M2 Data | prices, requests to outside, `search_shadow` | copy, event | 38% of requests know their analysis [M] | prices: size only. Search results: keep, they cannot be fetched again |
| M3 Research | `score_history`, `analysis_rich`, run summaries, data health | event | one analysis is written **four times** (about 14 KB and 8 KB for the two largest [M]); `analysis_rich` has no reader in the product; its times in `scores.db` carry no zone [M]; what went into the model is kept nowhere I found | one full record, the others point to it |
| M4 Learning | forecasts, reviews, lessons | state, result | the forecast names its run since October: 100%, before that almost none [M]. Files are rewritten each day; the old version goes to `.dropped` files (267) | never flatten to numbers. Keep whole months, with their versions. Forecast ids are SA-013's |
| M5 Portfolio | advice, trades, cases, digests | ledger | the run ids are known when an advice is written and thrown away: **1 of 1,115 rows** has one [M] (`pipeline.py`, `source_run_ids` only when the gate acts). 45 of 1,070 advice references stand for more than one row [M] | DATA-4 |
| M6 Discovery | dives, screens, shelf | event, state | a dive row has no run id; its fields changed four times [M] | DATA-4; read by version |
| M7 Events | company events | event | dated by the event, not by when we knew it | count by both dates |
| M8 IPO | verdicts, demand | event, result | no stock name at the top of a verdict row [M] | leave as it is: small and kept 1,200 days |
| M9 Delivery | outbox, alerts | event, ledger | delivered or not is known, read or not is not | count sent, failed, delay |
| M10 Interface | (none of its own) | event | **how long a page took is only in Railway's log**; which screens people use is recorded nowhere | count both from DATA-2 on, by screen, never by person |
| M11 Measurement | results of advice, size grades | result | three fields for outcomes in the advice row are empty in all 1,115 [M]; the real ones are in another file | the first users of the "result" kind |
| M12 Operations | job runs, error backlog, backups | event, text | job runs know the code version; **no analysis, advice or trade does** | DATA-4 |

**So these questions cannot be answered today:** did a change of code or prompt make the advice better? Which searches led to a losing trade?
What did an advice cost in model calls (no model call names its analysis: 0 of 28,490 [M])?

## Order

1. **DATA-4, before all others:** a link that is not written today cannot be made up later.
2. DATA-1 (safety), then DATA-2 with the kinds above, then DATA-3.
3. Not worth doing: one format for all stores, or a single database for them. The kinds differ for good reasons, and 17 files of the learning read them.
