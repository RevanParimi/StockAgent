"""SA-036 step D — the daily review's record, whoever ran it, and what the
portfolio pipeline left undone.

Independent invariants (expected values are written out by hand from the
card and the scenario, never read back from the code under test):

- A portfolio pipeline that says `completed` but left holdings unadvised (no
  close for the session, or the advisor raised), or a user's autopilot or
  value point undone, reads `partial`, and the 16:30 review's record names
  it. The card's example: 5 holdings, every advisor call raises, and the
  pipeline still returns completed with 0 advice.
- A manual rerun (POST /scheduler/daily-review, /backfill, the startup
  self-heal) is recorded as an rl_daily_review run with no scheduled time
  and merges into the day's record: a ticker it completed stands when the
  next scheduled run of that session fails it, so no partial alert fires
  for nothing. A rerun of an older session writes its history row only.
- A run that crashed keeps the earlier run's detail (the step A review's
  L1), so the next run of the session still merges with it.
- A symbol listed twice, once disabled, is reviewed and so not excluded
  (SA-004 review I1).
- At the harvest budget, a review not yet started reads `not started` and is
  cancelled; one still running reads `timeout` (SA-004 review I2).
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
import threading
import time
from datetime import date, datetime
from pathlib import Path

import pytest

import core.intelligence.rl.workflows.review_outcomes as ro
import services.data.stores.job_outcomes as jo
import services.data.stores.log_store as log_store
import services.scheduler.python.review_runs as rr
import services.scheduler.python.scheduler as sch

MON = datetime(2026, 10, 5, 16, 30)       # Mon 5 Oct; Fri 2 Oct a holiday
THU = date(2026, 10, 1)                   # the session Fri's and Mon's runs review
WED = date(2026, 9, 30)
REVIEW = "2026-10-01"


@pytest.fixture
def db(tmp_path, monkeypatch):
    """telemetry.db in the test's own folder, opened afresh."""
    path = tmp_path / "telemetry.db"
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    yield path
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


