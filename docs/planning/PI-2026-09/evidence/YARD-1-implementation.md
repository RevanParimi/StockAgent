# YARD-1 — implementation receipt: each idea and holding against companies its size

**Story:** [YARD-1](../stories/YARD-1.md), P1, the owner's decision of 1 Dec 2026 ("act on
ATTR-1") on [ATTR-1](ATTR-1.md)'s recommendation R5 and its [review](ATTR-1-review.md) (F1:
companies only). Profit-path step: **measure** (how ideas and the book are graded). Nothing is
bought, sold or sized on it; FLOOR-2's shadow rule reads it.

**Lane: decision path** (the card's: it changes how ideas and the book are graded). **Status
after this phase: `review_required`.** The next fresh conversation performs the hard review from
`REVIEW.md`; this phase's self-review does not count as it.

## The construction, fixed before any production figure was read

No production row, grade or price was read for YARD-1. The construction is ATTR-1's (its D3);
where ATTR-1 left a choice open, the choice is listed under the decisions below.

1. **Which rows.** Every row the auditor grades in the idea lanes (`dive`, `screen`, `bare`;
   PR-017), the `shelf` lane and the `advice` lane (each day's advice on a held stock: the
   card's "holding"), companies only by NSE's listing (`universe.instrument_kind`: an ISIN
   `INE…` not in a REIT or InvIT series). A fund, a trust or a symbol the listing does not know
   is never sized, and is counted each night. The `alert`, `switch` and `ipo` lanes keep the
   NIFTY 50 alone.
2. **The bucket.** NSE's index lists as last read (`listEquityStocksByIndex`, read again when a
   week old): in the NIFTY 100 a stock is **large**, else in the NIFTY MIDCAP 150 **mid**, else
   in the NIFTY SMALLCAP 250 **small**; any other company is **micro**. Each bucket's index: the
   NIFTY 100, NIFTY MIDCAP 150, NIFTY SMALLCAP 250 and NIFTY MICROCAP 250. The lists are today's,
   not those of the call's day; each size row keeps its bucket and the day the lists were read.
   A list under 90% of its index's size (90, 135, 225) is a partial answer and is never stored:
   the lists read before stand whole.
3. **The figure.** The row's own return as graded (`return_pct`) less its bucket index's move
   over **the same two sessions as the row's NIFTY 50 leg**: on the idea lanes from the close of
   the session before the entry open (`entry_on`) to the close of `graded_on`; on the shelf and
   advice lanes from the close of the call's day, walked back to the last session on or before
   it, to the close of `graded_on`. In points, rounded to four places as every excess is.
4. **The closes.** NSE's own historical index data (`fetch_historical_index_data`), **each
   session's own close**: a close not yet published leaves the row waiting and the next night
   reads again; never another day's close.
5. **Once.** One line per (reference, horizon) in `size_grades.jsonl` beside the user's
   `advice_outcomes.jsonl`, written once, from the first outcome row of that key. The outcome
   lines are never rewritten. Every reader of the grades sees the figure joined onto its row
   (`size_index`, `size_pct`, `size_excess_pct`).
6. **Shown, not acted on.** The audit report and the weekly scorecard give each group (BUY
   dives, rejected dives, screen only, the bare model's BUYs, shelf ideas, holdings) over the
   rows that carry a size figure: the mean against the NIFTY 50 and the mean and median against
   their size, the share ahead of it, and how many of the group's graded rows are sized; "too
   few to judge" under 30. The NIFTY 50 stays the bar.

In plain words: a small company's idea that rose 10% while small companies rose 12% beat the
NIFTY 50 (up 5%) by 5 points, but trailed its own kind by 2: the market's size cycle, not skill,
made the 5.

## Phase

- **Implementation** (autopilot `1201-2353-p3`, code-server, Opus 5.5 at xhigh). Two sittings:
  from about 23:53 IST on Tue 1 Dec the first wrote part 1 (the module, the side store, the
  schema, the settings; a WIP commit, untested) and stopped on the usage limit at 00:23; the
  runner restarted the phase at 02:25 IST on Wed 2 Dec, which finished it. Baseline **`d469959`**
  (`main`). **Revision for review: `8abdd4e`** on `story/YARD-1` (local only, one commit; the
  WIP commit was folded into it, never pushed). Only a fresh review's acceptance merges it.
- **Production:** nothing read, written, pushed, deployed, run or sent. No paid call. Box check
  "nothing new" at the start; the daily health line for 1 Dec written (peak anon 2,219 MB, no
  OOM kill, no restart).

## Decisions taken in this phase (routine, listed for the reviewer)

- **D1. NSE's historical index closes for all four indices.** Yahoo has no MICROCAP 250; its
  other three matched NSE's closes exactly on 125 days (checked in the first sitting from public
  data, not production). One source keeps the four legs alike. ATTR-1 read the same endpoint.
- **D2. A write-once side file joined on load,** not new fields in the outcome line: the rows
  already graded get sized too (the first night sizes every one); a night NSE does not answer
  never holds the NIFTY 50 grades; the outcome lines stay as written (their shape is pinned by
  PR-017's tests). `AuditOutcomeStore.load_raw` reads the lines alone; `existing_keys` uses it.
- **D3. The lanes: the ideas and the advice lane as "holding".** The advice lane grades each
  held stock from the close of each day the advisor spoke about it: the auditor's only per-holding
  grade. Alerts repeat advice (their `ref` is the advice's), a switch row is a pair, and the IPO
  lane is dark (SA-gated); they keep the NIFTY 50 alone.
- **D4. The same two sessions as the NIFTY 50 leg,** including, on the idea lanes, the overnight
  move from the close before the entry open (KT section 7: "the Nifty ... includes one overnight
  move the stock's return does not"). Both yardsticks then differ only in the index.
- **D5. Each session's own close or wait.** The NIFTY 50's reader may stand on an earlier close
  while Yahoo lags (`benchmark._pick`); the size leg never does: a missing close (entry or exit)
  waits. A test plants each case.
- **D6. Today's lists, read weekly,** a short answer never stored (90% of the index): a stock
  left out of a partial list would be graded a size too small for good.
- **D7. Companies only** by NSE's listing, as FLOOR-2's picks: a pick FLOOR-2 counts is always
  one YARD-1 sizes, so "every pick carries a size figure" can be met.
- **D8. One new line, "Against their size",** with both yardsticks over the same rows (each
  group's sized rows), placed after "Every deep dive"; the existing lines' texts are unchanged.
  The report shows it at its horizons (10, 30, 60, 90, 180); the scorecard at 30.
- **D9. BACKLOG B-149 is not fixed here** (FLOOR-2's pick definition: a dive the shelf refuses
  and a stock's re-dives count as picks). YARD-1's first night sizes every row already graded, so
  after its deploy the first FLOOR-2 read with every pick sized is the next month's first review
  (1 Jan 2027 if deployed in December): B-149 is due before it.
- **D10. The suite runs with the size pass off** unless a test switches it on
  (`tests/conftest.py`, beside FLOOR-1's and FLOOR-2's switches): it reads NSE. The shipped value
  (`audit.size_yard_enabled: true`) is pinned from `config.yaml`.
- **D11. The caches** (`data/market_cache/size_yard/members.json`, `closes.json`) are written
  whole through `atomic_write_json` (a unique temporary file), so the nightly job and an
  on-demand grading never interleave a write. The closes cache only grows; the lists cache is
  written over weekly (listed in `docs/modules/DELETIONS.md` with the caches; each size row keeps
  its bucket, the lists' day and both closes).
- **D12. Network budget:** the first night about 30 NSE calls (three lists; about six month-long
  reads per index for the sessions since July), 0.6 s apart, as ATTR-1's reads; then about one
  call per index a night. After a failed call nothing more is asked that night.

## What was built (on `story/YARD-1`)

| Where | Change |
|---|---|
| `core/audit/size_yard.py` (new) | The buckets (`bucket_of`, `members`), the closes (`closes`, `_spans`, `_closes_from`), one row's figure (`size_sessions`, `size_grade`), the night's pass (`grade_size`), what is shown (`group_of`, `group_stats`, `size_record`, `horizon_text`, `size_line`) |
| `core/audit/store.py` | `SizeGradeStore` (append, load: first good line of a key); `load_all` joins it (same lane only; an unreadable file joins nothing), `load_raw`; `append` never writes the size fields |
| `src/backend/shared/schemas/audit.py` | `size_index`, `size_pct`, `size_excess_pct` on `AuditOutcome` (joined, never written to the line); `SIZE_FIELDS` |
| `core/audit/outcomes.py` | `grade_due` runs `grade_size` after the lanes, as `size` (not a lane; a failure is logged and caught) |
| `core/audit/report.py` | `size` block and its text ("Against companies their size") |
| `core/portfolio/results.py` | `size_record` in the weekly row; the line "Against their size" |
| `services/scheduler/python/scheduler.py` | the nightly job logs the size summary |
| `config.yaml`, `settings/base.py` | `audit.size_yard_enabled: true`, `audit.size_yard_dir` |
| `tests/conftest.py` | the size pass off by default in the suite (D10) |
| `tests/unit/test_size_yard_yard1.py` (new) | 23 tests (below) |
| `scripts/ci/broad_except_baseline.txt` | the grandfathered handler of `load_all` renamed to `load_raw`, where it moved (same count, 132) |
| Docs | `TECHNICAL_DESIGN.md` (section 7's new part, the scorecard table, the records and jobs tables, FLOOR-2's sentence), `PRODUCT_MAP.md`, `AUTOPILOT_GUIDE.md` (the file list, FLOOR-2's sentence), `TEAM_TESTING_GUIDE.md` (case 09-N), `docs/modules/DELETIONS.md` (the caches) |
| Architecture map | M11.1 lists `grade_size`, its settings and logic; M11.3's logic; stores `S.sizegrades`, `S.sizeyard`; `model.json`, `TREES.md`, `index.html`, `atlas.html` regenerated and rebuilt |

## Acceptance and where each is met

| Card acceptance | Where (`tests/unit/test_size_yard_yard1.py`; figures worked by hand in each docstring) |
|---|---|
| Each idea and holding against the index of its size bucket, ATTR-1's construction | `test_a_dive_is_sized_over_the_same_two_sessions_as_its_nifty_leg` (a dive through the real idea-lane grader: +10% stock, +5% NIFTY 50, +2% NIFTY 100: +8 points at every horizon), `test_shelf_and_advice_rows_start_at_their_days_close_as_the_nifty_leg_does` (the real NIFTY 50 reader with its download recorded: a Saturday shelf idea reads Friday, the advice Monday; MICROCAP 250 +3 points, MIDCAP 150 0), `test_the_figure_worked_by_hand`, `test_the_bucket_is_the_first_list_holding_the_stock` |
| Companies only (ATTR-1 review F1) | `test_funds_trusts_and_unknown_symbols_are_never_sized` (a fund, a REIT, an unknown symbol: counted, nothing read from NSE) |
| Price identity and freshness | `test_a_missing_close_waits_and_never_takes_another_days_close` (exit close), `test_a_missing_entry_close_waits_too`; a close outside the span asked is never cached |
| Idempotency; the grades never rewritten | `test_written_once_from_the_cache_and_the_outcome_lines_never_rewritten` (second night: nothing read, nothing written; `advice_outcomes.jsonl` byte for byte; a duplicate outcome row: the first counts), `test_a_row_graded_after_the_night_or_in_another_lane_is_not_sized`, `test_the_outcome_line_never_carries_the_size_fields`, `test_only_good_lines_of_the_same_lane_are_joined_the_first_of_a_key`, `test_an_unreadable_size_file_joins_nothing` |
| NSE's lists and closes | `test_the_lists_are_read_once_a_week_and_a_partial_answer_is_never_stored`, `test_without_lists_nothing_is_sized_and_the_row_waits` (and without the listing), `test_a_failed_close_read_stops_the_nights_reads`, `test_far_apart_sessions_are_read_a_month_a_call` |
| The auditor's grades show both | `test_grade_due_sizes_after_the_lanes` (the nightly entry: the shelf lane +4 against the NIFTY 50, −6 against its size), `test_a_failed_size_pass_leaves_the_nifty_grades_whole`, `test_switched_off_it_reads_nothing`, `test_the_shipped_config_turns_it_on` |
| The scorecard shows both lines | `test_the_same_rows_are_judged_against_both_yardsticks` (the line word for word; an unsized dive in neither mean; a later duplicate ignored), `test_the_weekly_scorecard_and_the_report_show_the_line` (the weekly row, its text, an old row without it, an empty week, the report's section) |
| FLOOR-2 can read the size-matched figure | `test_floor2_reads_the_size_matched_figure_on_every_pick` (FLOOR-2's own `measure` over `load_all`: 10 picks, +2 against the NIFTY 50 and +3 against their size, on all ten) |
| No buy, sell or size reads it | Code inspection: only `active_share.measure` (shadow) and the report and scorecard read the fields; `grep size_excess_pct` finds no other reader |

## Tests [local reproduction]

- **New:** `tests/unit/test_size_yard_yard1.py`, **23 tests**, made-up markets (fake NSE lists,
  index feed, listing and prices; no holidays, weekdays are the sessions); expected figures
  worked by hand in each docstring. The session identity is checked against the dates the
  NIFTY 50 reader was really asked for, not against the module's helper.
- **Planted bugs:** 25 one-line bugs (the entry session, the walkback, the ratio, the sign, the
  list order, the week's edge, the partial list, the span filter, the stop after a failure,
  companies only, the night's edge, written once, the advice lane, the same rows for both means,
  the `as_of` filter, the first row in the display, the missing entry close, the holdings group,
  the line without the size fields, the join's lane, the first good line, the number check, the
  caught failure, the scorecard line, the report block). The first round caught **23 of 25**;
  the two survivors (the display's first row of a duplicate, a missing entry close) each got a
  test; then both caught: **25 of 25**.
- **Existing tests near the change** (`tests/unit/audit/`, FLOOR-2, the weekly delivery, PR-017
  and its review, PR-004's scorecard lines, B-12, PR-013, PR-002, FLOOR-1): **798 passed**.
- **Guards:** broad-except OK (132 grandfathered; one moved with its function, none added),
  deletions OK (44 listed), watches OK, docs check errors `[]`, architecture map regenerated and
  matching; map and Atlas pages rebuilt.
- **Full suite** (`scripts/ci/guarded_suite.py`) on `8abdd4e`: **PASS**, 02:42–03:07 IST. Main step 9,103 passed, 5 skipped, 1 xfailed (473 s, peak anon 1,428 MB); browser step 62 passed (995 s, peak anon 1,963 MB, the map's browser suite); no process left behind. Start anon 970 MB, 947 MB between the steps.

## Self-review [code inspection; not the fresh review]

- **Nothing trades on it.** The new fields are read by `active_share` (shadow), the report and the
  scorecard only. The grading lanes, `existing_keys` and every NIFTY 50 figure are as before:
  `load_raw` reads exactly what `load_all` read before; the outcome line's shape is unchanged.
- **A failure never touches the grades.** `grade_size` runs after every lane, inside its own
  `try`; NSE failures are logged, rows wait; an unreadable size file joins nothing.
- **No look-ahead.** A size row needs both sessions' own closes, both on or before `graded_on`,
  which is on or before the night; the lists are today's (a stated limit, not a look-ahead into a
  price).
- **Arithmetic.** `index_pct = (exit / entry − 1) × 100`, `size_excess = return − index_pct`, both
  rounded to four places as `excess` does; the display rounds only when printed.

## Limits and what the reviewer should look at

- **Today's lists for past rows.** A small company that has since joined the MIDCAP 150 is graded
  against the MIDCAP 150 for a call made when it was small (and the reverse). ATTR-1 made the same
  choice (D3); historical lists are not on NSE's public pages. Each row records the lists' day.
- **NSE from Railway is not verified** [inference]: ATTR-1 read the endpoint from the code-server.
  If production cannot reach it, every row waits and the nightly log says so each night; the
  NIFTY 50 grades are untouched. The proposed watch reads it.
- **"Holdings" are each day's advice,** so a stock held long weighs more than one held a week:
  the advice lane's own weighting, labelled so on the line.
- **Two gradings at once** (the nightly job and the API's on-demand grading for the same user)
  could append the same key twice; the first good line wins on load. The caches cannot tear.
- **The first night's volume:** every graded row of five lanes since July (thousands of advice
  and screen rows), about 30 NSE calls; then the size file grows by one line a sized grade, as
  the outcome file does by one a grade.
- **B-149** (D9) is due before the first FLOOR-2 read after YARD-1's deploy.

## Review input

- Baseline `d469959`, revision `8abdd4e` (`story/YARD-1`, local only, one commit).
- `git diff d469959 8abdd4e | sha256sum` =
  `9f00476d02de2308b181c7df9bc14d6de9d973d9e5b62206a98cd708a2b68228` (23 files, +1,474 −37).
- Manifest [YARD-1-manifest.json](YARD-1-manifest.json) (git blob and SHA-256 per file):
  review-input SHA-256 `900c8a4f107cef0f89d5d10e857c9c808aec70408d73e5bfdc3a4ecf9c4ea3a9`;
  `kt_manifest.py verify … --rev 8abdd4e`: mismatches [].

## Production check (proposed, added with acceptance)

`YARD-1-W1`, read-only, from the third night after the deploy: from the default user's
`size_grades.jsonl`, `advice_outcomes.jsonl` and the nightly job's log line, counts only. Pass:
the size summary is logged each night; at least 95% of the company rows of the five lanes graded
two nights before have a size row, and none is a fund; no key has two lines; for three size rows
picked at random, both index closes equal NSE's published closes for their sessions (public
data) and the figure re-derives; the weekly scorecard since carries the line "Against their
size". A fail with every row pending means NSE is unreachable from production: a FIX card.
