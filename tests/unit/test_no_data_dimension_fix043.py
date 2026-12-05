"""FIX-043: a dimension with no data is left out, not scored.

The analyst marks "no data" in a field of its own (`no_data` on a dimension;
on the sector paths `no_data_sub_scores`, missing only when every sub-score is
named). Such a dimension is errored: outside the composite, missing to the
decision gate, and a run whose every dimension is missing is no analysis.
A block with no score, or a score that is not a number from 0 to 1, is
errored too (B-124), never 0.5 or 1.0.

The worked case is the card's shape: a generic analysis whose six flagged
dimensions were scored 0.55 to 0.75 read BUY; left out, it reads NEUTRAL by
its composite, and the gate (2 of 8 scored) withholds the verdict.
"""
from __future__ import annotations

import importlib
import json
from unittest.mock import MagicMock, patch

import pytest

from backend.shared.pipeline import decision_gate as dg
from backend.shared.pipeline.base_orchestrator import BaseSectorOrchestrator
from backend.shared.pipeline.no_analysis import scored_nothing
from backend.shared.pipeline.signal_aggregator import SignalAggregator
from backend.shared.pipeline.unified_analyst import (
    DIMENSIONS,
    SECTOR_SPECS,
    UnifiedAnalyst,
)
from backend.shared.pipeline.verdict_shadow import verdict_from_composite
from core.schemas.pipeline import StockQuery
from services.data.context import fetch_result as fr
from services.data.context.bundle_builder import SECTION_ORDER, SectorDataBundle
from tests.unit.shared.test_data_health_contract import fresh_db  # noqa: F401 — fixture

GENERIC = ["business", "fundamentals", "valuation", "technical",
           "macro", "risk", "management", "earnings"]

# The card's real case: six flagged dimensions scored 0.55 to 0.75.
FLAGGED = {"business": 0.65, "fundamentals": 0.70, "valuation": 0.75,
           "risk": 0.55, "management": 0.65, "earnings": 0.70}
UNFLAGGED = {"technical": 0.40, "macro": 0.50}


def _block(score, **extra) -> dict:
    block = {"score": score, "confidence": 0.6, "summary": "s",
             "key_positives": ["p"], "key_risks": ["r"]}
    block.update(extra)
    return block


def _analyst(payload: dict) -> UnifiedAnalyst:
    a = UnifiedAnalyst.__new__(UnifiedAnalyst)
    client = MagicMock()
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message.content = json.dumps(payload)
    response.usage = MagicMock(prompt_tokens=10, completion_tokens=20)
    client.chat.completions.create.return_value = response
    a._client = client
    return a


def _run(payload: dict, sector: str = "generic"):
    query = StockQuery(ticker="ACME", company_name="Acme Ltd", nse_data={})
    bundle = SectorDataBundle(sections={"company_news": "x"}, has_real_data=True)
    return _analyst(payload).run(query, bundle, sector)


def _composite(outputs) -> float:
    """The aggregator's own composite, equal weights, model call faked."""
    from tests.conftest import make_aggregator_json
    seen = {}
    with patch.object(SignalAggregator, "_call_llm",
                      side_effect=lambda s, u: make_aggregator_json(0.6)), \
         patch("backend.shared.pipeline.verdict_shadow.log_verdict_shadow",
               lambda **kw: seen.update(kw)), \
         patch("services.clients.llm_client.ObservedOpenAI"):
        SignalAggregator().run("ACME", "Acme Ltd", outputs,
                               learned_weights={d: 1 / len(outputs) for d in outputs})
    return seen["composite"]


class _GenericOrchestrator(BaseSectorOrchestrator):
    SECTOR_NAME = "generic"


def _gate(outputs):
    """The orchestrator's own count of missing dimensions, then the gate,
    with every bundle section live."""
    with patch("backend.shared.pipeline.base_orchestrator.get_llm_client",
               return_value=MagicMock()):
        orch = _GenericOrchestrator()
    bundle = SectorDataBundle(sections={"company_news": "x"}, has_real_data=True)
    bundle.section_status = {n: fr.STATUS_OK for n in SECTION_ORDER}
    orch._record_data_health(
        query=StockQuery(ticker="ACME", company_name="Acme Ltd", nse_data={}),
        bundle=bundle, outputs=outputs, run_id="r-fix043")
    return dg.assess_analysis(run_id="r-fix043", **orch._last_gate_inputs)


def _generic_payload(flag: bool) -> dict:
    payload = {d: _block(s, no_data=flag) for d, s in FLAGGED.items()}
    payload.update({d: _block(s, no_data=False) for d, s in UNFLAGGED.items()})
    return payload


