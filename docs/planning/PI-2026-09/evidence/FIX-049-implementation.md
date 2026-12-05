# FIX-049 — implementation receipt

**Status: `review_required`.** Built across two sessions (TOKEN-2):

- **Autopilot `1205-2138-p1`** (code-server, Opus 5.5 at xhigh, 5 Dec from 21:38 IST): step 1's
  read-only measurement, step 2's evidence, the rule, the report's screen and bare counts and 11
  story tests; handed over at the context budget (`b8ab734`, code uncommitted).
- **Autopilot `1205-2153-p2`** (code-server, Opus 5.5 at xhigh, from 21:53 IST) finished it: read
  the whole diff and self-reviewed it (no code change), the living docs, the map and the Atlas,
  the old-code check again, the guards, the full suite, the commit.

No Opus check is owed (built on Opus). **Lane: decision path**: how a deep dive, a screen candidate
and a plain-model answer are graded, which the monthly conviction check, the shadow shelves and the
shadow active share read. Profit-path step: **measure**. No buy, sell or size changes. Its fresh
review is next.

## The change, on `story/FIX-049` (`9886013` on `b8ab734`, one commit, local only)

| File | What |
|---|---|
| `core/audit/idea_lanes.py` | the rule: `SILENT_MAX_MOVE` (0.21), `LIST_CUT_ROWS` (20), `ON_CLOSES` (`basis:closes`), `_silent_since`, `_closes_unbroken`, `_closes_note`; `grade_calls` uses them after `horizon_in_basis` says LASTING; summary key `graded_on_closes`; the module docstring states the rule with an example |
| `core/audit/ideas.py` | `call_coverage` (the dive coverage for the screen and bare lanes), `LANE_NOUNS`; `horizon_text` names the screen's and the bare model's calls without a grade |
| `core/audit/report.py` | `_ideas` adds `lane_coverage` (`screen`, `bare`) beside `coverage` (dives, shape unchanged) |
| `tests/unit/test_idea_lanes_fix049.py` | new, 11 tests (below) |
| Docs | `docs/TECHNICAL_DESIGN.md` ("Every deep dive graded": the rule, its example, what it cannot see; the report's three counts), `docs/modules/M11-measurement.md` (finding 5, section 7's row) |
| Map | `model.json`, `TREES.md` regenerated; `atlas.html` rebuilt (it holds the KT section's text) |

`core/portfolio/exit_shadow.py` is untouched: the exit rule's grading keeps its own rule (card step
3; a test says so).

## Session 1 (`1205-2138-p1`): measured, the evidence chosen, built

### Step 1, measured (read-only, at the owner's standing word, CLAUDE.md section 9)

Production read about 21:55 IST 5 Dec through `railway ssh` (`analysis_data/fix049/probe_ungraded.py`,
`.out`); NSE's per-stock lists read from the build box as the nightly grading reads them, and the
product's own `horizon_in_basis` run on each pair (`classify.py`, `nse_lists.json`,
`classified.json`; all under the git-ignored `analysis_data/fix049/`).

- Store 4,826 rows; panel 550 files, 16 Sep 2024 to 4 Dec 2026; calls: dive 228, bare 40, screen 1,000.
- Matured (reference, horizon) pairs without a grade, against those graded:
  dive 10/30/60/90: 22, 8, 5, 3 against 86, 20, 18, 7; screen 10/30/60/90: 137, 122, 57, 13 against
  623, 478, 303, 107. No bare answer has reached 10 sessions.
- Causes: **dive** 34 pairs (20 stocks) an empty list, 4 (1 stock) a late list; **screen** 319 (43
  stocks) empty, 4 (1 stock) late, 6 (2 stocks) no bar on the horizon day. No other cause. The late
  list is RISHABH's: one dividend row ex 24 Jul 2026, entry 20 Jul.
- Their closes: a bar on every session of every stretch; the largest move 20.0% (SGMART -20.0%,
  EBGNG -19.9%, BETA +18.4%: band days); none over 21%. So the new rule would grade all 361 empty or
  late pairs (dive 38, screen 323) **[inferred from the read; the production watch confirms]**.

### Step 2, the evidence chosen, checked against known actions

The cached market-wide list (`corporate_actions.json`: 4,867 rows, 16 Sep 2024 to 5 Dec 2026, 229
share-count rows) gives 211 equity bonus or split events with a ratio and both closes in the panel.
A close-to-close move of more than 20% on the ex-day catches **203 of 211** (the same 203 at 21%;
at 25%, 200). The 8 missed are bonuses of ratio 1.333 or less: 1:10 (2), 1:5 (1), 1:4 (3), 1:3 (2).
Every split and every bonus of 1:2 or more is caught. NSE's `prev_close` is not used (FIX-034: it
restates nothing).

**The rule (idea lanes only):** when NSE's list is empty, or starts after the entry and holds fewer
than 20 rows (the per-stock list seems cut at its newest 20), the stretch it does not cover (the
entry session to the horizon's, or to the session before the list's first ex-date) is read as
having no bonus or split when the stock has a close on every session in it and none is more than
21% from the one before (NSE's widest band, 20%, plus a tick's rounding: SGMART's band day read
-20.0%). Then the rest of `horizon_in_basis` applies as before (a listed ratio after the list's
start is applied; a demerger, an unread row, the registry still leave it ungraded). Fails closed: a
larger move, a session with no close, or a late list of 20 rows leaves it ungraded
(`no_exit_price`); a session's file not yet on disk keeps it `pending`; an unread list stays
`pending`. **What it cannot see:** a bonus of 1:3 or smaller moves less than the band; the grade
then rests on NSE's empty list being complete. Each such row carries trigger `basis:closes` (appended
last, so the lanes' other triggers keep their places) and a `basis` naming the stretch.

