# ATTR-1 fresh-session review — the attribution by stage

**Verdict: accepted** at `f2cc957`, merged to `main` as `f6042fe`. One low finding (F1: funds in
the cut and on the shelf before 23 Oct move stage 3's figures; the answer stands, and the dive
looks worse without them), one nit (F2), one observation (F3). Follow-ups: BACKLOG B-144 and a
note on [FLOOR-2](../stories/FLOOR-2.md)'s card.

Card [ATTR-1](../stories/ATTR-1.md); implementation receipt [ATTR-1.md](ATTR-1.md). Lane: decision
path (the card's).

## Context

- **A fresh session** (not the implementing one): autopilot `1201-2030-p2`, code-server, Opus 5.5
  at xhigh, Tue 1 Dec 2026 from about 20:30 IST. It read the card, the receipt, REVIEW.md and the
  diff. It did not see the implementing chat.
- **Revision:** `story/ATTR-1` = `f2cc957` on base `7ba0d52`. Diff digest re-computed:
  `b784877be187f8db` (sha256, first 16, of `git diff --binary 7ba0d52 f2cc957`), as recorded.
  `kt_manifest.py verify --rev f2cc957`: 10 files, no mismatches, `review_input_sha256`
  `2b05ebf3`. The receipt's local evidence hashes all match (`attr1_probe.py`, `probe-out.txt`,
  the three scripts, `report-final.txt` and `.json`).
- **The merge** `f6042fe` differs from `f2cc957` only under `docs/planning/` (the implementation
  records of `b4f35ed`): no code differs from the tested revision.

## The contract checked

The card's five stages, each per screen and pooled at 10, 30 and 60 sessions, with counts and
medians, a plain answer with its certainty, one script that re-derives every number, a test on
a made-up market, labelled recommendations. Read-only: no model calls, no production writes.
Checked: entry at the close after the run (no look-ahead), a horizon counted only once it has
matured, the same price view as the screen (splits and bonuses converted), index returns on the
same two sessions, equal weights stated, the size buckets, the dived and shelved groups, the
book's split into idle cash and holdings, and the trade grading.

## Independent re-derivation (the card's last acceptance line)

A separate script, written for this review, imports nothing from `scripts/attribution.py`,
`screen_cut.py` or `missed_risers.py`. It has its own price reading (one row a stock a day, EQ
first), floors (EQ, close ≥ Rs 20, a company's ISIN, 60-row median traded value ≥ Rs 5 cr; no
circuit streak), returns (raw close ratio, splits and bonuses from NSE's action list, demergers,
capital reductions and schemes left out), size buckets, index lookups and book arithmetic. It ran
on the same `analysis_data/attr1/root` and index folder. Files (ignored):
`analysis_data/attr1/review/rederive.py` (`a99f6e9f9cea5f12`), output `rederive-out.txt`
(`3fe49381b086461b`); the companies-only variant `rederive2.py` (`402995870052b97f`), output
`rederive2-out.txt` (`1184d29156bdb6d8`). About 22 s and 31 s, one CPU.

| headline (30 sessions) | receipt | re-derived |
|---|---|---|
| from 29 Aug: universe − NIFTY 50 | −7.71 (median −7.32; 7; 1 led) | −7.72 (−7.32; 7; 1) |
| of it, size-matched − NIFTY 50 | −7.14 (−6.95) | −7.14 (−6.95) |
| cut − universe | +2.17 (+2.53; 5 of 7) | +2.17 (+2.53; 5 of 7) |
| cut − rest | +2.26 (+2.65) | +2.26 (+2.65) |
| shelved − cut / − top N | +1.61 / −5.28 (4 screens) | +1.61 / −5.28 |
| before 29 Aug: universe − N50, size, cut − universe | +3.46, +4.25, +2.98 | +3.45, +4.26, +2.99 |
| all 14: cut − rest | +2.69 (+3.00; 12 of 14) | +2.70 (+3.00; 12 of 14) |
| all 14: shelved − top N | −3.58 (−4.84; 9; 4 led) | −3.58 (−4.84; 9; 4) |
| 10 sessions from 29 Aug: universe − N50 / cut − universe | −1.85 / +0.83 | −1.85 / +0.84 |
| the book from 28 Aug, points | −7.86 = −7.50 + −0.36 | −7.86 = −7.50 + −0.36 |
| the book from 28 Aug, rupees | −3,36,561 = −2,43,654 + −92,907 | the same, to the rupee |
| the book, whole and each month | the receipt's table | every line the same; mean cash 69.1% |
| NIFTY 50 in November | +13.4% | +13.44% (23,053.10 to 26,150.55) |

