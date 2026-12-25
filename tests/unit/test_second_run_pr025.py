"""PR-025 step 1 — do two runs agree? Invariant tests.

The second answer is measured and never used; both runs read one bundle,
fetched once; a failed repeat leaves the first result standing and is counted.
Every expected figure is worked out by hand in the comments.
"""
from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from backend.shared.pipeline import verdict_shadow
from backend.shared.pipeline.signal_aggregator import SignalAggregator
from backend.shared.pipeline.unified_analyst import DIMENSIONS, UnifiedAnalyst
from backend.shared.schemas.discovery import DeepDiveResult
from core.config import settings
from core.discovery import second_run as SR
from core.schemas.pipeline import StockQuery
from services.data.context.bundle_builder import SectorDataBundle

SAT = date(2027, 1, 2)


@pytest.fixture(autouse=True)
def _floor(monkeypatch):
    monkeypatch.setattr(settings, "DISCOVERY_MIN_CONVICTION", 0.55)


def _dive(symbol, conviction=0.72, verdict="BUY", model_verdict="BUY", on=SAT):
    return DeepDiveResult(
        symbol=symbol, sector="generic", graph="generic", conviction=conviction,
        verdict=verdict, model_verdict=model_verdict, thesis="t", entry_low=97.0,
        entry_high=102.0, invalidation_level=80.0, close=100.0, composite=0.5,
        dive_date=on.isoformat(), model="m")


def _says(score, verdict="BUY", model_verdict="BUY"):
    return lambda: SimpleNamespace(final_score=score, verdict=verdict,
                                   model_verdict=model_verdict)


def test_the_cards_example_is_one_flip(tmp_path):
    """Run A: BUY 0.72, shelved. Run B: NEUTRAL 0.54, refused. |0.72-0.54| = 0.18."""
    out = SR.measure([_dive("ABC")], {"ABC": _says(0.54, "NEUTRAL", "NEUTRAL")},
                     on=SAT, base_dir=str(tmp_path))
    assert (out["asked"], out["compared"], out["failed"]) == (1, 1, 0)
    row, = SR.load(str(tmp_path))
    assert row["ref"] == "second:2027-01-02|ABC" and row["model"] == "m"
    assert (row["first"]["conviction"], row["first"]["shelved"]) == (0.72, True)
    assert (row["second"]["conviction"], row["second"]["shelved"]) == (0.54, False)
    found = out["measured"]
    assert (found["n"], found["shelf_flips"], found["verdict_flips"]) == (1, 1, 1)
    assert found["mean_conviction_diff"] == pytest.approx(0.18)
    assert found["from"] == found["to"] == "2027-01-02"


def test_buy_to_strong_buy_changes_the_label_not_the_shelfs_answer(tmp_path):
    out = SR.measure([_dive("ABC")], {"ABC": _says(0.80, "STRONG BUY", "strong_buy")},
                     on=SAT, base_dir=str(tmp_path))
    found = out["measured"]
    assert (found["shelf_flips"], found["verdict_flips"], found["model_verdict_flips"]) == (0, 1, 1)


def test_a_conviction_under_the_floor_is_not_shelved(tmp_path):
    """Both verdicts BUY, but 0.54 < 0.55."""
    out = SR.measure([_dive("ABC", conviction=0.56)], {"ABC": _says(0.54)},
                     on=SAT, base_dir=str(tmp_path))
    assert out["measured"]["shelf_flips"] == 1


def test_a_failed_repeat_keeps_the_first_result_and_is_counted(tmp_path):
    def boom():
        raise RuntimeError("provider down")
    dive = _dive("ABC")
    before = dive.model_dump()
    out = SR.measure([dive], {"ABC": boom}, on=SAT, base_dir=str(tmp_path))
    assert (out["asked"], out["compared"], out["failed"]) == (1, 0, 1)
    assert dive.model_dump() == before
    row, = SR.load(str(tmp_path))
    assert row["second"] is None and row["error"] == "RuntimeError"
    assert (out["measured"]["n"], out["measured"]["failed"]) == (0, 1)
    assert out["measured"]["mean_conviction_diff"] is None


