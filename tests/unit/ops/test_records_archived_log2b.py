"""LOG-2 step B: the records a retention rule removes are kept (owner, 29 Nov 2026:
"lets make sure we are not deleting any logs or data").

Each rule is stated from outside the code:

- every reader sees exactly what it saw when these records were deleted;
- what leaves the live store is in its archive, whole, and nothing else is;
- when the archive cannot be written, nothing is removed;
- an archive that holds an account's data is erased with the account;
- an unreadable lesson cold store is never written over;
- archives sit outside the folders the readers and evaluators walk, and
  inside the nightly backup;
- the watchdog warns when the data volume runs short of free space.
"""
from __future__ import annotations

import json
import sqlite3
import zipfile
from collections import namedtuple
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

import core.portfolio.retention as retention
import services.data.stores.atlas_store as atlas_store
import services.data.stores.chat_session_store as css
from core.config import settings
from services.data.stores import record_archive


def _refuse(conn: sqlite3.Connection, archive: str) -> None:
    """Make every write to `archive` fail, as a full disk or a broken file would."""
    conn.execute(f"CREATE TRIGGER refuse_{archive} BEFORE INSERT ON {archive} "
                 "BEGIN SELECT RAISE(ABORT, 'no room for the copy'); END")
    conn.commit()


# -- chat turns ------------------------------------------------------------------

@pytest.fixture()
def chat(tmp_path, monkeypatch):
    monkeypatch.setattr(css.settings, "CHAT_SESSIONS_DB_PATH",
                        str(tmp_path / "chat_sessions.db"), raising=False)
    css._reset_for_tests()
    yield css
    css._reset_for_tests()


def _rows(conn, table, where="1=1", args=()):
    return conn.execute(f"SELECT id, session_id, user_id, ts, role, content FROM {table} "
                        f"WHERE {where} ORDER BY id", args).fetchall()


def test_a_sessions_older_turns_are_kept_and_the_window_is_unchanged(chat):
    for n in range(5):
        chat.append_turns("s1", f"q{n}", f"a{n}", max_messages=4, user_id="u1")
    conn = chat._get_conn()

    assert chat.get_history("s1", 4, user_id="u1") == [
        {"role": "user", "content": "q3"}, {"role": "assistant", "content": "a3"},
        {"role": "user", "content": "q4"}, {"role": "assistant", "content": "a4"}]
    archived = [r[4:] for r in _rows(conn, "chat_turns_archive")]
    assert archived == [("user", "q0"), ("assistant", "a0"), ("user", "q1"),
                        ("assistant", "a1"), ("user", "q2"), ("assistant", "a2")]
    assert len(_rows(conn, "chat_turns")) == 4


def test_expired_turns_move_whole_and_recent_ones_stay(chat):
    chat.append_turns("old", "q", "a", max_messages=50, user_id="u1")
    chat.append_turns("new", "q2", "a2", max_messages=50, user_id="u1")
    conn = chat._get_conn()
    ten_days_ago = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    conn.execute("UPDATE chat_turns SET ts = ? WHERE session_id = 'old'", (ten_days_ago,))
    conn.commit()
    before = _rows(conn, "chat_turns", "session_id = 'old'")

    assert chat.sweep_expired(ttl_days=7) == 2

    assert chat.get_history("old", 10, user_id="u1") == []          # as after a delete
    assert len(chat.get_history("new", 10, user_id="u1")) == 2
    kept = conn.execute("SELECT id, session_id, user_id, ts, role, content, archive_reason "
                        "FROM chat_turns_archive ORDER BY id").fetchall()
    assert [k[:6] for k in kept] == before
    assert {k[6] for k in kept} == {"older_than_7d"}


