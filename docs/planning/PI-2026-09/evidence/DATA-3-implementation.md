# DATA-3 implementation (decision path; in progress, build sheet)

**Phase 1:** 1 Jan 2027, autopilot `0101-1210-p12`, Opus 5.6. Base `648b90d3`. Handed over at the context budget with the code drafted,
**compiled only: nothing has been run and no test is written.** Two new files, uncommitted in the checkout:
`services/data/stores/store_classes.py`, `services/data/stores/history.py`.

**Phase 2:** 1 Jan 2027, autopilot `0101-1219-p13`, Opus 5.6. Items 1 to 6 of "Left to do" built and tested. Handed over at the context
budget; uncommitted in the checkout (18 files, the list is in the resume file). Not done: items 7 to 9, the self-review of
the whole diff, `proof`, the full suite.

- **Tests:** `tests/unit/ops/test_history_data3.py`, 39 tests. With the neighbouring files: 198 passed, 0 failed.
  Before that all of `tests/unit/ops` and four files beside it: 1,668 passed, 4 failed; the four are fixed and were run again.
- **Changed in the draft:** an object in the bucket is never written over (a volume restored from an older backup has an older index); the
  night's own errors cannot reach the backup job.
- **The job:** `history.run` runs after the backup, also when the backup failed (then `backup_confirmed` is false and nothing leaves).
- **A test on main that breaks by date, fixed here:** `test_store_sizes_data1.py::test_a_night_is_kept_once_and_read_back` asked for sizes since
  1 Jan 2027; from that day on, a backup-job test run before it in the same process adds today's row. It now uses a day in 2099.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 1 (in progress) | closed months of the run logs go to the bucket, 90 days stay close by, one reader sees both | every log stays on the volume; `search_shadow` alone adds about 36 MB a month | every reader gives the same answer before and after, on a copy of production's data | no difference on the copy of 31 Dec, after two fixes; not reviewed, not live |

**Phase 3:** 1 Jan 2027, autopilot `0101-1232-p14`, Opus 5.6. Items 7 and 8 done; the code is committed: **`712b1edb` on `story/DATA-3`**
(base `0930e316`, 30 files). Handed over at the context budget. Not done: `proof`, the self-review of the whole diff, the full suite.

- **The replay** on production's backup of 31 Dec 18:00 UTC (drill clean, 0 errors), a folder as the bucket, nights from 1 Jan to 6 Apr
  2027. Before = after, no difference, in: every row and its order of the 8 stores that have rows (24,662 rows); the bytes of all 272 files;
  every source's daily figures counted afresh after the rename (23,308 figures, 1,723 source-days); the logs' kept figures after every month
  had left (2,977 and 453 rows); the plain text of all 3,609 analyses, equal to the old log's whole file.
- **It found one difference, fixed with a test seen failing first:** when every month of a log had left and no new row came, the morning
  bridge called the log "not there", a false alarm every day. Now that is a quiet log (`history.has_left`); an index that cannot be read is
  still a fault.
- **And two stores in no class**, left by code removed long ago: `user_profiles/` (old chat sessions, class F) and `prompt_deploy_status.json`.
  Production itself, read by names only, has none left without a class.
- **Accounts:** no account field at any depth in any moved store. Six account values were looked for in the text: the matches are an
  ordinary English word that is also a demo session's id, and a common name in five public page excerpts.
- **Cost of the first archive night:** 2.4 s, about 320 MB more memory for that moment (production holds 1.26 of 24 GB); 102 MB become
  26 MB in the bucket, and 21 MB more (7 MB there) when the plain-text log follows a month later: production wrote it last on 1 Jan.
- **Only in the copy:** `page_times` is not counted there, since production does not have that table before its next deploy.
- **Tests:** this story's file 42 passed; with its neighbours 110; the map, documents, guards and settings tests 1,127; Atlas 149 (61, 65, 23)
  and 200 of the map after the last edit. Deletions, broad-except, watches and map guards pass.
- **Kept for the review, outside the repository:** `~/work/data3/copy/restored` (the copy, readable by this user only) and
  `~/work/data3/part.py history|figures|text|cost` (about 45 s side by side; it works in `/tmp`).