def test_at_most_twenty_in_any_seven_days_failed_ones_included(tmp_path):
    symbols = [f"S{i:02d}" for i in range(25)]
    replays = {s: _says(0.72) for s in symbols}
    replays["S00"] = lambda: (_ for _ in ()).throw(RuntimeError("x"))
    out = SR.measure([_dive(s) for s in symbols], replays, on=SAT, base_dir=str(tmp_path))
    assert (out["asked"], out["skipped_cap"]) == (20, 5)
    assert len(SR.load(str(tmp_path))) == 20
    # A week later (9 Jan) the 2 Jan rows are outside (2 Jan, 9 Jan]: 20 more.
    next_week = date(2027, 1, 9)
    out = SR.measure([_dive(s, on=next_week) for s in symbols], replays,
                     on=next_week, base_dir=str(tmp_path))
    assert out["asked"] == 20 and out["measured"]["n"] + out["measured"]["failed"] == 40


def test_the_draw_does_not_follow_the_runs_order(tmp_path):
    """The run dives re-dives first; the 20 repeated must not be its first 20."""
    symbols = [f"S{i:02d}" for i in range(25)]
    replays = {s: _says(0.72) for s in symbols}
    one, other = tmp_path / "a", tmp_path / "b"
    SR.measure([_dive(s) for s in symbols], replays, on=SAT, base_dir=str(one))
    SR.measure([_dive(s) for s in reversed(symbols)], replays, on=SAT, base_dir=str(other))
    taken = [r["symbol"] for r in SR.load(str(one))]
    assert taken == [r["symbol"] for r in SR.load(str(other))]
    assert set(taken) != set(symbols[:20])


def test_it_ends_fourteen_days_after_the_first_repeat(tmp_path):
    replays = {"ABC": _says(0.72)}
    for day in (SAT, date(2027, 1, 9)):
        SR.measure([_dive("ABC", on=day)], replays, on=day, base_dir=str(tmp_path))
    third = date(2027, 1, 16)                 # 2 Jan + 14 days
    out = SR.measure([_dive("ABC", on=third)], replays, on=third, base_dir=str(tmp_path))
    assert out["ended"] is True and out["asked"] == 0
    assert (out["measured"]["n"], out["measured"]["from"], out["measured"]["to"]) == (
        2, "2027-01-02", "2027-01-09")


def test_no_repeat_starts_after_the_time_limit(tmp_path):
    """The clock reads 0 at the start and 700 s more at each reading after: the
    repeats at 700 s start, the one at 1400 s (past 20 minutes) does not."""
    ticks = iter(range(0, 7000, 700))
    symbols = ["A", "B", "C"]
    out = SR.measure([_dive(s) for s in symbols], {s: _says(0.72) for s in symbols},
                     on=SAT, base_dir=str(tmp_path), clock=lambda: next(ticks))
    assert (out["asked"], out["skipped_time"]) == (1, 2)


def test_switched_off_asks_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(SR, "enabled", lambda: False)
    out = SR.measure([_dive("ABC")], {"ABC": lambda: pytest.fail("asked")},
                     on=SAT, base_dir=str(tmp_path))
    assert out["disabled"] is True and SR.load(str(tmp_path)) == []


@pytest.mark.parametrize("pairs, shelf, verdicts, diff, finding", [
    (29, 29, 0, 0.20, "too few to judge"),
    (40, 1, 0, 0.04, "not needed"),     # 2.5% of shelf answers, 0.04 apart
    (40, 2, 0, 0.04, "needed"),         # 5% is not under 5%
    (40, 0, 0, 0.05, "needed"),         # 0.05 is not under 0.05
    (40, 0, 1, 0.03, "not needed"),     # the card's line: 2.5% of verdicts
    (40, 1, 6, 0.03, "needed"),         # 15% of verdicts flip, the shelf's answer for one
])
def test_the_finding_follows_the_line_written_in_advance(pairs, shelf, verdicts, diff, finding):
    rows = [{"ref": f"r{i}", "dive_date": "2027-01-02",
             "first": {"conviction": 0.5, "verdict": "BUY", "model_verdict": "BUY",
                       "shelved": True},
             "second": {"conviction": 0.5 + diff, "model_verdict": "BUY",
                        "verdict": "NEUTRAL" if i < verdicts else "BUY",
                        "shelved": i >= shelf}} for i in range(pairs)]
    found = SR.summarise(rows)
    assert found["finding"] == finding
    assert (found["first_shelved"], found["first_shelved_flips"]) == (pairs, shelf)


