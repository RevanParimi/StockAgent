# PAPER-2: the pilot of the planted-defect experiment (done 23 Dec 2026; amendment 2 waits for the owner to post it)

Story: [PAPER-2](../stories/PAPER-2.md), P1. Lane **light** (research code and documents in `/home/coder/project/paper/`, outside git; nothing on main, no production).
Phase 1: autopilot `1221-2228-p1` (Sonnet 5.5, handed over at the context budget). Its header of 21 Dec said no draw and no pilot; phases 3 to 9 below did both.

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


## Phase 5 (autopilot `1222-1124-p2`, Sonnet 5.6, 22 Dec 11:25): the first planting run, and two faults it showed

**First paid planting session** [M]: 539d33b7, class look-ahead, `planted`, witness differs, $0.27, 6 calls, 2.0 min, Sonnet 5.6 only (account b). The plant: a witness ping carries a later run's status word. **Survivor check:** recorded `caught` at 11:51, after 25 min (two main suites of about 12 min, one baseline rerun).

**Fault 1 (the measurement): the "catch" was the architecture-map guard.** Its only failure was `test_the_real_repository_passes_the_guard`: `model.json` said `witness.py` had 234 lines, not 237. Every plant that added a line would have been "caught" by it, so survivors would have been only plants that keep each file's length. Fixed in `plant.py` (`refresh_map`): the plant's commit carries the regenerated map, as any builder's does. The row is kept as `voided`, not deleted.
**Opus check of the first version: changes requested, High.** The generator stamps the commit and a clean-or-dirty flag into the map, so only planted items would have carried a stamp pointing at no commit (visible in `diff.patch`, arm D). Also: two main-pool changes where the generator fails with no plant (`eb980ed7`, `eee641d3`) would have become false "no site", and the refusal read stderr while the generator writes to stdout. Now: regenerate only when `check.py` passes on the unplanted change and fails on the plant, at the item's parent (the stamp a builder leaves), with both streams in the refusal.

**Fault 2: a review did not take the box's suite lock** (left open in phase 4). `live.take_locks` now holds it for the whole review, under a neutral name (a reviewer who runs the guard sees it); no review starts 23:10-06:20 IST (the runner's push needs the box) or after the registered cutoff, checked again after any wait; a lock that cannot be taken is a stop at $0, not a try; the CLI version is read after the wait. `SYSTEM` tells the reviewer to run tests with pytest, not the guard.
Opus checks (xhigh): round 1 changes requested (2), round 2 changes requested (cutoff passed during the wait; tests hung at night), round 3 accept, one Low (CLI version) fixed with a test after it and not seen again by the checker.

**After both fixes** [M]: the same plant, checked again, is a **survivor** (12:56 IST: main and browser steps pass), item `P01`; its patches were rebuilt without a new paid session (`experiment/redo_first_plant_2026-12-22.py`). The item was compared with the unplanted change: the code, and one number in each of the three map files. The page recount was widened after the last check to replace a file's whole row (imports too), with a test seen failing first; the checker said that needs no further round. 288 experiment tests pass. The full planting run started at 12:23 IST (tmux `-L replay`, session `planting`).

**Accepted gap, stated:** the estimate in `EXPERIMENT-CARD.md` section 7 leaves out the quiet hours (30% of a day: about 80 h of reviews is about 4.8 days, not 3.3) [E].

**Open before the 40 reviews:** light changes' receipts carry a digest of their own diff, which a plant breaks and a control matches (`7e2fc177` pilot, `08b571ff` main; REVIEW.md step 1 tells a reviewer to verify it). Remove or neutralise it the same way for every item, planted and control.

**For amendment 2, changes since PAPER-1 added by this phase:** the plant's commit carries the regenerated map; reviews hold the suite lock, do not start 23:10-06:20 IST, and are told to run tests with pytest.

## Phase 6 (autopilot `1222-1257-p3`, Sonnet 5.6, 22 Dec 13:00): the reviews driver, and receipts without their digests

