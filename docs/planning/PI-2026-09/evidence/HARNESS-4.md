# HARNESS-4 — A paid run stops at three times its estimate

10 Dec 2026, autopilot `1210-1708-p1`, Sonnet 5.5 with an Opus check.
Lane: **light** (research scripts run by hand; nothing is bought, sold, sized or graded, no ledger or
access change). Accepted without a fresh-session review. Base `adc574f`.
Diff digest (`git diff adc574f -- scripts tests tools/architecture_map/model/curated | sha256sum`):
`2695c5f942fa1ca1a0c2be9aec304af1a3e82b496f7658ff54a1046ceed0ad53`.

## What it does

`scripts/spend_cap.py`: inside `with spend_cap(model_calls=…, serper_searches=…, tavily_pages=…)`
every model request of the OpenAI SDK (each attempt, its own retries too) and every Serper search
and Tavily page sent through `requests` is counted. The request that would pass 3x its estimate is
not sent, and from then on no paid request of any kind is. The stop is a `BaseException`, so the
product's `except Exception` cannot turn it into one more failed call.

`role_bench.py` already caps itself in dollars (`--max-usd`); it now also takes `--estimate-usd`
(cap = 3x). The others go through the product's own calls, which hand no price back, so their cap
counts requests: a second mechanism beside the dollar one, where the card hoped for one.

## Which scripts carry the cap

| Script | Estimate | At the stop |
|---|---|---|
| `lenses/bench.py` (the next paid run, PR-032-B1) | per stock: 6 Serper, 2 Tavily, 4 model calls (20 stocks: 120, 40, 80) | finished stocks kept, saved after each; no rule outcome; exit 1 |
| `model_bench.py` | per turn: 3 model calls, 4 Serper, 2 Tavily | finished turns written |
| `reasoning_bench.py` | one call a job | finished rows written |
| `fix042_replay.py` | one call an arm | arms not sent count as failed, and it says so |
| `role_bench.py` | dollars: `--estimate-usd`, or the cap as `--max-usd` | as before: rows kept, `meta.json` says stopped |

In `reasoning_bench.py` and `fix042_replay.py` at most 3 attempts a call is exactly 3x, so the cap
is a backstop there. `fix042_replay.py` is piped to production and now imports
`scripts/spend_cap.py` from `/app`: it needs this commit deployed (without it, it fails before any
call).

**Without it, bounded by their own arguments:** `research/serp1.py` (at most `--cap` or its plan,
one send each; piped alone, so it cannot import), `lenses/draft_lens.py` (one call),
`explain_trades.py` and `backfill_cases.py --apply` (one call a trade or holding; they write product
rows, so a mid-run stop is not wanted), `role_bench_collect.py --news N` (N searches).

A 429 retry counts although it is not billed, so a long rate-limited stretch could cut a run early.

## Opus check (fresh subagent, xhigh), two passes

First pass, two must-fix, both fixed and each shown by a test that failed first:
1. The count sat above the SDK's retry loop, so a timing-out model sent 3 requests for each one
   counted. Now counted per attempt (`_send_request`).
2. After the stop, a kind with no estimate still went out (the chat's news tool falls back from
   Serper to Tavily). Now every paid kind is refused; `model_bench.py` got a Tavily estimate.

Also fixed: the chat bench's search estimate was half a healthy run's (2 → 4 a turn); a thread left
by a timed-out turn could spend after the cap's block; the lens bench's mid-run and cut files could
read as a decision (`b_ready`). Its notes on unlisted scripts are in the list above.
Second pass: nothing still wrong, nothing newly broken.

## Tests

`tests/unit/test_spend_cap_harness4.py` (new, 17 cases: a real SDK client on a fake network, sync,
async, retries, threads' handlers, the two older benches' loops, `--estimate-usd`) and two cases in
`tests/unit/test_lens_scripts_pr032.py` (the lens bench stops at 36 calls of a 12-call plan and
keeps the finished stock). Full suite and guards: guarded run PASS, 10 Dec ~17:55 IST: 9,876 passed, 5 skipped,
1 xfailed; browser step 62 passed; peak anon 1,779 MB. Handoff size, watches, broad-except,
deletions and KT checks OK.

Found on the way, not from this change (it fails without it too): B-258.
