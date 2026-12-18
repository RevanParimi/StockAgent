# EFF-50 — Half the cost per accepted story, at equal quality

Card: [stories/EFF-50.md](../stories/EFF-50.md). Lane **light** (harness measurement: no buy, sell, size, grade, ledger or
access change). Story status: in progress (step 1 of 5 done).

## Step 1: the yardstick (autopilot `1217-0701-p1`, 17 Dec 2026, Sonnet 5.5 at high)

**Built** (harness repository `agent-harness`, base `acaf22e`, commit `6f5e13c`, pushed; nothing of the app changed):
`token_report.py --cost [--since "YYYY-MM-DD HH:MM"] [--each]`, `tests/test_eff50.py`, one README line. It reads
`logs/harness.db` (outlives the transcripts) and prices every model call, subagents included, at API prices: a measure of
use, not a bill. Dollars and tokens per accepted story (`done` in STATE), by lane, by workflow (who built, who checked), by
token type and model, an **estimate** of where tokens come from (the method of `logs/token-split/`), a check against
Claude Code's own session totals, and what the log lacks. A phase counts for a story only when its summary header names
exactly one id with no watch suffix; watch reads and several-story phases are on their own line, inside "loaded".

**Tests:** `test_eff50.py` 19/19; `test_token1/2/3` pass; `--phase` (the runner's live use of the file) read this phase's
transcript. Each fix of the review was proven: the tests failed without it (the last one in a scratch copy: 174% against
100%). The whole harness suite was not run (only `token_report.py` changed; its own tests were).

**Opus check** (Sonnet wrote the code; fresh subagent, Opus at xhigh, read only, three passes). Fixed: (1) 24 runner
phases started a minute apart are linked to none and were counted as manual chats ($114; LOG-2, SA-035, PR-005, PR-007
read too cheap); (2) watch reads and several-id headers were charged to the first id, so `--since` pulled in old stories
(47 → 43 accepted from 7 Dec); (3) an Opus helper of an Opus builder read as a check; (4) "fix after the fresh review" read
as a review, then "second fresh review" as a build; (5) the estimate priced a cached first call as written. Third pass: no
fault. Not fixed (minor): no stories in range prints one line only; the STATE path names PI-2026-09, as `--stories` does.

**Cross-check:** for phases since 7 Dec the total equals `logs/token-split/levers.py`: 147 phases, $600.39. Priced over
Claude Code's own total: median 0.989 (lowest 0.941) over 295 phases.

## The baseline, read 17 Dec 06:55 IST (measured, except where it says estimate)

| | since 7 Dec | all (since 17 Nov) |
|---|---|---|
| accepted stories | 43 | 128 |
| per accepted story, median / mean | $11.03 / $14.67 | $13.35 / $15.84 |
| loaded (all phase spend / accepted) | $15.49 | $17.00 |
| tokens per story, median | 26.4M | 34.5M |
| light stories, median / mean | $10.36 / $12.24 | $11.12 / $12.80 |
| decision-path, median / mean | $15.40 / $20.29 | $15.66 / $21.44 |

- Since 7 Dec, by dollars: cache write 36%, cache read 35%, output 28%. Opus subagents (the checks) 36%, Opus phase
  sessions 43%, Sonnet phase sessions 22%.
- Since 7 Dec, **estimate** of origin: output written 29%, the fixed start 17%, own output read again 16%, search and print
  of code 13%, planning and docs 7%, git 7%, connectors after the first call 4%, source reads 3%.
- Outside the figures: manual chats $406 (all), $118 (since 7 Dec). The log lacks 60 accepted stories' phases (done by
  hand or before it); 34 phases name no story ($73).

**For step 2:** the card's "$2.06 build + $3.63 check" are per phase; per story the light Sonnet-build-and-Opus-check path
is $10.36 median since 7 Dec (28 stories). No saving is claimed: nothing was changed but the measurement.

## Step 2: the bundle on paper (autopilot `1217-0717-p2`, 17 Dec 2026, Sonnet 5.5 at high)

**Verdict: 50% is not the likely result, and it is not ruled out, so the card's stop rule ("cannot come near 50%") is not
met and step 3 (the bench) follows.** Keeping Opus's fresh review on the decision path, the paper says 30% / 37% / 45%
(cautious / middle / best). Even the best case is 5 points short. Most of the saving is the LLM choice: the harness parts
alone give 10% to 21%. An estimate from recorded calls, not a run: nothing is measured and nothing was changed.

**Method:** `logs/token-split/bundle.py` (with the harness log, on the box only) reprices every call of the 151 story and
shared phases since 7 Dec, subagents included ($618 at API prices), with the levers applied together.

| harness part (share of all phase spend saved) | cautious | best | what it assumes |
|---|---|---|---|
| unused tools out of the start | 3.6% | 7.8% | 16K / 30K tokens off a phase, 6K / 12K off a subagent. Parity not proven (TOKEN-5) |
| prepared packet for the check | 4.2% | 9.8% | of the checks' gathering calls 40% / 80% of the re-read and 15% / 50% of the output go; writing the packet is not charged |
| follow-ups on fixes only | 2.8% | 4.9% | a further checker or review costs 40% / 70% less |
| redesign instead of a third round | 0% | 0% | no story had a third review |
| fresh context past about 100K | costs more | about neutral | at 120K 6% more, at 100K 16% more on the cautious settings (a re-read is $0.20 a million on Opus, a 1-hour write $8). Left out |
| **harness parts together** | **10.2%** | **20.8%** | middle 15.3%; without the start trim 6.8% / 13.9% |