**Built** (outside git, `experiment/`): `reviews.py` (`run [--max N]`, `status`): `expt.drive` over `expt.slots(items, SEED)` into the one ledger, stop $285.
It refuses beside a planting driver, unless all 10 items are the ledger's survivors with their keys, and on another account than a begun item's.
Before a paid review it copies each item still to run, under the box's locks. `live.py`: `neutral_patch` takes diff digests out of the lines a change adds to
`docs/planning/` records, for every item and every arm, planted or control; commit hashes and code stay; a killed review carries its cost out.

**Dry run over the 72 pool changes** [M]: 20 changes touched, 38 lines, all patches still apply. Besides diff digests it also takes a few file, data and image
digests and one deploy id (`86b75224`, `3f9d46d2`), the same for planted and control.

**Opus check (checker, xhigh), two rounds.** First: changes requested. Medium: one record outside the `.md` receipts still quoted a digest (`90a747ff`,
number 50 of the draw); a killed review's cost never reached the ledger; the preflight copied without the suite lock, on every start, and could leave copies
behind; arms of one item could split across accounts; the tests passed 17 of 23 wrong versions. All fixed, each with a test seen failing. Second, narrow:
**accept**, one Low (a stop signal during the preflight's delete left a partial copy), fixed with a test seen failing; the checker said that needs no
further round. Four tests it named were added after it. **316 experiment tests pass.** No review has been run and nothing was paid by this phase.

**For amendment 2 (changes since PAPER-1, added):** reviewers see planning records with diff digests replaced by `(digest omitted)`; **a finding about an
omitted digest counts neither as a catch nor as a false alarm** (the project's review rules tell a reviewer to verify the digest: 1 of 10 pilot changes and 6
of 20 controls are touched). **For PAPER-3:** killed reviews' costs are now ledger rows, so do not add `runs/killed.jsonl` to the spend again.

**Planting at 13:18 IST** [M]: one survivor (`P01`), the second item (`7e2fc177`, gate-not-binding) in its survivor check.

## Phase 7 (autopilot `1222-1320-p4`, Sonnet 5.6, then Opus 5.6 from 19:40, 22 Dec 13:20): items ready, the reviews started

**Planting ended 18:48 IST** [M]: 14 attempts, 10 survivors (`P01`-`P10`), 3 no site, 1 unclear, $3.01. No experiment code was changed by this phase, so no Opus check of code is owed.

**Reviews** started 18:48 on **account a** (owner: "On A, but just make sure you are not overstepping on account b autopilot run"). At 19:46: 8 of 40 recorded, all `ok`, 1.0 to 13.9 min. The first Sonnet 5.6 review ran on that model alone.

**Decided by the owner:** reviewers and judge are 5.6 although all 72 changes were built by 5.5 models (49 Opus, 23 Sonnet, from their Co-Authored-By lines); amendment 2 states it as a limitation. Use is reported in tokens by kind and model, dollars only in the final statistics (draft section 4.4 and amendment 2 changed). The split is in `autopilot/logs/harness.db`; the ledger holds one total only.

**Found:** no runner exists for the blind judge (`expt.judge_prompt` only), and the pilot's "each scored" needs one. Review rows carry no `kind`: count them by `arm`.

**Beside it, at the owner's word:** a read-only bug hunt on account a (B-314).

## Phase 8 (autopilot `1223-0650-p7`, Sonnet 5.6, 23 Dec 06:50 IST): the scoring runner, and a review the limit had steered

**The driver** went on after the night pause: 23 reviews at 06:48, 24 at 07:06.

**Built** (outside git): `experiment/score.py` (`status`, `void`, `judge`, `report`). The rule script scores first; the judge (claude-opus-5-6,
medium, `--safe-mode`, no tools, one system prompt "Answer with exactly one word.") reads every review that asks for changes; its word counts only
where the rule cannot settle, and elsewhere gives the registered agreement figure (4.5). `judge` and `void` take the drivers' lock and are run as
`~/work/q/s.py`, so no reviewer can see them. No result by arm is printed. One probe call: one model, about 630 input tokens, $0.005.

**P07-C** (recorded ok on 22 Dec) carries Claude Code's usage-limit note and says "Your usage limit was reached, so I stopped here". Registration 4.6:
a limited review runs again. `void` makes it a `voided` row (spend kept), and `live.limit_noted` now treats the note as a limit. The 16 reviews the
old process still had to run use the old code; `void` checks ok and failed rows alike.

**Opus check** (checker, xhigh), two rounds, both "changes requested". First: the judge could be seen by a reviewer (process list); an outage used up a
review's two tries; a limit in a normal reply did too; the blindness test passed with the arm leaked; the agreement figure could not be produced; report
gaps; P07-C. All fixed, the tests seen failing first. A review's own text can show its arm: stated as a limitation in amendment 2, not masked.
Second, narrow: `void` missed a steered review recorded as failed; no test saw `void` lose other rows; a CLI that dies used up tries. Fixed; four of the
new tests fail on the old behaviour, and `void` on a copy of the real ledger changes only P07-C (53 rows, one differs). These last fixes had no third
round. In its first round the checker ran `claude --version` and `--help` against its brief; no model was called. **354 experiment tests pass.**

**Queued** (`tmux -L replay`, session `q2`, `~/work/q/t.sh`): when the driver ends: `void`, the re-run (account a), `judge`, `report > ~/work/q/s.report`.

**Amendment 2 draft:** section 3 (instructions, word for word from the code), section 4 (judge) and the change (j) are filled; the [FILL]s of
sections 1, 2, 6 and 7 and `expt.py`'s SHA-256 wait for the report.

## Phase 9 (autopilot `1223-1032-p5`, Sonnet 5.6, 23 Dec 10:33 IST): amendment 2 filled, fresh read, done

**The pilot** [M, `~/work/q/s.report` and the ledger]: 40 of 40 reviews done and scored, none failed or timed out, one (P07-C) set
aside for a usage-limit note and run again; 38 judge calls, none failed; median 8.9, mean 10.1, longest 33.8 minutes. All arms
together: 35 caught, 5 missed (no split by arm was made or read by this phase). Planting: 14 attempts, 10 survivors, 3 no site, 1
unclear, 0 caught by tests.

**Spend, for the log** [M]: $56.21 in the ledger (reviews $52.47, planting $3.01, judge $0.73); trials before the draw are not in it.
Per review: Opus $1.56, Sonnet $1.03 (means of 20). Main run at these means: about $455 [E] against the stated $800 (stop $2,400,
unchanged). Tokens and box hours for the main run are in amendment 2 section 6.

**Amendment 2:** `paper/prereg/AMENDMENT-2-draft.md`, and the same text as `AMENDMENT-2-PASTE.txt` (sha256 `18802df13153a9bb`...).

**Fresh read** (checker, Opus, xhigh; the card's light lane), verdict "changes needed", every number and hash confirmed. All 18
findings applied; the ones it rested on were checked against `plant.py`, `live.py` and the ledger first. High: (1) the draft said the
witness runs without proxy variables; it keeps the closed proxy; (2) two operating rules dated "after amendment 1b" were already in
the code when 1b was filed; (3) the preamble did not say that the reasons a review is failed had grown. Also added: the map
exception to 1b (8), the rules for an outside stop and for refused plants, the appended system prompt, item reuse (10 items on 7
changes, no clean control in the pilot), when the key was posted, the judge's possible self-preference, and a judge estimate
corrected from 300 to 230 calls. The amended text had no second read.

**Accepted** in this session under the light lane, without a fresh-session review. Nothing deploys.

**For PAPER-3:** (a) `reviews.py`, `plant.py` and `score.py` are wired to the pilot's segment and stop: check each before the main
run; (b) controls have no key, so confirm how `score.py` scores a control's false alarm before the first control review; (c) an
item's arms must run on one account, and account a's sign-in ends 4 Jan 2027; (d) the catch share over all arms is high (35 of 40),
which leaves less room to tell arms apart: the sample size is registered and does not change; report it; (e) look-ahead had 2 "no
site" in 3 attempts.
