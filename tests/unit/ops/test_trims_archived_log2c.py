"""LOG-2 step C1: what a trim drops is kept (owner, 29 Nov 2026: "lets make sure we
are not deleting any logs or data").

A trim rewrites a record file with less in it. Each rule is stated from outside the
code:

- what a reader reads after the rewrite is exactly what it read before step C;
- what the rewrite drops is in its archive file, and the live file plus the archive
  hold everything the file held;
- when the archive cannot be written, the file is left as it was;
- a file that cannot be read is moved into the archive folder, never written over;
- an archive that names an account is erased with the account;
- archives sit outside the folders the readers walk.
"""
from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

import core.portfolio.retention as retention
from core.config import settings
from services.data.stores import record_archive


def _jsonl(path: Path) -> list:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def _block(folder: Path) -> None:
    """Make `folder` impossible to create, as a full or broken disk would: a file
    already holds its name."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    folder.write_text("not a folder", "utf-8")


# -- the comparison and the append ----------------------------------------------------

def _leaves(value, out: Counter, prefix=""):
    """Every scalar of a JSON value with the path of keys above it (list positions
    left out), counted: what "holding a value" means for the round-trip rule."""
    if isinstance(value, dict):
        for k, v in value.items():
            _leaves(v, out, f"{prefix}/{k}")
    elif isinstance(value, list):
        for v in value:
            _leaves(v, out, prefix)
    elif value not in (None, ""):
        out[(prefix, json.dumps(value, sort_keys=True))] += 1


@pytest.mark.parametrize("old, new", [
    ({"a": [1, 2, 3], "b": "x"}, {"a": [2, 3, 4], "b": "y"}),
    ({"obs": [{"d": 1}, {"d": 2}, {"d": 2}]}, {"obs": [{"d": 2}]}),
    ({"q": [{"q": "why", "answer": ""}]}, {"q": [{"q": "why", "answer": "because"}]}),
    ({"m": {"pe": [{"date": "1"}, {"date": "2"}], "roe": [{"date": "3"}]}},
     {"m": {"pe": [{"date": "2"}, {"date": "4"}]}}),
    ({"thesis": "old", "since": "2026-01-01"}, {"thesis": "new", "since": "2026-02-01"}),
])
def test_the_live_file_and_what_was_dropped_hold_every_value_the_file_held(old, new):
    gone = record_archive.dropped(old, new)
    held, now = Counter(), Counter()
    _leaves(old, held)
    _leaves(new, now)
    _leaves(gone, now)
    assert not held - now          # nothing old is in neither


def test_nothing_is_dropped_when_only_things_are_added():
    old = {"obs": [{"d": 1}], "thesis": "t", "ev": {"L1": ["a"]}}
    new = {"obs": [{"d": 1}, {"d": 2}], "thesis": "t", "ev": {"L1": ["a", "b"]}, "x": 1}
    assert record_archive.dropped(old, new) is None


def test_empty_values_hold_nothing_to_keep():
    assert record_archive.dropped({"a": "", "b": [], "c": None, "d": {}}, {}) is None


def test_a_half_written_last_line_is_ended_before_the_next_record(tmp_path):
    archive = tmp_path / "a.jsonl"
    archive.write_bytes(b'{"n": 1}\n{"n": 2')          # a crash mid-append
    record_archive.append_lines(archive, ['{"n": 3}'])
    assert archive.read_text("utf-8").splitlines() == ['{"n": 1}', '{"n": 2', '{"n": 3}']


def test_a_record_with_a_line_break_is_refused(tmp_path):
    with pytest.raises(ValueError):
        record_archive.append_lines(tmp_path / "a.jsonl", ["one\ntwo"])
    assert not (tmp_path / "a.jsonl").exists()


# -- value history (a ledger, per account) --------------------------------------------

def _point(i, capital=100_000):
    return json.dumps({"date": f"2026-01-{i:02d}", "total_equity": 100_000 + i,
                       "capital_in": capital})


@pytest.fixture()
def accounts(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "portfolio"),
                        raising=False)
    monkeypatch.setattr(retention, "_value_history_cap", lambda: 3)
    folder = tmp_path / "portfolio" / "u_1"
    folder.mkdir(parents=True)
    return folder


def test_value_history_keeps_every_line_it_trims_and_shows_the_same(accounts):
    lines = [_point(1), "not json", _point(2), _point(3, capital=150_000), _point(4, 150_000),
             "", _point(5, 150_000), _point(6, 150_000), _point(7, 150_000)]
    vh = accounts / "value_history.jsonl"
    vh.write_text("\n".join(lines) + "\n", "utf-8")
    expected_live = retention._kept_value_lines(lines, 3)

    assert retention._prune_value_history() == 1

    live = vh.read_text("utf-8").splitlines()
    kept = (accounts / "archive" / "value_history.jsonl").read_text("utf-8").splitlines()
    assert live == expected_live
    assert live == [_point(1), _point(3, 150_000), _point(5, 150_000), _point(6, 150_000),
                    _point(7, 150_000)]        # the deposit points and the newest 3
    assert kept == ["not json", _point(2), _point(4, 150_000)]
    assert sorted(live + kept) == sorted(line for line in lines if line.strip())


def test_a_second_trim_adds_only_what_it_drops_and_never_trims_the_archive(accounts):
    vh = accounts / "value_history.jsonl"
    vh.write_text("\n".join(_point(i) for i in range(1, 6)) + "\n", "utf-8")
    retention._prune_value_history()
    with vh.open("a", encoding="utf-8") as fh:
        fh.write(_point(6) + "\n")
    retention._prune_value_history()
    kept = (accounts / "archive" / "value_history.jsonl").read_text("utf-8").splitlines()
    assert kept == [_point(2), _point(3)]          # the first (deposit) point always stays
    assert vh.read_text("utf-8").splitlines() == [_point(1), _point(4), _point(5), _point(6)]


def test_when_the_value_history_archive_fails_the_file_is_left_whole(accounts, caplog):
    vh = accounts / "value_history.jsonl"
    text = "\n".join(_point(i) for i in range(1, 9)) + "\n"
    vh.write_text(text, "utf-8")
    _block(accounts / "archive")

    with caplog.at_level(logging.WARNING):
        assert retention._prune_value_history() == 0
    assert vh.read_text("utf-8") == text
    assert "value_history trim failed" in caplog.text


# -- the IPO ledgers --------------------------------------------------------------------

def _ipo_snap(symbol, captured_at):
    from core.ipo.signals import IpoSignalSnapshot
    return IpoSignalSnapshot(symbol=symbol, captured_at=captured_at, state="closed",
                             combined={"total": 1.5})


def test_pruned_ipo_snapshots_are_kept_and_the_ledger_reads_the_same(tmp_path):
    from core.ipo.signals import IpoSignalStore
    now = datetime(2026, 11, 30, tzinfo=timezone.utc)
    store = IpoSignalStore(base_dir=str(tmp_path / "data" / "ipo"))
    old = _ipo_snap("OLD", (now - timedelta(days=500)).isoformat())
    new = _ipo_snap("NEW", (now - timedelta(days=10)).isoformat())
    store.append(old)
    store.append(new)

    assert store.prune(older_than_days=400, now=now) == 1
    assert [r.symbol for r in store.load_all()] == ["NEW"]
    assert store.archive_path == tmp_path / "data" / "archive" / "ipo" / "ipo_signals.jsonl"
    assert _jsonl(store.archive_path) == [json.loads(old.model_dump_json())]


def test_when_the_ipo_archive_fails_no_snapshot_is_pruned(tmp_path):
    from core.ipo.signals import IpoSignalStore
    now = datetime(2026, 11, 30, tzinfo=timezone.utc)
    store = IpoSignalStore(base_dir=str(tmp_path / "data" / "ipo"))
    store.append(_ipo_snap("OLD", (now - timedelta(days=500)).isoformat()))
    before = store.path.read_text("utf-8")
    _block(store.archive_path.parent)

    with pytest.raises(OSError):
        store.prune(older_than_days=400, now=now)
    assert store.path.read_text("utf-8") == before


def test_pruned_ipo_verdicts_are_kept(tmp_path):
    from core.ipo.verdict import IpoVerdict
    from core.ipo.verdicts import IpoVerdictStore
    now = datetime(2026, 11, 30, tzinfo=timezone.utc)
    store = IpoVerdictStore(base_dir=str(tmp_path / "data" / "ipo"))
    store.append(IpoVerdict(symbol="OLD", close_date="2023-01-10", demand=50.0),
                 written_at=(now - timedelta(days=1300)).isoformat())
    store.append(IpoVerdict(symbol="NEW", close_date="2026-11-20", demand=60.0),
                 written_at=(now - timedelta(days=10)).isoformat())

    assert store.prune(1200, now=now) == 1
    assert [r.verdict.symbol for r in store.load_all()] == ["NEW"]
    assert [row["verdict"]["symbol"] for row in _jsonl(store.archive_path)] == ["OLD"]


# -- the sent-alerts log (names accounts) ------------------------------------------------

def _alert(n, user="u_1"):
    return json.dumps({"kind": "shelf_add", "date": f"d{n}", "symbol": "TCS",
                       "message": "m", "user_id": user, "delivered": True})


def test_the_sent_log_keeps_what_its_rotation_cuts_and_dedupes_the_same(tmp_path, monkeypatch):
    from core.delivery import alerts
    monkeypatch.setattr(alerts, "_ROTATE_AT_LINES", 6)
    monkeypatch.setattr(alerts, "_ROTATE_KEEP", 3)
    log = tmp_path / "data" / "delivery" / "alerts_sent.jsonl"
    log.parent.mkdir(parents=True)
    lines = [_alert(n) for n in range(8)]
    log.write_text("\n".join(lines) + "\n", "utf-8")
    seen_before = alerts._seen_keys(log, tail=3)

    alerts._rotate_sent_log(log)

    archive = tmp_path / "data" / "archive" / "delivery" / "alerts_sent.jsonl"
    assert log.read_text("utf-8").splitlines() == lines[-3:]
    assert archive.read_text("utf-8").splitlines() == lines[:-3]
    assert alerts._seen_keys(log, tail=3) == seen_before


def test_when_the_sent_log_archive_fails_the_log_is_not_cut(tmp_path, monkeypatch):
    from core.delivery import alerts
    monkeypatch.setattr(alerts, "_ROTATE_AT_LINES", 6)
    monkeypatch.setattr(alerts, "_ROTATE_KEEP", 3)          # a real cut, were it allowed
    log = tmp_path / "data" / "delivery" / "alerts_sent.jsonl"
    log.parent.mkdir(parents=True)
    text = "\n".join(_alert(n) for n in range(8)) + "\n"
    log.write_text(text, "utf-8")
    _block(tmp_path / "data" / "archive" / "delivery")

    alerts._rotate_sent_log(log)
    assert log.read_text("utf-8") == text


def test_erasing_an_account_removes_its_alert_lines_from_the_log_and_the_archive(tmp_path):
    from core.delivery import alerts
    log = tmp_path / "data" / "delivery" / "alerts_sent.jsonl"
    archive = tmp_path / "data" / "archive" / "delivery" / "alerts_sent.jsonl"
    log.parent.mkdir(parents=True)
    archive.parent.mkdir(parents=True)
    log.write_text("\n".join([_alert(1, "u_1"), _alert(2, "u_2"), "torn line",
                              _alert(3, "")]) + "\n", "utf-8")
    archive.write_text("\n".join([_alert(0, "u_1"), _alert(0, "u_2")]) + "\n", "utf-8")

    assert alerts.erase_user("u_1", sent_log=str(log)) == 2
    assert log.read_text("utf-8").splitlines() == [_alert(2, "u_2"), "torn line", _alert(3, "")]
    assert archive.read_text("utf-8").splitlines() == [_alert(0, "u_2")]
    assert alerts.erase_user("", sent_log=str(log)) == 0      # the legacy default rows stay
    assert alerts.erase_user("u_1", sent_log=str(log)) == 0   # a second call finds nothing


def test_account_deletion_erases_the_sent_alerts_and_the_value_history_archive(tmp_path,
                                                                                monkeypatch):
    import services.data.stores.atlas_store as atlas_store
    from core.delivery import alerts
    monkeypatch.setattr(atlas_store, "_DB_PATH", tmp_path / "absent-atlas.db")
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "portfolio"),
                        raising=False)
    monkeypatch.setattr(settings, "DELIVERY_DATA_DIR", str(tmp_path / "data" / "delivery"),
                        raising=False)
    archived_vh = tmp_path / "portfolio" / "u_1" / "archive" / "value_history.jsonl"
    archived_vh.parent.mkdir(parents=True)
    archived_vh.write_text(_point(1) + "\n", "utf-8")
    log = alerts._sent_log_path(None)
    log.write_text("\n".join([_alert(1, "u_1"), _alert(2, "u_2")]) + "\n", "utf-8")
    monkeypatch.setattr("services.data.stores.chat_session_store.delete_user_turns",
                        lambda uid: 0)
    monkeypatch.setattr("services.data.stores.log_store.anonymize_user", lambda uid: 0)

    summary = atlas_store.delete_user_completely("u_1")

    assert summary["alerts_erased"] == 1
    assert log.read_text("utf-8").splitlines() == [_alert(2, "u_2")]
    assert not archived_vh.exists()


# -- the prediction store: dossier, ledgers, weight observations ----------------------

@pytest.fixture()
def store(tmp_path):
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    return PredictionStore("TCS", sector="it", base_dir=str(tmp_path / "data" / "predictions"))


def _archive(tmp_path, name):
    return tmp_path / "data" / "archive" / "predictions" / "it" / "TCS" / name


def _dossier(**kw):
    from backend.shared.schemas.dossier import TickerDossier
    return TickerDossier(ticker="TCS", sector="it", created_at="2026-01-01",
                         last_updated="2026-01-01", **kw)


def _obs(n):
    from backend.shared.schemas.dossier import DossierObservation
    return DossierObservation(date=f"2026-01-{n:02d}", observation=f"seen {n}", materiality=0.5)


def test_the_dossiers_capped_observations_and_replaced_thesis_are_kept(store, tmp_path):
    from core.intelligence.rl.agents.dossier_curator import merge_curator_output
    d = _dossier(observations=[_obs(n) for n in range(1, 31)], current_thesis="old thesis",
                 thesis_since="2026-01-01")
    store.save_dossier(d)
    loaded = store.load_dossier()
    merge_curator_output(loaded, {
        "new_observations": [{"observation": "fresh", "materiality": 0.9}],
        "thesis_update": "new thesis"}, today="2026-02-01")
    store.save_dossier(loaded)

    live = store.load_dossier()
    assert live.model_dump() == loaded.model_dump()            # readers see what was saved
    assert len(live.observations) == 30 and live.observations[-1].observation == "fresh"
    [record] = _jsonl(_archive(tmp_path, "TCS_dossier.dropped.jsonl"))
    assert record["what"] == "dossier"
    assert record["dropped"]["observations"] == [_obs(1).model_dump()]
    assert record["dropped"]["current_thesis"] == "old thesis"
    assert record["dropped"]["thesis_since"] == "2026-01-01"
    assert "last_updated" not in record["dropped"]


def test_a_distillations_folded_observations_are_kept(store, tmp_path, monkeypatch):
    from core.intelligence.rl.agents import dossier_curator
    store.save_dossier(_dossier(observations=[_obs(1), _obs(2)], business_summary="was"))
    monkeypatch.setattr(dossier_curator.DossierCurator, "_call_llm", lambda self, s, u: json.dumps(
        {"business_summary": "is", "observations_to_fold": ["2026-01-01"]}))

    store.save_dossier(dossier_curator.distill_dossier(store.load_dossier()))

    [record] = _jsonl(_archive(tmp_path, "TCS_dossier.dropped.jsonl"))
    assert record["dropped"] == {"business_summary": "was",
                                 "observations": [_obs(1).model_dump()]}


def test_a_save_that_drops_nothing_writes_no_archive_line(store, tmp_path):
    store.save_dossier(_dossier(observations=[_obs(1)]))
    d = store.load_dossier()
    d.observations.append(_obs(2))
    d.version += 1
    d.ingested_event_keys.append("k1")
    store.save_dossier(d)
    assert not _archive(tmp_path, "TCS_dossier.dropped.jsonl").exists()


def test_when_the_dossier_archive_fails_the_dossier_is_not_written(store, tmp_path):
    store.save_dossier(_dossier(current_thesis="old"))
    path = store._dossier_path()
    before = path.read_text("utf-8")
    _block(_archive(tmp_path, "x").parent)

    with pytest.raises(RuntimeError, match="not written"):
        store.save_dossier(_dossier(current_thesis="new"))
    assert path.read_text("utf-8") == before


def test_an_unreadable_dossier_is_moved_aside_not_written_over(store, tmp_path):
    path = store._dossier_path()
    path.write_text('{"ticker": "TCS", "observ', "utf-8")
    assert store.load_dossier() is None                         # what readers saw, still

    store.save_dossier(_dossier(current_thesis="fresh"))

    assert store.load_dossier().current_thesis == "fresh"
    [aside] = list(_archive(tmp_path, "x").parent.glob("TCS_dossier.json.unreadable-*"))
    assert aside.read_text("utf-8") == '{"ticker": "TCS", "observ'


def _lesson(lesson_id, evidence):
    from backend.shared.schemas.feedback import Lesson
    return Lesson(lesson_id=lesson_id, date_learned="2026-01-01", category="macro",
                  pattern="p", observation="o", rule="r", evidence=evidence)


def test_a_ledgers_miss_events_and_evidence_beyond_their_caps_are_kept(store, tmp_path):
    from backend.shared.schemas.feedback import LearningLedger
    from core.intelligence.rl.provenance import merge_evidence
    ledger = LearningLedger(ticker="TCS", sector="it", last_updated="2026-01-01",
                            lessons=[_lesson("L001", ["e1", "e2", "e3"])])
    for n in range(12):
        ledger.add_miss_event("pe", "model_bias", f"2026-01-{n + 1:02d}", "TCS_2026-01")
    store.save_learning_ledger(ledger)

    ledger = store.load_learning_ledger()
    ledger.add_miss_event("pe", "direction_flip", "2026-02-01", "TCS_2026-02")
    ledger.lessons[0].evidence = merge_evidence(ledger.lessons[0].evidence, ["e4"], 3)
    ledger.lessons[0].confidence = 0.9      # a change, not a trim: kept from step C2
    store.save_learning_ledger(ledger)

    assert store.load_learning_ledger().model_dump() == ledger.model_dump()
    [record] = _jsonl(_archive(tmp_path, "TCS_learning_ledger.dropped.jsonl"))
    # Step C2 compares the whole ledger, lessons by id: the trimmed parts as in
    # C1, and the replaced confidence and miss count with them.
    assert record["dropped"] == {
        "miss_events": {"pe": [{"date": "2026-01-01", "miss_type": "model_bias",
                                "cycle_id": "TCS_2026-01"}]},
        "lessons": {"L001": {"evidence": ["e1"], "confidence": 0.5}},
        "miss_counter": {"pe": 12}}


def test_the_shared_ledgers_keep_the_evidence_they_trim(store, tmp_path):
    from backend.shared.schemas.feedback import LearningLedger
    for save, load, name in ((store.save_sector_ledger, store.load_sector_ledger,
                              ("it", "_shared_ledger.dropped.jsonl")),
                             (store.save_market_ledger, store.load_market_ledger,
                              ("_market_ledger.dropped.jsonl",))):
        save(LearningLedger(ticker="_x", sector="it", last_updated="2026-01-01",
                            lessons=[_lesson("L001", ["a", "b"])]))
        ledger = load()
        ledger.lessons[0].evidence = ["b", "c"]
        save(ledger)
        archive = tmp_path.joinpath("data", "archive", "predictions", *name)
        assert [r["dropped"] for r in _jsonl(archive)] == [
            {"lessons": {"L001": {"evidence": ["a"]}}}]


def test_weight_observations_beyond_the_year_and_a_replaced_rerun_are_kept(store, tmp_path,
                                                                          monkeypatch):
    monkeypatch.setattr(type(store), "WEIGHT_OBSERVATIONS_KEEP", 2)
    for day, value in (("2026-01-01", 1), ("2026-01-02", 2), ("2026-01-02", 3),
                       ("2026-01-03", 4)):
        store.record_weight_observation({"review_date": day, "w": value})

    assert store.load_weight_observations() == [{"review_date": "2026-01-02", "w": 3},
                                                 {"review_date": "2026-01-03", "w": 4}]
    dropped = [r["dropped"]["records"] for r in
               _jsonl(_archive(tmp_path, "TCS_weight_observations.dropped.jsonl"))]
    assert dropped == [[{"review_date": "2026-01-02", "w": 2}],
                       [{"review_date": "2026-01-01", "w": 1}]]


# -- shareholding snapshots ---------------------------------------------------------------

def test_quarters_beyond_the_newest_eight_are_kept(tmp_path):
    from core.events.store import EventStore
    store = EventStore(base_dir=tmp_path / "data" / "events")
    quarters = {f"2024-{m:02d}-28": {"fii": float(m)} for m in range(1, 9)}
    store.save_ownership("TCS", quarters)
    quarters = {**store.load_ownership("TCS"), "2025-01-31": {"fii": 9.0}}
    store.save_ownership("TCS", quarters)

    assert sorted(store.load_ownership("TCS")) == sorted(quarters)[1:]
    archive = tmp_path / "data" / "archive" / "events" / "ownership" / "TCS.dropped.jsonl"
    assert [r["dropped"] for r in _jsonl(archive)] == [{"2024-01-28": {"fii": 1.0}}]


def test_an_unreadable_shareholding_file_is_moved_aside(tmp_path):
    from core.events.store import EventStore
    store = EventStore(base_dir=tmp_path / "data" / "events")
    target = tmp_path / "data" / "events" / "ownership" / "TCS.json"
    target.parent.mkdir(parents=True)
    target.write_text("{torn", "utf-8")

    store.save_ownership("TCS", {"2025-01-31": {"fii": 9.0}})

    assert store.load_ownership("TCS") == {"2025-01-31": {"fii": 9.0}}
    folder = tmp_path / "data" / "archive" / "events" / "ownership"
    assert [p.read_text("utf-8") for p in folder.glob("TCS.json.unreadable-*")] == ["{torn"]


# -- the monthly search counters ----------------------------------------------------------

def test_a_months_search_counters_are_kept_before_they_restart(tmp_path, monkeypatch):
    from services.data.stores import api_usage
    logs = tmp_path / "data" / "logs"
    logs.mkdir(parents=True)
    monkeypatch.setattr(api_usage, "_LOGS_DIR", logs)
    monkeypatch.setattr(api_usage, "_USAGE_FILE", logs / "api_usage.json")
    (logs / "api_usage.json").write_text(json.dumps(
        {"month": "2026-10", "serper": {"calls": 812}, "tavily": {"calls": 9}}), "utf-8")
    monkeypatch.setattr(api_usage, "_current_month", lambda: "2026-11")

    api_usage.record_call("serper")
    api_usage.record_call("serper")

    assert api_usage.get_usage()["serper"]["calls"] == 2
    [kept] = _jsonl(tmp_path / "data" / "archive" / "logs" / "api_usage_months.jsonl")
    assert {k: kept[k] for k in ("month", "serper", "tavily")} == {
        "month": "2026-10", "serper": {"calls": 812}, "tavily": {"calls": 9}}


def test_when_the_month_cannot_be_archived_the_counters_still_restart(tmp_path, monkeypatch,
                                                                      caplog):
    from services.data.stores import api_usage
    logs = tmp_path / "data" / "logs"
    logs.mkdir(parents=True)
    monkeypatch.setattr(api_usage, "_LOGS_DIR", logs)
    monkeypatch.setattr(api_usage, "_USAGE_FILE", logs / "api_usage.json")
    (logs / "api_usage.json").write_text(json.dumps(
        {"month": "2026-10", "serper": {"calls": 812}}), "utf-8")
    monkeypatch.setattr(api_usage, "_current_month", lambda: "2026-11")
    _block(tmp_path / "data" / "archive" / "logs")

    with caplog.at_level(logging.ERROR):
        api_usage.record_call("serper")
    assert api_usage.get_usage()["serper"]["calls"] == 1
    assert "could not be archived" in caplog.text


# -- where the archives live -----------------------------------------------------------------

def test_the_trim_archives_are_outside_the_folders_readers_walk(tmp_path):
    from core.delivery import alerts
    from core.ipo.signals import IpoSignalStore
    data = Path("data")
    archives = [
        record_archive.dropped_log_for(data / "predictions" / "it" / "TCS" / "TCS_dossier.json",
                                       data / "predictions"),
        record_archive.dropped_log_for(data / "events" / "ownership" / "TCS.json",
                                       data / "events"),
        alerts._sent_archive_path(data / "delivery" / "alerts_sent.jsonl"),
        record_archive.archive_dir_for(data / "logs") / "api_usage_months.jsonl",
    ]
    assert archives[0] == Path("data/archive/predictions/it/TCS/TCS_dossier.dropped.jsonl")
    walked = (data / "predictions", data / "events", data / "delivery", data / "logs",
              data / "ipo", data / "rl")
    for archive in archives:
        assert archive.is_relative_to(data / "archive")
        assert not any(archive.is_relative_to(folder) for folder in walked)
    ipo = IpoSignalStore(base_dir=str(tmp_path / "data" / "ipo")).archive_path
    assert not ipo.is_relative_to(tmp_path / "data" / "ipo")


def test_the_value_history_archive_is_not_an_account_nor_a_trimmed_history(accounts):
    from core.portfolio.store import list_user_ids
    (accounts / "portfolio.json").write_text("{}", "utf-8")
    (accounts / "archive").mkdir()
    (accounts / "archive" / "value_history.jsonl").write_text(
        "\n".join(_point(i) for i in range(1, 9)) + "\n", "utf-8")
    assert list_user_ids() == ["u_1"]
    assert retention._prune_value_history() == 0       # the archive is never trimmed
