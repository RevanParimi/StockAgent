"""FIX-042 step 1's replay (scripts/fix042_replay.py): the sample it picks, what
it counts, and that it rebuilds the prompt `SignalAggregator.run` sends. No
model is called: the run-mode test answers with a stub."""
import json
import logging
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from scripts import fix042_replay as rp

PROMPTS = Path(__file__).resolve().parents[2] / "src/backend/shared/prompts/signal_aggregator.py"

# The old template's seven fields, as `SignalAggregator.run` filled them
# before FIX-042 (git show e507553:src/backend/shared/prompts/signal_aggregator.py).
OLD = SimpleNamespace(
    SYSTEM_PROMPT="OLD SYSTEM",
    AGGREGATION_PROMPT="{ticker}|{company_name}|{agent_scores_block}|{weighted_score:.3f}|"
                       "{conflict_flags}|{agent_narratives}|{report_date}")


def _output(name, score, error="", **extra):
    from core.schemas.pipeline import AgentOutput
    return AgentOutput(agent=name, ticker="TESTCO", overall_score=score, error=error,
                       summary=f"{name} summary", **extra)


@pytest.mark.parametrize("value", ["BUY", "strong_buy", "Strong  Buy", " neutral ", None, "",
                                   "STRONG_SELL"])
def test_verdicts_are_read_as_the_shelf_reads_them(value):
    from core.discovery.shelf import BUY_VERDICTS, plain_verdict
    assert rp.plain_verdict(value) == plain_verdict(value)
    assert rp.BUY_VERDICTS == set(BUY_VERDICTS)


@pytest.mark.parametrize("path", ["automobile", "banking_bfsi", "it_sector",
                                  "renewable_energy", "generic"])
def test_the_rebuilt_prompt_is_the_one_the_aggregator_sends(path):
    """Stored outputs (one errored, two far apart, narrative fields set) give
    the replay's `new` arm exactly the prompts the real run sends, and its
    `old` arm the old template filled with the same seven fields."""
    from backend.shared.pipeline.signal_aggregator import SignalAggregator
    from backend.shared.pipeline.unified_analyst import SECTOR_SPECS
    from backend.shared.prompts import signal_aggregator as new

    spec = SECTOR_SPECS[path]
    dims = list(spec.classes)
    outputs = {d: _output(d, 0.35 + 0.05 * i, bull_case_if=f"bull {i}", what_changed="x")
               for i, d in enumerate(dims)}
    outputs[dims[1]] = _output(dims[1], 0.5, error="no_real_time_data")
    weights = {d: round(1.0 / len(dims), 3) for d in dims}
    seen = []

    def fake_llm(system_prompt, user_prompt):
        seen.append((system_prompt, user_prompt))
        return json.dumps({"final_score": 0.5, "verdict": "NEUTRAL"})

    with patch.object(SignalAggregator, "_call_llm", side_effect=fake_llm), \
         patch("backend.shared.pipeline.verdict_shadow.log_verdict_shadow", lambda **k: None), \
         patch("backend.shared.pipeline.signal_aggregator.log_llm_call", lambda **k: None), \
         patch("services.clients.llm_client.ObservedOpenAI"):
        SignalAggregator().run("TESTCO", "Test Co Ltd", outputs, learned_weights=weights,
                               sector=path)

    stored = {n: rp.StoredOutput(json.loads(json.dumps(o.model_dump(), default=str)))
              for n, o in outputs.items()}
    blocks = rp.prompt_blocks(SignalAggregator.__new__(SignalAggregator), stored, weights)
    arms = rp.arm_prompts(OLD, new, path, dims, spec.has_valuation_extras, "TESTCO",
                          "Test Co Ltd", blocks, str(date.today()))
    assert arms["new"] == seen[0]
    assert arms["old"] == arms["old2"]
    assert arms["old"][0] == "OLD SYSTEM"
    fields = arms["old"][1].split("|")
    assert fields[0:2] == ["TESTCO", "Test Co Ltd"]
    assert fields[2] in seen[0][1] and fields[5] in seen[0][1]
    assert f"Weighted composite score (pre-calculated): {fields[3]}" in seen[0][1]
    assert f"Conflict flags detected: {fields[4]}" in seen[0][1]
    assert fields[6] == str(date.today())


def test_other_paths_keys_are_those_with_an_underscore_this_path_does_not_score():
    dims = {"banking_bfsi": ["fundamentals", "risk", "pattern_analysis", "macro_policy"],
            "automobile": ["sales_demand", "pattern_analysis", "risk_macro"],
            "generic": ["macro", "risk"]}
    assert rp.other_keys("banking_bfsi", dims) == {"sales_demand", "risk_macro"}
    assert rp.names_other_key("weak sales_demand offsets it", {"sales_demand"})
    assert not rp.names_other_key("weak sales_demands", {"sales_demand"})


