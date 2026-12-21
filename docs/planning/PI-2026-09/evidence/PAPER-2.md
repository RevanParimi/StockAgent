# PAPER-2: the pilot of the planted-defect experiment (in progress; the live review code is finished, the draw waits for the owner)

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
**Status (phase 2, `1221-2312-p2`, Sonnet 5.5):** `run_review` finished: the lock is taken before the try (a busy lock is a stop at $0), cleanup runs with stop signals held then acted on,
a killed review leaves `{item, arm, usd, folder}` in `runs/killed.jsonl`, floor `calls < 1`, advisor use or a reachable tool fails the review, an API failure, usage limit, or a crash/stall
before any model call is a stop (not a try). One stale assertion fixed (the deny list's order). 149 tests, all green.

## Second Opus check (checker, xhigh, 21 Dec evening): findings and what I did
High: (1) **git over SSH** (the owner's key) reached the net past hook, proxy and scan: fixed, `GIT_ALLOW_PROTOCOL=file GIT_SSH_COMMAND=false` in the shell's environment (test first).
Medium: (2) raw sockets (`import os, socket`, perl, openssl, node `net`) pass the regex layers: **not fixed**, a regex is never complete; the paper describes the offline rule as
layered and best effort, the proxy and the hook as its walls, and the scan voids a review only for the commands it knows. (3) 17 of 26 mutations survived: added tests of a real SIGTERM
in cleanup, of `session`'s mapping (limit, failure, stalled with limit text), and the wiring. (4) a harness fault before any model call (tmux, copy) was a failed $2 try: now a stop, with its reason.
Low: (5) the stop's message says why (was always "usage limit"); (8) SIGINT is now held like SIGTERM; (9) `row['tools']` not added (`reachable` lists the tools that reach out);
(7) `killed.jsonl` is not read by the ledger yet (known gap, PAPER-3 to wire before the 80 reviews; the pilot is run by hand-watched phases); (6, 11, 12) left as noted.
(10) **the two trials were stale: a live trial showed the advisor tool still offered** after `--disallowedTools advisor`, and a lowercase deny rule in `settings.json` opened an unanswered
"Settings Warning" dialog (the session never started). Fixed: the advisor is switched off by `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1` (settings `env` and the start script), the settings deny list holds only
names Claude accepts. Trials after it: A $0.29, 2.7 min, D $0.14, 1.0 min, both "changes requested", `reachable` empty, no reason (spent about $1.0 with the two voided runs).
**Owed:** the Opus check counts only for the diff it ran on; a third, narrow check (the fixes above: `harden`, `run_review` limit rule, SIGINT, the new tests) runs before the pilot starts.

## Needs the owner
File amendment 1b (`paper/prereg/AMENDMENT-1b-draft.md`, pool list `pool-list-2026-12-21.txt`); say if you disagree with any of the 7 rules. Until then no draw.

## Not done
Draw, planting, survivor checks, the 40 pilot reviews, amendment 2, spend and minutes per review for the pilot (card "Done when" 1-4).
Accepted without a fresh-session review once it is finished (light lane); nothing is deployed. Base revision: `e70509a4`.