def test_flips_are_also_counted_among_the_ideas_the_first_run_shelved():
    """Four pairs: two shelved at first, one of them refused the second time; one
    refused at first and taken the second time."""
    def answer(shelved):
        return {"conviction": 0.6, "verdict": "BUY", "model_verdict": "BUY", "shelved": shelved}
    rows = [{"ref": str(i), "dive_date": "2027-01-02", "first": answer(a), "second": answer(b)}
            for i, (a, b) in enumerate([(True, True), (True, False), (False, True),
                                        (False, False)])]
    found = SR.summarise(rows)
    assert (found["shelf_flips"], found["first_shelved"], found["first_shelved_flips"]) == (2, 2, 1)


# ---------------------------------------------------------------------------
# The real orchestrator: one bundle, fetched once; nothing a verdict feeds
# ---------------------------------------------------------------------------

def _analyst_answer(score, scored=None):
    return json.dumps({dim: {"score": score, "confidence": 0.8, "summary": "s",
                             "sub_scores": {}} for dim in DIMENSIONS["it_sector"][:scored]})


def _live_bundle():
    """A bundle the data gate lets act: the three essential sections arrived."""
    return SectorDataBundle(
        sections={"company_news": "Infosys won deals."}, has_real_data=True, api_calls_made={},
        section_status={name: "ok" for name in ("fundamentals", "technicals", "peers_valuation",
                                                "company_news")})


def _aggregator_answer(score, verdict="BUY"):
    return json.dumps({"final_score": score, "verdict": verdict, "investment_thesis": "t"})


def test_both_runs_read_the_same_bundle_and_the_second_writes_no_verdict(monkeypatch, tmp_path):
    from backend.sectors.it_sector.pipeline.orchestrator import ITAgentOrchestrator
    import services.data.stores.analysis_logger as analysis_logger_mod
    monkeypatch.setattr(analysis_logger_mod, "_fetch_price", lambda ticker: {})
    shadow = tmp_path / "verdict_shadow.jsonl"
    monkeypatch.setattr(verdict_shadow, "_SHADOW_LOG", shadow)

    orchestrator = ITAgentOrchestrator()
    bundle = SectorDataBundle(sections={"company_news": "Infosys won deals."},
                              has_real_data=True, api_calls_made={})
    prompts: list[tuple[str, str]] = []
    weighed: list[tuple[str, str]] = []
    scores = iter([0.72, 0.54])

    def aggregator(self, system, user):
        weighed.append((system, user))
        return _aggregator_answer(next(scores))

    def analyst(self, system, user):
        prompts.append((system, user))
        return _analyst_answer(0.65)

    with patch.object(orchestrator, "_resolve_ticker",
                      return_value=StockQuery(ticker="INFY", company_name="Infosys")), \
         patch.object(orchestrator, "_prefetch_nse_data"), \
         patch("services.data.context.bundle_builder.build_sector_bundle",
               return_value=bundle) as built, \
         patch.object(UnifiedAnalyst, "_call_llm", analyst), \
         patch.object(SignalAggregator, "_call_llm", aggregator):
        first = orchestrator.analyse("INFY", sector_question="Which sector?")
        rows_after_first = shadow.read_text(encoding="utf-8").splitlines()
        with patch.object(orchestrator, "_record_score_history") as history, \
             patch.object(orchestrator, "_record_data_health") as health, \
             patch.object(orchestrator, "_apply_decision_gate") as gate:
            second = orchestrator.repeat_analysis(orchestrator.replay_inputs())

    assert built.call_count == 1
    assert len(prompts) == 2 and prompts[0] == prompts[1]
    assert (first.final_score, second.final_score) == (0.72, 0.54)
    assert first.verdict == second.verdict
    # Same scores, weights and composite reach the second aggregation.
    assert len(weighed) == 2 and weighed[0] == weighed[1]
    assert len(rows_after_first) == 1
    assert shadow.read_text(encoding="utf-8").splitlines() == rows_after_first
    for written in (history, health, gate):
        written.assert_not_called()


