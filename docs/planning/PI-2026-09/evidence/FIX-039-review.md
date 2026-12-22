# FIX-039 fresh-session review: the bulk and block deal cache holds the whole four weeks, or says it does not

**Verdict: accepted** at `e653979`, merged to `main` as `45852b9`. No critical, high or medium
finding. Two nits (N1, N2), recorded here with no change. Four observations (O1 to O4); O2, a
pre-existing one, is BACKLOG **B-204**. Production check `FIX-039-W1` added.

Card [FIX-039](../stories/FIX-039.md); implementation receipt
[FIX-039-implementation.md](FIX-039-implementation.md). Lane: **decision path** (the card's: which
companies the weekly screen puts forward to be researched and bought). Profit-path step: **invest**.

## Context

- **A fresh session** (not the implementing one): autopilot `1203-1336-p5`, code-server, Opus 5.5
  at xhigh, Thu 3 Dec 2026 from about 13:36 IST. It read the card, the receipt, REVIEW.md, the
  diff, and the code the change feeds: `bulk_block.py` whole; `screen.run_screen` (the composite,
  the shortlist and the checks); `signals.sig_bulk_block`; `price_view.deals_in_basis`;
  `ipo_tracker.build_ipo_candidates` and where its candidates go (`core/discovery/__init__.py`,
  `deep_dive.py`); the weekly job's `dark_checks` filter; the watchdog's screen check
  (`checks.py`, `GUARD_SOURCES` only); the `nse` package's `_req` (3.2.1: HTTP errors raise,
  15 s timeout). It did not see the implementing chat.
- **Revision:** `story/FIX-039` = `e653979` on base `91d7e1b`. `git diff 91d7e1b e653979 |
  sha256sum` = `88b9b97f…f8d000897e`, as recorded. `kt_manifest.py verify …
  FIX-039-manifest.json --rev e653979`: mismatches [], `review_input_sha256` `9fab7ade…1df84dc4`,
  as recorded.
- **The merge** `45852b9` differs from `e653979` only under `docs/planning/` (the implementing
  phase's records commit `a9d88cb`): `git diff --stat e653979 45852b9 -- . ':!docs/planning'` is
  empty. BACKLOG.md merged without a conflict; B-203 is there once.
- Box check "nothing new" at the start; the daily health line for 2 Dec was already written.
  `origin/main` = `125b673`, CI green (run 47000559473), as HANDOFF records.

## The contract checked

- **The fetch** (`_fetch_kind`): one ask for the window, then, when the answer has rows with
  readable dates, one ask from the window's start to the first day present and one from the last
  day present to the window's end. The proof holds for a limit that keeps either end of a
  date-ordered list: when the answer holds more than one day, the rows it holds on its last day
  are fewer than the limit, so a cut at that end shows on the edge ask as more rows on that day or
  rows after it (and the same at the first day for a limit that keeps the newest). A one-day
  answer is never called whole when the window is longer. Rows with an unreadable date leave the
  kind covering no day. An empty answer is whole (see O1).
- **What is kept:** a whole kind keeps the window's deals; a kind cut oldest first keeps the days
  before the last one present, cut newest first the days after the first one present; anything
  else keeps nothing. The record per kind (`rows`, `kept`, `requests`, `whole`, `covered_from`,
  `covered_to`, `why`, `unparsed`) says which. A failed fetch keeps the last cache with its own
  `fetched_at` and adds `refresh_failed_at` and `refresh_error`.
- **What reads it:** `usable_bulk_block` gives the screen and the IPO tracker nothing (dark) for no
  cache or a cache without a coverage record (every cache written before FIX-039, production's
  included); a kind not whole is named in `degraded_checks` and the signal is dark when a kind
  covers under three quarters of the window's calendar days; unreadable rows and a failed
  refresh are named. The checks reach the weekly job's `dark_checks` (`bulk_block` is not a guard
  source, so the filter keeps them) and nothing else alerts on them.
- **What the screen ranks on is unchanged** for a whole cache: the same deals in today's shares
  (`deals_in_basis`), the same `sig_bulk_block`, the same weights.
- **The IPO tracker:** with the cache dark, `bulk_accum` is left out and flagged `bulk_dark`
  instead of 0 for every listing. Its candidates are ordered only among themselves (the top
  `DISCOVERY_IPO_MAX_DEEP_DIVES`); their composite is stored with the dive, read by no buy rule
  (the shelf's "composite's band" is the analysis's score, not this one).

## Adversarial examples

**Measured, NSE's public report, 3 Dec about 13:55 IST** (one run of the reviewed fetch from a
detached worktree at `e653979` into a scratch file, 6 requests; counts, order and bytes only;
nothing stored in the repository): bulk **2,134 rows on 19 days**, block **366 on 15 days**, for
5 Nov to 3 Dec, both kinds whole in 3 asks each; every answer in date order, oldest first; the
only bytes above 127 are the BOM; 121 net buyers. The same counts as the implementer's.

