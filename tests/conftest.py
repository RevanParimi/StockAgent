"""
tests/conftest.py
=================
Shared pytest fixtures used across all test modules.
Covers all 9 agents: sales_demand, raw_materials, fundamentals,
pattern_analysis, sentiment, policy_regulatory, competitive_intel, risk_macro,
valuation_catalyst.
"""

from __future__ import annotations

# SA-005: the hermetic boundary (no .env, no network, no checkout data) must be
# in place before the first application import below. See tests/hermetic.py.
from tests.hermetic import (  # noqa: F401  (pytest hooks, registered from this namespace)
    pytest_report_header,
    pytest_runtest_makereport,
    pytest_runtest_setup,
    pytest_runtest_teardown,
    pytest_sessionfinish,
    pytest_sessionstart,
    pytest_terminal_summary,
    pytest_testnodedown,
)

import json
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from core.schemas.pipeline import (
    AgentOutput,
    CompetitiveIntelOutput,
    CompetitiveIntelSubScores,
    FundamentalsOutput,
    FundamentalsSubScores,
    PatternAnalysisOutput,
    PatternAnalysisSubScores,
    PolicyRegulatoryOutput,
    PolicyRegulatorySubScores,
    RawMaterialsOutput,
    RawMaterialsSubScores,
    RiskMacroOutput,
    RiskMacroSubScores,
    SalesDemandOutput,
    SalesDemandSubScores,
    SentimentOutput,
    SentimentSubScores,
    ValuationCatalystOutput,
    ValuationCatalystSubScores,
    StockQuery,
    WeightedAgentScore,
    FinalReport,
)


# ---------------------------------------------------------------------------
# Delivery isolation — no test may ever use a real transport
#
# Since SA-005 every test already runs in an empty working directory, so the
# relative data/ paths below can no longer reach the checkout. These fixtures
# stay because tests read their exact tmp_path targets.
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _auth_defaults(monkeypatch):
    """M0.1: keep the suite deterministic regardless of the developer's .env.
    base.py load_dotenv() means a local AUTH_REQUIRED=true / SCHEDULER_KEY
    would flip route auth for every test (anonymous 401s across the board).
    Pin the shipped defaults here; enforcement tests set them explicitly."""
    from core.config import settings as _settings
    monkeypatch.setattr(_settings, "AUTH_REQUIRED", False, raising=False)
    monkeypatch.delenv("SCHEDULER_KEY", raising=False)


@pytest.fixture(autouse=True)
def _no_real_deliveries(monkeypatch, tmp_path):
    """Delivery transports are inert under pytest (2026-07-16 incident: the
    AUD-050 quarantine tests emailed real [ALERT]s for fixture users u1/u9
    through live SMTP creds in the developer's .env, and test alerts polluted
    the repo's real data/delivery/alerts_sent.jsonl). Tests that exercise a
    transport re-enable the flag explicitly and mock smtplib/pywebpush;
    explicit sent_log= arguments are honored unchanged."""
    from core.config import settings as _settings
    from core.delivery import alerts as _alerts
    monkeypatch.setattr(_settings, "DELIVERY_EMAIL_ENABLED", False)
    monkeypatch.setattr(_settings, "DELIVERY_PUSH_ENABLED", False)
    _orig_sent_log_path = _alerts._sent_log_path
    monkeypatch.setattr(
        _alerts, "_sent_log_path",
        lambda sent_log=None: _orig_sent_log_path(
            sent_log or str(tmp_path / "alerts_sent.jsonl")),
    )


@pytest.fixture(autouse=True)
def _fresh_portfolio_mark_cache():
    """The Portfolio screen's price cache is per process; a test that patches the
    fetcher must not read another test's cached close."""
    import sys

    def _reset():
        _papi = sys.modules.get("services.api.routes.portfolio_api")
        if _papi is not None:                  # not imported: nothing cached, nothing to load
            _papi._reset_mark_cache()
    _reset()
    yield
    _reset()


@pytest.fixture(autouse=True)
def _no_real_plain_reasons(monkeypatch):
    """PR-007: the pipeline drafts each trade's plain words with one model call
    and reads the Nifty for a sale. In tests the call fails as an unreachable
    provider does (the template stands) and the Nifty is unread; a test of the
    drafting answers these seams itself."""
    from core.portfolio import explain as _explain

    def _offline(system, user):
        raise RuntimeError("no model under test")

    monkeypatch.setattr(_explain, "_call_model", _offline)
    monkeypatch.setattr(_explain, "_nifty_move", lambda start, end: None)


