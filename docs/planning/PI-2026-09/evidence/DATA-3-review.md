# DATA-3 step 1, fresh review

**Verdict: accepted at `74b0f9c2`, provided its full suite passes** (started 1 Jan 2027 in the clean copy; not finished when this
was written). No critical, high or medium finding in the product code. Until that pass the story stays `review_required` and unmerged.

**Who:** session 2, 1 Jan 2027, autopilot `0101-1445-p20`, Opus 5.6, fresh: it built none of DATA-3. It read the whole diff and the code around
it again and ran every check below itself. Session 1 (`0101-1439-p19`, also fresh) was cut before any test; its notes were used as leads only.

**Reviewed:** `git diff main...story/DATA-3` at `819eceb9`, 30 files, sha256 `b5ef3a29…750e`. Then two tests were added by this review (below): `74b0f9c2`,
sha256 of the same diff `4bb375b5…0f6d3`. Between the two only `tests/unit/ops/test_history_data3.py` and the map's commit stamp differ; **no product code**.

## What was checked, and the result

| Check | How | Result |
|---|---|---|
| No line is lost or doubled | own model: 5 files of 4 stores with random rows (late, torn, undated, not text), 7 runs, 1,515 nights, with a silent bucket, copies cut short or changed on the way, a copy gone bad at rest, kills between steps, a writer that holds the file over the rename, and the volume put back from an older backup. After every night the volume and the bucket (opened with the key and `pyarrow`, not the product's reader) are joined and compared with what was written | equal byte for byte every night; 146 month files left the volume |
| Nothing leaves too early | same model: each leaving needs that night's backup, every day closed in `metrics.db`, a last row over 90 days old, a sound copy | held each time; a month whose copy had gone bad never left |
| The reader gives the whole or raises | same model: 68 reads over random days; then the bucket silent | the rows written, in order; with the bucket silent it raised or needed nothing from it |
| Production's data (copy of 31 Dec) | own script: 272 files, 24,662 lines; objects opened without the product's code | 271 files the same bytes in the bucket, 1 still live (`analysis_readable.log`, written on 1 Jan), 0 lost; 8 stores' rows the same through `history()` |
| The daily figures | counted afresh before and after the rename (2,977 rows, 458 source-days); again after all months had left | the same; the kept figures unchanged |
| Do the story's tests hold the guards? | 12 guards of `history.py` taken out one at a time | 10 noticed, 2 not: finding 1, now 12 of 12 |
| Who reads the moved files | search of `core`, `services`, `src`, `scripts`, STATE, `milestones.yaml`, the runbooks | only the daily figures and the new command; three open watches name them (below) |
| Tests | `819eceb9`: the story's and its neighbours' 111 passed. `74b0f9c2`: the story's 45 passed; the 54 files that touch the map or the Atlas 834 and 981 passed, 1 skipped | pass |
| `proof main..story/DATA-3` | on `74b0f9c2` | proven: fails without the change, 113 pass with it |
| Guards | deletions, broad-except, watches, handoff size, resume | pass |

Not exercised: the real bucket (the first nights show it: `DATA-3-W1`), and two copies of the app running the night at once (the background
owner allows one; if it failed, the month would stay on the volume and be named, by reading).

## Findings

| # | Severity | Where | What | Done |
|---|---|---|---|---|
| 1 | low (tests) | `history.py` `roll` | Two guards stop a second rename onto a closed month. Without the first, a late row after a failed archive night would write over the month's file; without the second, a month in the bucket would be hidden from the reader. The code is right; no test failed without either | two tests added in `74b0f9c2`, each seen failing without its guard |
| 2 | low | `TECHNICAL_DESIGN.md` "Owner configuration" | A month that has left has one copy, which opens only with the key of its night. A new `BACKUP_ENCRYPTION_KEY` or bucket makes old months unreadable, and nothing says so | B-431 |
| 3 | low | `history.py:440`, `:337` | A month that fails for good also holds back that store's later months; a bucket that takes an object and never gives it back gets one more each night. Both are named, nothing is lost | B-432 |
| 4 | low | `metrics_cards.py:114` | The daily figures read the volume only, so the days of a month that has left cannot be counted again (a lost `metrics.db`, a new measure) | B-432 |
| 5 | low, older than this story | `TECHNICAL_DESIGN.md:5812`, `:5818`, `:5821`; `M12-operations.md:427` | They say 30 nightly copies, and that no bucket exists. Since DATA-1 the rota is 7 nights, 4 weeks, 12 months, and the bucket is in use | B-431 |

B-429 (rows missing from a day that reads closed) is about tables and the console. Step 1 moves neither; it stands before step 2.

## To accept (the next phase; it may be any session, the review is done)

1. Take `waits_for_run` out of DATA-3's row. `/home/coder/project/autopilot/autopilot.sh suite result 74b0f9c2`: only exit 0 is a pass. A failure:
   find the cause; a change to product code needs a fresh review of that change.
2. `git diff --name-only 74b0f9c2...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` must list nothing; else merge main in and run the
   suite on that commit first.
3. Merge `story/DATA-3` into main. In the records: `DATA-3-W1` in STATE and `config/milestones.yaml` (after the second night: last month in the
   index, no fault, no store in no class); the checks of `FIX-044-W1` (due 5 Jan, with its probe `analysis_data/fix044/prod_state_probe.py`),
   `FIX-098-W1` and `PR-021-W1` read `<name>*.jsonl`.
4. Step 2 (telemetry's large tables, `score_history_archive`, the learning's dated files) stays open as its own phase, with a fresh review.
5. The owner may now delete the copy of production's data: `! rm -r ~/work/data3` (HANDOFF).

**Accepted, 1 Jan 2027** (autopilot `0101-2337-p1`, Sonnet 5.6, records only): the full suite on `74b0f9c2` passed (13,399 passed, 5
skipped, 1 xfailed; 59 passed in the second part). Main had no code change since, so it merged as `1c32daa7` with no code difference from
the reviewed commit. Items 1 to 3 done; 4 and 5 stand. `DATA-2-W1` also reads `<name>*.jsonl`. The `FIX-044-W1` probe now reads every
dropped file of a folder in name order (on a two-file example it finds the step backward across the two files).

# Step 2, fresh review (2 Jan 2027)

**Verdict: changes requested at `7f3988ce`.** One medium finding: the card's first "Done when" (every reader answers the same before and
after) is not met for `run_cost.py`. Nothing is lost, doubled or removed early; the archive itself held in every check.

