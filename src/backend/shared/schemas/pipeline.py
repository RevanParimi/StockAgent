"""
models/schemas.py
=================
Pydantic v2 data models for all structured inputs and outputs
flowing through the Automobile Agent pipeline.
"""

from __future__ import annotations

from datetime import date
from typing import Any
from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class StockQuery(BaseModel):
    """User request passed to the orchestrator."""
    ticker: str = Field(..., description="NSE/BSE ticker symbol, e.g. 'MARUTI'")
    company_name: str = Field(default="", description="Full company name (auto-resolved if empty)")
    exchange: str = Field(default="NSE")
    analysis_date: date = Field(default_factory=date.today)
    # Pre-fetched NseIndiaApi data — set once before the data bundle is built, read-only.
    # Structure: {"announcements": [...], "board_meetings": [...], "actions": [...],
    #             "symbol_used": str, "fetched_at": str, "error": str|None}
    nse_data: dict = Field(default_factory=dict)

    @field_validator("ticker")
    @classmethod
    def upper_ticker(cls, v: str) -> str:
        return v.strip().upper()


# ---------------------------------------------------------------------------
# Per-agent sub-scores (shared structure)
# ---------------------------------------------------------------------------

class SalesDemandSubScores(BaseModel):
    fada_siam_dispatch: float = Field(ge=0.0, le=1.0)
    ev_segment_vahan: float = Field(ge=0.0, le=1.0)
    dealer_inventory: float = Field(ge=0.0, le=1.0)
    export_import: float = Field(ge=0.0, le=1.0)
    used_car_price_index: float = Field(ge=0.0, le=1.0)


class FundamentalsSubScores(BaseModel):
    revenue_ebitda_delta: float = Field(ge=0.0, le=1.0)
    margin_vs_peers: float = Field(ge=0.0, le=1.0)
    order_book_pipeline: float = Field(ge=0.0, le=1.0)
    attrition_headcount: float = Field(ge=0.0, le=1.0)
    promoter_fii_dii_flow: float = Field(ge=0.0, le=1.0)


class PatternAnalysisSubScores(BaseModel):
    price_cycle_position: float = Field(ge=0.0, le=1.0)
    seasonal_pattern: float = Field(ge=0.0, le=1.0)
    rsi_macd_bb: float = Field(ge=0.0, le=1.0)
    breakout_support_zone: float = Field(ge=0.0, le=1.0)
    peer_correlation: float = Field(ge=0.0, le=1.0)


class SentimentSubScores(BaseModel):
    news_nlp: float = Field(ge=0.0, le=1.0)
    management_tone: float = Field(ge=0.0, le=1.0)
    twitter_reddit_sentiment: float = Field(ge=0.0, le=1.0)
    youtube_view_spikes: float = Field(ge=0.0, le=1.0)
    dealer_consumer_feedback: float = Field(ge=0.0, le=1.0)


class RiskMacroSubScores(BaseModel):
    inr_usd_crude_exposure: float = Field(ge=0.0, le=1.0)
    commodity_prices: float = Field(ge=0.0, le=1.0)
    rbi_repo_emi_impact: float = Field(ge=0.0, le=1.0)
    emission_policy_risk: float = Field(ge=0.0, le=1.0)
    global_geopolitical_risk: float = Field(ge=0.0, le=1.0)


class ValuationCatalystSubScores(BaseModel):
    pe_discount_vs_peers: float = Field(ge=0.0, le=1.0)
    technical_trend: float = Field(ge=0.0, le=1.0)
    mean_reversion_potential: float = Field(ge=0.0, le=1.0)
    support_zone_strength: float = Field(ge=0.0, le=1.0)
    recovery_signal_confidence: float = Field(ge=0.0, le=1.0)


class RawMaterialsSubScores(BaseModel):
    steel_aluminium: float = Field(ge=0.0, le=1.0)
    platinum_palladium: float = Field(ge=0.0, le=1.0)
    crude_oil_polymer: float = Field(ge=0.0, le=1.0)
    power_tariff: float = Field(ge=0.0, le=1.0)
    commodities_trend: float = Field(ge=0.0, le=1.0)


class PolicyRegulatorySubScores(BaseModel):
    fame_ev_subsidy: float = Field(ge=0.0, le=1.0)
    emission_norms: float = Field(ge=0.0, le=1.0)
    union_budget_duties: float = Field(ge=0.0, le=1.0)
    pli_scheme: float = Field(ge=0.0, le=1.0)
    state_ev_incentives: float = Field(ge=0.0, le=1.0)


