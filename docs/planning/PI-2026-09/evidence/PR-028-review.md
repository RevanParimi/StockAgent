# PR-028 — fresh-session review

Story: [PR-028](../stories/PR-028.md) · implementation receipt: [PR-028-implementation.md](PR-028-implementation.md) · lane: decision path
(once switched on, it stops purchases). **Fresh session:** autopilot `1223-0708-p8`, Opus 5.6, 23 Dec 2026; it did not build the story
(built by `1223-0418-p4`, `1223-0509-p5`, `1223-0601-p6`). **Verdict: accepted.** Merged to `main` as `19cc9944`.

## What was reviewed

- `story/PR-028` at `e233e0ee`, one commit on `39e79be3`. `git diff 39e79be3..e233e0ee | sha256sum` = `23f3b13f78698801…`.
  This review added one commit, `149fffad`: three tests, no product code. Outside `docs/planning` the merge is identical to it.
- Read: the whole diff (code, tests, config, living documents, map sources); `results.capital_flows` and what it calls, `execute_advice`,
  `_deploy_idle_cash`, the pipeline, the value history's retention, the add, delete and deposit routes; every caller of `breadth` and `target`.

## The contract checked

The fall is that of an index of the book, net of money in and out. Stopped from the day it reaches the limit until half of the deepest fall
since then is back and the book is under the limit, or at a new high. On and stopped: no idle-cash purchase opens. It never sells or blocks
a sale. Off (as shipped): the trades are those of a run without it.

## Independent checks

1. **1,500 random books against the reviewer's own model**, written from the card in exact fractions (deposits, withdrawals, holdings added
   without cash, seven limits, the file's lines shuffled): the same fall and the same stop on every day.
2. **The card's example through five real runs** (₹11.0 L, 9.9, 10.44, 10.4499, 10.45 L): stopped at 10.0%, open only at ₹10.45 L. A ₹50 L
   deposit during a stop leaves the fall at 10.71%.
3. **Index parking really trading** (16 cases: four regimes, units held or not, limit reached or not): every stock sale is the same with the
   limit on or off, never more index units sold with it on, and the ledger reconciles. See finding 2.
4. **Damaged history lines** (six kinds, limit on and off): the day's sale is always made. A line that is JSON but no record: off, no
   row; on, nothing opens and the log says so. The writer cannot produce such a line, so nothing is filed.
5. **20 wrong implementations**, one at a time: 17 were caught as written; the three others are finding 1, and are caught now.
6. **Production, recounted with the reviewer's own formula** (read only, at the owner's standing word, CLAUDE.md section 9; shares and counts
   only): main book 110 review days, deepest fall 4.77% on 21 Dec from the peak of 21 Sep; guest 2 days, 0.41%. As the receipt says **[M]**.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low (tests) | `test_loss_limit_pr028.py` | The code was right, but no test of the story failed when three of its rules were removed: a fall that deepens after the stop began, a new high forgetting the old fall, more money recorded than the book holds | Fixed: three tests worked by hand, each seen to fail on its fault (`149fffad`) |
| 2 | product decision | `autopilot.execute_advice`, parking | With idle cash parked in the index (on for the main book), a stopped book buys NIFTYBEES instead of stocks: in RISK_OFF one case sells 332 units with the limit off and buys 200 with it on. It stops new stocks; it does not lower the book's exposure to the market. Documented by the builder; off today, so it costs nothing | The owner decides before switching it on: `PR-028-R1` |

No critical, high or medium finding.

**Before it is switched on** (`PR-028-R1`): finding 2; B-329 (a peak older than 400 points is forgotten); and a holding added without cash whose
old close cannot be read that day has its day left out, which could move a book that is right at the line (production has no such holding).

## Commands and results

- Focused: 102 test files that touch the portfolio, 4,254 passed, 1 skipped, on `e233e0ee`; the story's file with the new tests, 53 passed.
- Guards on `e233e0ee`, all pass: broad except, KT documents, map, watches, deletions, HANDOFF size, resume, lock file.
- **The full suite was not run by this review:** the paper reviews hold its lock until about 09:30. The builder's run on `e233e0ee` passed, both steps; since
  then only three tests and planning records changed. The runner runs it on the exact commit before the push.
- Not exercised here: the browser (the builder drew the digest at phone and PC size).

## Acceptance checklist

Never sells, never blocks a sale: yes. Deposits and withdrawals aside: yes. Off, the trades are identical: yes (the digest gains its one line).
Recorded in the digest and scorecard, the reason in words, one setting per portfolio, off: yes. X from evidence: the book's history cannot choose it. Documents: yes.

## Production verification (`PR-028-W1`, after the push and deploy)

Read-only: the main book's digest of the first 16:30 review after the deploy holds `loss_limit` with `on` false, its review day's date and a fall
near a recount from `value_history.jsonl`; the next Sunday scorecard shows "Below its highest value"; no "the book's fall was not read" in the log.
`production_verification`: pending deployment.

## Production: `PR-028-W1` passed (30 Dec 2026)

Autopilot 1230-0101-p9, read-only. the digests of 23, 24 and 28 Dec hold loss_limit on false with the review day's date; falls 4.37, 4.99 and 4.86% against a recount from value_history of 4.38, 5.0 and 4.86%; the 27 Dec scorecard shows 'Below its highest value'; no 'fall was not read' since 25 Dec.
