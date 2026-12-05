# FIX-044 — fresh-session review

**Verdict: `accepted`.** Reviewed `story/FIX-044` = `100f444` on `1bc2ace`; merged to `main` as
`3b080d8`. No critical, high or medium finding. One low finding, a BACKLOG entry (B-210), and
four observations.

**Review context: fresh session.** Autopilot `1205-2010-p6`, code-server, Opus 5.5 at xhigh, from
20:10 IST on 5 Dec 2026. This session did not implement FIX-044 (`1205-1916-p4` and
`1205-1939-p5` did). It read the card, the implementation receipt and the whole current diff.

## Review input, verified

- `git diff 1bc2ace 100f444 | sha256sum` = `6fc29a97d1ac87f2c02335d377498dcf1a98448f55a0e9b3f7e78da501c25ed1`,
  the receipt's (13 files, +472 −22).
- `kt_manifest.py verify FIX-044-manifest.json --rev 100f444`: review-input SHA-256
  `5ed13cde…`, mismatches [].
- The merge `3b080d8` differs from `100f444` only in four planning records (HANDOFF, STATE, the
  implementation receipt and its manifest): the reviewed code is the merged code.

## Contract checked

The card's steps and acceptance: (1) a day older than the stored last update changes nothing in
`update_sticky_regime` and `record_unavailable_day` (no write, the stored state returned); the
same day and newer days behave as before. (2) A day after today (IST) is never stored; a stored
one does not freeze the label and the next real day replaces it. (3) An older day's review records
the day's own raw reading and multipliers, with the reason given. (4) An older day fires no
`regime_flip`. Out of scope: B-131 (calm labels), B-138 (a start reviews a session twice).

## Independent checks

1. **A model of the rule, written from the card, not the code**
   (`analysis_data/fix044/review_property.py`, git-ignored). 9,000 random sequences over
   28 Nov to 13 Dec with today pinned at 10 Dec: calm, severe and unavailable calls (with and
   without a severer floor), same-day repeats, days after today, and 15% starting from a last
   update stored after today. **117,347 calls (86,948 held) all return what the model says**;
   after every call the file's label, since, calm streak, last update and unavailable mark match
   the model, every held call leaves the file's bytes as they were, and `label_recorded_for`
   agrees for all 16 days (1,877,552 checks). Against the old code (`1bc2ace`) it fails in the
   first sequence (a day after today moved the state).
2. **A bounded race (7 threads, under the box's 100 cap):** six threads read older days (calm,
   crisis, dark with a crisis floor) 200 times each while one reviews the newer day. The end
   state is RISK_OFF since 8 Dec, two calm days, last updated 10 Dec: no older day wrote and the
   newer day landed once.
