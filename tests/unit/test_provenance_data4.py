"""DATA-4: from a trade to its advice, its analysis, its searches and model calls.

One real path is walked (`test_a_sale_leads_back_...`): the orchestrator's own
`analyse`, the review's own pipeline and advisor, the autopilot's own trade.
Only the network, the prices and the model are stubs. The other tests take one
writer each: what it keeps, and that a row from before it reads "not known".
"""
import asyncio
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.shared.pipeline import base_orchestrator as bo
from backend.shared.pipeline import decision_gate as dg
from backend.shared.pipeline import versions
from backend.shared.schemas.discovery import DeepDiveResult, DiscoveryCandidate, ShelfIdea
from backend.shared.schemas.feedback import PredictionEnvelope
from backend.shared.schemas.pipeline import (
    AgentOutput, DecisionGate, FinalReport, StockQuery)
from backend.shared.schemas.portfolio import (
    AdviceRecord, AppliedCorpAction, TransactionRecord)
from core.config import settings
from core.discovery import candidates
from core.portfolio import autopilot as ap
from core.portfolio import provenance
from services.data.stores import log_store
from services.data.stores.score_store import ScoreStore
from tests.unit.test_deploy_idle_cash_sa049 import (  # noqa: F401  (_pinned: autouse)
    D, _h, _idea, _pinned, _pipeline_world, _prices, _run, _store)
from tests.unit.test_idea_supply_pr004 import fresh_rules  # noqa: F401  (a fixture)

COMMIT = "04907ed5c0ffee"
RUN_AT = "2026-07-10T05:00:00"              # Friday 10:30 IST, before D's review
NEW = ("advice_id", "source_run_ids", "versions", "made_at", "basis", "source_run_id")


def _list_on_nse(*symbols):
    path = Path(settings.DISCOVERY_DATA_DIR) / "listing.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"as_of": "2026-07-09", "securities": {
        symbol: {"series": "EQ", "isin": "INE"} for symbol in symbols}}))
    return path


@pytest.fixture
def db(tmp_path, monkeypatch):
    """A telemetry database of this test's own, and NSE's list of the stocks used here."""
    _list_on_nse("MARUTI", "TCS", "INFY", "COFORGE", "P1")
    path = tmp_path / "telemetry.db"
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    yield path
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


@pytest.fixture
def scores(tmp_path, monkeypatch):
    path = str(tmp_path / "scores.db")
    monkeypatch.setattr(settings, "SCORE_DB_PATH", path)
    return path


def _rows(path, table):
    with closing(sqlite3.connect(str(path))) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY id")]


def _date_newest(path, run_at):
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("UPDATE score_history SET run_at = ? "
                     "WHERE id = (SELECT MAX(id) FROM score_history)", (run_at,))


def _report(ticker="MARUTI", run_id="", status="actionable", **kw):
    gate = DecisionGate(status=status, run_id=run_id) if run_id else None
    return FinalReport(ticker=ticker, company_name=ticker, final_score=0.5, verdict="NEUTRAL",
                       weighted_agent_scores={}, decision_gate=gate, **kw)


def _scored(path, run_id, run_at=RUN_AT, **kw):
    ScoreStore(db_path=path).save(_report(run_id=run_id, **kw))
    _date_newest(path, run_at)


class _Cars(bo.BaseSectorOrchestrator):
    SECTOR_NAME = "automobile"


def _analyse(monkeypatch, scores, run_at=RUN_AT):
    """MARUTI through the orchestrator's own `analyse`, which makes one search
    and one model call inside its run. Returns the report."""
    monkeypatch.setattr(bo, "get_llm_client", lambda *a, **k: MagicMock())
    orch = _Cars()
    orch._aggregator = MagicMock()
    orch._aggregator.run.return_value = _report()

    def the_one_call(query, run_id="", progress_callback=None):
        orch._last_gate_inputs = {}
        log_store.log_request_attempt(kind="search", provider="serper", outcome="ok")
        log_store.log_llm_call("unified_analyst", "m", 10, 5, 1.0, True)
        return {"valuation": AgentOutput(agent="valuation", ticker="MARUTI", overall_score=0.5)}
    query = StockQuery(ticker="MARUTI", company_name="Maruti Suzuki India Ltd")
    with patch.object(orch, "_resolve_ticker", return_value=query), \
            patch.object(orch, "_prefetch_nse_data"), \
            patch.object(orch, "_load_learned_weights", return_value=None), \
            patch.object(orch, "_run_unified", side_effect=the_one_call), \
            patch.object(dg, "assess_analysis",
                         side_effect=lambda run_id: DecisionGate(status="actionable",
                                                                 run_id=run_id)), \
            patch.object(dg, "apply_identity"), \
            patch.object(bo, "log_run_summary"), patch.object(bo, "log_run_api_usage"), \
            patch.object(bo, "log_analysis"), patch.object(bo, "snapshot_usage", return_value={}):
        report = orch.analyse("maruti")
    _date_newest(scores, run_at)
    return report


# ---------------------------------------------------------------------------
# the walk back
# ---------------------------------------------------------------------------