**Phase 4:** 1 Jan 2027, autopilot `0101-1255-p15`, Opus 5.6. The whole diff read once more; one fix, **`9b3f371e` on `story/DATA-3`**; `proof`:
proven (fails without the change, 111 tests pass with it). Not done: the full suite (a push of 38 commits goes first).

- **Found and fixed, its test seen failing first:** `history()` lists the month files first and opens the live file last, after the bucket
  has answered. A roll in between left that month's rows out without a word. It now raises: "a month was closed while it was read".
- **A third open watch is affected, missed before:** `FIX-044-W1` (from 5 Jan) reads `_regime_state.dropped.jsonl`, which step 1 renames too.
- **Checked and right:** the backup's rota and its clean-up never see the archive's objects (S3 names with a `/` are left out of the list, and
  only names made like a backup are touched); `head` says "not there" only on a 404; `pyarrow` is in `requirements.txt`; every line of product
  code that names a moved log by its path only writes it; `rl/verdict_shadow.jsonl`, which the shelf reads, is not moved.
- **Seen and left, none removes or hides a record:** a row dated far ahead keeps its month on the volume with no message; one dated long ago
  makes the month wait, named each week; the morning figures read the files by name too, so a run by hand at the very moment of the roll
  (about 23:35 on a month's first night) fails for that log or counts short until the next morning.
- **Tests:** this story's file 43 passed; figures, sizes, watchdog and scheduler 90; backup and job runs 207; map 200; five guards pass.

## The five-year rule, confirmed before it was written (card, "Done when")

- **Regulation 25(2)**, SEBI (Research Analysts) Regulations 2014, Gazette text of 1 Sep 2014
  ([copy on the Telangana High Court's site](https://thc.nic.in/Central%20Governmental%20Regulations/Securities%20&%20Exchange%20Board%20of%20India%20(%20Research%20Analysts)%20Regulations,2014.pdf)):
  "All records shall be maintained either in physical or electronic form and preserved for a minimum period of five years". The records of
  25(1): the report signed and dated, the recommendation, its rationale, public appearances.
- **Still so in 2026:** SEBI's [consultation paper of May 2026](https://valmikileela.com/wp-content/uploads/2026/05/Consultation-Paper-Amendment-to-SEBI-Research-Analyst-Regulations-2014-1_compressed.pdf)
  quotes its Master Circular of 6 Feb 2026, 1.13(d): records of talks with clients are kept five years, and while a dispute is open until
  it is settled, or longer if SEBI asks. That paper also shows a later item, 25(1)(vii): communication with clients.
- **Not read:** the consolidated regulation on sebi.gov.in (it refuses automated reads, 403). It binds once we are registered; we are not.
- **Left for counsel, once registering is near:** may an account's erasure remove its advice within the five years? Today erasure wins.

## Design, and the decisions in it

1. **Nothing is deleted by class.** The classes say the least a store is kept. The owner's word of 29 Nov ("we are not deleting any logs or
   data") stands, and the bucket costs cents. So no raw row is dropped on the strength of `metrics.db`: a row leaves the volume only
   through the verified archive.
2. **Step 1 moves only stores no product code reads back:** `search_shadow`, `analysis_rich`, `reported_financials`, `decision_gate`,
   `agent_calls`, `api_usage_events`, `data_health.jsonl`, `analysis_readable.log`, and the learning's older versions
   (`data/archive/predictions/**/*.dropped.jsonl`, about 10 MB a month).
3. **Rename, never rewrite.** In a new month the live file is renamed (`search_shadow.2026-12.jsonl`). Two processes append to these files
   with no lock, so cutting rows out could lose one. The first roll comes on the first night after the deploy, not on the 1st.
4. **Each night after the backup:** archive the closed files (Parquet, zstd, encrypted as the backup is; fetched back and compared by
   rows, size and hash), then roll, then let go what is older than 90 days: only with tonight's backup confirmed off-site, each day closed
   in `metrics.db`, and the bucket's copy fetched and compared again. Any doubt removes nothing and is named.
5. **Each line is kept as written**, so what comes back is the same bytes whatever shape a row had.
6. **`history(name, start, end)`** reads the volume and the bucket; it raises when the bucket is needed and does not answer.
7. **No store that names an account is moved**, and a row with such a field is refused. So the random number per account is not needed in
   step 1; it comes with `llm_calls` in step 2.
8. **Stays on the volume:** `run_summaries.jsonl` (every start counts all its rows, `run_logger.py` `log_boot_state`; 0.5 MB a month),
   `llm_log` and the console (small).

**Step 2, its own phase and review:** the large tables of `telemetry.db` (`request_attempts` about 12 MB a month), `score_history_archive`, and
the learning's dated files as whole months, each only after its readers of old rows are listed.

## Left to do in step 1, in order

1. The suite in the clean copy on `9b3f371e` (merge main into the branch first if main's code moved), then `review_required`.
2. **In the merge's records:** a watch `DATA-3-W1` (two edits: STATE and `config/milestones.yaml`): after the second night, the months are in
   the index, no fault, no store in no class. And three open watches read these files by name: in `FIX-098-W1`, `PR-021-W1` and `FIX-044-W1`
   (with its probe, `analysis_data/fix044/prod_state_probe.py`) change the checks to `<name>*.jsonl`, since older rows are in
   `<name>.<month>.jsonl` after the first roll.

Checked: the glob for a store directly in `logs/` works. A live file with no dated row is never rolled, so it stays on the volume. A month's
file is named after the month before the night it was closed; the days it really holds are in its index entry.

## Step 2: where it starts (1 Jan 2027, after step 1 was merged as 1c32daa7)

**Step 2, its own phase and fresh review (decision path):** the large tables of `telemetry.db` (`request_attempts` about 12 MB a
month), `score_history_archive`, and the learning's dated files as whole months, each only after its readers of old rows are listed.
A row that names an account needs the random number per account (card, "Personal rows").

**Read:** [the card](../stories/DATA-3.md), "Design" above, `services/data/stores/history.py`.

**Next step, in order**
1. `DATA-3-W1` (from 4 Jan): if due, read it first; a fault in step 1 goes before step 2.
2. B-429 (a) tables and (b) console: write the checker's three tests first. Both before any table or console row is removed.
3. Design step 2 into the build sheet, then build on `story/DATA-3-step2`. Take B-431 (the backup's documents) with it.

## Step 2, phase 1: what was measured, the decisions, the build sheet (2 Jan 2027)

Autopilot `0102-0227-p8`, Opus 5.6. Branch **`story/DATA-3-step2`** (base `73beb1c9`), one commit, **`b2a73d6d`**: B-429 (a). Handed over at the
context budget. Not begun: the table's archive below. No suite, no self-review of the whole diff yet.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 2 (in progress) | whole months of `request_attempts` older than 90 days go to the bucket | about 20 MB a month, kept with no cap | the table stops growing after its 4th month; every reader answers the same on the copy | B-429 (a) fixed on the branch; the archive not built yet |

**Done: B-429 (a).** A table's count starts at the last readable row before its window (`metrics_cards.py` `_table`). Three tests, each with a time
that sorts before and after every date: 5 of the 6 failed before, all pass now; this file and `test_history_data3.py` 91 passed. `proof`: proven.
On the copy of 31 Dec, six tables over three windows: the same rows as a plain date window, plus at most the one row before it; 1 to 710 ms.

**Measured on the copy of 31 Dec** (growth in December):

| Store | Size | A month | Who reads old rows | Decision |
|---|---|---|---|---|
| `telemetry.db` `request_attempts` | 5.4 MB, 35,055 rows in 8 days | about 20 MB, at that pace (the card said 12) | `scripts/ops/run_cost.py` and `provenance.walk_back`'s searches, by run id; the nightly count reads new days only | **moves** |
| `scores.db` `score_history`, full reports | 43.7 MB | about 23 | candidates, cases, screens: each stock's newest 90 | stays |
| `score_history_archive` | **0.13 MB**, 292 rows, none a full report | near 0 | reason audit, `DATA-4-W1` | stays: the card took it for large |
| `predictions/`, `rl/` month files | 82 MB | about 25 | the forecast (6 cycles back), analytics and the evaluation (every cycle) | stays |
| `archived_envelopes/` | 37 MB | about 11 | the advisor, for a review after a late re-forecast | stays |
| other tables of `telemetry.db` | up to 6 MB each | under 2.5 each | status, errors, costs | stays |

**Decisions**
1. Only `request_attempts` moves: the fastest growing table, and no buy or sell reads it. The learning's files are read by live forecasts, and a
   bucket on that path is a risk the room does not ask for. File them as one BACKLOG entry (this table's figures; trigger: the 06:30 forecast
   names a full volume within 12 months).
2. B-429 (b), the console, stays in BACKLOG: step 2 removes no console row. Its trigger becomes "before any console row is removed".
3. `llm_calls` stays (1.5 MB a month), so no random number per account is needed.

**To build in `services/data/stores/history.py`**
- `Moved` gets a table kind: `Moved("request_attempts", "telemetry.db", "request_attempts", "ts", "request_attempts")`. `_live_files`,
  `_month_files` and `roll` skip it. No user id is in the table; `_PERSONAL` still refuses one.
- **A line is a row as JSON in column order, NULLs left out**, so a column added later (as `ticker` was) changes no old line.
- **A month** is the IST month of `ts` (`metrics_store.ist_day`), found by a wider SQL window and decided in Python. A row with no readable
  time stays in the table. **Due** when its last calendar day is older than `volume_days`: rows stay 90 days, readers of recent runs see no change.
- **Archive:** write the month's lines to a temporary `request_attempts.<month>.jsonl`, then the existing `_archive_month`; the manifest also
  keeps `ids: [first, last]`.
- **Leave** (same night allowed; same conditions: backup confirmed, each day closed in `metrics.db`): `_check_copy` first, then one
  `BEGIN IMMEDIATE`: make the lines again for that month within `ids`, compare the digest with the manifest, delete by id, check the count, commit.
  One transaction, so a month is wholly there or gone. Time it on 130,000 rows: writers wait at most 5 s (`busy_timeout`).
- **Is a month still in the table?** When the id `ids[0]` is (AUTOINCREMENT: an id never comes back). A late row of a month that has left
  becomes a new object, `-2`.
- **`history("request_attempts", ...)`:** open a read snapshot of the table first, then the index; months whose first id is not in the snapshot come
  from the bucket, then the table's rows by id. No race with the night.
- **Readers:** `run_cost.py`: with no row in the table, find the run's day in `run_summaries` and read `history` one day either side.
  `walk_back`: searches are None (not known), never [], for a run older than the table's first row.
- SQLite reuses the freed pages, so the file stops growing and does not shrink: no VACUUM, `freed_bytes` 0.

**Tests to write first:** the same answer before and after (history, run cost, daily figures); a row 23:30 UTC on a month's last day; a row written
between archive and removal; a late row after the month has left; a column added in between; a crash between index and removal; no backup, an uncounted
day, a harmed copy: nothing removed; an unreadable time stays. Then the replay on `~/work/data3/copy/restored`, nights to 6 Apr 2027.

**With it:** `store_classes.py` `TABLES`, `deletions_allowlist.txt`, `DELETIONS.md`, `TECHNICAL_DESIGN.md` (the table's row "kept with no cap"; "Run logs by
month"), `config.yaml`'s comment, the curated map and the Atlas. B-431: "Owner configuration" and "Limits" (30 copies, no bucket, "the only copies"),
`M12-operations.md:427`. **First removal in production: the night of 1 Apr 2027** (December's rows end on 31 Dec): the merge needs a watch `DATA-3-W2`.

## Step 2, phase 2: the table's archive is built (2 Jan 2027)

Autopilot `0102-0236-p9`, Opus 5.6. Commit **`3b0c9bb5`** on `story/DATA-3-step2`. Handed over at the context budget. Not done: the replay on the
copy, the timing, the documents, the map and the Atlas, `proof` of this commit, the self-review of the whole diff, the suite.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 2 (in progress) | whole months of `request_attempts` older than 90 days go to the bucket | about 20 MB a month, kept with no cap | the table stops growing after its 4th month; every reader answers the same on the copy | built on the branch; not yet tried on the copy |

**Tests:** 14 cases written first and seen failing (and one of step 1's, widened to tables). After the build, on its first run: this file and
`test_run_cost_sa025.py`, `test_provenance_data4.py`, `test_metrics_bridge_data2.py`, 156 passed. Deletions and broad-except guards pass.

**Where the build differs from the sheet above, and why**
1. **`walk_back` fetches an old run's searches from the bucket.** The sheet had it answer None. That is another answer than before, and the card
   stops on one difference. None is left for a bucket that does not answer.
2. **`run_cost.py` asks the bucket also when the table has some of the run's rows.** A run over midnight at a month's end has half its rows in
   each place; the sheet's "with no row in the table" would have shown half the cost. A run with no summary (20 of 390 on the copy) has no known
   day, so every archived month is searched.
3. **A line's keys are sorted**, not in column order: a table made by a migration and one made new have their columns in another order.
4. **"Is the month still in the table?"** also compares that row's month: a table made anew starts its ids at 1 again and would have hidden a
   month of the bucket.
5. **No count after the delete:** the ids were read in the same write transaction, so none can be missing.

## Step 2, phase 3: tried on the copy, timed, documented (2 Jan 2027)

Autopilot `0102-0247-p10`, Opus 5.6. `story/DATA-3-step2`: `d4d9e05a` (the write lock), `7f3988ce` (documents, map, Atlas, watch). The build is
complete; its full suite runs in the clean copy on `7f3988ce`. Sessions that built step 2: `0102-0227-p8`, `0102-0236-p9`, `0102-0247-p10`.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 2 (built, for review) | whole months of `request_attempts` older than 90 days go to the bucket | about 20 MB a month, kept with no cap | the table stops growing after its 4th month; every reader answers the same on the copy | every answer the same on the copy; not live, first month leaves 1 Apr 2027 |

**The replay, on production's copy of 31 Dec** (a folder as the bucket; counts and hashes only; scripts on the box: `autopilot/runs/DATA-3-step2/`,
`part2.py plain|straddle|figures`, `timing.py <seconds between writes>`; they make their copies beside themselves and delete them). No difference in any part:
- **As it is:** 35,055 rows, all December. Nights of 31 Mar, 1 Apr (no day counted; backup not confirmed; all in order), 1, 2 and 3 May. Before and
  after: the whole history, three days of it, `run_cost` for 522 runs (390 with rows, 20 with no summary), 410 walks back (370 reach an analysis,
  1,239 searches). Nothing left before 1 Apr, or while a day was uncounted or the backup unconfirmed.
- **Times moved on so that a run crosses the month's end:** December left on 1 Apr, January on 2 May; 123 runs, all with no summary and the one
  over midnight among them. A second night did nothing. A bucket that does not answer was said.
- **Daily figures:** the table's kept figures to 31 Dec unchanged (314 + 8 rows); it is not called missing on the mornings after.
- Not covered: the copy is from before DATA-4, so no trade names a run; each run stood in as an idea a trade rests on.

**Timed, and one fault found.** 140,220 rows held the write lock for 2.2 s, three quarters of it comparing. A writer waits 5 s, then its row is lost
(`log_store.py`). Now the rows are compared in a read view first and the lock is taken for the delete only: **0.4 s**. SQLite refuses the delete if
anything was written since; then once more under the lock (2.3 s with a write every 20 ms, none lost). Two tests, seen failing first. The
write-ahead log reaches 21 to 26 MB that night; peak memory 182 MB.

**Checks:** 735 tests of the files touched passed; seven guards pass; `proof main..story/DATA-3-step2`: proven. Self-review of the code diff: no
further fault. The suite's result is not in yet.

**Limits for the reviewer to weigh:** `rows_that_left` opens the database the settings name, while `walk_back` takes a path (no product code passes
one). The time was measured on this box, not on production's disk.

## Step 2, phase 4: the review's findings are fixed (2 Jan 2027)

Autopilot `0102-0415-p13`, Opus 5.6. `story/DATA-3-step2`: main merged as `615ef2d5` (only the two generated map files clashed; made again),
the fix is **`77639b8c`**. Its full suite was started in the clean copy and is not in yet. Diff for the review: `git diff main...story/DATA-3-step2`,
26 files, sha256 `a86e0785…d64b518`. Sessions that built step 2: p8, p9, p10 and this one.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 2 fixes (built, for review) | finds all of a run's old rows, whenever they were written | 39 of 91 sampled runs differ once a later call is added | 0 differ | 0 of 91 differ on the copy; not live |

**What changed**
1. **Finding 1.** The index entry of a table's month also holds `run_ids`, the runs with rows in it. `rows_that_left` became `with_rows_that_left(name,
   run_id, rows)`: the caller gives what it read from the table and gets the whole run back, from every month that names it. No time of the run is
   asked for, so the callers pass none. A run that no month names needs no bucket. No object of a table exists in production, so nothing is migrated.
2. **Finding 2.** `_held` counts an object's rows in the table; only all of them means "read it there". Chosen over raising: after an older
   `telemetry.db` is put back every reader is right at once. A row is known by id and time, because such a table gives the ids of the lost rows
   again. The night still refuses that month and the 06:30 check names it daily; its rows are removed by hand (M12's failure table).
3. **Finding 3.** Five tests, one a guard. The unreadable times of B-429 (a) gained `2026-13-40` and `2027-13-40`.

**Seen failing first:** the two findings' tests and one new line (a run that never was, with a silent bucket). The five guards' tests pass on the old
code, as the review said, so each was shown by taking its guard out: 15 guards, the new code's and the review's five among them, one at a time, all
15 noticed.

**Checked**
- On the copy of 31 Dec: `part2.py` plain, straddle and figures, and the review's `replay.py judged 4`: no difference in any.
- The review's random model, changed only for the new function: 6 runs of 150 nights, all held.
- 140,220 rows: counting a month still in the table takes 0.4 s, one that has left nothing. With a write every second the compare was done twice and the
  lock held 2.3 s, as measured before; the longest write waited 2.2 s, none was lost.
- Tests of the files touched and their neighbours: 335 passed; the map's 200; the Atlas's logic 65. Seven guards pass. `proof main..story/DATA-3-step2`: proven.
- The Atlas's browser tests were cut off by this session's own 115 s limit with 36 passed and none failed: the suite runs them whole.
- Self-review of the whole story diff: no further fault.

**For the reviewer to weigh:** the run ids add to each month's entry (not measured; the copy holds 390 runs in 8 days). `DATA-3-W2` now compares
four runs, one of them asked about again in a later month.

## Step 2, phase 5: the second review's fixes, designed and not yet written (2 Jan 2027)

Autopilot `0102-0519-p16`, Opus 5.6. Handed over at the context budget: **no code and no test is written**; `story/DATA-3-step2` is still `77639b8c`.
Main's code has not moved since the branch last took it. Read: the whole of `history.py`, `run_cost.py`, the writers, `offsite.py`, and who reads what.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 2 fixes (planned in detail) | keeps typed text out; the list of runs stays the same | typed text can reach the bucket; the list differs | both tests pass; no difference on production's copy | not built yet |

**Counted on production, 2 Jan 05:25 IST** (read only, counts; at the owner's standing word, CLAUDE.md section 9): `request_attempts` has 43,984 rows,
3,313 with a stock and each one NSE lists; none holds typed text. No log that step 1 moves has any either. The archive is still empty.

**Build sheet**
1. **`latest_runs`.** In the index, `run_ids` becomes `{run id: the id of its first row in that month}` (`history.py:448-453`; `run_id in
   entry["run_ids"]` works as before; no table's object exists, so nothing is migrated). A new function in `history.py` gives `{run: lowest
   id}` over the months `_left` names. `latest_runs` reads `run_id, MIN(id)` from the table **first**, then that, takes the lower id of the two, sorts, cuts
   at `limit`. So the order is the old one (`MIN(id)`) in every case, also with fewer than 10 recent runs or a month that is stuck, and no
   bucket is asked for the order. `first` is the lowest `ts` of the run's rows (it was SQL's `MIN(ts)`), not `rows[0]`.
   *Limit:* after an older `telemetry.db` is put back, ids are given twice and old runs can stand among the latest, with their own dates.
2. **Typed text.** The symbol's form alone is not enough: one word (RAMESH) or a phone number has it. So the run's stock goes into `request_attempts`
   only when NSE's cached listing has it (`bhavcopy.load_listing`, 2.4 ms on production, 3,741 names); with no listing, nothing. Work it out once a run, in
   `run_context` and `set_run_ticker`, in a ContextVar of its own; `log_request_attempt` takes that, else `calls_about`'s stock (those come from the product's own
   lists). `current_ticker` stays as it is: the error backlog groups by it. Nothing reads the column yet, and the run id finds the stock in `run_summaries`.
   Tests of DATA-4 that expect `MARUTI` in this table then need a `listing.json` in their `db` fixture.
   Test through the real `_resolve_ticker` with the model down, to the object in the bucket: a sentence, one word, a number; a listed symbol is kept.
3. **`DATA-3-W3`**, due 20 March, deadline 31 March: the four outputs and the list of latest runs; and a count of rows whose stock NSE does not list, written before
   this is live (blank them before 1 May). `DATA-3-W2` then only compares. STATE row and `milestones.yaml` together.
4. **Documents:** the three the review names, and `tools/architecture_map/model/curated/production.yaml:28`, which says the same and feeds `TREES.md`.
   In `TECHNICAL_DESIGN.md`, "Accounts" under "Run logs by month" says what is true of typed text once 2 is in.
5. **A download that breaks off:** in `S3Store.get`, read through a small generator that turns any error of `iter_content` into an `OffsiteError` (scrubbed, the
   object named); an error of writing the local file stays what it is. Test through `run_cost.main` with an `S3Store` whose answer breaks midway.
6. `run_report`'s summary query drops `ts`.

**Found beside it, a card of its own:** the same text reaches the bucket through step 1's logs, live since 2 Jan ([FIX-106](../stories/FIX-106.md)). It is not in the
review. Kept apart because step 1 is accepted and live, and its first date is another: the night of 2 February, and a count before the night of 3 January.

## Step 2, phase 6: the second review's fixes are written (2 Jan 2027)

Autopilot `0102-0526-p17`, Opus 5.6. `story/DATA-3-step2`: main merged as `b118096e` (records only), the fixes are **`52258734`**. Handed over at the
context budget. Nothing is uncommitted. Sessions that built step 2: p8, p9, p10, p13, p16 (design) and this one.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 2 fixes (code written, not finished) | keeps typed text out; the list of runs stays the same | typed text can reach the bucket; the list differs | both tests pass; no difference on production's copy | both tests pass; not yet tried on the copy |

**Written:** the sheet's 1, 2, 5 and 6, test first. 12 cases were seen failing for the faults named; after the fixes, 367 tests of the files touched
and their neighbours pass. The broad-except and deletions guards pass.

**Where it differs from the sheet, and why**
1. **Typed text is stopped where the row is written** (`log_store._listed_ticker`), not in `run_context` and `set_run_ticker`. The sheet took
   `calls_about`'s stocks for the product's own. They are not: `search_shadow._job` and `financials/shadow._job` pass the run's stock, and
   `search_shadow.submit_shadow` checks no form, so a whole typed sentence came in that way. Now no caller can pass one.
2. **The list is read again only when its file changes** (`bhavcopy.is_listed`, a stat for each request), not once a run. An unreadable list is
   warned of once, and no stock is kept until it can be read.
3. A run's typed text is never replaced by the stock of a `calls_about` around it: the field is then empty.
4. The start time in the list of runs is the lowest `ts` of the run's rows; `run_report`'s `first` is unchanged (its first row's).

**Left, in order:** the sheet's 3 (`DATA-3-W3`) and 4 (documents, `production.yaml`; also "Run logs by month": the index names each run's first row,
and a request's stock is kept only when NSE lists it, while step 1's logs can hold typed text until FIX-106), the map and the Atlas, `latest_runs`
in the replay on the copy, the guards taken out one at a time (the new ones: the list check, the index's first ids, `_body`), a self-review of the
whole story diff, `proof main..story/DATA-3-step2`, the suite. None of these was begun.

## Step 2, phase 7: documents, the watch of March, the replay (2 Jan 2027)

Autopilot `0102-0533-p18`, Opus 5.6. `story/DATA-3-step2`: **`9386aa47`** (documents, watch, map, Atlas; no product code). Handed over at the context
budget. Nothing is uncommitted. Sessions that built step 2: p8, p9, p10, p13, p16 (design), p17 and this one.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 2 fixes (not finished) | keeps typed text out; the list of runs stays the same | typed text can reach the bucket; the list differs | both tests pass; no difference on production's copy | both tests pass; no difference on the copy; three tests, `proof` and the suite owed |

**Written:** `DATA-3-W3` (due 20 March: four runs' outputs kept with their hashes, and a count of rows whose stock NSE does not list); `DATA-3-W2` now only
compares, and looks at the list of runs too. The three documents the review names say the bucket is in use; so do `START_HERE.md` and
`production.yaml`, which said the same. "Run logs by month" and the legal page say what is true of typed text, FIX-106's gap included.

**The replay on production's copy of 31 Dec**, now with `latest_runs`, which no session had compared (the ten, and all 390 runs): no difference in `part2`
plain, straddle and figures, nor in the review's `judged 4`. Before anything left, the list equals the query main has today. In the last three parts each
month was fetched and unpacked once by the product's code and then reused, to save time; plain fetched it for every run.

**Guards taken out one at a time:** 26 (p13's 14 that still exist, and 12 of the code of `52258734`). 23 noticed. **Three are not**, all in the order of
the list of runs: the index keeping a run's last row instead of its first, and the last or the first month winning instead of the lowest id. The code is right in
all three (by reading); each needs a test, described in the resume file. Scripts, on the box: `autopilot/runs/DATA-3-step2/` `part2_p18.py`,
`part2_once.py`, `replay_once.py`, `mutate_plugin_p18.py`, `mut_p18.sh`.

**Checks:** CI's eight guards pass on the branch. The whole product diff was read once more: no further fault. Not run: `proof`, the suite, the Atlas's tests.

## Step 2, phase 8: the list's order is held by tests, proven, the suite runs (2 Jan 2027)

Autopilot `0102-0545-p19`, Opus 5.6. `story/DATA-3-step2`: **`996ea8c7`** (tests only; no product code). Nothing is uncommitted. Sessions that built
step 2: p8, p9, p10, p13, p16 (design), p17, p18 and this one. **Not accepted:** the suite's verdict and a new fresh review are owed.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 2, last part (built) | tests the order of the list of runs, then `proof` and the full suite | 3 of 26 guards can go unnoticed | 0 of 26; suite passes | 0 of 26; the suite is running |

**Written:** `test_a_run_whose_months_have_all_left_is_still_listed_by_its_first_row`, three cases: a run that writes again in its month, one asked about again
in January, and two processes at midnight. Each passes on the code as it is, and fails with its own guard taken out (`mut_p18.sh new_runs_last_row
new_left_last_month new_left_first_month`: 1 failed in each). The other 23 were noticed in phase 7; no product code has changed since.

**Checks:** `autopilot.sh proof main..story/DATA-3-step2`: proven (fails without the change, 178 passed with it). Seven of CI's guards pass on the branch
(broad except, KT documents, map, watches, deletions, handoff size, resume files); the lock guard was not run, no requirement changed. The whole story diff was read
once more, product code, tests, documents and the map's curated files: no fault found. The diff `main...996ea8c7` has sha256 `3762b7d5ad1d...`.

**The suite** of `996ea8c7` was started in the clean copy at 05:50 IST: `autopilot.sh suite result 996ea8c7`.
