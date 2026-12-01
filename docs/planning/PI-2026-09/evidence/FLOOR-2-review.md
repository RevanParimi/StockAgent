# FLOOR-2 fresh-session review — the active share grows only on measured edge (shadow)

**Verdict: accepted** at `d67cbd7`, merged to `main` as `0c83f15`. No critical, high or medium
finding. Two low, latent findings on which dives count as picks (F1: a dive the shelf refuses
since PR-047 counts; F2: a stock's re-dives count as separate picks), measured in production and
routed together to BACKLOG **B-149** (B-55 points to it). They cannot move a recorded target
before YARD-1's size-matched figure is on every pick of a window, and the trigger says to fix
them before that read. One nit fixed in the records commit (N1). Production check `FLOOR-2-S1`
added.

Card [FLOOR-2](../stories/FLOOR-2.md); implementation receipt
[FLOOR-2-implementation.md](FLOOR-2-implementation.md). Lane: decision path (the card's: the
share of the book held in stocks against the index). Profit-path step: size, in shadow.

## Context

- **A fresh session** (not the implementing one): autopilot `1201-2328-p1`, code-server, Opus 5.5
  at xhigh, Tue 1 Dec 2026 from about 23:28 IST. It read the card, the receipt, REVIEW.md, the
  diff and the code it calls (the auditor's store and dive lane, the dive record, the shelf's
  re-dive rule, parking, deployment, the NSE calendar and listing, the scheduler's grading time).
  It did not see the implementing chat.
- **Revision:** `story/FLOOR-2` = `d67cbd7` on base `a28b467`. `git diff a28b467 d67cbd7 |
  sha256sum` = `22f5210e…5dc224a8`, as recorded. `kt_manifest.py
  verify … FLOOR-2-manifest.json --rev d67cbd7`: 18 files, mismatches [], `review_input_sha256`
  `430c7744…`, as recorded.
- **The merge** `0c83f15` differs from `d67cbd7` only under `docs/planning/` (the implementing
  phase's records commit `8dcacb3`): `git diff --stat d67cbd7 0c83f15 -- . ':(exclude)docs/planning'`
  is empty.
- Box check "nothing new" at the start; the daily health line for 30 Nov was already written;
  GitHub CI for `a1fab4c` (origin/main) already recorded green in HANDOFF.

## The contract checked

The receipt's pre-registered rule (its first section), item by item against the code:

- **Limits** (`clamp`, `step`): 40 to 80, steps of 10, start 40; a stored target out of range or
  not a number is carried within limits. Matches.
- **The picks** (`picks`): the auditor's `dive` rows at 30 sessions, first row per reference,
  `is_buy_dive` at the shelf floor read on the read day (`discovery.min_conviction`, 0.55, the
  same 0–1 scale as the rows' conviction), companies only by the cached NSE listing (`INE…`, not
  RR/IV): a fund, a trust, an unknown symbol and a non-number grade are left out and counted.
  Matches the rule's words; see F1 and F2 for what "the ideas the product would shelve" misses.
- **The window** (`window_after`): `graded_on` (the maturity day, `trading_days_after(issued,
  30)` in `idea_lanes.grade_calls`) after `trading_days_ago(read, 60)` and on or before the read
  day: 60 sessions. Matches.
- **Issue-time:** every grade's exit close is on or before its `graded_on`, so on or before the
  read day; the 16:30 read sees only grades written by earlier nights (the auditor runs at 23:45
  IST, `scheduler.py`), so a grade maturing on a read day is read next month (O2). No look-ahead.
- **The step** (`step`): down under 10 picks or a mean below −1.00 over the NIFTY 50; up only with
  the mean and the median above +1.00 over both yardsticks, every pick sized; else hold; figures
  rounded to two places before the comparison and as stored. Matches, in that order.
- **When** (`read_due`, `rule_for`): the first row starts at 40 and counts as its month's read;
  a read at the first review of a later calendar month; carried otherwise; a failed read writes
  no row and the next review reads. Matches.
- **What the book would hold** (`would_hold`): stocks at the target, never above the regime's
  share; the index as FLOOR-1's `exposure_cap`; no regime (or an unknown label) read as calm.
  Matches the receipt (D8; an unknown label is tested as calm).
- **Nothing traded:** `active_share` imports no trade path and writes only its own file; the
  pipeline calls it after the value point inside its own `try`. Account deletion removes the
  user's whole folder (`atlas_store.delete_user_completely`), the new file with it.

## Independent adversarial examples [local reproduction]

`analysis_data/floor2-review/test_floor2_review_cases.py` (ignored; run inside the worktree at
`d67cbd7`), expected figures worked by hand in each docstring: **5 passed**.

- **R1, re-dives** (F2): four shelved stocks re-dived every 21 sessions, read 4 Jan 2027. AAA's
  three dives +15, BBB's three +3, CCC's two −5, DDD's two −10 over the NIFTY 50. By dive: 10
  picks, mean +2.40, median +3.00; with a size-matched figure equal to each excess the rule steps
  **up** 40 → 50. By stock: 4 stocks (under 10), mean +0.75, median −1.00: no step up on any
  reading.
- **R2, end to end:** the real auditor file (12 company dives at +2, a fund at +20, a STRONG BUY
  under the floor at +30), the implementer's parking book (stocks ₹7 L, index ₹2.9 L, cash
  ₹10,000). 2 Dec: start 40, 12 picks, mean and median +2.00, `left_out {"fund": 1}`. 3 Dec:
  carried, no read. 4 Jan in RISK_OFF (50%): read, hold at 40 (no size figure); `would_hold`
  stocks ₹4 L, index ₹1 L (50% of ₹10 L less ₹4 L), cash ₹5 L; the scorecard line for that week
  reads those figures word for word.
- **R3, concurrency:** eight threads append a row for one date at once (8 threads, under the
  box's 100): one stored, seven refused.
- **R4, the 23:45 grading:** 1 Feb's window starts before 4 Jan, so a grade maturing on the
  January read day is read in February.
- **R5, a year of reviews:** every weekday from 2 Dec 2026 to 31 Dec 2027 with the market leading
  and trailing in alternate months: 13 reads, one per month; targets within 40 to 80; no move over
  10.
- **Planted bugs** (each one line, reverted after; the tree clean): 10 picks read as too few; the
  window's edge included; a read every day; no regime cap: **each caught** by the story's tests.

## Production evidence [measured, read-only]

At the owner's standing word for read-only reads (CLAUDE.md section 9; REVIEW.md's production
gate): three `railway ssh` probes from StockAgent that import no product module, open nothing for
writing and print counts and aggregates only (scripts and outputs in
`analysis_data/floor2-review/`), 1 Dec about 23:55 IST.

- The primary user's auditor file: 4,396 rows, 124 in the dive lane (10 sessions 86, 30 sessions
  20, 60 sessions 16, 90 sessions 2). **All 20 30-session dive grades carry no verdict** (issued
  18 Jul to 10 Oct, seeded rows); so the first row's measure will read **0 picks**, and windows to
  about February hold some of these rows, left out silently (O1). 35 BUY dives at the floor are
  graded at 10 sessions (35 stocks).
- The dive record (`dives.jsonl`): 182 dive rows, 152 seeded and 30 recorded at the dive (from 28
  Nov; 29 new, 1 re-dive). 100 rows rated BUY across 98 stocks: two stocks have two.
- Since PR-047's model verdict is recorded (28 Nov): **21 band-BUY dives at the floor, 14 the
  model rated BUY and 7 NEUTRAL** (F1).

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| F1 | low (latent) | `core/portfolio/active_share.py:115-134` (`picks`, through `ideas.is_buy_dive`); `idea_lanes.dive_calls` | **A dive the shelf refuses counts as a pick.** Since PR-047 the shelf and the buy doors also need the model's own BUY; the graded dive row carries only the composite's band (BACKLOG B-55), so a band BUY the model rated NEUTRAL is a FLOOR-2 pick. Measured: 7 of the 21 band-BUY dives since 28 Nov. Their 30-session grades mature from 11 Jan 2027, so the **1 Feb 2027 read** is the first whose window holds them. The receipt's "the ideas the product would shelve" is then not true. Cost when live: a step of 10 points is about ₹10 L moved between the index and stocks on a third of the evidence the book never buys. | BACKLOG B-149 (a), B-55 points to it. No target can move on it before YARD-1's figure is on every pick of a window (until then the share cannot rise, and down at 40% moves nothing). |
| F2 | low (latent) | `active_share.py:118-122`, `:185` | **A stock's re-dives count as separate picks.** The shelf re-dives a kept idea about monthly and each re-dive is its own graded row, so up to three overlapping 30-session grades of one stock fall in a 60-session window; the 10-pick minimum and the median count dives, not stocks (PR-018's B-54 shape). R1: 10 dives of 4 stocks step up where 4 stocks would not. Measured: rare today (2 of 98 stocks with two BUY dives; 1 re-dive among 30 dives since 28 Nov). | BACKLOG B-149 (b), same trigger. |
| O1 | observation | `picks` | Seeded dive rows with no recorded verdict (41, all seeded; all 20 30-session grades so far) are left out without a count in `left_out`. They were shelved ideas. Self-healing: the at-dive rows replace them in the windows by about the March read; no target can move on them before then. | None. |
| O2 | observation | `measure` | The window's `to` is the read day, but the auditor grades at 23:45, after the 16:30 read: a grade maturing on the read day is in the next month's window (R4). | None. |
| N1 | nit | `docs/TECHNICAL_DESIGN.md:41-42` | The KT's version note said "written against the code on its review branch"; after the merge, "committed with it", as FLOOR-1's. | Fixed in this phase's records commit (documents only). |

