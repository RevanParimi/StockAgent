# DATA-3 implementation (decision path; in progress, build sheet)

**Phase 1:** 1 Jan 2027, autopilot `0101-1210-p12`, Opus 5.6. Base `648b90d3`. Handed over at the context budget with the code drafted,
**compiled only: nothing has been run and no test is written.** Two new files, uncommitted in the checkout:
`services/data/stores/store_classes.py`, `services/data/stores/history.py`.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-3, step 1 (in progress) | closed months of the run logs go to the bucket, 90 days stay close by, one reader sees both | every log stays on the volume; `search_shadow` alone adds about 36 MB a month | every reader gives the same answer before and after, on a copy of production's data | not built yet: drafted, not run |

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

1. `metrics_store.ist_day`: move `_day` there from `metrics_bridge.py` (the draft calls it); the bridge keeps its name for it.
2. Settings `HISTORY_ENABLED` (true) and `HISTORY_VOLUME_DAYS` (90): a `history:` block in `config.yaml` with a ROLLBACK LINE, `base.py`.
3. `metrics_cards._run_log` reads `history.files_of(...)`, the months then the live file, **as one file** (one `NEXT_FILE`, at the end), and
   raises `Missing` only when there is none: after a roll the live file is absent until the next row.
4. `analysis_logger.py`: stop writing the readable log; `scripts/ops/readable_analysis.py` renders it on request from `history("analysis_rich")`.
   `tests/unit/test_run_history_durable_path.py:119` names the old constant.
5. `scheduler._backup_job`: call `history.run(backup_confirmed=...)` after the backup. A check `history_archive` at 06:30 (not run, faults,
   waiting, unclassed) with its entry in `config/milestones.yaml`.
6. Tests first where they can be (`tests/unit/ops/test_history_data3.py`): every store in `stores.yaml`, every telemetry table and every
   `data/<name>` in the code has a class; a copy cut short, changed, or a silent bucket removes nothing; a row written during the roll is
   kept; a second night changes nothing; a crash between index and removal; the metrics and `history` are equal before and after; a row
   with a user id is refused; torn and undated lines come back byte for byte.
7. **The replay on production's data:** the newest off-site copy restored on the box as DATA-1 did, a folder as the bucket; compare every
   reader before and after; then delete the copy. One difference stops the story.
8. `DELETIONS.md` and the allowlist (`_leave`, `_put`, `_fetch`, `_check_copy`, `_archive_month`), TECHNICAL_DESIGN, the M1, M3 and M12 pages,
   the map's files and the Atlas, the testing guide, a watch `DATA-3-W1`.
9. **Two open watches read these logs by name:** `FIX-098-W1` and `PR-021-W1`. After the first roll older rows are in
   `<name>.<month>.jsonl`: change their checks to `<name>*.jsonl` in the merge's records.

To check in the draft: the glob for a store directly in `logs/` (`./name.[0-9]...`); a live file with no dated row is never rolled.
