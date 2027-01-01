# MODEL-1 — fresh-session review

Story: [MODEL-1](../stories/MODEL-1.md) · implementation receipt: [MODEL-1](MODEL-1.md) · lane: decision path (a filing read as high and negative can
sell a holding; the pre-open rating can start a re-forecast). **Fresh session:** autopilot `1223-1609-p3`, Opus 5.6, 23 Dec 2026; it built none of the
story (built by `1223-1245-p9` to `1223-1527-p2`). **Verdict: accepted.** Merged to `main` as `0dbd8644`.

## What was reviewed

- `story/MODEL-1` at `410c9940`, on `e0734add`. `git diff main...story/MODEL-1 | sha256sum` = `a5df5a3a0a4dbcba…`, 28 files. This review changed no
  product code or test. Outside `docs/planning` the merge is identical to the branch.
- Read: the whole diff but the generated map files; the replay script and both test files; and around them the filings classifier, the pre-open check
  and what a shock starts, the chat's model call and the bench's copy of its loop, the users of the cost rates, and the dated list's readers.

## The contract checked

A tier or role moves to `deepseek-v4.1-flash-1214` only where its own gate, written before the run, passed. The rest stays. Nothing else changes.

## Independent checks

1. **Every gate counted again from the raw rows, by code written without the judge's.** Same figures: R1 D 0.014 and 0.007; R2 D 0.061, 0.112, 0.112
   (lower bounds -0.010, 0.031, 0.031); resolver 56 against 28 of 120; distillation 9 against 69 of 112 unusable; IPO 116 against 117; chat and shock
   level. No row missing, each arm went to the model it names, and one prompt a stock.
2. **The filings bench of 15 Dec, from the raw answers and the labels:** 1214 and 1017 each agree on 134 of 153, neither reads one wrongly as high and
   negative, each misses 1 of the 2 true ones; bulk 108, 1 wrong, 1 missed. The longest 1214 answer is 773 tokens of 1,800 allowed, at up to
   12 items a call, as in production: the cut-offs that failed the bulk tier do not reach filings.
3. **Borderline nights, which the shock gate did not hold** (its three written nights are extremes): six new ones, from a 0.6% fall to a 2.1% fall, a
   tariff, a border strike and a surprise rate cut, 5 times on each model with the product's prompt and settings (60 small calls from production's
   container at 16:12 IST, nothing written). Both models are on the same side of the 0.7 threshold, with the same direction, in all 60.
   1214's lowest shock reading is 0.70, so it sits on the line there; 1017's is 0.72.
4. **Eight wrong implementations,** one at a time in a scratch worktree (bulk moved too, filings left on 1017, either code default left, no price, and
   three breaks of the judge): every one was caught.
5. **OpenRouter's public listing, 23 Dec:** 1214 costs $0.019 and $0.13, as configured; reasoning is optional; 68 hosts, all take tools, 4 do not
   promise `response_format`. No variable in production names a model, so `config.yaml` decides.
6. **Traced:** cost rates feed only the records of cost, no limit. The chat's fallback is still another vendor. No code depends on the old name.

**The gate itself** (the receipt asks): an allowance of 0.05 and a bootstrap bound are a fair reading of "within mimo's own noise" for 49 to 73
stocks. Reasoning fails by twice the allowance on two of three measures, so no reasonable version of the rule would pass it.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low | `config/decision_changes.yaml` | PR-044 has no line though it changes what half the dives read from 26 Dec, so it needs one (the receipt's question). Other accepted changes since 11 Dec are missing too, for example FIX-071 | **B-338** |
| 2 | low | `config.yaml`, note above `events.model` | The new note leaves out that the model misses 1 of the 2 true high negative filings; the old one said it | M7 and the Atlas say it; put it back with the next change of that file (in B-338) |

No critical, high or medium finding.

## Commands and results

- Focused, on `410c9940`: the story's two files, model costs, PR-012's two files and the period view: 157 passed. Broad-except guard OK.
- On `main` after the merge: the map's guard and the records' tests, 535 passed.
- **The full suite was not run again by this review.** The builder's run on `410c9940` passed (11,158; browser 62); since then only
  planning records changed. The runner runs the suite on the exact commit before the push.
- Not exercised: the product on 1214 with live filings, briefs and chats. `MODEL-1-W1` is the first look.

## Acceptance checklist

Names resolve to priced entries and nothing else moved: yes, tested. Each tier behind its own gate, a failed one recorded: yes. Another vendor as the chat's
fallback: yes, tested. Suite and guards: yes. Watch after the deploy: filed.

## Production verification (`MODEL-1-W1`, after the push and deploy)

Read only, on or after Wed 30 Dec (four trading days on 1214 if it deploys on 24 Dec). `llm_calls` from the deploy, by caller: `preopen_check`,
`company_events`, `plain_reasons`, `morning_brief`, `ui_chat` (no chat row is not a failure: nobody may have asked). **Pass:** those callers run on 1214 (chat
rows on mimo are its fallback: count them); at most 1 failed call in 20 for each; the brief uses the model's words on at least 3 of 4 days; no
"LLM shock rating failed" line; no NSE filing read high and negative that is routine. `/tmp/model1` is gone with the old container.
If the push is not live by 24 Dec 09:15 IST, set MODEL-1's date in `config/decision_changes.yaml` to the first day live.

## Production read, 1 Jan 2027 (read 1 Jan 2027, 08:02 IST, autopilot `0101-0758-p3`; read-only, CLAUDE.md section 9)

`MODEL-1-W1` **passed.** Since 24 Dec all four callers ran on `deepseek-v4.1-flash-1214` alone and none of their calls failed: filings 171, purchase sentences 15, briefs 10, pre-open check 6. Nobody used the chat, so its calls are not seen. Every brief of the five mornings (24 to 31 Dec), both books, used the model's words; none was rejected. No 'LLM shock rating failed' line; the pre-open check flagged nothing on any day. One NSE filing was read high and negative: VRLLOG's finance chief resigned (30 Dec), which is no routine filing. Seen beside it, from the news: two small tax demands (Uno Minda ₹1.36 crore, Navin Fluorine ₹5.96 crore) were read high and negative; since FIX-092 an order or a demand sells nothing by itself. `/tmp/model1` is gone.