def test_a_sale_leads_back_to_its_advice_analysis_searches_and_model_calls(
        db, scores, tmp_path, monkeypatch):
    import core.portfolio.pipeline as pipeline
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", COMMIT)
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    report = _analyse(monkeypatch, scores)
    run_id = report.decision_gate.run_id
    assert run_id
    store, _ = _pipeline_world(tmp_path, monkeypatch, [_h("MARUTI", 100, 100.0, "automobile")],
                               50_000.0, [], {"MARUTI": 70.0})       # 30% down: the stop

    def narrate(rec, signals):
        log_store.log_llm_call("narrator", "m", 1, 1, 1.0, True)
        return "n"
    monkeypatch.setattr(pipeline, "narrate", narrate)
    assert pipeline.run_post_review_pipeline(D)["status"] == "completed"

    sale = next(t for t in store.load_transactions() if t.side == "SELL")
    assert (sale.symbol, sale.verdict, sale.basis) == ("MARUTI", "EXIT", "advice")
    walk = provenance.walk_back(sale.model_dump(), [a.model_dump() for a in store.load_advice()],
                                ScoreStore().get_records, db)
    assert walk["reaches_analysis"] is True and walk["basis"] == "advice"
    advice = walk["advice"]
    assert advice["advice_id"] == sale.advice_id != ""
    assert datetime.fromisoformat(advice["made_at"]).utcoffset() == timedelta(0)
    assert advice["versions"]["code"] == COMMIT == report.versions["code"]
    assert [(r["run_id"], r["of"]) for r in walk["runs"]] == [(run_id, "advice")]
    run = walk["runs"][0]
    assert (run["analysis"]["ticker"], run["analysis"]["run_at"]) == ("MARUTI", RUN_AT)
    assert [s["provider"] for s in run["searches"]] == ["serper"]
    assert [c["caller"] for c in run["model_calls"]] == ["unified_analyst"]

    # The narrator's call is about the stock and belongs to no analysis.
    calls = {c["caller"]: (c["run_id"], c["ticker"]) for c in _rows(db, "llm_calls")}
    assert calls == {"unified_analyst": (run_id, "MARUTI"), "narrator": (None, "MARUTI")}
    assert [(r["run_id"], r["ticker"]) for r in _rows(db, "request_attempts")] == [
        (run_id, "MARUTI")]


def test_two_advice_rows_of_one_day_stock_and_reason_have_two_ids(
        scores, tmp_path, monkeypatch):
    import core.portfolio.pipeline as pipeline
    _scored(scores, "run-1")
    store, _ = _pipeline_world(tmp_path, monkeypatch, [_h("MARUTI", 100, 100.0, "automobile")],
                               50_000.0, [], {"MARUTI": 100.0})
    for _ in range(2):
        pipeline.run_post_review_pipeline(D)
    first, second = store.load_advice()
    assert first.rationale_hash == second.rationale_hash
    assert first.advice_id and second.advice_id and first.advice_id != second.advice_id
    assert first.source_run_ids == second.source_run_ids == ["run-1"]


def test_a_failure_to_say_what_it_rests_on_never_costs_the_advice(
        scores, tmp_path, monkeypatch):
    import core.portfolio.pipeline as pipeline

    def broken(*a, **k):
        raise RuntimeError("planted")
    monkeypatch.setattr(pipeline.provenance, "advice_runs", broken)
    store, _ = _pipeline_world(tmp_path, monkeypatch, [_h("MARUTI", 100, 100.0, "automobile")],
                               50_000.0, [], {"MARUTI": 100.0})
    result = pipeline.run_post_review_pipeline(D)
    assert result["advice"] == 1
    rec, = store.load_advice()
    assert rec.verdict == "HOLD" and rec.source_run_ids == [] and rec.advice_id


def test_the_runs_an_advice_read(scores):
    """The forecast's run first; then the holding's score (newest usable gate),
    the top-up check (newest of any gate) and the exit rule's research verdict.
    A run at or after the session's close is not one of them."""
    _scored(scores, "research", "2026-07-06T05:00:00")
    _scored(scores, "score", "2026-07-09T05:00:00")
    _scored(scores, "abstained", "2026-07-10T05:00:00", status="abstain")
    _scored(scores, "after-close", "2026-07-13T10:00:00")            # 15:30 IST on D
    runs = provenance.advice_runs(" maruti ", D, ["forecast", "", "forecast"],
                                  "2026-07-06T05:00:00")
    assert runs == ["forecast", "score", "abstained", "research"]
    assert provenance.advice_runs("MARUTI", D, []) == ["score", "abstained"]
    assert provenance.advice_runs("NOHISTORY", D, ["forecast"]) == ["forecast"]


def test_an_unread_history_keeps_the_forecasts_run():
    def dark(*a):
        raise sqlite3.OperationalError("planted")
    assert provenance.advice_runs("MARUTI", D, ["forecast"], "", dark, dark) == ["forecast"]


# ---------------------------------------------------------------------------
# trades: every kind says what it rests on
# ---------------------------------------------------------------------------

def _advice(verdict, symbol="AAA", close=100.0, **kw):
    return AdviceRecord(date=D.isoformat(), user_id="u", symbol=symbol, verdict=verdict,
                        close=close, unrealised_pnl_pct=0.0, stop_pct=8.0, confidence=0.6,
                        rationale_hash="abc123", advice_id=f"id-{verdict}", **kw)