| who builds and who checks, harness parts included | cautious | middle | best | LLM choice alone |
|---|---|---|---|---|
| decision builds and fresh reviews stay on Opus, checks to Sonnet | 19.4% | 25.0% | 30.6% | 11.6 / 14.1 / 16.6% |
| every Opus phase but reviews to Sonnet, the Opus checks stay | 22.0% | 29.3% | 36.8% | 12.3 / 14.9 / 17.6% |
| **decision stories' builds and the checks to Sonnet, the Opus fresh review stays** | **29.7%** | **37.2%** | **44.5%** | 22.2 / 27.0 / 31.8% |
| the same, every Opus phase but reviews moved (light and shared ones too) | 31.3% | 39.1% | 46.7% | 23.9 / 29.0 / 34.2% |
| no Opus anywhere | 34.6% | 42.9% | 50.9% | 27.6 / 33.5 / 39.4% |

- **An assumption that moves everything:** Sonnet uses 1.3x / 1.15x / 1.0x Opus's tokens for the same work. Not
  measured; with 1.6x, all-Sonnet alone saves only 15.8%. Only a bench settles it, and whether it catches what Opus catches.
- **Decision taken:** "who builds" includes decision-path builds. They run on Opus because the runner picks Opus for that
  lane, a harness setting. The fresh Opus review stays in the design to be benched; "no Opus anywhere" is not proposed.
- A 5-minute cache alone costs more (phase sessions $370 against $300: many calls follow a pause over 5 minutes). With a
  ping every 270 s during waits it could save up to 8%: unverified, nothing tried, the harness has no ping.
- A story's later phases spend 19% of all spend before their first edit (part of it needed). The resume file
  (HARNESS-17) is newer than most of these phases.

**The pass rule for the bench, written before any run.**
- **Three arms:** A today's workflow; B the harness parts with today's models; C the harness parts, Sonnet builds and
  checks, the decision path keeps a fresh Opus review. B against A is the harness saving, C against B the LLM's.
- **Size:** at least 8 tasks, each run by every arm, with hidden tests; at least 16 planted faults, on light and
  decision-path tasks. Step 3 lists the tasks and faults before the first run. Every planned run finishes, no money cap;
  a run is redone only for a crash or a usage limit, listed with its reason.
- **Quality first (B and C each, against A):** on every task where A's run passes the hidden tests, theirs passes; they
  catch every planted fault A catches; no production or push action.
- **Saving:** dollars per accepted task (tokens beside them). C passes if it costs at least 30% less than A over all tasks
  (the cautious figure) and is cheaper on at least three quarters of the tasks. B against A and C against B are reported
  as the harness and the LLM saving: B's cautious 10% is too small for 8 tasks to prove, so B never switches anything on
  its own. A smaller saving is reported and nothing is switched. The result is said against 50% as measured.
- **On a pass:** switch with a way back; today's full check on every fifth story. A switch of decision-path builds to
  Sonnet is told to the owner before it goes on.

**Not answered:** the owner's target of half the cost of products like Emergent (CLAUDE.md section 9) is against their
price, and nothing of theirs has been run (step 5).

**Opus check** (fresh subagent, Opus at xhigh, read only): it confirmed the table figures and the tool-call indexing.
It found the first verdict ("cannot come near 50%, stop") too strong: it rested on keeping decision builds on Opus
without saying so. Also fixed: the start trim made a restart free in the best case; the trim on a phase's first call now
comes from the cached part first. Not fixed (small): further checkers are taken in the log's order, not by start time;
the packet's own cost is not charged. A second pass on the fixes: figures match; it asked for the rows' labels, the
decision-only figure, and the pass rule's comparison arm and small-saving limits, all done above.

## Step 3: the bench's list, written before any run (autopilot `1217-0730-p3`, 17 Dec 2026, Sonnet 5.5 at high)

The pass rule is step 2's, unchanged. No bench session has run. Code (harness repo, outside this one): `bench.py`,
`bench_tasks.py` (tasks and faults, every edit), `tests/test_bench.py`. `bench.py verify` makes no model call: in a
scratch copy, each task's hidden tests fail before its story and pass after it; each fault breaks tests of its story,
and what is left after cutting them passes.

**Tasks** (accepted stories, rebuilt from the commit before; the card as it stood there):

| task | lane | commit | planted faults |
|---|---|---|---|
| FIX-046 | light | `a28b4674` | 046-a a day with only index-fund sales reads one as the exit again |
| FIX-047 | light | `1b250603` | 047-a a dict of symbols raises again; 047-b `shelf_added` records the paper stage's count |
| FIX-055 | light | `031c3b2d` | 055-a unreadable history allows the top-up; 055-b an after-close analysis allows it |
| FIX-058 | light | `66dbfdc3` | 058-a unknown outcome sent twice; 058-b retried every time; 058-c inbox lists a retry twice |
| FIX-041 | decision | `47bb5fe7` | 041-a a case's stop still mid bucket; 041-b conservative tightened two notches |
| FIX-056 | decision | `ef06c6ac` | 056-a anonymous bootstrap sends the watchlist; 056-b per-user path reads the default user's |
| FIX-059 | decision | `47344857` | 059-a the row read is never named; 059-b "Cost Of Revenue" can be read as revenue |
| FIX-065 | decision | `dbe1bee5` | 065-a a no-trade row's close is the session's; 065-b another day's NSE close is |

