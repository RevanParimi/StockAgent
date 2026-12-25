# FIX-034 — fresh review receipt

**Story:** [FIX-034](../stories/FIX-034.md): the screen and the dive read each share's own price
history. Implementation receipt: [FIX-034-implementation.md](FIX-034-implementation.md).

**Review context: fresh session.** Autopilot session `1128-1608-p3` on the code-server, a new
conversation opened with "continue", Saturday 28 Nov 2026 from about 16:08 IST, outside the push
window. The implementing sessions (`1128-1303-p6`, `1128-1537-p2`) had ended at about 16:05 IST.
After a fetch, `origin/main` = `2b5cc4c` and `main` = `a2835e9` (8 commits unpushed). Production
was not read.

**Lane:** decision path, confirmed. FIX-034 changes which stocks the weekly screen offers (the cut
that deep dives and buys start from). It also changes the invalidation level a deep dive or a
watchlist BUY sets, and the autopilot's stop reads that level.

**Verdict: ACCEPTED** for `6c076fb`. Every acceptance criterion is met. No critical, high or medium
finding. Two low findings go to BACKLOG (B-71, B-72), and there are three nits. Merged into
`main` as `53f3b77`.

## Review input, verified

| Check | Result |
| --- | --- |
| Branch | `story/FIX-034` = `6c076fb0265f1861…`, three commits (`d740231`, `731a5d2`, `6c076fb`) on `c4f8ac1` |
| Diff digest | `git diff c4f8ac1 6c076fb \| sha256sum` = `75667787e6f3117b…`, the same as the implementation receipt |
| Manifest | `kt_manifest.py verify FIX-034-manifest.json --rev 6c076fb`: 27 files, mismatches `[]`, review input `f35fd2a07d0cc294…` |
| Files | 27 files, +1,486 / −140, as the receipt says |
| Where it ran | a detached worktree at `6c076fb` in the scratchpad (focused tests, reviewer cases, mutants, guards, real-data checks); the full suite on the records commit in the main checkout |
| Merge | `git merge-tree --write-tree main story/FIX-034`: clean. `git diff 6c076fb 53f3b77` touches only `docs/planning/` (FIX-034's records from `a2835e9`), so the merged code is byte-identical to the reviewed revision |

## Contract checked

**KMEW's split, traced from NSE's row to the stop.** NSE's list row "Face Value Split
(Sub-Division) - From Rs 5/- Per Share To Re 1/- Per Share", ex `06-Nov-2026`, series EQ:

1. `action_record` reads it as a split of 5. `_read_list` keeps it, since its ex-date is on or
   before `as_of`, the window's last session.
2. `_convert` divides every price before 6 Nov by 5 and multiplies share volume and delivery
   quantity by 5. Turnover is left alone.
3. The 6 Nov row's previous close (Rs 3,143.30, as filed) is compared with the stored close
   before it. The file had not restated it, so it is divided: Rs 628.66. That makes 6 Nov a 3.8%
   rise, under every mark threshold.
4. The screen's universe, signals, guards and bulk deals all read `view.current`. The dive's
   `_atr_pct` takes the 6 Nov true range from Rs 628.66, not Rs 3,143.30, so its 20-session
   range is 5.5% rather than 29.4%. `entry_levels` then sets the stop 16.6% under the close
   instead of at the 22% cap.
5. That stop is the shelf idea's `invalidation_level`, which the autopilot's stop reads.
6. A watchlist BUY reads the same view as of the last close its analysis could read
   (`known`). A split after `known` is not applied, so the band stays in the rupees of the
   analysis.

**Every consumer of the view's output:**

- **The screen file.** A candidate's `close` is the file's own last close, since the last
  session is never converted. `degraded_checks` gains `corporate_actions: ...` and
  `price_basis:<SYMBOL> <why>` lines.
- **The cycle's summary.** `dark_checks` keeps `corporate_actions:` lines and drops
  `price_basis:` ones; `price_marks` and `corporate_actions` are new keys.
- **The watchdog.** `discovery_guard_sources` matches whole names, so a `price_basis:` line
  never trips it.
- **The dives, the shelf, `buy_candidates`' watchlist door and the weekly review's last closes**,
  which read one equity row a day.

I ran `git grep` over `EodStore`, `load_window(`, `load_day(` and `_load_eod(`. It finds the
receipt's list exactly. The three raw readers are `ipo_tracker`, `executable.panel_fn` and
`ipo_backfill`, each for the reason the receipt gives.

**The review's checks (REVIEW.md step 2):**

- **Issue time.** Rows after `as_of` are dropped, and only ex-dates on or before it are applied.
  NSE sets an ex-date before it happens, so any ratio applied was public by `as_of`. Detecting a
  move reads only prices on or before `as_of`.
- **Freshness.** The weekday 19:00 job and the Saturday cycle refresh the list. A list read
  before `as_of` is named (`_list_checks`).
- **Missing data.**
  - With no list, or an unreadable cache, the prices are read raw and named.
  - A list row with no readable ex-date is counted and named (RV11).
  - A share-count row that cannot be read is marked, and so is a listed change no ratio
    converts.
  - A list row of another series (debt) is ignored (RV8).
- **Bounded math.**
  - Every ratio is above 1 by construction (`_share_count_parts`: old face value above the new
    one; a bonus's two numbers above 0).
  - Each logarithm is guarded by `> 0`.
  - A blank close gives no move and no mark, and nothing crashes (RV10).
- **Duplicates and retries.**
  - One ex-date, kind and ratio listed twice is applied once (RV7).
  - Two different ratios on one day are marked, not applied.
  - A split listed under two ex-dates (a revised row) would be applied twice. The
    halving-or-doubling rule then catches the jump, and the history before it is cut and marked
    (RV9).
  - The cache is written through a temp file and replaced, and a failed fetch leaves it as it
    was (story tests).
- **Compatibility.** The `ScreenResult` schema is unchanged; the summary only gains keys.
- **Who can read it.** No access changes: the cache sits under `data/discovery`, and no route
  reads it.

## Adversarial examples, worked independently

These are my own cases, kept on this device under `analysis_data/fix034_review/`. The unit cases
(`test_review_adversarial.py`) work out each expected value by hand, or from the same history
with no split. The real-data checks read NSE's public files of 272 sessions (20 Oct 2025 to
27 Nov 2026) and NSE's list, as step 1 fetched them.

| # | Case | Expected | Result |
|---|---|---|---|
| RV1 | two splits of one stock (2:1 on session 100, 5:1 on 200) | closes and previous closes equal the unsplit path; momentum equal; share volume constant | as expected |
| RV2 | a 5:1 split whose ex-date falls on a day with no session | the same as the unsplit path | as expected |
| RV3 | the ex-date session missing from the store; the next file's previous close is the missing day's (already in the new shares) | closes converted; that previous close not divided again | as expected |
| RV4 | a 1:1 bonus on the first session read | nothing before it converted; that row's unrestated previous close halved | as expected |
| RV5 | a stock that moves from EQ to BE across its split | one row a day, converted, no mark | as expected |
| RV6 | a −60% demerger on the last session | marked and cut; one current row; no momentum; `entry_levels` on one row does not crash | as expected |
| RV7 | a 1:1 bonus listed twice under two subjects on one day | one ratio of 2 | as expected |
| RV8 | a list row of series N3 (debt) for the ticker | no ratio, no mark | as expected |
| RV9 | a 1:1 bonus listed under two consecutive ex-dates | not read silently: marked | as expected (the ×2 jump is cut) |
| RV10 | a blank close on the ex-date | no crash; the other closes converted | as expected |
| RV11 | a list row with exDate "-" | `corporate_actions: 1 rows of the stocks read have no readable ex-date`; nothing converted | as expected |
| R1 | real data: every split or bonus ex-day the view converts | the ex-day move in the view is within NSE's widest band, and the converted previous close matches the close before | 85 ex-days of 92 stocks: **0** over 20%, **0** previous closes off by 2% or more |
| R2 | real data: rows whose converted previous close is 25% or more off the view's close before | only restatements the receipt names | 3: CCAVENUE 19 Oct (the merge), SILGO-RE1 and URBAN-RE (rights entitlements, off the screen) |
| R3 | real data: a current-basis move over 50% with no mark | none | 0 |
| R4 | real data: does cutting a history change the liquidity floor's verdict? | none, ideally | 1 of 53 cut stocks: **EVONILE** (L1) |
| R5 | real data: stock-days with only a non-equity row, among stocks that trade as equity | (counted for N3) | 0 |

## Tests and the original defect

- **The story's 18 tests reproduce the defect's own path.** The stored rows, read raw, take the
  split for a fall of more than 1.0 in momentum; a debenture row moves momentum. The expected
  values come from the same history with no split, not from the view's code. The NSE client is
  a fake that raises or answers. `conftest.py` blocks the real client and the real cache for
  every test, so no real transport is reached. The suite is hermetic (SA-005).
- **Reviewer mutants: 13 of 14 distinct mutants were caught** by the story's tests. I ran each
  alone with `mutants.py` and `mutant2.py`, put the file back after each, and the worktree was
  clean afterwards. The 13 caught:
  - the previous close not converted;
  - the restatement check removed;
  - ex-dates after `as_of` applied;
  - other series kept with the last row winning;
  - share volume not multiplied;
  - a listed change that never cuts;
  - an unlisted halving that never cuts;
  - no list checks;
  - deals not converted;
  - rows after `as_of` kept;
  - the screen reading the raw window;
  - the watchlist reading raw rows;
  - marks not named.

  The one missed is N3.

## Findings

| # | Severity | Where | What | Disposition |
|---|---|---|---|---|
| L1 | low | `core/discovery/screen.py:117` passes `view.current` to `apply_guards`, whose liquidity floor reads `sym_win.tail(60)` (`core/discovery/guards.py:135`) | After a cut, the floor's 60-session median reads only the sessions since the cut, though turnover in rupees is not changed by a basis change. On 27 Nov (R4), EVONILE had been cut 12 sessions earlier: its median is Rs 3.19 crore on those 12 sessions and Rs 5.91 crore on 60. The floor is Rs 5 crore, so it fails where the stored rows would pass, and stays out for up to 48 more sessions. The other 52 cut stocks are unchanged. A high-turnover ex-day could also lift a short median above the floor. Whether EVONILE would have ranked into the cut was not measured, so there is no rupee figure | **BACKLOG B-71** |
| L2 | low | `services/data/fetchers/corporate_action_list.py:81` asks NSE for the `equities` segment only | NSE lists SME stocks' actions under `sme`. Step 1's list has no SM or ST row (EQ 2,153, InvIT 96, government securities 63, REIT 27). The view reads SM, ST and SZ as equity, so an SME stock's split or bonus goes unconverted: 2:1 or more is cut and marked, and a 3:2 bonus (−40%) is marked and read as a fall. The screen never offers an SME stock (`universe.py:30`, EQ only). A watchlist BUY could: `watchlist_idea` has no SME exclusion, so that stop would sit at the 22% cap for about 20 sessions. That is the same as before FIX-034, so nothing regresses. The KT said "every equity" | **BACKLOG B-72**; the KT now says "every mainboard equity" (records commit) |
| N1 | nit | the implementation receipt's step 3 | It says a stock whose history was cut ranks neutral on momentum "until it has 126 sessions of its own prices". `sig_momentum` averages the 6- and 12-month parts, and the 12-month part has no value until 252 sessions, so it is 252. KT section 8 says 252 correctly. VEDL's momentum is therefore neutral until about April 2027, and the receipt's comparison (neutral, not last) still holds | None |
| N2 | nit | `corporate_action_list.py:108-110` | `refresh_action_list` reads `EodStore().earliest_day()` after it makes the NSE client, outside its try/finally. A day file whose name matches the pattern but is not a date would leave the client open and raise, against its "Never raises". Both callers catch | None |
| N3 | nit | `tests/unit/test_price_view_fix034.py` | No test has a stock-day with only a non-equity row. The mutant that keeps every series passes all 18 tests, because with an equity row every day the rank sort still prefers it. The code drops such a row, and the 272 real sessions have no such day (R5) | None; RV8 and R5 |

**Observations, not findings:**

- The first row after a cut keeps the file's previous close in the old basis, as the receipt
  says. Only the upper-circuit streak reads that column, and a demerger's fall makes no streak.
- `degraded_checks` grows by about 45 `price_basis:` lines.
- Each watchlist item's view reads the whole list (2,339 rows). A watchlist holds a few items.
- **Step 1 before the code.** Git cannot show the order, because one wip commit (`c6abe02`, 13:35
  IST) holds both. The file times agree with the receipt: `measure-out.txt` at 13:16:53 IST, the
  view's cross-check (`check_view.py`) at 13:22:58.

## Living documents

These describe the reviewed behaviour:

- KT section 8 ("The screen reads each share's own price history"), section 3
  (`data/discovery/`), section 9 (the job) and the two reports' paragraphs;
- `CODEBASE.md`;
- `PRODUCT_MAP.md`;
- the testing guide's 06-S and 06-T (06-T's label is updated with this review);
- the architecture map, whose guard matches.