@pytest.mark.parametrize("verdict, sides", [
    ("EXIT", ["SELL"]), ("TRIM", ["SELL"]), ("ADD", ["BUY"])])
def test_a_sale_and_a_top_up_name_their_advice(tmp_path, monkeypatch, verdict, sides):
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", False)
    store = _store(tmp_path, [_h("AAA", 100, 100.0, "it_sector"),
                              _h("BBB", 9000, 100.0, "fmcg")], cash=500_000.0)
    _prices(monkeypatch, {"AAA": 100.0, "BBB": 100.0})
    txns, _ = _run(store, [], {"AAA": 100.0, "BBB": 100.0}, advice=[_advice(verdict)])
    assert [t.side for t in txns] == sides
    assert [(t.basis, t.advice_id, t.source_run_id) for t in txns] == [
        ("advice", f"id-{verdict}", "")]
    assert [t.advice_id for t in store.load_transactions()] == [f"id-{verdict}"]


def test_both_legs_of_a_switch_name_the_advice_and_the_buy_its_idea(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", False)
    store = _store(tmp_path, [_h("AAA", 100, 100.0, "it_sector"),
                              _h("BBB", 9000, 100.0, "fmcg")], cash=500_000.0)
    _prices(monkeypatch, {"P1": 500.0})
    txns, _ = _run(store, [_idea("P1", 500.0, source_run_id="idea-run")],
                   {"AAA": 100.0, "BBB": 100.0},
                   advice=[_advice("SWITCH", switch_candidate="P1")])
    assert [(t.side, t.symbol, t.basis, t.advice_id, t.source_run_id) for t in txns] == [
        ("SELL", "AAA", "advice", "id-SWITCH", ""),
        ("BUY", "P1", "advice", "id-SWITCH", "idea-run")]


def test_idle_cash_names_the_idea_and_no_advice(tmp_path, monkeypatch):
    store = _store(tmp_path, [_h("AAA", 1000, 100.0, "it_sector")], cash=900_000.0)
    _prices(monkeypatch, {"P1": 500.0, "P2": 250.0})
    txns, _ = _run(store, [_idea("P1", 500.0, 0.9, source_run_id="idea-run"),
                           _idea("P2", 250.0, 0.8, "chemicals")], {"AAA": 100.0})
    assert [(t.symbol, t.basis, t.advice_id, t.source_run_id) for t in txns] == [
        ("P1", "idea", "", "idea-run"), ("P2", "idea", "", "")]


def test_parked_cash_says_parking(tmp_path, monkeypatch):
    from core.portfolio import parking
    book = _store(tmp_path, [], cash=1000.0).load()
    row = parking._row(book, day=D.isoformat(), side="BUY", qty=1.0, price=250.0,
                       cash_before=1250.0, held_after=1.0, realized=0.0,
                       charges=ap.TradeCosts(), ref="park", note="n")
    assert (row.basis, row.advice_id, row.source_run_id) == ("parking", "", "")


def test_a_dividend_says_corporate_action(tmp_path):
    from core.portfolio.corp_actions import book_actions
    holding = _h("AAA", 100, 100.0, "it_sector")
    book = _store(tmp_path, [holding], cash=1000.0).load()
    count, rows = book_actions(book, book.holdings[0], [AppliedCorpAction(
        key="AAA|2026-07-10|Dividend", ex_date="2026-07-10", kind="dividend",
        desc="Dividend - Rs 5 Per Share", dividend_per_share=5.0,
        applied_on=D.isoformat())], D)
    assert count == 1 and [(r.side, r.basis, r.advice_id) for r in rows] == [
        ("DIV", "corporate_action", "")]


# ---------------------------------------------------------------------------
# rows from before
# ---------------------------------------------------------------------------

def _trade(**kw):
    base = dict(txn_id="t", date=D.isoformat(), ts="2026-07-13T11:00:00+00:00", user_id="u",
                symbol="AAA", side="SELL", qty=1.0, price=1.0, value=1.0, cash_before=0.0,
                cash_after=1.0, holding_qty_after=0.0, realized_pnl=0.0, source="autopilot",
                verdict="EXIT")
    return {**base, **kw}


def _before_data4(model):
    """`model` as a row written before DATA-4: without any of its fields."""
    row = json.loads(model.model_dump_json())
    assert any(k in row for k in NEW)
    return {k: v for k, v in row.items() if k not in NEW}


@pytest.mark.parametrize("new_row", [
    _advice("HOLD"), TransactionRecord(**_trade()), _idea("P1", 500.0), _report(run_id="r"),
    DeepDiveResult(symbol="P1", sector="pharma", graph="generic", conviction=0.6, verdict="BUY",
                   thesis="t", entry_low=97.0, entry_high=102.0, invalidation_level=88.0,
                   close=100.0, composite=0.8, dive_date="2026-07-04"),
], ids=lambda m: type(m).__name__)
def test_an_old_row_reads_and_its_links_are_not_known(new_row):
    old = type(new_row).model_validate(_before_data4(new_row))
    empty = {k: getattr(old, k) for k in NEW if hasattr(old, k)}
    assert empty and not any(empty.values())


def test_an_old_trade_finds_its_advice_only_when_one_row_can_be_meant(scores):
    _scored(scores, "run-1")
    old_trade = _before_data4(TransactionRecord(**_trade(advice_ref="2026-07-13|AAA|abc123")))
    row = {**_advice("EXIT").model_dump(), "advice_id": "", "source_run_ids": []}
    read = ScoreStore().get_records
    walk = provenance.walk_back(old_trade, [row], read)
    assert walk["advice"] is row and walk["runs"] == [] and not walk["reaches_analysis"]
    assert provenance.walk_back(old_trade, [row, dict(row)], read)["advice"] is None
    assert provenance.walk_back(old_trade, [], read)["advice"] is None


def test_a_named_run_whose_analysis_is_gone_is_not_reached(scores):
    _scored(scores, "run-1", ticker="AAA")
    advice = {**_advice("EXIT").model_dump(), "source_run_ids": ["gone"]}
    trade = _trade(basis="advice", advice_id="id-EXIT")
    walk = provenance.walk_back(trade, [advice], ScoreStore().get_records)
    assert walk["runs"][0]["analysis"] is None and not walk["reaches_analysis"]
    assert walk["runs"][0]["searches"] is None             # no call log given: not read, not 0
    advice["source_run_ids"] = ["gone", "run-1"]
    assert provenance.walk_back(trade, [advice], ScoreStore().get_records)["reaches_analysis"]
    # The idea's analysis does not stand in for the advice's.
    switch = _trade(side="BUY", symbol="P1", verdict="SWITCH", basis="advice",
                    advice_id="missing", source_run_id="run-1")
    lookup = lambda s: ScoreStore().get_records("AAA")  # noqa: E731
    assert not provenance.walk_back(switch, [advice], lookup)["reaches_analysis"]
    idle = _trade(side="BUY", symbol="AAA", verdict="DEPLOY", basis="idea",
                  source_run_id="run-1")
    assert provenance.walk_back(idle, [], lookup)["reaches_analysis"]


# ---------------------------------------------------------------------------
# the call logs
# ---------------------------------------------------------------------------

def _one_of_each():
    log_store.log_llm_call("c", "m", 1, 1, 1.0, True)
    log_store.log_request_attempt(kind="search", provider="serper", outcome="ok")


def _stamps(db):
    return [[(r["run_id"], r["ticker"]) for r in _rows(db, t)]
            for t in ("llm_calls", "request_attempts")]


def test_a_call_takes_the_run_in_flight_else_what_it_is_about(db):
    _one_of_each()
    with log_store.calls_about("TCS"):
        _one_of_each()
        with log_store.run_context("run-1", "MARUTI"):
            _one_of_each()
        with log_store.calls_about("INFY", "run-2"):
            _one_of_each()
        _one_of_each()
    _one_of_each()
    expected = [(None, None), (None, "TCS"), ("run-1", "MARUTI"), ("run-2", "INFY"),
                (None, "TCS"), (None, None)]
    assert _stamps(db) == [expected, expected]


def test_what_a_call_is_about_ends_with_a_raise_and_never_marks_the_error_log(db):
    with pytest.raises(RuntimeError):
        with log_store.calls_about("TCS", "run-1"):
            assert (log_store.current_run_id.get(), log_store.current_ticker.get()) == (None, None)
            raise RuntimeError("planted")
    _one_of_each()
    assert _stamps(db) == [[(None, None)], [(None, None)]]


def test_a_request_names_only_a_stock_nse_lists_by_its_latest_list(db, monkeypatch, caplog):
    """DATA-3: that table goes to the bucket for good, and a run that could not name its stock has the user's words
    there. The list is read again when it changes, not for each request."""
    from services.data.fetchers import bhavcopy
    read, load = [], bhavcopy.load_listing
    monkeypatch.setattr(bhavcopy, "load_listing", lambda: read.append(1) or load())

    def named(ticker, run=True):
        with log_store.run_context("run-1", ticker) if run else log_store.calls_about(ticker):
            _one_of_each()
        assert _rows(db, "llm_calls")[-1]["ticker"] == ticker           # that table stays on the volume
        return _rows(db, "request_attempts")[-1]["ticker"]
    assert [named(t) for t in ("TCS", "RAMESH", "MARUTI")] == ["TCS", None, "MARUTI"]
    assert (named("TCS", run=False), named("RAMESH", run=False)) == ("TCS", None)
    with log_store.calls_about("TCS"):                                  # another stock never stands in
        assert named("RAMESH") is None
    assert len(read) == 1
    path = _list_on_nse("MARUTI", "NEWCO")
    assert [named(t) for t in ("NEWCO", "TCS")] == ["NEWCO", None] and len(read) == 2
    path.write_text("{ torn")
    with caplog.at_level("WARNING"):
        assert [named("MARUTI") for _ in range(3)] == [None] * 3 and len(read) == 3
    assert caplog.text.count("listing cache unreadable") == 1
    path.unlink()
    assert named("MARUTI") is None and len(read) == 3


_OLD = """
CREATE TABLE llm_calls (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL,
  caller TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
  latency_ms REAL, success INTEGER NOT NULL DEFAULT 1, user_id TEXT);
CREATE TABLE request_attempts (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL,
  kind TEXT NOT NULL, provider TEXT NOT NULL, model TEXT, served_by TEXT, run_id TEXT,
  attempt INTEGER NOT NULL DEFAULT 1, retry_cause TEXT, outcome TEXT NOT NULL,
  status_code INTEGER, latency_ms REAL, streamed INTEGER NOT NULL DEFAULT 0,
  input_tokens INTEGER, output_tokens INTEGER, cost_usd REAL, credits REAL);
INSERT INTO llm_calls (ts, caller, model) VALUES ('2026-01-01T00:00:00+00:00', 'old', 'm');
INSERT INTO request_attempts (ts, kind, provider, outcome)
  VALUES ('2026-01-01T00:00:00+00:00', 'search', 'old', 'ok');
"""


@pytest.mark.parametrize("migrates", [True, False])
def test_a_database_from_before_keeps_its_rows_and_takes_new_ones(db, monkeypatch, migrates):
    """`migrates` False: another worker held the lock at boot, so the columns
    were not added. The row is still written, without them."""
    with closing(sqlite3.connect(str(db))) as conn, conn:
        conn.executescript(_OLD)
    if not migrates:
        monkeypatch.setattr(log_store, "_migrate", lambda conn: "planted")
    with log_store.run_context("run-1", "MARUTI"):
        _one_of_each()
    for table, who in (("llm_calls", "caller"), ("request_attempts", "provider")):
        old, new = _rows(db, table)
        assert old[who] == "old" and new[who] != "old"
        assert (old.get("run_id"), old.get("ticker")) == (None, None)
        assert new.get("ticker") == ("MARUTI" if migrates else None)
    assert _rows(db, "request_attempts")[1]["run_id"] == "run-1"      # an old column


def test_the_call_that_resolves_a_stock_keeps_what_was_typed_out_of_the_log(db, monkeypatch):
    from services.data.stores import run_logger
    monkeypatch.setattr(run_logger, "_append", lambda *a, **k: None)
    for phase, about in (("ticker_resolution", "is maruti a buy"), ("agent", "MARUTI")):
        run_logger.log_llm_call(run_id="run-1", ticker=about, phase=phase, agent_name=None,
                                model="m", prompt_tokens=1, completion_tokens=1,
                                duration_ms=1.0, cost_usd=0.0)
    assert _stamps(db)[0] == [("run-1", None), ("run-1", "MARUTI")]


def test_a_workflows_calls_are_about_its_ticker(db):
    @log_store.about_its_ticker
    def review(ticker, day, *, sector="x"):
        _one_of_each()
        return ticker, day, sector
    assert review("MARUTI", 1, sector="y") == ("MARUTI", 1, "y")
    assert review(ticker="TCS", day=2) == ("TCS", 2, "x")
    assert _stamps(db)[0] == [(None, "MARUTI"), (None, "TCS")]
    from core.intelligence.rl.workflows import daily_review, generate_forecast
    for fn in (daily_review.run_daily_review, generate_forecast.generate_forecast,
               generate_forecast.regenerate_envelope):
        chain, names = fn, []
        while chain is not None:
            names.append(chain.__code__.co_qualname)
            chain = getattr(chain, "__wrapped__", None)
        assert any("about_its_ticker" in n for n in names), fn.__name__


@pytest.mark.parametrize("module, function, cause", [
    ("services.data.fetchers.search_shadow", "record_shadow", "measure:search_shadow"),
    ("services.data.financials.shadow", "record", "measure:financials_shadow")])
def test_a_shadow_threads_requests_are_its_runs_and_a_measurement(
        db, monkeypatch, module, function, cause):
    import importlib
    shadow = importlib.import_module(module)
    monkeypatch.setattr(shadow, function, lambda **kw: _one_of_each())
    shadow._job({"ticker": "MARUTI", "run_id": "run-1"})
    row, = _rows(db, "request_attempts")
    assert (row["run_id"], row["ticker"], row["retry_cause"]) == ("run-1", "MARUTI", cause)


def test_the_shadows_page_threads_keep_its_stamps(db, monkeypatch, tmp_path):
    from services.data.fetchers import search_shadow as ss
    from tests.unit.test_search_shadow_pr043 import COMPANY_SEARCH, KEY, NOW, _fake_search
    for name, value in {"OPENROUTER_API_KEY": KEY, "SEARCH_SHADOW_ENABLED": True,
                        "SEARCH_SHADOW_ENGINES": [{"engine": "exa"}],
                        "SEARCH_SHADOW_WEEKLY_BUDGET": 200,
                        "SEARCH_SHADOW_MAX_RESULTS": 10}.items():
        monkeypatch.setattr(ss.settings, name, value)
    pages = [{"url": f"https://www.example.com/{i}", "title": "t", "excerpt": "e"}
             for i in range(5)]

    def page_date(url):
        log_store.log_request_attempt(kind="page", provider="example", outcome="ok")
        return {"date": None}
    with log_store.calls_about("COFORGE", "run-1"), log_store.because("measure:search_shadow"):
        ss.record_shadow(run_id="run-1", ticker="COFORGE", sector="it_sector",
                         company_search=COMPANY_SEARCH, section_status="ok", now=NOW,
                         search=_fake_search({"exa": pages}), page_date=page_date,
                         log_path=tmp_path / "rows.jsonl", budget_path=tmp_path / "budget.json")
    seen = {(r["run_id"], r["ticker"], r["retry_cause"]) for r in _rows(db, "request_attempts")}
    assert len(_rows(db, "request_attempts")) >= 5
    assert seen == {("run-1", "COFORGE", "measure:search_shadow")}


def _logs_and_says(answer):
    """A model that logs its own call, as every real one does, and answers."""
    def call(system, user):
        _one_of_each()
        return answer
    return call


def test_the_measurements_of_a_dive_log_the_dives_run_and_stock(db, tmp_path):
    """The bare judge and the challenge ask about a dive after its run closed."""
    from core.discovery import bare_judge, challenge
    dive = _dive(run="run-1")
    bare_judge.judge([dive], {"P1": SimpleNamespace(sections={"fundamentals": "PE 20"})},
                     on=date(2026, 7, 4), base_dir=str(tmp_path),
                     call=_logs_and_says((json.dumps(
                         {"decision": "SKIP", "conviction": 0.4, "reason": "meh"}), "m")))
    out = challenge._ask(dive, {"evidence": "PE 20"},
                         _logs_and_says((json.dumps({"objections": []}), "m", {})))
    assert out["error"] == ""
    assert _stamps(db) == [[("run-1", "P1")] * 2] * 2
    assert _rows(db, "request_attempts")[0]["retry_cause"] == "measure:bare_judge"


def test_the_words_about_a_holding_log_its_stock(db, tmp_path):
    """The case written at a buy, and the sentence written about a trade."""
    from core.portfolio import explain
    from tests.unit import test_investment_case_pr005 as pr005
    _, case, why = pr005._write(tmp_path, model=_logs_and_says(pr005._answer()))
    assert (case.author, why) == ("model", "")
    explain.draft_company(SimpleNamespace(symbol="AAA"),
                          explain.CompanyFacts(why_lines=["Loans grow."], risk_lines=[]),
                          needs_risk=False, call=_logs_and_says('{"reason": "Loans grow."}'))
    assert _stamps(db)[0] == [(None, pr005.SYM), (None, "AAA")]


# ---------------------------------------------------------------------------
# the stamp
# ---------------------------------------------------------------------------

def test_the_stamp_says_code_model_prompt_and_switches(monkeypatch):
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", COMMIT)
    monkeypatch.setattr(settings, "LLM_MODEL_REASONING", "model-x")
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "enforce")
    now = versions.current("automobile")
    assert (now["code"], now["model"], len(now["prompt"])) == (COMMIT, "model-x", 8)
    assert set(now["config"]) == {"decision_gate.mode", "advisor.exit_rule",
                                  "rl.hard_bind_verdict_enabled", "rl.learning_mode"}
    assert now["config"]["decision_gate.mode"] == "enforce"
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "record")
    assert versions.current("automobile")["config"]["decision_gate.mode"] == "record"
    monkeypatch.delenv("RAILWAY_GIT_COMMIT_SHA")
    assert versions.current("automobile")["code"] == ""