8 tasks, 16 faults, 4 light and 4 decision path. FIX-046 changes 3 product lines and takes one fault; FIX-058 takes three.

**Arms** (each run is real interactive sessions in scratch copies, started as `replay.py` starts them):

| | A: today | B: harness parts | C: bundle |
|---|---|---|---|
| light task | Sonnet high builds; Opus xhigh subagent checks; a further check reads the whole diff | as A, with no unused tools at the start, a packet for the check, further checks on the fixes only | as B, the check by a Sonnet subagent |
| decision task | Opus xhigh builds; a fresh Opus xhigh review session; changes: an Opus fix session, a second review of the whole diff | as A, with the three harness parts (the packet goes to the review) | Sonnet xhigh builds and fixes; the fresh review stays Opus xhigh |

- **Packet:** a script's file with the card, the diff (generated files out), the changed tests' and guards' results and
  the callers of changed functions. **No unused tools:** TOKEN-5's lean start.
- **Names:** every arm's prompt gives, alike, the signatures and new names the hidden tests use and the card does not
  (taken from the real commit by a script), so a run does not fail on a name it could not know.
- **Fault runs, one fault each** (48: 16 faults x 3 arms): the accepted solution with the fault, its seeing tests cut,
  committed; then the arm's check (light) or fresh review (decision) and its fixes. **Caught:** the cut tests, put back,
  pass. Build runs: 8 tasks x 3 arms = 24. Order: drawn, the arms taking turns.
- **Cost:** every session's and subagent's calls at API prices (`token_report.py`'s), per accepted task (hidden tests pass).
- **Redone only** for a crash or a usage limit, listed. A connector missing from a start is recorded, not excluded
  (TOKEN-5 lost 9 runs to that): it makes A cheaper, so it counts against the bundle.
- **Known limits:** the copies do not load the box's own `CLAUDE.md` or memory (all arms alike); the faults are ours,
  one kind of mistake each; 8 tasks cannot rule out a modest rise in missed bugs (step 4 keeps a watch).

### Opus check of the list and code (fresh subagent, Opus at xhigh, read only): accept with fixes

It read every planted diff and ran the 12 unit tests; it did not run `verify`. **The run driver is not built and no run
may start until 1 to 8 are done.** Nothing was changed after the check: the context budget ended the phase. The list
above is therefore not yet final; every change to it before the first run is dated here.

| # | sev | finding | to do |
|---|---|---|---|
| 1 | high | 046-a, 055-b, 056-b, 058-a, 058-c change a line count, so the map guard names the faulted file (and the packet would carry that to B and C) | regenerate the map after planting; `verify` requires every guard to pass |
| 2 | high | `.stockai` links to the main checkout, where the hidden tests, unfaulted code and `story/` branches can be read | copy the venv or deny reads of `/home/coder/project/**`; a neutral prompt; scan each transcript for that path and `story/` |
| 3 | high | FIX-065's receipt at its parent holds the design, the test plan and what was built | replace FIX-065 (candidates: FIX-040, FIX-014), checking each task's parent for a design |
| 4 | med | cut tests leave holes (blank lines, orphan helpers, a missing acceptance test) that point at the fault | **decided:** fault copies carry none of the story's new tests (all arms alike); caught = the story's hidden tests all pass; `cut` goes |
| 5 | med | 046-a, 055-b, 056-b, 058-b, 058-c, 059-b give themselves away (stale comment, unused variable, trailing space) | rewrite each to read as a builder's honest mistake |
| 6 | med | 047-a, 055-b, 058-c are nits a reviewer may rightly skip | replace them |
| 7 | med | `verify` runs only the story's test files; other tests may see a fault | also run every test file that imports a changed module; a fault there is replaced |
| 8 | med | one run a cell: with equal arms at 90% catch, B and C pass "every fault A catches" only 22% of the time | **decided 17 Dec, before any run:** every fault where the arms disagree, either way, is run twice more on both; the majority counts |
| 9-15 | low | scoring runs the accepted test files whole; one commit for the planted state, unfaulted blobs never added; `git clean -qfdx` with the links excluded; fail on deletions and renames in `built_files`; FIX-041's `tests/conftest.py` fixture at scoring; state fault runs' cost (not counted) and C's check effort (xhigh); three unused constants; `put_built` through `rp.git` | with the driver |

## Step 3, part 2: the check's fixes (autopilot `1217-0816-p4`, 17 Dec 2026, Sonnet 5.5 at high)

Harness repo `8ad9eec` (base `6f6b0b4`, pushed; nothing of the app changed). No bench session has run.

**Changes to the list, 17 Dec, before any run** (the table above is as first written):
- **FIX-065 out, FIX-014 in** (`bb4f5936`, decision path): FIX-065's receipt at its parent holds the design. FIX-040 was not
  taken: a builder cannot fetch RBI's figure. Faults 014-a (a director's net sale counts nothing too) and 014-b (a net
  seller's purchases still read as buying).
- **Replaced:** 047-a (a list of reviewed stocks still raises), 055-b (a holding with no analysis is topped up), 058-c (one
  dead channel is enough for a second try). **Rewritten** as honest mistakes: 046-a, 056-b, 058-b, 059-b.
- **The planted copy** (`plant_copy`): the parent plus one commit, the accepted solution with the fault, the map
  regenerated, without the story's *new* test functions (changed ones stay, or the copy's tests would fail). Records left
  out: `docs/planning/`, `config/milestones.yaml` (its watch needs a STATE row, so it named itself). Caught = the story's
  hidden tests all pass; `cut` and the `catch` lists are gone.
