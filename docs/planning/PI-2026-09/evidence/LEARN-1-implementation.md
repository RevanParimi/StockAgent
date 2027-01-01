# LEARN-1 — implementation (unfinished, parked 1 Jan 2027)

Story: [LEARN-1](../stories/LEARN-1.md). Lane: light (a record and a report; no buy, sell, size or grade reads it).
Autopilot `0101-0837-p5`, Sonnet 5.6. Base `main` at `30385209`; the work is commit `32095397` on the branch `story/LEARN-1`
(local, not pushed, not on main). **Not accepted.**

## Why it stopped

The three-tries guard (HARNESS-9): one new test, `test_a_buy_dive_is_judged_at_30_sessions_and_only_then`, failed three times,
and the guard allows no fourth attempt. All three faults were in that test's own set-up:

| Try | What failed | Cause |
|---|---|---|
| 1 | building the grade row | the test's helper left out three required fields (`bench_entry`, `bench_exit`, `graded_at`) |
| 2 | the size figure read empty | the test put it on the grade line; the store never writes it there (`SIZE_FIELDS`) |
| 3 | the size figure read empty | the test's row in `size_grades.jsonl` has no `lane`; `AuditOutcomeStore.load_all` joins only a row of the same lane |

The cause of the third was read in `core/audit/store.py` and not run. Can it come back: only in this test; no product code is at fault in what was run.

## Built

- `core/audit/reasons.py`: each stock sale of the owner's ledger (parked index fund left out) and each BUY dive at 30 sessions;
  the market, size-group and stock parts by code; the reasons from the holding's case, else the analysis' drivers; the facts are
  material events and reported results after the buy day's close, up to the sale or the 30th session; one reasoning-tier call that
  is given no price and no result; held or failed without a given fact reads "cannot tell"; four boxes; one appended row each in
  `reason_judgements.jsonl`, with the facts it read; 20 a night at most; a section for the monthly audit mail.
- Prompt `core/config/prompts/shared/reason_judge.py`; the nightly audit job calls `judge_due` after grading; settings
  `audit.reasons_enabled` true, `audit.reasons_max_per_night` 20, `audit.reasons_mail` false; a test fixture keeps other tests offline.
- Map: M11.1 updated and regenerated; its check passes.

## Decisions taken

- The mail stays off until the card's blind reading passes (20 rows, 16 agreeing): a setting, then a watch.
- A row with as many reasons held as failed, or none judged, has no box.
- Events that report the share price are left out of the facts, so the judge cannot read the result from them.
- No chart or price figure is given, so a chart reason will usually read "cannot tell".
- A sale or dive whose size-index close is not out yet waits up to 5 days.

## Tests run

`test_reasons_learn1.py`: 16 of 17 pass, 1 fails (above). With `test_job_runs_sa036.py`: 132 of 133. The broad-except guard passed.
**Not run:** the full suite, `autopilot.sh proof`, the Opus check of Sonnet's code (owed).