def test_when_the_chat_archive_cannot_be_written_no_turn_is_removed(chat):
    chat.append_turns("s1", "q0", "a0", max_messages=2, user_id="u1")
    conn = chat._get_conn()
    record_archive.ensure_archive_table(conn, "chat_turns")
    conn.commit()
    _refuse(conn, "chat_turns_archive")

    chat.append_turns("s1", "q1", "a1", max_messages=2, user_id="u1")   # the new turn is saved
    ten_days_ago = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    conn.execute("UPDATE chat_turns SET ts = ?", (ten_days_ago,))
    conn.commit()

    assert chat.sweep_expired(ttl_days=7) == 0
    assert [r[5] for r in _rows(conn, "chat_turns")] == ["q0", "a0", "q1", "a1"]
    assert _rows(conn, "chat_turns_archive") == []


def test_erasing_an_account_erases_its_archived_turns_and_no_one_elses(chat):
    for user in ("u1", "u2"):
        for n in range(3):
            chat.append_turns("s", f"{user}-q{n}", f"{user}-a{n}", max_messages=2, user_id=user)
    conn = chat._get_conn()
    assert len(_rows(conn, "chat_turns_archive", "user_id = 'u1'")) == 4

    assert chat.delete_user_turns("u1") == 6

    assert _rows(conn, "chat_turns", "user_id = 'u1'") == []
    assert _rows(conn, "chat_turns_archive", "user_id = 'u1'") == []
    assert len(_rows(conn, "chat_turns_archive", "user_id = 'u2'")) == 4


# -- score history ---------------------------------------------------------------

def _report(score: float):
    from tests.contract.test_scheduler import _make_report
    return _make_report("MARUTI", score)


def test_analyses_beyond_the_newest_are_kept_whole(tmp_path, monkeypatch):
    from services.data.stores.score_store import ScoreStore
    monkeypatch.setattr(settings, "SCORE_HISTORY_MAX_ROWS", 3)
    store = ScoreStore(db_path=str(tmp_path / "scores.db"))
    ids = [store.save(_report(0.50 + i / 100)) for i in range(5)]

    assert [r["final_score"] for r in store.get_history("MARUTI", limit=10)] == [0.54, 0.53, 0.52]
    conn = sqlite3.connect(tmp_path / "scores.db")
    columns = [c[1] for c in conn.execute("PRAGMA table_info(score_history)")]
    names = ", ".join(columns)
    kept = conn.execute(f"SELECT {names} FROM score_history_archive ORDER BY id").fetchall()
    assert [k[0] for k in kept] == ids[:2]
    thesis = columns.index("investment_thesis")
    assert all(k[thesis] for k in kept)                     # the written thesis survives
    live = {r[0] for r in conn.execute("SELECT id FROM score_history")}
    assert live | {k[0] for k in kept} == set(ids) and not live & {k[0] for k in kept}


def test_when_the_score_archive_fails_the_analysis_is_saved_and_none_removed(tmp_path,
                                                                             monkeypatch):
    from services.data.stores.score_store import ScoreStore
    monkeypatch.setattr(settings, "SCORE_HISTORY_MAX_ROWS", 2)
    store = ScoreStore(db_path=str(tmp_path / "scores.db"))
    conn = sqlite3.connect(tmp_path / "scores.db")
    record_archive.ensure_archive_table(conn, "score_history")
    _refuse(conn, "score_history_archive")

    ids = [store.save(_report(0.50 + i / 100)) for i in range(4)]

    assert all(isinstance(i, int) for i in ids)
    assert conn.execute("SELECT COUNT(*) FROM score_history").fetchone()[0] == 4
    assert [r["final_score"] for r in store.get_history("MARUTI", limit=2)] == [0.53, 0.52]


# -- the nightly retention: shared verdicts and the outbox -------------------------

