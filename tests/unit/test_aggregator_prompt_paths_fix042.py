"""FIX-042: the aggregator is told which kind of stock it is judging.

Independent of the implementation: each path's dimensions are literals (the
deep dive's weights table, docs/modules/M3-research.md 1.5), not read from
SECTOR_SPECS, and the prompts are the ones `SignalAggregator.run` sends,
captured at the model call.

Before FIX-042 every path got the automobile prompt: "for Indian automobile
stocks", "nine specialist agents" listing sales_demand to valuation_catalyst,
and an answer shape repeating the nine keys with raw, weight and weighted.
"""
import json
import re
from unittest.mock import patch

import pytest

PATHS = {
    "automobile": ["sales_demand", "raw_materials", "fundamentals", "pattern_analysis",
                   "sentiment", "policy_regulatory", "competitive_intel", "risk_macro",
                   "valuation_catalyst"],
    "banking_bfsi": ["fundamentals", "risk", "macro_policy", "institutional",
                     "pattern_analysis", "universe_setup"],
    "it_sector": ["fundamentals", "global_macro", "risk_macro", "peer_benchmark",
                  "pattern_analysis", "sentiment", "transcript_nlp", "insider_smart_money"],
    "renewable_energy": ["fundamentals", "business", "valuation", "sentiment_policy",
                         "technical", "risk"],
    "generic": ["business", "fundamentals", "valuation", "technical", "macro", "risk",
                "management", "earnings"],
}

# Words that belong to the automobile path only: its own words, its five
# own dimensions and the valuation extras only it asks for.
AUTO_ONLY = re.compile(
    r"automobile|automotive|vehicle|inventory|\bOEMs?\b|sales_demand|raw_materials|"
    r"policy_regulatory|competitive_intel|valuation_catalyst|price_target|"
    r"recovery_timeline|undervalued_by_pct|discount_reason", re.I)

# The keys `SignalAggregator._parse` reads from the answer.
READ_KEYS = ("final_score", "verdict", "conflicts_resolved", "conviction_drivers",
             "top_risks", "executive_summary", "investment_thesis", "report_date")

ANSWER = {
    "final_score": 0.61, "verdict": "NEUTRAL",
    "conflicts_resolved": ["c1"], "conviction_drivers": ["d1", "d2", "d3"],
    "top_risks": ["r1", "r2", "r3"], "executive_summary": "s1",
    "investment_thesis": "t1", "report_date": "2026-12-01",
}


def _run(path, dims, answer=ANSWER, hard_bind=True):
    """Run the real aggregator for `path`; return (report, system, user)."""
    from backend.shared.pipeline.signal_aggregator import SignalAggregator
    from backend.shared.config import settings
    from core.schemas.pipeline import AgentOutput

    outputs = {d: AgentOutput(agent=d, ticker="TESTCO", overall_score=0.60 + 0.01 * i,
                              summary=f"{d} reads fine")
               for i, d in enumerate(dims)}
    weights = {d: 1.0 / len(dims) for d in dims}
    seen = []

    def fake_llm(system_prompt, user_prompt):
        seen.append((system_prompt, user_prompt))
        return json.dumps(answer)

    with patch.object(SignalAggregator, "_call_llm", side_effect=fake_llm), \
         patch("backend.shared.pipeline.verdict_shadow.log_verdict_shadow", lambda **k: None), \
         patch("backend.shared.pipeline.signal_aggregator.log_llm_call", lambda **k: None), \
         patch("services.clients.llm_client.ObservedOpenAI"), \
         patch.object(settings, "RL_HARD_BIND_VERDICT_ENABLED", hard_bind):
        report = SignalAggregator().run("TESTCO", "Test Co Ltd", outputs,
                                        learned_weights=weights, sector=path)
    assert len(seen) == 1
    return report, seen[0][0], seen[0][1]


def _listed(system_prompt):
    return re.findall(r"^\s+\d+\. (\w+)\s*$", system_prompt, re.M)