Differences of 0.01 to 0.03 come from the two return methods. The per-screen universe counts
agree on 13 of 14 screens (11 Sep: 1,062 against 1,061, the circuit streak this check skips).

**The data.** NIFTY 50's closes equal PR-038's independent Yahoo `^NSEI` series on all 98 shared
days (largest difference 0). The NIFTY MIDCAP 150, SMALLCAP 250 and NIFTY 100 closes move with
their members' median in the price files over five 30-session windows (for example MIDCAP 150
−8.14% against a member median of −8.23%). The MICROCAP 250 member file is empty and unused (by
design, micro is every stock in none of the three lists).

**Adversarial traces.**

- An idea buy: ACMESOLAR, shelved Sat 18 Jul, entry close 20 Jul Rs 377.55, bought 22 Jul at
  Rs 369.60 (SWITCH). By hand: −2.11%, NIFTY 50 −1.00%, less it −1.11. The report: −2.11, −1.11.
- A sale: HAPPSTMNDS sold 10 Jul at Rs 386.30; 30 sessions on (21 Aug) close Rs 444.55: +15.08%,
  NIFTY 50 +0.19%, less it +14.89. The report: +15.08, +14.89.
- No idea buy is a fund. One sale (TATAMOTORS) is a symbol today's listing no longer knows (renamed
  since), not a fund.
- The report's notes are empty: no screen skipped, no shared entry, no missing index close.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| F1 | low | `scripts/attribution.py:575-590` (the groups), `size_of` (:179) | **Funds count as stock picks.** The screens from 10 Jul to 16 Oct hold 2 to 9 funds in their 40 (mostly liquid ETFs: LIQUIDPLUS, CASHIETF, LIQUIDCASE, LIQUID1, SBILIQETF, LIQUIDBETF; some sector ETFs); from 23 Oct (PR-004, "only companies") none. The report counts them in the cut and, when shelved, as ideas, and buckets them as micro caps against the MICROCAP 250. Stage 1 and the book are untouched; stage 2 moves little; stage 3's means move. | BACKLOG B-144; a note on FLOOR-2's card. Figures below. |
| F2 | nit | the receipt's wording; `:576` | **The "floor-passing" universe holds about 20 stocks a week below the liquidity floor**: the guards' rejected are in it (D2), and 446 of their 544 rejections are `low_liquidity`. Left out, universe − NIFTY 50 from 29 Aug is −7.73 (against −7.72). | No action; in B-144's fix if it is made. |
| F3 | observation | the receipt, answer 3 | **One stock carries the 30-session "shelved − top N" mean.** 11 Sep: MARKSANS +0.80 against SBC +39.37 (−38.57). Without it the receipt's −3.58 is +0.80 over 8 screens; the median (−4.84) and 4 of 9 led, both printed, are steadier. | Recorded here; the companies-only figures below are steadier. |

**F1, re-derived with funds left out** (the cut, the rejected and the shelf companies only; top N
from the companies of the cut; mean, median; screens; screens led):

