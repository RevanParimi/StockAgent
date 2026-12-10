# PERF-1 — The daily triage also reads how slow the app is

Priority: **P1** · Scope: **planned** · Estimate: **2 points** · Lane: **light** (a harness script
in the separate `autopilot` repository, read-only on production: no product code, buy, sell, size,
grade, ledger or access change; accepted in its own session after an Opus check of the diff).
Origin: the owner, 9 Dec 2026 ("add such things which are not errors"); CLAUDE.md section 9.

Status lives in [STATE.json](../STATE.json), not this card. Follows FIX-061 (the Portfolio screen
that took 30 s showed no error anywhere: only Railway's metrics saw it).

**New conversation? Read first:** `autopilot/prod_triage.py` (`http_read`, `http_causes`),
`autopilot/tests/test_prod_triage.py` (class `HttpMetrics`), `autopilot/README.md` "The daily
production triage".

## What is wrong

A page that is slow, or a client that gives up after a minute, writes no ERROR row and sends no alert.
The triage read errors, alerts and the witness only, so a defect like FIX-061 went unseen until the
owner complained.

## Build (done)

1. `prod_triage.py` reads the app's HTTP requests of the last 7 days with `railway logs --http
   <deployment> --json`, one call per deployment (the CLI shows one deployment's requests and refuses
   10,000 lines; 5,000 works), the deployments listed by `railway metrics --http --json`. Read-only
   verbs only. Kept per request: method, path with ids folded to `:id`, status, duration, time.
2. Per method and path, p50 and p95 of the last 24 h against the 6 days before. A cause when:
   p95 over 3 s (at least 5 requests); or p95 over 3x the median of the days before (at least 10
   requests before, and p95 over 500 ms: 40 ms to 150 ms is not a defect); or any 4xx/5xx that took
   over 10 s (a client giving up). They go through the same fingerprint, handled and quiet-days logic
   as an error.
3. An unreadable or capped read is a note and the "read was partial" banner; a partial read now
   reaches a phase even with no cause.

Not built: the phone-size synthetic check of the main screens (needs a read-only test login; a card of
its own, HARNESS-ARCHITECTURE 2.5).

## Done means

Tests in `autopilot/tests/test_prod_triage.py` pass; one live read-only run shows real requests; the
first daily triage after it names `GET /portfolio` as a slow failure until FIX-061-W1 passes.
