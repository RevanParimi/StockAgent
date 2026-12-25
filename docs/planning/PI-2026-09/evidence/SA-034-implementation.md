# SA-034: detect silent degradation in the watchdog (implementation)

Status: **done**, 11 Dec 2026: steps A (the checks at 06:30) and B (after a job, new warnings),
accepted without a fresh-session review (light). Step B's finishing is at the end of this file.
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

## Step B, handed over (11 Dec, autopilot `1211-1956-p4`, Sonnet)

**Built, not committed, not accepted.** In the working tree on `main`, base `54b4b74d`. The phase
reached its context budget when the Opus check returned.

**Built.** `core/ops/watchdog/after_job.py` (new): the job wrapper's second after-run hook queues
the job's id; one daemon thread runs `runner.run_after_job`. `engine.evaluate_after_job` tells only
a new fault or a new subject and writes it into the morning run's state, never pruning it.
`_STATE_LOCK` guards the state file. New check `new_warning_kinds` (entry `new_kinds_of_warning`):
logger, error type and time, never the message (B-267). `_refreshes_missed` counts a refresh as
soon as its run is recorded. `new_signatures(strict=True)`; `CheckResult.quiet` (no "resolved"
notice). Config: `watchdog.degradation.after_job`, `after_job_enabled`, `new_warning_hours`,
`new_warning_listed`.