@pytest.mark.parametrize("raw, bad", [
    ('```json\n{"final_score": 0.6, "verdict": "BUY"}\n```', False),
    ('{"final_score": 0.6, "verdict": "BUY"}', False),
    ("not json", True), ("{}", True), ('{"final_score": 0.6}', True),
    ('[{"final_score": 0.6, "verdict": "BUY"}]', True), ("", True)])
def test_an_answer_the_parser_falls_back_on_is_unusable(raw, bad):
    assert rp.unusable(raw) is bad


def _arm(score, verdict, tokens=100, unusable=False, leak=False):
    return {"score": score, "verdict": verdict, "unusable": unusable, "leak": leak,
            "out_tokens": tokens}


def test_the_counts_by_hand():
    """Floor 0.55. Row 1: new falls under the floor and out of BUY. Row 2: new
    rises over it and into BUY. Row 3: new failed; old2 falls to SELL."""
    rows = [
        {"old": _arm(0.60, "BUY"), "new": _arm(0.50, "NEUTRAL", 80), "old2": _arm(0.62, "BUY")},
        {"old": _arm(0.50, "NEUTRAL"), "new": _arm(0.56, "buy", 90, leak=False),
         "old2": _arm(0.54, "NEUTRAL", leak=True)},
        {"old": _arm(0.70, "STRONG BUY"), "new": None, "old2": _arm(0.40, "SELL", unusable=True)},
    ]
    out = rp.summarise(rows, 0.55)
    assert out["n"] == 3
    assert out["new"] == {"pairs": 2, "mean_abs_delta": 0.08, "mean_delta": -0.02,
                          "floor_crossings": 2, "buy_changes": 2}
    assert out["old2"] == {"pairs": 3, "mean_abs_delta": 0.12, "mean_delta": -0.08,
                           "floor_crossings": 1, "buy_changes": 1}
    assert out["arms"]["new"] == {"answered": 2, "failed": 1, "unusable": 0,
                                  "names_other_path_key": 0, "out_tokens_mean": 85,
                                  "out_tokens_max": 90}
    assert out["arms"]["old2"]["unusable"] == 1
    assert out["arms"]["old2"]["names_other_path_key"] == 1


def _report(ticker, sector, score=0.6, dims=("fundamentals", "risk"), drop_weight=False):
    outputs = {d: {"agent": d, "ticker": ticker, "overall_score": score, "summary": "s",
                   "error": ""} for d in dims}
    weights = {d: {"raw": score, "weight": 0.5, "weighted": score * 0.5} for d in dims}
    if drop_weight:
        weights.pop(dims[0])
    return json.dumps({"ticker": ticker, "company_name": f"{ticker} Ltd", "final_score": score,
                       "model_verdict": "BUY", "agent_outputs": outputs,
                       "weighted_agent_scores": weights,
                       "data_health": {"sector": sector} if sector else None,
                       "decision_gate": {"run_id": f"run-{ticker}"}})


def test_the_sample_is_newest_first_one_per_stock_and_capped():
    now = datetime(2026, 12, 3, tzinfo=timezone.utc)
    rows = [
        ("2026-12-02T10:00", "AAA", _report("AAA", "banking_bfsi")),
        ("2026-12-02T09:00", "AAA", _report("AAA", "banking_bfsi", 0.4)),   # same stock
        ("2026-12-01T10:00", "BBB", _report("BBB", "banking_bfsi", drop_weight=True)),
        ("2026-11-30T10:00", "CCC", _report("CCC", None)),                   # path from the run
        ("2026-11-29T10:00", "DDD", _report("DDD", "banking_bfsi")),
        ("2026-11-28T10:00", "EEE", _report("EEE", "banking_bfsi")),         # over the cap
        ("2026-11-27T10:00", "FFF", _report("FFF", "it_sector")),
        ("2026-10-01T10:00", "GGG", _report("GGG", "it_sector")),            # before `since`
        ("2026-11-26T10:00", "HHH", "not json"),
    ]
    rows.sort(key=lambda r: r[0], reverse=True)
    picked = rp.select_sample(rows, {"run-CCC": "generic"}, ["banking_bfsi", "it_sector", "generic"],
                              2, (now - timedelta(days=30)).strftime("%Y-%m-%d"))
    assert [t for _, t, _ in picked["banking_bfsi"]] == ["AAA", "DDD"]
    assert picked["banking_bfsi"][0][2]["final_score"] == 0.6
    assert [t for _, t, _ in picked["it_sector"]] == ["FFF"]
    assert [t for _, t, _ in picked["generic"]] == ["CCC"]