@pytest.fixture()
def atlas(tmp_path, monkeypatch):
    from services.data.stores import user_store
    monkeypatch.setattr(atlas_store, "_DB_PATH", tmp_path / "atlas.db")
    monkeypatch.setattr(atlas_store, "_conn_holder", {"conn": None})
    monkeypatch.setattr(user_store, "_DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(user_store, "_conn_holder", {"conn": None})
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "portfolio"),
                        raising=False)
    monkeypatch.setattr(css.settings, "CHAT_SESSIONS_DB_PATH",
                        str(tmp_path / "chat_sessions.db"), raising=False)
    css._reset_for_tests()
    monkeypatch.setenv("ATLAS_ENABLED", "true")
    conn = atlas_store._get_conn()
    conn.execute("INSERT INTO instruments (sym, created_at, updated_at)"
                 " VALUES ('TCS','2020-01-01','2020-01-01')")
    for uid in ("u_1", "u_2"):
        conn.execute("INSERT INTO users (user_id, email, pw_hash, created_at, consent_at)"
                     " VALUES (?, ?, 'h', 't', 't')", (uid, f"{uid}@x.com"))
    conn.commit()
    yield conn
    atlas_store._reset_for_tests()
    css._reset_for_tests()


def _ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")


def _outbox(conn, key, status, days, user="u_1", payload='{"text": "your brief"}'):
    conn.execute("INSERT INTO outbox (user_id, channel, kind, payload_ref, dedupe_key, status,"
                 " created_at) VALUES (?, 'push', 'brief', ?, ?, ?, ?)",
                 (user, payload, key, status, _ago(days)))
    conn.commit()


def _all(conn, table, order="dedupe_key"):
    cols = [c[1] for c in conn.execute("PRAGMA table_info(outbox)")]
    return [tuple(r) for r in conn.execute(
        f"SELECT {', '.join(cols)} FROM {table} ORDER BY {order}").fetchall()]


def test_old_verdicts_are_kept_and_the_live_view_is_unchanged(atlas):
    old, new = (date.today() - timedelta(days=500)).isoformat(), date.today().isoformat()
    for day, verdict in ((old, "BUY"), (new, "HOLD")):
        atlas.execute("INSERT INTO ticker_verdicts (symbol, as_of_date, verdict, confidence)"
                      " VALUES ('TCS', ?, ?, 0.7)", (day, verdict))
    atlas.commit()

    assert retention._prune_ticker_verdicts() == 1

    assert [tuple(r) for r in atlas.execute(
        "SELECT as_of_date, verdict FROM ticker_verdicts")] == [(new, "HOLD")]
    assert [tuple(r) for r in atlas.execute(
        "SELECT symbol, as_of_date, verdict, confidence FROM ticker_verdicts_archive")] == [
        ("TCS", old, "BUY", 0.7)]


def test_the_outbox_keeps_every_message_it_removes_and_every_text_it_clears(atlas):
    _outbox(atlas, "delivered-old", "delivered", 40)
    _outbox(atlas, "delivered-new", "delivered", 5)
    _outbox(atlas, "queued-old", "queued", 400)
    _outbox(atlas, "dead-mid", "dead", 40)
    _outbox(atlas, "dead-old", "dead", 200)
    before = {row[5]: row for row in _all(atlas, "outbox")}       # by dedupe_key

    assert retention._prune_outbox() == 2                          # delivered-old, dead-old

    live = {row[5]: row for row in _all(atlas, "outbox")}
    assert sorted(live) == ["dead-mid", "delivered-new", "queued-old"]
    assert live["dead-mid"][4] == "{}"                             # cleared, as before
    text = '{"text": "your brief"}'
    archived = [tuple(r) for r in atlas.execute(
        "SELECT dedupe_key, payload_ref, archive_reason FROM outbox_archive"
        " ORDER BY dedupe_key, archive_id")]
    # A dead message's text is kept when it is cleared at 30 days; its row is
    # kept again, text already cleared, when it goes at 180.
    assert archived == [("dead-mid", text, "dead_text_cleared_after_30d"),
                        ("dead-old", text, "dead_text_cleared_after_30d"),
                        ("dead-old", "{}", "dead_older_than_180d"),
                        ("delivered-old", text, "delivered_older_than_30d")]
    cols = [c[1] for c in atlas.execute("PRAGMA table_info(outbox)")]
    whole = {(r[0], r[1]): tuple(r[2:]) for r in atlas.execute(
        f"SELECT dedupe_key, archive_reason, {', '.join(cols)} FROM outbox_archive")}
    assert whole[("delivered-old", "delivered_older_than_30d")] == before["delivered-old"]
    assert whole[("dead-old", "dead_text_cleared_after_30d")] == before["dead-old"]
    assert whole[("dead-mid", "dead_text_cleared_after_30d")] == before["dead-mid"]


