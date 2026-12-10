# FIX-041 — fresh-session review: each holding's stop uses its own market-cap bucket

**Story:** [FIX-041](../stories/FIX-041.md), P2, decision path (when a holding is sold).
**Implementation receipt:** [FIX-041-implementation.md](FIX-041-implementation.md).

## Review context

- **Fresh session** (autopilot `1203-2148-p4`, code-server, Opus 5.5 at xhigh, Thu 3 Dec 2026
  from 21:48 IST). It did not write the code and read no implementing chat: only the card, the
  receipt, the diff and the code it touches. Box check "nothing new" at the start.
- **Reviewed revision `47bb5fe`** (`story/FIX-041`, one commit on baseline `b1eecdb`).
  `git diff b1eecdb 47bb5fe | sha256sum` = `4be5967dafcf68cf94ec7ee759949226cd21745aa20fa55a9fc7da4cae6e2bfd`
  (13 files, +450 −45), as the receipt says; `kt_manifest.py verify FIX-041-manifest.json --rev
  47bb5fe`: mismatches [], review-input SHA-256 `1ab95a15…`. No drift.
- **Merged to `main` as `c7509c1`** (no fast-forward). `main` had moved since the baseline by one
  records commit (`9da2ea6`, documents only), so the merge's code is the reviewed revision's:
  `git diff --stat 47bb5fe c7509c1 -- core services src tests` is empty.

## Contract checked

The stop is `clamp(3 × ATR%, floor, cap)` of the holding's bucket (large 8–12% from ₹65,000 crore
free-float, mid 12–18% from ₹20,000 crore, small 15–22%), one notch tighter for a conservative
profile; an unread cap is mid with a WARNING naming why; each advice row names its bucket; the
case's purchase window uses the same bucket; no sale on the first run without the owner's word.

Traced by code inspection, from Yahoo's company details to every consumer:

- `surveillance.float_mcap_read` (floatShares × currentPrice, else regularMarketPrice, else
  previousClose, ÷ 1e7) never raises: `_yf_info` catches everything and returns {}; non-numbers,
  zero, negative, NaN and infinity are "unread" with a reason.
- `pipeline.mcap_of` reads each symbol once a run (two users holding it read it once) and passes
  `(crore, why)` to `build_signals` and to the case upkeep's `retry_invalidation`.
- `build_signals` → `atr_stop_pct` → `decide`: `stop_breach` (`pnl ≤ −stop`) and
  `trailing_stop_breach` (drawdown from the peak ≥ stop, once armed) both read it, under either
  exit rule, and the PR-009 shadow verdict reads the same signals. The data gate cannot block an
  EXIT. The identity hold's record carries the bucket too.
- **The case's invalidation price** (exit rule `evidence`, production's): the purchase stop sets
  only the window's lower edge; the level itself is the dive's. So a bucket can decide whether a
  level is used, never which; the replay's 3 retry cases get a price under either bucket, the
  same price.
- **Consumers of `stop_pct`:** `explain.py` (stop and trail prices), the weekly digest, the
  pipeline's summary line and the narrator: all read the record, none recomputes a stop. No other
  caller of `compute_stop_pct` or `resolve_cap_bucket` remains (its unit moved from rupees to
  crore: every caller checked); no caller passed `market_cap_inr`.
