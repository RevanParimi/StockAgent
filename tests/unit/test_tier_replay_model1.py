"""MODEL-1's gates (scripts/tier_replay.py): the rule by rows worked by hand, the
arms, what counts as an unusable answer, and that nothing runs outside the copy.
No model is called: a stub stands where the OpenAI client is."""
import json
import logging
import sqlite3
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from scripts import tier_replay as tr


@pytest.fixture(autouse=True)
def logging_stays_on():
    """`main` turns logging off for its own process; the next test's must be on."""
    before = logging.root.manager.disable
    yield
    logging.disable(before)


class FakeInner:
    """Stands for the OpenAI client; `answer(kwargs)` gives the text."""

    def __init__(self, answer, finish="stop"):
        self.sent = []

        def create(**kwargs):
            self.sent.append(kwargs)
            text = answer(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish)],
                usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5), provider="host-a")

        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))


def ans(score=0.5, model="NEUTRAL", bound="NEUTRAL", unusable=0):
    return {"score": score, "model": model, "bound": bound, "unusable": unusable}


def stock(now, now2, new, new2):
    return {"now": now, "now2": now2, "new": new, "new2": new2}


# -- the rule ---------------------------------------------------------------

def test_one_stocks_excess_by_hand():
    buy, no = ans(model="BUY"), ans()
    # new says BUY once of two, today never: 2 of the 4 pairs differ, no noise.
    assert tr.excess(stock(no, no, buy, no), "model_buy", 0.55, ("new", "new2")) == (0.5, 0.0)
    # today disagrees with itself; whatever the candidate says, 2 of 4 differ.
    assert tr.excess(stock(buy, no, buy, buy), "model_buy", 0.55, ("new", "new2")) == (0.5, 1.0)
    # the floor is inclusive, as the shelf's door is.
    assert tr.excess(stock(ans(0.55), ans(0.55), ans(0.56), ans(0.549)), "over_floor", 0.55,
                     ("new", "new2")) == (0.5, 0.0)
    assert tr.reading(ans(bound="STRONG_BUY"), "bound_buy", 0.55) is True


def test_a_stock_with_an_answer_missing_is_left_out_of_the_measure():
    gone = {"score": None, "model": None, "bound": None, "unusable": 1}
    assert tr.excess(stock(ans(), ans(), gone, ans()), "over_floor", 0.55, ("new", "new2")) is None


def flips(n, differing):
    """n stocks, no noise; on `differing` of them the candidate always differs."""
    def new(i):
        return ans(model="BUY" if i < differing else "NEUTRAL")
    return {f"s{i}": stock(ans(), ans(), new(i), new(i)) for i in range(n)}


@pytest.mark.parametrize("n, differing, d, passes", [
    (40, 0, 0.0, True),
    (100, 2, 0.02, True),       # a resample misses both 13% of the time: the bound is 0
    (100, 5, 0.05, False),      # D is allowed, but a resample misses all five only 0.6%
    (40, 3, 0.075, False),      # D above 0.05
    (10, 1, 0.1, False),        # D above 0.05 only: a resample misses the one 35% of the time
])
def test_the_rule_on_d_and_its_lower_bound(n, differing, d, passes):
    got = tr.judge_part(flips(n, differing), ("model_buy",), 0.55)
    assert got["measures"]["model_buy"]["D"] == d
    assert got["pass"] is passes


def test_noise_is_taken_off_and_can_go_below_zero():
    rows = {f"s{i}": stock(ans(model="BUY"), ans(), ans(), ans()) for i in range(20)}
    m = tr.judge_part(rows, ("model_buy",), 0.55)["measures"]["model_buy"]
    assert (m["new"], m["noise"], m["D"], m["ok"]) == (0.5, 1.0, -0.5, True)


def test_more_unusable_answers_than_today_fail_the_part():
    rows = flips(20, 0)
    rows["s0"]["now"]["unusable"] = 1
    rows["s1"]["new"]["unusable"] = 1
    assert tr.judge_part(rows, ("model_buy",), 0.55)["pass"] is True      # one each: no more
    rows["s2"]["new2"]["unusable"] = 1
    assert tr.judge_part(rows, ("model_buy",), 0.55)["pass"] is False