def test_a_second_answer_with_too_few_dimensions_is_held_back_by_the_gate(monkeypatch, tmp_path):
    """IT has 8 dimensions; 3 scored is under half, so a run would read
    INSUFFICIENT DATA and the shelf would not take it, whatever the score."""
    from backend.sectors.it_sector.pipeline.orchestrator import ITAgentOrchestrator
    from backend.shared.pipeline import decision_gate as dg
    import services.data.stores.analysis_logger as analysis_logger_mod
    monkeypatch.setattr(analysis_logger_mod, "_fetch_price", lambda ticker: {})
    monkeypatch.setattr(verdict_shadow, "_SHADOW_LOG", tmp_path / "verdict_shadow.jsonl")
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "enforce")
    assert len(DIMENSIONS["it_sector"]) == 8

    orchestrator = ITAgentOrchestrator()
    answered = iter([None, 3])
    with patch.object(orchestrator, "_resolve_ticker",
                      return_value=StockQuery(ticker="INFY", company_name="Infosys")), \
         patch.object(orchestrator, "_prefetch_nse_data"), \
         patch("services.data.context.bundle_builder.build_sector_bundle",
               return_value=_live_bundle()), \
         patch.object(UnifiedAnalyst, "_call_llm",
                      lambda self, s, u: _analyst_answer(0.65, next(answered))), \
         patch.object(SignalAggregator, "_call_llm",
                      lambda self, s, u: _aggregator_answer(0.70)):
        first = orchestrator.analyse("INFY")
        assert dg.is_actionable(first.decision_gate.status)
        with patch.object(dg, "record_gate_decision") as recorded:
            second = orchestrator.repeat_analysis(orchestrator.replay_inputs())

    assert (second.verdict, second.decision_gate.status) == ("INSUFFICIENT DATA", "abstain")
    recorded.assert_not_called()
    out = SR.measure([_dive("INFY", conviction=0.70)], {"INFY": lambda: second},
                     on=SAT, base_dir=str(tmp_path))
    row, = SR.load(str(tmp_path))
    assert (row["first"]["shelved"], row["second"]["shelved"]) == (True, False)
    assert row["second"]["data_gate"] == "abstain"
    assert out["measured"]["shelf_flips"] == 1


@pytest.mark.parametrize("answer", ["not json", "{}"])
def test_an_unreadable_second_aggregation_is_a_failure_not_a_neutral(answer):
    from backend.sectors.it_sector.pipeline.orchestrator import ITAgentOrchestrator
    orchestrator = ITAgentOrchestrator()
    inputs = {"query": StockQuery(ticker="INFY", company_name="Infosys"),
              "bundle": SectorDataBundle(sections={"company_news": "n"}, has_real_data=True,
                                         api_calls_made={}),
              "question": None, "weights": None}
    with patch.object(UnifiedAnalyst, "_call_llm", lambda self, s, u: _analyst_answer(0.65)), \
         patch.object(SignalAggregator, "_call_llm", lambda self, s, u: answer):
        with pytest.raises(ValueError):
            orchestrator.repeat_analysis(inputs)


# ---------------------------------------------------------------------------
# The dive hands over a replay, the cycle runs it last
# ---------------------------------------------------------------------------

