# FIX-099: fresh review. Verdict: ACCEPTED at `e4891703`

31 Dec 2026, autopilot 1231-1046-p9, Opus 5.6. **Fresh session:** it built nothing of FIX-099 (a cloud session did).
**Reviewed:** `git diff 04907ed5 e4891703` (21 files; sha256 `0a0ca7ed...0f5846a`): code, tests and documents read whole, the two generated
map files by their guard, in a detached worktree, with the card and every reader of a thesis review. Nothing was merged, fixed or committed
on the branch. The full suite and `proof` here belong to the merge.

## The card, point by point

| Done when | Verdict | Shown by |
|---|---|---|
| A test that fails first: a long answer is read whole, a cut one is no review and never "intact" | met | on the old code 16 of the 18 new tests fail; an answer cut at any character reads as no review |
| The warning logs a length, not the model's text | met | read in the code and tested through the backlog's own `normalize`; a fault that puts the text back is caught |
| A week of `llm_calls` holds no call at the cap | open | merge and deploy |

## What was checked independently

- **1,500 tokens is enough.** Production, 35 days, 631 calls (counts only): the median answer is 259 tokens, a quarter are over 284, and 93
  stop at 300. The builder could not read this. At the median 78 tokens a second, a full 1,500 takes about 19 s of the 60 s limit.
- **A whole answer acts as before.** 735 made-up answers through the old and the new reader: wherever the old one gave a review
  and the answer holds a verdict, the new one gives the same. The rest are no review; before, they were "intact".
- **What the lost answers cost.** December's 46 live logs: 363 reviews, 34 of them lost. **All 329 that were read cut confidence** (0.85: 122,
  0.7: 111, 0.5: 96), so each lost one most likely hid a cut, and about 3 in 10 a re-forecast.
- **The advisor** (the builder's first question): right. It keeps the last review that was read; in December 12 of the 34 lost ones had
  hidden an earlier "not intact". Under the live rule (`evidence`) that reaches only the tax wait of a TRIM at 10 to 12 months; under `legacy`
  it would sell (traced with the real store and `build_signals`).
- **More reviews act** (the second question): intended. Expect one or two more cuts a trading day. Re-forecasts stay at two a month a stock; 25
  of 46 stocks had used both in December.
- **No mark for "not read" on the entry** (the third question): acceptable. The failed `llm_calls` row and the null line in
  `thesis_calls.jsonl` tell the two apart.

## Findings: none critical, high or medium

| # | Severity | Where | What happens |
|---|---|---|---|
| F1 | low, document, new | `docs/RL_DESIGN.md:1152` | The table still says "Intact thesis on failure", against section 16 and the code. Should read "No review on failure". **Fix it in the merge** |
| F2 | nit, new | `thesis_reviewer.py:159`, read at `:335` | A multiplier of 400 digits raises OverflowError before the call is recorded: still no review, but no `llm_calls` row. Reproduced; never seen |
| F3 | nit, older | `thesis_reviewer.py:164` | `"thesis_intact": "false"` (a string) reads as true. Same as before the story; not known to happen |
| F4 | nit, older | `thesis_reviewer.py:33-35` | The cost note says about 80 tokens and 1 to 3 reviews a month; production has 259 and about 21 calls a day |

F2 to F4 are BACKLOG B-417, with one question this story did not make: the reviewer never answered 1.0 in December, so every big miss cuts
confidence, also where it says "intact" (177 of the 329).

## For the merge

1. Merging into main at `489f28d9` clashes only in the three generated files (`TREES.md`, `atlas.html`, `model.json`): take either side, run
   `generate.py`, build the Atlas again. FIX-104 clashes in the same three. Then the full suite and `proof` on the merged commit.
2. F1 is one table cell and needs no new review. A change to the code does.
3. Records: B-133 closed; a watch in STATE and `config/milestones.yaml`: for a week after the deploy, no `thesis_reviewer` row with
   `output_tokens >= 1500` and none of class `invalid_output` (M4 section 8, command 3, counts 30 days: count from the deploy instead).
4. The receipt leaves out the last commit's guard and suite counts ("in the session's report"): copy them in, or use the merge's own.

## Commands and results

Python 3.13, this box, 31 Dec 10:46 to 10:55 IST, no other suite running:

- the six changed test files: 139 passed; the new file on the old product file: 16 failed, 2 passed;
- 19 older test files that use the reviewer, the advisor or the daily review: 658 passed;
- on a scratch merge with main `489f28d9`: 261 passed;
- my own 7 checks: 5 that must hold passed; 2 were F2, confirmed;
- nine faults planted (cap back to 300, a cut or failed call read as intact, no verdict accepted, the text in the warning, an unread call
  counted as good, no telemetry line, asked twice, the multiplier dropped): all caught;
- CI's eight guards: all pass.

**Not run here:** the full suite, `proof`, the browser and Atlas tests. Production was only read (four counts, at the owner's standing word,
CLAUDE.md section 9).