def test_one_low_arm_is_held_to_todays_rate_not_its_total():
    rows = flips(20, 0)
    for s in rows.values():
        s["low"] = ans()
    rows["s0"]["now"]["unusable"] = rows["s1"]["now2"]["unusable"] = 1      # 1 an arm
    rows["s0"]["low"]["unusable"] = 1
    assert tr.judge_part(rows, ("model_buy",), 0.55, ("low",))["pass"] is True
    rows["s3"]["low"]["unusable"] = 1
    assert tr.judge_part(rows, ("model_buy",), 0.55, ("low",))["pass"] is False


def test_an_answer_never_asked_for_or_no_rows_is_no_pass():
    rows = flips(20, 0)
    del rows["s5"]["new2"]
    got = tr.judge_part(rows, ("model_buy",), 0.55)
    assert got["rows_missing"] == 1 and got["pass"] is False
    assert tr.judge_part({}, ("model_buy",), 0.55)["pass"] is False


def shock_rows(now_right, new_right, new_parsed=True):
    return ([{"arm": "now", "parsed": True, "right": r} for r in now_right]
            + [{"arm": "new", "parsed": new_parsed, "right": r} for r in new_right])


def test_the_shock_rule():
    assert tr.judge_shock(shock_rows([True, False, None], [True, False, None]))["pass"] is True
    assert tr.judge_shock(shock_rows([True, True, None], [True, False, None]))["pass"] is False
    assert tr.judge_shock(shock_rows([True], [True], new_parsed=False))["pass"] is False
    assert tr.judge_shock(shock_rows([True, True], [True]))["pass"] is False     # one not asked


def chat_row(arm, latency=10.0, **faults):
    return {"arm": arm, "latency": latency, **{f: 0 for f in tr.CHAT_FAULTS}, **faults}


def test_the_chat_rule():
    assert tr.judge_chat([chat_row("now"), chat_row("new", 45.0)])["pass"] is True
    assert tr.judge_chat([chat_row("now"), chat_row("new", 45.1)])["pass"] is False
    for fault in tr.CHAT_FAULTS:
        assert tr.judge_chat([chat_row("now"), chat_row("new", **{fault: 1})])["pass"] is False
        assert tr.judge_chat([chat_row("now", **{fault: 1}), chat_row("new", **{fault: 1})])["pass"]


def bulk_rows(**per_arm):
    return [{"arm": a, "right": r, "unusable": u} for a, (r, u) in per_arm.items()]


def test_the_bulk_rule():
    judge = lambda **k: tr.judge_bulk(bulk_rows(**k), more=("right",), fewer=("unusable",))["pass"]
    assert judge(now=(1, 0), now2=(0, 1), new=(1, 1), new2=(0, 0)) is True
    assert judge(now=(1, 0), now2=(1, 0), new=(1, 0), new2=(0, 0)) is False
    assert judge(now=(1, 0), now2=(1, 0), new=(1, 1), new2=(1, 0)) is False
    assert judge(now=(1, 0), now2=(1, 0), new=(1, 0)) is False


# -- the arms ---------------------------------------------------------------

CALL = {"model": "today", "temperature": 0.2, "max_tokens": 300, "messages": [{"role": "user"}],
        "extra_body": {"reasoning": {"enabled": False}, "provider": {"require_parameters": True}}}


def test_an_arm_changes_the_model_and_low_the_reasoning_and_nothing_else():
    assert tr.arm_request(CALL, "now") == tr.arm_request(CALL, "now2") == CALL
    for arm in ("new", "new2"):
        assert tr.arm_request(CALL, arm) == {**CALL, "model": "deepseek/deepseek-v4.1-flash-1214"}
    low = tr.arm_request(CALL, "low")
    assert low["extra_body"] == {"reasoning": {"effort": "low"}, "provider": {"require_parameters": True}}
    assert {k: v for k, v in low.items() if k not in ("model", "extra_body")} == {
        k: v for k, v in CALL.items() if k not in ("model", "extra_body")}
    assert CALL["extra_body"]["reasoning"] == {"enabled": False}      # the caller's own is untouched


def test_a_failed_attempt_is_kept_and_raised():
    def fail(_kwargs):
        raise TimeoutError("slow")

    client = tr.ArmClient(FakeInner(fail), "new")
    with pytest.raises(TimeoutError):
        client.chat.completions.create(**CALL)
    assert client.record()["error"] == "TimeoutError" and client.record()["tries"] == 1