@pytest.fixture
def stores(tmp_path, monkeypatch):
    """A score history and a telemetry store with three banking reports
    (two stocks) and one generic, and 30 days of aggregator calls."""
    from backend.shared.config import settings
    today = datetime.now(timezone.utc)
    scores = tmp_path / "scores.db"
    with sqlite3.connect(scores) as c:
        c.execute("create table score_history (run_at text, ticker text, report_json text)")
        for i, (t, s) in enumerate([("AAA", "banking_bfsi"), ("AAA", "banking_bfsi"),
                                    ("BBB", "banking_bfsi"), ("CCC", "generic")]):
            c.execute("insert into score_history values (?, ?, ?)",
                      ((today - timedelta(hours=i + 1)).isoformat(), t, _report(t, s)))
    tel = tmp_path / "telemetry.db"
    with sqlite3.connect(tel) as c:
        c.execute("create table data_health (run_id text, sector text)")
        c.execute("create table llm_calls (ts text, caller text, input_tokens int, "
                  "output_tokens int, success int)")
        for n in range(10):
            c.execute("insert into llm_calls values (?, 'aggregation:X', ?, ?, 1)",
                      ((today - timedelta(days=1)).isoformat(), 2400 + n, 1400 + n))
    monkeypatch.setattr(settings, "SCORE_DB_PATH", str(scores))
    monkeypatch.setattr(settings, "TELEMETRY_DB_PATH", str(tel))
    monkeypatch.setattr(rp, "_EMBEDDED", {
        "new": PROMPTS.read_text(encoding="utf-8"),
        "old": "SYSTEM_PROMPT = 'OLD SYSTEM'\n"
               "AGGREGATION_PROMPT = '{ticker} {weighted_score:.3f} {report_date}'\n",
        "revs": {"new": "new1234", "old": "old1234"}}, raising=False)
    yield
    logging.disable(logging.NOTSET)


def test_the_plan_calls_no_model(stores, capsys):
    with patch("services.clients.llm_client.ObservedOpenAI",
               side_effect=AssertionError("no client in the plan")):
        assert rp.main(["--per-path", "5"]) == 0
    out = capsys.readouterr().out
    assert "'banking_bfsi': 2" in out and "'generic': 1" in out
    assert "reports 3 calls 9" in out
    assert "plan only: no model call made" in out
    assert re.search(r"p50 aggregator call \(2405 in, 1405 out\): \$0\.02", out)


def test_the_run_logs_each_call_as_the_replays_and_prints_no_ticker(stores, capsys):
    """The stub answers the old prompt BUY at 0.60 and the new one NEUTRAL at
    0.50: every report crosses the floor and leaves BUY under `new`, none
    under `old2`."""
    from backend.shared.pipeline.signal_aggregator import SignalAggregator
    logged = []

    def fake_llm(self, system_prompt, user_prompt):
        self._last_prompt_tokens, self._last_completion_tokens = 2000, 700
        if system_prompt == "OLD SYSTEM":
            return json.dumps({"final_score": 0.60, "verdict": "BUY"})
        return json.dumps({"final_score": 0.50, "verdict": "NEUTRAL",
                           "top_risks": ["weak sales_demand"]})

    with patch.object(SignalAggregator, "_call_llm", fake_llm), \
         patch("services.clients.llm_client.ObservedOpenAI"), \
         patch("services.data.stores.run_logger.log_llm_call",
               side_effect=lambda **k: logged.append(k)):
        assert rp.main(["--yes"]) == 0
    out = capsys.readouterr().out
    assert len(logged) == 9
    assert {k["phase"] for k in logged} == {"replay_fix042"}
    assert sorted(k["agent_name"] for k in logged) == sorted(["old", "new", "old2"] * 3)
    banking = json.loads(re.search(r"^banking_bfsi (\{.*\})$", out, re.M).group(1))
    assert banking["new"]["floor_crossings"] == 2 and banking["new"]["buy_changes"] == 2
    assert banking["old2"]["floor_crossings"] == 0 and banking["old2"]["buy_changes"] == 0
    assert banking["arms"]["new"]["names_other_path_key"] == 2
    assert banking["arms"]["old"]["names_other_path_key"] == 0
    for ticker in ("AAA", "BBB", "CCC"):
        assert ticker not in out


def test_the_emitted_program_carries_both_prompts_and_compiles():
    own = Path(rp.__file__).read_text(encoding="utf-8")
    program = rp.build_program("NEW = 1", "OLD = 2", own, {"new": "abc", "old": "def"})
    compile(program, "fix042_program", "exec")
    ns = {"__name__": "fix042_program"}
    exec(compile(program, "fix042_program", "exec"), ns)
    assert ns["_EMBEDDED"]["revs"] == {"new": "abc", "old": "def"}
    assert rp.load_source("m", ns["_EMBEDDED"]["new"]).NEW == 1


@pytest.mark.parametrize("file_value", ["<stdin>", None])
def test_the_piped_program_finds_the_product_from_the_working_folder(file_value, monkeypatch, tmp_path):
    """Piped to `python -`, Python sets `__file__` to "<stdin>" (3.13) or not
    at all: the product is looked up from the working folder (/app), not one
    folder above it."""
    own = Path(rp.__file__).read_text(encoding="utf-8")
    program = rp.build_program("NEW = 1", "OLD = 2", own, {"new": "a", "old": "b"})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))  # the program adds to it
    ns = {"__name__": "fix042_program"}
    if file_value is not None:
        ns["__file__"] = file_value
    exec(compile(program, "fix042_program", "exec"), ns)
    assert ns["_REPO"] == tmp_path
    assert str(tmp_path / "src") in sys.path
