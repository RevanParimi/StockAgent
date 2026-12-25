"""
agents/signal_aggregator.py
============================
Signal Aggregator — the final stage of every analysis path (FIX-042: its prompt
names the path's own stocks and dimensions).

Responsibilities:
  1. Apply configured weights to each sub-agent's score
  2. Detect conflicts between agent scores (score delta > 0.3)
  3. Call LLM to resolve conflicts and produce an investment thesis
  4. Return a FinalReport with verdict, conviction drivers, and risks
"""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import date

from backend.shared.config import settings  # migrated
from backend.shared.schemas.pipeline import (  # migrated
    AgentOutput,
    FinalReport,
    WeightedAgentScore,
)
from backend.shared.prompts import signal_aggregator as P  # migrated
from services.clients.llm_client import JSON_MODE_EXTRA_BODY, get_llm_client
from services.data.stores.run_logger import log_llm_call

logger = logging.getLogger(__name__)

# Minimum score difference between two agents to flag a conflict
CONFLICT_THRESHOLD = 0.30

# How the thesis of a report begins when the model's answer could not be read.
AGGREGATION_FAILED = "Aggregation failed:"


def answer_unread(report) -> bool:
    """True when the report holds no answer of the model's: its reply could not
    be parsed, or it was empty ("{}" parses as a 0.50 NEUTRAL with no thesis)."""
    thesis = str(report.investment_thesis or "").strip()
    return not thesis or thesis.startswith(AGGREGATION_FAILED)


def extract_valuation_fields(agent_outputs: dict[str, AgentOutput]) -> dict:
    """
    Pull the valuation/price-target extras from agent_outputs["valuation_catalyst"].

    Single extraction point shared by the legacy and unified analyst paths
    (2026-06-12 redesign) — same keys, same defaults as the previous
    hardcoded pull in `_parse`. Accepts either AgentOutput instances or
    plain dicts (e.g. from `model_dump()`).

    Returns a dict with keys: price_target, recovery_timeline_quarters,
    undervalued_by_pct, discount_reason, recovery_catalysts.
    """
    price_target = None
    recovery_quarters = None
    undervalued_pct = None
    discount_reason = None
    recovery_catalysts: list[str] = []

    vc_output = agent_outputs.get("valuation_catalyst")
    if vc_output is not None:
        vc = vc_output if isinstance(vc_output, dict) else vc_output.model_dump()
        price_target = vc.get("price_target")
        recovery_quarters = vc.get("recovery_timeline_quarters")
        raw_disc = vc.get("current_discount_pct")
        if raw_disc is not None:
            undervalued_pct = -float(raw_disc)
        discount_reason = vc.get("discount_reason")
        recovery_catalysts = vc.get("recovery_catalysts", [])

    return {
        "price_target": float(price_target) if price_target is not None else None,
        "recovery_timeline_quarters": int(recovery_quarters) if recovery_quarters is not None else None,
        "undervalued_by_pct": float(undervalued_pct) if undervalued_pct is not None else None,
        "discount_reason": str(discount_reason) if discount_reason else None,
        "recovery_catalysts": recovery_catalysts,
    }


def path_dimensions(sector: str, agent_outputs: dict) -> tuple[list[str], bool]:
    """FIX-042: the dimensions the aggregator's prompt names for `sector`'s
    path, in its spec's order, and whether the path asks the valuation
    extras. A sector without a spec (none reaches here in production: it gets
    no analysis first) names the dimensions it was handed, with no extras."""
    from backend.shared.pipeline.unified_analyst import SECTOR_SPECS

    spec = SECTOR_SPECS.get(sector)
    if spec is None:
        return list(agent_outputs), False
    return list(spec.classes), bool(spec.has_valuation_extras)


