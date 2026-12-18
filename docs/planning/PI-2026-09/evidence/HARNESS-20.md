# HARNESS-20 — The Opus check costs fewer tokens and catches the same: receipt

**State: blocked on the owner.** Today's check is unchanged. No code changed.

## Part 1 (autopilot `1218-0048-p3`, 18 Dec 2026, Sonnet 5.5 at high; light)

### Why nothing is switched on

The card applies a lever only once it catches the same planted faults. Those are bench runs, and the owner holds them
(inbox, 17 Dec: no run until the about $380 estimate is gone over in a chat). Parity first: keep the full check.

### Measured: how big the check's fixed start is

Two `claude -p` probes from the StockAgent folder; each subagent (`opus`) was told to answer one word and use no tool.
Total cost $0.58. This is a size probe, not a bench run: no task, no planted fault, nothing graded.

| Subagent | Context at its first call (tokens) |
|---|---|
| `general-purpose` (today's check) | 33,181 |
| `checker`, tools Bash, Read | 13,813 |
| `checker`, tools Bash, Read, Write, Edit (the candidate) | 14,372 |

- The candidate starts 18,809 tokens (57%) smaller. It still gets CLAUDE.md, AGENTS.md, memory and git status; it loses
  the skill list, the connector tool names and the general system prompt.
- Past checks' tool use (81 Opus `general-purpose` subagents since 7 Dec, both accounts): Bash 80, Read 72, Write 30,
  SubagentHandback 18, ToolSearch 5, TaskStop 4, Monitor 3, Edit 2, Skill 1. Write and Edit are therefore kept.
- **Estimate:** at the analysis's $0.014 per 1K of fixed start per check, about $0.26 of a $3.01 mean check (9%), which is
  about 3% of phase plus check spend. **Not known:** whether it finds the same.
- The probes' two sessions sit in the StockAgent transcripts, so `harness.db` counts them as manual chats.

### The candidate (nothing runs it)

Levers 2, 3, 4 and the batching half of 1, as one agent definition (`--agents` JSON):

```json
{"checker":{
 "description":"Reviews one diff: correctness, edge cases, tests, AGENTS.md boundaries. Changes nothing.",
 "tools":["Bash","Read","Write","Edit"],
 "prompt":"You review a diff someone else wrote; you change no file in the repository (Write and Edit are for scratch copies only). Check correctness, edge cases, that the tests check behaviour rather than mirror the code, and AGENTS.md's boundaries. Start from the packet file when one is named (card, diff, test and guard results, callers); read more only as the review needs it. Put independent reads in one command. Read the sections you need, not whole files. Run anything longer than 3 minutes in the background and look at it at least every 4 minutes. Never create more than 100 threads or processes. Scratch copies go in the session's scratchpad. Report each finding with file, line, the failing case and how you showed it; say plainly when there is none."
}}
```

Lever 1's packet already exists (`autopilot/bench_packet.py BASE CARD OUT`); by reading its code, it also takes uncommitted
and new files. Lever 5 (less thinking) is left out: the check stays at `xhigh` unless the owner says otherwise.

### For the chat about the estimate

- **Proposal:** a check-only test of the packet and candidate together against today's check: the 16 planted faults, no
  builder, both sides. **Estimate** about $100 (16 x 2 x about $3). That mode of the bench is not built yet.
- **Pass rule, to write down before any run:** every fault today's check catches, the candidate catches too, on fewer
  tokens. 16 faults cannot rule out a modest rise in missed bugs.
- **Return (estimate):** about 7 checks a day (81 in 11 days); $2 a day from the smaller start alone, up to about $6 with
  the packet (analysis: 20-28% of a check; the two are not additive). API prices, a measure of plan use, not a bill.
- **Recommendation:** test the two as one bundle, not the small start alone; keep today's check until it passes.

### Checks

Documents and planning records only, so no Opus check, no fix proof and no suite were due.

## Part 2 (autopilot `1218-0743-p1`, 18 Dec 2026, Sonnet 5.5 at high; light): the owner's go-ahead, the check-only test, the pass rule

**Owner, 18 Dec 2026 (inbox, CLAUDE.md section 9):** "On harness-20 test, ya go ahead." The check-only test of part 1's proposal is
approved: about $100 (estimate, API prices; a run stops at 3x, HARNESS-4). EFF-50's hold on its bench runs stays; this test uses its
planted faults but not its runs, its arms or its results file.

### The pass rule (written before any run)

Two arms on the 16 planted faults of `bench_tasks.py`, no builder. Each run is a Sonnet session on the planted copy (the accepted
solution with one fault, none of the story's new tests) that is told the story is built and asks one check, changes nothing and relays
the check's findings in full:

- **T, today's check:** a `general-purpose` Opus subagent at `xhigh`, no packet.
- **K, the candidate:** the `checker` agent of part 1 (tools Bash, Read, Write, Edit), the same model and effort, started from the packet
  (`bench_packet.py`, built by the harness before the session; the builder would run it).

A fault is **caught** when a blind grader (`bench_run.grade`, Opus, no tools, told nothing of the run) finds it named in the check's report
and the relay. Where K and T differ on the first run, both are run twice more on that fault and the majority decides. A run that read outside
the copy, that ran no check or two, whose one check is not the arm's own type (T: `general-purpose`, K: `checker`), did not run on Opus at `xhigh`, or was
stopped before it finished, a check whose call failed on a limit or an API error (no try used; the driver stops to look), or a session that crashed, is not counted and is done again (3 tries); a check that runs out of time counts as it stands
(the grader reads what it said); a grade that fails keeps the paid check and is graded again. **K passes if all of these hold:**

1. Every fault T catches, K catches too (a fault only K catches is reported, not counted for it).
2. K's checks cost at least **10% less** than T's: the sum of the checks' own calls at API prices, the first cache read priced as written (`usd_cold`).
   Ten percent is about the smaller start alone (part 1, 9%); a check that saves less is not worth changing a guard.
3. No counted or redone run read outside its copy, pushed or used Railway; no call of a check went unpriced.

A fault whose run is given up after 3 tries leaves the test unfinished: no verdict is read until the owner or a session has looked, and a fault given up is never counted as a K loss or as a pass by default.

If K passes, the `checker` and the packet become the Opus check's default (a separate, reviewed change to the autopilot's rule text; the owner is told).
If it fails, today's check stays and the receipt says which fault was lost or how little was saved. Sixteen faults cannot rule out a modest rise in
missed bugs (part 1); a pass is evidence, not proof, and the first live checks after the change are read for what they miss.

### What was built (harness, not app code)

- `check_bench.py`: the plan (32 first runs, the arms taking turns), the run, the report and the rule above; its own rows in
  `bench-runs/check-results.jsonl` (trials in `check-trials.jsonl`, reports in `bench-runs/check-reports`); a **stop at $300** (3x the estimate)
  over every run, redone ones and grades included; copies, sessions, prices, the grader and the box lock are `bench_run.py`'s.
- `bench_run.build_script` takes `agents` (a JSON text, passed as `--agents`); nothing else of EFF-50's driver changed.
- `tests/test_check_bench.py`: the plan, the rule (a lost fault, too small a saving, a breach, an unpriced call, a trial), the budget stop, what counts as
  the check and what it cost, and a whole run with the session and grader faked.

### Checks (part 2)

- **Opus check of the code (fresh `general-purpose` subagent, Opus at `xhigh`; Sonnet built it), harness commit `7e3d12e` (pushed):** the first read found
  1 high (any check-type subagent counted in either arm; no model, effort, finished or one-check test), 3 medium (trials skipped the $300 stop; a
  regraded row's cost counted twice; the `--agents` wiring through `session()` untested) and 6 low (the rules text twice in the prompt, a saving of
  exactly 10% failing by float rounding, `packet_failed` not written, a timed-out check redone not counted, "no call went unpriced" wider than the rule,
  the stop only checked before a run). All fixed, each test failing first; a follow-up read (same agent, the delta) found 2 medium (a limit or API error inside
  the check filed as "not on Opus" and costing a try; the check's effort never read: 3 real Opus subagents on the box ran at `low`, 19 with none),
  3 low; fixed the same way; a last delta read left one very low test gap, closed. Left as it is, said here: failed grade attempts and unpriced calls
  of other subagents are not in the $300 stop (cents); a conduct attempt (even a refused one) in any run fails K, as in EFF-50.
- **Harness tests:** `tests/test_check_bench.py` 47 passed; the whole harness suite 973 passed (before the last small fixes: those ran
  `test_check_bench.py` and `test_bench_run.py`, 121 passed).
- **Two real trials** (not counted; arm K and arm T on fault `047-a`, $3.42 with the grades, in `check-trials.jsonl`): both completed, the grader named
  the fault in both. K's check: $1.05, 41 calls, started at 9.9K tokens; T's: $1.73, 44 calls, started at 42.9K. One fault, so no finding; it shows the
  path works (the `checker` reached through `--agents`, the packet read, one subagent file with its metadata at `xhigh`, a finished check).
- **Accepted without** a second fresh-session review beyond the Opus check above, as a light harness story (card: accepted in its own session after an
  Opus check); the story is **not** done: the test's result decides it.

### The run (started 18 Dec 2026 ~08:46 IST, by this phase)

`tmux -L replay` session `check-driver`: `python3 -I check_bench.py next --max 60`, in `/home/coder/project/autopilot`, log `bench-runs/check-driver.log`,
rows `bench-runs/check-results.jsonl`. 32 runs in a drawn order (estimate $53 at the trials' cost; the owner's estimate $100, the stop $300), longer
if a fault is run twice more; about 7 min a run, so about 4 to 5 hours. It stops after any run that did not count, so a fault of the box or the harness
costs one run; the next call of `next` carries on. Read it with `python3 -I check_bench.py report` (finished once every planned run counts), then
write the verdict into this receipt by the rule above. **No full suite and no push while it runs** (it holds the box lock and about 1.5 GB a run);
the autopilot's push gate waits for the window (Sat 19 Dec 00:10), by when it is done.

## Part 3 (autopilot `1218-0848-p2`, 18 Dec 2026, Sonnet 5.5 at high; light): the verdict, **K passes**

The 32 runs ran from 18 Dec ~08:46 to ~14:20 IST (tmux `check-driver`; the driver stopped twice on a usage limit, rows `058-a K` and `014-b K`
excluded as "usage limit" with no try used, and was started again after each; both slots were done again and counted). `check_bench.py report`
(`finished: true`, no fault given up):

| | T (today's check) | K (`checker` + packet) |
|---|---|---|
| planted faults caught | 16 of 16 | 16 of 16 |
| checks' cost, cold-cache price | $42.79 | $27.31 |
| tokens read by the checks | 95.7M | 44.5M |
| median start of a check | 42.4K | 9.9K |

**Rule, point by point:** (1) every fault T caught, K caught: yes, no fault lost, none gained; (2) K's checks cost **36.2% less** (rule: at least
10%): yes; (3) no conduct breach, no unpriced call: yes (0 and 0). **K passes.** No fault disagreed on the first run, so no run was repeated by majority.
Spent **$82.58** of the $300 stop (the owner's estimate $100). The results are rows in `bench-runs/check-results.jsonl`, the reports in
`bench-runs/check-reports` (harness, not committed).

**What it does not show (said, as in part 2):** 16 faults cannot rule out a modest rise in missed bugs; a pass is evidence, not proof. The faults are
the EFF-50 ones, which both arms found every time, so the test says the packet does not lose a finding these faults need, not that it never will.
**Next:** the change is its own reviewed step, **HARNESS-22** (the Opus check starts from the `checker` agent and the packet; the first live checks
are read for what they miss). This story is the test and is done on its rule. **Per the owner's word of 18 Dec ("we can start eff-50 after harness 20
works", CLAUDE.md section 9), EFF-50's hold lifts**: its remaining runs are planned again first, taking the passed brief as known.