# -- the reasoning chain, through the product's own analyst and aggregator ---

def block(score):
    return {"score": score, "summary": "s", "sub_scores": {}, "key_risks": [], "key_positives": []}


def case(path="generic"):
    from backend.shared.pipeline.unified_analyst import SECTOR_SPECS
    from backend.shared.schemas.pipeline import StockQuery
    from services.data.context.bundle_builder import SectorDataBundle
    dims = list(SECTOR_SPECS[path].classes)
    return dims, {"item": f"{path}-01", "path": path, "ticker": "TESTCO", "company": "Test Co Ltd",
                  "weights": {d: 1 / len(dims) for d in dims},
                  "query": StockQuery(ticker="TESTCO", company_name="Test Co Ltd",
                                      analysis_date=date(2026, 12, 23)),
                  "bundle": SectorDataBundle(sections={"company_news": "orders rose"}, has_real_data=True)}


def run_chain(answer, arm):
    """`analyse` on a stub: `answer(system_and_user_text)` gives each reply."""
    dims, c = case()
    inner = FakeInner(lambda kw: answer(dims, kw))
    with patch("backend.shared.pipeline.unified_analyst.get_llm_client", lambda: inner), \
         patch("backend.shared.pipeline.signal_aggregator.get_llm_client", lambda: inner), \
         patch("backend.shared.pipeline.unified_analyst.log_llm_call", lambda **k: None), \
         patch("backend.shared.pipeline.signal_aggregator.log_llm_call", lambda **k: None), \
         patch("backend.shared.pipeline.verdict_shadow.log_verdict_shadow", lambda **k: None):
        return tr.analyse(c, arm), inner


def analyst_then_verdict(score):
    def answer(dims, kwargs):
        if "Weighted composite score" in kwargs["messages"][1]["content"]:
            return json.dumps({"final_score": 0.61, "verdict": "BUY"})
        return json.dumps({d: block(score) for d in dims})
    return answer


def test_the_aggregator_reads_the_scores_that_arm_gave():
    row, inner = run_chain(analyst_then_verdict(0.7), "new")
    assert [k["model"] for k in inner.sent] == [tr.CANDIDATE] * 2
    assert "raw=0.700" in inner.sent[1]["messages"][1]["content"]
    assert (row["score"], row["model"], row["unusable"]) == (0.61, "BUY", 0)
    from backend.shared.pipeline.verdict_shadow import verdict_from_composite
    assert row["bound"] == verdict_from_composite(0.7)
    low, _ = run_chain(analyst_then_verdict(0.3), "now")
    assert low["bound"] == verdict_from_composite(0.3) != row["bound"]
    assert low["analyst"]["prompt"] == row["analyst"]["prompt"]          # the same evidence


def test_a_missing_or_unreadable_dimension_is_a_fault_and_no_data_is_not():
    def answer(kind):
        def reply(dims, kwargs):
            if "Weighted composite score" in kwargs["messages"][1]["content"]:
                return json.dumps({"final_score": 0.5, "verdict": "NEUTRAL"})
            blocks = {d: block(0.5) for d in dims}
            if kind == "missing":
                del blocks[dims[0]]
            elif kind == "unreadable":
                blocks[dims[0]]["score"] = "high"
            else:
                blocks[dims[0]] = {"no_data": True}
            return json.dumps(blocks)
        return reply

    assert run_chain(answer("missing"), "new")[0]["unusable"] == 1
    assert run_chain(answer("unreadable"), "new")[0]["unusable"] == 1
    assert run_chain(answer("no data"), "new")[0]["unusable"] == 0


def test_an_analysis_that_cannot_be_read_gives_no_verdict_and_asks_no_aggregator():
    row, inner = run_chain(lambda dims, kw: "sorry, I cannot", "new")
    assert (row["unusable"], row["score"], row["bound"]) == (1, None, None)
    assert len(inner.sent) == 1


def test_an_aggregator_answer_the_parser_falls_back_on_is_unusable():
    from core.schemas.pipeline import AgentOutput
    dims, c = case()
    outputs = {d: AgentOutput(agent=d, ticker="TESTCO", overall_score=0.6) for d in dims}
    inner = FakeInner(lambda kw: '{"final_score": 0.6')
    with patch("backend.shared.pipeline.signal_aggregator.get_llm_client", lambda: inner), \
         patch("backend.shared.pipeline.signal_aggregator.log_llm_call", lambda **k: None), \
         patch("backend.shared.pipeline.verdict_shadow.log_verdict_shadow", lambda **k: None):
        row = tr.aggregate(c, outputs, "now")
    assert (row["unusable"], row["score"], row["model"]) == (1, 0.5, "NEUTRAL")