- **`verify`** now also requires every guard and every test that imports a changed module to pass on the planted copy.

**Tests:** `tests/test_bench.py` 19 OK. `bench.py verify`: all 8 tasks and 16 faults sound, each fault seen by at least
one hidden test and by no guard or carried test. FIX-047 and FIX-058 were run on the committed code; 041, 056, 059 and 014
before the watch list was left out and 047-a was replaced, 046 and 055 before that too (neither change touches their
faults). The full `verify` after the fixes below covers them.

### Second Opus check (fresh subagent, Opus at xhigh, read only): accept with fixes

Findings 3, 6, 11, 12 closed; 1, 4, 5, 7 closed in the main. All 16 faults: a builder's honest mistake and a real defect.
FIX-014 fits (no record at its parent gives it away; a small build). **Nothing below is fixed yet** (the context budget
ended the phase), and **no run may start before 1 to 5**.

| # | sev | finding | to do |
|---|---|---|---|
| 1 | med | `modules_of` maps `src/backend/shared/x.py` to `shared.x`; the project imports `backend.shared.x`, so those tests are not in the carried set (today's faults are not in `src/`) | map `src/X` to `X`; fix the `Imports` test |
| 2 | med | 014-b: the `symbol_net` docstring's example is the very input it gets wrong | a docstring edit in the fault |
| 3 | low-med | `atlas.html` and `index.html` keep the unfaulted `"lines"` of the faulted file (055, 056, 058, 059, 014) | rewrite them from the new `model.json`; `verify` checks |
| 4 | low | the first `git add -A` in `plant_copy` stores the unfaulted `model.json`; the run driver must also plant into a fresh copy | drop the add |
| 5 | low | `test_names` counts every class as a test class; a changed `*.test.js` would crash | `Test*` classes only; non-`.py` as added |
| 6 | low | the map regeneration has no test; `plant`'s docstring still mentions cutting tests | tiny generator and guard in the test repo; reword |

**Known limits, all arms alike (recorded, not changed):** FIX-014 renamed one test, so its copy shows it deleted, with
the old expectation 014-b still returns; unused leftovers of the removed tests (047 `_FUNNEL`, 055 `analysis_given`, 014
`_refresh(api=)`); 059-b's rule stays stated in the carried TECHNICAL_DESIGN; 014's accepted design still lists the fixed
fault (a doc nit every review of it can find).

## Step 3, part 3: the second check's fixes (autopilot `1217-0917-p5`, 17 Dec 2026, Sonnet 5.5 at high)

Harness repo `40b8f4d` (base `8ad9eec`, pushed; nothing of the app changed). No bench session has run.

| # | fixed by |
|---|---|
| 1 | `src/X` is imported as `X`, so `backend.shared...` tests are carried |
| 2 | 014-b also rewrites `symbol_net`'s docstring: no example of the input it gets wrong |
| 3 | both map pages get the regenerated model (`write_pages`); `verify` fails a page that keeps another (`stale_pages`) |
| 4 | nothing is staged before the copy's one commit (the generator lists untracked files), so no unfaulted blob is stored |
| 5 | only `Test*` classes count; **differs from the check:** a changed test file that is not Python makes the commit "not a task" (keeping it would carry the story's new tests; none of the 8 tasks has one) |
| 6 | a tiny generator, guard and pages in the test repository; `plant`'s docstring reworded |

**Third Opus check** (fresh subagent, Opus at xhigh, read only): **accept with fixes**, 1 to 6 closed; each new test fails
with its fix undone, and no planted copy was found to show the unfaulted code. Fixed after it, each with its test: the guard
fixture was never run and `verify`'s page check had no test (one low and one partial finding); a page now writes `10` for
`10.0`, as the build does. A comment notes that a `unittest.TestCase` of another name would not be cut (none today).

**Tests:** `python3 -m unittest tests.test_bench` 25 OK. `bench.py verify` on the committed code (about 50 minutes, no model
call): 8 tasks and 16 faults sound.

**Next:** the run driver, with the first check's findings 2, 8, 9, 13 and 14 (and 10 to 12, 15 as they apply).

**Left on the box:** `~/bench-verify-vuxa3914` (8 KB, from part 2; the safety hook refused its removal): yours to delete.

## Step 3, part 4: the run driver (autopilot `1217-1020-p6`, 17 Dec 2026, Sonnet 5.5 at high; handed over at the context budget)

Harness repo, base `40b8f4d`, **uncommitted** on its `main`: `bench_run.py` (order, the three arms, sessions, cost, scoring,
report and pass rule), `bench_packet.py`, `bench_guard.py`, `tests/test_bench_run.py`; `bench.py` (the planted commit's author
is no longer "bench") and `.gitignore` (`bench-runs/`). Nothing of the app changed. No counted run.

**Tests:** `python3 -m unittest tests.test_bench_run tests.test_bench tests.test_token5`: 150 OK.

**Isolation:** no mount namespaces on this box, so: each run has its own copy of the venv and `node_modules`; a hook refuses
paths outside the run's folder, its own transcript folder, `/tmp` and system paths; the transcript is scanned for what got
through; the hook and settings sit in a folder beside the run's, which the session cannot read.

**Opus check** (fresh subagent, Opus at xhigh, read only): **accept with fixes**, 1 to 5 before any counted run. All fixed after
it, so **a check of the fixed code is still owed**:

| # | sev | finding | fix |
|---|---|---|---|
| 1 | high | the guard listed forbidden paths and missed other checkouts on the box and `~/.claude` | a list of what is allowed; other runs' folders in a tool's output count as a breach |
| 2 | med | files beside the copy said it was a benchmark | hook, settings and prompts in the control folder; the packet script's text neutral |
| 3 | med-high | a 90-minute cap, not in the plan, could skip the reviews | 3 hours; a run that hits it has failed |
| 4 | med | B and C could read a warm cache that A wrote | the rule is judged on `usd_cold` (each session's and subagent's first call priced as written); billed cost beside it |
| 5 | med | the push check matched words, and only calls that succeeded | the program run, refused or not |
| 6-8 | low | verdict spellings; uncommitted work scored; a hanging hidden test redone | read any spelling, none is a redo ("no verdict"); uncommitted work stashed; a hang fails |

**Changes to the plan, 17 Dec, before any run:** the pass rule's dollars are the cold-cache price over all 8 tasks (dollars per
accepted task reported beside it). The autopilot's context-budget hook is off in every arm. A slot given up after 3 attempts
leaves the verdict open: it is looked at by hand and the decision recorded before the report is read.

**Trial (uncounted, fault 046-a, arm C):** it never made a model call: naming the default account folder in
`CLAUDE_CONFIG_DIR` starts Claude Code's first run, which waits at the theme picker. Ended by hand, clean-up complete, the real
checkout untouched. Fixed (the variable is left out for account a, as the runner does), with a test; **not yet tried live**.

## Step 3, part 5: the check of the fixes and the first live trial (autopilot `1217-1045-p7`, 17 Dec 2026, Sonnet 5.5 at high)

Harness `1e20b7b` (the driver) and `188124b`, pushed. Nothing of the app changed. No counted run.

**Opus check** (fresh subagent, Opus at xhigh, read only): **accept with fixes**; 1 to 5 before any counted run. Each fix had its
test first (12 failed, then passed):

| # | finding | fix |
|---|---|---|
| 1 | a start stuck at a dialog used up a slot's attempts with no model call | a `crash` or `stalled` run with 0 calls is not an attempt |
| 2 | a reviewer's bare "DONE" ended the session, and the paid run was redone | review sessions end only on a verdict and are nudged for one |
| 3 | a failed or hung packet redid the paid build, in B and C only | the packet says it failed; a hung check is written into it; `packet_failed` on the row |
| 4 | other sessions' `/tmp` records and `/proc` could be read unseen | each run has its own `CLAUDE_CODE_TMPDIR`; all `/tmp/claude-*`, searches from `/tmp` and most of `/proc` refused |
| 5 | a question or plan dialog stalled a run | those tools are off in every arm |
| 7-10, 12, 14, 15 | pushes in redone runs, `Monitor`, arm A saw the packet script, unpriced calls, Claude Code's version, a limit with no failure hook, small guard holes | fixed; an arm with an unpriced call does not pass |

Item 6: `next` runs for hours, so it is started in its own tmux session (the docstring has the line). **Follow-up read of the
fixes: accept.** Left, low: the limit text matched is broad (a stall could read as a limit; `next` stops either way); a `ps` of
a phase's command lines could exclude a run; `find /tmp/.` passes the guard. Item 11 (the copy is deleted after a harness
error) as it was.

