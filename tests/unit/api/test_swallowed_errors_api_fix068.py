"""FIX-068 (package services/api, part 4: auth, log_buffer, analytics, server): nine handlers
that swallowed any error in silence now warn, or say why they must not.

Each test forces the failure, reads the WARNING (the place and the error's type, never the
value that failed) and checks the outcome is the one the handler always returned. A loop over
rows warns once a call with a count, not once a row.
"""
from __future__ import annotations

import asyncio
import logging
import types

import pytest

from services.api import auth, log_buffer, server
from services.api.routes import analytics

SECRET = "s3cr3t-value-7731"          # a value that must never reach a log line


def _warnings(caplog, logger_name: str, needle: str = "") -> list[str]:
    return [r.getMessage() for r in caplog.records
            if r.levelno == logging.WARNING and r.name == logger_name and needle in r.getMessage()]


def _no_secret(caplog) -> None:
    """No record at all, of any logger or level, carries the failing value."""
    assert all(SECRET not in r.getMessage() for r in caplog.records)


def _boom(*_a, **_k):
    raise ValueError(SECRET)


# ---- auth._attribute_telemetry ---------------------------------------------------------

def test_attribute_telemetry_failure_warns_and_never_raises(monkeypatch, caplog):
    from services.data.stores import atlas_store
    monkeypatch.setattr(atlas_store, "enabled", _boom)
    with caplog.at_level(logging.WARNING):
        assert auth._attribute_telemetry("u_1") is None
    lines = _warnings(caplog, auth.logger.name, "_attribute_telemetry")
    assert len(lines) == 1 and "ValueError" in lines[0] and SECRET not in lines[0]
    _no_secret(caplog)


def test_attribute_telemetry_quiet_when_atlas_is_off(monkeypatch, caplog):
    from services.data.stores import atlas_store
    monkeypatch.setattr(atlas_store, "enabled", lambda: False)
    with caplog.at_level(logging.WARNING):
        auth._attribute_telemetry("u_1")
    assert not _warnings(caplog, auth.logger.name)


# ---- log_buffer.load_managed_tickers: the settings seed --------------------------------

def test_managed_tickers_seed_failure_warns_and_uses_the_builtin_seed(monkeypatch, tmp_path, caplog):
    import core.config as cfg

    class _Bad:
        @property
        def SCHEDULER_TICKERS(self):
            raise ValueError(SECRET)

    monkeypatch.setattr(log_buffer, "_MANAGED_TICKERS_PATH", tmp_path / "managed.json")
    monkeypatch.setattr(log_buffer, "save_managed_tickers", lambda rows: None)
    monkeypatch.setattr(cfg, "settings", _Bad())
    with caplog.at_level(logging.WARNING):
        rows = log_buffer.load_managed_tickers()
    assert [r["sym"] for r in rows] == ["MARUTI", "TATAMOTORS", "M&M", "HEROMOTOCO", "BAJAJ-AUTO"]
    lines = _warnings(caplog, log_buffer._log.name, "swallowed")
    assert len(lines) == 1 and "ValueError" in lines[0] and SECRET not in lines[0]
    _no_secret(caplog)


def test_managed_tickers_good_settings_stay_quiet(monkeypatch, tmp_path, caplog):
    import core.config as cfg
    monkeypatch.setattr(log_buffer, "_MANAGED_TICKERS_PATH", tmp_path / "managed.json")
    monkeypatch.setattr(log_buffer, "save_managed_tickers", lambda rows: None)
    monkeypatch.setattr(cfg, "settings", types.SimpleNamespace(SCHEDULER_TICKERS=["AAA"]))
    with caplog.at_level(logging.WARNING):
        rows = log_buffer.load_managed_tickers()
    assert [r["sym"] for r in rows] == ["AAA"]
    assert not _warnings(caplog, log_buffer._log.name, "swallowed")


# ---- log_buffer.RingBufferHandler.emit: a log handler must not log ---------------------

