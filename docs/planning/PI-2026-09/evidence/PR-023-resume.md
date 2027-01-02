# PR-023: resume (2 Jan 2027, autopilot 0102-1355-p16)

**State:** in progress. All five rules measured. Step 1 of 3 (the data) and its tests are committed on `story/PR-023` (`2ac403d0`) and **have never run**.
Nothing uncommitted. Figures, choices and the sheet: [the receipt](PR-023-implementation.md), "Build sheet".

**Next step, in order**
1. No suite on the box (`autopilot.sh suite status`)? `git switch story/PR-023`, merge main, then run these four, by name: `tests/unit/` +
   `test_reported_financials_pr021.py`, `test_reported_financials_store_pr021.py`, `test_reported_financials_shadow_pr021.py`,
   `test_red_flag_auditor_pr023.py`; then `test_reasons_learn1.py` (it reads the store). Put right what fails; a test that is wrong is changed, and said.
2. Read the 191 filings in `analysis_data/pr023/docs` through `parse_filing`: rule 3's counts must be those of `m2.py` (11 raised in March 2026).
3. `python tools/architecture_map/model/generate.py` (`auditor.py` is new); commit.
4. Step 2 of the sheet, tests first (`core/discovery/red_flags.py`), then step 3.

**Read before step 2:** `services/data/financials/auditor.py` (whole); `store.py` `_merge`, `is_owed`, `add_document`; `core/discovery/__init__.py:340-347`
(where the challenge runs: the model); `core/audit/ideas.py:677-760` (the model for the grades).

**Decided:** thresholds 60%, 15 points, 30%; rule 3 on profit before exceptional items; exempt from rule 1 when loans given are a third of total assets or
more; rule 4 over two years added up; the dive's prompt stays as it is; "not checked" never reads as "clear".

**Ruled out:** the auditor inside `fill` (a request for every analysis, and PR-021-W1 is measuring it); the opinion of a quarter's filing; profit after
exceptional items; reading flags from `reported_financials.jsonl`.
