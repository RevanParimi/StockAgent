"""FIX-068 (package core/ipo): six handlers that swallowed any error in silence now warn.

Each test forces the failure, reads the WARNING (it names the place and the error's type, never the
value that failed) and checks the outcome is the one the handler always returned. A corrupt row in a
store warns once a read with a count, not once a row.
"""
from __future__ import annotations

import json
import logging

import pytest

from core.ipo import extract as extract_mod
from core.ipo import history, narrate, outcomes, signals, verdicts
from core.ipo.extract import extract_document
from core.ipo.history import IpoHistoryStore, IpoRecord
from core.ipo.signals import IpoSignalSnapshot, IpoSignalStore
from core.ipo.verdicts import IpoVerdictStore
from tests.unit.ipo.test_ipo_extract import CAPS, FakeClient, _doc
from tests.unit.ipo.test_ipo_narrate import DeadClient
from tests.unit.ipo.test_ipo_verdicts_store import _hype, _sub, _verdict
from tests.unit.test_ipo_backfill import _tape

SECRET = "s3cr3t-value-7731"          # a value that must never reach a log line


def _warnings(caplog, logger_name: str, needle: str = "") -> list[str]:
    return [r.getMessage() for r in caplog.records
            if r.levelno == logging.WARNING and r.name == logger_name and needle in r.getMessage()]


def _boom(*_a, **_k):
    raise ValueError(SECRET)


# ---- extract_document: the call record after a failed call -----------------------------

def test_extract_failed_call_record_warns_and_still_returns_none(monkeypatch, caplog):
    import services.clients.llm_client as llm
    monkeypatch.setattr(llm, "record_llm_call", _boom)
    client = FakeClient("", raise_exc=RuntimeError("openrouter 502"))
    with caplog.at_level(logging.WARNING):
        got = extract_document(_doc(), "Test Co", "T", client=client, model="m", caps=CAPS)
    assert got is None
    lines = _warnings(caplog, extract_mod.logger.name, "call record")
    assert len(lines) == 1 and "ValueError" in lines[0] and SECRET not in lines[0]


# ---- _llm_narration: the same ----------------------------------------------------------

def test_narration_failed_call_record_warns_and_returns_the_reason(monkeypatch, caplog):
    import services.clients.llm_client as llm
    monkeypatch.setattr(llm, "record_llm_call", _boom)
    facts = {"company": "X", "symbol": "XYZ", "close_date": "2026-09-24"}
    with caplog.at_level(logging.WARNING):
        body, model, reason = narrate._llm_narration(facts, client=DeadClient(), model="m")
    assert body == "" and model == "m" and reason.startswith("llm error")
    lines = _warnings(caplog, narrate.logger.name, "call record")
    assert len(lines) == 1 and "ValueError" in lines[0] and SECRET not in lines[0]


# ---- compute_outcomes: the benchmark read ----------------------------------------------

def test_outcomes_benchmark_failure_warns_once_and_leaves_excess_absent(caplog):
    sessions = outcomes.symbol_sessions(_tape("NEWCO", [220.0] * 30), "NEWCO")

    def bad_index(_a, _b):
        raise KeyError(SECRET)

    with caplog.at_level(logging.WARNING):
        out, excess, n = outcomes.compute_outcomes(sessions, issue_price=200.0, index_pct=bad_index)
    assert out["1"] == out["5"] == out["21"] == 10.0 and "63" not in out and excess == {} and n == 30
    lines = _warnings(caplog, outcomes.logger.name)
    assert len(lines) == 1 and "KeyError" in lines[0] and SECRET not in lines[0]
    assert "3 horizon" in lines[0]              # the count of horizons without a benchmark


def test_outcomes_some_horizons_without_a_benchmark_keep_the_others(caplog):
    sessions = outcomes.symbol_sessions(_tape("NEWCO", [220.0] * 30), "NEWCO")
    first = str(sessions["date"].iloc[0])

    def partly(_a, b):
        if b == str(sessions["date"].iloc[0]):          # the 1-session horizon has a benchmark
            return 4.0
        raise KeyError(SECRET)

    with caplog.at_level(logging.WARNING):
        _o, excess, _n = outcomes.compute_outcomes(sessions, issue_price=200.0, index_pct=partly)
    assert excess == {"1": 6.0} and first
    lines = _warnings(caplog, outcomes.logger.name)
    assert len(lines) == 1 and "2 horizon" in lines[0]


