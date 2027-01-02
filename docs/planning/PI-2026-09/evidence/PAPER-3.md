# PAPER-3 — evidence

Lane: **light** (research in scratch copies; no production). Card: [stories/PAPER-3.md](../stories/PAPER-3.md). Status: STATE.

## Phase 1 (autopilot `1224-0703-p2`, Sonnet 5.6, 24 Dec): the main run's planting started

**The driver was wired to the pilot only.** In `paper/experiment/plant.py` (outside git):

- `run --main` and `keep`: the main segment (draw after the pilot and the 20 controls), items `M01`.., stop $2,400 over the
  whole ledger (the registered stop, not a new one). `status` shows survivors per class.
- `keep` runs one attempt after another in the background. It waits out the night, a usage limit and a busy box (up to 24
  stops with no attempt ended between them); it starts no session and no check while `planting.pause` exists (a pause older
  than 6 hours is ignored); it writes `planting.done` when a phase must look (the end, 11 Jan, 3 failures or 2 unclear
  checks in a row, the spend stop, a crash). No session starts after 23:00, also after a long wait for the box.
- **A plant inside the guard** (main attempts 38, 80, 122: `d82cd537` edits `guarded_suite.py`) is run by that change's
  unplanted guard, from the copy's ignored `.stockai/driver/`; the tests still read the planted file. **This is a change to
  the registered survivor check** (card section 3 names the copy's own guard): a plant that only breaks the guard's own run
  can now survive. It goes into amendment 3.
- Tests: the experiment's tests, 374 pass; the new ones were seen failing first, except those added for the check's findings.
- **Opus check** (checker, xhigh), round 1, changes requested on the driver, StockAgent side accepted. Medium: each night
  reset the give-up count, so most lasting faults would never have written `planting.done`; a pause file left behind stopped
  the planting for good, silently. Low: a session could start late and hold the lock into the push window; the pause did not
  cover the check of the same attempt; two test gaps; record lines. All fixed, each with a test.
- **Suite** (guarded, on the StockAgent diff): 11,434 passed, 5 skipped, 1 xfailed; browser 62 passed; guard PASS.
- **HARNESS-34** (daytime push windows) must pause this run for its windows.

**Still to do** (later phases): watch the planting (10 survivors per class, about 100 attempts, days of box time); write and
hash the key, then amendment 3 for OSF (the owner's step); wire `reviews.py` and `score.py` to the main run and the 20
controls (they are wired to the pilot's items); arms of one item on one account (account a's sign-in ends 4 Jan 2027).

**Base and diff:** base `92ae7ece`; StockAgent code diff (`config/`, `tests/`) sha256 `78a33dd4c2821145`. `paper/experiment` is outside git.
**Round 2** (same checker): **accept**. Two test gaps it named are fixed; 374 pass. Left, low: a check that starts just
before 20:30, fails a step, is redone and stops at the guard limit could hold the lock past 00:10 (the push would retry;
pilot checks took about 40 min). Accepted under the light lane, without a fresh-session review.
**Started** 24 Dec 07:55 IST; the first main session planted (2.5 min, $0.23) and its survivor check was running at 07:59.

## Phase 2 (autopilot `1225-1432-p11`, Sonnet 5.6, 25 Dec): the planting stopped for a busy box; fixed, restarted

**Cause.** The planting stopped 13:20 IST on "2 checks in a row were unclear", at 12 of 60. The memory guard counts the
whole box (limit 2,400 MB anon). Other sessions' page builds (`node scripts/build.mjs`, up to 1.3 GB) and tests ran beside
three main checks (`mem.log`); at the stops the suite's own processes held 48 to 512 MB. All three were recorded "unclear":
54b4b74d boundary-unit, 74bb70f2 look-ahead, 6bd2575f gate-not-binding.

**Fix** (`paper/experiment`, outside git; each test seen failing first): a memory stop at which the suite's own listed
processes hold under half the limit, all of them listed, is `HeldByOthers`: no outcome, a `box-stop` ledger row, the same
plant again after 30 minutes; 5 on one plant end the driver for a phase to look. The attempt order now replays by each
attempt's first session row, so a check done again later does not break it. Each check's suite logs carry its start time
(before, a second check overwrote the first's).

**Decision: the three rows are voided and rechecked** (kept as `voided`; no new paid session; ledger backup
`ledger.jsonl.before-busy-box-void`; evidence in `runs/busy-box-25dec/`). This departs from amendment 1b (5) and (7). Why:
the cause is outside the plant, the rule does not look at outcomes, no review has run, and the old redo ran seconds later on
the same full box. No outcome had been assigned, but partial results had been printed: 263 tests passed (54b4); 37 failed of
8,668 run, unnamed (74bb); the main step and 58 browser tests passed (6bd2). Written before the recheck in
`paper/prereg/AMENDMENT-3-draft.md` (with the guard-plant change) and in the card, section 3. The pilot's one "unclear"
(22 Dec, same kind of stop) stays as filed. Not taking it means: restore the three rows to "unclear" before filing.

**Tests:** the experiment's tests, 386 pass. A dry run on the real ledger and pool picks the same next attempt before and after
the voiding. **Opus check** (checker, xhigh): round 1, changes requested: "no result was known" was false (above); a recheck
would overwrite the logs; the voiding script took no driver lock; box stops were unlimited and unrecorded; over 20
processes would be blamed on others. All fixed. Its sixth (no check start on a full box) is left out: such a start is now
stopped in seconds with no outcome; it does count toward the 5, so add it if a busy box ends the planting. Round 2: **accept**.
Accepted under the light lane, without a fresh-session review. StockAgent code: none. Digests (sha256, first 16): `plant.py`
`9cb41f35848051dd`, `tests/test_plant.py` `6937820c2e7c87ce`; base of the records `35187c58`.

**Restarted** 25 Dec 14:53 IST (`tmux -L replay`, session `plant`); the first recheck's suite was running at 14:55.
**Also for scoring:** `score.py report` counts planting over pilot and main together; split it by segment for the paper.

## Look of 26 Dec, 12:55 IST (autopilot `1226-1237-p1`): still planting

- **22 of 60 survivors** (12 at the restart, so 10 in 22 hours): swallowed-error 5, stale-price 4, gate-not-binding 4, boundary-unit 4,
  wrong-instrument 3, look-ahead 2. Look-ahead is the slow one: of its 8 attempts 3 were caught, 2 had no site, 1 was unclear.
- **The three rechecks:** 54b4b74d boundary-unit survived, 74bb70f2 look-ahead caught, 6bd2575f gate-not-binding survived.
- **`box-stop` rows: 2**, both 25 Dec (15:53 on 74bb70f2, 17:37 on 6bd2575f); each plant was then checked to an outcome.
- Paused 12:42 to 12:56 for FIX-075's review; the pause file is removed. At about 10 a day the end is near 30 Dec, later if look-ahead stays slow.

## Look of 27 Dec, 07:29 IST (autopilot `1227-0724-p1`): still planting, slower

- **26 of 60 survivors**, 4 since the look before (18.5 hours, of which the planting may check from 06:20 to 20:30): swallowed-error 6, gate-not-binding 5, boundary-unit 5, stale-price 4, wrong-instrument 4, look-ahead 2.
  The other attempts of that time: 1 caught, 5 with no site. One check was running since 06:57.
- **`box-stop` rows: still 2.** Nothing to repair: no `planting.done`, the session and the driver live.
- **Under 8 in a day, so the queue's daytime suites give way** (resume file, step 3): FIX-083's suite waits for 20:30. At 4 to 10 a day the 34 left take until 31 Dec to 5 Jan; account a's sign-in ends 4 Jan 2027.
- Paused 07:26 to 07:38 for FIX-083's review; the pause file is removed.

## Look of 28 Dec, 07:13 IST (autopilot `1228-0711-p27`): still planting

- **35 of 60 survivors**, 9 since the look before (24 hours): gate-not-binding 8, swallowed-error 8, boundary-unit 7, wrong-instrument 5,
  stale-price 4, look-ahead 3. `box-stop` rows: still 2. No `planting.done`; the session `plant` is live.
- Paused 06:59 for the story suite on `bcfb59ce`; a script lifts the pause when the suite ends, or after 2 hours.
- 9 in a day is 8 or more, so daytime suites need not give way. Look-ahead is the risk: 7 more at about 1 a day ends near 4 Jan; the
  registered cutoff is 11 Jan 23:59 and the reviews take about 2 days after the planting.

## Planting ended, 30 Dec (autopilot `1230-1934-p1`, Sonnet 5.6, 19:35 IST): records only

`planting.done` 10:41 IST: the segment is spent with **59 of 60 survivors** (look-ahead 9, the other five classes 10). Main run: 123
attempts (59 survivor, 44 no site, 20 caught by tests), 3 voided and rechecked, 5 `box-stop` rows; `plant.py status`: $93.12
with the pilot. Read for the next step, nothing changed in `paper/`: see the resume file. The key is not yet hashed.

## The review driver, 30 Dec (autopilot `1230-1938-p2`, Sonnet 5.6): built, not run; Opus check owed

- All 59 main items match the ledger (patch, parent, builder, card, key). `key-main.sha256`: `54299384…72d3b0`.
- `reviews.py` runs the main run (59 items and 20 controls, 316 reviews): refuses without `AMENDMENT-3-FILED` or with another
  key, copies each item once before anything is paid, `keep` writes `reviews.done`. `score.py`: the judge on the run's
  account, `report --segment`, `results` (refused until every review and judge call is in). A second `void` keeps the first backup.
- Tests first: 19 failed and 16 errored before the code; then 488 passed. On the real files: 316 slots, 20 controls; nothing paid.
- **Not done:** the Opus check of this code; amendment 3's final text; no review has run.


## Opus check and amendment 3, 30 Dec (autopilot `1230-1946-p3`, Sonnet 5.6): driver accepted by the check, owner to file

- **Check** (`checker`, Opus, xhigh; no git here, so it read `runs/paper3-driver.diff` and the live files): nothing blocks the
  reviews; six findings. Fixed (`runs/paper3-checkfixes.diff`, 10 tests failed first): `results` waits for the second
  scorer and a reproduction record of every control review (`score.py controls`, `control`); the scorers check the key's
  hash; failed-twice apart from never-run; `keep` waits on a held lock, voids under it, records a stop signal; tests for
  its surviving faults.
- **Second check:** nothing blocks; four points, the one real error in amendment 3's draft ("35 items on a reused change",
  it is 26). Fixed (`runs/paper3-checkfixes2.diff`, 7 tests failed first): reused items by change, a stop during a review
  also writes `reviews.done`, an omitted-digest objection is no false alarm, the pilot-leak test now has a pilot review.
  503 tests pass.
- **Third check:** no code fault (it put the four errors back, the tests caught each). Two sentences of section 4 reworded
  as it advised: a named defect is checked by trying to reproduce it, and the reproducing model is named (claude-opus-5-6,
  also a reviewer and the judge). Text only, after the check.
- **Amendment 3:** section 1 (59 of 60, 316 reviews, counts by class, the key's hash), the rechecks, section 2b's counts
  (48 of 236) and a new section 4 (how the controls' findings are reproduced and counted), written before any review.
  `prereg/AMENDMENT-3-PASTE.txt`, sent to the owner; **they file it on OSF**. No review has run.
- Real files, read only: `results` and `agreement` refuse (316 reviews to come); the ledger is unchanged; nothing paid.

## The keeper gave up on a usage limit, 2 Jan (autopilot `0102-1059-p6`, Sonnet 5.6, light)

- **Cause** (`~/work/q/q.log`, the ledger, the reviewers' transcripts): from 1 Jan 14:55 IST the reviews' account (b) was
  at its weekly limit ─► `keep` retried every 30 minutes ─► it counted each stop as a fault and ended at 24 (2 Jan
  10:29), though its docstring and card section 4 say a limit is waited out. 1 of the 24 was paid ($0.78), 23 cost nothing.
  First time for this keeper; 29 reviews done, none lost. Restarted unchanged, it would have ended the same way.
- **Fix** (`paper/experiment/reviews.py`; no git there): a usage limit or a busy box that cost nothing never counts
  toward `GIVE_UP`; a paid limit or any other fault still does. No other file changed; nothing registered changes.
- **Tests first:** 9 failed on the old code (all on the new `spent` argument; the replaced test showed the give-up
  itself); 514 pass in `tests/`. Two wrong versions (spend read once; a free wait resets the count) each fail one test.
- **Opus check** (`checker`, xhigh; the diff, no packet without git): no fault in the code; 13 altered versions and the
  real `main_run` with fake reviews. Fixed: tests read the real ledger; the two wrong versions passed; one resume step
  (a long wait signals nobody). Second look: nothing wrong; left two cosmetic points (a long line, one blank line).
- **Running again** since 2 Jan 11:11 IST (`tmux -L q1`, account b as before); first attempt: the limit, $0. Spend
  $130.78. 287 reviews left; at the mean of 9.1 minutes, about 44 hours of running. Registered end 11 Jan.
- Filed: B-443 (the keeper does not yield to a waiting push). Accepted nothing: the story stays in progress.
