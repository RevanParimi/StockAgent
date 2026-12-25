# FIX-065 — fresh-session review

**Verdict: accepted.** Reviewed by autopilot `1214-1145-p1` (Opus 5.5 at xhigh, Mon 14 Dec 2026,
from 11:45 IST), a **fresh session** that built none of it (phase 1 `1212-1836-p2`, phase 2
`1212-1921-p3`). Lane: decision path (which close a paper review grades on; through
`_fetch_session_close` also the 16:30 review, the portfolio run's prices and a re-forecast's anchor).

## Input verified

- `story/FIX-065` held one commit, `dd3fd7a2`, on `e456a1ad`. `main` had moved 7 commits (records
  only) and both sides had added BACKLOG rows (B-274 on the branch; B-275, B-276 on `main`), so the
  branch did not merge. **Rebased onto `main` `8be65949`** as `dbe1bee5`, B-274 placed before B-275.
  Check: `diff <(git diff e456a1ad dd3fd7a2 -- . ':!docs/planning/PI-2026-09/BACKLOG.md' | grep -v '^index ')
  <(git diff 8be65949 dbe1bee5 -- . ':!…BACKLOG.md' | grep -v '^index ')` is empty: the code and its
  documents are the implementer's, byte for byte.
- Reviewed diff: `git diff 8be65949 dbe1bee5 | sha256sum` → `502a9a65`; manifest
  (`git diff --name-only 8be65949 dbe1bee5 | sha256sum`) → `1a4e8db4`; 12 files, +525 −22.
- The review's own commit `3ffc9d13` (prose only, L1 below) on top. Merged to `main` as `4f57c25e`
  (`git diff 3ffc9d13 4f57c25e` is empty).

## Contract checked

A paper or live review of session D grades only on a close dated D (the data gate). FIX-065 adds:
when the close found is not dated D, or there is none, NSE's official close of D stands in — NSE's
own row of D when the cross-check already holds it (no new ask), else D's bhavcopy file — labelled
`nse`. With neither, the older close stays and the gate stops the review. The weekly job's row says
reviewed of due and alerts the owner on a large shortfall.

Read in full: the four code files' diff, `_fetch_session_close` around it, `close_verifier`
(`_fetch_nse_session`, `_compare`, `cross_check_close`), `bhavcopy.fetch_day`'s writer (the date is
written as an ISO string, symbols stripped and upper-cased: what the new lookup compares),
`EodStore.load_day`, `nse_symbol`, `pricing.close_on`/`session_close` and their callers
(`core/portfolio/autopilot.py:152, 374, 557`), `paper_lane.run_paper_reviews`, the `no_envelope` /
`no_forecast_row` returns of `run_daily_review` (`daily_review.py:772-785`), `ops_alerts`'s two
alert functions, `job_runs.outcome` and the witness's `_shortfall`.

## Adversarial examples (traced, then run)

