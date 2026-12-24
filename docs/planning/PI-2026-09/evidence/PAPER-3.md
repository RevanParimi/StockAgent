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
