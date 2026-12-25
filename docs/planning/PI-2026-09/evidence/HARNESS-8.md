# HARNESS-8: the estimator of units and hours (merged 25 Dec 2026; not done yet)

Light lane (the autopilot's own repository). Built by account b's second lane (steps EST1 to EST9V); **accepted by a fresh
Opus review, second round** (`devops-product/docs/ESTIMATOR-REVIEW.md`, sha256 `69d47d09b714…`). "Accepted" is built and
reported truthfully, **not proven**: its lines for sizes, the split into stories and the range of the estimate are failed.

## Merge (autopilot `1225-0732-p10`, Sonnet 5.6)

- agent-harness `5b95c4e`: `est/estimator` (`1e16f86`) into `main` (`92520d1`), no conflict, 17 new files, no existing file
  changed. Nothing calls it: it deploys and switches on nothing.
- Tests: the review ran the same merged tree, 297 of 297; run again on `main` after the merge: **297 passed** (32 s,
  behind the suite lock, planting paused). No Opus check here: this session wrote no code, and the review read this diff.
- Pushed: agent-harness `origin/main` at `9b54816` (with HARNESS-26's document and CLEAN-008's ignore rule).

## Left before "done when" (card: the estimate is shown at the start)

1. The runner calls `est_record.py` after `agentlog.py collect`, before a phase starts (one line;
   `devops-product/b-24dec/MERGE.md`, EST8), and shows the estimate. Its own session: code, tests, Opus check.
2. The screens: `harness-ui/TASKS.md` SCR-12R, on the screens' track.

The card's spending limit is not built (owner, 22 Dec).