Not findings: an unknown regime label is drawn as calm in `would_hold` where FLOOR-1 keeps the
units (a picture only, D8, tested); the row is written outside the user's lock (the receipt's own
limit); dives read from the default user's file for any portfolio (only `primary` parks).

## Commands and results

- `pytest tests/unit/test_active_share_floor2.py` (worktree at `d67cbd7`): **41 passed**.
- This review's 5 cases with the focused set near the change (17 files and `tests/unit/pipeline`:
  the story's tests, the autopilot pipeline and settings, SA-049, PR-009's exit evidence,
  FLOOR-1, the portfolio pipeline, settings, store and reconciliation, the digest text, the
  scorecards of B-12, PR-013 and PR-002, the delivery brief): **679 passed** in 11 s.
- Guards on `d67cbd7`, each exit 0: broad-except OK (132 grandfathered), deletions OK (44 listed),
  watches consistent (49 open), docs check `errors []`, the architecture map matches the code.
- **Not run:** the full suite. It passed on `d67cbd7` in the implementing phase (main 9,080
  passed, browser 62 passed), and the merge changes no code. The runner runs it on the exact
  commit before the window's push.
- **Not exercised:** the 16:30 run in production; the weekly email's rendering of the new line
  (it is one more `kind: line` entry, as the others).