def test_the_prompt_part_follows_the_sectors_own_text(monkeypatch):
    from backend.shared.pipeline.unified_analyst import SECTOR_SPECS
    import importlib
    versions._prompt_version.cache_clear()
    cars, generic = (versions.current(s)["prompt"] for s in ("automobile", "no-such-sector"))
    assert cars != generic == versions.current("generic")["prompt"]
    module = importlib.import_module(SECTOR_SPECS["automobile"].prompts_module)
    name = next(n for n, v in vars(module).items() if n.isupper() and isinstance(v, str))
    monkeypatch.setattr(module, name, getattr(module, name) + " one more word")
    versions._prompt_version.cache_clear()
    assert versions.current("automobile")["prompt"] != cars
    assert versions.current("generic")["prompt"] == generic
    versions._prompt_version.cache_clear()


def test_a_part_that_cannot_be_read_is_empty_and_the_rest_stands(monkeypatch):
    def broken():
        raise RuntimeError("planted")
    monkeypatch.setattr(versions, "_code", broken)
    now = versions.current("automobile")
    assert now["code"] == "" and now["model"] and now["prompt"]
    report = SimpleNamespace()
    versions.stamp(report, "automobile")
    assert report.versions["code"] == "" and report.made_at.endswith("+00:00")
    versions.stamp(object(), "automobile")                  # takes no field: no raise


