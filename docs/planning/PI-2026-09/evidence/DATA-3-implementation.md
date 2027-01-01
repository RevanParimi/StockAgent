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