**Who:** autopilot `0102-0403-p12`, Opus 5.6, fresh: it built none of DATA-3. **Reviewed:** `git diff main...story/DATA-3-step2`, 26 files, sha256
`d7c6e784…bf99b`. Its full suite passed on that commit (13,543 passed, 5 skipped, 1 xfailed; 59 in the second part).

## Findings

| # | Severity | Where | What | To do |
|---|---|---|---|---|
| 1 | **medium** | `history.py` `rows_that_left`; `run_cost.py` `_rows_of` | Only one day either side of one time of the run is searched. But a run's id is used again weeks later: the reason judge (LEARN-1, `core/audit/reasons.py:603`) asks about a BUY dive 30 sessions after it, and about a holding after its sale, under the id of the first analysis (`calls_about`). Example: a dive of 20 Dec, judged on 3 Feb. On 1 Apr December leaves; the table still has the judge's row, so only 2 to 4 Feb is searched, and the command prints one request instead of the whole run, exit 0, no warning. Once both months have left, the judge's row is the one missing. Shown by two tests and on the production copy: of 91 runs, the 39 given such a call were the only ones that differed (16 after December left, all 39 after January) | fix, test first |
| 2 | low | `history.py` `_in_table` | The first id alone says "this month is in the table". If a `telemetry.db` older than 90 days is put back that ends inside a month that had left, `history()` gives half the month and no error (51 of 86 rows in the test). The 06:30 check does name the month each day, and the bucket holds every row | fix with 1: part of a month in the table is never passed off as the whole |
| 3 | low (tests) | `test_history_data3.py`, `test_metrics_bridge_data2.py` | Five guards can be taken out and no test notices: the day before the window in `_table_history` (a row from 00:00 to 05:29 IST), its `BEGIN` (a month that leaves between `_in_table` and the read), the month in `_closed_months`' `known` (two processes' rows interleave at a month's end), `sort_keys`, and `date(...)` in `_table`'s SQL (`2026-13-40`). The code is right in all five | a test for each |