## Documents

KT section 6 (`TECHNICAL_DESIGN.md`), `AUTOPILOT_GUIDE.md` section 7 and its configuration row,
`PRODUCT_MAP.md`, `TEAM_TESTING_GUIDE.md` case 07-Z and the architecture map describe the
reviewed behaviour. The PDF is not regenerated (AGENTS.md). N1 fixed.

## Acceptance checklist

- [x] The rule in plain words, pre-registered in the receipt before any shadow row: yes (no row
  exists; none can before the deploy).
- [x] Tests on made-up markets: a leading sleeve grows, a trailing one shrinks, within limits:
  yes (the story's tests; R5 over a year).
- [x] Nothing traded: yes (ledgers and value points identical with the shadow on and off).
- [x] A fresh-session review: this receipt.
- [ ] `FLOOR-2-S1` after four weeks of shadow rows and the first monthly read: added, pending.

## Production

Not deployed: `0c83f15` goes out with the runner's next push of `main` (window from 2 Dec 00:10
IST, the full suite first), with FLOOR-1 and FIX-046. From the first 16:30 review after it, the
primary book (the one that parks) gets a row a review day; the first will start at 40% with a
measure of 0 picks (O1). **`FLOOR-2-S1`** (STATE, `config/milestones.yaml`): read-only, from 17:15
IST on Fri 1 Jan 2027 (the 20th review day is 30 Dec, and 1 Jan is the first monthly read after the
start), deadline Fri 22 Jan; its pass rule is the implementation receipt's, plus the window's
distinct stocks beside its picks and the band-BUY dives the model rated otherwise (B-149's
trigger). Switching the rule on needs the owner's word after it.

## Decision

**Accepted.** FLOOR-2 is `done`; production verification `pending_deployment`. B-149 must be
fixed (or the owner keeps the rule as it is) before the first read where every pick of the window
carries YARD-1's figure, the first read that can raise the share, and at the latest before
`FLOOR-2-S1`'s switch-on decision. Next: YARD-1.
