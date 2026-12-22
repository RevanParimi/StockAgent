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

## Phase 3 (autopilot `1222-0856-p10`, Sonnet 5.6, 22 Dec): third check, fixes, the marker and the draw

**Third narrow Opus check (checker, xhigh)** of `harden`, `run_review`'s limit rule, SIGINT and the new tests: no High. Fixed, each with a test seen failing first: (M1) a review another model ran was `ok`: the session now gets the full ID (`claude-opus-5-6` or `claude-sonnet-5-6`) and fails unless only it ran, with nothing unpriced; (M2) an unreadable cost read as "nothing paid" made a free stop, repeated for ever; (M3) a paid API failure never counted as a try: every second one on a slot is now a failed try (`runs/api_failures.jsonl`); (L2) CLI version and folder in the ledger row; (L3) `Workflow` denied; (L4) a transcript with no tool list is not clean; plus tests for mutations that survived.
**Fourth narrow check** of that diff: accept, one Medium (both tries of a slot gone in one outage) and three Lows (two untested lines; an unreadable cost on a stop counted $0): all fixed with tests; **the checker accepted the final diff.** 183 tests green.
Left open: L1 (run `item_copy` on all 10 items before the drive; a patch that never applies would read as a stop), L5, L6 (`killed.jsonl` outside the spend stop); a reviewer that starts a subagent on another model fails M1 after being paid for.

**Trials on CLI 2.1.354, Opus 5.6** [M]: arm A $0.73, 7 calls, 5.9 min with setup; arm D $0.58, 6 calls, 0.7 min. Both "changes requested", `reachable` empty, nothing outside the copy, only `claude-opus-5-6` ran. No Sonnet 5.6 review has run yet.

**Draw** [M]: the regenerated pool list is byte for byte the filed one (72 changes, `502c23dc...`); `expt.py` and `lanes.json` match their filed hashes; the seed is the SHA-256 of the registered PDF (`047120d1...aeb96`). `AMENDMENT-1-FILED` created; `experiment/draw.json` holds 10 pilot changes, 20 controls, 42 left. Pilot: `539d33b7 7e2fc177 e6539794 38eab508 b6744a60 8ef6c9b2 90344418 2455495b 0ef12853 407d8e54`; class cycle: look-ahead, gate-not-binding, swallowed-error, stale-price, boundary-unit, wrong-instrument.

**For the planting step (not written yet):** `b6744a60` and `2455495b` predate the guarded suite; most others' own guard has `--only` but not today's box-wide lock constant. So the driver must hold the box's suite lock itself (or run today's guard on the copy), and no survivor suite may overlap the runner's pre-push suite (00:10-06:20 IST).

## Phase 4 (autopilot `1222-1100-p1`, Sonnet 5.6, 22 Dec 11:00): the planting driver

**Built** (outside git): `experiment/plant.py` with `tests/test_plant.py`; `live.session` takes `effort`, `done`, `nudge` (defaults unchanged). One attempt: a Sonnet 5.6 session at high effort commits one defect of the drawn class on the change and writes a key and a witness; `validate_plant`, the witness with and without the plant, then both suite steps offline; all state in `ledger.jsonl`. No paid call, no plant, no suite of a plant yet.

**Smoke** (free, real pool commits b6744a60 and 539d33b7): copy, own venv, the guard (today's guard for the copy that predates it) and the offline environment work. With proxy variables, SA-042's own network test fails at baseline, so **suites get none** (the repository's `tests/hermetic.py` blocks the net); a witness gets a closed proxy.

**Opus check (checker, xhigh), two rounds.** First: not to be run; 2 High (captured log lines read as test ids turned a caught plant into "unclear"; "caught" recorded without the repeat amendment 1b (5) requires), 8 Medium (harness failures counted as "no site"; a box stop became "unclear" for ever; a stop signal left a suite running without the lock and lost a session's spend; two drivers could plant one slot; sessions beside a suite or a push; a random hash seed let a no-effect plant pass the witness; a backticked end word was missed), 6 Low. All fixed. Second, of the fix diff: **accept**, the first paid session may start; 300 random crash histories gave the same outcomes and spend.
**My mistake, found while writing this:** the edit that added the tests for findings 3, 5, 6, 7 and several Lows was silently skipped, and the second round was told they existed. Added after it (tests only, `plant.py` unchanged since that check, sha256 `bb00a9e02d0c949b…`): **258 tests pass**; on the code before the fixes they fail (33 failures in `test_plant.py`, then the last three separately), and the key-function check was proven by removing it. These added tests were not seen by the checker.

**Open, all Low:** a signal during a session's cleanup still loses its spend and plant (stop the driver with one signal only); a session does not re-read the clock after waiting for its locks (a late start can delay a push); `NO SITE - why` with a dash is not read (costs a nudge); `live.run_review` does not take the suite lock: **fix before the 40 reviews**.

**For amendment 2 (changes since PAPER-1):** witness before the suites; suites without proxy variables, with an empty HOME; a harness failure is its own outcome `failed`; sessions start 06:20-23:00 IST, checks 06:20-20:30; 38eab508 (PORT-UI-2) has no card, its commit subject is used. For PAPER-3: d82cd537 is in the pool and edits the test guard itself.