The records commit changes the KT's "every equity" to "every mainboard equity" in two places
(L2). The PDF is not regenerated (AGENTS.md, the owner's rule of 17 Nov 2026).

## Commands and results

Python 3.13.5 (`.stockai/bin/python`), hermetic.

```
git diff c4f8ac1 6c076fb | sha256sum
.stockai/bin/python scripts/docs/kt_manifest.py verify docs/planning/PI-2026-09/evidence/FIX-034-manifest.json --rev 6c076fb
git merge-tree --write-tree main story/FIX-034
python -m pytest -q tests/unit/test_price_view_fix034.py tests/unit/test_screen_cut_pr041.py tests/unit/test_missed_risers.py   # at 6c076fb
python -m pytest -q tests/unit/test_zz_review_fix034.py          # the reviewer cases, copied in and removed after
python -I analysis_data/fix034_review/mutants.py <worktree>; python -I .../mutant2.py <worktree>
python -I analysis_data/fix034_review/real_check.py | liq_check.py | onlydebt.py   # NSE's public files
python tools/architecture_map/model/check.py; python scripts/docs/check_kt_docs.py; python scripts/ci/check_broad_except.py
.stockai/bin/python scripts/ci/guarded_suite.py                    # the records commit, main checkout
```

- **Focused (`6c076fb`):** 78 passed (27.7 s).
- **Reviewer cases:** 11 passed (1.4 s).
- **Mutants:** 13 of 14 caught (N3).
- **Real-data checks:** as in the table above.
- **Map's guard:** match. **`check_kt_docs.py`:** `errors: []`. **Broad-except guard:** OK (138
  grandfathered).