**Decisions.** No daily-review output check (the card's routed SA-004 input): the job alerts on zero
and partial output itself, the witness reports a failed run and `daily_review_ran` a missing one
(the Opus check agrees). Recoveries, weekly reminders and `unknown` stay with 06:30. A new warning
kind is listed for 48 h and ages out silently.

**Tests so far.** `tests/unit/ops/test_watchdog_after_job_sa034.py` 25 passed;
`tests/unit/ops/`, `test_job_runs_sa036.py`, `test_witness_sa042.py` 1,196 passed; broad-except
guard OK. **Full suite and the other guards not run.** Map regenerated, both pages rebuilt.

**The Opus check** (fresh subagent, opus, xhigh) on this diff: no critical defect, no boundary
crossed, threading sound, B-267 and B-268 met. To do, each with a test that fails first:

| # | Finding (reproduced by the reviewer unless said) | Recommended |
|---|---|---|
| 1 | Medium. A warning's signature keeps company names, web domains and month names, so one lasting cause is "new" again and again, and each notice reads like the last; up to about 3 a day | Make the subject what the notice shows: (logger, error type) |
| 2 | Medium. A failed delivery is saved as told: `emit_owner_alerts` never raises, so `run_after_job`'s "state not advanced" branch cannot run, and 06:30 stays silent. The test makes `_broadcast` raise, which production never does | `_broadcast` returns the emit result; nothing delivered or queued = failure (as `_send_heartbeat`). Rewrite the test |
| 3 | Low-medium. The time-stamped kind switches off the sent-log's guard: if the state file cannot be written, every mapped job tells the same fault again | Tag = a short hash of the new subjects |
| 4 | Low-medium, not live while off-site backup is unset. `backup_recoverable` repeats daily, so it would be told at 23:36 and again at 06:30 | Drop `data_backup_nightly` from `after_job` (and from TECHNICAL_DESIGN's sentence) |
| 5 | Low. "New" means first seen ever, not "first in 30 days" as the card says | Record it as a decision here, or note a return after 30 quiet days |
| 6 | Low. The watchdog's own "check X raised" warnings are told a second time as a new kind (likely on the first morning) | Leave `core.ops.watchdog` out of `new_warning_kinds` |

Minor: `_refreshes_missed` should allow `run_early_minutes` on a run's start; two tests use the real
"tomorrow", which on a Saturday runs the Sunday heartbeat path (use a fixed clock).

**Next, in order:** fix 1 to 6; run the Opus check again (**still owed** on the final diff); add the
new check and the after-job run to `SA-034-W1` (STATE and `config/milestones.yaml`); rebuild the
Atlas page if TECHNICAL_DESIGN changed; full suite through the guard and the guards; set SA-034
done (TECHNICAL_DESIGN's story table already says Done, true only from that commit); one commit.

**Uncommitted files:** `config.yaml`, `config/milestones.yaml`, `core/ops/watchdog/after_job.py`
(new), `core/ops/watchdog/{checks,degradation,engine,runner}.py`,
`services/data/stores/source_health.py`, `services/scheduler/python/job_runs.py`,
`tests/conftest.py`, `tests/unit/ops/test_watchdog_after_job_sa034.py` (new),
`tests/unit/test_job_runs_sa036.py`, `tests/unit/test_witness_sa042.py`,
`docs/TECHNICAL_DESIGN.md`, `docs/architecture-map/{TREES.md,atlas.html,index.html,model.json}`,
and these records (this receipt, STATE.json, HANDOFF.md).

## Step B, finished (11 Dec, autopilot `1211-2119-p5`, Sonnet)

This session read the whole uncommitted step-B diff, fixed the Opus check's findings, had the final
diff checked by Opus again, and ran the suite and guards.

**The findings, each fixed after its test had failed** (six tests, in
`tests/unit/ops/test_watchdog_after_job_sa034.py`):

| # | Done |
|---|---|
| 1 | What is told once is now a logger with an error type (what the notice shows), not each wording of the message |
| 2 | `runner._broadcast` returns whether any channel took the notice; if none did, the run after a job saves nothing, so a later run tells it. The test now drives the real emit path, with only the channels replaced |
| 3 | The kind ends in a hash of what is newly told, so the sent-log still drops a repeat if the state file cannot be written |
| 4 | The backup job runs nothing afterwards (config and TECHNICAL_DESIGN) |
| 6 | `core.ops.watchdog`'s own warnings are left out of `new_warning_kinds` |
| minor | A refresh that started up to `run_early_minutes` before its time counts; the two morning-run tests no longer reach the Sunday heartbeat |

**Finding 5, left as built (decision):** "new" means first seen ever, not "first in 30 days" as the
card words it. A kind that comes back after a quiet month is not news from this check; the daily
error-backlog notice is what follows recurring causes.

Added: one INFO line when a run after a job finds nothing new, so `SA-034-W1` can see in production
that the runs happen. B-273 filed: the 06:30 run still records a notice as told when no channel took
it (older than this story).

## The second Opus check (11 Dec, fresh subagent, opus, xhigh) on the fixed diff

Nothing had to be fixed before the commit: no critical or high defect, no boundary crossed, earlier
findings 1 to 4 and 6 closed (it ran the related suites: 1,228 passed). Three new low findings and
a nit, all fixed anyway, each after its test had failed:

| # | Finding | Done |
|---|---|---|
| R1 | A fault told after a job, seen resolved by a late morning run and back the same day was dropped as a repeat, and recorded as told | The mark also holds the last morning run's time |
| R2 | A new-warning check that "could not answer" never got its closing notice | Only a real fault closes silently |
| R3 | A run by hand just before 08:00 made that slot count as missed early | A slot still ahead is never counted |
| nit | A test fixture did not assert the check thread had finished | It does |

Left: when the sent-log drops a notice as a repeat, the log line still says "told" (the log only).
**For `SA-034-W1`:** the first run after the deploy loads 30 days of logs once (SA-040's design), and
log writes wait a few seconds for it.

## Step B: tests and manifest (final)

- `tests/unit/ops/test_watchdog_after_job_sa034.py`: 33 passed.
- Full suite through the memory guard on the committed code: PASS (10,186 passed, 5 skipped,
  1 xfailed; browser step 62 passed; peak anon 1,247 MB).
- Guards: broad-except, deletions, watches, handoff size, lock: OK. Map regenerated, both pages rebuilt.
- Base `54b4b74d`. Digest of the code, config and test diff (sha256, first 16): `68a3bce278b977fa`.
- Files: `config.yaml`, `config/milestones.yaml`, `core/ops/watchdog/after_job.py` (new),
  `core/ops/watchdog/{checks,degradation,engine,runner}.py`, `services/data/stores/source_health.py`,
  `services/scheduler/python/job_runs.py`, `tests/conftest.py`,
  `tests/unit/ops/test_watchdog_after_job_sa034.py` (new), `tests/unit/test_job_runs_sa036.py`,
  `tests/unit/test_witness_sa042.py`, `docs/TECHNICAL_DESIGN.md`, the architecture map and the records.

## Production: SA-034-W1 passed (2026-12-25 06:17 IST)

Read by autopilot 1225-0611-p9 (read-only, CLAUDE.md section 9), at the owner's standing word.

The nine named watches are present and satisfied; new_kinds_of_warning is pending on thesis_reviewer, which did log warnings. 24 Dec 17:45 console line "after ipo_refresh_pm: 4 checked"; no "checks after" or "no channel took" line. The one after-job alert followed by a next-morning alert (21 to 22 Dec) was followed because a new part (core.delivery.outbox) appeared, and it restated the current list; nothing was told again for itself.
