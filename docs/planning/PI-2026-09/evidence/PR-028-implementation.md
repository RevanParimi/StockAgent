# PR-028 — implementation receipt

**Status: accepted** by its fresh review ([PR-028-review.md](PR-028-review.md)), merged as `19cc9944` (built on `story/PR-028`, `e233e0ee`). Designed in autopilot `1223-0418-p4`, code and tests written
in `1223-0509-p5`, finished in `1223-0601-p6` (all 23 Dec 2026, Opus 5.6). The last section says what the finish changed.

**Lane: decision path** (card and STATE): once the owner switches it on, it stops purchases. Off by default, so
nothing it does today changes a trade. Build on `story/PR-028`, stop at `review_required`; a fresh session reviews.

## Build sheet (base `cbbb1f5a`)

**What the reader gets.** Each review day the digest says how far the book is below its highest value, and whether a
10% limit would have stopped that day's purchases. The Sunday scorecard says the same since the start. Example (card):
the book peaks at ₹11.0 L and falls to ₹9.9 L: "book 10.0% below its peak of 3 Feb: no new positions".

### The measure (new `core/portfolio/loss_limit.py`, pure but for `for_run` and `at_point`)

- An index of the book, 1.0 at its first point with equity above 0. Each step is
  `(equity − flow) / previous equity`: money that arrives is counted at the END of its step (it is in the book at that
  day's close and has earned nothing yet). Not `vs_nifty`'s formula, which adds the flow to the start: ₹10 L falling
  to ₹9.9 L with ₹90 L deposited is a 1% fall here, 0.1% there.
- Flows come from `results.capital_flows` (values a holding added without cash at that day's close). Read the history
  with `limit=1_000_000` and the ledger the same, as `weekly_scorecard` does.
- A step whose flow is unknown (`amount None`), or whose `equity − flow` is not above 0, counts as no move, keeps the
  peak and is named in the row. Previous equity 0: no move. A point that is not a finite number is skipped.
- Fall = 1 − index ÷ peak. Compare with a 1e-9 tolerance: 9.9 ÷ 11.0 is 0.0999999… below, and is 10%.
- **Stopped** from the day the fall reaches X. It ends when BOTH hold: half of the deepest fall is recovered, and the
  fall is below X (the card's two sentences; they differ only after a fall of over 2X). A new high clears it. No state
  is stored: it is worked out from the history each time.

### The day's reading (`for_run`)

- In `autopilot.execute_advice`, under the lock, after the index quote and BEFORE the sells: the history's points before
  the review day, plus one for today (`sizing.total_equity` at the day's closes, `capital_in`, `recorded_at` now,
  `at_cost` for a position without a close). Today's arrivals take their close from `closes`, older ones from
  `results.stock_close_fn()`.
- Always put in `report["loss_limit"]`: date, fall, peak day, deepest fall and day, limit, `on`, `stops`, since, `why`
  (audit words), `text` (plain words), unread steps, `at_cost`.
- It must not touch `closes` or the portfolio. A failure: off ─► a warning and no block; on ─► nothing new opens, with
  the reason (as an unrecorded regime does today).

### The rule (off by default)

- One setting: `autopilot.loss_limit_pct: 0` (0 = record only, at 10%), per portfolio as
  `portfolio.overrides.<id>.loss_limit_pct`; a guest book reads the main book's. Add `loss_limit_pct: float = 0.0` as
  the LAST field of `deployment.Breadth` (tests build it by keyword).
- Reading it never raises: the pipeline calls `breadth()` outside any `try`, and a bad value there would stop the day's
  sells. 0, false or empty = off; a number from 1 to 99 = the limit; anything else (`true`, "10%", 0.1) = 10, logged at
  ERROR. Keep the raw value in `settings` (`float(True)` is 1.0: a 1% limit).
- On and stopped: in `_deploy_idle_cash`, close the `Target` (invested 0, minimum 0, `closed` = the reason) unless the
  regime already closed it. Then `run_record`, `below_aim` and the plain words behave as on a crisis day.
- **What it does not stop**, as MACRO_CRISIS does not today: a sale, a SWITCH's purchase (refusing it would turn a
  switch into a plain sale), a top-up, and cash parked in the index. The last one means a stopped book's idle cash
  still goes into NIFTYBEES in a calm market: say so in the guide and put it to the owner before it is switched on.

### Where it shows

- `digest.build_digest(loss_limit=...)`; `keep_day_record` keeps the first run's block on a same-day re-run. A book the
  executor did not run for: `at_point`, from the value point just written. `digest_text.py` and `digest-view.jsx`: one line.
- `explain._STOPS`: a line for "below its peak" and one for the failed reading, before "regime".
- `results.build_row(loss_limit=...)` (optional, as `together_rows`) and one scorecard line: the fall on the last
  valuation and its date, the deepest so far, and, SINCE THE START, on how many review days a limit would have stopped
  purchases and which DEPLOY purchases (cumulative, so a week's last session is never missed as in PR-027).

### Tests (`tests/unit/test_loss_limit_pr028.py`; helpers from `test_deploy_idle_cash_sa049.py`)

1. The card's example at exactly 10%. Half recovered: ₹9.9 L, then ₹10.44 L stopped, ₹10.45 L open. A fall of over 2X.
2. A deposit, a withdrawal and a holding added without cash move nothing; an unknown flow keeps the peak.
3. Never sells, never blocks a SELL: random books with the limit on against off, the sells identical (EXIT, TRIM, SWITCH).
4. Off: portfolio, ledger, value history, advice identical with the reading working, raising and removed; the digest
   differs by its one key.
5. On: nothing opens, the reason is recorded, the plain words pass `words.check_parts`; the setting's odd values; a guest.
6. The pipeline end to end, a same-day re-run, the scorecard block and line.

### Then

- Living documents: KT section 6 is the technical design (find "KT section" in `docs/`), AUTOPILOT_GUIDE section 7
  (after "Holdings that move together") and 13, testing guide case 07-AE, PRODUCT_MAP, the M5 page, the map (M05's M5.4,
  `atlas.yaml`, `generate.py`, both pages rebuilt).
- **Evidence for X, read only** (CLAUDE.md section 9): run the pure path on production's value history at 5, 8, 10, 12
  and 15%, percentages and counts only, and put the table here. The owner sees at once what each would have done.
- BACKLOG: the value history keeps 400 points (`retention._split_value_lines`), so a peak older than that is lost and a
  long fall would read shorter. About 110 points now.
- At acceptance: watches `PR-028-W1` (first review and Sunday line) and `PR-028-R1` (8 weeks of rows, then the owner).

## Built (`1223-0509-p5`, base `c485cb62`)

As the build sheet says, with these settled while building:

- **A second stop counts its own fall.** The fall that must be half recovered is the deepest since that stop began,
  not since the peak. Otherwise a book that fell 30% and hovers at 10% would start and stop buying each day.
- **Closes of holdings added earlier are read before the portfolio's lock** (`arrival_closes`), since they may be
  network reads; under the lock only what was read is used.
- **`deployment.Breadth` has a second new field**, `loss_limit_error`: a mistyped setting is one ERROR line per book
  per run, not one per read of the settings.
- **A shown fall is rounded down:** 9.996% under a 10% limit reads 9.9%, never "10.0%" with buying open.
- **A point whose equity or `capital_in` is not a finite number is left out whole**, so its deposit is read at the next.
- **The scorecard reads each day's recorded valuation**, taken after that day's trades; the digest's reading is before
  them. A day within a trade's charges of the line can differ. Said in the code.
- **The scorecard line's failure costs only the line.**

**Found by the neighbouring tests and fixed:** a book the autopilot does not run for asked the network for the close of a
holding added that day, which the run already had (`at_point` now takes the run's closes).

**One existing test changed:** `test_d3_the_cooldown_comes_first_and_is_untouched` (FIX-025) asserted an empty run report;
every run now carries its `loss_limit` row, so it asserts that this is the only key.

**Tests run on this diff:** `test_loss_limit_pr028.py` 49 passed (the property test: 200 random books, limit on against
off, every sale, switch purchase and top-up the same); with FIX-025's file 135 passed; SA-049, PR-009, the autopilot and
pipeline files 157 passed. Before the last fix, on the scorecard, digest, explain, guest, FLOOR-1, FLOOR-2, PR-019 and
PR-027 files: all passed but the two tests above. **Not run:** the full suite, the guards, the browser tests.

## Finished (`1223-0601-p6`, 23 Dec 2026, Opus 5.6)

The third session read the whole diff, tests included, and finished it. **Branch `story/PR-028`, e233e0ee; review required.**

**Its self-review found three things, each fixed with a test that failed first:**

- **Wrong words after a fall of over twice the limit.** 30% down, then 14%, the digest said buying waits "until it has
  won back half of its 30.0% fall", which it had; what it waits for is being less than 10% down. It now says that.
- **"0.0% below its highest value"** for a fall too small to show: now "less than 0.1%", or "at its peak".
- **A book the autopilot does not run for was read outside any `try`:** a failure there would have ended the pipeline
  for the accounts after it. It now costs only the digest's line.

**Evidence for X** (production, read only, at the owner's standing word, CLAUDE.md section 9; amounts left production only
as shares of the first value). `loss_limit.scorecard_block` and `walk` on the recorded valuations:

| Book | Review days | Deepest fall | Days stopped at 5, 8, 10, 12, 15% | Idle-cash purchases held back |
|---|---|---|---|---|
| main (11 Jul to 21 Dec) | 110 | 4.77%, on 21 Dec, from the peak of 21 Sep | 0, 0, 0, 0, 0 | 0 of 29 |
| guest (18 to 21 Dec) | 2 | 0.41% | 0, 0, 0, 0, 0 | 0 of 10 |

A separate recount without the product's code gives the same 4.77%. No point lacks `capital_in`; money moved on one day
after the first. **So the book's own history cannot choose X:** none of the five would have acted. It is at its deepest
now, 0.23 points short of a 5% limit. X stays 10%, recorded, until the 8 weeks or PR-026's replay say more.

**Checks on the committed diff:** the full suite through the guard passed (main step 11,003 passed, 5 skipped, 1 expected failure, 13 min 32 s, peak 1,144 MB; browser step 62 passed, 27 min 45 s, peak 1,726 MB). The broad-except, deletions, watches, resume and
documents (`check_kt_docs.py`) guards pass. `run_kt_checks.py` cannot start its tests, as before this story (B-311).
The digest was drawn by the app's own scripts at phone and PC size: the line fits, no sideways scroll, no page error, and a day without the row looks as before.

**Filed:** B-329 (the value history keeps 400 points).