- **Storage and rollback:** advice rows are JSONL read as `AdviceRecord(**row)`; the two new
  fields default to "", and a reverted build ignores them (Pydantic's default `extra`). The
  rationale hash (grading key) is from triggers and notes only, unchanged.
- **Narrative:** `_user_suffix` is appended after the model text and after its cache, so every
  narrative names the bucket; a row from before FIX-041 reads as before.
- **Discovery** (`float_mcap_cr`, the ₹500 crore free-float floor) now goes through the same read:
  see O1.

## Independent adversarial examples [local reproduction, scratch, not committed]

`tests/unit/test_zz_fix041_review_scratch.py` in a detached worktree at `47bb5fe`. Yahoo is faked
at `surveillance._yf_info` (the network boundary), so the real `float_mcap_read` and the real
portfolio run (`run_post_review_pipeline`, the executor included) run. Each expected figure is
worked by hand: shares × price ÷ 1e7, then the clamp.

| # | Input (cost ₹100, ATR 2% of the close) | Expected and observed |
|---|---|---|
| 1 | 2.247e10 floating shares at ₹89 = ₹2,00,000 crore | EXIT `stop_breach` at 8.0%, `large`, basis "free-float ₹200,000 crore: large (8-12%)"; the sale executed (no holding left); Yahoo asked once |
| 2 | 2e9 shares at ₹89 = ₹17,800 crore | HOLD at −11%: 15.0%, `small` |
| 3 | ₹67,000 crore at cost (6.7e9 shares), close ₹91 (−9%): ₹60,970 crore | HOLD: 12.0%, `mid` (F1; before FIX-041 also HOLD) |
| 4 | ₹21,000 crore at cost (2.1e9 shares), close ₹87 (−13%): ₹18,270 crore | HOLD: 15.0%, `small` (F1; before FIX-041: EXIT at 12%) |
| 5 | yfinance's `Ticker` raises mid-run, close ₹87 | the run goes on: EXIT at 12.0%, `mid`, "market cap unread (Yahoo's company details could not be read)", a WARNING naming the symbol |
| 6 | conservative profile, cap unread | `large` 8–12% "one notch tighter than mid" (as before FIX-041: None was mid, the notch made it large) |
| 7 | discovery: floatShares −5e8; then "2.5e8" and "1000" as strings | None (unread); ₹25,000 crore |

