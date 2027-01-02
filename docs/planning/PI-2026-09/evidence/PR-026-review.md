# PR-026: fresh review, half done and not finished (2 Jan 2027, autopilot 0102-1404-p17 and 0102-1407-p18)

**No verdict.** Two fresh sessions (neither built the story): the first was cut off by the usage limit, the second handed over at its context budget. The next
reviewer reads the whole diff, runs the checks that are left, and uses these notes only as leads.

Reviewed: `story/PR-026` at `022b34cf`, base `da3ebc2d`. The diff digest is the receipt's (`fffe21be73877b30`). Main's code had not moved since that commit.

## Run by the second session

| Check | Result |
|---|---|
| The full suite in the clean copy, on `022b34cf` (`suite result`) | passed: 13,683 passed, 5 skipped, 1 xfailed; browser step 59 passed |
| The story's two test files, in a worktree of their own, through the guard | 59 passed in 47 s |
| The stored answer, `analysis_data/pr-026/question-2027-01-02.json`, against the receipt's figures | the same |
| The price files, all 1,800, and NSE's action list (scripts kept in the git-ignored `analysis_data/pr-026/review/`) | below |

Read whole by the second session: both scripts, both test files, `price_view`, `universe`, `screen`, `signals`, `deployment`, `sizing`, `_deploy_idle_cash`, `_deploy_check`, `decide`,
`entry_levels`, `invalidation_from`, most of `parking`. No difference from live found beyond those the receipt names, and no path by which a decision reads a later session.

## Finding, confirmed in the data; its effect on the answer is not measured

**Splits, bonuses and demergers of a company renamed since are not seen.** NSE's action list names a company by its symbol of today, also for old years; the price files have the symbol
of their day. `History.actions` filters by date and `price_view._read_list` matches by symbol, so the two never meet. Matched by the issuer code of the ISIN
(`listings.json` and today's listing), at least 20 splits and bonuses and 28 other changes are lost so. It is a lower bound: 380 more listed changes have no ISIN to match.

- **Read as real falls**, in the days replayed and in series EQ: COSMOFILMS 16 Jun 2022 -34% (bonus 1:2), MINDAIND 7 Jul 2022 -49% (bonus 1:1), TATAMOTORS 14 Oct 2025 -40% and
  MOTHERSUMI 14 Jan 2022 -21% (demergers), INFIBEAM 26 Jun 2025 -18%, IBULHSGFIN 1 Feb 2024 -13%, JUBILANT 4 Feb 2021 -12%, TIPSINDLTD 19 May 2022 -10%. A book that held one
  sold it on a stop that never was, a pick's return carries the fall, and its momentum rank sinks for up to a year.
- **Falls of half or more** (INFIBEAM 2021 and 2022, TIPSINDLTD 2023, HEG 2024, AMIORG 2025) end the history instead: the holding keeps its value, the pick is left out.
- **Can it turn the answer?** By arithmetic, not by a run: a day lies in the 30 sessions of at most 7 screens, and a pick is one of 45. If all eight falls hit A alone, B's mean lead is
  overstated by 0.11 points; if they hit B alone it is understated by 0.11, so +0.32 would be at most +0.43, under the +0.5 needed. Changed ranks are not in that sum. Which version held
  them is not known: the output keeps no picks.
- **A way to fix it:** give each action the symbol its company traded under on the ex-date, by the issuer code, where the history is opened. Live is not touched, as far as read: its
  price files start again at a rename too.

## The first session's three leads

1. **A real fall of half or more costs the book nothing: true in the code, no case in the days replayed.** Of 273 falls of half or more in EQ stocks above the price floor that traded 5 crore or more the
   day before, 259 have a split, bonus or demerger on the list that day. Of the other 14, six are renamed companies (above), six look like funds by name, MAJESCO fell 99% on
   23 Dec 2020 (before the first screen), and YESBANK's -56% of 6 Mar 2020 is the one real crash, also before it. Each book held one such break. `LIMITS` could say it.
2. **`industries.csv` is today's list:** stands; `LIMITS` does not say so. Not looked at further.
3. **A holiday file holding a NaN would be missed: no case.** The 1,800 files hold no NaN close or volume, and no file left in repeats even half of the day before. Six sessions are on a weekend
   (1 Feb and 14 Nov 2020, 12 Nov 2023, 20 Jan, 2 Mar and 18 May 2024); none is a copy.

## Not done

- **The lead worked out again by other code**, with and without the renamed companies' actions: this settles what the finding is worth. A short way: matrices of sessions by stocks, converted once with
  every ratio (the signals and returns are ratios, so a later split changes none), the live `action_record` for the ratios, then ranks, blend, floors, the best 45 and the returns; set beside +0.318,
  t 1.47 and +0.017.
- The live comparison run again; one trade traced by hand from the day files to the book; the guards; the living documents against the code; `shelf.resale_wait`.
- The verdict, and whether the finding is a change to this story or a follow-up.

The data is in `/tmp/claude-1000/s/702831449996/scratchpad/` (`prod`, `older`), read only; a restart of the box clears it.
