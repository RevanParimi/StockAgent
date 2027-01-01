# DATA-2 fresh review (1 Jan 2027): accepted

**Context:** fresh session (autopilot `0101-1043-p10`, Sonnet 5.6); it built none of the story. Light lane with a fresh review.
**Reviewed:** `1ac0513a` on `story/DATA-2`, base `3a65e2ab`; `git diff 3a65e2ab 1ac0513a | sha256sum` starts `d7f0c6c60b7ea022`
(29 files, +2,077, -20). Merged as `6b5ed3dd`; outside docs the merge is identical to the tested commit.
**No code changed by this review**, so it owes no new suite and no Opus check.

## Contract checked
- A day is an IST day, today is never counted, a closed day is never rewritten: read in `_bridge_one`, and run.
- Times: each writer of a dated source that was looked at stamps a zone (UTC or IST): `log_store._now`, `run_logger`,
  `api_usage`, `analysis_logger`, both shadow logs, the portfolio's `_now_iso`, the console's IST lines.
- No reader of a live decision: the only importers of `metrics_store` are the bridge, the command and the 06:30 check.
- No user or stock in a label or a page row (route as written in the code); the env switch `METRICS_ENABLED=false` is coerced.
- The bridge cannot stop the watchdog; `store_sizes` (23:30) is written before the 06:30 count.

## Own examples (a script written for this review, its counts from `zoneinfo`, not from the bridge)
600 model calls, 300 run-log rows, 400 console records, 80 trades and 120 results over 10 days, 40% of the times within
seconds of IST midnight, written through the real telemetry schema (WAL), read by the bridge:
| Case | Result |
|---|---|
| The night is cut after 7 day writes (as a redeploy would), then runs again | every source equals the raw rows, 10 of 10 days |
| A second run on the same morning | `metrics` and `days` unchanged |
| The next morning, rows at 00:00:05 and 23:59:59 IST | 2 of 2 counted |
| A half-written `.log.gz.part` beside a console day | read as one unreadable row (finding 1) |
| A late line in a plain file beside the day's gzipped part | left out, the day still closes as complete (finding 2) |

## Findings (none critical, high or medium)
| # | Severity | Where | What | Disposition |
|---|---|---|---|---|
| 1 | low | `metrics_cards.py` `_console` (`*.log*`) | the gzip sweep's unfinished file is read as text: one "not understood" row. Only while it is being written, or after a crash until the next sweep | B-429 (c) |
| 2 | low | `_console`, `.log` skipped when `.log.gz` exists | a line logged late for a gzipped day waits in a plain file and is not counted; needs a record emitted after 00:15 for the day before | B-429 (d) |
| 3 | low | `job_runs` is written when a job ends | a job still running at 06:30 the next morning is missing from its day | B-429 (e) |

## Checks
- Full suite on exactly `1ac0513a` (clean copy, 1 Jan 10:07-10:34): 13,354 passed, 5 skipped, 1 xfailed, browser 59 passed.
- The builder's proof on the same commit: `proven DATA-2`; the push gate runs it again. Guards and Atlas logic: the
  implementation receipt. Not run again: nothing changed.
- The paper's run was held from starting a new review from about 10:48 to 10:56 for the examples.

## Acceptance
| Done when | Verdict |
|---|---|
| 7 past days equal the raw count; a second night changes nothing | met on made-up rows; on production: `DATA-2-W1` |
| A night that fails is named and filled in the next night | met (tests in the suite; the cut-night example) |
| No reader of a live decision reads `metrics.db` | met |

Not exercised: production (not deployed), the real `page_times` volume (`DATA-2-W1` reads it).
