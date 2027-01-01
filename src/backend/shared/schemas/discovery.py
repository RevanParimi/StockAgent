"""
Compass Phase B — Discovery Engine schemas (spec §6).

Everything the funnel persists: weekly ScreenResult (quant stage), DeepDiveResult
(LLM stage) and the Discovery Shelf. All output copy is research/analysis,
never "advice"; every idea carries an invalidation_level (spec §9.4).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class DiscoveryCandidate(BaseModel):
    """One guard-passed symbol from the weekly quant screen."""
    symbol: str
    close: float
    composite: float                       # weighted percentile-rank blend, 0-1
    signal_ranks: dict[str, float] = Field(default_factory=dict)
    flags: list[str] = Field(default_factory=list)


class ScreenResult(BaseModel):
    """Stage-1 output: ~2000 universe -> ranked, guarded candidates."""
    screen_date: str                       # ISO: the EOD day the screen read
    # PR-017: the day the screen ran (its first actionable open is the next
    # session's); "" on files written before it was recorded.
    run_date: str = ""
    universe_size: int
    shortlist_size: int
    candidates: list[DiscoveryCandidate] = Field(default_factory=list)
    rejected: dict[str, list[str]] = Field(default_factory=dict)   # symbol -> gates
    dark_signals: list[str] = Field(default_factory=list)
    degraded_checks: list[str] = Field(default_factory=list)


class SectorReading(BaseModel):
    """How a deep dive named its stock's sector key (FIX-026). The dive's own
    analysis call answers a key from the configured list; the key stored as
    `sector` is that answer unless the stock already had one (`source`).
    Example: {"answer": "Pharmaceuticals", "problem": "not_a_key"} is an
    idea filed under the "generic" graph whose key nobody has named yet."""
    answer: str = ""                       # the key the analysis answered, as written; "" = none
    reason: str = ""                       # its one-line reason
    yahoo_fits: bool | None = None         # the analysis's view of Yahoo's labels; None = no view
    # Why the answer named no key: "" (it did), "no_answer", "malformed",
    # "not_a_key", "generic_without_reason".
    problem: str = ""
    yahoo_gap: bool = False                # Yahoo gave neither a sector nor an industry
    # Where `sector` came from: "analysis" (this answer), "managed" (the
    # managed record), "ticker_map" (the registry's map), "earlier" (the
    # idea's key, named before by an analysis), "unnamed" (nothing named one).
    source: str = "analysis"
    # FIX-030: the ISO date of the dive whose analysis named the stored key,
    # carried while later dives keep it ("earlier"); "" = no analysis named
    # it (a managed or ticker-map key, none, or a reading from before FIX-030).
    named_on: str = ""


class DeepDiveResult(BaseModel):
    """Stage-3 output: unified-analyst one-call conviction on a candidate."""
    symbol: str
    sector: str
    graph: Literal["native", "generic"]
    conviction: float                      # FinalReport.final_score, 0-1
    verdict: str
    # PR-047: the model's own verdict (FinalReport.model_verdict); `verdict`
    # is the composite's band. The shelf takes a dive only when both are a
    # BUY. "" = not recorded.
    model_verdict: str = ""
    thesis: str
    entry_low: float
    entry_high: float
    invalidation_level: float              # "thesis dead below X" (spec §9.4)
    close: float
    composite: float
    dive_date: str                         # ISO
    data_gate: str = ""                    # SA-003 gate status of the dive's run
    # The company's market sector and industry (Yahoo Finance's classification):
    # evidence for the analysis's sector answer, shown beside it. "" = unknown.
    market_sector: str = ""
    industry: str = ""
    # FIX-026: how `sector` was named. `graph` is the graph that ran.
    sector_reading: SectorReading | None = None
    # FIX-033: the symbol the analysis was of (its report's ticker); the dive
    # keeps a result only when it is `symbol`. "" = not recorded.
    analysed_symbol: str = ""
    # PR-044: whether the analysis read the second search's excerpts: the
    # engine's name ("exa": it answered, whatever was usable), "control" (the
    # half that reads none), "exa:failed" (it was to read and could not, so it
    # is on neither side of the grades), "" (the switch is off).
    second_search: str = ""
    # PR-044: the analysis model, so grades are never compared across models
    # unseen. "" = not recorded.
    model: str = ""
    # DATA-4: the run id of the analysis this result is of. "" = not recorded.
    source_run_id: str = ""
    # DATA-4: what was running when the dive was made (versions.py). {} = not recorded.
    versions: dict = Field(default_factory=dict)


class ShelfIdea(BaseModel):
    symbol: str
    # The sector key: SA-050's sector cap, the shelf's per-sector cap and the
    # paper lane's store all read it. "generic" with a reading whose `problem`
    # is set means no key is named yet (core/discovery/sector_naming.py).
    sector: str
    graph: Literal["native", "generic"] = "generic"
    market_sector: str = ""                # Yahoo's sector, evidence only; "" = unknown
    industry: str = ""
    # FIX-026: how `sector` was named; None = shelved before FIX-026.
    sector_reading: SectorReading | None = None
    # FIX-030: re-dives in a row that left the idea with no sector key;
    # `discovery.max_unnamed_redives` of them drop it. 0 once one names it.
    unnamed_redives: int = 0
    added: str                             # ISO date
    conviction: float
    verdict: str = ""
    # PR-047: the model's own verdict of the idea's latest analysis; `verdict`
    # is the composite's band. Every buy door needs both to be a BUY
    # (`shelf.verdict_wait`). "" = shelved before PR-047 and not yet read from
    # the verdict-shadow log (`shelf.with_model_verdicts`): nothing buys it.
    model_verdict: str = ""
    thesis: str = ""
    entry_low: float = 0.0
    entry_high: float = 0.0
    invalidation_level: float = 0.0
    close_at_add: float = 0.0
    status: Literal["active", "promoted", "dropped"] = "active"
    paper_cycle_id: str = ""
    last_paper_review: str = ""            # ISO date of last paper review
    source_screen_date: str = ""
    # SA-003: gate status of the latest deep dive of this idea; "" = shelved
    # before the gate existed (unverified: not a SWITCH destination in enforce).
    data_gate: str = ""
    # ISO date of the latest deep dive; "" = the one that shelved it
    # (source_screen_date). A re-dive refreshes the conviction, band and gate
    # in place and restarts the rotation clock (stale_days counts from here).
    # `added` stays, so the auditor's shelf grades count from the day the idea
    # was shelved.
    dived: str = ""
    # "watchlist": a user's own watchlist BUY offered as a buy candidate for
    # that user's portfolio. Built per review, never stored on the shelf.
    source: Literal["discovery", "watchlist"] = "discovery"
    # FIX-024: a watchlist idea's analysis time (ISO, IST offset), so a buy
    # at a session's close counts it only when it was made before that close.
    # "" for a deep dive, which keeps only its day (shelf.decision_time).
    analysed_at: str = ""
    # FIX-033: the symbol the idea's analysis was of: its deep dive's report
    # (or a watchlist idea's score-history row). Every buy door refuses an
    # idea whose analysis is of another symbol (`shelf.analysis_of_other`).
    # "" = shelved before FIX-033 and not yet verified (`verify_analyses`).
    analysed_symbol: str = ""
    # DATA-4: the run id of the analysis the idea's verdict is from: its latest
    # deep dive's, or a watchlist idea's own. "" = not known.
    source_run_id: str = ""


class Shelf(BaseModel):
    ideas: list[ShelfIdea] = Field(default_factory=list)
    updated_at: str = ""


class LockinEvent(BaseModel):
    """One IPO lock-in expiry cliff (spec §6.2: supply risk — flag, don't buy into)."""
    symbol: str
    expiry: str                            # ISO date
    kind: Literal["anchor_50pct", "anchor_remaining", "pre_ipo_6mo"]
