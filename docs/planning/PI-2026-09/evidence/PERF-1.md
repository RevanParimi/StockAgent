# PERF-1: the daily triage also reads how slow the app is

Story: [PERF-1](../stories/PERF-1.md), P1. Origin: the owner, 9 Dec 2026 ("add such things which are
not errors"; CLAUDE.md section 9). Lane: **light** (a harness script in the separate `autopilot`
repository; read-only on production; no product code). Autopilot `1209-2249-p10` (Sonnet 5.5,
high), 9 Dec 2026. **Accepted without a fresh-session review**, after Opus checks of the diff
(below). The code lives in the `autopilot` repository (`prod_triage.py`, `tests/test_prod_triage.py`,
`README.md`); this repository holds the story, the receipt and the records.

## Why

FIX-061's 30-second Portfolio screen wrote no ERROR row and sent no alert; only Railway's metrics saw
it, and only because the owner complained. The triage read errors, alerts and the witness; it now
also reads request times.

## What it does

- `railway logs --http <deployment> --json` for every deployment created in the last 7 days and the
  one live when the window opened, listed with `railway deployment list --limit 50 --json` (the older
  `railway metrics --http` lists only the newest 5; one deployment's log shows only its own
  requests; 10,000 lines is refused, 5,000 works and keeps the newest). Read-only verbs only.
- Kept per request: method, path (ids, tickers and uuids folded to `:id`, also URL-encoded), status,
  duration, time. No address, agent or request id.
- Judged window: the last 24 h (longer if the last read was longer ago), against the days before it.
  A path with at least 3 requests whose p95 is over 3 s, or over 3x its median of the days before
  (at least 10 requests before; p95 over 500 ms), is a cause; so is any 4xx/5xx that took over 10 s.
  Same fingerprint, handled and quiet-days logic as an error.
- Calls: 30 s each, 100 s for the whole HTTP read. The newest deployment must read; an older one
  that fails only shortens the baseline (a note). A line cap is "partial" only when the kept lines do
  not reach the judged window. A partial read now reaches a phase even with no cause (before, only
  with a cause). A blind HTTP read is no evidence that an HTTP cause is fixed (`observe()`).

## Live read (9 Dec, 22:5x IST, read-only, nothing written)

13 s, 264 requests since 2 Dec, 57 in the judged window on 39 paths. Two causes, both the symptom
FIX-061 fixed and `FIX-061-W1` watches: `GET /portfolio` slow (4 requests, p50 28 s, slowest 75 s)
and `GET /portfolio` ended 4xx/5xx after over 10 s (3 requests). The first daily triage after the
push will name them; each phase works a new cause: mark them `FIX-061` with `triage --handled`.

## Tests

`autopilot/tests/test_prod_triage.py`, class `HttpMetrics` and one `Observations` test: 37 tests in
the module pass (`python3 -B -m unittest tests.test_prod_triage`). They cover p95 and the ratio rule
(judged on p95, not p50), the exact edges (2 and 3 requests, 3,000 and 3,001 ms, 9 and 10 before),
20 requests where p95 is not the maximum, fingerprints that stay quiet once handled, id folding
(numbers, uuid, encoded ticker, `^NSEI`, `NIFTY 50`; route words such as `/ui/bootstrap` stay),
the 7-day read over more than 5 deployments, the newest failing versus an old one, a hung call and
the deadline, a cap inside or outside the judged window, a longer window after a missed day, and a
non-UTC `now`. The Railway CLI is always replaced; no test touches production.

## Opus checks

1. **Check 1 (Opus, xhigh): NOT READY, 8 findings, all fixed.** Only the newest 5 deployments were
   read, so "7 days" was about 1.5 days and a busy deploy day lost half the 24 h; a cap made every
   triage "partial" for good; the FIX-061 case itself (4 requests) was under the 5-request minimum;
   six sequential 150 s calls could let `timeout 200` kill the whole triage; a blind HTTP read
   counted toward "resolved"; the window ignored a missed day; URL-encoded tickers were not folded;
   `now` assumed UTC. 12 of 17 mutations of the code survived the first tests; tests for the missed
   edges were added.
2. **Check 2 (same reviewer, on the fixes): NOT READY, narrowly, 3 findings, all fixed.** A failure
   or hang of the *previous* deployment (which served most of the judged day after a night deploy) was
   silent or only a baseline note; the cap check used a different window start than the judgement;
   `REMOVING` was missing from the status list (49 of the last 50 deployments are `REMOVED`, and the
   tests had only `SUCCESS`). Fixed with `inside` (a deployment live in the judged window), one shared
   `judged_start`, and an exclusion set of states that never took traffic; tests added.
3. **Check 3: READY.** 42 tests pass; his mutation set (10 mutants: status filter variants, window
   start, `inside` always true or false) all fail the tests; a live read-only run gave 264 requests
   over exactly 7 days in 11.7 s and both `/portfolio` causes. One low edge (a `FAILED` newest
   deployment) fixed by adding `FAILED` to the never-served set, with a test.

Committed in the `autopilot` repository as `657e67b` and pushed there (it deploys nothing); the whole
harness test folder passes (372 tests, 318 s). This repository's commit holds the records only.

## Deferred

The phone-size synthetic check of the main screens needs a read-only test login: a card of its own
(devops-product HARNESS-ARCHITECTURE section 2.5). A request over 10 s that ended 200 is not a
cause by itself (the two streaming paths would be noise); a p95 over 3 s catches it when a path has
3 requests.