**A way to fix 1** (the builder decides): keep the month's run ids in its manifest and search the objects that name the run. Then no day is needed, a run
with no summary costs no more than another, and callers pass no time. No table object exists in production yet, so nothing has to be migrated.
Searching from the run's start to the newest object also gives the right answer, with more downloads each month.

## What was checked, and the result

| Check | How | Result |
|---|---|---|
| No row lost, doubled or changed; none leaves early; a month goes whole | own random model: 6 runs of 150 nights, 2,958 rows (late by 95 to 200 days, unreadable times, three time zones, odd text and numbers), faults and kills in the upload, the check and the index write, a second writer during the compare. The bucket was opened with the key and `pyarrow`, not the product's reader | held every night; 149 objects left |
| `history()` over random days; every row of a run with no day given | same model | equal to the rows written, every time |
| Production's copy of 31 Dec, own script, times moved on 4 days, nights of 1 Apr, 2 May, 1 Jun | rows, whole months only, `history()`, `run_cost` of 65 runs, SQLite's integrity check | no difference; with a later call added: finding 1 and nothing else |
| Do the tests hold the guards? | 26 guards of the diff taken out one at a time | 20 noticed, 5 not (finding 3), 1 makes no difference for the UTC times the app writes |
| Who reads the table | search of `core`, `services`, `src`, `scripts`, STATE, the runbooks | the daily count, `run_cost.py`, `walk_back`; the one product caller of `walk_back` (a watch) passes no telemetry, so no bucket is read there |
| `walk_back` | reading | right today: it starts from the analysis's own time, and the later calls are no searches. It shares the function of finding 1 |
| B-429 (a), the allowlist, the documents, B-431 | reading; the three tests fail without the start row | right |
| Personal rows | the copy: 0 of 3,609 runs' stock names is anything but a symbol | no account, no typed text |
| Tests | the story's files and their neighbours: 61, 46 and 95 passed | pass |

Not exercised: the write lock's time (the builder measured 0.4 s), and the real bucket.

**The next review** reads the whole diff again. The scripts used here are on the box, `autopilot/runs/DATA-3-step2/review/` (`test_zz_review_data3s2.py`
shows finding 1, `test_zz_partial_data3s2.py` finding 2; they run from `tests/unit/ops/`).

# Step 2, second fresh review (2 Jan 2027)

**Verdict: changes requested at `77639b8c`.** Two of the card's conditions are not met, each shown by a test: one reader of the table still
answers differently after a month has left (finding 1), and text a user typed can reach the bucket for good (finding 2). The three findings of
the first review are fixed. Nothing was found that loses, doubles or removes a row early.

**Who:** autopilot `0102-0513-p15`, Opus 5.6, fresh: it built none of step 2. **Reviewed:** `git diff main...story/DATA-3-step2`, 26 files, sha256
`a86e0785…d64b518` (the builder's figure, worked out again). The full suite passed on that commit (13,556 passed, 5 skipped, 1 xfailed; 59 in the
second part); main has had no code change since.

## Findings

