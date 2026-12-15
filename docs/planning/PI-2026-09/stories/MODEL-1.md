# MODEL-1 — Explain and the brief move to DeepSeek V4.1 Flash 1214

Priority: **P2** · Scope: **planned**, after PR-012-W1 is read · Estimate: **2 points** (provisional) · Lane: **decision path** (it changes what a reader sees).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 15 Dec 2026 (a manual session ran the role bench at the owner's word). Evidence: [MODEL-1-bench.md](../evidence/MODEL-1-bench.md) (a copy of the run's analysis; the run's files stay in `analysis_data/pr012/run-2026-12-15-0910/`).

## Why

The 15 Dec bench (same inputs and labels as PR-012; Sonnet 5.5 as blind judge) put `deepseek/deepseek-v4.1-flash-1214` first for explain (3.4 against today's 2.6) and tied with today's model on events and on the brief's shown rate, at a lower or similar cost. Run-to-run spread is large and the judge changed since 9 Dec, so only the within-run comparison counts.

## When

**Not before PR-012-W1 has been read (17 Dec).** That watch reads today's model (1017) in production; moving a model first would muddy it. Clear STATE `blocked_reason` once it is read.

## What to build

1. `advisor.narrate_model` in `config.yaml` becomes `deepseek/deepseek-v4.1-flash-1214` (it serves explain and the brief), with a `cost_rates` line for it.
2. `events.model` and `model_fast` stay on 1017 (events tie on quality; which is cheaper flips with the host).
3. A dated line in `config/decision_changes.yaml`, as PR-012 did.
4. Not covered by the bench, so not changed: the BULK tier's own jobs and the chat tool loop. 1214 has 22 hosts against 1017's 61: note it in the receipt.

## Done when

The config change and its cost line are tested (the model name resolves to a priced entry; nothing else moved); the suite and guards pass; a fresh review accepts it; after the deploy, a watch reads the explain and brief calls on 1214 (few failures, brief uses the model's words in at least three of four) in production.
