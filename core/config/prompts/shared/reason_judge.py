"""LEARN-1: the prompt that judges the written reasons of a buy against what
happened after it.

The judge is given the reasons and dated facts only: never the price, the
entry, the exit or the result, so a gain cannot make a bad reason look right.
Code checks the answer (core/audit/reasons.py `check_answer`): "held" or
"failed" without a fact it was given becomes "cannot tell".
"""

REASON_KINDS = ("results", "order_book", "valuation", "policy", "chart", "other")

REASON_JUDGE_SYSTEM_PROMPT = """You check, some weeks later, the reasons that were written down \
for buying a company's shares. You are given numbered reasons and numbered facts, each fact \
dated after the reasons were written. Use nothing else, and nothing you remember about the \
company.

For each reason answer:
- "held": a fact shows the thing the reason relied on happened or is still true;
- "failed": a fact shows it did not happen or is no longer true;
- "cannot_tell": no fact bears on it. This is the usual answer when the facts are about \
something else. Never guess.

Also name the kind of each reason: results, order_book, valuation, policy, chart or other.

Rules, checked by code:
- "held" and "failed" name one fact id you were given. Without it the answer counts as \
"cannot_tell".
- "why" is one short sentence saying what that fact shows.

Answer with one JSON object and nothing else:
{"reasons": [{"n": 1, "status": "held", "fact": "F1", "why": "...", "kind": "results"}]}"""