class SignalAggregator:
    """
    Combines outputs from the five sub-agents into a single stock verdict.
    Not a subclass of BaseAgent because it has a different input signature.
    """

    def __init__(self) -> None:
        self._client = get_llm_client()
        self._last_prompt_tokens: int = 0
        self._last_completion_tokens: int = 0

    def run(
        self,
        ticker: str,
        company_name: str,
        agent_outputs: dict[str, AgentOutput],
        learned_weights: dict[str, float] | None = None,
        run_id: str = "",
        sector: str = "",
        record_shadow: bool = True,
    ) -> FinalReport:
        """
        Parameters
        ----------
        learned_weights : dict | None
            If provided (from WeightMemory), overrides settings.AGENT_WEIGHTS for
            this run only.  Used by generate_forecast.py and daily_review.py to
            inject ticker-specific earned weights without mutating global config.
        record_shadow : bool
            False writes no verdict-shadow row (PR-025's second run, whose
            answer must never be read back as the analysis's verdict).
        """
        logger.info("[SignalAggregator] Aggregating %d agent signals for %s", len(agent_outputs), ticker)

        if learned_weights:
            weights = learned_weights
            logger.info(
                "[SignalAggregator] Using learned weights for %s: %s",
                ticker,
                {k: round(v, 4) for k, v in learned_weights.items()},
            )
        else:
            weights = settings.AGENT_WEIGHTS
        weighted_scores: dict[str, WeightedAgentScore] = {}
        weighted_sum = 0.0
        weight_total = 0.0

        excluded: set[str] = set()
        for agent_name, output in agent_outputs.items():
            w = weights.get(agent_name, 0.0)
            ws = WeightedAgentScore(
                raw=output.overall_score,
                weight=w,
                weighted=round(output.overall_score * w, 4),
            )
            weighted_scores[agent_name] = ws
            # An errored/no-data output carries a fabricated neutral 0.5, not a
            # real score — including it drags the composite toward NEUTRAL and
            # pollutes the shadow lane. Exclude it and renormalize over the
            # dimensions that actually produced a score.
            if output.error:
                excluded.add(agent_name)
                continue
            weighted_sum += ws.weighted
            weight_total += w
        if excluded:
            logger.warning(
                "[SignalAggregator] %s: %d/%d dimensions excluded from composite (errored): %s",
                ticker, len(excluded), len(agent_outputs), sorted(excluded),
            )

        # Normalise in case weights don't sum to exactly 1.0
        # (weight_total == 0 also covers the all-dimensions-errored case)
        composite = weighted_sum / weight_total if weight_total else 0.5
        composite = max(0.0, min(1.0, composite))

        conflicts = self._detect_conflicts(agent_outputs)

        # Build the block of scores for the prompt
        score_lines = []
        for name, ws in weighted_scores.items():
            if name in excluded:
                score_lines.append(
                    f"  {name}: EXCLUDED (no data / parse error — not scored)"
                )
                continue
            score_lines.append(
                f"  {name}: raw={ws.raw:.3f}, weight={ws.weight:.2f}, "
                f"weighted={ws.weighted:.4f}"
            )
        agent_scores_block = "\n".join(score_lines)

        # Build narrative block from agent outputs (new: enables cross-agent synthesis)
        narrative_block = self._build_narrative_block(agent_outputs)

        # FIX-042: the prompt names this path's stocks and dimensions (its
        # spec in SECTOR_SPECS, the one list), never another path's.
        dimensions, valuation_extras = path_dimensions(sector, agent_outputs)
        system_prompt, user_prompt = P.build_prompts(
            sector=sector,
            dimensions=dimensions,
            valuation_extras=valuation_extras,
            ticker=ticker,
            company_name=company_name,
            agent_scores_block=agent_scores_block,
            agent_narratives=narrative_block,
            weighted_score=composite,
            conflict_flags=conflicts if conflicts else "None",
            report_date=str(date.today()),
        )

        t0 = time.time()
        try:
            raw = self._call_llm(system_prompt, user_prompt)
        except Exception as exc:
            # SA-035 step B: the failed call is recorded, with the class the
            # client's observer saw; the same exception goes on to the caller.
            log_llm_call(
                run_id=run_id, ticker=ticker, phase="aggregation",
                agent_name=None, model=settings.LLM_MODEL_REASONING,
                prompt_tokens=0, completion_tokens=0,
                duration_ms=(time.time() - t0) * 1000, cost_usd=0.0,
                error=type(exc).__name__,
            )
            raise
        duration_ms = (time.time() - t0) * 1000

        cost = settings.llm_cost_usd(
            settings.LLM_MODEL_REASONING,
            self._last_prompt_tokens, self._last_completion_tokens,
        )
        log_llm_call(
            run_id=run_id, ticker=ticker, phase="aggregation",
            agent_name=None, model=settings.LLM_MODEL_REASONING,
            prompt_tokens=self._last_prompt_tokens,
            completion_tokens=self._last_completion_tokens,
            duration_ms=duration_ms, cost_usd=cost,
        )
        report = self._parse(raw, ticker, company_name, weighted_scores, agent_outputs)
        # AUD-077/AUD-117 hard-bind. Capture the RAW LLM verdict FIRST so the
        # shadow lane keeps comparing raw-LLM vs threshold even after the bind.
        raw_llm_verdict = report.verdict
        from backend.shared.pipeline.verdict_shadow import (
            log_verdict_shadow,
            verdict_from_composite,
        )
        if record_shadow:
            log_verdict_shadow(
                ticker=ticker,
                composite=composite,
                llm_verdict=raw_llm_verdict,
                llm_final_score=report.final_score,
                learned_weights_used=bool(learned_weights),
                sector=sector,
            )
        # PR-047: the model's own verdict is kept beside the bound one, bound
        # or not, so a buy door can require both (`shelf.verdict_wait`).
        report.model_verdict = str(raw_llm_verdict or "")
        # Bind only the categorical verdict to the learned composite; final_score
        # is left as the LLM's (it feeds base_confidence -> MC path width, so the
        # price path is undisturbed). Deterministic verdict unblocks AUD-098.
        if settings.RL_HARD_BIND_VERDICT_ENABLED:
            report.verdict = verdict_from_composite(composite)
        return report

    # ------------------------------------------------------------------
    # Narrative block — collates per-agent insights for cross-context synthesis
    # ------------------------------------------------------------------

    def _build_narrative_block(self, agent_outputs: dict[str, AgentOutput]) -> str:
        """Collate key insights from each agent for cross-context synthesis in the aggregation prompt."""
        lines: list[str] = []
        for name, out in agent_outputs.items():
            if out.error:
                continue
            lines.append(f"\n[{name.upper()}] score={out.overall_score:.2f}")
            if out.summary:
                lines.append(f"  Narrative: {out.summary}")
            ticker_vs_peers = getattr(out, "ticker_vs_peers", "")
            if ticker_vs_peers:
                lines.append(f"  vs Peers: {ticker_vs_peers}")
            bull_case_if = getattr(out, "bull_case_if", "")
            if bull_case_if:
                lines.append(f"  Bull if: {bull_case_if}")
            bear_case_if = getattr(out, "bear_case_if", "")
            if bear_case_if:
                lines.append(f"  Bear if: {bear_case_if}")
            what_changed = getattr(out, "what_changed", "")
            if what_changed:
                lines.append(f"  Changed: {what_changed}")
        return "\n".join(lines) if lines else "No agent narratives available."

    # ------------------------------------------------------------------
    # Conflict detection
    # ------------------------------------------------------------------

    def _detect_conflicts(self, agent_outputs: dict[str, AgentOutput]) -> list[str]:
        # Errored outputs carry a fabricated 0.5 — comparing them against real
        # scores would flag phantom conflicts, so only score real outputs.
        scores = {k: v.overall_score for k, v in agent_outputs.items() if not v.error}
        names = list(scores.keys())
        conflicts: list[str] = []
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = names[i], names[j]
                diff = abs(scores[a] - scores[b])
                if diff >= CONFLICT_THRESHOLD:
                    conflicts.append(
                        f"{a}({scores[a]:.2f}) vs {b}({scores[b]:.2f}): delta={diff:.2f}"
                    )
        return conflicts

    # ------------------------------------------------------------------
    # LLM call
    # ------------------------------------------------------------------

    def _call_llm(self, system_prompt: str, user_prompt: str) -> str:
        response = self._client.chat.completions.create(
            model=settings.LLM_MODEL_REASONING,
            temperature=settings.LLM_TEMPERATURE,
            max_tokens=settings.LLM_MAX_TOKENS,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            extra_body=JSON_MODE_EXTRA_BODY,
        )
        if response.usage:
            self._last_prompt_tokens = response.usage.prompt_tokens
            self._last_completion_tokens = response.usage.completion_tokens
        return response.choices[0].message.content or "{}"

    # ------------------------------------------------------------------
    # Output parsing
    # ------------------------------------------------------------------

    def _parse(
        self,
        raw: str,
        ticker: str,
        company_name: str,
        weighted_scores: dict[str, WeightedAgentScore],
        agent_outputs: dict[str, AgentOutput],
    ) -> FinalReport:
        try:
            stripped = (raw or "").strip()
            if stripped.startswith("```"):
                stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
                stripped = re.sub(r"\s*```\s*$", "", stripped).strip()
            data = json.loads(stripped)

            valuation_fields = extract_valuation_fields(agent_outputs)

            return FinalReport(
                ticker=ticker,
                company_name=company_name,
                final_score=max(0.0, min(1.0, float(data.get("final_score", 0.5)))),
                verdict=data.get("verdict", "NEUTRAL"),
                weighted_agent_scores=weighted_scores,
                conflicts_resolved=data.get("conflicts_resolved", []),
                conviction_drivers=data.get("conviction_drivers", []),
                top_risks=data.get("top_risks", []),
                executive_summary=data.get("executive_summary", ""),
                investment_thesis=data.get("investment_thesis", ""),
                report_date=data.get("report_date", str(date.today())),
                **valuation_fields,
                agent_outputs={k: v.model_dump() for k, v in agent_outputs.items()},
            )
        except Exception as exc:
            logger.error("[SignalAggregator] Parse error: %s\nRaw: %s", exc, raw[:500])
            return FinalReport(
                ticker=ticker,
                company_name=company_name,
                final_score=0.5,
                verdict="NEUTRAL",
                weighted_agent_scores=weighted_scores,
                investment_thesis=f"{AGGREGATION_FAILED} {exc}",
                report_date=str(date.today()),
                agent_outputs={k: v.model_dump() for k, v in agent_outputs.items()},
            )