def test_emit_never_raises_and_never_logs_from_inside_the_handler(monkeypatch):
    """A handler that logs from its own `emit` re-enters itself (the buffer sits on the root
    logger), so these two swallows stay silent on purpose, with the reason on the line."""
    h = log_buffer.RingBufferHandler()
    monkeypatch.setattr(log_buffer, "_make_entry", _boom)
    seen: list[logging.LogRecord] = []
    probe = logging.Handler()
    probe.emit = seen.append  # type: ignore[assignment]
    root = logging.getLogger()
    root.addHandler(probe)
    try:
        h.emit(logging.LogRecord("x", logging.INFO, __file__, 1, "msg", None, None))
    finally:
        root.removeHandler(probe)
    assert seen == []


def test_emit_drops_a_subscriber_whose_queue_breaks(monkeypatch):
    class _BadQueue:
        def put_nowait(self, _):
            raise ValueError(SECRET)

    bad = _BadQueue()
    monkeypatch.setattr(log_buffer, "_SUBSCRIBERS", [bad])
    h = log_buffer.RingBufferHandler()
    h.emit(logging.LogRecord("x", logging.INFO, __file__, 1, "msg", None, None))
    assert bad not in log_buffer._SUBSCRIBERS


# ---- analytics._try_import_score_store -------------------------------------------------

def test_score_store_open_failure_warns_and_returns_none(monkeypatch, caplog):
    from services.data.stores import score_store
    monkeypatch.setattr(score_store, "ScoreStore", _boom)
    with caplog.at_level(logging.WARNING):
        assert analytics._try_import_score_store() is None
    lines = _warnings(caplog, analytics.logger.name, "_try_import_score_store")
    assert len(lines) == 1 and "ValueError" in lines[0] and SECRET not in lines[0]
    _no_secret(caplog)


# ---- analytics._build_score_index: one warning a call, not a row -----------------------

def test_score_index_history_failures_warn_once_with_a_count_and_fall_back(monkeypatch, caplog):
    from services.api.routes import ui_data
    rows = [{"ticker": t, "final_score": 1.0} for t in ("AAA", "BBB", "CCC")]

    class _Store:
        def get_all_latest(self):
            return rows

        def get_history(self, ticker, limit=90):
            if ticker in ("AAA", "CCC"):
                raise ValueError(SECRET)
            return [{"ticker": ticker, "final_score": 2.0}]

    monkeypatch.setattr(analytics, "_try_import_score_store", lambda: _Store())
    monkeypatch.setattr(ui_data, "_only_visible", lambda r, _s: r)
    monkeypatch.setattr(ui_data, "_shared_symbols", lambda: set())
    with caplog.at_level(logging.WARNING):
        index = analytics._build_score_index()
    assert index["AAA"] == [rows[0]] and index["CCC"] == [rows[2]]       # fell back to the latest row
    assert index["BBB"] == [{"ticker": "BBB", "final_score": 2.0}]       # the good one kept
    lines = _warnings(caplog, analytics.logger.name, "_build_score_index")
    assert len(lines) == 1 and "2 failed" in lines[0] and "ValueError" in lines[0]
    _no_secret(caplog)


def test_score_index_clean_history_stays_quiet(monkeypatch, caplog):
    from services.api.routes import ui_data

    class _Store:
        def get_all_latest(self):
            return [{"ticker": "AAA"}]

        def get_history(self, ticker, limit=90):
            return [{"ticker": ticker}]

    monkeypatch.setattr(analytics, "_try_import_score_store", lambda: _Store())
    monkeypatch.setattr(ui_data, "_only_visible", lambda r, _s: r)
    monkeypatch.setattr(ui_data, "_shared_symbols", lambda: set())
    with caplog.at_level(logging.WARNING):
        analytics._build_score_index()
    assert not _warnings(caplog, analytics.logger.name)


# ---- analytics.sector_comparison: the RL accuracy loop ---------------------------------

