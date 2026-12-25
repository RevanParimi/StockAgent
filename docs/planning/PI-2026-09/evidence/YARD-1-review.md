# YARD-1 fresh-session review — each idea and holding against companies its size

**Verdict: accepted** at `8abdd4e`, merged to `main` as `de77014`. No critical, high or medium
finding. Two low, latent findings on the size leg's closes (F1: a session the calendar counts
but NSE never traded leaves a row waiting for good; F2, inference: a provisional close read in
the day would stay cached), routed together to BACKLOG **B-150**. Neither gives a wrong figure
today; both fail safe for FLOOR-2 (a pick without a figure blocks a step up). One nit fixed in
the records commit (N1). Production check `YARD-1-W1` added.

Card [YARD-1](../stories/YARD-1.md); implementation receipt
[YARD-1-implementation.md](YARD-1-implementation.md). Lane: decision path (the card's: how ideas
and the book are graded). Profit-path step: measure. Nothing buys, sells or sizes on it.

## Context

- **A fresh session** (not the implementing one): autopilot `1202-0333-p4`, code-server, Opus 5.5
  at xhigh, Wed 2 Dec 2026 from about 03:33 IST. It read the card, the receipt, REVIEW.md, the
  diff, and the code the change reads and feeds: the idea-lane grader and the advice and shelf
  lanes (their NIFTY 50 legs), `benchmark._session_for` and `_pick`, the NSE client and the `nse`
  library's two endpoints, FLOOR-2's `measure`, the weekly scorecard's builder, the audit API and
  account deletion. It did not see the implementing chat.
- **Revision:** `story/YARD-1` = `8abdd4e` on base `d469959`. `git diff d469959 8abdd4e |
  sha256sum` = `9f00476d…a2b68228`, as recorded. `kt_manifest.py verify … YARD-1-manifest.json
  --rev 8abdd4e`: 23 files, mismatches [], `review_input_sha256` `900c8a4f…`, as recorded.
