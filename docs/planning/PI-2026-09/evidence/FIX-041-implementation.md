# FIX-041 — implementation receipt: each holding's stop uses its own market-cap bucket

**Story:** [FIX-041](../stories/FIX-041.md), P2, carded apart from [FIX-038](FIX-038-implementation.md)
(1 Dec 2026). Profit-path step: **sell** (the stop decides when a holding is sold).

**Lane: decision path** (the card's: when a holding is sold). **Status after this phase:
`review_required`.** The next fresh conversation performs the hard review from `REVIEW.md`; this
phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1203-2108-p3`, code-server, Opus 5.5 at xhigh, Thu 3 Dec 2026
  from 21:08 IST). Baseline **`b1eecdb`** (`main`). **Revision for review: `47bb5fe`** on
  `story/FIX-041` (local only, one commit). Only a fresh review's acceptance merges it.
- **Production:** one read-only replay (below), at the owner's standing word (project CLAUDE.md
  section 9): `railway ssh` with a piped script, Thu 3 Dec 21:17 IST, clear of every job (the
  next, 23:00). It read the portfolios, cases, config and NSE's daily files on the volume and
  Yahoo's public pages; it wrote, sent and spent nothing. Nothing pushed, deployed or run.
- Box check "nothing new" at the start; the daily health line for 2 Dec was already written.

## What was built

| Where | Change |
|---|---|
| `surveillance.float_mcap_read` (new) | `(free-float market cap in ₹ crore, "")` from Yahoo's company details (`floatShares` × `currentPrice`, else `regularMarketPrice`, else `previousClose`), or `(None, why)`: details unread, no free-float share count, no price, or not a number (NaN and infinity count as none). Never raises. `float_mcap_cr` (discovery's free-float floor) is now its first half |
| `advisor.resolve_cap_bucket` | Takes **crore**, as `advisor.large_cap_floor_cr` (65,000) and `mid_cap_floor_cr` (20,000) are; it took rupees and no caller passed any. None, zero, negative or NaN is mid |
| `advisor.stop_bucket` (new) | The bucket whose floor and cap clamp the stop: the cap's bucket, one notch tighter for a conservative profile. `compute_stop_pct` uses it (same arithmetic as before) |
| `advisor.stop_bucket_basis` (new) | `(bucket, why)` for the record, e.g. `("large", "free-float ₹200,000 crore: large (8-12%)")`; unread: `("mid", "market cap unread (Yahoo gave no price): mid (12-18%)")` and a WARNING naming the symbol and the reason; a conservative notch adds ", one notch tighter than small for a conservative profile" |
| `advisor.build_signals` | `float_mcap_cr` (crore) and `mcap_gap` replace the unused `market_cap_inr`; the stop is clamped to the holding's bucket; `AdvisorSignals.stop_bucket` and `stop_bucket_basis` |
| `advisor.decide` | Both advice records (the identity hold's too) carry `stop_bucket` and `stop_bucket_basis` |
| `AdviceRecord` | Two new fields, `stop_bucket` and `stop_bucket_basis`; "" on rows written before (every one of them mid). A record only: nothing reads them into a decision. The rationale hash is unchanged in form (triggers and notes only) |
| `narrator._user_suffix` | "Your position: −11.0% vs a 8.0% stop **(large-cap bucket)**."; a row without a bucket reads as before |
| `pipeline.run_post_review_pipeline` | `mcap_of`: each held symbol read **once a run** (a symbol two users hold is read once), passed to `build_signals` and to the case upkeep's `retry_invalidation` |
| `cases.purchase_stop` | Clamps to the bucket of `mcap(symbol)` (default `float_mcap_read`), read only once the ATR is known; `retry_invalidation` and `write_for_buy` pass it through. A retry or a backfill reads today's cap (Yahoo keeps no past figure) |
| `tests/conftest.py` | `_no_market_cap_read` (autouse): the suite's reads answer unread (mid, every stop before this story) unless a test answers them, as the corporate-action list's fixture does. Without it the hermetic guard fails every pipeline test on the Yahoo call |

## The replay (step 2) [measured, read-only, 3 Dec 21:17 IST]

`analysis_data/fix041/replay_probe.py` (output `out/replay.txt`): no product module imported
(B-41); yfinance's caches in a temporary folder, removed; production's `config.yaml` (buckets as
shipped, large from ₹65,000 crore, mid from ₹20,000 crore, ATR 20 × 3, arm 10%, `exit_rule:
evidence`; no `ADVISOR*` variable set); NSE's 2 Dec close from production's daily file; Yahoo's
1-year history and company details for each holding, read from production.

- **30 holdings** (one portfolio, balanced). **Every cap read**: none unread, and none whose
  free float is above Yahoo's total market cap. **Buckets: 5 large, 12 mid, 13 small.**
- **Stops:** 5 **tighter** (large: 12.00% to 11.41%, 8.30%, 8.25%, 8.00% and 8.00%); 13
  **wider** (small: to 15.00%, from 12.00% to 14.95%); 12 unchanged (mid).
- **Stop breach:** none under either. The nearest of the tighter five is −1.4% against its new
  8.25% (6.9 points away); the nearest holding of all is mid, unchanged (−8.1% against 12%).
- **Trailing stop:** 4 armed (2 mid, 2 small), none fires under either; the tighter stops are
  on holdings not armed.
- **Would newly sell on the first run: none.** So, by the card, the merge and the push need not
  wait for the owner's word. Prices move before the deploy; the first review after it is a
  16:30 run after the push window.
- **Sold today's way and held by bucket:** none.
- **Cases:** 30 of current holdings: 21 with a price (kept), 6 without and not marked for a
  retry, **3 marked for a retry**: each gets a price under both the mid and its own bucket.
- **Free float against total market cap:** 12 of the 30 would fall in another bucket on Yahoo's
  total market cap. The thresholds are free-float figures (`config.yaml`), so this is the
  design, recorded for the review.
- **Near a threshold:** one holding reads ₹19,815 crore, 0.9% under the mid line, so a 1% rise
  moves it to mid and its stop from 15% to 12% (its ATR 3.17%). BACKLOG **B-206**.

## Tests [local reproduction]

- **New:** `tests/unit/test_stop_bucket_fix041.py`, **30 tests**, every expected number worked
  by hand from the card's figures. The card's three: ₹2,00,000 crore with ATR 2% gets **8%**;
  ₹3,000 crore with ATR 7% gets **21%**; no cap read gives **12%**, mid, and the WARNING names
  the symbol and the reason. What it costs: a large company at −11% is **EXIT `stop_breach`** at
  8% and was HOLD at 12%; a small company at −19% is **HOLD** at 21% and was EXIT at 18%. The
  identity hold's record names its bucket. Thresholds at 65,000 and 20,000 crore on either side,
  zero, negative, NaN and None. The conservative notch (small to mid, 18%; large stays large).
  The narrative's words; a row from before FIX-041 reads without a bucket. Nine free-float reads
  and their reasons. The purchase stop at each bucket, no cap read when the ATR is unknown, its
  default reader. **The portfolio run end to end** (two users, BIGCO at ₹2,00,000 crore and MIDCO
  unread, both −11%): BIGCO sold at 8% in both portfolios, MIDCO held at 12% with its reason,
  Yahoo asked once per symbol.
- **Against the old behaviour:** with the run passing no cap and the purchase stop at
  `resolve_cap_bucket(None)` (the baseline's two lines, put back on `47bb5fe`): **3 fail**, the
  run's sale and both purchase-stop tests. The baseline `b1eecdb` cannot run the file at all: the names it tests (`float_mcap_read`, `stop_bucket`, the record's fields) do not exist there, and `build_signals` takes no cap in crore.
- **Changed:** `test_portfolio_advisor.py::test_cap_bucket_resolution` (crore, not rupees).
- **Near the change:** the 55 test files that run the portfolio run, the cases, the advisor, the
  narrator or the free-float read: **3,015 passed, 1 xfailed**.
- **Guards:** broad-except OK (129 grandfathered), deletions OK (44 listed), watches OK (57
  open), docs check no errors, architecture map regenerated (`model.json`: the pipeline's import
  of `surveillance.py`; line counts; `TREES.md`: the stamp) and its check OK.
- **Full suite** (`scripts/ci/guarded_suite.py`) on `47bb5fe` (3 Dec, 21:19 to 21:46 IST): **PASS**,
  main step 9,244 passed, 5 skipped, 1 xfailed (463 s, peak anon 1,394 MB); browser step 62
  passed (982 s, peak anon 1,903 MB); no process left behind.

## Acceptance

| The card asks | Where |
|---|---|
| Each holding's free-float cap read once a review, in crore, passed to `build_signals` and `purchase_stop`; unread stays mid and names why (a WARNING) | `pipeline.mcap_of`, `float_mcap_read`, `stop_bucket_basis`; the run's test, the three card tests |
| Each stop names its bucket in the advice record's notes or narrative | `AdviceRecord.stop_bucket` and `stop_bucket_basis`, and the narrative's "(large-cap bucket)" |
| The replay in the receipt; no sale on the first run without the owner's word | above: **none would newly be sold** |
| Independent tests: 8% / 21% / mid with why | the first three tests |
| Fresh-session review | next phase |

## Self-review [code inspection; not the fresh review]

- **A bucket can change on price alone.** The cap is read each run, so a holding near ₹20,000 or
  ₹65,000 crore can change bucket from one day to the next, and its stop by up to 6 points (3
  between the small and mid floors, 4 between mid's and large's, 6 between mid's cap of 18% and
  large's 12%). The ATR already moves the stop daily; nothing holds a bucket steady. One holding
  is 0.9% under a line today. B-206, with its trigger.
- **Yahoo's free-float count is unchecked.** No second source (NSE's own figure is not read).
  The replay found no float above the total cap; a wrong count could put a holding in another
  bucket. The advice row now says which figure was used, so a wrong one can be seen.
- **The purchase window of a retry or a backfill uses today's cap,** not the buy day's. The 3
  cases marked for a retry get a price either way.
- **One call per held symbol a run:** about 30 Yahoo company-detail reads at the 16:30 run (the
  replay read 30 in seconds from production). A failure is mid, as every stop was before.
- **`float_mcap_cr` in discovery:** a NaN, infinite, negative or non-numeric Yahoo figure is now
  unread (a degraded check, `float_mcap:SYM`), where NaN and infinity passed the floor silently
  and a negative failed it. No buy changes on a real figure.
- **The rationale hash** is computed from triggers and notes as before; the bucket is not a
  note, so an unchanged verdict keeps its hash form.
- **Plain words** (`explain.py`) state the stop price from `stop_pct`; they do not name the
  bucket. The advice row and the narrative do.

## Review input

- Baseline `b1eecdb`, revision `47bb5fe` (`story/FIX-041`, local only, one commit).
- `git diff b1eecdb 47bb5fe | sha256sum` = `4be5967dafcf68cf94ec7ee759949226cd21745aa20fa55a9fc7da4cae6e2bfd` (13 files, +450 −45).
- Manifest [FIX-041-manifest.json](FIX-041-manifest.json) (per file, git blob and SHA-256):
  review-input SHA-256 `1ab95a152e5d3e5bb972aff5435ff4fab160308228ade06bf1a73da051e2ab6e`;
  `kt_manifest.py verify … --rev 47bb5fe`: mismatches [].

## Production watch (proposed, added with acceptance)

`FIX-041-W1`, read-only, from the first weekday 16:30 IST review run after the deploy, for 2
such days: counts only. From each portfolio's advice ledger, the day's rows: how many carry a
`stop_bucket`, counted by bucket and by "market cap unread"; each row's `stop_pct` against its
bucket's floor and cap. From `data/logs/console/<day>.log.gz`: `free-float market cap unread`
lines, counted. Pass: every row of the day names a bucket, each stop inside its bucket's range,
and at most 3 holdings unread a day. Fail: a row without a bucket after the deploy, a stop
outside its range, or most holdings unread (then Yahoo's details are not reaching production).
A sale whose bucket differs from the holding's previous row is listed by number (B-206).

## Documents

`docs/AUTOPILOT_GUIDE.md` (the Stop row; the two thresholds in the settings table),
`docs/TEAM_TESTING_GUIDE.md` (case **07-AA**, the card's three holdings and the conservative
notch; FIX-041 in HT-07's related list), the architecture map (regenerated), and BACKLOG
**B-206** (new, written on `main` with these records; the branch does not touch BACKLOG, so
its merge stays clean). `docs/modules/M5-portfolio.md` is MOD-5's dated reading of 2 Dec and is
not changed. The PDF is not rebuilt (AGENTS.md).
