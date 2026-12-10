# HARNESS-4 — A paid run stops at three times its estimate

Priority: **P2** · Scope: **planned** · Estimate: **1 point** · Lane: **light** (the paid benches and
replays, which are research scripts; no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's beta grant, 9 Dec
2026 (CLAUDE.md section 9): "a paid run stops at 3x its estimate". Split from
[HARNESS-3](HARNESS-3.md): a hook that reads command lines cannot see what a run spends.

**When:** before the next paid bench or replay is started (`PR-032-B1` is the next one known).

## What to build

Each script that spends on model calls or searches takes its estimate (calls or dollars) and stops,
saying so, when what it has spent passes three times that; what it had done is kept. First read how
the PR-012 bench caps itself at $3 and reuse that, rather than a second mechanism.

## Done when

A test with a fake client shows the run stops at the limit and keeps its partial results; the
receipt lists which scripts carry the cap.
