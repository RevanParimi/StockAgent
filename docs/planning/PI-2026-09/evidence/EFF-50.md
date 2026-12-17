# EFF-50 — Half the cost per accepted story, at equal quality

Card: [stories/EFF-50.md](../stories/EFF-50.md). Lane **light** (harness measurement: no buy, sell, size, grade, ledger or
access change). Story status: in progress (step 1 of 5 done).

## Step 1: the yardstick (autopilot `1217-0701-p1`, 17 Dec 2026, Sonnet 5.5 at high)

**Built** (harness repository `agent-harness`, base `acaf22e`, commit `6f5e13c`, pushed; nothing of the app changed):
`token_report.py --cost [--since "YYYY-MM-DD HH:MM"] [--each]`, `tests/test_eff50.py`, one README line. It reads
`logs/harness.db` (outlives the transcripts) and prices every model call, subagents included, at API prices: a measure of
use, not a bill. Dollars and tokens per accepted story (`done` in STATE), by lane, by workflow (who built, who checked), by
token type and model, an **estimate** of where tokens come from (the method of `logs/token-split/`), a check against
Claude Code's own session totals, and what the log lacks. A phase counts for a story only when its summary header names
exactly one id with no watch suffix; watch reads and several-story phases are on their own line, inside "loaded".

**Tests:** `test_eff50.py` 19/19; `test_token1/2/3` pass; `--phase` (the runner's live use of the file) read this phase's
transcript. Each fix of the review was proven: the tests failed without it (the last one in a scratch copy: 174% against
100%). The whole harness suite was not run (only `token_report.py` changed; its own tests were).

**Opus check** (Sonnet wrote the code; fresh subagent, Opus at xhigh, read only, three passes). Fixed: (1) 24 runner
phases started a minute apart are linked to none and were counted as manual chats ($114; LOG-2, SA-035, PR-005, PR-007
read too cheap); (2) watch reads and several-id headers were charged to the first id, so `--since` pulled in old stories
(47 → 43 accepted from 7 Dec); (3) an Opus helper of an Opus builder read as a check; (4) "fix after the fresh review" read
as a review, then "second fresh review" as a build; (5) the estimate priced a cached first call as written. Third pass: no
fault. Not fixed (minor): no stories in range prints one line only; the STATE path names PI-2026-09, as `--stories` does.

**Cross-check:** for phases since 7 Dec the total equals `logs/token-split/levers.py`: 147 phases, $600.39. Priced over
Claude Code's own total: median 0.989 (lowest 0.941) over 295 phases.

## The baseline, read 17 Dec 06:55 IST (measured, except where it says estimate)

| | since 7 Dec | all (since 17 Nov) |
|---|---|---|
| accepted stories | 43 | 128 |
| per accepted story, median / mean | $11.03 / $14.67 | $13.35 / $15.84 |
| loaded (all phase spend / accepted) | $15.49 | $17.00 |
| tokens per story, median | 26.4M | 34.5M |
| light stories, median / mean | $10.36 / $12.24 | $11.12 / $12.80 |
| decision-path, median / mean | $15.40 / $20.29 | $15.66 / $21.44 |

- Since 7 Dec, by dollars: cache write 36%, cache read 35%, output 28%. Opus subagents (the checks) 36%, Opus phase
  sessions 43%, Sonnet phase sessions 22%.
- Since 7 Dec, **estimate** of origin: output written 29%, the fixed start 17%, own output read again 16%, search and print
  of code 13%, planning and docs 7%, git 7%, connectors after the first call 4%, source reads 3%.
- Outside the figures: manual chats $406 (all), $118 (since 7 Dec). The log lacks 60 accepted stories' phases (done by
  hand or before it); 34 phases name no story ($73).

**For step 2:** the card's "$2.06 build + $3.63 check" are per phase; per story the light Sonnet-build-and-Opus-check path
is $10.36 median since 7 Dec (28 stories). No saving is claimed: nothing was changed but the measurement.
