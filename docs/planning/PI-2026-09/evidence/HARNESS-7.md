# HARNESS-7: the token report reads a story id whole (25 Dec 2026)

Light lane (a report in the autopilot's own repository: no app code, no buy, sell, size, grade, ledger or access change).
Autopilot session `1225-0116-p3` (Sonnet 5.6). **Accepted without a fresh-session review**, after an Opus check.

## The fault

`token_report.py` had two story patterns. The `--cost` report read the whole id; `--stories` and `--ab` read
HARNESS-UI-1, PORT-UI-1 and UI-1 all as `UI-1`, from phase summary headers and from commit subjects, so their cost and
size were summed into one row.

## The change

One pattern, `STORY`, now the whole-id one, for all three readers (`header_story`, `story_sizes`, `phase_title`);
`WHOLE_ID` is gone. Nothing else reads it (`replay.py` imports only `missing_tools`).

- agent-harness commit `339ae56` (base `e43c69d`; diff sha256 `7edb1c854ee6…`), pushed: `token_report.py`,
  `tests/test_harness7.py`.
- On the real records (read only): the old and new pattern differ on 15 of StockAgent's 1,631 commit subjects and 18 of
  717 session-log headers, each from a cut name to the whole one.

## Tests

- `tests/test_harness7.py`: three invented stories with those names, run through `--stories`. Before the fix: **failed**
  (one `UI-1` row with 6 phases). After: passed.
- The token report's test files: 198 passed, 6 skipped. Whole harness suite: **1,420 passed, 6 skipped** (28 min).
- `autopilot.sh proof` cannot show this one, though the card asks: it counts no file of agent-harness's root as product
  (`0 fix(es) and 0 other change(s)`). The fail-then-pass run above is the evidence.

## Opus check (opus, xhigh; read only)

Verdict: **accept**. Two low findings, neither changed:

1. An id with a digit in a middle part (`HARNESS-UI2-1`) is now read by no report (before: cut short). No such id exists:
   BACKLOG B-354.
2. No test pins a follow-up id under a multi-part name (`PORT-UI-3-W1` counts under `PORT-UI-3`). The pattern is
   unchanged for that case; no test added.

## Seen on the way

The push of `faf433b` (37 commits, 25 Dec 02:03) deployed (Railway `SUCCESS`), CI green, and the live app answered
`push_window.py --live` at 02:36 IST with nothing running.
