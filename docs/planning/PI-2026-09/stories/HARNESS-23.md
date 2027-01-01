# HARNESS-23 — The on-demand model bench, built as a harness feature

Priority: **P2** · Scope: **planned**, after EFF-50 is done · Estimate: **5 points** (provisional) · Lane: **light** (harness tooling in the
`agent-harness` repository; no app code, no buy, sell, size, grade, ledger or access change). More than one phase.

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 18 Dec 2026 ("after eff-50 task complete, can we add
this as the new one?"), filed by autopilot 1218-2016-p4 (records only; nothing built). CLAUDE.md section 9 holds the order.

## What to build

Per the design in agent-harness `docs/MODEL-BENCH.md` (read it first): arms as data (a model, an effort, a harness setting), one command for
any job and level (`bench compare --job … --a … --b … --level …`), small-job tasks for Haiku (triage, log grouping, summaries, document checks),
one report shape, and its own tests. It runs when the owner asks, never on a schedule. The parts that exist (`bench_run.py`, `check_bench.py`,
`bench_packet.py`, `token_report.py --cost`) are reused, not rewritten.

## Done when

- The pass rule is written before any run, by the design's template; the report says passed or failed against it.
- A tested replay of HARNESS-20's check-only comparison through the new command gives the same verdict and cost within noise (no new paid
  runs beyond a pilot; a pilot's cost is estimated and approved by the card's plan before it starts).
- Every fix has a test that failed first (`autopilot.sh proof`). The harness suite for the touched files passes.
- Not before EFF-50 is done (owner's order).

## The exam (added 30 Dec 2026)

[EXAM-2](EXAM-2.md) builds the machine that holds a sitting of the StockAgent model exam; it becomes the core of this story.

## One more comparison: Haiku 5.5 for searching the repository (added 1 Jan 2027)

The owner's inbox, 1 Jan 2027 ("add haiku search test as well"; in the chat: "lets prove first and then adopt"). Facts and the
pass rule: the section "HARNESS-23, one more comparison" of `devops-product/docs/HARNESS-IDEAS-2027-01-01.md`. **Pass rule, fixed then:** a read-only Haiku helper misses
no place today's setup finds on the same real searches, and total tokens, the helper's included, fall by at least 10%. Before
building: the runner accepts `agents.json` only when it holds `checker` alone.
