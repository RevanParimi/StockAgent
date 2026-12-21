# PAPER-2: the pilot of the planted-defect experiment (in progress)

Story: [PAPER-2](../stories/PAPER-2.md), P1. Lane **light** (research code and documents in `/home/coder/project/paper/`, outside git; nothing on main, no production).
Phase 1: autopilot `1221-2228-p1` (Sonnet 5.5, handed over at the context budget). Resume: [PAPER-2-resume.md](PAPER-2-resume.md). Not finished: no draw, no pilot.

## What I read (read only, 21 Dec 22:30 IST) [M]
OSF's API for https://osf.io/mdsz8/: three schema responses. Version 3 (approved 21 Dec 16:54 UTC) adds an "Amendment 1" paragraph that fixes **the seed only**
(SHA-256 of the registered PDF, `047120d1...aeb96`). The pool definition, the reuse rule, the operating stops and the hashes of `expt.py` and the pool list (draft
rules 1-7, PAPER-1) were **not** filed. Version 2 (12 Dec) held a short amendment 1 without the hash. The owner's inbox word set PAPER-2 to todo; `AMENDMENT-1-FILED`
was **not** created, because the card says rules 1-7 are fixed before any draw (one added later is a deviation). `prereg/AMENDMENT-1b-draft.md` (rules 1-7, pool list,
hashes) is ready to file; the pool hash was recomputed, unchanged (`502c23dc...1fe32`, 72 changes).

## What I built (card section 6, step 1)
`experiment/live.py`: one review of (item, arm) in a copy holding the parent plus ONE neutral commit (change and plant as one patch); A/B differ in one sentence;
C uses the other model; D gets a folder with the diff and Read only; the bench's copy, settings, session and cost code reused; its own system prompt and end rule
(`VERDICT:` line). `experiment/netguard.py`: the offline rule (hook, proxy variables for the shell only through a SessionStart hook, transcript scan that voids a review
only if a network command ran, not if the hook refused it). Trial item: bench fault 046-a.
**Live evidence** [M]: a Haiku probe (proxy variables set, `curl` refused by the hook, WebFetch/WebSearch gone from the tool list; outbound tools and `mcp__easel` were still
offered: now denied); trial A (Sonnet reviewer, $0.27, 10 calls, 2.0 min, verdict "changes requested", named the planted fault) and trial D ($0.42, 16 calls, 1.6 min, same).
Trials are in `runs/trials.jsonl`, not counted. First measured cost points for the pilot: $0.3-0.4 and under 2 minutes per Sonnet review of a small change.

## Opus check (checker, xhigh, 21 Dec), 16 findings; findings and state
High: (1) a busy lock or an API failure wrote a failed $2 try; (2) the `calls < 3` floor failed a complete arm-D review. Medium: (3) an Opus `advisor` server tool is offered in
every session; (4) the time limit was never applied; (5) `node -e` reaches the net past hook, proxy and scan; (6) a stop signal in cleanup is lost, a killed review's cost is
dropped; (7) tests mirrored the code (13 of 14 mutations survived). Low: false refusals (npm test), rename patches, a deny-list `reachable`, ReportFindings, unpriced calls,
neutral paths (not done: `ps` shows the driver's command line; give it a neutral path and TMPDIR when the driver is started), lock close, `verdict_text_path` (the code's name is `text_path`).
**Status:** tests for 1-8, 10, 11 (advisor), 12 (ReportFindings), 15, 16 written first: 30 fail on the old code. Fixes in `netguard.py` and in the helpers of `live.py` are applied;
`run_review`'s own rewrite (items 1, 2, 6, 15 and the arm-D floor) is **not yet applied**, so the suite of `test_live.py` is red on those until the next phase finishes it.
The check counts only for the diff it ran on: a second Opus check is owed after the fixes.

## Needs the owner
File amendment 1b (`paper/prereg/AMENDMENT-1b-draft.md`, pool list `pool-list-2026-12-21.txt`); say if you disagree with any of the 7 rules. Until then no draw.

## Not done
Draw, planting, survivor checks, the 40 pilot reviews, amendment 2, spend and minutes per review for the pilot (card "Done when" 1-4).
Accepted without a fresh-session review once it is finished (light lane); nothing is deployed. Base revision: `e70509a4`.
