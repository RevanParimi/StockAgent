# Role bench, 15 Dec 2026: DeepSeek V4.1 Flash 1214 against today's models

Manual session, at the owner's word ("run local benchmarks like we did before ... let sonnet 5.5
judge it"). Same bench, inputs and labels as PR-012 (scripts/role_bench.py, inputs d346e6421f7a6bc3,
labels a35e7042d64463ca); v4-pro dropped (lost on 9 Dec), 1214 added.

## The run
- Production, 15 Dec 09:10:10 to 09:17:29 IST (after the 09:00 job), 240 calls, 0 errors, exit 0,
  spent $0.0468 (cap $0.15). Payload: main's role_bench.py (9237f32805d6221e) under quiet_run.
- Production wrote nothing: data/ops_alerts_state.json kept 6fe4d63ba88fbe45 (23 Oct); no llm_calls,
  app_logs or budget_readings row after 09:00 IST (the newest: macro_reviewer at 09:00); /tmp/pr012b
  removed. telemetry.db's -wal/-shm times moved with the app's own reads.
- Copied back here: rows.jsonl a5ae4024b75e81d6.

## Judge
Sonnet 5.5 subagent, blind: one copy of blind-sheet.md (a5bf7e19b24056d6) in /tmp, no model name;
blind-key.json's access time unchanged (03:48:46 UTC) when the scores were copied
(scores-sonnet.json b73c97785d2e6d93). 38 answers (1017 had 2 unshown, scored 1 by the rule).

## Results (rule: zero grounding violations; cheapest within 10% of the best)

| role | v4-flash | mimo-v2.6-pro | 1017 (today) | **1214** | rule's pick |
|---|---|---|---|---|---|
| explain, judge 1-5 | 2.80 | 3.15 | 2.60 (90% shown) | **3.40** | 1214 |
| events, agree of 153 | 108 | 127 (1 invented figure) | **134** | **134** | 1214 (tie, cost only) |
| events, false high negative | 1 | 1 | 0 | 0 | |
| brief, shown | 100% | 100% | 100% | 100% | 1214 (cost only) |

Cost per call in micro-dollars (cost-sensitivity.json), four OpenRouter price sets:

| role | model | API list (rule) | page cheapest | DeepInfra | median host |
|---|---|---|---|---|---|
| explain | 1017 | 68 | 68 | 70 | 174 |
| explain | 1214 | 59 | 60 | 92 | 126 |
| events | 1017 | 259 | 259 | 176 | 483 |
| events | 1214 | 116 | 218 | 219 | 358 |
| brief | v4-flash | 55 | 43 | 55 | 80 |
| brief | 1017 | 61 | 61 | 56 | 143 |
| brief | 1214 | 45 | 51 | 71 | 101 |

## Reading
- Explain: 1214 is best (3.4 vs today's 2.6) and cheaper than mimo at every price set: firm.
- Events: 1017 and 1214 tie on quality and safety; which is cheaper flips with the host. Not a reason
  to move; today's model stays unless explain's move carries it.
- Brief: every model shows 100%; brief shares advisor.narrate_model with explain, so it follows explain.
- Run-to-run spread is large (same inputs, 9 Dec vs 15 Dec: mimo events 138 -> 127, 1017 124 -> 134)
  and the judge changed (Opus on 9 Dec, Sonnet now): compare models within one run only.
- Not covered: the BULK tier's own jobs (v4-flash) and the chat tool loop; 1214 has 22 hosts vs 1017's 61.

## Recommendation
advisor.narrate_model (explain + brief) to deepseek/deepseek-v4.1-flash-1214, with a cost_rates line;
events.model and model_fast stay on 1017. Only after PR-012-W1 (17 Dec) has read 1017 in production,
so the watch is not muddied; decision path (it changes what a reader sees), fresh review.