| figure | receipt | companies only |
|---|---|---|
| from 29 Aug, 30 s: universe − NIFTY 50; of it size | −7.71; −7.14 | −7.75; −7.13 |
| from 29 Aug, 30 s: cut − universe; cut − rest | +2.17; +2.26 | **+2.02** (+2.24; 5 of 7); +2.07 |
| before 29 Aug, 30 s: cut − universe | +2.98 | +3.15 (7 of 7) |
| all 14, 30 s: cut − rest | +2.69 (+3.00; 12 of 14) | +2.69 (+2.44; 12 of 14) |
| all, 30 s: shelved − cut | +0.46 (−0.15; 9) | +0.67 (−0.31; 8) |
| all, 30 s: **shelved − top N** | −3.58 (−4.84; 9; 4 led) | **−9.17** (−6.42; 8 screens, 22 stocks; 2 led); without 11 Sep −4.97 |
| all, 10 s: shelved − top N | −2.61 (−3.04; 14; 4) | −3.02 (−3.10; 13; 4) |
| from 29 Aug, 30 s: every idea shelved − NIFTY 50 | −5.59 (n 6) | −2.82 (n 4) |
| from 29 Aug, 30 s: shelved − its size-matched | +3.34 (4 of 4) | +3.52 (3 of 3) |

What it changes: no conclusion and no recommendation. The universe's gap is still size, the
screen still earns about 2 points, and the dive against the screen's own top ranks looks worse,
not better (on 22 stocks: still weak). Two of the receipt's lines rest on a liquid fund: on
25 Sep the only idea shelved was LIQUIDCASE, and 2 of the 6 ideas from 29 Aug at 30 sessions are
liquid funds. What it costs: nothing today, since the report decides no trade. The risk is a
later rule that measures picks the receipt's way (R4) while the book holds a fund: FLOOR-1 puts
idle cash in a NIFTY 50 ETF. FLOOR-2's card now says its picks are companies only.

## Commands and results

- `git diff --binary 7ba0d52 f2cc957 | sha256sum`: `b784877be187f8db`.
- `scripts/docs/kt_manifest.py verify --rev f2cc957 evidence/ATTR-1-manifest.json`: no mismatches.
- In a detached worktree at `f2cc957`: `pytest -q tests/unit/test_attribution_attr1.py`
  **15 passed** (5.5 s). The tests work their figures out from fixed growth rates, not from the
  report's arithmetic. No test puts a fund in the cut (F1).
- Guards at `f2cc957`, each exit 0: `check_kt_docs.py` (errors `[]`), `check_broad_except.py`,
  `check_watches.py`, `check_deletions.py`, the map's `check.py`.
- The re-derivation scripts above; the trades by hand from `transactions.jsonl` and the price
  files.
- **Not run:** the full suite. It passed on `f2cc957` in the implementing phase (main 9,009 passed,
  browser 62 passed), and the merge changes no code. The window's push runs it on its exact commit.
  Not exercised: the probe against production (its output was re-used, hashes checked) and the
  60-session figures (one screen from 29 Aug).

## Acceptance checklist

- [x] A table per question, counts and medians beside the means, a plain answer with its
  certainty: yes. Stage 3's figures are restated here without funds (F1).
- [x] One script re-derives every number from the records; a test on a made-up market: yes (15
  tests, 22 of 22 planted bugs caught as recorded).
- [x] Recommendations for FLOOR-2 and the audit's step 4, labelled: yes (R1 to R8). F1 changes none.
- [x] A fresh-session review re-derives the headline numbers: this receipt.
- [x] Living documentation: KT section 8, PRODUCT_MAP, guide 06-V and the map describe the report
  as reviewed.
- Production verification: `not_applicable` (a hand-run read-only report; nothing deploys).

## Decision

**Accepted** at `f2cc957` (merged `f6042fe`). ATTR-1 is `done`. Follow-ups: B-144 (companies only
in the groups, funds shown apart, with a test), FLOOR-2's note. Next: FLOOR-1.