def test_outcomes_good_benchmark_is_quiet(caplog):
    sessions = outcomes.symbol_sessions(_tape("NEWCO", [220.0] * 5), "NEWCO")
    with caplog.at_level(logging.WARNING):
        _o, excess, _n = outcomes.compute_outcomes(sessions, issue_price=200.0,
                                                   index_pct=lambda a, b: 4.0)
    assert excess["5"] == 6.0 and _warnings(caplog, outcomes.logger.name) == []


# ---- the three stores' _read_rows -------------------------------------------------------

def _snap(symbol, at):
    return IpoSignalSnapshot(symbol=symbol, captured_at=at, state="open",
                             issue_start="2026-09-22", issue_end="2026-09-24",
                             combined={"total": 2.0}, cutoff_share=0.3)


def _spoil(path, bad_lines):
    """Put bad lines between the good ones already written: good, bad, good, bad."""
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join([lines[0], bad_lines[0], lines[1], bad_lines[1]]) + "\n",
                    encoding="utf-8")


# One well-formed row with a bad field (pydantic's error text carries the value) and one that is not JSON.
BAD_HISTORY = ['{"symbol": "AAA", "total_x": "' + SECRET + '"}', "not json " + SECRET]
BAD_SIGNALS = ['{"symbol": "AAA", "captured_at": "x", "combined": "' + SECRET + '"}', "not json " + SECRET]
BAD_VERDICTS = ['{"verdict": "' + SECRET + '"}', "not json " + SECRET]


def test_history_corrupt_rows_warn_once_with_a_count_and_the_good_rows_stay(tmp_path, caplog):
    store = IpoHistoryStore(base_dir=str(tmp_path))
    store.append(IpoRecord(symbol="AAA"))
    store.append(IpoRecord(symbol="BBB"))
    _spoil(store.path, BAD_HISTORY)
    with caplog.at_level(logging.WARNING):
        rows, n_lines = store._read_rows()
    assert [r.symbol for r in rows] == ["AAA", "BBB"] and n_lines == 4
    lines = _warnings(caplog, history.logger.name)
    assert len(lines) == 1 and "2" in lines[0] and SECRET not in lines[0] and "ValidationError" in lines[0]


def test_signals_corrupt_rows_warn_once_with_a_count_and_the_good_rows_stay(tmp_path, caplog):
    store = IpoSignalStore(base_dir=str(tmp_path))
    store.append(_snap("AAA", "2026-09-23T08:00:00+00:00"))
    store.append(_snap("BBB", "2026-09-23T09:00:00+00:00"))
    _spoil(store.path, BAD_SIGNALS)
    with caplog.at_level(logging.WARNING):
        rows, n_lines = store._read_rows()
    assert [r.symbol for r in rows] == ["AAA", "BBB"] and n_lines == 4
    lines = _warnings(caplog, signals.logger.name)
    assert len(lines) == 1 and "2" in lines[0] and SECRET not in lines[0] and "ValidationError" in lines[0]


def test_verdicts_corrupt_rows_warn_once_with_a_count_and_the_good_rows_stay(tmp_path, caplog):
    store = IpoVerdictStore(base_dir=str(tmp_path))
    store.append(_verdict(symbol="AAA"), _hype(), _sub())
    store.append(_verdict(symbol="BBB"), _hype(), _sub())
    _spoil(store.path, BAD_VERDICTS)
    with caplog.at_level(logging.WARNING):
        rows, n_lines = store._read_rows()
    assert [r.key[0] for r in rows] == ["AAA", "BBB"] and n_lines == 4
    lines = _warnings(caplog, verdicts.logger.name)
    assert len(lines) == 1 and "2" in lines[0] and SECRET not in lines[0] and "ValidationError" in lines[0]


@pytest.mark.parametrize("which", ["history", "signals", "verdicts"])
def test_clean_and_missing_files_are_quiet(tmp_path, caplog, which):
    store = {"history": IpoHistoryStore, "signals": IpoSignalStore,
             "verdicts": IpoVerdictStore}[which](base_dir=str(tmp_path))
    with caplog.at_level(logging.WARNING):
        assert store._read_rows() == ([], 0)                 # no file: normal on a fresh start
        store.path.write_text("\n\n", encoding="utf-8")      # blank lines are not corrupt rows
        assert store._read_rows() == ([], 0)
    assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []
