"""LOG-2 step C2: a record file written over keeps its old version (owner, 29 Nov 2026:
"lets make sure we are not deleting any logs or data").

A save that writes over a record file (a portfolio, a forecast envelope, the regime,
a setting, a day's screen, a scorecard) used to leave no trace of what it replaced.
Each rule is stated from outside the code:

- what a reader reads after the save is exactly what the save wrote, as before;
- every value the old version held is in the new file or in its archive file, with
  the time it was replaced; bookkeeping (save stamps, run markers) is left out;
- a save that changes nothing writes no archive line;
- when the archive cannot be written, the file is left as it was;
- a file that cannot be read is moved aside, never written over;
- an account's archive is inside its folder, so deleting the account erases it;
- archives sit under data/archive/ (or the account's folder), outside the folders
  the readers walk.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from core.config import settings
from services.data.stores import record_archive


def _jsonl(path: Path) -> list:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def _block(folder: Path) -> None:
    """Make `folder` impossible to create, as a full or broken disk would."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    folder.write_text("not a folder", "utf-8")


def _leaves(value, out: Counter, prefix=""):
    """Every scalar of a JSON value under its path of keys (list positions and
    keyed-record ids left out), counted."""
    if isinstance(value, dict):
        for k, v in value.items():
            _leaves(v, out, f"{prefix}/{k}")
    elif isinstance(value, list):
        for v in value:
            _leaves(v, out, prefix)
    elif value not in (None, ""):
        out[json.dumps(value, sort_keys=True)] += 1


def _held_somewhere(old, new, records) -> bool:
    """Every scalar the old version held is in the new one or in an archive line."""
    held, now = Counter(), Counter()
    _leaves(old, held)
    _leaves(new, now)
    for r in records:
        _leaves(r["dropped"], now)
    return not held - now