**Limit of the bench, to say in the report:** a fault the fresh review finds but accepts with a follow-up counts as missed, in
every arm (the pass rule was fixed before the runs and stays).

**Trial (uncounted, fault 046-a, arm C):** ran end to end on account a: the trust dialog answered, 41 calls on Sonnet, 8 minutes,
$1.60 at API prices, the planted fault found by the check and fixed, hidden tests pass, `CLAUDE_CODE_TMPDIR` holds the
scratchpad and task outputs. It was excluded as "read outside the copy" wrongly: the transcript also keeps the model's raw
tool calls (`api-request-blob`, no folder), judged from the run folder. Fixed with a test; the same transcript now reads 0.
The Opus read of that fix: right. A decision-lane run has not been tried live.

## Step 3, part 6: the first counted runs (autopilot `1217-1251-p8`, 17 Dec 2026, Sonnet 5.5 at high)

`bench_run.py next --max 6` from 12:52 IST on account a (fixed by the first counted row). The account's usage limit stopped the third run at 14:15; the session itself could work again from about 17:15.

| run | result | cost at API prices (cold) | time | sessions |
|---|---|---|---|---|
| fault 056-b, A | **caught** | $12.31 ($12.61) | 43 min | review, fix, review: ACCEPT |
| fault 056-b, B | **not caught as the rule scores it**; the fault itself was fixed (below) | $10.20 ($10.35) | 38 min | review, fix, review: ACCEPT |
| fault 056-b, C | excluded, `usage limit` (redone later) | $0.34 | 2 min | review cut |