@pytest.fixture(autouse=True)
def _no_real_evidence_writes(monkeypatch, tmp_path):
    """Same rule as _no_real_deliveries, for the news-availability ledger.

    `record_news_availability` is called from run_daily_review, which the RL
    tests exercise heavily — so without this every suite run appended fixture
    tickers to the repo's real data/rl/news_availability.jsonl. On the Railway
    box that path IS the mounted volume, so a test run would corrupt live
    attribution evidence. Explicit path= arguments are honored unchanged.
    """
    from core.audit import evidence as _evidence
    _orig_path = _evidence._path
    monkeypatch.setattr(
        _evidence, "_path",
        lambda path=None: _orig_path(
            path or str(tmp_path / "news_availability.jsonl")),
    )


@pytest.fixture(autouse=True)
def _no_real_gate_writes(monkeypatch, tmp_path):
    """Same rule for SA-003's decision-gate skip log: every analysis, forecast
    and review the suite runs records its gate, and data/logs is the Railway
    volume in production. Explicit path= arguments are honored unchanged."""
    from backend.shared.pipeline import decision_gate as _gate
    _orig_path = _gate._path
    monkeypatch.setattr(
        _gate, "_path",
        lambda path=None: _orig_path(path or str(tmp_path / "decision_gate.jsonl")),
    )


@pytest.fixture(autouse=True)
def _no_case_writes(monkeypatch):
    """PR-005: a buy writes its investment case after the trade, reading the
    score history, the events, NSE's list and the price history, and calling
    the model. Off here, so a test that buys stays offline and writes
    nothing; the case's own tests switch it on with their stubs
    (tests/unit/test_investment_case_pr005.py)."""
    from core.config import settings
    monkeypatch.setattr(settings, "ADVISOR_CASE_WRITE", False)


@pytest.fixture(autouse=True)
def _no_reason_judging(monkeypatch):
    """LEARN-1: the nightly audit job judges written reasons with a model call.
    Off here, so a test of that job stays offline; the judge's own tests switch
    it on with their stubs (tests/unit/test_reasons_learn1.py)."""
    from core.audit import reasons
    monkeypatch.setattr(reasons, "enabled", lambda: False)


@pytest.fixture(autouse=True)
def _isolated_instrument_registry(monkeypatch):
    """SA-008: the suite reads an empty instrument registry unless a test
    points INSTRUMENT_REGISTRY_PATH at its own or at the shipped
    config/instruments.yaml. Suites that use TATAMOTORS as their healthy
    example keep testing data health, not the shipped identity decisions,
    and a registry edit cannot silently change unrelated tests."""
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH",
                       str(Path(__file__).parent / "fixtures" / "instruments_empty.yaml"))


@pytest.fixture(autouse=True)
def _no_watchdog_after_a_job(monkeypatch):
    """SA-034: a job run through the wrapper starts the watchdog's checks on
    a background thread, which would outlive the test that ran the job. Off
    here; its own tests switch it on
    (tests/unit/ops/test_watchdog_after_job_sa034.py)."""
    from core.ops.watchdog import after_job
    monkeypatch.setattr(after_job, "_enabled", lambda: False)


@pytest.fixture(autouse=True)
def _no_real_job_outcome_writes(monkeypatch, tmp_path):
    """Same rule for the scheduler's last-run outcomes: the daily-review job
    tests wrote the repo's real data/scheduler_job_outcomes.json, and since
    SA-004 the job also READS it (a second run for the same session merges
    with the first), so a leftover record would leak between tests."""
    from services.data.stores import job_outcomes as _outcomes
    monkeypatch.setattr(_outcomes, "_OUTCOMES_PATH", tmp_path / "scheduler_job_outcomes.json")


class SurveillanceAllClear(dict):
    """NSE's surveillance report listing every symbol as active and under no
    measure."""

    def get(self, key, default=None):
        return {"status": "A", "measures": []}