def test_when_the_outbox_archive_fails_nothing_is_removed_or_cleared(atlas):
    _outbox(atlas, "delivered-old", "delivered", 40)
    _outbox(atlas, "dead-mid", "dead", 40)
    _outbox(atlas, "dead-old", "dead", 200)
    before = _all(atlas, "outbox")
    record_archive.ensure_archive_table(atlas, "outbox")
    atlas.commit()
    _refuse(atlas, "outbox_archive")

    summary = retention.run_retention()

    assert summary["outbox"] == "error"
    assert _all(atlas, "outbox") == before


def test_erasing_an_account_erases_its_archived_messages_and_no_one_elses(atlas):
    _outbox(atlas, "u1-old", "delivered", 40, user="u_1")
    _outbox(atlas, "u2-old", "delivered", 40, user="u_2")
    retention._prune_outbox()
    css.append_turns("s", "q0", "a0", max_messages=2, user_id="u_1")
    css.append_turns("s", "q1", "a1", max_messages=2, user_id="u_1")

    summary = atlas_store.delete_user_completely("u_1")

    assert summary["outbox_archive_erased"] == 1
    assert [r[0] for r in atlas.execute("SELECT user_id FROM outbox_archive")] == ["u_2"]
    assert css._get_conn().execute(
        "SELECT COUNT(*) FROM chat_turns_archive WHERE user_id = 'u_1'").fetchone()[0] == 0


# -- the archive helper itself -------------------------------------------------------

def test_a_column_the_table_gains_later_is_kept_too():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY AUTOINCREMENT, a TEXT)")
    first = conn.execute("INSERT INTO t (a) VALUES ('first')").lastrowid
    record_archive.move_rows(conn, "t", [first], reason="r",
                             delete_sql="DELETE FROM t WHERE id IN ({marks})")
    conn.execute("ALTER TABLE t ADD COLUMN b TEXT")
    second = conn.execute("INSERT INTO t (a, b) VALUES ('second', 'new column')").lastrowid

    record_archive.move_rows(conn, "t", [second], reason="r",
                             delete_sql="DELETE FROM t WHERE id IN ({marks})")

    assert conn.execute("SELECT a, b FROM t_archive ORDER BY archive_id").fetchall() == [
        ("first", None), ("second", "new column")]
    assert conn.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 0


@pytest.mark.parametrize("delete_sql", [
    "DELETE FROM other WHERE id IN ({marks})",          # another table
    "DELETE FROM t WHERE id IN (1)",                    # not by the archived ids
])
def test_a_delete_that_is_not_of_the_archived_rows_is_refused(delete_sql):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, a TEXT)")
    conn.execute("INSERT INTO t (a) VALUES ('x')")
    with pytest.raises(record_archive.ArchiveError):
        record_archive.move_rows(conn, "t", [1], reason="r", delete_sql=delete_sql)


def test_a_delete_that_removes_more_than_was_copied_is_refused():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, kind TEXT)")
    conn.executemany("INSERT INTO t (kind) VALUES (?)", [("a",), ("b",)])
    conn.commit()
    with pytest.raises(record_archive.ArchiveError, match="copied"):
        record_archive.move_rows(conn, "t", [1], reason="r",
                                 delete_sql="DELETE FROM t WHERE id IN ({marks}) OR kind = 'b'")
    conn.rollback()
    assert conn.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 2