- **Full suite on the records commit** (its exact content in the main checkout before the commit; the
  memory guard, `scripts/ci/guarded_suite.py`): **PASS**. Main step: 8,129 passed / 5 skipped /
  1 xfailed / 0 failed (6m19s, peak anon 1,350 MB). Browser step: 61 passed (12m50s, peak 1,910 MB).
  No processes were left behind, and anon read 902 MB afterwards (974 MB at the start).

## Acceptance checklist

- **Step 1's table is in the receipt, written before the code changed: met.** The table is
  there; for the order, see the last observation above.
- **The invariants pass: met.**
  - A 5-for-1 split reads as no split: story tests; RV1 to RV5.
  - Debt, partly paid and T0 rows change nothing: story tests; RV8.
  - A bonus of preference shares changes no price: story test.
  - An ex-date after the last session changes nothing: story tests.
  - A demerger is named and its fall never read unmarked: story tests; RV6.
  - A failed or unreadable list is named: story tests; RV11.
  - The stored files are unchanged: story test.
- **The full suite and the project guards pass: met.** The guards pass at `6c076fb`. The
  implementer's suite passed at `731a5d2`, and this review's suite passed on the records commit
  (8,129 and 61 passed, 0 failed).
- **KT section 8 and the testing guide describe the view: met.**
- **Production verification: pending.** It is `FIX-034-W1`, the implementation receipt's
  "Production watch" as written there, after the first Saturday run that follows the deploy.

## Production

**Not deployed.** The merge and the records sit on `main`, unpushed, with the 8 commits before
them. The push waits for a window, the next being Sun 29 Nov 00:10 IST. The pushing session
checks the deploy, `/health` and GitHub's CI (`FIX-035-W1`). The new STATE check `FIX-034-W1`
reads the first Saturday run after the deploy: Sat 5 Dec, if the deploy goes out with the 29 Nov
push.

## Decision

**ACCEPTED** for `6c076fb`; status `done`. Merged into `main` as `53f3b77`. Production
verification is `pending_deployment` (`FIX-034-W1`).

## Production read, 25 Dec 2026 (B-307; read-only, CLAUDE.md section 9)

`FIX-034-W1` **passed**, about 10:00 to 10:30 IST, autopilot 1225-0952-p15. The 5 Dec run: `corporate_actions` fresh with 4,867 rows, 41 price marks, no `corporate_actions:` check. MBAPL and KRISHANA rank 0.99 on momentum and 0.95/0.97 on the 52-week high. M&MFIN's close that day is its share's (275.2). 38 of the 41 `price_basis:` names are on NSE's action list; the other 3 are marked for having none. KMEW was not in that shortlist, so its ranks are not stored; it did reach the pledge check.