# ---------------------------------------------------------------------------
# A no-data dimension: outside the composite, missing to the gate
# ---------------------------------------------------------------------------

def test_flagged_dimension_is_errored_and_its_score_not_kept():
    outs = _run(_generic_payload(flag=True))
    for d in FLAGGED:
        assert outs[d].error == "no_data"
        assert outs[d].overall_score == 0.5  # the errored placeholder, not 0.65-0.75
    for d, s in UNFLAGGED.items():
        assert outs[d].error is None
        assert outs[d].overall_score == pytest.approx(s)


def test_worked_case_buy_becomes_neutral_by_composite(fresh_db):
    before = _composite(_run(_generic_payload(flag=False)))
    after = _composite(_run(_generic_payload(flag=True)))
    # All eight counted: (0.65+0.70+0.75+0.55+0.65+0.70+0.40+0.50) / 8.
    assert before == pytest.approx(0.6125, abs=1e-3)  # weighted parts rounded to 4 places
    assert verdict_from_composite(before) == "BUY"
    # Only the two with data: (0.40 + 0.50) / 2.
    assert after == pytest.approx(0.45, abs=1e-3)
    assert verdict_from_composite(after) == "NEUTRAL"


def test_worked_case_gate_withholds_with_two_of_eight(fresh_db):
    assert _gate(_run(_generic_payload(flag=False))).status == dg.ACTIONABLE
    gate = _gate(_run(_generic_payload(flag=True)))
    assert gate.status == dg.ABSTAIN
    assert gate.dimensions_scored == 2 and gate.dimensions_expected == 8
    assert any("dimensions scored 2/8" in r for r in gate.reasons)


def test_it_cuts_both_ways_a_low_flagged_dimension_no_longer_drags(fresh_db):
    # Seven dimensions at 0.60 with data; one flagged at 0.10. Counted, it
    # pulls the composite to 0.5375 (NEUTRAL); left out, 0.60 (BUY).
    payload = {d: _block(0.60, no_data=False) for d in GENERIC}
    payload["macro"] = _block(0.10, no_data=True)
    after = _composite(_run(payload))
    assert after == pytest.approx(0.60, abs=1e-3)
    assert verdict_from_composite(after) == "BUY"
    payload["macro"]["no_data"] = False
    assert verdict_from_composite(_composite(_run(payload))) == "NEUTRAL"


def test_every_dimension_without_data_is_no_analysis():
    outs = _run({d: _block(0.7, no_data=True) for d in GENERIC})
    assert set(outs) == set(GENERIC)
    assert scored_nothing(outs)


def test_no_data_must_be_true_not_a_truthy_lookalike():
    # Only JSON true marks the dimension; "false" text or 0 leave it scored.
    payload = {d: _block(0.6, no_data=False) for d in GENERIC}
    payload["macro"]["no_data"] = 0
    payload["risk"]["no_data"] = "false"
    outs = _run(payload)
    assert outs["macro"].error is None and outs["risk"].error is None


# ---------------------------------------------------------------------------
# B-124: a block with no usable score is errored
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [
    "absent", "NaN", float("nan"), float("inf"), 7, "7", 1.7, -0.1, True, False,
    "true", "high", "", None, [0.6], {"v": 0.6},
])
def test_unusable_score_is_errored_not_defaulted_or_clamped(bad):
    payload = {d: _block(0.6) for d in GENERIC}
    if bad == "absent":
        del payload["valuation"]["score"]
    else:
        payload["valuation"]["score"] = bad
    outs = _run(payload)
    assert outs["valuation"].error is not None
    assert outs["valuation"].error.startswith("parse_error")
    assert outs["business"].error is None


def test_empty_blocks_are_no_analysis():
    # CLEAN-005 meant eight empty blocks to be none, not eight 0.5s.
    assert scored_nothing(_run({d: {} for d in GENERIC}))


def test_a_number_written_as_text_is_still_a_score():
    payload = {d: _block(0.6) for d in GENERIC}
    payload["valuation"]["score"] = "0.65"
    out = _run(payload)["valuation"]
    assert out.error is None and out.overall_score == pytest.approx(0.65)


@pytest.mark.parametrize("edge", [0, 1, 0.0, 1.0])
def test_scores_at_the_ends_of_the_scale_are_scores(edge):
    payload = {d: _block(0.6) for d in GENERIC}
    payload["technical"]["score"] = edge
    out = _run(payload)["technical"]
    assert out.error is None and out.overall_score == float(edge)


# ---------------------------------------------------------------------------
# The sector paths: missing only when every sub-score is
# ---------------------------------------------------------------------------