def test_every_path_has_its_words_and_no_other():
    from backend.shared.pipeline.unified_analyst import SECTOR_SPECS
    from backend.shared.prompts.signal_aggregator import SECTOR_LABELS

    assert set(SECTOR_SPECS) == set(PATHS)
    assert set(SECTOR_LABELS) == set(PATHS)


@pytest.mark.parametrize("path", sorted(PATHS))
def test_the_system_prompt_lists_exactly_this_paths_dimensions(path):
    dims = PATHS[path]
    _, system, _ = _run(path, dims)
    listed = _listed(system)
    assert sorted(listed) == sorted(dims)
    assert f"from {len(dims)} specialist agents" in system
    assert "nine" not in system.lower() or path == "automobile"


@pytest.mark.parametrize("path", sorted(PATHS))
def test_the_user_prompt_scores_this_paths_dimensions(path):
    dims = PATHS[path]
    _, _, user = _run(path, dims)
    for d in dims:
        assert re.search(rf"^\s+{d}: raw=", user, re.M), d


@pytest.mark.parametrize("path", sorted(PATHS))
def test_no_other_paths_dimension_is_named(path):
    """Another path's dimension key with an underscore is named nowhere; one
    of a single word (risk, macro, valuation ...) is plain English and is
    checked as a listed dimension and as a key of the asked answer."""
    dims = PATHS[path]
    _, system, user = _run(path, dims)
    others = {k for p, ds in PATHS.items() if p != path for k in ds} - set(dims)
    for key in others:
        if "_" in key:
            assert not re.search(rf"\b{key}\b", system + user), key
        else:
            assert key not in _listed(system), key
            assert f'"{key}":' not in user, key


@pytest.mark.parametrize("path", sorted(p for p in PATHS if p != "automobile"))
def test_no_automobile_wording_outside_the_automobile_path(path):
    _, system, user = _run(path, PATHS[path])
    found = AUTO_ONLY.findall(system + user)
    assert found == [], found


def test_the_automobile_path_keeps_its_own_wording():
    _, system, user = _run("automobile", PATHS["automobile"])
    assert "Indian automobile stocks" in system
    assert "sales_demand sees inventory rising AND raw_materials sees costs stable" in user
    assert "If valuation_catalyst agent output is available" in system
    for key in ("price_target", "recovery_timeline_quarters", "undervalued_by_pct",
                "discount_reason"):
        assert f'"{key}":' in user, key


@pytest.mark.parametrize("path", sorted(PATHS))
def test_the_asked_answer_drops_the_repeat_and_keeps_every_read_key(path):
    _, _, user = _run(path, PATHS[path])
    assert "weighted_agent_scores" not in user
    assert '"raw": <float>' not in user
    for key in READ_KEYS:
        assert f'"{key}":' in user, key


@pytest.mark.parametrize("path", sorted(PATHS))
def test_the_parser_reads_every_field_and_keeps_the_models_verdict_before_the_bind(path):
    """Scores 0.60 and up at equal weights: the composite is in the BUY band
    (0.55 to 0.75); the model answers NEUTRAL at 0.61."""
    report, _, _ = _run(path, PATHS[path], hard_bind=True)
    assert report.final_score == 0.61
    assert report.model_verdict == "NEUTRAL"
    assert report.verdict == "BUY"
    assert report.conflicts_resolved == ["c1"]
    assert report.conviction_drivers == ["d1", "d2", "d3"]
    assert report.top_risks == ["r1", "r2", "r3"]
    assert report.executive_summary == "s1"
    assert report.investment_thesis == "t1"
    assert report.report_date == "2026-12-01"
    off, _, _ = _run(path, PATHS[path], hard_bind=False)
    assert (off.verdict, off.model_verdict) == ("NEUTRAL", "NEUTRAL")


def test_a_run_without_a_path_names_the_dimensions_it_was_handed():
    _, system, user = _run("", ["alpha_dim", "beta_dim"])
    assert sorted(_listed(system)) == ["alpha_dim", "beta_dim"]
    assert "for Indian-listed stocks." in system
    assert AUTO_ONLY.findall(system + user) == []
