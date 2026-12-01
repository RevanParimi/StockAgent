# SHADOW-1 — implementation receipt: two shadow shelves graded beside the live one

**Story:** [SHADOW-1](../stories/SHADOW-1.md), P1, the owner's decision of 1 Dec 2026 ("act on
ATTR-1") on [ATTR-1](ATTR-1.md)'s recommendations R6 and R7 and its [review](ATTR-1-review.md)
(F1: companies only; F3: one stock carries the dive's mean). Profit-path step: **measure**, for
**invest** (which ideas the shelf should pick). Nothing is bought from the shadow shelves and
nothing live reads them; switching needs the owner's word.

**Lane: decision path** (the card's: it defines alternative selections and their grading).
**Status after this phase: `review_required`.** The next fresh conversation performs the hard
review from `REVIEW.md`; this phase's self-review does not count as it.

## The rule, fixed before any shadow row (and before any production figure was read)

No production row, grade, shelf or price was read for SHADOW-1. The selections and the rule are
the card's and ATTR-1's; where they left a choice open, the choice is listed under the decisions
below. The figures quoted from ATTR-1 are those already in its receipt.

1. **When.** Each discovery run (the Saturday job, or a manual run), once the shelf has taken
   the run's dives, writes one row: the ideas the live shelf **added** that run (N) and two
   shadow shelves from the same cut and the same dives. No analyst call; nothing is bought.
2. **The dive as a veto** (R7). The cut's candidates in screen rank order; the first N that are
   companies (NSE's listing) and that the dive does not refuse. The dive refuses a stock it
   rated **below the conviction floor** (`discovery.min_conviction`, 0.55, as the live shelf
   read it that day) or on which it **abstained** (verdict INSUFFICIENT DATA, data gate
   `abstain`, or no conviction number). The dive read is the run's own of the stock, else its
   latest on record (`dives.jsonl`) within the re-dive age (30 days); a stock with none is not
   dived and is never refused. The verdict is not read.
3. **Size-balanced** (R6). The same walk, also taking at most **one micro company in every three
   picks, rounded down** (N // 3: none at N = 1 or 2, one at 3 to 5, two at 6 to 8); a micro
   company past the cap gives its place to the next ranked stock that is not micro. Sizes are
   YARD-1's buckets: NSE's NIFTY 100 (large), else MIDCAP 150 (mid), else SMALLCAP 250 (small)
   lists as last read; any other company is micro. Without the lists, only the veto shelf.
4. **The grades** (PR-017's lanes, YARD-1's yardsticks). Each pick, live or shadow, takes the
   auditor's **30-session** grade of the same run: the screen lane's row of the run's screen
   (every stock of the cut has one), else the dive lane's row of the run day (a live idea from
   outside the cut, an IPO). Both enter at the open of the first session after the run, against
   the NIFTY 50 over the same days, and carry YARD-1's size-matched figure. A grade that entered
   on another session is not used.
5. **A screen** counts once its 30th session is **10 sessions** behind the read day; a pick still
   without a grade then is left out and counted. A screen whose live shelf added nothing is
   recorded and never compared. **Each screen weighs the same:** its group's mean excess over the
   NIFTY 50. The lead over the live shelf is the shadow's mean less the live shelf's mean; the
   lead over the NIFTY 50 is the shadow's mean excess.
6. **The rule (the card's).** A shadow shelf may replace the live choice only after **at least 8
   screens** read, with its lead over the **live shelf** and over the **NIFTY 50** each having a
   **mean and a median above +1.00 point** and being **ahead in at least 60% of the screens**
   ("ahead": the lead, at two places, above 0.00). Figures are judged at two places, as shown.
7. **The read.** The weekly scorecard of each month's first Sunday, the default user's (the idea
   grades are kept there), line "Shadow shelves": screens recorded, read and still maturing; for
   each shadow shelf the lead a screen over the live shelf and over the NIFTY 50 (mean, median,
   screens ahead) and against companies its size, and whether the rule is met. Meeting it changes
   nothing: the owner decides.

In plain words: each week the product writes down which ideas it shelved, and which it would have
shelved had it simply taken the screen's best ranks and let the deep dive only say no, and which
it would have shelved had it also kept small-company bets to one in three. Two months on, each
choice's ideas are compared with the real ones and with the NIFTY 50. Only when an alternative has
led both by more than a point, on the average week and the middle week, in at least six weeks of
ten, over at least eight weeks, does the scorecard say it could replace today's choice.

## Phase

- **Implementation** (autopilot `1202-0412-p5`, code-server, Opus 5.5 at xhigh, Wed 2 Dec 2026
  from about 04:12 IST). Baseline **`589b248`** (`main`: `040f217` and the in-progress records
  commit). **Revision for review: `c088ea4`** on `story/SHADOW-1` (local only, one commit). Only a
  fresh review's acceptance merges it.
- **Production:** nothing written, run or sent for SHADOW-1; no paid call. Read only, at the
  owner's standing word (CLAUDE.md section 9): the Railway deployment list and `/health` for the
  runner's 04:12 push of `040f217` (YARD-1's merge; recorded in its own commit). Box check
  "nothing new" at the start; the daily health line for 1 Dec was already written. GitHub CI:
  `1184223` green (run 46755630433); `040f217` green (run 46762605977, read 04:47).

## Decisions taken in this phase (routine, listed for the reviewer)

- **D1. The size cap is on the picks, not on the cut.** A cap on the cut (say a quarter of 60 =
  15 micro companies) never changes the top N at today's N: the first 15 micro ranks stay, so the
  shelf could not be told from the veto shelf. Re-forming the cut would need dives the run never
  made (model calls; the card: "nothing live changes"). Ranking within size buckets needs bucket
  quotas, and at N of 1 to 3 their rounding alone decides the picks. A cap on the picks binds at
  every N.
- **D2. One micro company in three, rounded down.** The count share of micro companies in NSE's
  broad NIFTY TOTAL MARKET index (the NIFTY 500 and the MICROCAP 250: 250 of 750); about 60% of
  the cut's micro share in ATTR-1 (54.5%, the shelved 53.8%). A clear tilt, not a removal.
- **D3. The size-balanced shelf is the veto shelf's walk plus the cap,** not "the live process
  with micro capped": the live process picks by conviction among the run's dives, and capping its
  cut needs dives never made (D1). With one walk for both, size-balanced against the veto shelf
  reads the size mix alone, and the veto shelf against the live shelf the dive's role alone.
- **D4. The dive read** is the run's own dive of the stock, else its latest within the re-dive
  age, the answer the live run itself treats as known (`ShelfStore.recently_dived`); a stock
  never dived is not refused. **Only the conviction and the abstention** are read, as R7 says
  ("below the floor or abstains"); the floor is the BUY threshold.
- **D5. Abstained** = verdict INSUFFICIENT DATA, data gate `abstain`, or no conviction number;
  a dive with no gate recorded (a seeded row) is not abstained (no evidence it abstained).
- **D6. No exclusion of a stock already on the shelf or held:** R7's "the cut's top N", ATTR-1's
  construction, so the forward figures compare with ATTR-1's −3.58 (−9.17 without funds).
- **D7. N is the run's additions** (`added`), not its re-dives: a re-dive keeps an earlier
  choice, not this screen's. ATTR-1 counted re-dives as shelved; the card says additions. A run
  that adds nothing is recorded (N = 0) and compared in no read.
- **D8. Graded from the auditor's existing idea-lane rows,** not a new grader: no new price
  read and no new NSE call; the live shelf and both shadow shelves share the entry open, the
  NIFTY 50 leg and the size figure. A grade with another entry session is not used (an
  invariant, checked, so the three groups always share one entry).
- **D9. Each screen weighs the same** (ATTR-1's D6); within a screen the NIFTY 50 leg is common,
  so the lead over the live shelf is the difference of the two returns. Judged at two places as
  shown (FLOOR-2's convention); 60% as 3 of 5 in whole numbers.
- **D10. Ten sessions of grace** after a screen's 30th session: the price files are re-read for
  7 days (`PANEL_RETRY_DAYS`) and the night's corporate-action reads are capped. Without it a
  read could judge a screen on half its picks.
- **D11. The monthly read is the scorecard's of each month's first Sunday, the default user's
  only** (PR-018's precedent), stored with that week's row. Not on other weeks.
- **D12. The rule's values are constants in the code,** not settings (PR-018's and FLOOR-2's D9):
  a setting may never move the rule a result is judged by.
- **D13. One row a run day; the first wins; none when the shelf update failed** (its additions
  are unknown); `discovery.shadow_shelves` (on) stops it; a failure costs only the row.
- **D14. No backfill.** Graded forward only, from the first run after the deploy: the rule is
  fixed before the data.
- **D15. The size lists through YARD-1's `members`** (its weekly cache in
  `data/market_cache/size_yard/`; at most three NSE calls a week, shared with the nightly
  grading).
- **D16. The suite runs with it off** unless a test switches it on (`tests/conftest.py`, beside
  YARD-1's and FLOOR-2's switches): it reads NSE's lists. The shipped value is pinned from
  `config.yaml`.

## What was built (on `story/SHADOW-1`)

| Where | Change |
|---|---|
| `core/discovery/shadow_shelves.py` (new) | The two shelves (`dive_answer`, `latest_dives`, `micro_cap`, `form`), the run's row (`record_run`, `load`, `first_by_run`), the monthly read (`screen_figures`, `read`, `verdict`) and its sentence (`line_text`) |
| `core/discovery/__init__.py` | After the shelf update: `record_shadow_shelves`, non-fatal; none when the shelf failed; `shadow_shelves` in the run's result |
| `core/portfolio/results.py` | `build_row(shadow_shelf_rows=)`: on a month's first Sunday the row gains `shadow_shelves` and the line "Shadow shelves"; `weekly_scorecard` passes the rows for the default user only |
| `config.yaml`, `settings/base.py` | `discovery.shadow_shelves: true` |
| `tests/conftest.py` | Off by default in the suite (D16) |
| `tests/unit/test_shadow_shelves_shadow1.py` (new) | 44 tests (below) |
| Docs | `TECHNICAL_DESIGN.md` (section 8's shadow shelves, section 3's records row, section 7's scorecard row), `PRODUCT_MAP.md` (a row), `TEAM_TESTING_GUIDE.md` (case 06-W) |
| Architecture map | M11.4 lists `shadow_shelves.py`, its setting and logic (now with a decision, so it leaves the plain-list set in `tests/frontend/architecture_map_logic.test.mjs`); M6.1's and M11.3's trees; store `S.shadowshelves`; `model.json`, `TREES.md`, `index.html`, `atlas.html` regenerated and rebuilt |

## Acceptance and where each is met

| Card acceptance | Where (`tests/unit/test_shadow_shelves_shadow1.py`; picks and figures worked by hand in each docstring) |
|---|---|
| The dive as a veto (R7) | `test_the_veto_shelf_takes_the_top_ranks_the_dive_does_not_refuse` (below the floor, abstained, never dived, at the floor, a NEUTRAL verdict), `test_the_dives_answer` (12 cases), `test_the_latest_dive_within_the_redive_age` |
| Size-balanced (R6), the receipt's choice | `test_the_size_balanced_shelf_keeps_micro_companies_to_one_in_three` (N = 2, 3, 6; a vetoed micro does not use the cap; the cut runs out) |
| Companies only (ATTR-1 review F1) | `test_companies_only_and_no_size_lists` |
| Independent invariant | `test_property_both_shelves_match_a_brute_force_oracle`: 400 random cuts against an oracle written from the rule's words (the best-ranked subset of the largest size with at most N // 3 micro), not from the walk |
| The shadow rows written weekly | `test_two_saturdays_through_the_discovery_run` (the real discovery run, two Saturdays: N = 2 then 3; week 2 vetoes R00 by its week-1 dive from the record), `test_record_run_writes_one_row_a_day`, `test_record_run_without_additions_a_listing_or_the_size_lists`, `test_no_row_when_the_shelf_update_failed`, `test_a_failed_shadow_never_stops_the_run` |
| Nothing live changes | `test_the_live_run_is_the_same_with_the_shadow_on_or_off` (the analyst's calls, the shelf, its events and the additions identical; off writes no row); code inspection: the scorecard is the only reader of `shadow_shelves.jsonl` |
| Graded with PR-017's lanes and YARD-1's yardsticks | `test_which_grade_a_pick_reads` (the screen row of the same screen, the dive row for an IPO idea, another screen's row and a 10-session grade not read, another entry session not used, ungraded counted), `test_each_screen_weighs_the_same_and_the_size_matched_figure_is_shown` |
| The rule (8 screens; mean and median above +1; 60%; both yardsticks) | `test_eight_screens_ahead_of_both_meet_the_rule_seven_do_not`, `test_against_both_the_live_shelf_and_the_nifty_50`, `test_the_mean_the_median_and_sixty_percent` (10 boundaries: +1.00, +1.004 shown +1.00, +1.006, a high mean with a low median, 5 and 4 of 8, 6 and 5 of 10, a +0.004 lead not ahead) |
| When a screen is read | `test_a_screen_is_read_ten_sessions_after_its_thirtieth` (and the first row of a run day, no row after the read day), `test_screens_without_additions_are_recorded_not_read` |
| A monthly read in the scorecard | `test_the_scorecard_reads_it_on_the_months_first_sunday` (3 Jan 2027 yes, 10 Jan no, a first Sunday before any row no), `test_only_the_default_users_scorecard_reads_the_rows`, `test_the_monthly_sentence` (word for word, with and without screens read) |
| The first read dated in STATE's production checks | Proposed below (`SHADOW-1-W1`, `SHADOW-1-R1`); the STATE rows and the registry entries are added with acceptance |
| The shipped switch | `test_the_shipped_config_turns_it_on` |

## Tests [local reproduction]

- **New:** `tests/unit/test_shadow_shelves_shadow1.py`, **44 tests**, made-up markets (a stub
  analyst through the real discovery run; made-up grades as the auditor writes them; NSE's lists
  stubbed). On the baseline the file does not import (`core.discovery.shadow_shelves` is new).
- **Planted bugs:** 37 one-line bugs (each constant of the rule, the micro cap's arithmetic, each
  abstention test, the floor's comparison, the re-dive age's edge and the latest dive, the veto's
  set, the cap's comparison and count, companies only, the walk's stop, N, the once-a-day check,
  the run's own dives, the horizon, the entry identity, the dive-lane fallback, the lead, "ahead"
  at two places, the median, both yardsticks, rows after the read day, the first row of a day,
  the size means, screens without additions, the first Sunday, the week's rows, the default user,
  the additions passed, the failed shelf), each run against the file. The first round caught
  **34 of 37**; the survivors (the latest dive listed before an earlier one, a 10-session grade
  listed first, a failed shelf update) each got a test; then **37 of 37**. Script:
  `scratchpad/mutate.py` (not kept; its list is above).
- **Existing tests near the change** (every test file that runs the discovery cycle, imports
  `core.discovery` or builds a scorecard row, plus YARD-1's and FLOOR-2's): **2,505 passed**
  (50 files, 101 s).
- **Guards:** broad-except OK (132 grandfathered, none added), deletions OK (44 listed; the new
  file is append-only), watches OK, docs check errors `[]` (the new module named in backticks: the
  KT's declared revision predates it), architecture map regenerated and matching; map and Atlas
  pages rebuilt.
- **Full suite** (`scripts/ci/guarded_suite.py`): on `166efa2` the main step passed (9,147 passed,
  5 skipped, 1 xfailed; peak anon 1,439 MB) and the browser step failed once: the map's logic
  test still listed M11.4 as a plain list, which SHADOW-1's decision line ended (61 passed,
  1 failed). Fixed in the test (M11.4 out of `LISTS`, the reason beside it) and folded into the
  one commit as `c088ea4`, whose Python is the same as `166efa2`'s; the map logic file 82 of 82;
  the browser step again on `c088ea4`: **PASS** (62 passed; peak anon 1,938 MB; verdict PASS at 05:22 IST).

## Self-review [code inspection; not the fresh review]

- **Nothing trades on it.** `record_run` writes only `shadow_shelves.jsonl`; it runs after the
  shelf changed and before the alerts, and reads the shelf's summary, the screen, the dives, the
  dive record and the size lists' cache. Its only reader is the scorecard's monthly read. The
  buy doors, the shelf and the auditor never read it.
- **A failure never touches the run.** `record_run` is called inside its own `try`; a failed
  size-list read leaves only the veto shelf; an unwritable file returns an error to the summary.
- **No look-ahead.** The shelves use only what the run had: its cut, its dives and the record up
  to the run day (`latest_dives` refuses a later dive). The size lists are those last read (a
  stated limit, as YARD-1's). The grades are the auditor's, read only once matured and 10
  sessions past.
- **Arithmetic.** Per screen, `mean(excess)` at four places; the lead `round(shadow − live, 4)`;
  across screens the mean and median at two places; "ahead" on the lead at two places; the 60% as
  `ahead × 5 ≥ screens × 3`.

## Limits and what the reviewer should look at

- **D1 to D3 are this phase's reading of the card's "the live process with micro companies
  capped".** The reviewer may judge whether a cap on the picks inside the veto walk answers R6.
- **Power.** With 1 to 3 additions a week (ATTR-1, September and October), each screen's mean is
  one to three stocks; the rule's median and 60% guard against one stock carrying a mean (ATTR-1
  review F3), but 8 screens remain a small sample. The line says so by its counts.
- **The cut is the screen file's candidates** (60 since PR-037). A stock outside the cut is never
  a shadow pick; a live IPO idea is graded from its dive row.
- **Today's size lists** for a run's buckets (YARD-1's limit). Each row keeps the lists' day.
- **A manual run** on another day of the week writes its own row (its own additions); it counts
  as a screen. Two runs on one day: the first row counts.
- **The read re-reads every screen each month** (no look is used up, unlike PR-018's): the rule is
  cumulative by the card's words ("at least 8 matured screens").

## Review input

- Baseline `589b248`, revision `c088ea4` (`story/SHADOW-1`, local only, one commit).
- `git diff 589b248 c088ea4 | sha256sum` =
  `7a7c66dca7be160e3ef905d04a2126154276ca60c67d0d6bf3e1c94085d64249` (18 files, +1,332 −27).
- Manifest [SHADOW-1-manifest.json](SHADOW-1-manifest.json) (git blob and SHA-256 per file):
  review-input SHA-256 `a3cb5813a0cf53197ad0c5561adcddbee9e2db854fc64ede9c3d071338275c3d`;
  `kt_manifest.py verify … --rev c088ea4`: mismatches [].

## Production checks (proposed, added with acceptance)

- **`SHADOW-1-W1`**, read-only, from Sun 3 Jan 2027 (the first month's first Sunday after a
  deploy before Sat 5 Dec): `data/discovery/shadow_shelves.jsonl`, the shelf's events and the
  default user's scorecard of 3 Jan, counts only. Pass: one row for each discovery run since the
  deploy, none twice for a day; each row's N equals that run's `added` events; every pick a
  company and a stock of that run's screen; the veto shelf never holds a stock whose dive that
  run (or within 30 days before) was under 0.55 or abstained; the size-balanced shelf never more
  than N // 3 micro companies; the scorecard of 3 Jan carries the line "Shadow shelves". A fail
  becomes a FIX card.
- **`SHADOW-1-R1`**, the first deciding read: the scorecard of the first month's first Sunday
  with 8 screens read, **Sun 4 Apr 2027 at the earliest** (the 8th Saturday from 5 Dec, 23 Jan
  2027, is read from 19 Mar 2027, 40 sessions on), later by a week for each Saturday that adds
  nothing. Read the line; if a shadow shelf meets the rule, ask the owner whether to switch (a
  new card); if not, say where each stands and read again monthly.