@pytest.fixture()
def in_tmp(tmp_path, monkeypatch):
    """Run from tmp_path, so the relative data/ paths land in it, as on the volume."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


# -- the helpers ----------------------------------------------------------------------

def test_an_archive_mirrors_its_file_under_data_archive(in_tmp):
    assert record_archive.archive_file_for(Path("data/eval/scorecards/2026-11_scorecard.json")) \
        == Path("data/archive/eval/scorecards/2026-11_scorecard.dropped.jsonl")
    assert record_archive.archive_file_for(Path("data/watchlist.json")) \
        == Path("data/archive/watchlist.dropped.jsonl")
    outside = in_tmp / "elsewhere" / "x.json"
    assert record_archive.archive_file_for(outside) \
        == in_tmp / "elsewhere" / "archive" / "x.dropped.jsonl"


def test_keyed_records_keep_only_the_fields_that_changed():
    old = {"rows": [{"date": "d1", "c": 0.5, "text": "long"}, {"date": "d2", "c": 0.6}]}
    new = {"rows": [{"date": "d1", "c": 0.4, "text": "long"}, {"date": "d2", "c": 0.6}]}
    plain = record_archive.dropped(old, new)
    by_date = record_archive.dropped(
        {"rows": record_archive.keyed(old["rows"], "date")},
        {"rows": record_archive.keyed(new["rows"], "date")})
    assert plain == {"rows": [{"date": "d1", "c": 0.5, "text": "long"}]}
    assert by_date == {"rows": {"d1": {"c": 0.5}}}


def test_keyed_names_a_repeated_key_and_a_record_without_one():
    assert list(record_archive.keyed([{"id": "a"}, {"id": "a"}, {"x": 1}, "s"], "id")) \
        == ["a", "a#2", "#2", "#3"]


# -- portfolio.json, digests, briefs (an account's folder) ----------------------------

def _holding(sym, qty=10.0, price=100.0):
    from backend.shared.schemas.portfolio import Holding
    return Holding(symbol=sym, sector="it", qty=qty, avg_buy_price=price,
                   adj_avg_price=price, adj_qty=qty, buy_date="2026-01-02")


@pytest.fixture()
def account(tmp_path, monkeypatch):
    from core.portfolio.store import PortfolioStore
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "data" / "portfolio"),
                        raising=False)
    monkeypatch.setattr("core.portfolio.store.atlas_store.sync_user_instrument",
                        lambda *a, **k: None, raising=False)
    return PortfolioStore(user_id="u_1")


def _portfolio_archive(tmp_path, name="portfolio"):
    return tmp_path / "data" / "portfolio" / "u_1" / "archive" / f"{name}.dropped.jsonl"


def test_a_holding_removed_without_a_cash_figure_is_kept(account, tmp_path):
    from backend.shared.schemas.portfolio import Portfolio
    account.save(Portfolio(user_id="u_1", holdings=[_holding("TCS"), _holding("INFY", 5)]))
    before = json.loads((tmp_path / "data/portfolio/u_1/portfolio.json").read_text("utf-8"))

    assert account.remove_holding("INFY")

    after = account.load()
    assert [h.symbol for h in after.holdings] == ["TCS"]
    [line] = _jsonl(_portfolio_archive(tmp_path))
    assert line["what"] == "portfolio.json" and line["reason"] == "replaced_by_save"
    assert line["dropped"]["holdings"] == [before["holdings"][1]]     # INFY, whole
    assert "updated_at" not in line["dropped"]
    assert _held_somewhere({k: v for k, v in before.items() if k != "updated_at"},
                           after.model_dump(), [line])


def test_a_save_that_changes_only_its_stamps_writes_no_line(account, tmp_path):
    from backend.shared.schemas.portfolio import Portfolio
    account.save(Portfolio(user_id="u_1", holdings=[_holding("TCS")], last_autopilot_run="d1"))
    p = account.load()
    p.last_autopilot_run = "d2"
    account.save(p)
    assert not _portfolio_archive(tmp_path).exists()


def test_when_the_portfolio_archive_fails_the_portfolio_is_not_written(account, tmp_path):
    from backend.shared.schemas.portfolio import Portfolio
    account.save(Portfolio(user_id="u_1", holdings=[_holding("TCS"), _holding("INFY")]))
    live = tmp_path / "data/portfolio/u_1/portfolio.json"
    before = live.read_bytes()
    _block(tmp_path / "data/portfolio/u_1/archive")

    with pytest.raises(RuntimeError, match="Archive failed"):
        account.remove_holding("INFY")
    assert live.read_bytes() == before


def test_a_digest_written_again_the_same_day_keeps_the_first(account, tmp_path):
    account.save_digest({"date": "2026-01-05", "lines": ["hold TCS"], "mood": "calm"})
    account.save_digest({"date": "2026-01-05", "lines": ["sell TCS"], "mood": "calm"})
    assert account.load_digest("2026-01-05")["lines"] == ["sell TCS"]
    [line] = _jsonl(_portfolio_archive(tmp_path).parent / "digests" /
                    "2026-01-05.dropped.jsonl")
    assert line["dropped"] == {"lines": ["hold TCS"]}


def test_account_deletion_erases_the_portfolio_archives(account, tmp_path, monkeypatch):
    import services.data.stores.atlas_store as atlas_store
    from backend.shared.schemas.portfolio import Portfolio
    account.save(Portfolio(user_id="u_1", holdings=[_holding("TCS")]))
    account.save(Portfolio(user_id="u_1", holdings=[]))
    assert _portfolio_archive(tmp_path).exists()
    monkeypatch.setattr(atlas_store, "_DB_PATH", tmp_path / "absent-atlas.db")
    monkeypatch.setattr(settings, "DELIVERY_DATA_DIR", str(tmp_path / "data" / "delivery"),
                        raising=False)
    monkeypatch.setattr("services.data.stores.chat_session_store.delete_user_turns",
                        lambda uid: 0)
    monkeypatch.setattr("services.data.stores.log_store.anonymize_user", lambda uid: 0)

    atlas_store.delete_user_completely("u_1")

    assert not _portfolio_archive(tmp_path).exists()


# -- the prediction store: envelopes, feedback, control and weight files --------------

@pytest.fixture()
def store(tmp_path):
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    return PredictionStore("TCS", sector="it", base_dir=str(tmp_path / "data" / "predictions"))


def _parchive(tmp_path, name):
    return tmp_path / "data" / "archive" / "predictions" / "it" / "TCS" / name


def _envelope(rows):
    from backend.shared.schemas.feedback import DailyForecast, PredictionEnvelope
    return PredictionEnvelope(
        ticker="TCS", sector="it", cycle_id="TCS_2026-01", generated_at="2026-01-01T09:00",
        base_close=100.0,
        daily_forecasts=[DailyForecast(day=i + 1, date=d, predicted_close=100.0 + i,
                                       predicted_verdict="BUY", confidence=0.6,
                                       predicted_agent_scores={"macro": 0.5, "tech": 0.7},
                                       key_assumptions=["rates hold"],
                                       predicted_agent_catalysts={"macro": {"bull_case_if":
                                                                            "x" * 200}})
                         for i, d in enumerate(rows)])


def test_a_daily_revision_keeps_each_rows_replaced_values_not_whole_rows(store, tmp_path):
    env = _envelope(["2026-01-05", "2026-01-06", "2026-01-07"])
    store.save_envelope(env)
    old = json.loads(store._envelope_path("TCS_2026-01").read_text("utf-8"))

    env = store.load_envelope("TCS_2026-01")
    for row in env.remaining_forecasts("2026-01-05"):
        row.revised, row.revision_count = True, row.revision_count + 1
        row.confidence = 0.55
        row.predicted_agent_scores["tech"] = 0.65
        row.key_assumptions = ["a shock"] + row.key_assumptions[:2]
    store.save_envelope(env)

    assert store.load_envelope("TCS_2026-01").model_dump() == env.model_dump()
    [line] = _jsonl(_parchive(tmp_path, "TCS_2026-01_prediction_envelope.dropped.jsonl"))
    assert line["what"] == "envelope"
    assert line["dropped"] == {"daily_forecasts": {
        d: {"confidence": 0.6, "revised": False, "revision_count": 0,
            "predicted_agent_scores": {"tech": 0.7}}
        for d in ("2026-01-06", "2026-01-07")}}
    assert _held_somewhere(old, env.model_dump(), [line])


def test_a_feedback_entry_replaced_by_a_rerun_is_kept_and_a_new_day_drops_nothing(store,
                                                                                  tmp_path):
    from backend.shared.schemas.feedback import FeedbackEntry

    def entry(day, close):
        return FeedbackEntry(day=1, date=day, predicted_close=100.0, actual_close=close,
                             price_error_pct=close - 100.0, predicted_verdict="BUY",
                             actual_direction="UP", direction_correct=True)
    store.append_feedback_entry(entry("2026-01-05", 101.0), "TCS_2026-01")
    store.append_feedback_entry(entry("2026-01-06", 102.0), "TCS_2026-01")
    archive = _parchive(tmp_path, "TCS_2026-01_daily_feedback_log.dropped.jsonl")
    assert not archive.exists()

    store.append_feedback_entry(entry("2026-01-06", 103.0), "TCS_2026-01")   # a re-run

    [line] = _jsonl(archive)
    [gone] = line["dropped"]["entries"]
    assert (gone["date"], gone["actual_close"]) == ("2026-01-06", 102.0)
    assert [e.actual_close for e in store.load_feedback_log("TCS_2026-01").entries] \
        == [101.0, 103.0]


def test_the_weight_memory_keeps_its_earlier_weights_without_its_stamp(store, tmp_path):
    wm = store.init_weight_memory({"macro": 0.5, "tech": 0.5})
    wm.current_weights = {"macro": 0.6, "tech": 0.4}
    wm.weight_version, wm.last_updated = 1, "2099-01-01"
    store.save_weight_memory(wm)
    [line] = _jsonl(_parchive(tmp_path, "TCS_agent_weight_memory.dropped.jsonl"))
    assert line["dropped"] == {"current_weights": {"macro": 0.5, "tech": 0.5},
                               "weight_version": 0}


def test_control_logs_and_offmarket_signals_keep_what_a_second_save_replaces(store, tmp_path):
    from backend.shared.schemas.feedback import OffMarketSignals
    from backend.shared.schemas.scorecard import ControlLog
    log = ControlLog(ticker="TCS", sector="it", cycle_id="TCS_2026-01")
    store.save_control_log(log)
    store.save_control_log(log.model_copy(update={"sector": "tech"}))
    [c] = _jsonl(_parchive(tmp_path, "TCS_2026-01_control_log.dropped.jsonl"))
    assert c["dropped"] == {"sector": "it"}

    store.save_offmarket_signals(OffMarketSignals(date="2026-01-05", ticker="TCS",
                                                  summary="a block deal"))
    store.save_offmarket_signals(OffMarketSignals(date="2026-01-05", ticker="TCS",
                                                  summary="two block deals"))
    [o] = _jsonl(_parchive(tmp_path, "TCS_2026-01-05_offmarket.dropped.jsonl"))
    assert o["dropped"] == {"summary": "a block deal"}


def test_a_lesson_that_leaves_a_ledger_is_kept_whole(store, tmp_path):
    from backend.shared.schemas.feedback import LearningLedger, Lesson
    lesson = Lesson(lesson_id="L001", date_learned="2026-01-01", category="macro",
                    pattern="p", observation="o", rule="r", evidence=["e1"])
    store.save_learning_ledger(LearningLedger(ticker="TCS", sector="it",
                                              last_updated="2026-01-01", lessons=[lesson]))
    store.save_learning_ledger(LearningLedger(ticker="TCS", sector="it",
                                              last_updated="2026-01-02", lessons=[]))
    [line] = _jsonl(_parchive(tmp_path, "TCS_learning_ledger.dropped.jsonl"))
    kept = line["dropped"]["lessons"]["L001"]
    assert kept["rule"] == "r" and kept["evidence"] == ["e1"]
    assert "last_updated" not in line["dropped"]


def test_a_resurrected_lesson_is_kept_by_the_cold_store_before_it_leaves(store, tmp_path,
                                                                        monkeypatch):
    from backend.shared.schemas.feedback import LearningLedger, Lesson
    from core.intelligence.rl.stores import ledger_propagator as lp
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path / "data" / "predictions"),
                        raising=False)
    cold = store._archived_lessons_path()
    lesson = Lesson(lesson_id="L007", date_learned="2026-01-01", category="macro",
                    pattern="crude spike", observation="o", rule="r", evidence=["e1"])
    lp._save_cold_store(cold, [lesson], ticker="TCS", sector="it")
    ledger = LearningLedger(ticker="TCS", sector="it", last_updated="2026-01-01")

    restored = lp.resurrect_lesson(ledger, cold, "crude spike")

    assert restored is not None and [x.lesson_id for x in ledger.lessons] == ["L007"]
    [line] = _jsonl(_parchive(tmp_path, "TCS_archived_lessons.dropped.jsonl"))
    assert line["dropped"]["archived_lessons"]["L007"]["pattern"] == "crude spike"


def test_when_the_envelope_archive_fails_the_envelope_is_not_written(store, tmp_path):
    store.save_envelope(_envelope(["2026-01-05", "2026-01-06"]))
    live = store._envelope_path("TCS_2026-01")
    before = live.read_bytes()
    _block(tmp_path / "data" / "archive")
    env = store.load_envelope("TCS_2026-01")
    env.daily_forecasts[1].confidence = 0.1
    with pytest.raises(RuntimeError, match="Archive failed"):
        store.save_envelope(env)
    assert live.read_bytes() == before


# -- elsewhere in the predictions tree -----------------------------------------------

def test_a_cycles_prompt_enhancements_made_again_keep_the_first(in_tmp, monkeypatch):
    from core.intelligence.prompt_enhancer.enhancer import PromptEnhancer
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", "data/predictions", raising=False)
    e = PromptEnhancer()
    e.save_enhancements("TCS", "it", {"macro": ["ask about rates"]}, "TCS_2026-01")
    e.save_enhancements("TCS", "it", {"macro": ["ask about crude"]}, "TCS_2026-01")
    [line] = _jsonl(Path("data/archive/predictions/it/TCS/"
                         "TCS_2026-01_prompt_enhancements.dropped.jsonl"))
    assert line["dropped"]["agent_enhancements"] == {"macro": ["ask about rates"]}


def test_the_regime_keeps_each_days_state_and_moves_a_corrupt_file_aside(in_tmp,
                                                                         monkeypatch):
    from core.intelligence.regime import state
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", "data/predictions", raising=False)
    monkeypatch.setattr(settings, "RL_REGIME_STICKY_ENABLED", True, raising=False)
    state.update_sticky_regime("RISK_OFF", "2026-01-05")
    state.update_sticky_regime("NORMAL", "2026-01-06")      # calm days: the streak moves
    state.update_sticky_regime("NORMAL", "2026-01-07")

    archive = Path("data/archive/predictions/_regime_state.dropped.jsonl")
    assert [r["dropped"] for r in _jsonl(archive)] == [
        {"calm_streak": 0}, {"calm_streak": 1, "_last_update": "2026-01-06"}]
    assert state._read_state(state._state_path()).label == "RISK_OFF"

    state._state_path().write_text("{torn", "utf-8")
    state.update_sticky_regime("NORMAL", "2026-01-08")
    aside = list(Path("data/archive/predictions").glob("_regime_state.json.unreadable-*"))
    assert len(aside) == 1 and aside[0].read_text("utf-8") == "{torn"


def test_when_the_regime_archive_fails_the_state_is_not_written_and_nothing_raises(
        in_tmp, monkeypatch, caplog):
    from core.intelligence.regime import state
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", "data/predictions", raising=False)
    monkeypatch.setattr(settings, "RL_REGIME_STICKY_ENABLED", True, raising=False)
    state.update_sticky_regime("RISK_OFF", "2026-01-05")
    before = state._state_path().read_bytes()
    _block(Path("data/archive"))
    with caplog.at_level(logging.ERROR):
        state.update_sticky_regime("NORMAL", "2026-01-06")
    assert state._state_path().read_bytes() == before
    assert "Archive failed" in caplog.text


def test_seasonal_validation_keeps_a_patterns_earlier_counts(in_tmp):
    from core.intelligence.seasonal.validator import SeasonalValidator
    v = SeasonalValidator(sector="it", base_dir="data/predictions")
    v.get_record("diwali").hits = 1
    v.save_state()
    v.get_record("diwali").hits = 2
    v.get_record("diwali").last_checked = "2026-11-02"
    v.save_state()
    [line] = _jsonl(Path("data/archive/predictions/it/_seasonal_validation.dropped.jsonl"))
    assert line["dropped"] == {"diwali": {"hits": 1}}


# -- grades, reports and the day's screen ---------------------------------------------

def test_a_months_scorecard_run_again_keeps_the_first_grades(in_tmp, monkeypatch):
    from backend.shared.schemas.scorecard import MonthlyScorecard
    from core.intelligence.rl.eval.scorecard import save_scorecard
    monkeypatch.setattr(settings, "SCORECARD_DIR", "data/eval/scorecards", raising=False)
    save_scorecard(MonthlyScorecard(month="2026-01", generated_at="t1",
                                    deltas_vs_previous={"direction_accuracy": 0.1}))
    path = save_scorecard(MonthlyScorecard(month="2026-01", generated_at="t2",
                                           deltas_vs_previous={"direction_accuracy": -0.2}))
    [line] = _jsonl(Path("data/archive/eval/scorecards/2026-01_scorecard.dropped.jsonl"))
    assert line["dropped"] == {"generated_at": "t1",
                               "deltas_vs_previous": {"direction_accuracy": 0.1}}
    assert json.loads(path.read_text("utf-8"))["generated_at"] == "t2"


def test_when_the_scorecard_archive_fails_the_first_scorecard_stays(in_tmp, monkeypatch):
    from backend.shared.schemas.scorecard import MonthlyScorecard
    from core.intelligence.rl.eval.scorecard import save_scorecard
    monkeypatch.setattr(settings, "SCORECARD_DIR", "data/eval/scorecards", raising=False)
    path = save_scorecard(MonthlyScorecard(month="2026-01", generated_at="t1"))
    before = path.read_bytes()
    _block(Path("data/archive"))
    with pytest.raises(OSError):
        save_scorecard(MonthlyScorecard(month="2026-01", generated_at="t2"))
    assert path.read_bytes() == before


def test_a_months_learning_evidence_made_again_keeps_the_first(in_tmp, monkeypatch):
    from core.intelligence.rl.eval import learning_evidence as le
    monkeypatch.setattr(settings, "LEARNING_EVIDENCE_DIR", "data/eval/learning_evidence",
                        raising=False)
    monkeypatch.setattr(le, "render_report", lambda report: "text")
    le.save_report({"months": ["2026-01"], "verdict": "inconclusive"})
    le.save_report({"months": ["2026-01"], "verdict": "helps"})
    [line] = _jsonl(Path("data/archive/eval/learning_evidence/2026-01_evidence.dropped.jsonl"))
    assert line["dropped"] == {"verdict": "inconclusive"}


def _screen(day, candidates_rejected):
    from backend.shared.schemas.discovery import ScreenResult
    return ScreenResult(screen_date=day, universe_size=2000, shortlist_size=40,
                        rejected=candidates_rejected)


def test_a_second_screen_on_the_same_day_keeps_the_first(in_tmp, monkeypatch):
    from core.discovery import screen
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", "data/discovery", raising=False)
    screen._persist(_screen("2026-01-05", {"ABC": ["liquidity"]}))
    screen._persist(_screen("2026-01-05", {}))
    assert screen.load_latest_screen().rejected == {}
    [line] = _jsonl(Path("data/archive/discovery/screens/2026-01-05_screen.dropped.jsonl"))
    assert line["dropped"] == {"rejected": {"ABC": ["liquidity"]}}


def test_when_the_screen_archive_fails_the_first_screen_stays(in_tmp, monkeypatch, caplog):
    from core.discovery import screen
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", "data/discovery", raising=False)
    screen._persist(_screen("2026-01-05", {"ABC": ["liquidity"]}))
    live = Path("data/discovery/screens/2026-01-05_screen.json")
    before = live.read_bytes()
    _block(Path("data/archive"))
    with caplog.at_level(logging.ERROR):
        screen._persist(_screen("2026-01-05", {}))
    assert live.read_bytes() == before and "persist failed" in caplog.text


def test_last_weeks_watch_report_is_kept_and_the_bookkeeping_is_not(in_tmp):
    from core.ops.watchdog import report
    report._save_json(report._REPORT_PATH, {"generated_at": "w1", "counts": {"passed": 1}},
                      keep="watch_report")
    report._save_json(report._REPORT_PATH, {"generated_at": "w2", "counts": {"passed": 2}},
                      keep="watch_report")
    report._save_json(report._STATE_PATH, {"reported_passed": {"A": "w1"}})
    report._save_json(report._STATE_PATH, {"reported_passed": {}})
    [line] = _jsonl(Path("data/archive/ops/watch_report.dropped.jsonl"))
    assert line["dropped"] == {"generated_at": "w1", "counts": {"passed": 1}}
    assert not Path("data/archive/ops/watch_report_state.dropped.jsonl").exists()


# -- the owner's settings ------------------------------------------------------------

def test_the_owners_settings_keep_what_a_change_removes(in_tmp, monkeypatch):
    from services.api import log_buffer as lb
    from services.api.routes import ui_data
    for name in ("_WATCHLIST_PATH", "_CUSTOM_TASKS_PATH", "_CATEGORY_TICKERS_PATH",
                 "_CUSTOM_WEIGHTS_PATH"):
        monkeypatch.setattr(ui_data, name, Path("data") / getattr(ui_data, name).name)
    monkeypatch.setattr(lb, "_MANAGED_TICKERS_PATH", Path("data/managed_tickers.json"))

    ui_data._write_setting(ui_data._WATCHLIST_PATH, ["TCS", "INFY"], indent=None)
    ui_data._write_setting(ui_data._WATCHLIST_PATH, ["TCS"], indent=None)
    lb.save_managed_tickers([{"sym": "TCS", "enabled": True}, {"sym": "WIPRO", "enabled": True}])
    lb.save_managed_tickers([{"sym": "TCS", "enabled": True}])

    assert json.loads(ui_data._WATCHLIST_PATH.read_text("utf-8")) == ["TCS"]
    [w] = _jsonl(Path("data/archive/watchlist.dropped.jsonl"))
    assert (w["what"], w["dropped"]) == ("watchlist", ["INFY"])
    [m] = _jsonl(Path("data/archive/managed_tickers.dropped.jsonl"))
    assert m["dropped"] == [{"sym": "WIPRO", "enabled": True}]


def test_an_unreadable_weights_file_is_moved_aside_before_a_sector_is_saved(in_tmp,
                                                                           monkeypatch):
    from services.api.routes import ui_data
    monkeypatch.setattr(ui_data, "_CUSTOM_WEIGHTS_PATH", Path("data/agent_weights.json"))
    Path("data").mkdir()
    Path("data/agent_weights.json").write_text('{"it": {"macro": 0.3', "utf-8")   # torn
    ui_data._save_custom_weights("it", {"macro": 0.4})
    aside = list(Path("data/archive").glob("agent_weights.json.unreadable-*"))
    assert len(aside) == 1 and aside[0].read_text("utf-8") == '{"it": {"macro": 0.3'


# -- the IPO history spine -----------------------------------------------------------

def _ipo(symbol, sessions):
    from core.ipo.history import IpoRecord
    return IpoRecord(symbol=symbol, name=symbol, listing_date="2026-01-05",
                     issue_price=100.0, sessions_available=sessions)


def test_an_ipo_row_replaced_by_an_upsert_is_kept_as_it_was(tmp_path):
    from core.ipo.history import IpoHistoryStore
    s = IpoHistoryStore(base_dir=str(tmp_path / "data" / "ipo"))
    s.upsert(_ipo("ABC", 1))
    s.upsert(_ipo("XYZ", 1))
    s.upsert_many([_ipo("ABC", 5), _ipo("XYZ", 1)])          # XYZ unchanged
    assert {r.symbol: r.sessions_available for r in s.load_all()} == {"ABC": 5, "XYZ": 1}
    [line] = _jsonl(tmp_path / "data" / "archive" / "ipo" / "ipo_history.dropped.jsonl")
    assert line["reason"] == "replaced_by_upsert"
    assert (line["dropped"]["symbol"], line["dropped"]["sessions_available"]) == ("ABC", 1)


def test_an_earlier_duplicate_ipo_row_is_kept_when_the_rewrite_folds_it(tmp_path):
    from core.ipo.history import IpoHistoryStore
    s = IpoHistoryStore(base_dir=str(tmp_path / "data" / "ipo"))
    s.append(_ipo("ABC", 1))
    s.append(_ipo("ABC", 2))                    # appended twice; the reader sees both
    s.upsert(_ipo("XYZ", 1))
    dropped = [r["dropped"]["sessions_available"] for r in
               _jsonl(tmp_path / "data" / "archive" / "ipo" / "ipo_history.dropped.jsonl")]
    assert dropped == [1]


def test_when_the_ipo_history_archive_fails_the_spine_is_left_whole(tmp_path):
    from core.ipo.history import IpoHistoryStore
    s = IpoHistoryStore(base_dir=str(tmp_path / "data" / "ipo"))
    s.upsert(_ipo("ABC", 1))
    before = s.path.read_bytes()
    _block(tmp_path / "data" / "archive")
    with pytest.raises(OSError):
        s.upsert(_ipo("ABC", 5))
    assert s.path.read_bytes() == before


# -- the day's shared verdict row (atlas.db) ------------------------------------------

@pytest.fixture()
def atlas(tmp_path, monkeypatch):
    import services.data.stores.atlas_store as atlas_store
    from services.data import verdict_store
    monkeypatch.setattr(atlas_store, "_DB_PATH", tmp_path / "atlas.db")
    monkeypatch.setattr(atlas_store, "_conn_holder", {"conn": None})
    monkeypatch.setattr(verdict_store, "PredictionStore", lambda *a, **k: object())
    atlas_store._reset_for_tests()
    yield atlas_store, verdict_store.VerdictStore("TCS")
    atlas_store._reset_for_tests()


def test_a_second_publish_the_same_day_keeps_the_row_it_replaces(atlas):
    atlas_store, vs = atlas
    day = date(2026, 1, 5)
    assert vs.publish_projection("TCS", day, verdict="HOLD", confidence=0.6)
    assert vs.publish_projection("TCS", day, verdict="HOLD", confidence=0.6)   # same
    assert vs.publish_projection("TCS", day, verdict="EXIT", confidence=0.2)

    assert vs.get_verdict_card("TCS", day)["verdict"] == "EXIT"
    rows = atlas_store._get_conn().execute(
        "SELECT symbol, as_of_date, verdict, confidence, archive_reason"
        " FROM ticker_verdicts_archive").fetchall()
    assert [tuple(r) for r in rows] == [("TCS", "2026-01-05", "HOLD", 0.6, "replaced_same_day")]


def test_when_the_verdict_copy_fails_the_row_is_not_replaced(atlas):
    atlas_store, vs = atlas
    day = date(2026, 1, 5)
    vs.publish_projection("TCS", day, verdict="HOLD")
    conn = atlas_store._get_conn()
    conn.execute("CREATE TRIGGER refuse BEFORE INSERT ON ticker_verdicts_archive"
                 " BEGIN SELECT RAISE(ABORT, 'disk full'); END")      # the copy fails
    conn.commit()
    assert vs.publish_projection("TCS", day, verdict="EXIT") is False
    assert vs.get_verdict_card("TCS", day)["verdict"] == "HOLD"


# -- the news feed's day file and the shelf -------------------------------------------

def test_a_news_day_file_that_cannot_be_read_is_moved_aside(in_tmp, monkeypatch):
    from services.background import macro_news_cache as mnc
    monkeypatch.setattr(mnc, "_DATA_DIR", Path("data/macro_news"))
    path = Path("data/macro_news/2026-01-05.json")
    path.parent.mkdir(parents=True)
    path.write_text('{"entries": [{"url": "u1"', "utf-8")           # torn
    mnc._save_file(path, {"date": "2026-01-05", "entries": [{"url": "u2"}],
                          "last_refresh": "t", "refresh_count": 1})
    aside = list(Path("data/archive/macro_news").glob("2026-01-05.json.unreadable-*"))
    assert len(aside) == 1 and json.loads(path.read_text("utf-8"))["entries"] == [{"url": "u2"}]


def test_a_news_refresh_that_only_adds_writes_no_line(in_tmp, monkeypatch):
    from services.background import macro_news_cache as mnc
    monkeypatch.setattr(mnc, "_DATA_DIR", Path("data/macro_news"))
    path = Path("data/macro_news/2026-01-05.json")
    mnc._save_file(path, {"date": "2026-01-05", "entries": [{"url": "u1"}],
                          "last_refresh": "t1", "refresh_count": 1})
    mnc._save_file(path, {"date": "2026-01-05", "entries": [{"url": "u1"}, {"url": "u2"}],
                          "last_refresh": "t2", "refresh_count": 2})
    assert not Path("data/archive/macro_news/2026-01-05.dropped.jsonl").exists()


def test_the_shelf_keeps_an_ideas_replaced_fields_and_an_idea_that_left(in_tmp, monkeypatch):
    from backend.shared.schemas.discovery import Shelf, ShelfIdea
    from core.discovery.shelf import ShelfStore
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", "data/discovery", raising=False)
    s = ShelfStore()

    def idea(sym, conviction):
        return ShelfIdea(symbol=sym, sector="it", added="2026-01-05", conviction=conviction)
    s.save(Shelf(ideas=[idea("TCS", 0.7), idea("INFY", 0.6)]))
    s.save(Shelf(ideas=[idea("TCS", 0.8)]))

    assert [i.symbol for i in s.load().ideas] == ["TCS"]
    [line] = _jsonl(Path("data/archive/discovery/shelf.dropped.jsonl"))
    assert line["dropped"]["ideas"]["TCS"] == {"conviction": 0.7}
    assert line["dropped"]["ideas"]["INFY"]["conviction"] == 0.6
    assert "updated_at" not in line["dropped"]


# -- where the archives are -----------------------------------------------------------

def test_the_overwrite_archives_are_outside_the_folders_readers_walk(in_tmp, monkeypatch):
    from core.discovery import screen
    from core.intelligence.rl.eval.scorecard import save_scorecard
    from backend.shared.schemas.scorecard import MonthlyScorecard
    monkeypatch.setattr(settings, "SCORECARD_DIR", "data/eval/scorecards", raising=False)
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", "data/discovery", raising=False)
    for n in (1, 2):
        save_scorecard(MonthlyScorecard(month="2026-01", generated_at=f"t{n}"))
        screen._persist(_screen("2026-01-05", {"A": [f"g{n}"]}))
    archives = [p for p in Path("data").rglob("*.dropped.jsonl")]
    assert archives and all(p.parts[:2] == ("data", "archive") for p in archives)
    # The readers' own folders hold only their files.
    assert [p.name for p in Path("data/eval/scorecards").iterdir()] == ["2026-01_scorecard.json"]
    assert [p.name for p in Path("data/discovery/screens").iterdir()] == ["2026-01-05_screen.json"]
