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

## Session 2, 1 to 2 Jan 2027 (autopilot `0101-2347-p3`, Sonnet 5.6): built out, checked, fixed; handed over

Status: **in progress, not accepted.** Branch `story/LEARN-1` (local): `a0342fdc` (main merged in), `a69fc7c4`, `9fe9c41b`.
Handed over at the context budget (TOKEN-2). Lane unchanged: light.

**Built:** the parked test's set-up fixed (the size row needs its `lane`); `scripts/reasons_check.py` (the blind check's
sheet and score); a subject that fails every night no longer takes a place; TECHNICAL_DESIGN, M11, human case 09-T, map and Atlas.

**On `a69fc7c4`:** `proof main..HEAD`: "LEARN-1: fails without the change (1 error), passes with it (24 passed)". The full suite
was started and stopped by me when the check came back (its "FAIL, exit 5" for `a69fc7c` is that stop, not a test).

**Opus check** (`checker`, xhigh) of `a69fc7c4`: 9 must-fix, 8 should-fix, 2 weak tests. Fixed in `9fe9c41b`, each with a test
seen failing first (32 failed, then passing):

1. Stale map. 2. A Yahoo quarter, dated by when first read, counted as news after the buy. 3. A case written later was judged on
the facts it was written from. 4. Price talk reached the judge, and real facts were dropped. 5. Judged before the last day's
facts were in. 6. A failed index read saved a row with no split for good. 7. "[F1]" or "Held" became a permanent "cannot tell".
8. A dead model could hold the audit job about 2 hours. 9. The blind gate passed opposite readings with the same verdict.
Should-fix done: 10 (mail guard), 12 (NSE code for results), 13 (no other analysis stands in), 14 (promoter deals netted),
15 in part (a holding removed without a sale), 16 (each holding once), 17 (`calls_about`). Filed: 11 ─► B-434, rest of 15 ─► B-435.

**Decisions taken**

- A case written after the buy: judged on later facts only, and left out of the report's counts and boxes (it is not why the
  money went in).
- A sale waits, with no end, while a close or the size lists cannot be read; a dive waits up to 30 days for its size grade.
- A night: 10 minutes at most, 3 failed calls in a row end it, 60 seconds a call with no retry.
- The gate is stricter than the card's words: a row agrees only when every reason's status matches (16 of 20 rows).
- The price filter is a pattern: not every wording is caught.

**Run on `9fe9c41b`'s content:** the two LEARN-1 test files, `test_job_runs_sa036.py` and `tests/unit/architecture_map`:
375 passed, 1 failed (`test_atlas_browser_suite`: the page was built before the model was regenerated); rebuilt in that
order, it passed. Map check, broad-except guard and KT docs check passed.

**Owed:** `proof main..HEAD`, a new Opus check (the fixes are unchecked), the full suite, the watch `LEARN-1-W1`.

## Session 3, 2 Jan 2027 (autopilot `0102-0012-p4`, Sonnet 5.6): two more checks, fixed; handed over

Status: **in progress, not accepted.** Branch `story/LEARN-1`: `main` merged in, `7a1b6c07`, `b42f902b` (local).

**Opus check 2** (`checker`, xhigh) of the branch with `9fe9c41b`'s fixes: 2 must-fix, 5 should-fix, 4 minor, 4 weak tests; light
lane holds. Fixed in `7a1b6c07`: the newest-12 cut dropped the quarter's results (now 20: results, then high, then newest);
prices still reached the judge and real facts were dropped or mangled; three subjects that always raise ended every night (a
failed one now goes last, `reason_judge_tries.jsonl`); an analysis moved to the score archive gave a row with no reasons
(`ScoreStore.get_all_records`); a failed blind gate could not be read again (`--after`). 26 new tests seen failing first.

**Opus check 3** (`checker`, xhigh) of `7a1b6c07`: "accept after one small must-fix" (a plural "share prices fell" passed) and 5
should-fix. All fixed in `b42f902b`, with 12 tests seen failing first. **`b42f902b` is not yet checked.**

**Replayed** on the local copy of production events (998 medium or high, insiders left out): 93 dropped before `b42f902b`, 102
after; the added ones read are price or broker-opinion sentences.

**On `b42f902b`:** `proof main..HEAD`: "LEARN-1: fails without the change (1 error), passes with it (103 passed)". LEARN-1's two
test files with `test_job_runs_sa036.py`: 219 passed. Broad-except and deletions guards passed; map and Atlas rebuilt.
**The full suite has not run on this code**: both runs this session were stopped by me to fix findings ("FAIL, exit 5" for
`c96fc97` and `7a1b6c0` are those stops, not tests).

**Decisions taken:** the filter stays a pattern, its limits filed as B-436; a price clause is cut at semicolons only; B-413 and
B-417 (their trigger names "LEARN-1's phase") not taken: they concern lessons and the thesis reviewer, which this story
does not change.


## Session 4, 2 Jan 2027 (autopilot `0102-0059-p5`, Sonnet 5.6): checked, fixed, accepted

Status: **done, accepted without a fresh-session review** (light). Merged to main as `f0305943`.

**Opus check 4** (`checker`, xhigh) of `b42f902b`: 2 must-fix (company names with "passenger" slipped the price filter;
"breaks out of" a chart range passed), 4 should-fix (company targets and "buy now, pay later" hidden; "fell 5% on the
BSE" and a level after a comma passed) and "depository". All fixed in `d23c0b51`: 13 new sentences seen failing first.
**Check 5** of `d23c0b51`: 1 must-fix ("its lowest since" dropped a business figure), fixed in `872b0ace`, 2 sentences seen
failing first; 2 should-fix filed as B-436 (e), (f). **Check 6** of `872b0ace`: accept; its one example filed as B-436 (g).

**Replayed** on the local copy of production events (1,092 clauses, medium or high, insiders left out): 133 hidden at
`b42f902b` and at the head; no clause changed.

**Tests on `872b0ace`:** full suite through the guard: 13,521 passed, 5 skipped, 1 xfailed; browser step 59 passed.
`proof main..HEAD`: "LEARN-1: fails without the change (1 error), passes with it (122 passed)". Broad-except guard passed;
map and Atlas rebuilt. Three suite runs this session were stopped by me to fix findings ("FAIL, exit 5" for `41c9243`
and `d23c0b5` are those stops, not tests).

**Base** `3466de62`; **diff digest** (sha256, first 16, of `git diff 3466de62..872b0ace`): `1d15501feb1060ec`.
**Changed files:** config.yaml core/audit/reasons.py core/config/prompts/shared/reason_judge.py docs/TEAM_TESTING_GUIDE.md docs/TECHNICAL_DESIGN.md docs/architecture-map/TREES.md docs/architecture-map/atlas.html docs/architecture-map/model.json docs/modules/M11-measurement.md docs/planning/PI-2026-09/BACKLOG.md scripts/reasons_check.py services/data/stores/score_store.py services/scheduler/python/scheduler.py tests/conftest.py tests/unit/test_reasons_check_learn1.py tests/unit/test_reasons_learn1.py tools/architecture_map/model/curated/modules/M11-measurement.yaml

**Production:** nothing read yet. Watch `LEARN-1-W1`; the mail stays off until its blind reading passes.