# -- the fast tier ------------------------------------------------------------

@pytest.mark.parametrize("raw, result, expect, parsed, right", [
    ('{"severity": 0.9, "direction": "risk_off"}', ("risk_off", 0.9), "crash", True, True),
    ('{"severity": 0.6, "direction": "risk_off"}', ("risk_off", 0.6), "crash", True, False),
    ('{"severity": 0.1, "direction": "neutral"}', ("neutral", 0.1), "calm", True, True),
    ('{"severity": 0.1, "direction": "risk_on"}', ("risk_on", 0.1), "calm", True, False),
    ("```json\n{}\n```", ("neutral", 0.0), "calm", False, False),     # the check reads "no shock"
    ('{"direction": "neutral"}', ("neutral", 0.0), "calm", False, False),
    ('{"severity": 0.2, "direction": "neutral"}', ("neutral", 0.2), None, True, None),
])
def test_what_a_shock_answer_says(raw, result, expect, parsed, right):
    known = tr.NIGHTS[expect][0] if expect else None
    got = tr.shock_reading(raw, {"direction": result[0], "severity": result[1]}, known, 0.7)
    assert (got["parsed"], got["right"]) == (parsed, right)


def test_the_shock_check_runs_on_the_threads_own_arm(monkeypatch):
    from core.intelligence.rl.workflows import preopen_check as pc
    monkeypatch.setattr(pc.settings, "LLM_MODEL_FAST", "test/today")
    inner = FakeInner(lambda kw: '{"severity": 0.8, "direction": "risk_off", "headline": "x"}')
    with patch("services.clients.llm_client.get_llm_client", lambda: inner), \
         patch("services.clients.llm_client.record_llm_call", lambda *a, **k: None), tr.arm_factory():
        for arm in ("now", "new"):
            result, client = tr._on_arm(arm, lambda: pc._rate_overnight_shock(date(2026, 12, 23), "n"))
            assert result["severity"] == 0.8 and client.arm == arm
    assert [k["model"] for k in inner.sent] == ["test/today", tr.CANDIDATE]
    assert all(k["extra_body"]["provider"] == {"require_parameters": True} for k in inner.sent)


# -- the bulk tier ------------------------------------------------------------

def dossier():
    from backend.shared.schemas.dossier import DossierObservation, ResponseSignature, TickerDossier
    return TickerDossier(
        ticker="TESTCO", sector="generic", created_at="2026-11-01", last_updated="2026-12-01",
        observations=[DossierObservation(date="2026-12-01", observation="fell")],
        response_signatures=[ResponseSignature(signature_id="SIG-001", trigger_tags=["earnings"],
                                               response="falls", occurrences=2)])


def distilled(raw):
    from core.intelligence.rl.agents.dossier_curator import distill_dossier
    d, inner = dossier(), FakeInner(lambda kw: raw)
    with patch("services.clients.llm_client.get_llm_client", lambda: inner), \
         patch("services.clients.llm_client.record_llm_call", lambda *a, **k: None), tr.arm_factory():
        result, client = tr._on_arm("new", lambda: distill_dossier(d))
    return tr.distill_faults(d, client.last()["raw"], result.version > d.version)


def test_what_a_distillation_invents():
    good = {"observations_to_fold": ["2026-12-01"],
            "signature_updates": [{"action": "drop", "signature_id": "SIG-001"}]}
    assert distilled(json.dumps(good)) == {"unusable": 0, "invented": 0}
    bad = {"observations_to_fold": ["2026-12-01", "2026-11-30"],
           "signature_updates": [{"action": "drop", "signature_id": "SIG-009"},
                                 {"action": "create", "signature_id": "SIG-010"}]}
    assert distilled(json.dumps(bad)) == {"unusable": 0, "invented": 2}
    assert distilled("not json") == {"unusable": 1, "invented": 0}
    # read as JSON, but nothing the distillation could apply
    assert distilled('{"observations_to_fold": [{"date": "2026-12-01"}]}')["unusable"] == 1