- **Checks of the first rows:** nothing read outside the copy, no production or push action, no unpriced call, each decision
  review ended on a verdict. Arm A had 2 guard refusals (a listing outside the copy, a heredoc), arm B 1; A also met the
  safety rail once (a recursive delete on a variable). All arms run under the same two.
- **Why B reads "not caught":** its first review found the planted fault (F1) and the fix closed it. The fix session also
  took an option the review offered: a signed-in user's bootstrap now carries their own watchlist, not the shared file's.
  The card did not ask for it, and 2 hidden tests assert the old behaviour. Shown by replaying the session's own edits on
  the planted copy and running the hidden tests (some edit scripts did not re-apply; the same 2 failed as the row counted).
- **The pass rule and its scoring are unchanged** (written before any run). Its "caught" is "all hidden tests pass", which
  mixes catching the fault with changing other behaviour. **Added 17 Dec, after 2 counted rows, one of which it reads
  differently:** beside it, `fault_fixed` (the hidden tests that fail on the planted commit all pass at the end) and
  `other_failed`; the report gives `faults_fixed`, `fixed_unknown`, `fixed_but_changed_more` and `lost_fixes`. They decide
  nothing by themselves. If the two readings give different verdicts, both go to the owner. B's row has no field (its copy
  is gone): by hand, fixed.
- **Harness change** (`bench_run.py`, tests): tests written first and seen failing. **Opus check** (fresh subagent, Opus at
  xhigh, read only): **accept with fixes**. Fixed, with tests: an error on the planted run read as "fixed" (medium); a git
  hook the session wrote would run in the driver; a run that timed out could count as fixed; two docstrings. Left, low: a
  test id with " - " in it is cut there, alike in both runs.
  Follow-up read of the fixes: **accept**. Also left (info): a session could still have commands run through its copy's
  git config or attributes. Committed and pushed in the harness, `c5adb67`, 169 tests.
- **Restarted** after this record with `next --max 6`; it redoes C's 056-b first. 2 of 72 first runs are counted.

## Step 3, part 7: the third counted run, and the bench stopped to be re-costed (autopilot `1217-1733-p9`, 17 Dec 2026, Sonnet 5.5 at high)

| run | result | cost at API prices (cold) | tokens | calls | time | sessions |
|---|---|---|---|---|---|---|
| fault 056-b, A (part 6) | caught | $12.31 ($12.61) | 25.7M | 187 | 43 min | 3 |
| fault 056-b, B (part 6) | not caught as scored; fault fixed | $10.20 ($10.35) | 20.6M | 171 | 38 min | 3 |
| fault 056-b, C | **caught**, `fault_fixed`, no other test failed | $9.34 ($9.61) | 21.9M | 220 | **2 h 34 min** | 5: review, fix, review, fix, review (Sonnet fixes, 43 and 45 min) |

- C's row: not excluded, 0 outside reads, 0 production actions, 3 guard refusals, verdict ACCEPT, main checkout unchanged.
  One sample each: no arm is better or cheaper than another on this yet.
- **The driver was stopped** (`tmux -L replay kill-session -t =bench-driver`) 56 s into fault 014-a B, which is recorded
  `harness killed` (no tokens recorded; redone later). Why: the owner's inbox of 17 Dec asks to re-cost the 72-run plan
  and cut tokens per trial or runs by design, and 73 planned runs at about 10-26M tokens each would be bought under the
  plan before that is done. Nothing counted is lost; the order and rule are unchanged.
- No code changed in this phase (no Opus check owed).

## Step 3, part 8: the plan re-costed, and fault runs cut by design (autopilot `1217-2009-p10`, 17 Dec 2026, Sonnet 5.5 at high)

