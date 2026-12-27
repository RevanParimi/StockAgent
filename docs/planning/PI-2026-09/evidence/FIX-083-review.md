# FIX-083: fresh-session review (notes; no verdict yet)

**Verdict: none yet.** Autopilot `1227-0617-p40` (Opus 5.6 at xhigh, 27 Dec 2026), a fresh session that built none of it, read the change and its callers and reached its context budget. No check was run:
FIX-092's full suite held the box. The next reviewer, a session that did not build it, reads the diff itself and uses these notes only as leads. Lane: decision path (what is bought).

## Read so far, at `40bc1892`

- `git diff fe517257..story/FIX-083` without the map's generated files: code, tests, documents, curated map. Then, whole or in the part concerned: `deployment.py`, `autopilot.py` (sales, buys, deployment, `execute_advice`),
  `state.py`, `parking.py`, `advisor.py` (`decide`, the regime part of `build_signals`), `pipeline.py` around the four callers, `exit_shadow.py` (benchmark, `switch_buy_lands`), `plain_words.py`, the daily review's regime step.
- **By reading, nothing found that blocks it.** The sale is made before the question is asked; every SWITCH's buy passes the one check; the label is the review day's own, never an older one; the reader of the
  label catches a missing or damaged file, so the check cannot stop a sale.

## The builder's three questions, by reading

1. **Another path that opens a position on such a day: none found.** Deployment is closed by its own target; index parking sells its units in a crisis and leaves them alone with no regime; a top-up is held by the advisor
   on both days. The other writers of a BUY are the owner's own adds and the seed.
2. **An older day reviewed after a newer one** has no label, so its SWITCH buys nothing: the same answer deployment gives. `last_autopilot_run` refuses such a run for a book that has already run the newer day.
3. **The conftest default** hides the rule from a test that names no regime and has no regime file, by design. To do: run the SWITCH tests with that fixture off and read why each one fails (the receipt says 34).

## Leads

| Severity | Lead | Suggested |
|---|---|---|
| Low | `core/portfolio/loss_limit.py:33-34` says a switch's purchase and a top-up go on "on a MACRO_CRISIS day". The first is false from this story on; the second was false before it (`advisor.py`, the ADD rule) | One sentence on the branch: "go on; a MACRO_CRISIS day stops all three" |
| Low | The receipt says the row that grades such a sale says cash. That holds only for a book without idle-cash deployment. Both of production's books deploy (`deploys_cash`), and their row says `nifty` on every day, a crisis too | Older than this story, no such day in 160: [BACKLOG](../BACKLOG.md) B-389 |
| Test | Not seen in the story's file: two SWITCHes on one closed day, each with its own reason; units parked in the index on a closed day; a crisis the answering inputs establish on a day left open | Written, not run: `test_rr_fix083.py`; add to the story's file what a planted fault proves missing |

## Next, in order

1. FIX-092 merged into `main` first (its steps: `FIX-092-resume.md`).
2. With the paper's planting paused: `SESSION=<link> bash analysis_data/fix083/rev/go083.sh` (git-ignored, **not run yet**). It takes `main` in (only the map's generated files conflict, by a trial merge), runs the
   reviewer's cases and three planted faults, then `check_story.sh` (the story's file, 13 faults, the map and pages, 103 test files, the guards, proof).
3. The loss-limit sentence, the tests worth keeping, the verdict; then the full suite in its clean copy.
4. On acceptance: the watch `FIX-083-W1` (resume file).