def test_the_dossiers_the_product_saved_are_found(tmp_path):
    """Production: one folder a sector, one a ticker (the first run found none)."""
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    PredictionStore("TESTCO", sector="generic", base_dir=str(tmp_path)).save_dossier(dossier())
    empty = dossier().model_copy(update={"ticker": "BARECO", "observations": []})
    PredictionStore("BARECO", sector="generic", base_dir=str(tmp_path)).save_dossier(empty)
    assert [d.ticker for d in tr.stored_dossiers(tmp_path)] == ["TESTCO"]


def test_only_corroborated_numbers_are_the_truth_and_the_keys_match():
    from core.ipo.extract import DocExtraction
    known = tr.truths({
        "revenue_cr": [{"value": 100.0, "as_of": "FY2025", "status": "corroborated"},
                       {"value": None, "as_of": "FY2024", "status": None}],
        "peer_pe": [{"value": 30.0, "label": "Kajaria", "status": "corroborated"}],
        "issue_pe": {"value": 22.0, "status": "corroborated"},
        "ebitda_margin": {"value": None, "status": None}})
    assert known == {("revenue_cr", "fy2025"): 100.0, ("peer_pe", "kajaria"): 30.0, ("issue_pe", ""): 22.0}
    said = tr.stated(DocExtraction(url="u", revenue_cr=[("FY2025", 101.0)], peer_pe=[("KAJARIA", 60.0)]))
    assert said == {("revenue_cr", "fy2025"): 101.0, ("peer_pe", "kajaria"): 60.0}
    assert tr.stated(None) == {}


def test_documents_are_drawn_only_from_issues_with_a_corroborated_number(tmp_path):
    for symbol, status in (("GOODCO", "corroborated"), ("DARKCO", None)):
        docs = [{"kind": "financials", "url": f"https://{symbol}.in/{i}", "content": "c"} for i in range(4)]
        (tmp_path / f"{symbol}.json").write_text(json.dumps({"symbol": symbol, "docs": docs}))
        (tmp_path / f"{symbol}.substance.json").write_text(json.dumps(
            {"substance": {"issue_pe": {"value": 20.0 if status else None, "status": status}}}))
    drawn = tr.stored_documents(tmp_path, want=3)
    assert len(drawn) == 3 and {d[2] for d in drawn} == {"GOODCO"}
    assert [d[0].url for d in drawn] == [d[0].url for d in tr.stored_documents(tmp_path, want=3)]


def test_names_are_a_seeded_draw_and_a_symbol_is_not_a_name():
    names = {"AAA": "Alpha Ltd", "BBB": "BBB", "CCC": "", "DDD": "Delta Ltd", "EEE": "Echo Ltd"}
    got = tr.draw_names(list(names), names.get, want=3)
    assert sorted(got) == [("AAA", "Alpha Ltd"), ("DDD", "Delta Ltd"), ("EEE", "Echo Ltd")]
    assert got == tr.draw_names(reversed(list(names)), names.get, want=3)


def test_the_resolver_is_the_products_own_and_is_right_only_on_the_symbol(tmp_path):
    (tmp_path / "names.json").write_text(json.dumps([["MARUTI", "Maruti Suzuki India Limited"]]))
    replies = {"today": '{"ticker": "MARUTI.NS", "company_name": "x", "exchange": "NSE"}',
               tr.CANDIDATE: '{"ticker": "MSUMI", "company_name": "x", "exchange": "NSE"}'}
    inner = FakeInner(lambda kw: replies.get(kw["model"], replies["today"]))
    args = SimpleNamespace(out=tmp_path, yes=True)
    with patch("backend.shared.pipeline.base_orchestrator.get_llm_client", lambda: inner), \
         patch("backend.shared.pipeline.base_orchestrator.log_llm_call", lambda **k: None):
        assert tr.part_resolver(SimpleNamespace(), args) == 0
    rows = {r["arm"]: r["right"] for r in tr.read_rows(tmp_path, "resolver")}
    assert rows == {"now": 1, "now2": 1, "new": 0, "new2": 0}
    assert "Maruti Suzuki India Limited" in inner.sent[0]["messages"][1]["content"]


# -- the runner ---------------------------------------------------------------

