"""
prompts/signal_aggregator.py
=============================
Prompt templates for the Signal Aggregator (weighted fusion + conflict resolution).

FIX-042 (3 Dec 2026): one template, filled per analysis path by `build_prompts`.
The path's words come from SECTOR_LABELS and its dimensions from the caller,
which reads them from `unified_analyst.SECTOR_SPECS` (the one list). Wording
that belongs to one path is filled in only on that path: the automobile
cross-agent example, and the valuation_catalyst extras on a path whose spec
has them. The answer's shape asks only for keys the parser reads, plus the
ticker and company name, and the valuation keys where the extras are asked.

This module imports nothing from the product, so FIX-042's replay can ship it
to production as source (scripts/research/fix042_replay.py).
"""

from __future__ import annotations

# The words that name each analysis path's stocks; the keys are
# unified_analyst.SECTOR_SPECS's (a test holds the two sets equal).
SECTOR_LABELS: dict[str, str] = {
    "automobile": "Indian automobile stocks",
    "banking_bfsi": "Indian banking and financial-services (BFSI) stocks",
    "it_sector": "Indian IT services stocks",
    "renewable_energy": "Indian renewable-energy and power-utility stocks",
    "generic": "Indian-listed stocks from sectors without a specialised method "
               "(a sector-agnostic framework)",
}

# A run whose path has no label (none reaches the aggregator in production:
# an unknown sector gets no analysis first) is described in neutral words.
FALLBACK_LABEL = "Indian-listed stocks"

# Instruction 3's worked example, where a path has its own.
CROSS_AGENT_EXAMPLES: dict[str, str] = {
    "automobile": "if sales_demand sees inventory rising AND raw_materials sees costs stable,\n"
                  "   ask whether it is demand-driven or supply push — name which.",
}
DEFAULT_CROSS_AGENT_EXAMPLE = ("when two agents' narratives bear on the same driver, say what they\n"
                               "   imply together — name the agents.")

# The dimension the valuation extras attach to (unified_analyst's
# _VALUATION_EXTRA_DIMENSION); asked for only where the path's spec has them.
VALUATION_DIMENSION = "valuation_catalyst"

SYSTEM_PROMPT = """You are a senior portfolio manager synthesising multi-dimensional research signals
for {sector_label}. You receive scored outputs from {agent_count} specialist agents:
{agent_list}

Your job is to:
  - Apply the configured weight to each agent score
  - Detect and resolve conflicts (e.g., bullish fundamentals vs bearish macro)
  - Produce a final composite score and a clear investment verdict
  - Highlight the top 3 conviction drivers and top 3 risk factors
{valuation_job}
Be decisive. Investors rely on your synthesis to act.
"""

_VALUATION_JOB = """  - If valuation_catalyst agent output is available, include its price target,
    recovery timeline, and undervaluation percentage in the final JSON
"""

AGGREGATION_PROMPT = """Synthesise the following agent outputs for stock **{ticker}** ({company_name}).

Agent scores and weights:
{agent_scores_block}

Weighted composite score (pre-calculated): {weighted_score:.3f}

Conflict flags detected: {conflict_flags}

AGENT NARRATIVES (use for cross-context synthesis):
{agent_narratives}

SYNTHESIS INSTRUCTIONS:
1. Confirm or adjust the weighted score if conflicts materially alter the outlook.
2. Map the final score to a verdict: STRONG BUY / BUY / NEUTRAL / SELL / STRONG SELL.
3. Connect cross-agent dots: {cross_agent_example}
4. Identify confirmation: if 3+ agents cite the same risk, it is a conviction driver — elevate it in top_risks.
5. Identify contradiction: if fundamentals is bullish but macro is bearish, explain why one wins near-term
   in conflicts_resolved.
6. For investment_thesis: write 2-3 sentences a sophisticated investor would find actionable,
   citing specific numbers from the narratives above (e.g. margins, P/E, market share %).
{valuation_instruction}
Return ONLY valid JSON:
{{
  "ticker": "{ticker}",
  "company_name": "{company_name}",
  "final_score": <float 0.0-1.0>,
  "verdict": "<STRONG BUY | BUY | NEUTRAL | SELL | STRONG SELL>",
  "conflicts_resolved": [<string>, ...],
  "conviction_drivers": [<string>, <string>, <string>],
  "top_risks": [<string>, <string>, <string>],
  "executive_summary": "<1-2 plain-English sentences a beginner investor can act on>",
  "investment_thesis": "<paragraph>",
  "report_date": "{report_date}"{valuation_keys}
}}
"""

_VALUATION_INSTRUCTION = """7. If valuation_catalyst data is present in agent scores, extract and include:
   - price_target (INR, base-case recovery level)
   - recovery_timeline_quarters (integer quarters to reach price target)
   - undervalued_by_pct (positive = undervalued; pull from current_discount_pct, flip sign)
   - discount_reason (MACRO_SHOCK | FUNDAMENTAL_DECLINE | BOTH | NONE)
"""

_VALUATION_KEYS = """,
  "price_target": <float or null>,
  "recovery_timeline_quarters": <int or null>,
  "undervalued_by_pct": <float or null>,
  "discount_reason": "<MACRO_SHOCK | FUNDAMENTAL_DECLINE | BOTH | NONE | null>\""""

CONFLICT_DETECTION_PROMPT = """Given these agent scores for {ticker}:
{scores_json}

Identify any significant conflicts (score difference > 0.3 between agents) that could
materially change the investment thesis. Return a JSON list of conflict descriptions,
or an empty list if none.
"""


def build_prompts(
    *,
    sector: str,
    dimensions: list[str],
    valuation_extras: bool,
    ticker: str,
    company_name: str,
    agent_scores_block: str,
    weighted_score: float,
    conflict_flags: object,
    agent_narratives: str,
    report_date: str,
) -> tuple[str, str]:
    """The aggregator's (system, user) prompts for one run on `sector`'s path.

    `dimensions` is the path's dimension list in its spec's order;
    `valuation_extras` is the spec's `has_valuation_extras` (the valuation
    lines are asked only when it is true and the path scores
    valuation_catalyst)."""
    extras = bool(valuation_extras) and VALUATION_DIMENSION in dimensions
    system_prompt = SYSTEM_PROMPT.format(
        sector_label=SECTOR_LABELS.get(sector, FALLBACK_LABEL),
        agent_count=len(dimensions),
        agent_list="\n".join(f"  {i}. {name}" for i, name in enumerate(dimensions, 1)),
        valuation_job=_VALUATION_JOB if extras else "",
    )
    user_prompt = AGGREGATION_PROMPT.format(
        ticker=ticker,
        company_name=company_name,
        agent_scores_block=agent_scores_block,
        agent_narratives=agent_narratives,
        weighted_score=weighted_score,
        conflict_flags=conflict_flags,
        report_date=report_date,
        cross_agent_example=CROSS_AGENT_EXAMPLES.get(sector, DEFAULT_CROSS_AGENT_EXAMPLE),
        valuation_instruction=_VALUATION_INSTRUCTION if extras else "",
        valuation_keys=_VALUATION_KEYS if extras else "",
    )
    return system_prompt, user_prompt