3. **Trace 1, input to persisted result to consumers** (`analysis_data/fix044/test_review_trace.py`,
   run in the reviewed worktree; the shock-path harness, no network or model). RISK_OFF since
   R−2 with one calm day recorded for N = R+1; the review of R reads NORMAL. The review
   completes; the state file is unchanged; `label_recorded_for(N)` is RISK_OFF; no `regime_flip`;
   R's feedback entry carries NORMAL with no unavailable reason. The advisor's signals for N
   (the stock's last entry is R's) read RISK_OFF from the market record, established, and with
   the signals set where ADD would fire the verdict is HOLD. Before FIX-044 the review of R moved
   the state to two calm days last updated R, so N had no recorded label. The review revised the
   remaining rows with the learned weights unmultiplied (NORMAL's), not RISK_OFF's: L1.
4. **Every caller's date** is at or before today (IST): the 16:30 job
   `trading_days_ago(now_ist().date(), 1)`; the start-up self-heal, days before the server's
   `date.today()` (UTC, never ahead of IST); `run_schedule.py` and `daily_review.py::main`, the
   day before `date.today()`; the hand backfill, capped at yesterday and walking dates outer,
   tickers inner (oldest first). Only the daily review writes the state; the advisor
   (`advisor.py:540`) and deployment (`deployment.py:146`, read by `autopilot.py:602, 866` and
   `active_share.py:343`) read `label_recorded_for` only.
5. **Production, read-only** (the owner's standing word, CLAUDE.md section 9;
   `analysis_data/fix044/prod_state_probe.py`, output beside it; Railway project carefree-renewal):
   `_regime_state.json` holds RISK_ON since 28 Oct, calm streak 0, last update 3 Dec (written
   4 Dec 16:30 IST), no unavailable mark. No last update after today, so the first review after
   the deploy runs the new rule as designed. Its dropped-record archive (LOG-2 C2) holds 3
   records, last updates 30 Nov, 1 Dec, 2 Dec: no backward step yet.
6. **The tests would fail for the defect:** re-run here in a detached worktree, 11 of the 14
   story tests fail on `1bc2ace`; the three that pass are the "as before" controls. Expected
   states are worked by hand from the rule, never asked of the code. Mocked boundaries:
   `RegimeDetector.detect`, `FeedbackAgent.run`, `regenerate_envelope`, the harness's prices and
   stores: no real API, model, email or push call.

## Findings

| ID | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | Low | `daily_review.py:719-724` (the multipliers), with the held branch at `:676-685` | On a held older day the review revises the stock's remaining forecast rows with **that day's raw regime multipliers**, not the market's current (stored) label, although the comment above the multipliers says the sticky label is used so the adjustment reflects the persisted state, not one noisy day. **Effect:** confidence only (the composite enters the blend at 0.3): at most 0.012 per revision (RISK_OFF against calm) or 0.024 (MACRO_CRISIS against calm) at extreme dimension scores with trace 1's weights, 0.004 and 0.007 with scores of 0.35 to 0.65. A live envelope is reached only for a held day in the stock's current cycle (a gap the self-heal reviews again, a hand run); the month's first session's second review revises last month's envelope. Before FIX-044 the review used the label as moved by that older day: in a spell mostly the current one, but it corrupted the state | [BACKLOG B-210](../BACKLOG.md) |
| O1 | — | the receipt's O1 | Confirmed: in a catch-up the first stock walks the days and records the sticky label; later stocks record each older day's raw reading | as decided in step 3 |
| O2 | — | `advisor.py:515-545` | The receipt says an older day's label reaches neither ADD nor the crisis exit. One exception: when a stock's last-appended entry is an older held day and the advisor's own day is dark (no recorded label), the advisor keeps that entry's label, now the raw reading (before FIX-044, the label as moved by that day); ADD is held and the crisis exit reads it. The fallback takes the entry appended last, not the latest by date (pre-existing) | in B-210 |
| O3 | — | `state.py` | Read, then write, with no lock (pre-existing). Reviews run one at a time (`RL_SCHEDULER_MAX_WORKERS` default 1) and the self-heal stock by stock; held calls never write (check 2) | recorded |
| O4 | — | `scheduler_api.py:329` | Only the owner's explicit `/scheduler/daily-review?review_date=<today>` can store today before the 16:30 run reviews yesterday. Yesterday is then older and gets no recorded label, so that evening's deployment opens nothing and ADD is held, with "no market regime recorded for <day>" (the safe direction). Before FIX-044 the 16:30 run moved the state back instead | recorded |

## Commands, environment and results

- Code-server, `.stockai` Python 3.13.5; detached worktrees at `100f444` and `1bc2ace` (scratch).
- Story tests on `1bc2ace`: **11 failed, 3 passed**.
- Focused, on `100f444`: the 67 test files naming the regime state, the daily review,
  `label_recorded_for`, `recorded_regime` or the self-heal (the map's tests among them):
  **2,643 passed, 1 xfailed** (67 s).
- The model check and the race: as above. Trace 1: 1 passed.
- On the merge `3b080d8`: `generate.py` changes only the map's commit stamp (not committed);
  `check.py`: the map matches the code. Guards: broad-except OK (129 grandfathered), deletions
  OK (44), watches OK, the handoff size OK, docs check no errors.
- **Full suite:** not run again. The implementer's guarded run passed on `100f444`; the merge's
  code is the same; the runner runs it on the exact commit before its push.
- **Not exercised:** a live start in production (the next month's first start is the natural
  case: `FIX-044-W1`).

## Acceptance checklist

- [x] After older-day calls (calm, severe, unavailable) the state file is byte-for-byte unchanged
  and the newer day's label is still recorded (story tests 1 to 4; model check).
- [x] The same day stays idempotent; a newer day moves the state as before (the existing
  `test_sticky_regime.py` passes; story tests 5 to 7; model check).
- [x] A future day is not stored, and a stored one is replaced by the next real day (story tests
  8 and 9; model check).
- [x] Through `run_daily_review`, an older date leaves the market state unchanged and fires no
  `regime_flip`, while the same reading on a newer day still fires it (story tests 12 to 14; trace 1).
- [x] Step 3's choice recorded with its reason (receipt; RL_DESIGN 27.1; the code comment).
- [x] Living docs and the human test case (04-J) describe the reviewed behaviour.
- [x] Fresh-session review: this receipt.

## Decision and follow-up

**Accepted** for `100f444`, merged as `3b080d8`. FIX-044 is `done`; production verification
`pending_deployment` (the runner's next push of `main` in a job-free window, the full suite
first; next 00:10 IST Sun 6 Dec).

**Watch `FIX-044-W1`** (read-only, from Tue 5 Jan 2027, after January's first start): the
regime state and its dropped-record archive from the deploy on. Pass: no backward step in the
archive's last updates after the deploy, and the state's last update is the newest reviewed
session, never a day after the read. Information, not pass or fail: how many "older than the
market regime's last update" lines the starts logged, where the logs reach.