1. **Sat 13:00, NSE unreadable, Yahoo a session behind** (the card's case): Yahoo Thu 1,000.00,
   cross-check `yfinance`, bar Thu ≠ Fri → no NSE re-ask (source not `agree`/`nse`) → Friday's file,
   EQ row with volume → `SessionClose(1004.00, Fri, "nse")`, fresh → graded. Consumers: the feedback
   entry's `close_source` reads `nse`; `exit_shadow.RAW_CLOSE_SOURCES` treats it as a raw close, which
   the bhavcopy close is.
2. **Weekday 16:30, money path** (reviewer's test 1): Yahoo's last bar Wed 500.00, NSE answers Thu
   503.00 (0.6 %, "agree"). Before: dated Wednesday, so the review was gated and, with the data gate
   enforcing, the portfolio run held its trades. After: `pricing.session_close` gives 503.00 dated
   Thursday, `nse`, from the cross-check's cached row (one ask in all). The trade goes ahead at the
   session's official close, which is the price the order is for. Intended; the receipt lists it.
3. **NSE without Thursday's row, no file** (reviewer's test 2): stays 500.00 dated Wednesday, not
   fresh: the money path still sees a stale close.
4. **No close anywhere** (reviewer's test 4): only an earlier session's file → `(None, None, "none")`
   and `session_close` raises `PriceUnavailableError` as before; never another day's close.
5. **Another instrument's row** (reviewer's test 5): `ZZTESTX` in the file never prices `ZZTEST`.
   The story's tests cover SA-008's alias (`TVSMOTORS` takes `TVSMOTOR`'s row, never its own name).
6. **The weekly row**: 12 Dec as it ran gives 14 of 42 due, `partial`, alert; the recovery re-run
   (14 skipped) gives 24 of 24, `ok`.

Inference, not run: intraday, NSE's history API is not known to list the open session, and Yahoo
then holds the day's partial bar (dated the day), so the fallback does not fire; the older `nse`
path already trusted NSE's dated row.

## Tests

- The story's 24 tests derive their figures by hand (1,000.00 / 1,004.00 in the module docstring),
  fake only the boundaries (`yfinance.download`, the `nse` package, `get_price_history`), touch no
  network, SMTP or push, and the alert fakes take the real functions' signatures. The end-to-end
  pair runs the real `run_daily_review` in `enforce`.
- `autopilot.sh proof main..HEAD` on `dbe1bee5`: `proven  FIX-065: fails without the fix (1 failed
  in 1.15s), passes with it (24 passed in 6.09s)`.
- The reviewer's 5 adversarial tests (`analysis_data/fix065/test_fix065_review_adversarial.py`,
  git-ignored, written independently of the story's tests): **5 passed** (4.41 s).
- Full suite through `scripts/ci/guarded_suite.py` on `3ffc9d13`: **10,210 passed, 5 skipped, 1 xfailed** (main step, 574 s, peak anon 1,056 MB) and the browser step **62 passed** (1,067 s, peak 1,514 MB); exit 0. A first run on `dbe1bee5` was stopped at 24 % to add L1's prose first, so one suite covers the final revision.
- Guards: `check_lock`, `check_broad_except` (128 grandfathered), `check_watches`, `check_deletions`,
  `check_handoff_size`, `check_kt_docs` (errors []), the map's `check.py`: all exit 0. Atlas logic
  65 of 65; `tests/unit/architecture_map/test_guard.py` 123 passed.

## Findings

| # | Severity | Where | What | Disposition |
|---|---|---|---|---|
| L1 | low (docs) | `docs/TECHNICAL_DESIGN.md` section 5, "Review input checks"; `docs/TEAM_TESTING_GUIDE.md` | The KT said a close older than the session fails the check, with no word of the official close standing in; the weekly job's new count and alert were not in section 8; no human case | **Fixed in `3ffc9d13`**: the check's bullet, an example (₹1,000.00 / ₹1,004.00), the known limit's "until the session's bhavcopy is on disk", section 8's row; case 06-Y. Atlas rebuilt, map regenerated |
| L2 | low | `paper_lane.py:104-113` with `daily_review.py:772` | An idea added on the review day whose envelope failed (B-274) returns `no_envelope`, so it counts as due and missed, not as not due: on 12 Dec, 4 of the 28 "missed". With the rule (3 or more and over a tenth) it alone alerts only on a shelf under 40 due | Routed to **B-274** (appended): the same trigger promotes both |

No critical, high or medium finding.

## Acceptance

1. Yahoo older than the session and NSE unreadable: reviewed on a close dated the session — **met**
   (bhavcopy; story tests 1, 7; reviewer's 3).
2. No close anywhere stays gated, never another day's close — **met** (story tests 3, 4; reviewer's 2, 4, 5).
3. Bhavcopy chosen over a second pass, with the reason (official, on disk by 19:00 and synced again
   Saturday, local, held all 28 on 12 Dec); the effect on the daily review and the books listed —
   **met** (`get_verified_close` unchanged: B-274).
4. The row says reviewed of due; a large shortfall alerts — **met** (story test 8, 7 cases).

## Production

Not deployed. Watch **FIX-065-W1** (STATE and `config/milestones.yaml`): the first Saturday run after
the deploy. The Railway CLI on the code-server is logged out (14 Dec); the read can use the Railway
connector's logs and the job-runs view, or wait for the owner's login.

## Production read, 25 Dec 2026 (B-307; read-only, CLAUDE.md section 9)

`FIX-065-W1`, about 10:58 IST, autopilot 1225-1030-p16, production's `job_runs` and `app_logs`. Pass. The `discovery_weekly` run of 19 Dec 12:30 IST (commit `d950456`): `expected.paper_reviewed` 42, `produced.paper_reviewed` 42; no `data gate` or `paper_lane` warning that day. The run itself ended `partial`: NSE's corporate-action list and insider list did not parse, as on 12 Dec (B-310); not part of this watch.