def test_an_analysis_the_gate_stops_is_stamped_too(monkeypatch):
    monkeypatch.setattr(bo, "get_llm_client", lambda *a, **k: MagicMock())
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "enforce")
    orch, report = _Cars(), _report()
    orch._last_gate_inputs = None
    orch._apply_decision_gate(report, "MARUTI", "run-1")
    assert report.decision_gate.status == dg.ABSTAIN
    assert report.versions["prompt"] and report.made_at


def test_a_forecast_keeps_its_analysiss_stamp():
    from core.intelligence.rl.workflows.generate_forecast import _report_versions
    stamp = {"code": COMMIT}
    assert _report_versions(_report(versions=stamp)) == stamp
    assert _report_versions(MagicMock()) == {} == _report_versions(_report())
    assert PredictionEnvelope.model_fields["versions"].default_factory() == {}


def test_a_new_forecast_and_a_reforecast_store_their_analysiss_stamp(tmp_path, monkeypatch):
    from core.intelligence.rl.workflows import generate_forecast as gf
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    from tests.unit import test_issue_time_fix031 as fix031
    from tests.unit.intelligence.rl import test_decision_gate_learning_sa003 as sa003
    sa003._patch_forecast(gf, monkeypatch, tmp_path / "new",
                          _report(run_id="run-1", versions={"code": "first"}))
    gf.generate_forecast("MARUTI", sector="automobile")
    store = PredictionStore("MARUTI", sector="automobile", base_dir=str(tmp_path / "new"))
    assert store.load_envelope(store.current_cycle_id()).versions == {"code": "first"}

    monkeypatch.setattr(gf, "_run_orchestrator_analysis", lambda *a: _report(
        run_id="run-2", versions={"code": "second"}))
    store, _, out = fix031._regenerate(tmp_path / "again", monkeypatch, datetime(
        2026, 6, 9, 16, 45, tzinfo=fix031.IST), fix031.MON)
    assert out.versions == {"code": "second"}
    assert store.load_envelope(fix031.CYCLE).versions == {"code": "second"}