def test_sector_comparison_rl_failures_warn_once_and_the_good_stock_still_counts(monkeypatch, caplog):
    from services.api.routes import ui_data
    good = types.SimpleNamespace(agent_accuracy={"a": types.SimpleNamespace(direction_hits=3, total=4)})

    class _PS:
        def __init__(self, ticker, sector):
            self.ticker = ticker

        def load_weight_memory(self):
            if self.ticker in ("AAA", "CCC"):
                raise ValueError(SECRET)
            return good

    class _Store:
        def get_all_latest(self):
            return [{"ticker": "BBB", "final_score": 0.6, "verdict": "BUY"}]

    monkeypatch.setattr(analytics, "_try_import_score_store", lambda: _Store())
    monkeypatch.setattr(ui_data, "_only_visible", lambda r, _s: r)
    monkeypatch.setattr(ui_data, "_shared_symbols", lambda: set())
    monkeypatch.setattr("backend.sectors.detect_sector", lambda t: "auto")
    monkeypatch.setattr(analytics, "_try_import_prediction_store", lambda: _PS)
    monkeypatch.setattr(analytics, "_list_rl_tickers",
                        lambda: [("AAA", "auto"), ("BBB", "auto"), ("CCC", "auto")])
    with caplog.at_level(logging.WARNING):
        out = asyncio.run(analytics.sector_comparison())
    assert [x["sector"] for x in out["sectors"]] == ["auto"]
    assert out["sectors"][0]["rl_direction_accuracy"] == 0.75      # the good stock's 3 of 4 kept
    lines = _warnings(caplog, analytics.logger.name, "sector_comparison")
    assert len(lines) == 1 and "2 failed" in lines[0] and "ValueError" in lines[0]
    _no_secret(caplog)


# ---- server._load_self_heal_checkpoint -------------------------------------------------

def test_self_heal_checkpoint_corrupt_file_warns_and_starts_again(monkeypatch, tmp_path, caplog):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "self_heal_checkpoint_c1.json").write_text(
        '{"completed": ["' + SECRET, encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        assert server._load_self_heal_checkpoint("c1") == set()
    lines = _warnings(caplog, server.logger.name, "_load_self_heal_checkpoint")
    assert len(lines) == 1 and "JSONDecodeError" in lines[0] and SECRET not in lines[0]
    _no_secret(caplog)


def test_self_heal_checkpoint_missing_or_good_file_stays_quiet(monkeypatch, tmp_path, caplog):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "self_heal_checkpoint_c2.json").write_text(
        '{"completed": ["AAA", "BBB"]}', encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        assert server._load_self_heal_checkpoint("c1") == set()          # no file: normal
        assert server._load_self_heal_checkpoint("c2") == {"AAA", "BBB"}
    assert not _warnings(caplog, server.logger.name)


# ---- server.lifespan: the outbox drainer's stop ----------------------------------------

def test_shutdown_outbox_stop_failure_warns_and_shutdown_completes(monkeypatch, caplog):
    import core.delivery.outbox as outbox
    monkeypatch.setattr("services.api.auth.assert_sign_in_posture", lambda: None)
    for name in ("_log_volume_check", "_log_api_usage_check", "_log_run_history_check",
                 "_log_lens_check", "_ensure_calendar_file"):
        monkeypatch.setattr(server, name, lambda: None)
    monkeypatch.setattr(server, "_acquire_singleton_lock", lambda: False)
    monkeypatch.setattr(server, "_scheduler_instance", None)
    monkeypatch.setattr(outbox, "stop_outbox_drainer", _boom)

    async def _run():
        async with server.lifespan(server.app):
            pass

    with caplog.at_level(logging.INFO):
        asyncio.run(_run())
    lines = _warnings(caplog, server.logger.name, "outbox")
    assert len(lines) == 1 and "ValueError" in lines[0] and SECRET not in lines[0]
    _no_secret(caplog)
    assert any("Clean shutdown complete" in r.getMessage() for r in caplog.records)