class _Orchestrator:
    """Leaves what a real run leaves, and says what each repeat was asked."""

    def __init__(self, status="actionable", thesis="t"):
        self.status, self.thesis = status, thesis

    def analyse(self, symbol, **kw):
        self.symbol = symbol
        return SimpleNamespace(ticker=symbol, final_score=0.7, verdict="BUY",
                               model_verdict="BUY", investment_thesis=self.thesis,
                               sector_answer=None,
                               decision_gate=SimpleNamespace(status=self.status, run_id="r",
                                                             reasons=[]))

    def replay_inputs(self):
        return {"symbol": self.symbol}

    def repeat_analysis(self, inputs):
        return inputs["symbol"]


@pytest.mark.parametrize("orchestrator, asked_again", [
    (_Orchestrator(), ["NEWCO"]),
    (_Orchestrator(status="abstain"), []),
    (_Orchestrator(thesis="Aggregation failed: bad JSON"), []),
    (_Orchestrator(thesis=""), []),      # an empty answer parses as 0.50 NEUTRAL
])
def test_a_dive_hands_over_its_replay(monkeypatch, tmp_path, orchestrator, asked_again):
    import pandas as pd

    from backend.shared.schemas.discovery import DiscoveryCandidate
    from core.discovery import deep_dive as dd

    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path / "disc"))
    monkeypatch.setattr(dd, "load_managed_tickers", lambda: [])
    monkeypatch.setattr(dd, "EodStore", lambda: SimpleNamespace(
        load_window=lambda end, sessions: pd.DataFrame()))
    monkeypatch.setattr(dd, "market_classification", lambda s: {"sector": "", "industry": ""})
    monkeypatch.setattr(dd, "instrument_kind", lambda s, listing: dd.COMPANY)
    monkeypatch.setattr(dd, "get_orchestrator", lambda sector: orchestrator)

    replays: dict = {}
    found = dd.run_deep_dives([DiscoveryCandidate(symbol="NEWCO", close=100.0, composite=0.5)],
                              on=SAT, max_n=1, listing={"NEWCO": {}}, replays=replays)
    assert [d.symbol for d in found] == ["NEWCO"]
    assert list(replays) == asked_again
    assert [replays[s]() for s in replays] == asked_again


@pytest.mark.parametrize("breaks", [False, True])
def test_the_cycle_asks_again_only_after_the_shelf_is_done(monkeypatch, breaks):
    """And a measurement that raises costs nothing of the run."""
    import core.discovery as disc

    order: list[str] = []
    for name, value in {
        "sync_recent": lambda days_back=7: {"synced": 0, "skipped": 0, "failed": [], "pruned": 0},
        "refresh_bulk_block": lambda weeks=4: {"degraded": False, "deals": []},
        "refresh_insider_trades": lambda on=None: {},
        "refresh_ipo_cache": lambda: {},
        "refresh_listing": lambda end=None: {"as_of": None, "fresh": False, "securities": 0},
        "build_ipo_candidates": lambda on: [],
        "run_screen": lambda on=None: SimpleNamespace(
            candidates=[], dark_signals=[], degraded_checks=[], universe_size=0,
            screen_date="2027-01-01", model_dump=lambda: {}),
        "run_deep_dives": lambda cands, on, **kw: kw["replays"].update(ABC=1) or [],
        "run_paper_reviews": lambda on: order.append("paper")
        or {"reviewed": [], "failed": [], "skipped": []},
    }.items():
        monkeypatch.setattr(disc, name, value)

    class _Shelf:
        def apply_deep_dives(self, dives, on):
            order.append("shelf")
            return {"added": [], "displaced": [], "skipped": []}

        def rotate_stale(self, on):
            return []
    monkeypatch.setattr(disc, "ShelfStore", _Shelf)

    handed: list[dict] = []

    def measure(dives, replays, *, on):
        order.append("second")
        handed.append(dict(replays))
        if breaks:
            raise RuntimeError("boom")
        return {"asked": 1}
    monkeypatch.setattr(disc, "measure_second_runs", measure)

    result = disc.run_discovery_cycle(on=SAT)
    assert order == ["shelf", "paper", "second"]
    assert handed == [{"ABC": 1}]
    assert result["second_run"] == ({"error": "boom"} if breaks else {"asked": 1})
    assert not [e for e in result["errors"] if "boom" in e]