class CompetitiveIntelSubScores(BaseModel):
    ev_market_share: float = Field(ge=0.0, le=1.0)
    new_model_pipeline: float = Field(ge=0.0, le=1.0)
    jv_acquisitions: float = Field(ge=0.0, le=1.0)
    adas_safety_ratings: float = Field(ge=0.0, le=1.0)
    competitive_position: float = Field(ge=0.0, le=1.0)


# ---------------------------------------------------------------------------
# Individual agent outputs
# ---------------------------------------------------------------------------

class AgentOutput(BaseModel):
    """Base class for all sub-agent outputs."""
    agent: str
    ticker: str
    overall_score: float = Field(ge=0.0, le=1.0)
    key_positives: list[str] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    summary: str = ""
    data_freshness: str = ""
    raw_llm_response: str = Field(default="", exclude=True)  # not serialised in reports
    error: str | None = None
    # Telemetry (AUD-087): per-call usage, excluded from serialised reports.
    prompt_tokens: int = Field(default=0, exclude=True)
    completion_tokens: int = Field(default=0, exclude=True)
    cost_usd: float = Field(default=0.0, exclude=True)
    # Ticker-specific insight fields — all optional with defaults so existing code is unaffected
    ticker_vs_peers: str = Field(
        default="",
        description="Direct numeric comparison: e.g. 'MARUTI EBITDA 19.2% vs TATA 14.5%, M&M 16.8%'"
    )
    bull_case_if: str = Field(
        default="",
        description="Specific catalyst for score +0.15: e.g. 'Alto K10 EV captures 8% EV share by FY27'"
    )
    bear_case_if: str = Field(
        default="",
        description="Specific risk for score -0.15: e.g. 'Crude >$90 compresses margin 100-150bps'"
    )
    what_changed: str = Field(
        default="",
        description="What is materially different this cycle: e.g. 'FII holding +120bps; attrition fell 2.8%->2.3%'"
    )
    data_confidence: float = Field(
        default=0.5, ge=0.0, le=1.0,
        description="0.3=sparse data/inference; 0.7=multiple data points; 1.0=direct verified data"
    )
    # FIX-043: the sub-scores the analyst marked as having no data in the
    # bundle (sector paths). All of a dimension's marked: the dimension is
    # errored "no_data" and not scored.
    no_data_sub_scores: list[str] = Field(default_factory=list)


class SalesDemandOutput(AgentOutput):
    agent: str = "sales_demand"
    sub_scores: SalesDemandSubScores | None = None


class FundamentalsOutput(AgentOutput):
    agent: str = "fundamentals"
    sub_scores: FundamentalsSubScores | None = None


class PatternAnalysisOutput(AgentOutput):
    agent: str = "pattern_analysis"
    sub_scores: PatternAnalysisSubScores | None = None


class SentimentOutput(AgentOutput):
    agent: str = "sentiment"
    sub_scores: SentimentSubScores | None = None


class RiskMacroOutput(AgentOutput):
    agent: str = "risk_macro"
    sub_scores: RiskMacroSubScores | None = None


class RawMaterialsOutput(AgentOutput):
    agent: str = "raw_materials"
    sub_scores: RawMaterialsSubScores | None = None


class PolicyRegulatoryOutput(AgentOutput):
    agent: str = "policy_regulatory"
    sub_scores: PolicyRegulatorySubScores | None = None


class CompetitiveIntelOutput(AgentOutput):
    agent: str = "competitive_intel"
    sub_scores: CompetitiveIntelSubScores | None = None


class ValuationCatalystOutput(AgentOutput):
    agent: str = "valuation_catalyst"
    sub_scores: ValuationCatalystSubScores | None = None
    fair_value_estimate: float | None = None
    current_discount_pct: float | None = None
    discount_reason: str | None = None
    recovery_catalysts: list[str] = Field(default_factory=list)
    price_target: float | None = None
    recovery_timeline_quarters: int | None = None


# ---------------------------------------------------------------------------
# Signal Aggregator output
# ---------------------------------------------------------------------------

class WeightedAgentScore(BaseModel):
    raw: float = Field(ge=0.0, le=1.0)
    weight: float = Field(ge=0.0, le=1.0)
    weighted: float = Field(ge=0.0, le=1.0)


