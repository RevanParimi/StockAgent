# FIX-059 — implementation receipt: revenue is read from "Operating Revenue" when "Total Revenue" is gone

**Story:** [FIX-059](../stories/FIX-059.md), P0, the owner's word of 8 Dec 2026 ~17:55 IST (ahead of
the order). Profit-path step: **invest** and **hold** (the fundamentals section's status feeds the
data gate, so every verdict and the 16:30 review's exits).

**Lane: decision path** (the card's): the fundamentals status decides whether the gate abstains, so
it changes what is bought and what the review acts on. **Status: `review_required`.** The fresh
review, from `REVIEW.md`, is the next phase in a new conversation; only its acceptance merges the
branch. Then the card's push rule applies (the owner's "push at once" for this story).

## Phase

- **Implementation** (autopilot `1208-1820-p10`, code-server, Opus 5.5 at xhigh, Tue 8 Dec 2026
  from 18:20 IST). Baseline **`66dbfdc`** (`main`). **Revision: `4734485`** on `story/FIX-059`
  (local only, one commit).
- **Production:** nothing read, written, run or spent. Yahoo's public statements were read from the
  box with yfinance 1.3.0 (the pinned version, the same as production) for the probe below.
- Box check "nothing new"; triage: 0 causes pending (8 Dec's list already worked); the health line
  for 7 Dec was already written.

## What was built

| Where | Change |
|---|---|
| `services/data/fetchers/fundamentals.py` | `_REVENUE_ROWS = ("Total Revenue", "Revenue", "Operating Revenue")`: revenue is read from the first row the quarterly statement lists, by exact name ("Cost Of Revenue" is never revenue). `get_financials` returns `revenue_row` (additive; None when no revenue row was listed and zeros were substituted). `get_fundamentals_result` names a row other than "Total Revenue" in `reason` (`revenue read from the "Operating Revenue" row (no "Total Revenue" row)`) without changing the status. The prompt text (`_format_fundamentals`) is untouched |
| `tests/unit/shared/test_operating_revenue_fix059.py` (new) | 28 tests, below |
| Docs | `TECHNICAL_DESIGN.md`: "Revenue rows" (new, after "Bank income statements") and the bank bullet's revenue sentence; `TEAM_TESTING_GUIDE.md` case 02-S; the architecture map's model regenerated (line count, commit) and both pages rebuilt |

Nothing else changed: the bank-format rule (FIX-003), the freshness bound, the newest-quarter
blank rule (SA-002 M2), `missing_rows` and the gate are as they were.

## Why "Operating Revenue" is the same figure [measured, 8 Dec, Yahoo's public data]

- Seven listings probed (SUZLON, TCS, RELIANCE, HDFCBANK, YESBANK, TVSMOTOR, PAYTM): none lists
  "Total Revenue" or "Revenue" in its quarterly or annual statement; all list "Operating Revenue".
- **TCS, June 2025 quarter: "Operating Revenue" ₹63,437 Cr**, TCS's reported revenue for that
  quarter (the figure "Total Revenue" carried) [from memory of TCS's published result, not re-read].
- **SUZLON, Sep 2026 quarter: gross profit ₹1,530.60 Cr = "Operating Revenue" ₹4,869.05 Cr − cost of
  revenue ₹3,338.45 Cr**: the row is the statement's top line.
- On 2 Oct (FIX-003's probe, its fixtures) YES Bank, IDFCFIRSTB, RBLBANK, FEDERALBNK and PAYTM listed
  "Total Revenue" and "Operating Revenue" with the same figures.
- Banks keep their FIX-003 reading: YESBANK and HDFCBANK list "Operating Revenue", "Interest Income"
  and "Net Interest Income" and no operating row, so they stay bank-format.

## Tests

The invariant is written by hand from today's shapes, not from the code: row names and newest
figures from the 8 Dec probe (older quarters made up, 2% apart), expected text and margins worked
by hand.

| Test | What it holds |
|---|---|
| `TestTodaysShapes::test_status_follows_the_statement_shape` (8 shapes × 2 tickers) | SUZLON's and YES Bank's 8 Dec shapes read `ok`, the row named in the reason; 300 days old reads `stale`; its newest quarter blank reads `fallback`; no revenue row (only the two cost-of-revenue rows) reads `fallback` with "zeros substituted: revenue", for a bank too; "Total Revenue" beside "Operating Revenue" reads as before with no note; "Revenue" beside it is read and named |
| `test_the_cases_are_not_vacuous` | the fallback shapes really lack every revenue row; today's two shapes have no "Total Revenue" |
| `TestFigures::test_suzlon_reads_its_figures_in_crores` | exact text: ₹4869.05/4771.67/4674.29/4576.91 Cr, EBITDA 618.46…, margin 12.7%, QoQ +2.0%, YoY +6.4%; the reason is the note alone |
| `test_the_prompt_is_the_same_under_either_row_name` | the same figures under "Operating Revenue" give byte-identical prompt text |
| `test_total_revenue_wins_when_both_are_listed` | 1000 under "Total Revenue", 900 under "Operating Revenue": 1000 is read, margin 20.0% |
| `test_the_structured_result_names_its_revenue_row` (4) | `revenue_row` for a standard, a bank, both listed, none (then "revenue" in `missing_rows`) |
| `test_peer_margins_read_operating_revenue` | `get_peer_margins` gives SUZLON 12.7, not 0.0 |
| `TestTheGateFollows` (3) | through the real bundle, health record and gate: today's SUZLON and YES Bank shapes leave no unusable essential section and the gate does not abstain on fundamentals; with no revenue row it still abstains with "essential fundamentals=fallback" |

- **On the old code (`66dbfdc`'s fetcher, the new tests): 20 failed, 8 passed** (the 8 are the
  fallback and "Total Revenue" cases, which the old code already read correctly).
- On the revision: the new file and the two neighbouring files (`test_bank_statement_fix003.py`,
  `test_data_health_contract.py`): **238 passed**.
- Command: `.stockai/bin/python -m pytest -q -p no:cacheprovider tests/unit/shared/test_operating_revenue_fix059.py tests/unit/shared/test_bank_statement_fix003.py tests/unit/shared/test_data_health_contract.py`
- **Full suite** on `4734485` through the memory guard (`scripts/ci/guarded_suite.py`): **PASS** (exit 0), 18:27-18:55 IST: main step 9,678 passed, 5 skipped, 1 xfailed in 549 s (peak anon 1,540 MB); browser step passed in 1,136 s (peak anon 2,093 MB); no process left behind
- **Guards:** `check_broad_except.py` OK (129 grandfathered); `check_kt_docs.py` no errors;
  `tools/architecture_map/model/check.py` matches; `check_deletions.py` OK.

## Step 3: other readers of Yahoo's labels [code; measured 8 Dec]

- **Statements:** `quarterly_income_stmt` in `fundamentals.py` is the only statement the code reads
  (no annual statement, balance sheet or cash flow). Its four other rows ("Operating Income",
  "EBIT", "Gross Profit"; "Interest Income", "Net Interest Income") are still listed where they
  were. `get_peer_margins` reads through `get_financials`, so it is fixed with it.
- **Valuation and the sector agents** read `info` keys, not statement rows: 21 keys in the code.
  All are present today except `priceToSalesTrailingTwelveMonths` (absent for all seven) and
  `enterpriseToEbitda` (absent for the two banks). The valuation section prints "N/A" for them and
  keeps its status (P/E, EPS and P/B are present). B-236 (c).
- **Seen beside it, not this story's:** INFY and HCLTECH statements are in US dollars
  (`financialCurrency` USD), shown as ₹ Cr (Infosys's Sep 2026 quarter "₹514 Cr" for about $5.14
  billion); HDFCBANK's newest listed quarter is 30 Jun 2025, so it reads `stale`. B-236 (a), (b).

## Step 4: a data-health line for a source change [decided: not in this story]

A run-level line that says, in words, "fundamentals fallback in 42 of 43: a source change, not a
stock's problem" would have named this cause in the alert itself. It is not folded in: it changes
no reading, and the P0 fix stays small for its fresh review. It goes with the owner's 8 Dec rule
"log a job's stopped output at ERROR, not WARNING" into one light entry, **B-237**.

## After the merge (the card's, for the review phase)

- Push at once if the window is open, otherwise at the owner's word given in the card, clear of
  any job within 40 minutes and never into the 16:30 review; the full suite on the exact commit
  first; then the deploy and `/health`.
- Then, read-only: the next analysis or 16:30 review shows fundamentals `ok` and reviews
  `completed`. Every session reviewed before the deploy (7 Dec's, and 8 Dec's if its review was
  gated too) left its stocks unreviewed; a rerun
  (`POST /scheduler/daily-review?review_date=<date>`) writes production and needs the owner's word.
  Recommended: yes, after the deploy, oldest first.
- The triage cause `09505e44f5` is already marked handled as FIX-059 (8 Dec).

## Self-review (same conversation; not a fresh review)

- `get_row` records the key it read; the result key is additive; no caller outside the fetcher
  reads `get_financials` (checked).
- A section reason is provenance only: `data_health` builds its verdict from statuses, not reasons
  (the gate tests pass with the note present). FIX-003's bank note set the precedent of a reason on
  an `ok` section.
- A statement listing "Total Revenue" with a blank newest quarter beside a filled "Operating
  Revenue" would still read `fallback`: one row is read for every quarter, so growth never mixes
  two rows. Not seen today (no statement lists "Total Revenue"); left as it is.
- The note will be on every analysis while Yahoo lists no "Total Revenue". That is intended: a
  reader can tell which line the figures came from.

## Review input

- Baseline `66dbfdc`, revision `4734485` (`story/FIX-059`, local only, one commit).
- `git diff 66dbfdc 4734485 | sha256sum` =
  `0a454a9fa063e0fce875ad77905ecd7215f5f041704d44be6d77b5b7562d6180` (8 files, +285 −11).
- Manifest: [FIX-059-manifest.json](FIX-059-manifest.json), review input sha256
  `a7d15968ff53144ba021325b0c260a112f7be1f68a29e345e7c239b1e7f7a5aa`; verify with
  `scripts/docs/kt_manifest.py verify` on the revision.
- Probe scripts (not tracked): `probe_labels.py` and `probe_annual.py` read Yahoo's statement rows
  and `info` keys for a list of tickers; rewrite from this description if needed.
