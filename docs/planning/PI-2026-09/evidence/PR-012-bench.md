# PR-012 — the role bench of 9 Dec 2026, and what the rule chose

Measures only, no model or input text. Written by `scripts/role_bench.py decide` on 10 Dec 2026
from the run of 9 Dec (240 calls, 0 errors), the labelled set and the blind scores; the
[receipt](PR-012-implementation.md) says how each was made. "Quality" is the blind score (1 to 5)
for explain, agreement with the 153 labels for events, and the share of answers shown for brief.

**A model judged the explanations, not the owner** (the owner's word, 9 Dec 2026: a blind Opus
judge, not one of the four candidates, without the key).

Run 2026-12-09T00:12:36+00:00 to 2026-12-09T00:21:03+00:00; spent $0.0927; prices as of 2026-12-09T00:12:36+00:00; inputs a6516f273cebd5bd; labels a35e7042d64463ca.

## explain

| model | calls | errors | valid JSON | shown | grounding | banned | facts/ans | chars/ans | latency s | $/call | $/answer | quality | gates |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| deepseek/deepseek-v4-flash | 20 | 0 | 100% | 100% | 0 | 0% | 4.05 | 224 | 1.2 | 0.000066 | 0.000066 | 2.500 | - |
| xiaomi/mimo-v2.6-pro | 20 | 0 | 100% | 100% | 0 | 0% | 6.90 | 297 | 1.3 | 0.000367 | 0.000367 | 2.800 | - |
| deepseek/deepseek-v4.1-flash-1017 | 20 | 0 | 100% | 100% | 0 | 0% | 6.55 | 256 | 0.9 | 0.000028 | 0.000028 | 3.300 | - |
| deepseek/deepseek-v4-pro | 20 | 0 | 100% | 95% | 0 | 0% | 5.40 | 273 | 1.0 | 0.000646 | 0.000646 | 2.700 | - |

Choice: **deepseek/deepseek-v4.1-flash-1017** (cheapest per answer within 10% of the best qualifying model; best 3.3, bar 2.9699999999999998).

## events

| model | calls | errors | valid JSON | shown | grounding | banned | facts/ans | chars/ans | latency s | $/call | $/answer | quality | gates |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| deepseek/deepseek-v4-flash | 20 | 0 | 100% | 100% | 0 | 1% | 4.00 | 604 | 2.9 | 0.000167 | 0.000167 | 0.693 | - |
| xiaomi/mimo-v2.6-pro | 20 | 0 | 100% | 100% | 1 | 1% | 4.55 | 823 | 4.3 | 0.000801 | 0.000801 | 0.902 | 1 grounding violation(s) |
| deepseek/deepseek-v4.1-flash-1017 | 20 | 0 | 100% | 100% | 0 | 1% | 4.40 | 739 | 2.3 | 0.000112 | 0.000112 | 0.810 | - |
| deepseek/deepseek-v4-pro | 20 | 0 | 80% | 100% | 0 | 1% | 4.25 | 750 | 3.9 | 0.001563 | 0.001563 | 0.797 | - |

| model | labelled | agree | false high neg | missed high neg | routine high neg |
|---|---|---|---|---|---|
| deepseek/deepseek-v4-flash | 153 | 106 | 5 | 0 | 0 |
| xiaomi/mimo-v2.6-pro | 153 | 138 | 1 | 1 | 0 |
| deepseek/deepseek-v4.1-flash-1017 | 153 | 124 | 3 | 1 | 0 |
| deepseek/deepseek-v4-pro | 153 | 122 | 0 | 1 | 0 |

Choice: **deepseek/deepseek-v4.1-flash-1017** (cheapest per answer within 10% of the best qualifying model; best 0.8104575163398693, bar 0.7294117647058824).

## brief

| model | calls | errors | valid JSON | shown | grounding | banned | facts/ans | chars/ans | latency s | $/call | $/answer | quality | gates |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| deepseek/deepseek-v4-flash | 20 | 0 | 100% | 100% | 0 | 0% | 1.30 | 300 | 1.5 | 0.000053 | 0.000053 | 1.000 | - |
| xiaomi/mimo-v2.6-pro | 20 | 0 | 100% | 95% | 1 | 0% | 3.00 | 410 | 2.8 | 0.000280 | 0.000280 | 0.950 | 1 grounding violation(s) |
| deepseek/deepseek-v4.1-flash-1017 | 20 | 0 | 100% | 100% | 0 | 0% | 1.15 | 336 | 1.4 | 0.000025 | 0.000025 | 1.000 | - |
| deepseek/deepseek-v4-pro | 20 | 0 | 80% | 80% | 0 | 0% | 1.55 | 283 | 1.6 | 0.000527 | 0.000527 | 0.800 | - |

Choice: **deepseek/deepseek-v4.1-flash-1017** (cheapest per answer within 10% of the best qualifying model; best 1.0, bar 0.9).