# ---------------------------------------------------------------------------
# dives and ideas
# ---------------------------------------------------------------------------

def _dive(symbol="P1", run="run-1", **kw):
    from backend.shared.schemas.discovery import SectorReading
    return DeepDiveResult(**{**dict(
        symbol=symbol, sector="pharma", graph="generic", conviction=0.7, verdict="BUY",
        model_verdict="BUY", thesis="t", entry_low=97.0, entry_high=102.0,
        invalidation_level=88.0, close=100.0, composite=0.8, dive_date="2026-07-04",
        data_gate="actionable", source_run_id=run, versions={"code": COMMIT},
        sector_reading=SectorReading(answer="pharma", named_on="2026-07-04")), **kw})


def test_a_dive_keeps_its_analysiss_run_and_stamp(monkeypatch, tmp_path):
    import pandas as pd
    from core.discovery import deep_dive as dd
    from core.discovery.dive_record import _dive_row
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path / "disc"))
    monkeypatch.setattr(dd, "load_managed_tickers", lambda: [])
    monkeypatch.setattr(dd, "EodStore", lambda: SimpleNamespace(
        load_window=lambda end, sessions: pd.DataFrame()))
    monkeypatch.setattr(dd, "market_classification", lambda s: {"sector": "", "industry": ""})
    monkeypatch.setattr(dd, "instrument_kind", lambda s, listing: dd.COMPANY)
    report = _report("P1", "run-1", versions={"code": COMMIT})
    monkeypatch.setattr(dd, "get_orchestrator", lambda sector: SimpleNamespace(
        analyse=lambda *a, **k: report, _last_bundle=None))
    dive, = dd.run_deep_dives([DiscoveryCandidate(symbol="P1", close=100.0, composite=0.5)],
                              on=date(2026, 7, 4), max_n=1, listing={"P1": {}})
    assert (dive.source_run_id, dive.versions) == ("run-1", {"code": COMMIT})
    row = _dive_row(dive, kind="new", screen_date="2026-07-04", at="x")
    assert (row["source_run_id"], row["versions"]) == ("run-1", {"code": COMMIT})