BFSI_FUND = ["asset_quality", "net_interest", "capital_adequacy"]


def _bfsi_payload() -> dict:
    payload = {}
    for dim, cls in SECTOR_SPECS["banking_bfsi"].classes.items():
        fields = list(cls.model_fields["sub_scores"].annotation.__args__[0].model_fields)
        payload[dim] = _block(0.6, sub_scores={f: 0.6 for f in fields})
    return payload


def _sub_fields(sector: str, dim: str) -> list[str]:
    cls = SECTOR_SPECS[sector].classes[dim]
    return list(cls.model_fields["sub_scores"].annotation.__args__[0].model_fields)


def test_bfsi_fundamentals_fields_are_what_this_file_assumes():
    assert _sub_fields("banking_bfsi", "fundamentals")[:3] == BFSI_FUND


def test_sector_dimension_with_every_sub_score_named_is_errored():
    payload = _bfsi_payload()
    payload["risk"]["score"] = 0.8
    payload["risk"]["no_data_sub_scores"] = _sub_fields("banking_bfsi", "risk")
    outs = _run(payload, "banking_bfsi")
    assert outs["risk"].error == "no_data"
    assert outs["risk"].no_data_sub_scores == _sub_fields("banking_bfsi", "risk")
    assert outs["fundamentals"].error is None


def test_sector_dimension_part_named_keeps_the_model_score():
    payload = _bfsi_payload()
    fields = _sub_fields("banking_bfsi", "fundamentals")
    payload["fundamentals"]["score"] = 0.72
    payload["fundamentals"]["sub_scores"][fields[0]] = 0.5
    payload["fundamentals"]["no_data_sub_scores"] = [fields[0], "not_a_sub_score"]
    out = _run(payload, "banking_bfsi")["fundamentals"]
    assert out.error is None
    assert out.overall_score == pytest.approx(0.72)
    assert out.no_data_sub_scores == [fields[0]]  # unknown names dropped


def test_sector_dimension_with_the_flag_is_errored_too():
    payload = _bfsi_payload()
    payload["institutional"]["no_data"] = True
    assert _run(payload, "banking_bfsi")["institutional"].error == "no_data"


def test_every_sector_dimension_without_data_is_no_analysis():
    payload = _bfsi_payload()
    for dim in payload:
        payload[dim]["no_data_sub_scores"] = _sub_fields("banking_bfsi", dim)
    assert scored_nothing(_run(payload, "banking_bfsi"))


@pytest.mark.parametrize("bad_sub", ["N/A", True, 7, float("nan"), None])
def test_one_unreadable_sub_score_takes_the_dimension_score(bad_sub):
    # Before FIX-043 a "N/A" sub-score errored the whole dimension, good
    # score and all; now that sub-score alone takes the dimension's score.
    payload = _bfsi_payload()
    fields = _sub_fields("banking_bfsi", "fundamentals")
    payload["fundamentals"]["score"] = 0.66
    payload["fundamentals"]["sub_scores"][fields[1]] = bad_sub
    out = _run(payload, "banking_bfsi")["fundamentals"]
    assert out.error is None
    assert out.overall_score == pytest.approx(0.66)
    assert getattr(out.sub_scores, fields[1]) == pytest.approx(0.66)
    assert getattr(out.sub_scores, fields[0]) == pytest.approx(0.6)


def test_sub_scores_not_an_object_still_scores_the_dimension():
    payload = _bfsi_payload()
    payload["risk"]["sub_scores"] = "n/a"
    out = _run(payload, "banking_bfsi")["risk"]
    assert out.error is None and out.overall_score == pytest.approx(0.6)


# ---------------------------------------------------------------------------
# The prompts ask for the field, not the sentence
# ---------------------------------------------------------------------------

PHRASE = "no real-time data for this dimension"


@pytest.mark.parametrize("sector", sorted(SECTOR_SPECS))
def test_prompt_asks_for_the_field_and_no_longer_the_phrase(sector):
    P = importlib.import_module(SECTOR_SPECS[sector].prompts_module)
    text = P.SYSTEM_PROMPT + P.ANALYSIS_PROMPT
    assert PHRASE not in text
    rendered = P.ANALYSIS_PROMPT.format(ticker="ACME", company_name="Acme",
                                        report_date="2026-12-05", bundle="B")
    if sector == "generic":
        assert '"no_data": false' in rendered
        assert 'set its "no_data" to true' in P.SYSTEM_PROMPT
    else:
        # One list per dimension block in the answer's shape.
        assert rendered.count('"no_data_sub_scores"') == len(DIMENSIONS[sector])
        assert '"no_data_sub_scores" list' in P.SYSTEM_PROMPT
