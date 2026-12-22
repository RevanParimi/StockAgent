# EFF-50 — Half the cost per accepted story, at equal quality

Priority: **P1** · Scope: **planned**, before the ordinary StockAgent queue (a P0 still first) · Estimate: **8 points** (provisional) · Lane: **light** (harness measurement and benches; no buy, sell, size, grade, ledger or access change). More than one phase.

Status lives in [STATE.json](../STATE.json), not this card. Filed from the owner's inbox on 16 Dec 2026 (autopilot 1216-1831-p1, records only; nothing built).

## The owner's words, as filed

(owner, 16 Dec 2026, chat) EFF-50, one plan; replaces the two lines of this morning (token report, cheaper Opus checks). Goes before the ordinary StockAgent queue; a P0 still first. Goal: half the cost per ACCEPTED story at equal quality. Follow the `prove-it` skill. Report the saving from the harness and the saving from the LLM choice separately. (1) Yardstick: the token split and cost per accepted story in `token_report.py`, with tests, by workflow and by model; scripts in `logs/token-split/`. (2) Design on paper from the 147 recorded phases, as ONE bundle, not single trims (TOKEN-5: a 10% saving needed about 253 runs to prove; a halving about 5 to 10 tasks per side): who builds and who checks (light code phases: Sonnet build $2.06 + Opus check $3.63), a prepared packet for the check, follow-ups on the fixes only, no unused tools at the start, fresh context past about 100K, redesign instead of a third round on rule-list code. Write the pass rule before any run. If the paper says the bundle cannot come near 50%, say so and stop. (3) Bench: the same tasks with hidden tests and planted faults in scratch clones, today's workflow against the bundle, BOTH sides run (a past catch is one lucky or unlucky run, not a baseline); every planned run finishes, no money cap. (4) If it passes: switch, with a way back, and keep today's full check on every fifth story as a watch on quality, since a small bench cannot rule out a modest rise in missed bugs. (5) Outside comparison (owner, 16 Dec 2026: "build on both exactly and then compare both cost and ... code and feature quality and we can show that as a report. And ya plain claude code and others as well"): one new product from one written description, about 10 fixed features, built by plain Claude Code, our harness, Cline and Emergent; then the same 5 change requests on each result, reported apart from the first build. One pilot build each, then 3 each, since runs vary. Same LLM where it can be chosen. Same prompts and the same allowance of human replies, both counted. Quality: hidden acceptance tests first; then two judges from different companies (Claude Opus and a GPT model), blind to who built it, scoring code and features on a rubric; report where they disagree. Features, tests, rubric and pass rule are frozen before the first build. Like for like on cost: Emergent's price covers hosting, sandbox and margin, so report our API cost AND our cost with compute and hosting added; never set our raw API cost against their price. Leave out what only one side has, and list it. Publish the result also if we lose. Read each product's terms on benchmarking before publishing. Needs the owner, only when 1 to 4 are done: an Emergent account with credits, API keys with a small balance.

## Steps, one or more phases each

1. Yardstick: token split and cost per accepted story in `token_report.py`, with tests.
2. The bundle on paper from the 147 recorded phases; the pass rule written before any run. Stop here if the paper cannot come near 50%.
3. The bench: both sides run, in scratch clones, hidden tests and planted faults.
4. On a pass: switch with a way back; today's full check stays on every fifth story.
5. The outside comparison (plain Claude Code, our harness, Cline, Emergent). Only after 1 to 4 is the owner asked for the Emergent account and the API keys.

Read the `prove-it` skill first. The harness's code is in the `agent-harness` repository, which is public: no secret, private data or production value goes there.

## Added from the owner's inbox, 19 Dec 2026

A candidate lever for the paper bundle (step 2): **"unchanged since turn N"**, a short note sent instead of a re-read of an unchanged
file or tool output (idea from the Opensky review; the owner: "rest till 4 are good for us to take"). **First check whether Claude
Code already does this for file reads**; count only what it does not. Not part of the planned bench runs unless the paper is re-costed
with it.

## A third arm, from the owner's inbox, 22 Dec 2026 (fix 3 of 3)

For decision-path stories Opus plans in one session, Sonnet builds from that plan in a clean one, Opus reviews fresh.
Arm C already has Sonnet building without an Opus plan; this is its own arm. Its pass rule is written before its first
run; the counted runs are kept; large and small stories are included and reported by size; quality first: one missed
fault that today's way catches fails it. The changed run count and cost go to the owner before any paid run. HARNESS-27
and HARNESS-28 change arm A, so they settle first. The same gate as they have (evidence on paper before design).