**Local reproduction, the reviewer's own scratch file** (9 cases, its own fake written from that
read, not the story's; run in the worktree at `e653979`; not committed):

| # | Case | Result |
|---|---|---|
| R1 | A limit of 300 over rows sorted by symbol, not date (the proof's premise broken), 20 seeds | never whole; every seed covers no day (the edge asks differ at both ends) |
| R2 | 5 of the last day's 30 rows in the first answer, the rest published before the edge asks | not whole, covered to the day before; read (over 3/4), named `answer cut at …` |
| R3 | The edge asks meet a smaller limit (400, then 30) | not whole; what is kept matches the book on every covered day |
| R4 | The body cut at 20,000 bytes inside a row (its quantity truncated, yet it parses) | not whole; the truncated row's day is not kept |
| R5 | A footer line with no date in the CSV | the kind covers no day; dark, named `rows without a readable date` |
| R6 | Header-only answers for both kinds | whole and empty, read with no check (O1) |
| R7 | One byte not UTF-8 (`SOCI\xc9T\xc9`) in a client name | the fetch fails; the last cache kept with its own `fetched_at`; read, named `refresh failed` |
| R8 | A whole cache five weeks old, refresh failing | read, named `refresh failed, deals of … kept` (O2) |
| R9 | An oldest-first cut five sessions before the end | covered 22 of 29 days: read, named (O3) |

**The card's example, traced on both revisions** (the story's screen test, the reviewer's run):
on `91d7e1b` the company that bought 500,000 shares on the window's last session ranks **0.5**,
the same as a company with no deals (the JSON answer's 70 oldest rows hold none of that day);
on `e653979` it ranks above it, through the real `run_screen`.

## Findings

No critical, high or medium finding.

| # | Severity | Where | What | Disposition |
|---|---|---|---|---|
| N1 | nit | `bulk_block.py:232-235` | A failed refresh keeps the last cache's `complete: true` beside the new `degraded: true`. Nothing reads `complete` (tests only), and `whole` per kind with `refresh_error` says it exactly | recorded, no change |
| N2 | nit | the implementation receipt, "Documents" | It does not say that no human test case changes (REVIEW.md asks for the reason when there is none). The reason is below | recorded here |
| O1 | observation | `bulk_block.py:139-140` | A header-only answer is whole and empty, read with no check. Over four weeks it is implausible (bulk deals came on every session, 3 to 194 a session). It changes no order: a rank the same for every company adds a constant to the composite, an increasing function of the composite without it, so the shortlist and the 60 are the same as with the signal dark; only the record says live | `FIX-039-W1`'s rule (more than one distinct rank when live) reads it |
| O2 | observation, pre-existing | `usable_bulk_block` | A whole cache's age is not limited: a refresh failing week after week keeps the last four weeks read as the trailing four, named each week (R8). Before FIX-039 the same, with a new `fetched_at` that hid it | **BACKLOG B-204** |
| O3 | observation, product | `MIN_COVERED_SHARE` | A cut kind covering three quarters is read: an oldest-first cut can leave the newest five sessions out (R9), so a buyer of that week ranks below the other weeks' buyers, as on the day the cut began. Only if NSE ever cuts the CSV (not seen: 2,134 rows whole); named in the screen | B-203's trigger (`answer cut at`) covers it |
| O4 | observation | the fetch | 6 requests a run against 2; measured 3.9 s (the implementer's run). The `nse` package throttles and times out at 15 s an ask | none |

## Documentation

`TECHNICAL_DESIGN.md` section 1 (gap (2)), section 8 (the screen's deal signal, the IPO tracker's
`bulk_dark`), `modules/M2-data.md`, `modules/M6-discovery.md`, the Atlas's M2 answer and BACKLOG
B-203 describe the reviewed behaviour. **No human test case:** the behaviour needs NSE to cut an
answer, which a person cannot cause from the app; `FIX-039-W1` reads it in production. The PDF is
not rebuilt (AGENTS.md).

## Commands and results

```
# a detached worktree at e653979
pytest -q tests/unit/test_bulk_block_fix039.py tests/unit/test_discovery_fetchers.py      -> 22 passed
pytest -q <12 files: test_bulk_block_fix039, test_discovery_fetchers, _screen, _signals,
          _cycle_ipo, test_ipo_tracker, test_price_view_fix034, test_scheduler_discovery_job,
          test_screen_cut_pr041, test_idea_supply_pr037, test_discovery_universe_guards,
          test_insider_fetch_fix036>                                                         -> 150 passed (32.9 s)
pytest -q scratchpad test_fix039_review_adversarial.py                                       -> 9 passed
node --test tests/frontend/atlas_logic.test.mjs                                              -> 65 passed
check_broad_except OK (132 grandfathered); check_deletions OK (44); check_watches OK (55 open);
check_kt_docs errors []; architecture map check.py: matches
kt_manifest.py verify FIX-039-manifest.json --rev e653979                                    -> mismatches []
live read: the reviewed fetch once against NSE's public report (6 requests)                  -> both kinds whole
# a detached worktree at 91d7e1b with the story's test file
pytest -q tests/unit/test_bulk_block_fix039.py                                               -> 19 failed
  (as the receipt says; on the substance: 0.5 > 0.5 for the last-session buyer, and the cut
   cache read as live)
# main after the merge 45852b9
pytest -q <the same 12 files>                                                                -> 150 passed (33.5 s)
check_broad_except OK; architecture map check.py: matches
```

Not exercised here: the full suite (the implementer's on `e653979` through the memory guard: PASS,
main 9,186 passed, 5 skipped, 1 xfailed, and browser 62; the merge changes no code; the runner
runs it on the exact commit before its push); production (not read: nothing to read before the
deploy).

## Acceptance

| Card acceptance | Verdict |
|---|---|
| Step 1: the cap confirmed, the way to the whole window found | Met: measured by the implementer and again here (JSON 70 rows oldest first; CSV whole, 2,134 + 366) |
| Step 2: the whole window, in a stated number of requests and run time | Met: at most 6 requests (3 a kind), 3.9 s measured |
| Step 3: a fetch not shown whole sets `degraded`, says what it covers; the screen records it, and treats the signal as dark when too little is covered | Met: `kinds` record, `bulk_block: …` checks, dark under 3/4 (R2, R5, R9; the story's tests) |
| Step 4: past screens stay as recorded | Met: nothing rewrites a screen; the cache of 28 Nov is not read (dark until the deploy's first fetch) |
| A fake NSE answering at most 70 rows, oldest first: the cache holds every day of the window, or says which it lacks | Met: the story's 19 tests judge the cache against the fake's book, caps 70 to 2,150 at either end; R1 to R4 here |
| The screen never reads a capped answer as complete | Met: a cut kind is never `whole`; a cache without a record is dark; R1 to R5 |
| Fresh-session review | This review |

## Production check

**`FIX-039-W1`**, read-only, at the owner's standing word (CLAUDE.md section 9): from 16:00 IST
Sat 12 Dec 2026, after the second Saturday 12:30 IST `discovery_weekly` run from the deploy
carrying `45852b9` (5 and 12 Dec, if the runner deploys it on 4 Dec); deadline Wed 16 Dec. Counts
only. From `data/market_cache/bulk_block.json`, per kind: `whole`, `rows`, `kept`, `requests`,
`covered_from`, `covered_to` (pass: both kinds whole, or a kind's `why` names a cut and that run's
screen names it). From each run's screen file: `bulk_block` in `dark_signals` or not, the
`bulk_block:` checks, and the number of distinct `bulk_block` ranks among the candidates (pass,
when the signal is live: more than one; the 27 Nov screen had one for 60). From `app_logs`, the
`[bulk_block]` WARNING lines (counted). A fail becomes a FIX card; if the deploy is later, the two
runs count from it and the read moves with a dated reason. It can share `FIX-047-W1`'s probe on
5 Dec.

## Decision

**Accepted** at `e653979`; merged into `main` as `45852b9`. FIX-039 is `done`; production
verification `pending_deployment` (the runner's next push in a job-free window, the full suite
first). Follow-ups: `FIX-039-W1`; BACKLOG B-203 (from the implementation) and B-204 (O2).

## Production read, 22 Dec 2026: FIX-039-W1 (passed)

Pass. The 5 Dec fetch read bulk and block whole; 6, 9 and 8 different bulk_block ranks on 5, 12 and 19 Dec. Finding: the refresh failed on 12 and 19 Dec, so both screens ranked on deals ending 5 Dec, which is B-204's promote condition (card FIX-071).

Read 22 Dec 2026 by a manual session (read-only, the owner's word); filed by autopilot 1222-1947-p5.
