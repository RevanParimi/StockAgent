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