class DecisionGate(BaseModel):
    """
    SA-003: may this analysis act? See backend/shared/pipeline/decision_gate.py.

    actionable  every essential section verified and fresh, enough dimensions
                scored, nothing else missing
    degraded    actionable, but an ordinary enrichment (news, macro, flows, ...)
                or a dimension above the minimum share is missing
    abstain     essential price/fundamental evidence unusable, too few
                dimensions scored, or no structured provenance at all

    `enforced` is True only when the gate ran in enforce mode and abstained:
    the aggregator's verdict is then kept in `withheld_verdict` and the
    report's verdict is INSUFFICIENT DATA. In record mode the verdict stands
    and this object records what enforcement would have done.
    """
    status: str                                   # actionable | degraded | abstain
    mode: str = "record"                          # record | enforce, when decided
    enforced: bool = False
    run_id: str = ""
    reasons: list[str] = Field(default_factory=list)
    essential_unusable: dict[str, str] = Field(default_factory=dict)
    dimensions_scored: int = 0
    dimensions_expected: int = 0
    withheld_verdict: str | None = None
    # SA-008: the instrument the analysis was made on (ticker, provider symbol,
    # price basis, identity status). An unresolved identity abstains.
    identity: dict = Field(default_factory=dict)


class FinalReport(BaseModel):
    """Top-level output of the entire Automobile Agent pipeline."""
    ticker: str
    company_name: str
    final_score: float = Field(ge=0.0, le=1.0)
    # STRONG BUY | BUY | NEUTRAL | SELL | STRONG SELL, or INSUFFICIENT DATA when
    # the SA-003 gate withheld the verdict (decision_gate.enforced).
    verdict: str
    # PR-047: the aggregation model's own verdict, as it wrote it, before
    # `rl.hard_bind_verdict_enabled` binds `verdict` to the composite's band.
    # Every buy door needs both to be a BUY (core/discovery/shelf.verdict_wait).
    # "" = a report made before PR-047.
    model_verdict: str = ""
    weighted_agent_scores: dict[str, WeightedAgentScore]
    conflicts_resolved: list[str] = Field(default_factory=list)
    conviction_drivers: list[str] = Field(default_factory=list)
    top_risks: list[str] = Field(default_factory=list)
    investment_thesis: str = ""
    executive_summary: str = ""  # 1-2 plain-English sentences for beginner UI
    report_date: str = ""

    # Valuation fields (populated from valuation_catalyst agent)
    price_target: float | None = None
    recovery_timeline_quarters: int | None = None
    undervalued_by_pct: float | None = None
    discount_reason: str | None = None
    recovery_catalysts: list[str] = Field(default_factory=list)

    # Raw agent outputs attached for drill-down
    agent_outputs: dict[str, Any] = Field(default_factory=dict, exclude=False)

    # B2 (Three Loops PI): what this run actually received — per-section fetch
    # outcomes, dimensions scored vs expected, and a derived ok/degraded/hollow
    # verdict. See services/data/stores/data_health.py. None whenever
    # `observability.data_health_enabled` is off.
    data_health: dict[str, Any] | None = None

    # SA-003: whether this analysis may act, why, and the run it came from.
    # Computed whether or not the data-health row is recorded. None only on a
    # report built outside the orchestrator.
    decision_gate: DecisionGate | None = None

    # DATA-4: what was running when this analysis was made: code, model, prompt
    # and the switches that decide (backend/shared/pipeline/versions.py), and
    # when, with its zone. Empty = made before DATA-4, or outside the orchestrator.
    versions: dict[str, Any] = Field(default_factory=dict)
    made_at: str = ""

    # FIX-026: the analysis's answer to the deep dive's sector question, as the
    # model wrote it (unvalidated; core/discovery/sector_naming.py reads it).
    # None when no question was asked or the answer block is missing.
    sector_answer: Any | None = None

    def verdict_emoji(self) -> str:
        mapping = {
            "STRONG BUY": "🟢",
            "BUY": "🟩",
            "NEUTRAL": "🟡",
            "SELL": "🟧",
            "STRONG SELL": "🔴",
        }
        return mapping.get(self.verdict, "⚪")


# ---------------------------------------------------------------------------
# Pipeline run metadata
# ---------------------------------------------------------------------------

class PipelineRun(BaseModel):
    """Metadata envelope wrapping a full pipeline execution."""
    run_id: str
    query: StockQuery
    report: FinalReport | None = None
    status: str = "pending"   # pending | running | completed | failed
    duration_seconds: float = 0.0
    errors: list[str] = Field(default_factory=list)