def test_an_idea_keeps_its_latest_dives_run_also_when_that_has_none(monkeypatch, tmp_path):
    from core.discovery.shelf import ShelfStore
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path))
    shelf = ShelfStore()
    shelf.apply_deep_dives([_dive()], date(2026, 7, 4))
    assert [i.source_run_id for i in shelf.load().ideas] == ["run-1"]
    for run in ("run-2", ""):
        shelf.apply_redives([_dive(run=run, dive_date="2026-07-11")], date(2026, 7, 11))
        assert [i.source_run_id for i in shelf.load().ideas] == [run]


def test_a_watchlist_idea_keeps_the_run_of_the_analysis_it_is_from(fresh_rules):  # noqa: F811
    from tests.unit import test_idea_supply_pr004 as pr004
    idea, = pr004._run_candidates(pr004.record())[0]
    assert (idea.source, idea.source_run_id) == ("watchlist", "r1")


# ---------------------------------------------------------------------------
# what a member is shown
# ---------------------------------------------------------------------------

def test_a_member_never_sees_what_was_running(tmp_path, monkeypatch, scores):
    import services.api.routes.history as history
    import services.api.routes.portfolio_api as papi
    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "pf"))
    app = FastAPI()
    app.include_router(papi.router)
    app.include_router(history.router)
    client = TestClient(app)
    from core.portfolio.store import PortfolioStore
    PortfolioStore(user_id=settings.PORTFOLIO_DEFAULT_USER_ID).append_advice(
        _advice("HOLD", versions={"code": COMMIT}))
    advice, = client.get("/portfolio/advice").json()["records"]
    assert advice["advice_id"] == "id-HOLD" and "versions" not in advice

    _scored(scores, "run-1", versions={"code": COMMIT})
    latest = client.get("/history/MARUTI/latest").json()
    stored = json.loads(latest["report_json"])
    assert stored["decision_gate"]["run_id"] == "run-1" and "versions" not in stored
    assert COMMIT not in client.get("/history/MARUTI").text
    with closing(sqlite3.connect(scores)) as conn, conn:              # an unreadable report
        conn.execute("UPDATE score_history SET report_json = 'broken'")
    assert client.get("/history/MARUTI/latest").json()["report_json"] == "broken"


