# PR-024: fresh-session review

**Verdict: accepted at `ae91d96f` (`story/PR-024`), on one condition: the full suite passes on that commit** (it runs in its clean
copy since 29 Dec; `autopilot.sh suite result ae91d96f8f0536ce27aca52a0e97aeac99729b0f` says). Not merged yet. Fresh session, not a
builder (p29 to p32 were): autopilot `1229-1627-p6`, Opus 5.6 at xhigh, 29 Dec 2026. `1229-1621-p5`, not a builder either, merged main in
and left four leads; this session read the whole diff again and tested them. Lane: decision path, shadow only.

## Input

`git diff main...story/PR-024`, 27 files. Digest of `git diff main story/PR-024 -- core config.yaml scripts tests | sha256sum`:
`e217ea0906e1c4389703bbb5b54d8015d8d6832eaa2921198b4811ab6d7507ac` (worked out again, the same). Read with it: the bundle's text and caps, the
writers of the filings, bulk deals, ratios and fundamentals, the orchestrator's bundle (reset for every stock), the shelf's own test,
the report's schema (no text field of the first pass is left out) and the audit's helpers.

## Contract, and what was traced

- **Nothing moves a buy, a size or the shelf.** The challenge runs after the dives are recorded, shelved and paper-reviewed, on text copied
  at the dive. Only `challenges.jsonl`, the run's summary and the audit report hold the lowered conviction.
- **Nothing later than the dive** is in the evidence: it is the text the first pass read, never fetched again.
- **From NSE's rows to the result** (the product's own formatter): "Resignation of Statutory Auditor" counts, "Dividend - Rs 12 Per Share"
  counts by its 12; a filing cut by the section's or the bundle's cap is `no_evidence`.
- **The model cannot set the effect:** its own `result`, `challenged` or conviction in the answer is ignored; 8 odd objections and 7
  unreadable answers never count and never raise.
- **Which dives:** on 600 random dives, those asked are exactly those the real shelf adds with its caps off and the gate enforced, as
  production runs it. In `record` mode the shelf also takes abstained dives; these are not challenged.
- **The rule on the grades,** written again from its words by the reviewer: the same answer, day and number of looks on 400 random sets,
  with all four answers seen.
- A first pass that says more never turns a `used` objection into one that counts (300 random texts, 3 quotes each).

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Low, new | A price or a broker's target in the company's **news** counts as a hard fact ("shares fell 8% this week", "target cut to Rs 380"), while the module's text says prices do not. It can only push up the share challenged | B-402 |
| Low, new | NSE's time stamp is read as numbers. If the model gives "18:31:02" as the figure, 18 is the number, and a filing the first pass did use then counts | B-402 |
| Low, new | The scores in `conflicts_resolved` ("risk(0.41)") are read as the first pass's figures, so a reported 0 or 1 is always `used` | B-402 |

None is medium: nothing acts on the record, each row keeps the quotes and the first pass's text, so the rule can be worked out again, and
`PR-024-W1` reads the share challenged after the first run. How often the rule fires is **not measured** (the receipt says so too).

## Commands and results (a detached worktree at `ae91d96f`; scripts and output: `analysis_data/pr024/rev/`)

- The story's file and the push window's: 141 passed. The reviewer's own: 34 passed.
- Every unit test that names discovery, the audit, the milestones or the weekly job, except `ops/` and browser files: 4,784 passed.
- 29 planted faults: 28 caught by the story's own file. The last changes nothing: a brief that fails is caught again by the dive's own
  loop, after the dive is kept.
- `autopilot.sh proof main..story/PR-024`: "proven PR-024: fails without the change (1 error), passes with it (141 passed)"; 0 not proven.
- **Not finished:** the full suite (the condition). Not exercised: a real model call; production was not read.

## Acceptance

- An objection with no evidence reference has no effect: met. The challenger sees nothing dated after the dive: met.
- The same dive challenged twice gives one stored result: met. "No difference" after 100: written as the rule, met; the grades come later.
- Living documents: AGENTIC_DESIGN, TECHNICAL_DESIGN sections 7 and 8, M6, M11, the runbook, testing case 06-AD: read, they describe this code.

## At the merge (the session that takes it up)

1. The suite passed, and `git diff --name-only ae91d96f...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists nothing.
2. Merge `--no-ff`; B-402 is already in BACKLOG. `/home/coder/project/CLAUDE.md` section 3, Saturday: 14:50 becomes 15:00, and "(14:10 again
   once PR-025-W1 is read)" becomes 14:40 (12:30 plus 130 minutes; check it with `push_window.py`).
3. Status `done`, `production_verification` pending on `PR-024-W1` (its rows are on the branch); delete the resume file; archive the entry.
4. It has to be live before the discovery run of Sat 2 Jan 2027, 12:30, for the watch's first read on 3 Jan; else move the watch's dates.

## Merged (autopilot `1229-2328-p1`, Opus 5.6, 29 Dec 2026, 23:32 IST)

- **The condition is met:** `autopilot.sh suite result ae91d96f…`: passed, 12,835 (5 skipped, 1 xfailed) and 59 browser tests, 17:16 to 17:51 IST.
- **Main's code had not moved** since `ae91d96f` (step 1's command lists nothing); the digest under "Input" worked out again, the same.
- Merged `--no-ff` as `0165e3e5`. Its code, settings and tests are those of `ae91d96f`; only planning documents differ.
- `push_window.py` for Sat 2 Jan: closed at 14:50, open from 15:00; at 130 minutes it opens at 14:40. CLAUDE.md section 3 says so now.
- **Not live yet:** the runner pushes it in a job-free window, after a full suite on the commit it pushes. Then `PR-024-W1`.
