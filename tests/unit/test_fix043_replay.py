"""FIX-043 step 4: the replay of stored reports (scripts/fix043_replay.py).

Synthetic stored reports, shaped like score_history's report_json, with the
counts worked by hand.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sqlite3

import pytest

from backend.shared.config import settings
from backend.shared.pipeline.decision_gate import min_dimensions_fraction
from backend.shared.pipeline.verdict_shadow import verdict_from_composite

_SPEC = importlib.util.spec_from_file_location(
    "fix043_replay", pathlib.Path(__file__).resolve().parents[2] / "scripts" / "fix043_replay.py")
R = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(R)

PHRASE = "no real-time data for this dimension"


def _out(score, risks=(), error=None, sub_scores=None):
    return {"overall_score": score, "key_risks": list(risks), "error": error,
            "sub_scores": sub_scores}


def _report(outputs: dict, status="actionable", expected=None, run_id="r1") -> dict:
    return {
        "agent_outputs": outputs,
        "weighted_agent_scores": {n: {"raw": o["overall_score"], "weight": 1.0}
                                  for n, o in outputs.items()},
        "decision_gate": {"run_id": run_id, "status": status,
                          "dimensions_expected": expected or len(outputs)},
        "verdict": "BUY", "model_verdict": None,
    }


def test_bands_match_the_product():
    for i in range(0, 1001):
        c = i / 1000
        assert R.band(c) == verdict_from_composite(c), c
    assert len(R.BANDS) + 1 == len(settings.SCORE_THRESHOLDS)


def test_gate_floor_matches_the_config():
    assert R.GATE_FLOOR == min_dimensions_fraction()


def test_generic_flagged_dimension_left_out_buy_to_neutral():
    # (0.7 + 0.7 + 0.3 + 0.5) / 4 = 0.55 BUY; without the two flagged 0.70s:
    # (0.3 + 0.5) / 2 = 0.40 NEUTRAL; 2 of 4 scored is half: no abstention.
    rep = _report({"a": _out(0.7, [PHRASE]), "b": _out(0.7, [PHRASE.upper() + "."]),
                   "c": _out(0.3), "d": _out(0.5)})
    r = R.replay_report(rep, "generic", "exact")
    assert r["before"] == pytest.approx(0.55) and r["band_before"] == "BUY"
    assert r["after"] == pytest.approx(0.40) and r["band_after"] == "NEUTRAL"
    assert r["left_out"] == ["a", "b"] and not r["falls_under_half"]


def test_the_other_direction_neutral_to_buy():
    rep = _report({"a": _out(0.2, [PHRASE]), "b": _out(0.6), "c": _out(0.6)})
    r = R.replay_report(rep, "generic", "exact")
    assert (r["band_before"], r["band_after"]) == ("NEUTRAL", "BUY")


def test_under_half_reads_insufficient_data_unless_already_abstained():
    outs = {"a": _out(0.7, [PHRASE]), "b": _out(0.7, [PHRASE]),
            "c": _out(0.7, [PHRASE]), "d": _out(0.6)}
    r = R.replay_report(_report(outs), "generic", "exact")
    assert r["falls_under_half"] and r["band_after"] == "INSUFFICIENT DATA"
    assert r["scored_after"] == 1
    r2 = R.replay_report(_report(outs, status="abstain"), "generic", "exact")
    assert not r2["falls_under_half"] and r2["band_after"] == "BUY"


def test_already_errored_dimensions_count_against_the_half():
    outs = {"a": _out(0.5, error="parse_error: x"), "b": _out(0.7, [PHRASE]),
            "c": _out(0.6), "d": _out(0.6)}
    r = R.replay_report(_report(outs), "generic", "exact")
    assert r["scored_after"] == 2 and not r["falls_under_half"]  # 2 of 4 is half
    outs["c"] = _out(0.5, error="missing_in_unified_response")
    assert R.replay_report(_report(outs), "generic", "exact")["falls_under_half"]


def test_sector_path_left_out_only_when_every_sub_score_is_half():
    all_half = _out(0.8, [PHRASE], sub_scores={"x": 0.5, "y": 0.5})
    part = _out(0.8, [PHRASE], sub_scores={"x": 0.5, "y": 0.9})
    assert R.left_out(all_half, "banking_bfsi", "exact")
    assert not R.left_out(part, "banking_bfsi", "exact")
    assert R.left_out(part, "generic", "exact")
    assert not R.left_out(_out(0.8, [PHRASE]), "it_sector", "exact")  # no sub-scores stored


def test_wordings_exact_and_broad():
    other = _out(0.7, ["No real-time data on order book"])
    assert not R.is_flagged(other, "exact") and R.is_flagged(other, "broad")
    assert R.is_flagged(_out(0.7, [PHRASE + "."]), "exact")
    assert not R.is_flagged(_out(0.7, ["real-time data shows growth"]), "broad")


def test_summary_counts_by_path_and_direction():
    rows = [
        ("generic", R.replay_report(_report({"a": _out(0.7, [PHRASE]), "b": _out(0.4)}),
                                    "generic", "exact")),
        ("generic", R.replay_report(_report({"a": _out(0.2, [PHRASE]), "b": _out(0.6),
                                             "c": _out(0.6)}), "generic", "exact")),
        ("automobile", R.replay_report(_report({"a": _out(0.6)}), "automobile", "exact")),
    ]
    s = R.summarise(rows)
    assert s["generic"]["reports"] == 2 and s["generic"]["dimensions left out"] == 2
    assert s["generic"]["changes"] == {"BUY -> NEUTRAL": 1, "NEUTRAL -> BUY": 1}
    assert s["automobile"]["changes"] == {}


def test_main_reads_read_only_and_prints_counts_not_names(tmp_path, capsys):
    scores, tel = tmp_path / "scores.db", tmp_path / "telemetry.db"
    with sqlite3.connect(scores) as c:
        c.execute("create table score_history (run_at text, ticker text, report_json text)")
        rep = _report({"a": _out(0.7, [PHRASE]), "b": _out(0.4)}, run_id="g1")
        c.execute("insert into score_history values (?, ?, ?)",
                  ("2999-01-01T00:00:00", "SECRETCO", json.dumps(rep)))
    with sqlite3.connect(tel) as c:
        c.execute("create table data_health (run_id text, sector text)")
        c.execute("insert into data_health values ('g1', 'generic')")
    assert R.main(["--scores", str(scores), "--telemetry", str(tel)]) == 0
    text = capsys.readouterr().out
    assert "generic: reports 1" in text and "BUY -> NEUTRAL: 1" in text
    assert "SECRETCO" not in text