def _rows(path: Path) -> list[dict]:
    with sqlite3.connect(str(path)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM job_runs ORDER BY id")]


def _entry() -> dict:
    return jo.load_job_outcomes()["rl_daily_review"]


def _review_result(t: str, d: date, status: str = "completed") -> dict:
    return {"status": status, "ticker": t, "date": d.isoformat(), "data_gate": []}


# --------------------------------------------------------------------------
# The world of the 16:30 review and its manual reruns
# --------------------------------------------------------------------------

@pytest.fixture
def world(monkeypatch, db):
    import core.delivery.alerts as al
    import core.delivery.ops_alerts as oa
    import core.intelligence.rl.nse_calendar as cal
    import core.intelligence.rl.workflows.daily_review as dr
    import core.portfolio.pipeline as pl
    import services.api.routes.scheduler_api as sapi
    state = {"pipeline": [], "partial_alerts": [], "reviewed": [],
             "verdicts": {"A": "completed", "B": "completed", "C": "completed"},
             "pipeline_result": {"status": "completed"}, "disabled": []}
    monkeypatch.setattr(cal, "now_ist", lambda: MON)
    monkeypatch.setattr(cal, "trading_days_ago", lambda d, n: THU)
    monkeypatch.setattr(al, "emit_owner_alerts", lambda events, **kw: {"emitted": len(events)})
    monkeypatch.setattr(oa, "alert_job_partial_output",
                        lambda job, produced, expected, **kw:
                        state["partial_alerts"].append((produced, expected)))

    def pipeline(d):
        state["pipeline"].append(d)
        result = state["pipeline_result"]
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setattr(pl, "run_post_review_pipeline", pipeline)
    monkeypatch.setattr(sapi, "run_post_review_pipeline", pipeline)

    def run_review(t, d, sector=None):
        state["reviewed"].append((t, d.isoformat()))
        if state["verdicts"][t] == "raise":
            raise RuntimeError("down")
        return _review_result(t, d, state["verdicts"][t])
    monkeypatch.setattr(dr, "run_daily_review", run_review)
    monkeypatch.setattr(sch, "get_active_tickers_with_sector",
                        lambda: [{"sym": s, "sector": "automobile"} for s in ("A", "B", "C")])
    monkeypatch.setattr(sch, "get_disabled_tickers", lambda: state["disabled"])
    return state


def _scheduled() -> None:
    """One run of the registered 16:30 job, through its wrapper."""
    sch.AutomobileScheduler()._scheduler.get_job("rl_daily_review").func()


def _manual(tickers: list[str], dates: list[date],
            trigger: str = "POST /scheduler/daily-review") -> None:
    import services.api.routes.scheduler_api as sapi
    asyncio.run(sapi._review_task([{"sym": t, "sector": "automobile"} for t in tickers],
                                  dates, False, trigger=trigger))


# --------------------------------------------------------------------------
# Manual reruns merge into the day's record
# --------------------------------------------------------------------------

def test_a_manual_rerun_is_recorded_and_merges_into_the_days_record(world, db):
    """Fri 16:30 reviews Thu: B fails, 2 of 3. The owner reruns B by hand and
    it completes. Mon 16:30 reviews Thu again (Fri a holiday) and B fails
    again: B's feedback from the rerun stands, the day is whole, and the
    partial alert stays silent. Before step D the rerun left no record, Mon's
    run merged with Friday's alone and paged 2 of 3 for nothing."""
    world["verdicts"]["B"] = "raise"
    _scheduled()
    assert world["partial_alerts"] == [(2, 3)]

    world["verdicts"]["B"] = "completed"
    _manual(["B"], [THU])
    rows = _rows(db)
    assert len(rows) == 2
    rerun = rows[1]
    assert (rerun["job_id"], rerun["scheduled_for"], rerun["status"]) == (
        "rl_daily_review", None, "ok")
    assert (json.loads(rerun["expected"]), json.loads(rerun["produced"])) == (
        {"reviews": 3}, {"reviews": 3})
    assert rerun["note"] == "manual: POST /scheduler/daily-review"
    day = _entry()["detail"]
    assert (day["review_date"], day["runs"], day["required"], day["produced"]) == (
        REVIEW, 2, 3, 3)
    assert day["by_ticker"]["A"] == {"outcome": "completed", "reason": "",
                                     "attempts": 1, "this_run": None}
    assert day["by_ticker"]["B"]["attempts"] == 2
    assert day["by_ticker"]["B"]["this_run"] == "completed"
    assert day["trigger"] == "POST /scheduler/daily-review"
    assert day["this_run"]["attempted"] == 1
    assert world["pipeline"] == [THU, THU]

    world["verdicts"]["B"] = "raise"
    _scheduled()
    assert world["partial_alerts"][-1] == (3, 3)           # silent: the day is whole
    entry = _entry()
    assert (entry["status"], entry["produced"]) == ("ok", {"reviews": 3})
    assert entry["detail"]["by_ticker"]["B"]["outcome"] == "completed"
    assert entry["detail"]["by_ticker"]["B"]["from_earlier_run"] is True
    assert entry["detail"]["runs"] == 3
    assert entry["detail"]["trigger"] == "scheduled"


def test_a_rerun_that_fails_again_keeps_the_day_partial(world, db):
    world["verdicts"]["B"] = "raise"
    _scheduled()
    _manual(["B"], [THU])
    rerun = _rows(db)[1]
    assert rerun["status"] == "partial"
    assert rerun["note"] == ("manual: POST /scheduler/daily-review; "
                             "missing: failed exception: RuntimeError: B")
    day = _entry()["detail"]
    assert (day["required"], day["produced"], day["missing"]) == (
        3, 2, {"B": "failed: exception: RuntimeError"})


def test_a_rerun_of_an_older_session_writes_history_only(world, db):
    """The view keeps Thursday's record, so the next run of Thursday still
    merges with it."""
    world["verdicts"]["B"] = "raise"
    _scheduled()
    before = _entry()
    _manual(["A"], [WED])
    rows = _rows(db)
    assert [r["note"] for r in rows] == [
        "missing: failed exception: RuntimeError: B",
        "manual: POST /scheduler/daily-review"]
    assert (json.loads(rows[1]["expected"]), rows[1]["status"]) == ({"reviews": 1}, "ok")
    assert _entry() == before


def test_a_backfill_records_each_date_and_only_the_last_ran_the_pipeline(world, db):
    world["pipeline_result"] = RuntimeError("pipeline down")
    _manual(["A", "B"], [WED, THU], trigger="POST /scheduler/backfill")
    rows = _rows(db)
    assert [(r["status"], r["scheduled_for"]) for r in rows] == [("ok", None), ("partial", None)]
    assert rows[0]["note"] == "manual: POST /scheduler/backfill"
    assert rows[1]["note"] == "manual: POST /scheduler/backfill; pipeline failed: pipeline down"
    assert world["pipeline"] == [THU]
    day = _entry()["detail"]
    assert (day["review_date"], day["pipeline_status"]) == (REVIEW, "failed")


def test_pairs_a_manual_run_skipped_are_not_counted(world, db, monkeypatch):
    import services.api.routes.scheduler_api as sapi
    monkeypatch.setattr(sapi, "due_for_review", lambda entry, d: entry["sym"] != "C")
    _manual(["A", "B", "C"], [THU])
    day = _entry()["detail"]
    assert sorted(day["by_ticker"]) == ["A", "B"]
    assert (day["required"], day["produced"]) == (2, 2)
    assert ("C", REVIEW) not in world["reviewed"]


def test_an_earlier_record_a_rerun_cannot_merge_is_counted_alone(world, db, caplog):
    """Probe R1's shape (SA-004 review F1) met by a manual rerun."""
    jo._OUTCOMES_PATH.parent.mkdir(parents=True, exist_ok=True)
    jo._OUTCOMES_PATH.write_text(json.dumps({"rl_daily_review": {"status": "partial", "detail": {
        "review_date": REVIEW, "runs": 1,
        "by_ticker": {"A": {"outcome": "completed", "attempts": [1]},
                      "B": {"outcome": "failed", "attempts": 1}}}}}))
    with caplog.at_level("WARNING", logger=rr.__name__):
        _manual(["B"], [THU])
    day = _entry()["detail"]
    assert (day["required"], day["runs"], list(day["by_ticker"])) == (1, 1, ["B"])
    assert any("counting this run alone" in r.getMessage() for r in caplog.records)


def test_recording_a_rerun_never_breaks_it(world, db, monkeypatch):
    def down(*a, **k):
        raise RuntimeError("recorder down")
    monkeypatch.setattr(rr, "record_job_run", down)
    _manual(["A"], [THU])                                  # must not raise
    assert world["pipeline"] == [THU]
    monkeypatch.setattr(rr, "record_manual_reviews", down)
    _manual(["A"], [THU])                                  # must not raise
    assert world["pipeline"] == [THU, THU]


def test_the_backfill_route_names_itself(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import services.api.routes.scheduler_api as sapi
    ran = []

    async def task(tickers, dates, skip_existing=False, trigger=""):
        ran.append((dates, trigger))
    monkeypatch.setattr(sapi, "_review_task", task)
    monkeypatch.setattr(sapi, "_trading_days_for_backfill", lambda month: [WED, THU])
    app = FastAPI()
    app.include_router(sapi.router)
    assert TestClient(app).post("/scheduler/backfill").status_code == 202
    assert ran == [([WED, THU], "POST /scheduler/backfill")]


# --------------------------------------------------------------------------
# The startup self-heal
# --------------------------------------------------------------------------

def _self_heal(monkeypatch, reviewed_already: dict[str, set[str]]) -> None:
    """Deploy on Mon 5 Oct: the month's sessions are Thu 1 Oct (Fri 2 Oct a
    holiday). Each ticker's feedback log holds `reviewed_already[ticker]`."""
    import core.intelligence.rl.nse_calendar as cal
    import core.intelligence.rl.stores.prediction_store as ps
    import services.api.log_buffer as lb
    import services.api.server as server

    class Today(date):
        @classmethod
        def today(cls):
            return date(2026, 10, 5)

    class Store:
        def __init__(self, ticker, sector=None):
            self.ticker = ticker

        def current_cycle_id(self):
            return f"{self.ticker}_2026-10"

        def load_envelope(self, cycle_id):
            return object()

        def load_feedback_log(self, cycle_id):
            entries = [type("E", (), {"date": d}) for d in reviewed_already.get(self.ticker, ())]
            return type("Log", (), {"entries": entries})

    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(server, "date", Today)
    monkeypatch.setattr(ps, "PredictionStore", Store)
    monkeypatch.setattr(cal, "is_trading_day", lambda d: d.weekday() < 5 and d != date(2026, 10, 2))
    monkeypatch.setattr(lb, "get_active_tickers_with_sector",
                        lambda: [{"sym": s, "sector": "automobile"} for s in ("A", "B", "C")])
    server._self_heal_rl()


def test_the_self_heal_records_its_reviews_without_a_pipeline(world, db, monkeypatch):
    world["verdicts"]["C"] = "raise"
    _self_heal(monkeypatch, {})
    rows = _rows(db)
    assert len(rows) == 1
    assert (rows[0]["job_id"], rows[0]["scheduled_for"], rows[0]["status"]) == (
        "rl_daily_review", None, "partial")
    assert rows[0]["note"] == "manual: startup self-heal; missing: failed exception: RuntimeError: C"
    assert world["pipeline"] == []
    assert _entry()["detail"]["pipeline_status"] == "not_run"


def test_a_self_heal_between_two_runs_of_a_session_counts(world, db, monkeypatch):
    """The step A review's trigger, 'an unrecorded self-heal between': Fri's
    run fails B; a deploy's self-heal reviews B (its feedback was missing);
    Mon's run fails B again. B's feedback from the self-heal stands."""
    world["verdicts"]["B"] = "raise"
    _scheduled()
    world["verdicts"]["B"] = "completed"
    _self_heal(monkeypatch, {"A": {REVIEW}, "C": {REVIEW}})
    assert [r for r in world["reviewed"] if r[0] == "A"] == [("A", REVIEW)]   # only Friday's
    healed = _entry()
    assert (healed["status"], healed["detail"]["runs"], healed["detail"]["produced"]) == (
        "ok", 2, 3)
    world["verdicts"]["B"] = "raise"
    _scheduled()
    assert world["partial_alerts"] == [(2, 3), (3, 3)]
    assert _entry()["status"] == "ok"


# --------------------------------------------------------------------------
# The step A review's L1: a crashed run keeps the earlier detail
# --------------------------------------------------------------------------

def test_a_crashed_review_keeps_the_sessions_record(world, db, monkeypatch):
    """Fri's run reviews Thu whole. A second run of Thu crashes after its
    pipeline; a third fails B. B's feedback from Friday stands. Before step D
    the crash wrote an empty detail and the third run paged 2 of 3."""
    _scheduled()
    first = _entry()

    def crash(*a, **k):
        raise KeyError("after the pipeline")
    with monkeypatch.context() as m:
        m.setattr(ro, "with_pipeline", crash)       # the outcome is built after the pipeline
        with pytest.raises(KeyError):
            _scheduled()
    crashed = _entry()
    assert (crashed["status"], crashed["error_type"]) == ("failed", "KeyError")
    assert crashed["detail"] == first["detail"]
    assert crashed["detail_from"] == first["started_at"]
    assert world["pipeline"] == [THU, THU]

    world["verdicts"]["B"] = "raise"
    _scheduled()
    assert world["partial_alerts"][-1] == (3, 3)
    assert _entry()["status"] == "ok"


def test_a_failed_run_without_detail_keeps_the_earlier_one(db):
    jo.record_job_run("ipo_deep_dive", status="ok", started_at="2026-11-30T12:30:00+00:00",
                      detail={"written": 2})
    jo.record_job_run("ipo_deep_dive", status="failed", error_type="TimeoutError",
                      started_at="2026-12-01T12:30:00+00:00")
    entry = jo.load_job_outcomes()["ipo_deep_dive"]
    assert (entry["status"], entry["detail"], entry["detail_from"]) == (
        "failed", {"written": 2}, "2026-11-30T12:30:00+00:00")
    # A second crash keeps where the detail came from.
    jo.record_job_run("ipo_deep_dive", status="failed", error_type="OSError",
                      started_at="2026-12-02T12:30:00+00:00")
    entry = jo.load_job_outcomes()["ipo_deep_dive"]
    assert (entry["error_type"], entry["detail_from"]) == ("OSError", "2026-11-30T12:30:00+00:00")
    # A run with its own detail, or a run that did not fail, is the latest truth.
    jo.record_job_run("ipo_deep_dive", status="failed", started_at="2026-12-03T12:30:00+00:00",
                      detail={"written": 0})
    assert "detail_from" not in jo.load_job_outcomes()["ipo_deep_dive"]
    jo.record_job_run("ipo_deep_dive", status="skipped_by_gate",
                      started_at="2026-12-04T12:30:00+00:00")
    entry = jo.load_job_outcomes()["ipo_deep_dive"]
    assert (entry["detail"], "detail_from" in entry) == ({}, False)


def test_a_first_crash_after_the_deploy_keeps_the_pre_contract_record():
    jo._OUTCOMES_PATH.parent.mkdir(parents=True, exist_ok=True)
    legacy = {"review_date": REVIEW, "status": "partial", "finished_at": "2026-10-02T11:30:00+00:00"}
    jo._OUTCOMES_PATH.write_text(json.dumps({"daily_review": legacy}))
    jo.record_job_run("rl_daily_review", status="failed", error_type="KeyError",
                      started_at="2026-10-05T11:00:00+00:00")
    view = jo.load_job_outcomes()
    assert "daily_review" not in view
    assert view["rl_daily_review"]["detail"] == legacy
    assert view["rl_daily_review"]["detail_from"] == "2026-10-02T11:30:00+00:00"


def test_history_only_leaves_the_view_alone(db):
    jo.record_job_run("rl_daily_review", status="ok", started_at="2026-10-02T11:00:00+00:00",
                      detail={"review_date": REVIEW})
    before = jo.load_job_outcomes()
    jo.record_job_run("rl_daily_review", status="partial", started_at="2026-10-02T13:00:00+00:00",
                      update_view=False)
    assert jo.load_job_outcomes() == before
    assert [r["status"] for r in _rows(db)] == ["ok", "partial"]


def test_the_view_write_waits_for_another_process(db):
    """A manual rerun can write from the API-only worker while the scheduler
    writes from the primary: the view's read-modify-write takes the file
    lock, so neither drops the other's entry. A second open of the lock file
    stands in for the other process."""
    from filelock import FileLock
    jo._OUTCOMES_PATH.parent.mkdir(parents=True, exist_ok=True)
    held, order = threading.Event(), []

    def other_process():
        with FileLock(f"{jo._OUTCOMES_PATH}.lock"):
            held.set()
            time.sleep(0.3)
            order.append("other")
    t = threading.Thread(target=other_process)
    t.start()
    assert held.wait(5)
    jo.record_job_run("ops_watchdog", status="ok", started_at="2026-11-30T01:00:00+00:00")
    order.append("record")
    t.join()
    assert order == ["other", "record"]
    assert jo.load_job_outcomes()["ops_watchdog"]["status"] == "ok"


# --------------------------------------------------------------------------
# What the portfolio pipeline left undone
# --------------------------------------------------------------------------

def test_the_review_reads_partial_when_the_pipeline_left_holdings_unadvised(world, db):
    five = ["ASHOKLEY", "EICHERMOT", "HEROMOTOCO", "MARUTI", "TVSMOTOR"]
    world["pipeline_result"] = {
        "status": "completed", "users": 1, "advice": 0, "escalations": [], "holdings": 5,
        "not_advised": [{"symbol": s, "why": "advisor RuntimeError"} for s in five],
        "steps_failed": {"autopilot": 0, "value_point": 0}}
    _scheduled()
    entry = _entry()
    assert (entry["status"], entry["produced"]) == ("partial", {"reviews": 3})
    assert entry["note"] == ("pipeline partial: 5 of 5 holding(s) not advised (advisor "
                             "RuntimeError: ASHOKLEY, EICHERMOT, HEROMOTOCO, MARUTI, TVSMOTOR)")
    detail = entry["detail"]
    assert (detail["pipeline_status"], detail["pipeline_ok"], detail["cohort_complete"]) == (
        "partial", False, True)
    assert world["partial_alerts"] == [(3, 3)]          # the reviews themselves are whole


def test_a_pipeline_result_without_the_counts_still_reads_ok(world, db):
    world["pipeline_result"] = {"status": "completed", "users": 1, "advice": 3}
    _scheduled()
    assert (_entry()["status"], _entry()["note"]) == ("ok", None)


@pytest.mark.parametrize("result, shortfall", [
    ({"status": "completed"}, ""),
    ({"status": "disabled", "not_advised": [{"symbol": "A", "why": "x"}]}, ""),
    ({"status": "completed", "holdings": 4, "not_advised": [
        {"symbol": "B", "why": "no close PriceUnavailableError"},
        {"symbol": "A", "why": "advisor KeyError"},
        {"symbol": "C", "why": "no close PriceUnavailableError"}]},
     "3 of 4 holding(s) not advised (advisor KeyError: A; "
     "no close PriceUnavailableError: B, C)"),
    ({"status": "completed", "not_advised": [],
      "steps_failed": {"value_point": 2, "autopilot": 0}}, "value_point failed for 2 user(s)"),
    ({"status": "completed", "not_advised": "lots",
      "steps_failed": {"autopilot": "x", "value_point": True}}, ""),
])
def test_pipeline_shortfall(result, shortfall):
    assert ro.pipeline_shortfall(result) == shortfall
    assert ro.pipeline_status(result) == ("partial" if shortfall else result["status"])


def test_a_long_shortfall_is_cut_to_the_note_limit():
    result = {"status": "completed", "holdings": 80,
              "not_advised": [{"symbol": f"STOCK{i:02d}", "why": "advisor RuntimeError"}
                              for i in range(80)]}
    text = ro.pipeline_shortfall(result)
    assert len(text) == 300 and text.endswith("…")
    assert text.startswith("80 of 80 holding(s) not advised (advisor RuntimeError: STOCK00, ")


def test_with_pipeline_not_run_and_partial():
    whole = ro.summarize(REVIEW, ["A"], {"A": ro.ReviewOutcome("A", "completed")})
    assert ro.with_pipeline(whole, "not_run")["status"] == "ok"
    assert ro.with_pipeline(whole, "not_run")["pipeline_ok"] is False
    assert ro.with_pipeline(whole, "partial")["status"] == "partial"


class _PipelineWorld:
    """One user's holdings through the real run_post_review_pipeline, every
    outside surface faked (as tests/unit/test_portfolio_pipeline.py)."""

    def __init__(self, monkeypatch, tmp_path, symbols, no_close=()):
        from backend.shared.schemas.portfolio import Holding
        import core.delivery.alerts as alerts_mod
        import core.delivery.channels as channels_mod
        import core.portfolio.pipeline as pipeline
        from core.portfolio.pricing import SessionClose
        from core.portfolio.store import PortfolioStore

        monkeypatch.setenv("ATLAS_ENABLED", "false")
        store = PortfolioStore(user_id="u", base_dir=str(tmp_path))
        for sym in symbols:
            store.add_holding(Holding(symbol=sym, sector="automobile", qty=10,
                                      avg_buy_price=1000.0, adj_avg_price=1000.0, adj_qty=10,
                                      buy_date="2026-01-05"))
        monkeypatch.setattr(pipeline.settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
        monkeypatch.setattr(pipeline, "is_trading_day", lambda d: True)
        monkeypatch.setattr(pipeline, "sync_corp_actions",
                            lambda s, d: {"applied": 0, "symbols": []})
        monkeypatch.setattr(pipeline, "refresh_events_calendar",
                            lambda syms, cache_path=None: {"events": {}})
        monkeypatch.setattr(pipeline, "load_events_calendar",
                            lambda cache_path=None: {"events": {}})

        def close(sym, d):
            if sym in no_close:
                raise RuntimeError("no price")
            return SessionClose(1100.0, d, "agree"), d
        monkeypatch.setattr(pipeline, "session_close", close)
        monkeypatch.setattr(pipeline, "get_price_history", lambda t, years=1: None)
        monkeypatch.setattr(pipeline, "narrate", lambda rec, sig: "")
        monkeypatch.setattr(alerts_mod, "emit_alerts", lambda *a, **k: {"emitted": 0})
        monkeypatch.setattr(channels_mod, "deliver", lambda *a, **k: {"delivered": False})

        class _NoVerdicts:
            def __init__(self, ticker, sector=None):
                pass

            def cycle_id_for(self, d):
                return "X_2026-07"

            def load_envelope(self, cid):
                return None

            def load_feedback_log(self, cid):
                return None
        monkeypatch.setattr(pipeline, "VerdictStore", _NoVerdicts)
        self.pipeline = pipeline

    def run(self) -> dict:
        return self.pipeline.run_post_review_pipeline(date(2026, 7, 6))


def _boom(*a, **k):
    raise RuntimeError("down")


def test_the_cards_example_every_advisor_call_raises(monkeypatch, tmp_path):
    """A user has 5 holdings and every advisor call raises: the pipeline says
    completed with 0 advice; its record now says which holdings it lost."""
    five = ["ASHOKLEY", "EICHERMOT", "HEROMOTOCO", "MARUTI", "TVSMOTOR"]
    run = _PipelineWorld(monkeypatch, tmp_path, five)
    monkeypatch.setattr(run.pipeline, "build_signals", _boom)
    result = run.run()
    assert (result["status"], result["advice"], result["holdings"]) == ("completed", 0, 5)
    assert sorted(result["not_advised"], key=lambda r: r["symbol"]) == [
        {"symbol": s, "why": "advisor RuntimeError"} for s in five]
    assert ro.pipeline_status(result) == "partial"
    assert ro.pipeline_shortfall(result) == (
        "5 of 5 holding(s) not advised (advisor RuntimeError: "
        "ASHOKLEY, EICHERMOT, HEROMOTOCO, MARUTI, TVSMOTOR)")


def test_a_holding_without_a_close_and_a_users_failed_steps_are_counted(monkeypatch, tmp_path):
    import core.portfolio.autopilot as autopilot
    run = _PipelineWorld(monkeypatch, tmp_path, ["GOODSTK", "NOPRICE"], no_close={"NOPRICE"})
    monkeypatch.setattr(autopilot, "execute_advice", _boom)
    monkeypatch.setattr(autopilot, "record_value_point", _boom)
    result = run.run()
    assert (result["status"], result["advice"], result["holdings"]) == ("completed", 1, 2)
    assert result["not_advised"] == [{"symbol": "NOPRICE", "why": "no close RuntimeError"}]
    assert result["steps_failed"] == {"autopilot": 1, "value_point": 1}
    assert ro.pipeline_shortfall(result) == (
        "1 of 2 holding(s) not advised (no close RuntimeError: NOPRICE); "
        "autopilot failed for 1 user(s); value_point failed for 1 user(s)")


def test_a_clean_pipeline_run_has_no_shortfall(monkeypatch, tmp_path):
    result = _PipelineWorld(monkeypatch, tmp_path, ["GOODSTK"]).run()
    assert (result["advice"], result["holdings"], result["not_advised"]) == (1, 1, [])
    assert result["steps_failed"] == {"autopilot": 0, "value_point": 0}
    assert ro.pipeline_status(result) == "completed"


# --------------------------------------------------------------------------
# The cohort arithmetic of a rerun; SA-004 review I1
# --------------------------------------------------------------------------

def _o(sym, outcome="completed", reason=""):
    return ro.ReviewOutcome(sym, outcome, reason)


_EARLIER = {"review_date": REVIEW, "runs": 1, "by_ticker": {
    "A": {"outcome": "completed", "reason": "", "attempts": 1, "this_run": "completed"},
    "B": {"outcome": "failed", "reason": "timeout", "attempts": 1, "this_run": "failed"},
    "C": {"outcome": "skipped", "reason": "no_envelope", "attempts": 2, "this_run": "skipped"}}}


def test_a_rerun_of_one_ticker_keeps_the_others_whole():
    rec = ro.summarize(REVIEW, ["A", "B", "C"], {"B": _o("B")}, previous=_EARLIER,
                       carry_unattempted=True)
    assert rec["by_ticker"]["A"] == {"outcome": "completed", "reason": "", "attempts": 1,
                                     "this_run": None}
    assert rec["by_ticker"]["C"] == {"outcome": "skipped", "reason": "no_envelope",
                                     "attempts": 2, "this_run": None}
    assert rec["by_ticker"]["B"] == {"outcome": "completed", "reason": "", "attempts": 2,
                                     "this_run": "completed"}
    assert (rec["required"], rec["produced"], rec["attempted"], rec["runs"]) == (3, 2, 5, 2)
    assert rec["this_run"] == {"attempted": 1, "completed": 1, "degraded": 0,
                               "data_gated": 0, "skipped": 0, "failed": 0}
    assert rec["retried"] == ["B"]
    assert rec["missing"] == {"C": "skipped: no_envelope"}
    assert sum(rec[n] for n in ro.OUTCOMES) == rec["required"]


def test_an_unreadable_earlier_outcome_cannot_be_carried():
    bad = {**_EARLIER, "by_ticker": {**_EARLIER["by_ticker"],
                                     "A": {"outcome": "weird", "attempts": 1}}}
    with pytest.raises(ValueError):
        ro.summarize(REVIEW, ["A", "B"], {"B": _o("B")}, previous=bad, carry_unattempted=True)


def test_a_disabled_duplicate_of_a_reviewed_symbol_is_not_excluded():
    rec = ro.summarize(REVIEW, ["INFY", "TCS"], {"INFY": _o("INFY"), "TCS": _o("TCS")},
                       excluded=["infy ", "WIPRO"])
    assert rec["excluded"] == ["WIPRO"]


def test_the_job_excludes_only_symbols_it_did_not_review(world, db):
    world["disabled"] = ["B", "OFF"]          # B also listed enabled: reviewed
    _scheduled()
    detail = _entry()["detail"]
    assert (detail["excluded"], detail["required"]) == (["OFF"], 3)


# --------------------------------------------------------------------------
# SA-004 review I2: timeout against not started
# --------------------------------------------------------------------------

def test_at_the_budget_a_review_not_started_is_cancelled_and_says_so(world, db, monkeypatch):
    """One worker (production): A finishes, B is running when the budget
    runs out, C has not started. B may still write later; C never runs."""
    import concurrent.futures as cf

    import core.intelligence.rl.workflows.daily_review as dr
    started, release, b_done = threading.Event(), threading.Event(), threading.Event()
    calls: list[str] = []

    def run_review(t, d, sector=None):
        calls.append(t)
        if t == "B":
            started.set()
            release.wait(10)
            b_done.set()
        return _review_result(t, d)
    monkeypatch.setattr(dr, "run_daily_review", run_review)
    monkeypatch.setattr(sch.settings, "RL_SCHEDULER_MAX_WORKERS", 1, raising=False)

    def budget_runs_out(fs, timeout=None):
        first = list(fs)[0]                # submission order: A
        cf.wait([first])
        yield first
        assert started.wait(10)            # B is running, C waits behind it
        raise cf.TimeoutError()
    monkeypatch.setattr(sch._cf, "as_completed", budget_runs_out)
    try:
        _scheduled()
    finally:
        release.set()
    assert b_done.wait(10)
    time.sleep(0.2)                         # the freed worker would take C now
    assert calls == ["A", "B"]
    entry = _entry()
    assert (entry["detail"]["stragglers"], entry["detail"]["not_started"]) == (["B"], ["C"])
    assert entry["detail"]["by_ticker"]["B"]["reason"] == "timeout"
    assert entry["detail"]["by_ticker"]["C"]["reason"] == "not started"
    assert entry["note"] == "missing: failed not started: C; failed timeout: B"
    assert world["pipeline"] == [THU]