@pytest.fixture(autouse=True)
def _no_corporate_action_list(monkeypatch, tmp_path):
    """FIX-034: the price view reads NSE's corporate-action list from
    data/discovery, and the weekly cycle and the daily bhavcopy job refresh it
    from NSE. The suite reads its own empty folder and never asks NSE, unless a
    test answers `_make_nse_client` or passes a list itself. FIX-075: the
    holding sync asks it twice for a stock NSE did not answer for, with no wait
    between here. FIX-079: a screen's list is kept by the process, so each test
    starts with none."""
    from services.data.fetchers import corporate_action_list as _cal
    _cal.forget_actions()

    def _no_network():
        raise RuntimeError("no NSE client in the test suite")

    monkeypatch.setattr(_cal, "_cache_path", lambda: tmp_path / "corporate_actions.json")
    monkeypatch.setattr(_cal, "_make_nse_client", _no_network)
    monkeypatch.setattr(_cal, "_WAIT_BETWEEN_READS", 0.0)


@pytest.fixture(autouse=True)
def _no_corporate_actions_in_a_review(monkeypatch):
    """FIX-078: the daily review asks what NSE lists for the stock and grades
    nothing when it cannot be read. In the suite NSE lists nothing, unless a
    test answers `listed_actions` itself or calls the real one."""
    from core.intelligence.rl.algorithms import forecast_basis as _basis
    from core.portfolio.corp_actions import ActionRecord
    monkeypatch.setattr(_basis, "listed_actions", lambda ticker, on: ActionRecord())


@pytest.fixture(autouse=True)
def _no_market_cap_read(monkeypatch):
    """FIX-041: the portfolio run and the investment case read each holding's
    free-float market cap from Yahoo, a network read, for the stop's bucket.
    The suite's reads answer unread (the mid bucket, every stop's bucket before
    FIX-041) unless a test answers `core.portfolio.pipeline.float_mcap_read`
    or `core.portfolio.cases._float_mcap` itself, as
    test_stop_bucket_fix041.py does."""
    from core.portfolio import cases as _cases
    from core.portfolio import pipeline as _pipeline

    def _unread(symbol):
        return None, "no market cap read in the test suite"

    monkeypatch.setattr(_pipeline, "float_mcap_read", _unread)
    monkeypatch.setattr(_cases, "_float_mcap", _unread)


@pytest.fixture(autouse=True)
def _no_index_read_for_holdings_together(monkeypatch):
    """PR-027: the portfolio run's holdings-together record reads the NIFTY 50's
    closes from Yahoo, a network read. The suite's runs read no index (the row's
    `nifty_move` is null) unless a test answers
    `core.portfolio.together.nifty_returns` itself."""
    import pandas as pd

    from core.portfolio import together as _together

    monkeypatch.setattr(_together, "nifty_returns",
                        lambda sessions: pd.Series(float("nan"), index=sessions))


@pytest.fixture(autouse=True)
def _surveillance_all_clear(monkeypatch):
    """SA-049: every autopilot buy that opens a position (a SWITCH buy leg, an
    idle-cash buy) reads NSE's surveillance report, which is the NSE archive
    and data/discovery on the Railway volume. The suite's buys see a report
    that clears every symbol unless a test answers
    `core.portfolio.autopilot.surveillance_report` itself, as the SA-049
    tests do."""
    from core.portfolio import autopilot as _autopilot
    monkeypatch.setattr(_autopilot, "surveillance_report",
                        lambda session: (SurveillanceAllClear(), "2000-01-01"))


@pytest.fixture(autouse=True)
def _no_action_since_a_dive(monkeypatch):
    """FIX-084: every buy that opens a position asks NSE's list for the whole
    market whether a bonus or a split went ex since the idea's dive, and NSE's
    own list for a stock that one does not name; without an answer it buys
    nothing. The suite's buys see a list that names no stock, each of them one
    it would name, unless a test puts the real readers back, as
    test_entry_basis_fix084.py does."""
    from core.portfolio import entry_basis as _basis
    monkeypatch.setattr(_basis, "listed_actions", lambda first, on: ({}, first.isoformat(), ""))
    monkeypatch.setattr(_basis, "rows_of_unnamed", lambda code, on: ([], ""))