| # | Severity | Where | What | To do |
|---|---|---|---|---|
| 1 | low in effect, but breaks "Done when" 1 | `scripts/ops/run_cost.py` `latest_runs` | The list with no run id still reads only the table. A holding bought on the analysis of 20 Dec is sold in May, and the reason judge asks under that run's id. December has left, so the judge's row is the run's oldest one there: the list names the run first among "the runs started last", with the judge's date as its start, and the real tenth run drops out. Before the move it was not listed. And since that one run needs the bucket, a bucket that does not answer makes the whole list exit 2 with nothing printed | fix, test first |
| 2 | **medium** (privacy; cannot be undone) | `services/data/stores/log_store.py` `log_request_attempt`, `base_orchestrator.py` `_resolve_ticker` | When the model cannot name the stock (it is down, or gives no ticker), the run's `ticker` is what the user typed, and since DATA-4 every later request of the run is stamped with it. Example, run through the real functions: "Should I sell the 200 shares of my father Ramesh Kumar" stood in capitals in the December object. The card says free text that names a person is left out; `TECHNICAL_DESIGN.md` ("Accounts") says an erased account leaves nothing in the bucket this way. Nothing deletes from the bucket. How often it happens is not measured: the first review found only symbols in 3,609 runs, on a copy from before DATA-4 | fix before January leaves (night of 1 May), test first |
| 3 | low | `config/milestones.yaml`, `DATA-3-W2` | The watch needs four outputs kept **before** 1 April, but it is due on 2 April and the phase brief names a watch only from its due day. The "before" would be missed, and the check could not be made | an entry of its own for the outputs, due 20 March, deadline 31 March |
| 4 | low (documents) | `LEGAL_AND_COMPLIANCE.md:97`, `ARCHITECTURE.md:198`, `TECHNICAL_DESIGN.md:164` | They still say no off-site bucket is configured; one is in use since 29 Dec (DATA-1). B-431 is marked done | correct the three |
| 5 | low (by reading) | `run_cost.py` `main`, `offsite.py` `S3Store.get` | A download that breaks off midway raises `requests`' own error, which is an `OSError`, not an `OffsiteError`. The command then says "telemetry.db could not be read", which sends the reader to the wrong place. The exit code (2) is right and no figure is printed | name the bucket, with a test |
| 6 | nit | `run_cost.py` `run_report` | the summary query reads `ts` and nothing uses it any more | drop it |

**Ways to fix, for the builder to decide.** 1: a run that the index names in a month that has left began over 90 days ago, so it is not one of the
last started; leave it out of the list, and no bucket is needed. 2: at the writer, keep a request's ticker only when it has a symbol's form
(`run_cost.py` `_SYMBOL`), else NULL. Rows written between DATA-4's deploy and the fix stay: count them on production (read only, a count) and say
what becomes of them before January leaves. Changing the line only on its way to the bucket would make `history()` answer differently.
`llm_calls` and `run_summaries` can hold the same text; they do not move, so that is no part of this story.

## What was checked, and the result

| Check | How | Result |
|---|---|---|
| The whole diff | read: code, tests, allowlist, watch, the documents' changed words | findings above |
| Findings 1 to 3 of the first review | read: the month's run ids, `_held`, the join by id and time, the added tests | fixed |
| The races (a month that leaves while a reader works; a write during the compare; a kill before the commit) | by reading | right: the caller's rows are read first, the index next, the table's count last; the delete is one transaction |
| An older `telemetry.db` put back: whole month, part of it, ids given again | by reading | right |
| A bucket that fails | read `offsite.py`: a refused request, a wrong key and a cut object are an `OffsiteError`; a download that breaks off is not (finding 5) | always exit 2, never "no requests" |
| Findings 1 and 2 | three scratch tests on `77639b8c`, all failing as described | confirmed |

**Not run in this session** (its context budget was reached once the verdict was clear): the random model, the replay on production's copy, the
guards taken out one at a time, `proof`. The first review and the builder ran them; the next review runs them itself and adds `latest_runs` to the
replay, which no session has compared. Scratch tests, on the box: `autopilot/runs/DATA-3-step2/review2/test_zz_p15_*.py` (they run from
`tests/unit/ops/`).

# Step 2, third fresh review (2 Jan 2027)

**Verdict: accepted at `8881dd38`, provided its full suite passes** (started 2 Jan 08:55 in the clean copy). No critical, high or medium
finding. Until that pass the story stays `review_required` and unmerged.