def test_a_file_is_never_moved_over_one_already_archived(tmp_path):
    archive = tmp_path / "archive"
    archive.mkdir()
    (archive / "day.json").write_text("first", encoding="utf-8")
    src = tmp_path / "day.json"
    src.write_text("second", encoding="utf-8")

    went = record_archive.move_into_archive(src, archive)

    assert (archive / "day.json").read_text(encoding="utf-8") == "first"
    assert went.name == "day.2.json" and went.read_text(encoding="utf-8") == "second"


# -- a removed ticker's folder ----------------------------------------------------------

def test_a_removed_tickers_folder_is_kept_and_readers_see_it_gone(tmp_path, monkeypatch):
    from core.portfolio import universe
    from services.api.routes import ui_data
    predictions = tmp_path / "data" / "predictions"
    folder = predictions / "automobile" / "MARUTI"
    folder.mkdir(parents=True)
    (folder / "MARUTI_learning_ledger.json").write_text('{"lessons": ["kept"]}', encoding="utf-8")
    monkeypatch.setattr(ui_data, "_PREDICTIONS_DIR", predictions)
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(predictions), raising=False)

    went = ui_data._cleanup_ticker_rl_data("MARUTI", "automobile")

    assert not folder.exists()
    assert universe._no_intelligence_history("MARUTI") is True    # as after a delete
    assert went.parent == tmp_path / "data" / "archive" / "removed_tickers" / "automobile"
    assert went.name.startswith("MARUTI-")
    assert (went / "MARUTI_learning_ledger.json").read_text(encoding="utf-8") == \
        '{"lessons": ["kept"]}'