@pytest.fixture(autouse=True)
def _a_calm_day_for_a_switch(monkeypatch):
    """FIX-083: a SWITCH's buy reads the day's market regime, and with none
    recorded it buys nothing. A test that says nothing of the regime sees a day
    a SWITCH may buy on, and never this box's own regime file. The product's
    rule runs once the test answers `deployment.recorded_regime` or writes a
    regime file in a predictions folder of its own. FIX-083's tests put the
    rule back for every case, the missing file included
    (test_switch_in_a_crisis_fix083.py)."""
    from core.config import settings as _settings
    from core.intelligence.regime import state as _state
    from core.portfolio import deployment as _deployment
    rule, unanswered = _deployment.switch_closed, _deployment.recorded_regime
    box_folder = _settings.PREDICTION_DATA_DIR

    def closed(on):
        own_file = (_settings.PREDICTION_DATA_DIR != box_folder
                    and _state._state_path().exists())
        if _deployment.recorded_regime is unanswered and not own_file:
            return ""
        return rule(on)
    monkeypatch.setattr(_deployment, "switch_closed", closed)


@pytest.fixture(autouse=True)
def _no_index_parking(monkeypatch):
    """FLOOR-1: the shipped config parks the primary portfolio's idle cash in
    a NIFTY 50 ETF, whose close is a network read. The suite runs with
    parking off for every portfolio unless a test switches it on itself, as
    test_park_idle_cash_floor1.py does; the shipped values are pinned there
    and in test_deploy_idle_cash_sa049.py from the config file. FLOOR-2: the
    active-share shadow, which reads the box's NSE listing and the auditor's
    rows, is off too unless a test switches it on (test_active_share_floor2.py)."""
    from core.config import settings as _settings
    monkeypatch.setattr(_settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", False)
    monkeypatch.setattr(_settings, "PORTFOLIO_ACTIVE_SHARE_SHADOW", False)
    monkeypatch.setattr(_settings, "PORTFOLIO_OVERRIDES", {
        user: ({k: v for k, v in own.items() if k != "park_idle_cash_in_index"}
               if isinstance(own, dict) else own)
        for user, own in (_settings.PORTFOLIO_OVERRIDES or {}).items()})


@pytest.fixture(autouse=True)
def _no_size_yard(monkeypatch):
    """YARD-1: the nightly grading's size pass reads NSE's index lists and
    closes, network reads. The suite runs with it off unless a test switches
    it on itself, as test_size_yard_yard1.py does; the shipped value is pinned
    there from the config file."""
    from core.config import settings as _settings
    monkeypatch.setattr(_settings, "AUDIT_SIZE_YARD_ENABLED", False)


@pytest.fixture(autouse=True)
def _no_shadow_shelves(monkeypatch):
    """SHADOW-1: the discovery run records two shadow shelves, which reads
    NSE's index lists (a network read when the cache is a week old). The suite
    runs with it off unless a test switches it on itself, as
    test_shadow_shelves_shadow1.py does; the shipped value is pinned there from
    the config file."""
    from core.config import settings as _settings
    monkeypatch.setattr(_settings, "DISCOVERY_SHADOW_SHELVES", False)


@pytest.fixture(autouse=True)
def _no_second_search(monkeypatch):
    """PR-044: a deep dive in the `read` half searches the web. The suite runs
    with the switch off, so a machine with an OpenRouter key makes no call,
    unless a test switches it on itself, as test_second_search_pr044.py does;
    the shipped value is pinned there from the config file."""
    from core.config import settings as _settings
    monkeypatch.setattr(_settings, "DISCOVERY_SECOND_SEARCH_ENABLED", False)


@pytest.fixture(autouse=True)
def _no_industry_lenses(monkeypatch):
    """PR-032: a lens rewords the general path's searches and adds a block to
    the prompt. The suite runs with lenses off, unless a test switches them on
    itself, as test_lenses_pr032.py does; the shipped value is pinned there."""
    from services.data.context import lenses as _lenses
    monkeypatch.setattr(_lenses, "lenses_enabled", lambda: False)


@pytest.fixture(autouse=True)
def _no_reported_financials(monkeypatch):
    """PR-021: after an analysis a thread reads the company's filings at NSE.
    The suite runs with it off unless a test switches it on itself, as
    test_reported_financials_shadow_pr021.py does; the shipped value is pinned
    there from the config file."""
    from core.config import settings as _settings
    monkeypatch.setattr(_settings, "REPORTED_FINANCIALS_ENABLED", False)


@pytest.fixture
def api_worker_app(monkeypatch):
    """services.api.server's app, whose lifespan starts as an API-only worker.

    The singleton owner also refreshes the NSE calendar over the network,
    starts the scheduler and runs the RL self-heal thread, which rebuilds a
    missing month's envelope for every managed ticker (LLM and market calls,
    in the background, into whichever test runs next). In an empty working
    directory every envelope is missing. Enter it with
    `with TestClient(api_worker_app) as c:` (SA-005)."""
    from services.api import server
    monkeypatch.setattr(server, "_acquire_singleton_lock", lambda: False)
    monkeypatch.setattr(server, "_ensure_calendar_file", lambda: None)
    return server.app


# ---------------------------------------------------------------------------
# Stock query fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def maruti_query() -> StockQuery:
    return StockQuery(
        ticker="MARUTI",
        company_name="Maruti Suzuki India Ltd",
        exchange="NSE",
        analysis_date=date(2026, 4, 16),
    )


@pytest.fixture
def tatamotors_query() -> StockQuery:
    return StockQuery(
        ticker="TATAMOTORS",
        company_name="Tata Motors Ltd",
        exchange="NSE",
        analysis_date=date(2026, 4, 16),
    )


# ---------------------------------------------------------------------------
# Mock LLM response factories — one per agent
# ---------------------------------------------------------------------------

def make_sales_demand_json(score: float = 0.72) -> str:
    return json.dumps({
        "agent": "sales_demand",
        "ticker": "MARUTI",
        "overall_score": score,
        "sub_scores": {
            "fada_siam_dispatch": 0.75,
            "ev_segment_vahan": 0.60,
            "dealer_inventory": 0.80,
            "export_import": 0.65,
            "used_car_price_index": 0.78,
        },
        "key_positives": ["Strong retail offtake", "Healthy inventory days"],
        "key_risks": ["Slow EV transition"],
        "summary": "Maruti shows strong demand momentum driven by festive season.",
        "data_freshness": "March 2026",
    })


def make_raw_materials_json(score: float = 0.60) -> str:
    return json.dumps({
        "agent": "raw_materials",
        "ticker": "MARUTI",
        "overall_score": score,
        "sub_scores": {
            "steel_aluminium": 0.58,
            "platinum_palladium": 0.62,
            "crude_oil_polymer": 0.55,
            "power_tariff": 0.65,
            "commodities_trend": 0.60,
        },
        "key_positives": ["Steel prices softening", "Stable power tariff"],
        "key_risks": ["Crude oil spike risk"],
        "summary": "Raw material environment is moderately favourable.",
        "data_freshness": "April 2026",
    })


def make_fundamentals_json(score: float = 0.68) -> str:
    return json.dumps({
        "agent": "fundamentals",
        "ticker": "MARUTI",
        "overall_score": score,
        "sub_scores": {
            "revenue_ebitda_delta": 0.70,
            "margin_vs_peers": 0.65,
            "order_book_pipeline": 0.55,
            "attrition_headcount": 0.72,
            "promoter_fii_dii_flow": 0.75,
        },
        "key_positives": ["Revenue growing 12% YoY", "FII buying"],
        "key_risks": ["Margin pressure from input costs"],
        "summary": "Fundamentals remain solid with improving EBITDA margins.",
        "data_freshness": "Q3 FY26",
    })


def make_pattern_json(score: float = 0.55) -> str:
    return json.dumps({
        "agent": "pattern_analysis",
        "ticker": "MARUTI",
        "overall_score": score,
        "sub_scores": {
            "price_cycle_position": 0.60,
            "seasonal_pattern": 0.65,
            "rsi_macd_bb": 0.50,
            "breakout_support_zone": 0.45,
            "peer_correlation": 0.55,
        },
        "key_positives": ["Festive season tailwind (Q2/Q3)"],
        "key_risks": ["RSI approaching overbought"],
        "summary": "Technical picture is neutral with mild seasonal support.",
        "data_freshness": "2026-04-16",
    })


def make_sentiment_json(score: float = 0.70) -> str:
    return json.dumps({
        "agent": "sentiment",
        "ticker": "MARUTI",
        "overall_score": score,
        "sub_scores": {
            "news_nlp": 0.72,
            "management_tone": 0.75,
            "twitter_reddit_sentiment": 0.65,
            "youtube_view_spikes": 0.68,
            "dealer_consumer_feedback": 0.70,
        },
        "key_positives": ["Positive earnings call tone"],
        "key_risks": ["Minor social media noise on CNG wait times"],
        "summary": "Sentiment is broadly positive across channels.",
        "data_freshness": "April 2026",
    })


def make_policy_regulatory_json(score: float = 0.65) -> str:
    return json.dumps({
        "agent": "policy_regulatory",
        "ticker": "MARUTI",
        "overall_score": score,
        "sub_scores": {
            "fame_ev_subsidy": 0.70,
            "emission_norms": 0.60,
            "union_budget_duties": 0.65,
            "pli_scheme": 0.68,
            "state_ev_incentives": 0.62,
        },
        "key_positives": ["FAME II subsidy continuity", "PLI scheme benefit"],
        "key_risks": ["CAFE norms tightening timeline"],
        "summary": "Policy environment is broadly supportive for ICE and hybrid.",
        "data_freshness": "April 2026",
    })


def make_competitive_intel_json(score: float = 0.62) -> str:
    return json.dumps({
        "agent": "competitive_intel",
        "ticker": "MARUTI",
        "overall_score": score,
        "sub_scores": {
            "ev_market_share": 0.45,
            "new_model_pipeline": 0.70,
            "jv_acquisitions": 0.65,
            "adas_safety_ratings": 0.60,
            "competitive_position": 0.68,
        },
        "key_positives": ["Strong new model pipeline (Jimny, Invicto)"],
        "key_risks": ["EV market share laggard vs Tata"],
        "summary": "Maruti leads in volume but trails on EV competitiveness.",
        "data_freshness": "April 2026",
    })


def make_risk_macro_json(score: float = 0.58) -> str:
    return json.dumps({
        "agent": "risk_macro",
        "ticker": "MARUTI",
        "overall_score": score,
        "sub_scores": {
            "inr_usd_crude_exposure": 0.55,
            "commodity_prices": 0.60,
            "rbi_repo_emi_impact": 0.65,
            "emission_policy_risk": 0.58,
            "global_geopolitical_risk": 0.50,
        },
        "key_positives": ["Stable INR", "Commodity prices softening"],
        "key_risks": ["China semiconductor risk", "Elevated crude oil"],
        "summary": "Moderate macro risk environment with some commodity relief.",
        "data_freshness": "April 2026",
    })


def make_aggregator_json(score: float = 0.66) -> str:
    return json.dumps({
        "ticker": "MARUTI",
        "company_name": "Maruti Suzuki India Ltd",
        "final_score": score,
        "verdict": "BUY",
        "weighted_agent_scores": {},
        "conflicts_resolved": [],
        "conviction_drivers": [
            "Strong retail offtake and dealer inventory",
            "Positive management tone on earnings call",
            "FII buying trend continuing",
        ],
        "top_risks": [
            "EV transition risk",
            "Elevated crude oil and INR volatility",
            "China semiconductor supply dependency",
        ],
        "investment_thesis": (
            "Maruti remains India's dominant passenger vehicle OEM with strong brand equity "
            "and distribution. Near-term demand is healthy with festive momentum intact. "
            "The key risk is the pace of EV transition where the company is a laggard."
        ),
        "report_date": "2026-04-16",
    })


# ---------------------------------------------------------------------------
# Pre-built agent output fixtures — all 8 agents
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_sales_demand_output() -> SalesDemandOutput:
    return SalesDemandOutput(
        ticker="MARUTI",
        overall_score=0.72,
        sub_scores=SalesDemandSubScores(
            fada_siam_dispatch=0.75,
            ev_segment_vahan=0.60,
            dealer_inventory=0.80,
            export_import=0.65,
            used_car_price_index=0.78,
        ),
        key_positives=["Strong retail offtake"],
        key_risks=["Slow EV transition"],
        summary="Demand momentum strong.",
        data_freshness="March 2026",
    )


@pytest.fixture
def mock_all_agent_outputs(mock_sales_demand_output) -> dict:
    """All 9 agent outputs with realistic scores for MARUTI."""
    return {
        "sales_demand": mock_sales_demand_output,
        "raw_materials": RawMaterialsOutput(
            ticker="MARUTI", overall_score=0.60,
            sub_scores=RawMaterialsSubScores(
                steel_aluminium=0.58, platinum_palladium=0.62,
                crude_oil_polymer=0.55, power_tariff=0.65,
                commodities_trend=0.60,
            ),
        ),
        "fundamentals": FundamentalsOutput(
            ticker="MARUTI", overall_score=0.68,
            sub_scores=FundamentalsSubScores(
                revenue_ebitda_delta=0.70, margin_vs_peers=0.65,
                order_book_pipeline=0.55, attrition_headcount=0.72,
                promoter_fii_dii_flow=0.75,
            ),
        ),
        "pattern_analysis": PatternAnalysisOutput(
            ticker="MARUTI", overall_score=0.55,
            sub_scores=PatternAnalysisSubScores(
                price_cycle_position=0.60, seasonal_pattern=0.65,
                rsi_macd_bb=0.50, breakout_support_zone=0.45,
                peer_correlation=0.55,
            ),
        ),
        "sentiment": SentimentOutput(
            ticker="MARUTI", overall_score=0.70,
            sub_scores=SentimentSubScores(
                news_nlp=0.72, management_tone=0.75,
                twitter_reddit_sentiment=0.65, youtube_view_spikes=0.68,
                dealer_consumer_feedback=0.70,
            ),
        ),
        "policy_regulatory": PolicyRegulatoryOutput(
            ticker="MARUTI", overall_score=0.65,
            sub_scores=PolicyRegulatorySubScores(
                fame_ev_subsidy=0.70, emission_norms=0.60,
                union_budget_duties=0.65, pli_scheme=0.68,
                state_ev_incentives=0.62,
            ),
        ),
        "competitive_intel": CompetitiveIntelOutput(
            ticker="MARUTI", overall_score=0.62,
            sub_scores=CompetitiveIntelSubScores(
                ev_market_share=0.45, new_model_pipeline=0.70,
                jv_acquisitions=0.65, adas_safety_ratings=0.60,
                competitive_position=0.68,
            ),
        ),
        "risk_macro": RiskMacroOutput(
            ticker="MARUTI", overall_score=0.58,
            sub_scores=RiskMacroSubScores(
                inr_usd_crude_exposure=0.55, commodity_prices=0.60,
                rbi_repo_emi_impact=0.65, emission_policy_risk=0.58,
                global_geopolitical_risk=0.50,
            ),
        ),
        "valuation_catalyst": ValuationCatalystOutput(
            ticker="MARUTI", overall_score=0.72,
            sub_scores=ValuationCatalystSubScores(
                pe_discount_vs_peers=0.70, technical_trend=0.75,
                mean_reversion_potential=0.68, support_zone_strength=0.65,
                recovery_signal_confidence=0.72,
            ),
            fair_value_estimate=11500.0,
            current_discount_pct=-18.5,
            discount_reason="MACRO_SHOCK",
            recovery_catalysts=["Oil price normalisation", "FII return to EMs", "Strong Q1 results"],
            price_target=11000.0,
            recovery_timeline_quarters=3,
        ),
    }


@pytest.fixture
def mock_final_report() -> FinalReport:
    """A complete FinalReport fixture for contract/serialization tests."""
    ws = WeightedAgentScore(raw=0.66, weight=1.0, weighted=0.66)
    return FinalReport(
        ticker="MARUTI",
        company_name="Maruti Suzuki India Ltd",
        final_score=0.66,
        verdict="BUY",
        weighted_agent_scores={"fundamentals": ws},
        conviction_drivers=["Strong demand", "FII buying"],
        top_risks=["EV transition lag", "Crude oil"],
        investment_thesis="Maruti remains dominant with solid near-term momentum.",
        report_date="2026-04-16",
    )


@pytest.fixture(autouse=True)
def _behind_a_page_runs_at_once(monkeypatch):
    """FIX-101: what a screen starts behind itself runs at once, so a test reads what one
    open brought in and nothing outlives its test. A test of the not-waiting turns it off
    (test_open_from_stored_prices_fix101.py)."""
    from services.api import behind
    monkeypatch.setattr(behind, "INLINE", True)
