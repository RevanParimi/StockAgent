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