**7 passed** on `47bb5fe`. With the two lines of the old behaviour put back in the worktree (the
run passing no cap, the purchase stop at `resolve_cap_bucket(None)`): **3 of the story's 30 tests
fail** (the run's sale, both purchase-stop tests) and 4 of these 7 (1 to 4); the restore was
checked clean.

## Tests checked

The story's 30 tests take every expected number from the card's figures as literals (8.0, 21.0,
12.0, the basis strings), not from the code. The run's test goes end to end through the real
pipeline and executor with two users. Mocked boundaries: `pipeline.float_mcap_read` and
`cases._float_mcap` (the suite's autouse fixture answers "unread", the behaviour before the
story), `_yf_info` in the read's own tests; no real Yahoo, SMTP or push call. The fixture is the
pre-FIX-041 behaviour, so no other test's expectation changed.

## Findings

| ID | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| F1 | **Low** (design, latent) | `core/portfolio/pipeline.py:220-224` (`mcap_of`, read at the day's price) | The bucket follows the day's price, so **a fall through a line widens the stop before it can fire**. A holding with ₹65,000-70,652 crore at cost reaches its large stop (8%) already mid (12%); one with ₹20,000-22,727 crore at cost and a 12% stop is held past −12% once it falls under ₹20,000 crore (15%), where the old code sold. Measured on the replay's figures: 2 of the 5 large holdings (₹71,780 and ₹67,004 crore) cannot reach their new stop (12% at the moment it matters, as before FIX-041); none of the 12 mid holdings is in the band worse than before. Cost when it occurs (made-up): ₹65,000 at −13% held to −15%, about ₹1,950 more lost. Changes no sale today (the replay). | **B-206** extended (the direction, the bands, the remedy: the bucket from the free-float shares at the holding's cost, a one-line change in `mcap_of`'s caller; a sharper trigger counted by `FIX-041-W1`) |
| N1 | Nit | `core/portfolio/narrator.py:81-83` | A conservative notch's narrative names the bucket used: a small company reads "(mid-cap bucket)". The row's basis says "one notch tighter than small for a conservative profile". | Recorded, no change |
| O1 | Observation | `services/data/fetchers/surveillance.py:207-229` | Discovery's free-float floor: a negative Yahoo figure was a rejection (`low_float_mcap`) and is now unread (a degraded check, the buy allowed); NaN and infinity passed silently and are now named as degraded. Yahoo gives no negative count in practice; no buy changes on a real figure. | Recorded, no change |
| O2 | Observation (inferred) | the free-float read | If Yahoo's free-float count lags a bonus or split ex-date while its price is already adjusted, the cap halves for a few days and the bucket can drop. | In **B-206** |
| O3 | Observation | the 16:30 run | About 30 more Yahoo calls a run, each up to yfinance's 30 s timeout if Yahoo hangs; the same class as each holding's price-history read already made there. The replay read 30 in seconds from production. A failure is mid. | Recorded, no change |

No critical, high or medium finding.

## Commands and results

```
git diff b1eecdb 47bb5fe | sha256sum                                     -> 4be5967d… (matches)
kt_manifest.py verify FIX-041-manifest.json --rev 47bb5fe                -> mismatches []
# a detached worktree at 47bb5fe
pytest -q <14 files: test_stop_bucket_fix041, test_portfolio_advisor(_switch), test_portfolio_narrator,
  test_portfolio_pipeline, test_autopilot_pipeline, test_deploy_idle_cash_sa049,
  test_investment_case_pr005, test_price_history_shape_fix038, test_discovery_fetchers,
  test_discovery_universe_guards, test_surveillance_sector_fix011, test_disclosures_pr011,
  test_missed_risers> + the scratch file                                 -> 391 passed (10.5 s)
pytest -q scratch tests/unit/test_zz_fix041_review_scratch.py            -> 7 passed
# the same worktree, the old two lines put back
pytest -q tests/unit/test_stop_bucket_fix041.py <scratch>                -> 7 failed (3 + 4), 30 passed
check_broad_except OK (129 grandfathered); check_deletions OK (44); check_watches OK (57 open);
check_kt_docs errors []; architecture map check.py: matches
# main after the merge c7509c1
pytest -q <the same 14 files>                                            -> 384 passed (7.2 s)
check_broad_except OK; architecture map check.py: matches
```

Not exercised here: the full suite (the implementing session's on `47bb5fe` through the memory
guard: PASS, main 9,244 passed, 5 skipped, 1 xfailed, browser 62; the merge changes no code; the
runner runs it on the exact commit before its push); production (the implementing session's
read-only replay of 3 Dec 21:17 IST stands; nothing to read before the deploy).

## Documents

`docs/AUTOPILOT_GUIDE.md` (the Stop row, the two thresholds) and `docs/TEAM_TESTING_GUIDE.md`
(07-AA) describe the reviewed behaviour; 07-AA's status line now says accepted. KT
(`TECHNICAL_DESIGN.md`) names no stop bucket, and no other living document says every stop is mid.
The PDF is not rebuilt (AGENTS.md).

## Acceptance

| The card asks | Verdict |
|---|---|
| Each holding's free-float cap read once a review, in crore, passed to `build_signals` and `purchase_stop`; unread stays mid and names why (a WARNING) | Met (traced; example 5) |
| Each stop names its bucket in the advice record's notes or narrative | Met (`stop_bucket`, `stop_bucket_basis`, the narrative) |
| The replay in the receipt; no first-run sale without the owner's word | Met: none would newly be sold, so no word is needed |
| Independent tests: 8% / 21% / mid with why | Met (literals from the card) |
| Fresh-session review | This receipt |

## Production check

`FIX-041-W1`, read-only, after the first two weekday 16:30 IST review runs from the deploy
carrying `c7509c1` (from 18:00 IST Mon 7 Dec 2026 if the runner deploys it on Fri 4 Dec; deadline
Thu 10 Dec). The command and pass rule are in STATE `pending_production_checks`. Production
verification: **pending_deployment**.

## Verdict

**Accepted** for `47bb5fe` (merged as `c7509c1`). FIX-041 is done; not deployed.

## Production

**`FIX-041-W1`: passed.** Read 9 Dec 2026 (autopilot 1209-0832-p1, read-only, at the owner's standing word, CLAUDE.md section 9): the advice ledger (1 portfolio file), the runs of 7 and 8 Dec (sessions 4 and 7 Dec): 29 of 29 rows name a bucket each run (13 mid, 5 large, 11 small), 0 stops outside their range, 0 market caps unread, 0 unread log lines, no holding changed bucket. Probe output (counts only): `analysis_data/watches-1209/` (git-ignored). Production verification: **verified**.