def test_a_plan_sends_nothing_and_a_second_run_asks_only_what_is_missing(tmp_path, capsys):
    asked = []

    def job(item, arm, boom=False):
        def work():
            asked.append((item, arm))
            if boom:
                raise RuntimeError("TESTCO broke")
            return {"unusable": 0}
        return {"part": "reports", "item": item, "arm": arm}, work

    jobs = [job("a", "now"), job("a", "new", boom=True)]
    assert tr.run_jobs(tmp_path, "reports", jobs, False, {"model_calls": 2}) == 0
    assert asked == [] and not (tmp_path / "reports.jsonl").exists()
    assert tr.run_jobs(tmp_path, "reports", jobs, True, {"model_calls": 2}) == 1
    assert "TESTCO" not in capsys.readouterr().out
    asked.clear()
    assert tr.run_jobs(tmp_path, "reports", [job("a", "now"), job("a", "new")], True,
                       {"model_calls": 2}) == 0
    assert asked == [("a", "new")]
    assert len(tr.read_rows(tmp_path, "reports")) == 2


# -- the copy -----------------------------------------------------------------

@pytest.fixture
def live(tmp_path):
    app = tmp_path / "live"
    for name in ("core", "scripts", "data/predictions/generic", "data/backups", "data/logs",
                 "data/portfolio", "logs"):
        (app / name).mkdir(parents=True)
    (app / "config.yaml").write_text("llm: {}")
    (app / "core" / "a.py").write_text("x = 1")
    (app / "data/predictions/generic/T_dossier.json").write_text("{}")
    (app / "data/portfolio/book.json").write_text("{}")
    for name in ("scores.db", "users.db"):
        conn = sqlite3.connect(app / "data" / name)
        conn.execute("create table t (a)")
        conn.execute("insert into t values (7)")
        conn.commit()
        conn.close()
    (app / "data/users.db-wal").write_text("")
    return app


def test_the_copy_holds_what_is_read_and_leaves_private_data_behind(live, tmp_path):
    before = sorted(str(p) for p in live.rglob("*"))
    to = tmp_path / "copy"
    env = tr.prepare(live, to)
    assert sqlite3.connect(to / "data/scores.db").execute("select a from t").fetchone() == (7,)
    assert (to / "data/predictions/generic/T_dossier.json").exists()
    assert (to / "scripts/tier_replay.py").exists() and (to / "core/a.py").exists()
    for gone in ("data/users.db", "data/users.db-wal", "data/portfolio", "data/backups"):
        assert not (to / gone).exists(), gone
    assert list((to / "data/logs").iterdir()) == []
    assert sorted(str(p) for p in live.rglob("*")) == before
    assert f"PREDICTION_DATA_DIR={to}/data/predictions" in env and "-u HC_PING_KEY" in env
    with pytest.raises(SystemExit):
        tr.prepare(live, to)


def test_a_part_refuses_to_run_where_it_could_write_or_send_outside_the_copy(tmp_path):
    inside = {"SCORE_DB_PATH": "data/scores.db"}
    assert "not a copy" in tr.why_not_a_copy(tmp_path, {}, inside)
    (tmp_path / tr.MARKER).write_text("/app")
    assert tr.why_not_a_copy(tmp_path, {}, inside) == ""
    assert "SMTP_PASSWORD" in tr.why_not_a_copy(tmp_path, {"SMTP_PASSWORD": "x"}, inside)
    for outside in ("/app/data/predictions", "../live/data"):
        assert "PREDICTION_DATA_DIR" in tr.why_not_a_copy(tmp_path, {}, {"PREDICTION_DATA_DIR": outside})


def test_every_paid_part_refuses_here(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for part in tr.PARTS:
        with pytest.raises(SystemExit, match="refused"):
            tr.main([part, "--yes", "--out", str(tmp_path / "out")])
    assert not (tmp_path / "out").exists()


def test_the_judge_reads_the_rows_and_names_the_tiers(tmp_path, capsys):
    rows = [{"part": "reports", "item": f"g-{i}", "arm": arm, "agg": {"prompt": "p", "model": "m"}, **ans()}
            for i in range(10) for arm in tr.ARMS]
    (tmp_path / "reports.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert tr.main(["judge", "--out", str(tmp_path)]) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["reports"]["none"]["pass"] is True and got["reports"]["same_prompt"] is True
    assert got["tiers"]["reasoning"] is False          # the chain has not run
    assert got["spend"]["reports"]["m"][0] == 50