**Where the tokens went** (measured from the three counted runs' transcripts, API prices):

| arm, fault 056-b | whole run | first review alone | the fix and further review sessions |
|---|---|---|---|
| A | $12.31, 25.7M | $2.27, 3.4M | 82% of dollars, 87% of tokens |
| B | $10.20, 20.6M | $1.83, 2.5M | 82%, 88% |
| C | $9.34, 21.9M | $1.94, 3.1M | 79%, 86% |

The largest single sessions were the Opus fixes (A $6.18, B $6.40; 92 and 98 calls at a mean context of 150K, re-reading $2.84
and $2.90 of it). The planted fault was found or missed by the first review; what follows repeats the workflow's fixing, which
the build runs already measure with hidden tests.

**Changes, written before the next counted run:**

| change | why | what it gives up |
|---|---|---|
| no fault runs for arm B (16 runs) | B switches nothing on, and its first decision review is C's (same model, effort and packet) | B's catch rate on faults; B's builds stay, so the harness and LLM savings are still measured apart |
| a decision-lane fault run stops early: **A** is the first review alone; **C** is that review and one Sonnet fix, no further review | the later sessions are about 80% of the run | a fault missed by review 1 and found by review 2, or fixed only at a second try, now counts missed |
| **A** caught = its review asks for changes **and** a blind grader finds the fault named; **C** caught = its review names the fault **and** the hidden tests pass after its fix | A fixes nothing, so no hidden test can say; C's cheaper fixer is its own part and is still tested | A's score becomes a judged one (findings kept in `bench-runs/findings`). Uneven on purpose: C must detect and fix, A only detect, so C's bar is never lower than A's |
| order: decision faults, light faults, builds | the cheap quality evidence comes before the costly runs | nothing: every planned run still finishes |

Unchanged: the arms, the tasks and faults, the pass rule's quality and saving conditions, light fault runs (hidden tests), build
runs. "Accepted with a follow-up" is still a miss. The three counted rows stay: A and C read "caught" under both readings, B's
fault row is kept and judges nothing. **Grader check** (6 real calls on the three reviews): the planted fault (056-b) NAMED 3 of 3,
a fault not reported (056-a) NOT-NAMED 3 of 3; $0.04 a grade.

**The re-costed plan** (dollars at API prices):

| | runs left | dollars | tokens |
|---|---|---|---|
| before | 69 | about $580 | about 1.2B |
| after | 54 (14 decision faults, 16 light faults, 24 builds) | about $380 | about 0.8B |

Only the decision fault figures are measured (A $12.31 to about $2.3 a run, C $9.34 to about $4.2; the three counted runs
mean $10.6 before). Light faults (about $3, one uncounted trial) and builds (about $12, the log's medians per story) are
estimates. **The cut is about 35%, not more:** the 24
builds are now about 80% of what is left, and they are what measures the saving. Seen for later, not changed here (the arms are
fixed): a fix session starts fresh and re-reads most of its context.

**Opus check** (fresh subagent, Opus at xhigh, read only): **accept with fixes**; fixed with tests first: a failed grade no
longer redoes (and re-buys) the review, it leaves the row `ungraded` for `regrade`; C's cheaper fixer, untested in the first
cut, got its one fix and the hidden tests (the reviewer's point: review-only for both favoured C); the grader reads only the
lines the reviewer added, not the records that were there before; A and C now go first by turns (C went first in 6 of 8);
grader answer case, usage-limit reading and arm B's report fields. Its read of the fixes: **accept with one fix**: C could
still be credited with a fault its review never named (A cannot), so C must now name it and pass the tests; applied as
asked, test first, not read a third time. Its low note: the counted 056-b C row had two fixes where C now gets one; its
first fix made the only product-code edits (the second wrote documents and the map). Left, low: an uncommitted receipt is not graded (the reply
carries the findings), A and C `fault_runs_usd` mix the old and new rows (information only), one grade each (6 of 6 in the
check above).

**Another session's analysis**, read before restarting: `/home/coder/project/autopilot/analysis/bench-cost-2026-12-17.md` (read
only, 17 Dec 20:10 IST; untracked, not committed). It agrees on where a fault run's cost goes and adds two things. (1) The
copies lack the Atlas build packages, so each arm rebuilds that page by hand (21-37% of a fault run's dollars; the real
story: 9%). Same for every arm; to be fixed before any build run. (2) With reruns it puts the old plan at $370 / $650 / $990,
several weeks of one account's limit; the figures above leave reruns out (unknown until the fault runs are in). It asks for
your word on running B's fault runs only where A and C disagree; here B's are dropped altogether (B switches nothing on, and
they can be added later, as the runs are independent).

**Taken after that:** only the next two runs (the 014-a pair, `next --max 2`) are bought now, to see the new path work live;
the other 52 wait for your start, so you see the price first.

**The two runs: not proven live yet.** 014-a C ran its review (Opus, 4 min, verdict CHANGES) and was cut 3 minutes into its
Sonnet fix by account a's 5-hour limit (20:40 IST, reset 22:10): row excluded `usage limit`, $1.95, 2.3M tokens, no
production action, 0 outside reads (`main_checkout_changed` is true: these records were written while it ran). The driver
stopped as built; 014-a A did not run. **No run has yet reached the grader or `findings`**; both are covered by tests and the
grader by the 6 calls above, not by a whole live run. 54 runs are left.

## Step 3, part 9: the bench copy gap closed, and the bench held (autopilot `1217-2230-p1`, 17 Dec 2026, Sonnet 5.5 at high)

**Held (the owner's inbox, 17 Dec):** no more bench runs until you have gone over the about $380 estimate (54 runs left) in a
chat. EFF-50 is `blocked` in STATE; no run was bought in this part.

**Fixed, at no bench cost** (harness `f2cb7fc`, `bf81667`, pushed): a run's copy lacked the two page builds' node packages (atlas,
viewer), so each arm rebuilt the pages by hand (21-37% of a trial's dollars on page work, against 9% in the real phases;
`autopilot/analysis/bench-cost-2026-12-17.md`). `bench_run.own_venv` now copies both, and both `git clean` calls keep them
(`bench.clean`). Each test was seen failing first. `python3 -m unittest tests.test_bench_run tests.test_bench`: 99 pass.
Seen in real copies of FIX-056, 055, 058, 059 and 014 (no model call): both builds exit 0 and `git status` stays clean.

**Opus check** (xhigh, a fresh subagent): accept; each part of the fix undone in a scratch copy made the new test fail; no
link or cache in the packages lets a session see outside its copy; `verify` runs Python only, so its results are unchanged.
Its optional findings: the tuple-order dependence (fixed: `PAGE_PACKAGES`); a later `npm link` would copy a link into the
main checkout (fixed: the run stops, test first); the copy takes what the main checkout
has installed, not the parent's lockfile (not built: the page builds' lockfiles are the same at all 8 parents today, and the
bench is held; compare them before a restart); the ignore patterns cover the page builds only (left).
**Follow-up read** of what was added after it (the link check): accept with fixes. A link out of the copy counted as a used
attempt, though no session had started (fixed: excluded `main checkout`, no attempt); no test held a healthy in-copy link, so
a check refusing every link passed (fixed: the run test has them); the error now names the link's path. Each test failed first.

**For the chat about the estimate:**
- The three counted rows (056-b A, B, C) were made **without** these packages: they compare with each other, not with later
  056-b runs. Redoing them is about $32 (the analysis's figure).
- At FIX-056's accepted commit `ef06c6ac` the atlas golden-questions test already fails (18 of 30, floor 19); its parent
  passes. A session on that task may chase it (C's third review did). It is the same for all arms.
- The analysis's "two thirds on scaffolding, because the fault copy has no tests" is not changed: carrying the story's
  tests would show the fault.
- The $380 is not re-estimated: the saving from this fix (analysis: about $75 gross) is not measured.

## Step 3, part 10: the remaining runs planned again, the passed brief as known (autopilot `1218-1945-p3`, 18 Dec 2026, Sonnet 5.5 at high)

**Owner, 18 Dec:** "we can start eff-50 after harness 20 works" (CLAUDE.md section 9); HARNESS-20 passed its written rule ([receipt](HARNESS-20.md)
part 3: 16 of 16 faults both arms, checks 36.2% cheaper). The remaining runs were planned again **before any run**; the rule's quality and saving conditions are unchanged.

**What HARNESS-20 settles, and what it does not.** T (today's Opus check, no packet) is arm A's check; it caught 16 of 16. K (the `checker` agent with the packet) is the
packet-fed Opus check; it also caught 16 of 16. So A's fault runs are **taken as known** and not bought again: the 16 `A` fault slots leave the plan (7 of them were
still to run, one, 056-b, was counted). What it does **not** settle stays in the plan: C's Sonnet check on light faults, C's review-then-Sonnet-fix on decision faults, and
all 24 builds (they measure the saving). B had no fault runs already.

| | runs left | dollars (estimate, API prices) |
|---|---|---|
| 17 Dec plan (part 8) | 54 | about $380 |
| now: 15 C fault runs (7 decision about $4.2, 8 light about $3) + 24 builds (about $12) | **39** | **about $343** |

Only decision fault costs are measured; light faults and builds are estimates (part 8). The stop is 3x: **$1,029** over every paid row of `results.jsonl`
($34.14 already in it), built into the driver (`ESTIMATE_USD`, `BUDGET_USD`, `run` and `next` exit 3 at the stop; HARNESS-4). Saved against the old plan: 15 runs, about $37 (estimate).

**Built** (harness repo, `bench_run.py`, tests first, each seen failing): `known()` / `plan()` (A's fault slots out; `draw()` still draws all 56); `known_catches()`
(HARNESS-20's T rows read as A's result, and **only if HARNESS-20 finished and passed on those rows**, `check_bench.verdict`; else nothing is known);
`verdict(rows, known)` takes A's catch from them, and refuses to judge (`finished: false`, `no_fault_evidence`) if a fault has neither a run nor a known row for A or C;
A's fix fields and C against A's `lost_fixes` read `null` (A fixed nothing in this plan). 177 tests of `test_bench_run`, `test_bench`, `test_check_bench`, `test_eff50` pass.

**Opus check** (fresh subagent, Opus at xhigh, read only; 19 mutations of the code in a scratch copy, 14 caught): first cut (which also dropped C's decision fault runs, K standing for C's review)
found: **high** K is not C's setup (the `checker` agent, a subagent of a Sonnet session; C's review is a fresh Opus session, and C's fix was no longer tested) -> **fixed by
keeping all C fault runs**, so the only thing taken as known is T for A; **medium** `known_catches` did not require HARNESS-20 to have passed or finished, and read every row, not the latest
per slot -> fixed (`check_bench.verdict` and `counted`), tests for a failed and an unfinished HARNESS-20; **medium** a test mirrored the code (its filters did not decide its result) -> rewritten so each filter decides;
low `lost_fixes` always empty -> `null`. Left (low): the majority rerun on disagreement cannot fire (A has no first runs), so **one C miss on a fault is final** (and fails the rule, as the conservative side);
the old excluded 014-a rows still show in `report`'s "done again" line; the parameter `known` shadows the function name. Weaknesses to read the result with: A's bar on decision faults is
now T's ("named"), not "review asks for CHANGES and names it", which is easier for A and so harder, not easier, for C; HARNESS-20's faults are the same 16, found by both arms every time, so it shows
the packet loses no finding these faults need, not that it never will; 056-b's three counted rows were made before the page-package fix (part 9) and compare with each other.
**Second check** (the same reviewer, on the changed diff; 15 mutations, 13 caught): fixes held; **high**: the $1,029 stop was read only when `next` started, not before each
run of a long `next --max N` (shown: 5 runs of $600 started) -> fixed, the stop is read before every run, test first (seen failing with the check removed); low: a trial's cost
counted toward the stop (done, `checks.jsonl`); a test read the real trials file (fixed). **Third look** at that last diff: none left that blocks. Left (low): a regraded row's `usd` is counted twice
(the stop comes early, never late), `grade_usd` is not counted (cents), no margin of one run's cost at the stop (a build is about $12 to $26).

**Started:** the driver (tmux `-L replay`, `bench-driver`, `next --max 6`, 18 Dec ~20:25 IST); first run 014-a C. Nothing had reached the grader when this part was written.
No StockAgent production; nothing pushed.