def test_a_ticker_folder_that_cannot_be_moved_stays(tmp_path, monkeypatch):
    from services.api.routes import ui_data
    predictions = tmp_path / "data" / "predictions"
    folder = predictions / "automobile" / "MARUTI"
    folder.mkdir(parents=True)
    (folder / "f.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(ui_data, "_PREDICTIONS_DIR", predictions)
    monkeypatch.setattr("os.rename", lambda *a: (_ for _ in ()).throw(OSError("busy")))

    assert ui_data._cleanup_ticker_rl_data("MARUTI", "automobile") is None
    assert (folder / "f.json").exists()


# -- the lesson cold store ---------------------------------------------------------------

def _stale_lesson_ledger():
    from core.schemas.feedback import LearningLedger, Lesson
    old = (date.today() - timedelta(days=100)).isoformat()
    lesson = Lesson(lesson_id="L9", date_learned=old, category="global_macro",
                    pattern="dead_pattern", observation="obs", rule="rule", confidence=0.10,
                    occurrences=1, still_valid=False, last_seen=old)
    return LearningLedger(ticker="MARUTI", sector="automobile",
                          last_updated=date.today().isoformat(), lessons=[lesson],
                          miss_counter={"dead_pattern": 10},
                          correction_counter={"dead_pattern": 0})


def test_an_unreadable_cold_store_is_set_aside_not_written_over(tmp_path):
    from core.intelligence.rl.stores.ledger_propagator import archive_stale_lessons
    cold = tmp_path / "MARUTI_archived_lessons.json"
    cold.write_bytes(b'{"archived_lessons": [{"truncated')
    ledger = _stale_lesson_ledger()

    assert archive_stale_lessons(ledger, cold) == 1

    [aside] = [p for p in tmp_path.iterdir() if ".unreadable-" in p.name]
    assert aside.read_bytes() == b'{"archived_lessons": [{"truncated'
    assert not aside.name.endswith(".json")                 # no reader's glob finds it
    assert [l["pattern"] for l in json.loads(cold.read_text())["archived_lessons"]] == [
        "dead_pattern"]


def test_a_cold_store_that_cannot_be_set_aside_is_left_and_nothing_archived(tmp_path,
                                                                           monkeypatch):
    from core.intelligence.rl.stores.ledger_propagator import archive_stale_lessons
    cold = tmp_path / "MARUTI_archived_lessons.json"
    cold.write_bytes(b"not json")
    ledger = _stale_lesson_ledger()
    monkeypatch.setattr(Path, "rename", lambda *a: (_ for _ in ()).throw(OSError("busy")))

    with pytest.raises(RuntimeError):
        archive_stale_lessons(ledger, cold)

    assert cold.read_bytes() == b"not json"
    assert [l.lesson_id for l in ledger.lessons] == ["L9"]


# -- where the archives live -----------------------------------------------------------

def test_the_archives_are_in_the_nightly_backup(tmp_path):
    from services.data.backup import create_backup_archive
    data = tmp_path / "data"
    (data / "archive" / "macro_news").mkdir(parents=True)
    (data / "archive" / "macro_news" / "2026-09-01_macro_feed.json").write_text("{}", "utf-8")
    (data / "archive" / "removed_tickers" / "it" / "TCS-20261130T000000Z").mkdir(parents=True)
    (data / "archive" / "removed_tickers" / "it" / "TCS-20261130T000000Z" / "f.json") \
        .write_text("{}", "utf-8")

    zip_path = create_backup_archive(data_dir=data, dest_dir=tmp_path / "out")

    names = set(zipfile.ZipFile(zip_path).namelist())
    assert "archive/macro_news/2026-09-01_macro_feed.json" in names
    assert "archive/removed_tickers/it/TCS-20261130T000000Z/f.json" in names


def test_the_archives_are_outside_the_folders_readers_walk():
    from services.background import macro_news_cache
    from services.api.routes import ui_data
    archives = (macro_news_cache._archive_dir(), ui_data._removed_tickers_archive())
    walked = (Path("data/predictions"), Path("data/rl"), Path("data/macro_news"))
    assert archives == (Path("data/archive/macro_news"), Path("data/archive/removed_tickers"))
    for archive in archives:
        assert not any(archive.is_relative_to(folder) for folder in walked)


# -- the volume's free space ---------------------------------------------------------------

Usage = namedtuple("Usage", "total used free")


@pytest.mark.parametrize("free_mb, state", [(499, "pending"), (501, "satisfied")])
def test_the_watchdog_warns_when_the_volume_runs_short(monkeypatch, free_mb, state):
    import shutil
    from core.ops.watchdog import checks
    monkeypatch.setattr(settings, "VOLUME_FREE_WARN_MB", 500, raising=False)
    monkeypatch.setattr(shutil, "disk_usage",
                        lambda p: Usage(4_614_000_000, 0, free_mb * 1_000_000))

    result = checks.run_check("volume_free_space")

    assert result.state == state
    assert result.evidence["free_bytes"] == free_mb * 1_000_000


def test_an_unreadable_volume_reads_unknown_never_fine(monkeypatch):
    import shutil
    from core.ops.watchdog import checks
    monkeypatch.setattr(shutil, "disk_usage", lambda p: (_ for _ in ()).throw(OSError("gone")))
    assert checks.run_check("volume_free_space").state == "unknown"


def test_the_free_space_check_is_registered_and_defaults_to_500_mb():
    import yaml
    from core.ops.watchdog import registry
    root = Path(__file__).resolve().parents[3]
    entries = {m.id: m for m in registry.load_registry(root / "config" / "milestones.yaml")}
    assert entries["volume_free_space_enough"].check == "volume_free_space"
    assert entries["volume_free_space_enough"].kind == "invariant"
    shipped = yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8"))
    assert shipped["watchdog"]["volume_free_warn_mb"] == 500


# -- the guard ------------------------------------------------------------------------------

def test_no_record_is_left_pending():
    import importlib.util
    root = Path(__file__).resolve().parents[3]
    spec = importlib.util.spec_from_file_location(
        "check_deletions", root / "scripts" / "ci" / "check_deletions.py")
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    assert guard.PENDING == frozenset()
    pending = [line for line in guard.ALLOWLIST.read_text(encoding="utf-8").splitlines()
               if line and not line.startswith("#") and line.split("|")[4].strip() == "pending"]
    assert pending == []
    assert guard.check() == []
