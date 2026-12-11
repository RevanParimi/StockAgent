# SA-034: detect silent degradation in the watchdog (implementation)

Status: **in progress**. Step A (the checks, run at 06:30) is done and committed; step B is open.
Base revision `08b571ff`, branch `main`. Lane: **light** (alerts and operations: nothing bought,
sold, sized, graded, or about account access).

Two sessions on 11 Dec 2026, both Sonnet: autopilot `1211-1859-p2` wrote step A and ended at its
context budget; `1211-1909-p3` read the whole diff, had it checked by Opus, fixed what the check
found, ran the suite and guards, and committed.

## The Opus check (11 Dec, fresh subagent, opus, xhigh)

The engine change is correct (it compared the new `evaluate` with the old one over 400 random
40-day runs without subjects: identical), and no AGENTS.md boundary is crossed. Findings:

| # | Finding | Done |
|---|---|---|
| F1 | `ipo_capture_current` could never fire for a normal 3-trading-day issue: the third missed refresh came after it closed | Threshold 3 → 2; test with a 3-day window |
| F2 | Tavily's budget was 1,000 calls, but 1,000 is credits and every search is "advanced" (2 credits, [Tavily's page](https://docs.tavily.com/documentation/api-credits)): at 500 searches the plan is gone and the 80% mark (800) is never reached | Budget 500 searches; test |
| F3 | An NSE answer with no bid figures passed all four IPO and source checks (reproduced through the real job) | The capture check judges only rows with a total; two tests. B-270 |
| L3 | Switching IPO or bid-ladder reading off left two checks alerting | Both quiet while off; test |
| L4 | Two tolerances were fixed in the code | `run_early_minutes`, `refresh_settle_hours` in config |
| L1 | `outside_sources_working` reads `unknown` on the first morning after the deploy | **Left:** an empty count and a dead counter look alike, so unknown is the honest answer once; in `SA-034-W1` |
| L2, L5, L7 | A job switched on overnight; low-volume sources at 06:30; a manual rerun counts as "ran" | B-272 (Tavily's own counter: B-271) |
| L6 | Only the newest refresh is judged | Step B's post-job run |

Its note for step B: with more than one evaluation a day, a subject missing from a midday run drops
out of `told_subjects` and is told again the next morning.

## The split (the card allows it)

**Step A: the checks, at 06:30** (written). Nine invariants in `config/milestones.yaml`, thresholds
under `watchdog.degradation`:

| Entry | Fires when |
|---|---|
| `daily_review_ran`, `nightly_backup_ran`, `ipo_refresh_ran`, `ipo_deep_dive_ran` | a due run left no `job_runs` row, 3 h after its time (covers SA-007 review F1) |
| `ipo_ladders_read` | the newest IPO refresh failed, or read fewer than half its bid ladders |
| `ipo_capture_current` | an open issue's book not captured for 2 trading-day refreshes (a row with no figures is not a capture) |
| `outside_sources_working` | a source with 5+ calls since yesterday, under half of them working |
| `search_budget_within` | Tavily at 80% of 500 searches a month (the free plan's 1,000 credits) |
| `balances_can_be_read` | 2 failed balance reads in a row, or none for 48 h |

**Step B: acceptance still open.**

- Post-job evaluation: a hook in `job_runs.AFTER_RUN_HOOKS` that runs the checks scoped to the job
  without blocking it (no network on the job's thread), and shares `watchdog_state.json`'s dedupe,
  so 0 of 5 ladders alerts at 17:45 and the next 06:30 run does not repeat it.
- `new_error_signature`: a notice for signatures first seen since the last run, at most one per
  signature per day. Read B-267 (send logger and error type, not the signature's text) and B-268
  (the first read loads 30 days of logs: keep it off any request path).
- The card's routed SA-004 input: whether a daily-review check should also read `status`,
  `cohort_complete` and `missing` (the job already alerts on zero and partial output itself).

## Decisions taken

- **One alert per fault, then weekly.** The engine gained `CheckResult.subjects`: a job, source or
  issue not yet told is told at once although its entry already stands.
- **Serper has no monthly budget** (`serper: 0`): it is a prepaid pack, and SA-035 already warns on
  its balance and runway. A monthly figure would fire every month.
- **`credit_runway` is not built again**: SA-035's daily notice is it. Added only the case it cannot
  tell, an unreadable balance.
- **Email and push sources are skipped while the outbox runs**: FIX-057's delivery checks name them.
- **The refresh now stamps `ladder_read_at`** on a cached issue: the capture ledger writes no row
  for an unchanged ladder, so a row's age alone would call a working capture stale. A later read
  counts only if its figures equal the newest row's.
- SA-007 review F2: the stale-backup message now also says the run may have failed before writing.

## Tests

- `tests/unit/ops/test_watchdog_degradation_sa034.py`: 46 passed. The seven assertions added or
  changed for F1, F2, F3 and L3 failed before the fixes. One test runs the real IPO job, wrapper
  and refresh with only NSE replaced.
- Full suite through the memory guard on the committed code: PASS (10,153 passed, 5 skipped,
  1 xfailed; browser step 62 passed; peak anon 1,241 MB).
- Guards on the final tree: broad-except, deletions, watches, handoff size, lock: OK.
- Architecture map regenerated and both pages rebuilt.

## After the deploy

`SA-034-W1`, from Sun 13 Dec (STATE `pending_production_checks`).

## Left for later

B-266 (reads outside the 11 counted sources) and B-269 (sources judge "failed" differently) are
untouched.