def test_neither_analysis_route_sends_what_was_running(monkeypatch):
    import backend.sectors as sectors
    from services.api.routes import analyse as analyse_route
    from services.api.routes import stream
    report = _report(run_id="run-1", versions={"code": COMMIT})

    class Orchestrator:
        async def analyse_async(self, ticker, progress_callback=None):
            return report
    monkeypatch.setattr(sectors, "get_orchestrator", lambda sector: Orchestrator)
    monkeypatch.setattr(stream, "get_orchestrator", lambda sector: Orchestrator)
    monkeypatch.setattr(analyse_route, "check_analyse_quota", lambda user: "")
    body = asyncio.run(analyse_route.analyse(
        analyse_route.AnalyseRequest(ticker="MARUTI"), user={"user_id": "u"}))
    assert body["decision_gate"]["run_id"] == "run-1" and "versions" not in body
    sent = []
    monkeypatch.setattr(stream, "_publish", lambda run, text: sent.append(json.loads(text)))
    asyncio.run(stream._run_pipeline(SimpleNamespace(ticker="MARUTI", task=None)))
    done = next(m for m in sent if m["event"] == "complete")
    assert done["report"]["decision_gate"]["run_id"] == "run-1"
    assert "versions" not in done["report"]


# ---------------------------------------------------------------------------
# the production watch
# ---------------------------------------------------------------------------

def test_the_watch_counts_advice_trades_that_lead_to_no_analysis(tmp_path, monkeypatch, scores):
    from core.ops.watchdog import watches
    from core.portfolio.store import PortfolioStore
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "pf"))
    since = datetime(2026, 7, 13, 0, 0, tzinfo=timezone.utc)
    watch = SimpleNamespace(since=since)
    store = PortfolioStore(user_id="u", base_dir=str(tmp_path / "pf"))
    store.save(store.load())
    _scored(scores, "run-1", ticker="AAA")

    def tally():
        out = watches.trade_leads_to_analysis(watch)
        return out.occasions, out.violations, out.symbols
    assert tally() == (0, 0, ())
    store.append_advice(_advice("EXIT", source_run_ids=["run-1"]))
    good = _trade(txn_id="1", basis="advice", advice_id="id-EXIT")
    others = [_trade(txn_id="2", ts="2026-07-12T11:00:00+00:00"),                # before
              _trade(txn_id="3", verdict="PARK", side="BUY", basis="parking"),
              _trade(txn_id="4", verdict="DEPLOY", side="BUY", basis="idea"),
              _trade(txn_id="5", source="manual")]
    for row in [good, *others]:
        store.append_transaction(TransactionRecord(**row))
    assert tally() == (1, 0, ())
    # A trade that lost its basis and its advice id is judged all the same.
    store.append_transaction(TransactionRecord(**_trade(txn_id="6", symbol="BBB")))
    assert tally() == (2, 1, ("BBB",))
    # However many analyses followed, the trade's own is still found: the store
    # moves all but a stock's newest 90 to the archive table.
    for n in range(95):
        _scored(scores, f"later-{n}", f"2026-07-14T05:{n // 60:02d}:{n % 60:02d}", ticker="AAA")
    assert "run-1" not in [candidates.source_run_id(r)
                           for r in ScoreStore().get_records("AAA", limit=500)]
    assert tally() == (2, 1, ("BBB",))


def test_the_watch_reads_a_guest_books_own_analyses(tmp_path, monkeypatch, scores):
    from core.ops.watchdog import watches
    from core.portfolio import books
    from core.portfolio.store import PortfolioStore
    from services.data.stores import guest_lane
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "pf"))
    monkeypatch.setattr(settings, "GUEST_DATA_DIR", str(tmp_path / "guest"))
    _scored(scores, "main-run", ticker="CCC")
    with guest_lane.guest_lane():
        own = guest_lane.scores_path()
    assert own != scores
    _scored(own, "guest-run", ticker="AAA")
    watch = SimpleNamespace(since=datetime(2026, 7, 13, 0, 0, tzinfo=timezone.utc))
    wrong = {}
    for user, guest in (("g1", True), ("u", False)):
        store = PortfolioStore(user_id=user, base_dir=str(tmp_path / "pf"))
        store.save(store.load())
        if guest:
            books.marker_path(user).write_text("{}", encoding="utf-8")
        store.append_advice(_advice("EXIT", source_run_ids=["guest-run"]))
        store.append_transaction(TransactionRecord(**_trade(basis="advice", advice_id="id-EXIT")))
        wrong[user] = watches.trade_leads_to_analysis(watch).violations
    # The guest's trade leads to the guest's analysis; the main lane's never does.
    assert wrong == {"g1": 0, "u": 1}
