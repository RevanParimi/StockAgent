"""FIX-068 (package core/audit): the silent broad handlers now warn.

Each test forces the failure, reads the WARNING (the place, a count and the error's type; never a
value from the bad row) and checks the outcome is the one the handler always gave. A missing price
(`PriceUnavailableError`) is normal and stays quiet.
"""
from __future__ import annotations

import json
import logging
from datetime import date

from backend.shared.schemas.audit import AuditOutcome
from backend.shared.schemas.portfolio import SwitchEvaluation
from core.audit import evidence, metrics, outcomes, report, store as audit_store
from core.audit.outcomes import (
    _load_advice_rows, _load_alert_rows, _switch_excess, grade_advice_lane,
    grade_alert_lane, grade_shelf_lane, grade_switch_lane)
from core.audit.store import AuditOutcomeStore
from core.portfolio.pricing import PriceUnavailableError
from core.portfolio.store import PortfolioStore

SECRET = "s3cr3t-value-7731"          # a value that must never reach a log line


def _warns(caplog, name: str) -> list[str]:
    return [r.getMessage() for r in caplog.records
            if r.levelno == logging.WARNING and r.name == name]


class _Bench:
    def close_on(self, d):
        return 100.0

    def pct_change(self, a, b):
        return 0.0


def _write(path, lines: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


# ---- outcomes: config reads ------------------------------------------------------------

def test_horizons_unreadable_config_warns_and_keeps_default(monkeypatch, caplog):
    monkeypatch.setattr(outcomes, "cfg", lambda *a, **k: 5)          # not iterable
    with caplog.at_level(logging.WARNING):
        assert outcomes._horizons() == outcomes.HORIZONS
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "TypeError" in msgs[0]


def test_bad_horizons_config_warns_once_per_run_not_once_per_row(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(outcomes, "cfg", lambda *a, **k: 5)
    rows = [{"date": "2026-07-01", "symbol": f"S{i}", "close": 1.0} for i in range(6)]
    _write(tmp_path / "primary" / "advice_ledger.jsonl", [json.dumps(r) for r in rows])
    st = AuditOutcomeStore(user_id="primary", base_dir=str(tmp_path))
    with caplog.at_level(logging.WARNING):
        grade_advice_lane(date(2026, 7, 15), "primary", store=st, bench=_Bench(),
                          price_fn=lambda s, d: 1.0, base_dir=str(tmp_path))
    msgs = [m for m in _warns(caplog, outcomes.logger.name) if "audit.horizons_td" in m]
    assert len(msgs) == 1


def test_horizons_good_config_is_quiet(monkeypatch, caplog):
    monkeypatch.setattr(outcomes, "cfg", lambda *a, **k: [5, 15])
    with caplog.at_level(logging.WARNING):
        assert outcomes._horizons() == (5, 15)
    assert _warns(caplog, outcomes.logger.name) == []


def test_ipo_horizons_unreadable_config_warns_and_keeps_default(monkeypatch, caplog):
    from core.ipo.history import HORIZONS_TD
    monkeypatch.setattr(outcomes, "cfg", lambda *a, **k: 5)
    with caplog.at_level(logging.WARNING):
        assert outcomes._ipo_horizons() == HORIZONS_TD
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "TypeError" in msgs[0]


def test_report_cfg_int_unreadable_warns_and_returns_default(monkeypatch, caplog):
    monkeypatch.setattr(report, "cfg", lambda *a, **k: SECRET)       # int("...") fails
    with caplog.at_level(logging.WARNING):
        assert report._cfg_int("audit.some_key", 7) == 7
    msgs = _warns(caplog, report.logger.name)
    assert len(msgs) == 1 and "ValueError" in msgs[0] and "audit.some_key" in msgs[0]
    assert SECRET not in msgs[0]


# ---- corrupt lines: one warning per read, a count, no value ------------------------------

def test_advice_ledger_corrupt_line_warns_once_and_keeps_good_rows(tmp_path, caplog):
    path = tmp_path / "primary" / "advice_ledger.jsonl"
    _write(path, ["{" + SECRET, json.dumps({"date": "2026-07-01"}), "{" + SECRET + "2"])
    with caplog.at_level(logging.WARNING):
        rows = _load_advice_rows("primary", str(tmp_path))
    assert rows == [{"date": "2026-07-01"}]
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and msgs[0].startswith("[audit] 2 advice ledger lines")
    assert "JSONDecodeError" in msgs[0] and SECRET not in msgs[0]


def test_alert_log_corrupt_line_warns_once(tmp_path, caplog):
    log = _write(tmp_path / "alerts_sent.jsonl", ["not json " + SECRET, json.dumps({"kind": "x"}),
                                             "not json 2"])
    with caplog.at_level(logging.WARNING):
        rows = _load_alert_rows(str(log))
    assert rows == [{"kind": "x"}]
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "2 alert log lines" in msgs[0] and SECRET not in msgs[0]


def test_clean_ledger_reads_quietly(tmp_path, caplog):
    path = tmp_path / "primary" / "advice_ledger.jsonl"
    _write(path, [json.dumps({"date": "2026-07-01"})])
    with caplog.at_level(logging.WARNING):
        assert len(_load_advice_rows("primary", str(tmp_path))) == 1
    assert _warns(caplog, outcomes.logger.name) == []


def test_outcome_store_corrupt_line_warns_and_report_still_reads(tmp_path, caplog):
    st = AuditOutcomeStore(user_id="primary", base_dir=str(tmp_path))
    good = AuditOutcome(
        ref="r1", lane="advice", user_id="primary", symbol="MARUTI", verdict="HOLD",
        triggers=[], issued_on="2026-07-01", horizon_td=10, graded_on="2026-07-15",
        entry_close=100.0, exit_close=110.0, return_pct=10.0, bench_entry=100.0,
        bench_exit=101.0, bench_pct=1.0, excess_pct=9.0, correct=True,
        graded_at="2026-07-15T00:00:00Z")
    with open(st.path, "a", encoding="utf-8") as fh:
        fh.write('{"ref": "' + SECRET + '"}\n')                       # missing fields
    st.append(good)
    with open(st.path, "a", encoding="utf-8") as fh:
        fh.write('{"ref": "again"}\n')
    with caplog.at_level(logging.WARNING):
        rows = st.load_raw()
    assert [r.ref for r in rows] == ["r1"]
    msgs = _warns(caplog, audit_store.logger.name)
    assert len(msgs) == 1 and "2 outcome lines" in msgs[0] and "ValidationError" in msgs[0]
    assert SECRET not in msgs[0]


def test_news_availability_corrupt_line_warns_and_good_line_reads(tmp_path, caplog):
    path = _write(tmp_path / "news.jsonl", [
        json.dumps({"symbol": "TCS", "date": "2026-07-01", "news_available": True}),
        "{" + SECRET, json.dumps({"symbol": "X"})])
    with caplog.at_level(logging.WARNING):
        idx = evidence.news_availability_index(str(path))
    assert idx == {("TCS", "2026-07-01"): True}
    msgs = _warns(caplog, evidence.logger.name)
    assert len(msgs) == 1 and "2 news-availability lines" in msgs[0] and SECRET not in msgs[0]


def test_stride_subsample_bad_date_warns_once_and_drops_the_row(caplog):
    base = AuditOutcome(
        ref="r1", lane="advice", user_id="primary", symbol="MARUTI", verdict="HOLD",
        triggers=[], issued_on="2026-07-01", horizon_td=10, graded_on="2026-07-15",
        entry_close=100.0, exit_close=110.0, return_pct=10.0, bench_entry=100.0,
        bench_exit=101.0, bench_pct=1.0, excess_pct=9.0, correct=True,
        graded_at="2026-07-15T00:00:00Z")
    bad = base.model_copy(update={"ref": "r2", "issued_on": SECRET})
    bad2 = base.model_copy(update={"ref": "r3", "issued_on": SECRET + "x"})
    with caplog.at_level(logging.WARNING):
        picked = metrics.stride_subsample([bad, base, bad2], 10)
    assert [r.ref for r in picked] == ["r1"]
    msgs = _warns(caplog, metrics.logger.name)
    assert len(msgs) == 1 and "2 outcome rows" in msgs[0] and "ValueError" in msgs[0]
    assert SECRET not in msgs[0]


# ---- grading lanes -----------------------------------------------------------------------

def test_advice_lane_malformed_row_warns_once_and_is_counted_skipped(tmp_path, caplog):
    _write(tmp_path / "primary" / "advice_ledger.jsonl",
           [json.dumps({"date": SECRET, "symbol": "X", "close": 1.0}),
            json.dumps({"date": SECRET + "2", "symbol": "Y", "close": 1.0})])
    st = AuditOutcomeStore(user_id="primary", base_dir=str(tmp_path))
    with caplog.at_level(logging.WARNING):
        out = grade_advice_lane(date(2026, 7, 15), "primary", store=st, bench=_Bench(),
                                price_fn=lambda s, d: 1.0, base_dir=str(tmp_path))
    assert out == {"graded": 0, "skipped_unpriceable": 2, "already_present": 0, "no_basis": 0}
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "2 advice ledger rows" in msgs[0] and SECRET not in msgs[0]


def _alert_row(**kw):
    row = {"date": "2026-07-01", "kind": "advisor_exit", "symbol": "MARUTI",
           "advice_ref": "ref1", "user_id": "primary"}
    row.update(kw)
    return row


def test_alert_lane_malformed_row_warns_once(tmp_path, caplog):
    log = _write(tmp_path / "alerts_sent.jsonl", [json.dumps(_alert_row(date=SECRET)),
                                             json.dumps(_alert_row(date=SECRET + "2",
                                                                   advice_ref="ref2"))])
    st = AuditOutcomeStore(user_id="primary", base_dir=str(tmp_path))
    with caplog.at_level(logging.WARNING):
        out = grade_alert_lane(date(2026, 7, 15), "primary", store=st, bench=_Bench(),
                               price_fn=lambda s, d: 1.0, base_dir=str(tmp_path),
                               sent_log=str(log))
    assert out["skipped_unpriceable"] == 2 and out["graded"] == 0
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "2 alert log rows" in msgs[0] and SECRET not in msgs[0]


def _alert_run(tmp_path, price_fn):
    log = _write(tmp_path / "alerts_sent.jsonl", [json.dumps(_alert_row())])
    st = AuditOutcomeStore(user_id="primary", base_dir=str(tmp_path))
    return grade_alert_lane(date(2026, 7, 15), "primary", store=st, bench=_Bench(),
                            price_fn=price_fn, base_dir=str(tmp_path), sent_log=str(log))


def test_alert_lane_entry_close_failure_warns_with_type_and_skips(tmp_path, caplog):
    def boom(symbol, on):
        raise RuntimeError(SECRET)
    with caplog.at_level(logging.WARNING):
        out = _alert_run(tmp_path, boom)
    assert out["graded"] == 0 and out["skipped_unpriceable"] == 1     # one matured horizon
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "RuntimeError" in msgs[0] and "MARUTI" in msgs[0]
    assert not any(SECRET in m for m in msgs)


def test_alert_lane_missing_close_is_normal_and_quiet(tmp_path, caplog):
    def none(symbol, on):
        raise PriceUnavailableError("no close")
    with caplog.at_level(logging.WARNING):
        out = _alert_run(tmp_path, none)
    assert out["graded"] == 0 and out["skipped_unpriceable"] == 1
    assert _warns(caplog, outcomes.logger.name) == []


def test_switch_excess_pricing_bug_warns_and_gives_none(caplog):
    def boom(symbol, on):
        raise RuntimeError(SECRET)
    with caplog.at_level(logging.WARNING):
        got = _switch_excess({"switch_candidate": "NEW"}, date(2026, 7, 1), date(2026, 7, 15),
                             0.0, boom)
    assert got is None
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "NEW" in msgs[0] and "RuntimeError" in msgs[0]
    assert SECRET not in msgs[0]


def test_switch_excess_never_raises_when_the_pricing_module_cannot_load(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "core.portfolio.pricing", None)   # an import would fail

    def boom(symbol, on):
        raise RuntimeError("x")
    assert _switch_excess({"switch_candidate": "NEW"}, date(2026, 7, 1), date(2026, 7, 15),
                          0.0, boom) is None


def test_switch_excess_missing_close_is_quiet(caplog):
    def none(symbol, on):
        raise PriceUnavailableError("no close")
    with caplog.at_level(logging.WARNING):
        assert _switch_excess({"switch_candidate": "NEW"}, date(2026, 7, 1), date(2026, 7, 15),
                              0.0, none) is None
    assert _warns(caplog, outcomes.logger.name) == []


def test_shelf_file_unreadable_warns_and_grades_nothing(tmp_path, caplog):
    shelf = tmp_path / "shelf.json"
    shelf.write_text("{" + SECRET, encoding="utf-8")
    st = AuditOutcomeStore(user_id="primary", base_dir=str(tmp_path))
    with caplog.at_level(logging.WARNING):
        out = grade_shelf_lane(date(2026, 7, 15), "primary", store=st, bench=_Bench(),
                               price_fn=lambda s, d: 1.0, base_dir=str(tmp_path),
                               shelf_path=str(shelf))
    assert out == {"graded": 0, "skipped_unpriceable": 0, "already_present": 0, "no_basis": 0}
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "JSONDecodeError" in msgs[0] and SECRET not in msgs[0]


def test_shelf_bad_idea_warns_once_and_counts_skipped(tmp_path, caplog):
    shelf = tmp_path / "shelf.json"
    shelf.write_text(json.dumps({"ideas": [
        {"symbol": "X", "added": SECRET, "close_at_add": 1.0},
        {"symbol": "Y", "added": SECRET + "2", "close_at_add": 1.0}]}), encoding="utf-8")
    st = AuditOutcomeStore(user_id="primary", base_dir=str(tmp_path))
    with caplog.at_level(logging.WARNING):
        out = grade_shelf_lane(date(2026, 7, 15), "primary", store=st, bench=_Bench(),
                               price_fn=lambda s, d: 1.0, base_dir=str(tmp_path),
                               shelf_path=str(shelf))
    assert out["skipped_unpriceable"] == 2 and out["graded"] == 0
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "2 shelf ideas" in msgs[0] and SECRET not in msgs[0]


def test_switch_lane_bad_date_warns_once_and_counts_skipped(tmp_path, caplog):
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    store.append_switch_evaluations([SwitchEvaluation(
        date=SECRET + str(i), user_id="u1", origin="OLD", origin_close=100.0,
        candidate=f"NEW{i}", candidate_close=200.0, decision="rejected", reason="not_best")
        for i in range(2)])
    with caplog.at_level(logging.WARNING):
        out = grade_switch_lane(date(2027, 1, 1), "u1", bench=_Bench(),
                                base_dir=str(tmp_path), price_fn=lambda s, d: 100.0)
    assert out["graded"] == 0 and out["skipped_unpriceable"] == 2
    msgs = _warns(caplog, outcomes.logger.name)
    assert len(msgs) == 1 and "2 switch evaluation rows" in msgs[0] and SECRET not in msgs[0]