### Decisions taken (session 1)

- 21%, not the price view's 25% mark or its halve/double break: at 25% three more known bonuses are
  missed, and 21% keeps a stock's real band-day fall graded.
- A close on every session, not a comparison across untraded days: none of the 361 pairs lacks one.
- `lane_coverage` beside `coverage`, so the dive figure's shape and its readers stay as they are.

## Session 2 (`1205-2153-p2`): self-review of the whole diff [code inspection; not the fresh review]

- **An empty answer, never a failed read.** `read_corp_actions` raises when NSE's list could not
  be read (FIX-018); `corp_actions_fn` and `exit_shadow._actions` turn that into `None`, which
  `horizon_in_basis` calls TEMPORARY, so the rule never runs on it. It runs only on NSE's answered
  empty list (`rows` 0) or a dated list starting after the entry with under 20 rows. Rows with no
  date stay TEMPORARY, untouched **[C]**.
- **The stretch walked** is the entry session to the horizon's, or to the session before the
  list's first ex-date. A bonus ex on day d shows as the move from the session before d to d, and
  both are walked whenever d is after the entry session; one ex on the entry session leaves the
  entry open and the horizon close both in the new shares (`horizon_in_basis` applies only an ex
  after the start) **[C]**.
- **After the walk** the list is read from the entry (`replace(record, covers_from=entry)`): a
  late list's ratios, unread rows and no-ratio changes from its start on still apply as before,
  and `registry_break` still runs after it **[C]**.
- **Readers of the triggers.** `basis:closes` is appended last. The readers by position read
  other lanes only (`report.py:56`, the switch lane; `attribution.py:57`, switch rows);
  `per_trigger_precision` reads scored rows (`correct` set) and idea rows have none; `ideas.py`
  reads `not_dived` and `dived_unknown` by membership **[C]**.
- **The summary's new key.** `grade_due` sums only `graded`, `skipped_unpriceable` and
  `already_present` across lanes (`core/audit/outcomes.py:615-620`) **[C]**.
- **Cost.** The walk reads one panel bar a session; `panel_fn` loads each day's file once a
  night, and the 1,000 screen calls' entry and horizon days already span the recent sessions
  **[inferred]**. A pair the rule refuses is walked again every night: the B-30 cost, unchanged in
  kind.
- **For the reviewer:** O1, a call's walk is repeated for each due horizon (up to 5 walks of up to
  180 sessions), not shared; cheap at today's sizes. O2, a session with no close (a suspension)
  leaves every horizon across it ungraded for good: step 2's fail-closed choice. O3, the dive
  coverage reads `DiveRecord()` and the new lane coverage `DiveRecord(DISCOVERY_DATA_DIR)`, as the
  grader does; both default to the same folder (`dive_record.py:125`).

## Tests and checks (on `9886013`)

- **Story tests:** `tests/unit/test_idea_lanes_fix049.py`, 11. On the old code (`b8ab734`, a
  detached worktree, re-run by `1205-2153-p2`) **9 of 11 fail**; the two that pass on both are
  fail-closed guards (an unread list waits; the exit rule still reads an empty list as lasting).
  They cover card step 6: an empty list with unbroken closes is graded (dive and screen; a later
  night only appends), an unlisted halving is never graded as a loss, a fall to the band is kept
  and one past it is not, a late list is read from the entry with its listed bonus applied, an
  unlisted halving before a late list, a late list of 20 rows is not read, an unread list waits,
  a session with no close and a file not yet on disk, the exit rule unchanged, the report's screen
  and bare counts.
- **Near the change** (final code): `pytest tests/unit -k "idea or audit or report or
  architecture_map or size_yard or shadow"`, **874 passed** (787 s).
- **Guards:** broad-except OK (129 grandfathered), deletions OK (44 listed), watches OK, the
  handoff size OK, docs check no errors; the map matches the code (regenerated); the Atlas rebuilt
  (it holds the KT section's text).
- **Full suite** (`scripts/ci/guarded_suite.py`, on `9886013`): **PASS**, ended 22:35 IST (main 9,383
  passed, 5 skipped, 1 xfailed, 435 s, peak anon 1,620 MB; browser 62 passed, 1,028 s, peak anon
  2,235 MB; nothing left running; anon back to 1,150 MB from 1,171).

## Review input

- Baseline `b8ab734` (`main`), revision `9886013` (`story/FIX-049`, local only, one commit).
- `git diff b8ab734 9886013 | sha256sum` =
  `e14baa3baa572b2367863f9c56e0a8849feea2fb6e69f5efe111dbc68192014f` (9 files, +524 −26).
- Manifest [FIX-049-manifest.json](FIX-049-manifest.json): review-input SHA-256
  `79b6ba97a7b2d51154317ae5a6293ed8bd9400fd1bea5cdb6f6dd925450a26f6`;
  `kt_manifest.py verify FIX-049-manifest.json --rev 9886013`: mismatches [].

## Production watch (proposed, added with acceptance)

`FIX-049-W1`, read-only, after the deploy: the first nightly audit after it (console archive's
`audit graded` line, or `data/audit_last_run.json`) and a hand check. **Pass:** the dive lane's
`graded_on_closes` is above 0 that night and its `no_exit_price` falls by at least 30 matured pairs
against the night before (5 Dec's read: 38 dive pairs, 323 screen pairs empty or late, all within
21%); the screen lane's falls by at least 250; no `basis:closes` row has a horizon close more than
21% from the close before it; and one newly graded dive, checked by hand against NSE's bhavcopy
closes and opens, matches its `entry_close` and `exit_close` to the paisa. **Fail:** a card.

## Next

FIX-049's fresh review (REVIEW.md; this receipt). Then FIX-048.
