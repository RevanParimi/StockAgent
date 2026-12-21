"""FIX-068 (package core/portfolio): six handlers that swallowed any error in silence now warn.

Each test forces the failure, reads the one WARNING (it names the place and the error's type;
never the value that failed) and checks the outcome is the one the handler always returned.
A missing cache file is normal use, so that one stays quiet and only a damaged file warns.
"""
from __future__ import annotations

import contextlib
import logging
from datetime import date, datetime, timezone

import pytest

from backend.shared.schemas.portfolio import AdviceRecord, Holding, Portfolio
from core.portfolio import advisor, narrative_cache, narrator, promotion, sizing, universe
from services.data.verdict_store import VerdictStore

SECRET = "s3cr3t-value-7731"          # a value that must never reach a log line


def _signals_stub() -> advisor.AdvisorSignals:
    return advisor.AdvisorSignals(symbol="TCS", sector="it", close=100.0, atr_stop_pct=8.0,
                                  unrealised_pnl_pct=1.0, holding_age_days=10)


def _warnings(caplog, logger_name: str) -> list[str]:
    return [r.getMessage() for r in caplog.records
            if r.levelno == logging.WARNING and r.name == logger_name]


# ---- narrative_cache._load_disk ---------------------------------------------------------

def test_cache_file_missing_is_quiet(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(narrative_cache, "_CACHE_PATH", tmp_path / "none.json")
    with caplog.at_level(logging.WARNING):
        assert narrative_cache._load_disk() == {}
    assert _warnings(caplog, narrative_cache.logger.name) == []


def test_cache_file_damaged_warns_and_reads_empty(tmp_path, monkeypatch, caplog):
    path = tmp_path / "cache.json"
    path.write_text("{" + SECRET, encoding="utf-8")
    monkeypatch.setattr(narrative_cache, "_CACHE_PATH", path)
    with caplog.at_level(logging.WARNING):
        assert narrative_cache._load_disk() == {}
    msgs = _warnings(caplog, narrative_cache.logger.name)
    assert len(msgs) == 1 and "JSONDecodeError" in msgs[0]
    assert SECRET not in msgs[0]


def test_cache_file_not_text_still_reads_empty_and_warns(tmp_path, monkeypatch, caplog):
    path = tmp_path / "cache.json"
    path.write_bytes(b"\xff\xfe\x00bad")               # not UTF-8: a different error than bad JSON
    monkeypatch.setattr(narrative_cache, "_CACHE_PATH", path)
    with caplog.at_level(logging.WARNING):
        assert narrative_cache._load_disk() == {}
    assert len(_warnings(caplog, narrative_cache.logger.name)) == 1


# ---- universe._days_since / _no_intelligence_history ------------------------------------

def test_days_since_unreadable_date_warns_and_answers_zero(caplog):
    with caplog.at_level(logging.WARNING):
        assert universe._days_since(SECRET, datetime(2026, 12, 21, tzinfo=timezone.utc)) == 0.0
    msgs = _warnings(caplog, universe.logger.name)
    assert len(msgs) == 1 and "ValueError" in msgs[0] and SECRET not in msgs[0]


def test_days_since_good_date_is_quiet(caplog):
    with caplog.at_level(logging.WARNING):
        got = universe._days_since("2026-12-19T00:00:00+00:00",
                                   datetime(2026, 12, 21, tzinfo=timezone.utc))
    assert got == pytest.approx(2.0)
    assert _warnings(caplog, universe.logger.name) == []


def test_history_check_failure_warns_and_assumes_history_exists(tmp_path, monkeypatch, caplog):
    root = tmp_path / "pred"
    root.mkdir()
    monkeypatch.setattr(universe.settings, "PREDICTION_DATA_DIR", str(root))

    def boom(self, pattern):
        raise OSError(SECRET)
    monkeypatch.setattr(type(root), "rglob", boom)
    with caplog.at_level(logging.WARNING):
        assert universe._no_intelligence_history("TCS") is False   # conservative: never archive
    msgs = _warnings(caplog, universe.logger.name)
    assert len(msgs) == 1 and "TCS" in msgs[0] and "OSError" in msgs[0]
    assert SECRET not in msgs[0]


# ---- promotion.promote_symbol: the company-name lookup ----------------------------------

def test_name_lookup_failure_warns_and_promotes_under_the_symbol(monkeypatch, caplog):
    saved: list = []
    monkeypatch.setattr(promotion, "managed_tickers_lock", contextlib.nullcontext)
    monkeypatch.setattr(promotion, "load_managed_tickers", lambda: [])
    monkeypatch.setattr(promotion, "save_managed_tickers", lambda t: saved.append(list(t)))

    def boom(sym):
        raise RuntimeError(SECRET)
    monkeypatch.setattr(promotion, "resolve_company_name", boom)
    with caplog.at_level(logging.WARNING):
        out = promotion.promote_symbol("TCS", "it", "held")
    assert out["status"] == "promoted"
    assert saved and saved[0][0]["name"] == "TCS"             # the same fallback: the symbol
    msgs = _warnings(caplog, promotion.logger.name)
    assert len(msgs) == 1 and "TCS" in msgs[0] and "RuntimeError" in msgs[0]
    assert SECRET not in msgs[0]


# ---- narrator.narrate: the failed-call record itself fails -------------------------------

def test_failed_call_record_failure_warns_and_story_is_the_fallback(monkeypatch, caplog):
    rec = AdviceRecord(date="2026-12-21", user_id="u", symbol="TCS", verdict="HOLD",
                       close=100.0, unrealised_pnl_pct=1.0, stop_pct=12.0, confidence=0.5,
                       rationale_hash="h")
    sig = _signals_stub()
    monkeypatch.setattr(narrator.settings, "ADVISOR_NARRATE", True)
    monkeypatch.setattr(narrative_cache, "get", lambda k: None)

    def llm_down():
        raise ConnectionError("model down")

    def record_down(*a, **k):
        raise OSError(SECRET)
    monkeypatch.setattr(narrator, "get_llm_client", llm_down)
    monkeypatch.setattr(narrator, "record_llm_call", record_down)
    with caplog.at_level(logging.WARNING):
        text = narrator.narrate(rec, sig)
    assert text == narrator.fallback_narrative(rec) + narrator._user_suffix(rec)
    msgs = _warnings(caplog, narrator.logger.name)
    assert any("record" in m and "OSError" in m for m in msgs)
    assert all(SECRET not in m for m in msgs)


# ---- advisor.build_signals: the weights read --------------------------------------------

def test_weights_failure_warns_and_leaves_the_weights_at_their_defaults(tmp_path, monkeypatch, caplog):
    holding = Holding(symbol="TCS", sector="it", qty=10, avg_buy_price=100.0,
                      adj_avg_price=100.0, adj_qty=10, buy_date="2026-06-01")
    portfolio = Portfolio(user_id="u", holdings=[holding], cash_deployable=1000.0)

    def boom(*a, **k):
        raise ZeroDivisionError(SECRET)
    monkeypatch.setattr(sizing, "weights", boom)
    monkeypatch.setattr(advisor.settings, "PREDICTION_DATA_DIR", str(tmp_path))
    vs = VerdictStore("TCS", sector="it")
    with caplog.at_level(logging.WARNING):
        sig = advisor.build_signals(holding, portfolio, date(2026, 12, 21), vs, {}, close=100.0)
    assert sig.position_weight_pct == _signals_stub().position_weight_pct == 0.0
    assert sig.sector_weight_pct == _signals_stub().sector_weight_pct == 0.0   # feeds the sector cap
    msgs = [m for m in _warnings(caplog, advisor.logger.name) if "weight" in m]
    assert len(msgs) == 1 and "TCS" in msgs[0] and "ZeroDivisionError" in msgs[0]
    assert SECRET not in msgs[0]
