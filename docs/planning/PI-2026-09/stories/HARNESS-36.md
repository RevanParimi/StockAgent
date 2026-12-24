# HARNESS-36 — Research: phases in parallel without losing accuracy or efficiency (stage 0, then the plan for stage 1)

Priority: **P2** · Scope: **planned** · Lane: **decision path (deep research, no code; fresh-session review)**.

Status lives in [STATE.json](../STATE.json), not this card.

## The owner's line, word for word

24 Dec, 04:45 IST (owner: "Parallel phases do require if someone has say max or ultra claude monthly plans or someone who needs fastee pacing with API or any reason. We need to work on how to create parallel phases or tasks to make sure no accuracy, efficiency is disturbed, so we need to research on it"): file it as the next free HARNESS id, P2, planned, a research task (lane "decision path: deep research, no code; fresh-session review"), the next step after HARNESS-29, not a repeat of it. It is for the product: one user with any model connection (a large plan, an API key, a third party); nothing in it may depend on accounts a and b. Start from devops-product/docs/PARALLEL-RESEARCH-R5.md sections 4 and 5 and the review's notes. (1) Stage 0 now, from what really happened on 23 and 24 Dec: HARNESS-9, 10, 11, 31 and 24 were built beside the autopilot; whoever merges them notes minutes to settle, extra suites, faults found only when combined, and time one lane held up another (also the two box alerts, and the tokens per hour of each lane). (2) Then plan stage 1, the twelve-story test with two builders: write the pass and fail lines for accuracy (no untested, unreviewed or double landing) and for efficiency (hours, and tokens per accepted story no worse than one builder) before any run, and work out how it differs when each builder has a machine of its own and a larger plan. (3) What the product must decide by itself: how many lanes a connection's limit can feed, and when to drop back to one. The plan goes to the owner; the test and any building start at the owner's word. PAPER-3 keeps its place.

## Done when

Stage 0's figures are written from what happened, the stage-1 plan states its pass and fail lines before any run, and a fresh session has reviewed it. The plan goes to the owner.