**Who:** autopilot `0102-0841-p1`, Opus 5.6, fresh: it built none of DATA-3 and reviewed none of it before. **Reviewed:** `git diff
main...story/DATA-3-step2` after main was merged in, 32 files, sha256 `441f63d4…20ea0096`. Only the map, the Atlas and STATE differ from
`996ea8c7` in what the merge touched: the product code is the same. This review changed no file of the story.

## What was checked, and the result

| Check | How | Result |
|---|---|---|
| Every reader answers as before | random model; the expected answers come from **main's own** `run_cost.py` and `provenance._calls` on a shadow table that never loses a row. 4 runs, 1,520 nights, 8,000 rows: late rows, old run ids used again, three time zones, odd text, refused and cut transfers, kills after the upload, after the index write and during the removal, a write during the compare, an older `telemetry.db` put back (4 times), a silent bucket | equal each time: `history()`, a run's cost, the latest 10 runs and the whole list, searches and model calls |
| Nothing leaves early or is lost | same model, after the nights | held |
| Production's copy of 31 Dec | own script, two time shifts, nights of 1 Apr, 2 May and 1 Aug, 40 later calls under old ids; **all 390 runs**, the list, the history, the day figures, 50 walks | no difference |
| The write lock | 140,220 rows of one month, a second process writing through `log_request_attempt` | a write every 20 ms: 299 of 299 kept, longest wait 2.15 s (limit 5 s); every 2 s: 5 of 5, 0.63 s |
| B-429 (a) | 3,373 random tables, the windowed read against a full read | no difference; with rows written days late, an unreadable row is charged to more days in 2% of tables, never to fewer (finding 1) |
| Typed text | reading, the test through the real functions; the copy: 1,998 of the last 2,000 runs' stock names are on NSE's list, so real stocks keep their name | right |
| Do the tests hold the guards? | 18 guards taken out one at a time, those of the last fixes among them | 18 noticed |
| `proof`, six guards | on the branch | proven; pass |

Not exercised: the real bucket and production's disk (`DATA-3-W1`, `W3`, `W2`).
Scripts, on the box: `autopilot/runs/DATA-3-step2/review3/`.

## Findings

| # | Severity | Where | What | Done |
|---|---|---|---|---|
| 1 | low, older than this story | `metrics_cards.py` `_table` | a readable row written days late is outside the window, so an unreadable row before it is charged on to the next readable one. It can hold a day open for nothing; it never lets a day close wrongly | none needed |
| 2 | low | `history.py` `_leave_table` | while others write without pause the rows are compared under the lock: 2.15 s for 140,000 rows here. At about 2.3 times as many a month a writer could reach its 5 s and lose a row | B-441 |

## To accept (the next phase; it may be any session, the review is done)

1. Take `waits_for_run` out of DATA-3's row. `autopilot.sh suite result 8881dd38`: only exit 0 is a pass.
2. `git diff --name-only 8881dd38...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` must list nothing; else merge main in and run the
   suite on that commit first.
3. `git merge --no-ff story/DATA-3-step2`. The row: `reviewed_revision` `8881dd38eaaefa1807c275a18d256216c68cf055`, `merged_revision` that merge, nothing else in either.
4. The story is done (both steps): archive its entry, delete the resume file, make links to it plain text, and run
   `scripts/docs/check_kt_docs.py` before the commit: the push gate does not (HARNESS-43). The three watches stay open.
5. Then the owner may delete the copy: `! rm -r ~/work/data3`.

## Accepted, 2 Jan 2027 (autopilot `0102-0951-p3`, Sonnet 5.6; no new review)

`autopilot.sh suite result 8881dd38`: passed (08:56 to 09:23 IST; 13606 passed, 5 skipped, 1 xfailed; then 59 passed). No code had moved on
main since. Merged `--no-ff` as `bfc0b511`; its code is identical to `8881dd38`. Step 1 was reviewed at `74b0f9c2` and merged as `1c32daa7`.
Production: `DATA-3-W1`, `W2`, `W3` are still to be read.