- **The merge** `de77014` differs from `8abdd4e` only under `docs/planning/` (the implementing
  phase's records commit `1184223`): `git diff --stat 8abdd4e de77014 -- . ':(exclude)docs/planning'`
  is empty.
- Box check "nothing new" at the start; the daily health line for 1 Dec was already written. The
  runner pushed `1184223` (38 commits) at 03:33 IST; see "Production" below.

## The contract checked

The receipt's construction, item by item against the code:

- **Which rows** (`LANES`, `grade_size`): dive, screen, bare, shelf and advice; alert, switch and
  IPO left out. Companies only by `universe.instrument_kind` against NSE's listing, as FLOOR-2's
  `picks`, so every pick FLOOR-2 counts is a row YARD-1 sizes. Refs are lane-prefixed
  (`dive:`, `screen:`, `shelf:`, …; the advice ref has none and the alert's is `alert:` + it), so
  keys do not collide across the sized lanes; the join also checks the lane. Matches.
- **The bucket** (`members`, `bucket_of`): NIFTY 100, else MIDCAP 150, else SMALLCAP 250, else
  micro (MICROCAP 250), ATTR-1's D3. NSE's `listEquityStocksByIndex` answers nothing for the
  MICROCAP 250 (ATTR-1's download: an empty list), which is why only three lists are read. Lists
  read weekly; a short list (under 90%) never stored; ATTR-1's real lists hold 100, 150 and 251.
  Matches.
- **The two sessions** (`size_sessions`): idea lanes from `trading_days_ago(entry_on, 1)` to
  `graded_on`, exactly what `idea_lanes.grade_calls` asks `bench.close_on` for; shelf and advice
  from the call's day walked back to the last session on or before it, as `BenchmarkSeries.close_on`
  walks. Checked independently over the real 2026 calendar (A1). Matches.
- **The closes** (`closes`, `_closes_from`): NSE's `indicesHistory`, each session's own close or
  the row waits; a close outside the span asked is not cached; after a failed call nothing more
  is asked that night. Real NSE rows parse (A2). Matches.
- **The figure** (`size_grade`): `round((exit / entry − 1) × 100, 4)`, then `rules.excess`, as the
  NIFTY 50 leg rounds. Re-derived by hand (A2). Matches.
- **Once, beside the grade** (`SizeGradeStore`, `load_all`, `load_raw`, `append`): one line per
  key, the first good line wins; the outcome line never carries the size fields; `existing_keys`
  reads the lines alone. No code rewrites `advice_outcomes.jsonl` from `load_all` (searched).
  Matches.
- **A failure never touches the grades:** `grade_due` runs the pass after every lane inside its
  own `try`; an unreadable size file joins nothing. Matches.
- **Shown, not acted on:** the only readers of `size_excess_pct` are `active_share.size_excess`
  (shadow), `size_yard.group_stats` (report and scorecard). The scorecard builds from
  `AuditOutcomeStore.load_all()` (joined). Matches.
- **Who can read it:** the file sits in `data/portfolio/<user>/`; `/audit/summary` builds the
  report for the caller's own user; account deletion removes the whole folder
  (`atlas_store.delete_user_completely`). No new exposure.
- **Issue time:** both sessions are on or before `graded_on`, which is on or before the run's day;
  the nightly run is 23:45 IST, after NSE's end-of-day figures (ATTR-1 read 1 Dec's close at
  19:41 IST). The lists are today's for past rows: ATTR-1's stated choice (D3), recorded on each
  row as `members_as_of`; a product decision, not a finding.

## Independent adversarial examples [local reproduction]

- **A1, the sessions over the real calendar.** The unit tests remove holidays. With the real 2026
  NSE list (17 holidays), for every issue day from 1 Jan to 26 Nov 2026 and horizons 10, 30 and
  60: the size leg's sessions equal a reference written by hand from the calendar (entry = the
  next session; start = the session before it; end = the h-th session after the issue day; for
  advice, the last session on or before the issue day). 990 idea rows and 990 advice rows,
  **0 mismatches**.
- **A2, NSE's real answer, end to end.** ATTR-1's public NSE download (raw `indicesHistory`
  rows, upper-case months) fed to `grade_size` through a fake endpoint that cuts the rows to the
  span asked: an advice row on Saturday 13 Jun 2026 for a NIFTY 100 company (+3%) reads the
  NIFTY 100 from Fri 12 Jun (24,602.25) to Thu 25 Jun (25,114.10): +2.0805%, so **+0.9195**
  points; a dive issued Fri 26 Jun (a holiday) entering Mon 29 Jun for a company in no list
  (−2%) reads the MICROCAP 250 from Thu 25 Jun (24,955.40) to Fri 10 Jul (25,503.05): +2.1945%,
  so **−4.1945**. Both by hand from the raw closes; one call per index.
- **A3, two gradings at once** (2 processes, 45 rows, a slow fake feed so both read before
  either wrote): 90 lines for 45 keys, every duplicate the same figure, each row joined once,
  the closes cache whole. The receipt's stated limit, harmless.
- **A4, the tests catch the defects.** Six one-line bugs planted by the reviewer, each caught by
  `test_size_yard_yard1.py`: the entry session moved to the entry day; an earlier day's close
  taken for a missing one; the MIDCAP list read before the NIFTY 100; the advice leg from the next
  session; funds sized; the sign of the excess. The tests' expected figures are worked by hand
  and the session test records the dates the real NIFTY 50 reader was asked for: independent of
  the module.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| F1 | Low, latent | `core/audit/size_yard.py` `closes`, `size_grade` | A session the NSE calendar counts but NSE never traded (an unscheduled closure, or a holiday missing from the calendar, as B-103 warns for 2027) has no close, so every row needing it waits for good: never sized, one NSE call for it each night, and in FLOOR-2 any window holding such a pick cannot step up. The NIFTY 50 leg in the same case stands on the close before (`benchmark._pick`). No wrong figure; a growing `pending` count and a blocked up-step (the safe side). Example: if the 2027 list lacks a holiday, a BUY dive entering the day after it has a NIFTY 50 grade and no size grade, ever. | BACKLOG **B-150** (a) |
| F2 | Low, latent, inference | `core/audit/size_yard.py` `closes` | The closes cache never reads a stored session again ("past closes never change"). The owner-only `/audit/backfill` route runs the same pass at any hour; if it ran in the trading day and NSE's history endpoint served a provisional row for that day (not observed: ATTR-1 got 1 Dec's close at 19:41 IST, and the nightly run is 23:45), that value would stay cached and every later size row ending that session would use it. The stock and NIFTY 50 legs of such a daytime run are already intraday (pre-existing). | BACKLOG **B-150** (b); `YARD-1-W1` re-derives three rows' closes against NSE's published ones |
| N1 | Nit | `config.yaml` (the `audit.size_yard_*` comment), `src/backend/shared/schemas/audit.py` (the size fields' comment) | Both said the dive, screen, bare and shelf lanes only; the advice lane (holdings) is sized too. | Fixed in the records commit (comments only; map and docs checks pass) |

Observed and not findings: a stock renamed since its call is unknown to today's listing, so it
gets no size figure, and FLOOR-2 leaves it out by the same test, so the two never disagree on a
pick; duplicate outcome lines of one key each show the first line's size figure, and every
reader of the figure takes the first line of a key.

## Commands and results

- `pytest tests/unit/test_size_yard_yard1.py` in a detached worktree at `8abdd4e`: **23 passed**.
- Guards at `8abdd4e`: `check_broad_except` OK (132 grandfathered), `check_deletions` OK (44),
  `check_watches` OK, `check_kt_docs` errors `[]`, the architecture map's `check.py` matches.
- On `main` after the merge and N1, through `guarded_suite.py -- …`: the story's tests,
  `tests/unit/audit/`, FLOOR-2, PR-017 and its review, FLOOR-1, B-12, PR-013 and PR-002:
  **692 passed** (peak anon 1,083 MB). Map and docs checks again clean.
- A1 to A4: scratch scripts in the session's scratchpad; no network, no production data
  (ATTR-1's public NSE download only).
- The implementing phase's full suite on `8abdd4e`: PASS (main 9,103, browser 62). The merge
  changes no code; the runner's full suite runs again on the pushed commit.

**Not exercised:** NSE reached from Railway (the endpoint answered the code-server for ATTR-1;
production unverified, `YARD-1-W1` reads it); the first night's volume on production data
(about 30 NSE calls, thousands of rows).

## Acceptance

| Card acceptance | Verdict |
|---|---|
| ATTR-1's construction, each idea and holding against its size bucket's index, companies only | Met (contract, A1, A2) |
| The auditor's grades and the weekly scorecard show both yardsticks | Met (`test_grade_due_sizes_after_the_lanes`, `test_the_weekly_scorecard_and_the_report_show_the_line`) |
| No buy, sell or size reads it | Met (code search: shadow, report and scorecard only) |
| Tests on made-up markets; FLOOR-2 can read the size-matched figure | Met (`test_floor2_reads_the_size_matched_figure_on_every_pick`) |

## Production

- **Deploy:** not in production yet. The runner pushed `1184223` at 03:33 IST on 2 Dec (Railway
  `65bc90f2` SUCCESS, `/health` 200 at 03:43); YARD-1's merge goes out with its next push in a
  job-free window, the full suite first. The first 23:45 run after that sizes every row already
  graded (about 30 NSE calls).
- **`YARD-1-W1`** (read-only, the owner's standing word): from the fifth nightly grading and the
  first Sunday scorecard after that deploy (Mon 7 Dec if deployed on 2 Dec), the implementation
  receipt's proposed check: the size summary in the nightly log each night; at least 95% of the
  company rows of the five lanes graded two nights before carry a size row, none a fund; no key
  with two lines; three random size rows' closes equal NSE's published closes and their figures
  re-derive; the weekly scorecard carries "Against their size". Report beside it, for B-150, any
  size row pending more than five sessions. A fail with every row pending means NSE is
  unreachable from production: a FIX card.
- **B-149** is due before the first FLOOR-2 read after YARD-1's deploy (1 Jan 2027 if deployed in
  December).

## Decision

**Accepted** for `8abdd4e` (merged as `de77014`). YARD-1 → `done`; production verification
`pending_deployment`. F1 and F2 → BACKLOG B-150; N1 fixed. Next ready story: SHADOW-1.

## Production read, 25 Dec 2026 (B-307; read-only, CLAUDE.md section 9)

`YARD-1-W1` **passed**, about 10:00 to 10:30 IST, autopilot 1225-0952-p15. 'size-matched:' logged every night 2 to 24 Dec. Every company row of the five lanes graded 7 to 22 Dec has its size row (the only ones without are funds); no key twice. Three random rows: both index closes equal NSE's published `ind_close_all` files and the figure re-derives. The weekly scorecards of 6, 13 and 20 Dec carry 'Against their size'.
