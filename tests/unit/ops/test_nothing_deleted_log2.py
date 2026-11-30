"""LOG-2: nothing deletes logs or data (owner, 29 Nov 2026).

Two things, each stated from outside the code:

- the operations backlog loses nothing: before a row is pruned, or before the
  owner's triage on it is replaced (by the owner, or by a recurrence that
  reopens it), the row as it was is kept; when it cannot be kept, nothing is
  pruned or replaced;
- the deletions guard fails on a new delete in the product's code until it is
  listed with a reason, and on a list entry with nothing behind it.
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import textwrap
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core.ops import error_backlog as eb
from services.data.stores import log_store

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "check_deletions", ROOT / "scripts" / "ci" / "check_deletions.py")
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

T0 = datetime(2026, 10, 5, 4, 0, tzinfo=timezone.utc)          # Mon 09:30 IST
LONG_AFTER = T0 + timedelta(days=200)                          # past the 90 days
P = eb.Params(new_days=2, quiet_days=7, verify_days=7)


def _occ(ts: datetime, cause: str = "fetch failed") -> eb.Occurrence:
    return eb.Occurrence(ts=ts, level="WARNING", logger="core.x", template=cause,
                         run_id=None, ticker=None)


def _registry(*causes: str) -> sqlite3.Connection:
    reg = eb.open_registry(":memory:")
    eb.ingest(reg, [_occ(T0, c) for c in causes or ("fetch failed",)], P)
    return reg


def _kept(reg) -> list[tuple[str, dict]]:
    """(reason, the row as it was), oldest first."""
    return [(reason, json.loads(issue)) for reason, issue in reg.execute(
        "SELECT reason, issue FROM error_issues_archive ORDER BY id").fetchall()]


def _refuse_archiving(reg) -> None:
    reg.execute("CREATE TRIGGER no_room BEFORE INSERT ON error_issues_archive "
                "BEGIN SELECT RAISE(ABORT, 'no room for the copy'); END")


# -- the operations backlog loses nothing -------------------------------------

def test_a_refresh_stamps_a_reopened_copy_with_its_own_clock(tmp_path):
    logs = _app_logs(tmp_path / "logs.db", (T0, "[x] vendor refused"))
    reg = eb.open_registry(":memory:")
    eb.refresh(reg, source_conn=logs, p=P, now=T0 + timedelta(hours=1))
    eb.triage(eb.issues(reg)[0]["fingerprint"], status="fixed", conn=reg,
              now=T0 + timedelta(hours=2))
    logs.execute("INSERT INTO app_logs (ts, level, logger, message) VALUES (?, 'WARNING', "
                 "'core.x', '[x] vendor refused')", ((T0 + timedelta(days=1)).isoformat(),))

    eb.refresh(reg, source_conn=logs, p=P, now=T0 + timedelta(days=2))

    assert reg.execute("SELECT reason, archived_at FROM error_issues_archive "
                       "ORDER BY id").fetchall()[-1] == ("reopened", "2026-10-07T04:00:00+00:00")


def test_a_pruned_issue_is_kept_as_it_was_with_the_owners_note():
    reg = _registry("old cause", "other old cause")
    fp = eb.issues(reg)[0]["fingerprint"]
    eb.triage(fp, status="wontfix", note="vendor's fault", conn=reg, now=T0 + timedelta(days=1))
    before = {i["fingerprint"]: i for i in eb.issues(reg)}
    reg.execute("DELETE FROM error_issues_archive")             # only the prune is under test

    assert eb.prune(reg, P, LONG_AFTER) == 2

    assert eb.issues(reg) == []
    kept = _kept(reg)
    assert [reason for reason, _ in kept] == ["pruned", "pruned"]
    assert {row["fingerprint"]: row for _, row in kept} == before
    assert before[fp]["note"] == "vendor's fault"


def test_only_what_is_pruned_is_copied_by_a_prune():
    reg = _registry("old cause")
    eb.ingest(reg, [_occ(LONG_AFTER - timedelta(days=1), "recent cause")], P)

    assert eb.prune(reg, P, LONG_AFTER) == 1

    assert [row["template"] for _, row in _kept(reg)] == ["old cause"]
    assert [i["template"] for i in eb.issues(reg)] == ["recent cause"]


def test_an_issue_pruned_twice_is_kept_twice():
    reg = _registry()
    eb.prune(reg, P, LONG_AFTER)
    eb.ingest(reg, [_occ(LONG_AFTER)], P)
    eb.prune(reg, P, LONG_AFTER + timedelta(days=200))

    assert [row["first_seen"][:10] for _, row in _kept(reg)] == ["2026-10-05", "2027-04-23"]


def test_nothing_is_pruned_when_the_copy_cannot_be_written():
    reg = _registry()
    before = eb.issues(reg)
    _refuse_archiving(reg)

    with pytest.raises(sqlite3.IntegrityError, match="no room"):
        eb.prune(reg, P, LONG_AFTER)

    assert eb.issues(reg) == before
    reg.execute("DROP TRIGGER no_room")
    assert eb.prune(reg, P, LONG_AFTER) == 1                    # no transaction was left open


def test_each_triage_keeps_the_row_it_replaced():
    reg = _registry()
    fp = eb.issues(reg)[0]["fingerprint"]
    eb.triage(fp, status="acknowledged", note="looking", conn=reg, now=T0 + timedelta(hours=1))
    eb.triage(fp, note="it is the vendor", conn=reg, now=T0 + timedelta(hours=2))

    kept = _kept(reg)
    assert [reason for reason, _ in kept] == ["triaged", "triaged"]
    assert [(row["status"], row["note"]) for _, row in kept] == [
        ("open", None), ("acknowledged", "looking")]
    assert eb.issues(reg)[0]["note"] == "it is the vendor"


@pytest.mark.parametrize("change", [
    {"status": "acknowledged"}, {"assignee": "ops"}, {"task": "FIX-9"}, {"note": "seen"}])
def test_a_triage_of_any_one_field_keeps_the_row_it_replaced(change):
    reg = _registry()
    before = eb.issues(reg)[0]
    at = T0 + timedelta(hours=5)

    eb.triage(before["fingerprint"], conn=reg, now=at, **change)

    assert _kept(reg) == [("triaged", before)]
    assert reg.execute("SELECT archived_at FROM error_issues_archive").fetchall() == [
        ("2026-10-05T09:00:00+00:00",)]                          # when it was replaced


def test_a_triage_that_changes_nothing_and_a_refused_one_copy_nothing():
    reg = _registry()
    fp = eb.issues(reg)[0]["fingerprint"]
    eb.triage(fp, status="acknowledged", conn=reg, now=T0 + timedelta(hours=1))
    eb.triage(fp, status="acknowledged", conn=reg, now=T0 + timedelta(hours=2))
    with pytest.raises(eb.TriageError):
        eb.triage(fp, status="fixed", fixed_at="2026-10-01T00:00:00+05:30", conn=reg,
                  now=T0 + timedelta(hours=3))                  # before it was last seen

    assert len(_kept(reg)) == 1


def test_a_triage_is_refused_whole_when_the_old_row_cannot_be_kept():
    reg = _registry()
    fp = eb.issues(reg)[0]["fingerprint"]
    before = eb.issues(reg)
    _refuse_archiving(reg)

    with pytest.raises(sqlite3.IntegrityError, match="no room"):
        eb.triage(fp, status="wontfix", conn=reg, now=T0 + timedelta(hours=1))

    assert eb.issues(reg) == before


def test_a_recurrence_that_reopens_a_fixed_issue_keeps_the_fix_claim():
    reg = _registry()
    fp = eb.issues(reg)[0]["fingerprint"]
    fixed = T0 + timedelta(days=1)
    eb.triage(fp, status="fixed", note="deployed", task="FIX-9", conn=reg, now=fixed)
    reg.execute("DELETE FROM error_issues_archive")

    eb.ingest(reg, [_occ(fixed + timedelta(days=1))], P)

    assert eb.issues(reg)[0]["status"] == "open"
    [(reason, row)] = _kept(reg)
    assert reason == "reopened"
    assert (row["status"], row["fixed_at"] is not None, row["note"], row["task"]) == (
        "fixed", True, "deployed", "FIX-9")


def test_a_recurrence_after_quiet_keeps_the_acknowledgement_it_ends():
    reg = _registry()
    fp = eb.issues(reg)[0]["fingerprint"]
    eb.triage(fp, status="acknowledged", conn=reg, now=T0 + timedelta(hours=1))
    reg.execute("DELETE FROM error_issues_archive")

    eb.ingest(reg, [_occ(T0 + timedelta(days=60))], P)

    assert [(reason, row["status"]) for reason, row in _kept(reg)] == [
        ("reopened", "acknowledged")]


def test_ordinary_recurrences_copy_nothing():
    # Counts and days are rebuilt from app_logs, which is kept with no cap; a
    # copy per recurrence would grow the archive with every warning.
    reg = _registry()
    eb.ingest(reg, [_occ(T0 + timedelta(hours=n)) for n in range(1, 30)], P)
    eb.ingest(reg, [_occ(T0 + timedelta(days=30))], P)          # back after quiet, still open

    assert _kept(reg) == []
    assert eb.issues(reg)[0]["count"] == 31


def _app_logs(path: Path, *rows: tuple[datetime, str]) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
    conn.executescript(log_store._SCHEMA)
    log_store._migrate(conn)
    for ts, message in rows:
        conn.execute("INSERT INTO app_logs (ts, level, logger, message) VALUES (?, ?, ?, ?)",
                     (ts.isoformat(), "WARNING", "core.x", message))
    return conn


def test_a_refresh_that_cannot_keep_a_reopened_row_reads_the_row_again(tmp_path):
    logs = _app_logs(tmp_path / "logs.db", (T0, "[x] vendor refused"))
    reg = eb.open_registry(":memory:")
    eb.refresh(reg, source_conn=logs, p=P, now=T0 + timedelta(hours=1))
    fp = eb.issues(reg)[0]["fingerprint"]
    eb.triage(fp, status="fixed", conn=reg, now=T0 + timedelta(hours=2))
    later = T0 + timedelta(days=2)
    logs.execute("INSERT INTO app_logs (ts, level, logger, message) VALUES (?, 'WARNING', "
                 "'core.x', '[x] vendor refused')", (later.isoformat(),))
    _refuse_archiving(reg)

    with pytest.raises(sqlite3.IntegrityError):
        eb.refresh(reg, source_conn=logs, p=P, now=later + timedelta(hours=1))
    assert (eb.issues(reg)[0]["status"], eb.issues(reg)[0]["count"]) == ("fixed", 1)

    reg.execute("DROP TRIGGER no_room")
    eb.refresh(reg, source_conn=logs, p=P, now=later + timedelta(hours=2))
    assert (eb.issues(reg)[0]["status"], eb.issues(reg)[0]["count"]) == ("open", 2)


def test_a_registry_made_before_the_archive_gets_it_when_opened(tmp_path):
    path = tmp_path / "telemetry.db"
    old = sqlite3.connect(path)
    old.executescript(eb._SCHEMA.split("CREATE TABLE IF NOT EXISTS error_issues_archive")[0])
    old.close()

    reg = eb.open_registry(path)

    assert _kept(reg) == []
    reg.close()


# -- the guard ----------------------------------------------------------------

def _tree(root: Path, source: str, name: str = "core/thing.py") -> Path:
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(textwrap.dedent(source), encoding="utf-8")
    return target


def _allow(root: Path, *lines: str) -> Path:
    path = root / "allow.txt"
    path.write_text("# a comment\n\n" + "".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def test_the_repository_passes_the_guard():
    assert guard.check() == []


def test_a_new_delete_fails_and_is_named(tmp_path):
    _tree(tmp_path, """
        import shutil

        class Store:
            def drop(self, folder):
                shutil.rmtree(folder)
        """)

    [problem] = guard.check(tmp_path, _allow(tmp_path))

    assert problem.startswith("NEW delete: core/thing.py Store.drop [rmtree] at line(s) 6")


@pytest.mark.parametrize("source, kinds", [
    ("def f(p):\n    p.unlink(missing_ok=True)\n", ["unlink"]),
    ("def f(p):\n    p.rmdir()\n", ["rmdir"]),
    ("import os\ndef f(p):\n    os.remove(p)\n", ["remove"]),
    ("import os as _o\ndef f(p):\n    _o.remove(p)\n    _o.unlink(p)\n", ["remove", "unlink"]),
    ("def f(p):\n    import os\n    os.removedirs(p)\n", ["rmdir"]),
    ("from os import remove as rm\ndef f(p):\n    rm(p)\n", ["remove"]),
    ("from shutil import rmtree\ndef f(p):\n    rmtree(p)\n", ["rmtree"]),
    ("import shutil as _s\ndef f(p):\n    _s.rmtree(p)\n", ["rmtree"]),
    ("import shutil, weakref\ndef f(o, p):\n    weakref.finalize(o, shutil.rmtree, p)\n",
     ["rmtree"]),
    ("def f(fh):\n    fh.truncate(0)\n", ["truncate"]),
    ("import os.path\ndef f(p):\n    os.remove(p)\n", ["remove"]),
    ("def f(c):\n    c.execute('delete from trades where id = 1')\n", ["sql-delete:trades"]),
    ("def f(c, t):\n    c.execute(f'DELETE FROM {t}')\n", ["sql-delete:?"]),
    ("def f(c):\n    c.executescript('''\n  DELETE\n  FROM a;\n  DROP TABLE IF EXISTS b;''')\n",
     ["sql-delete:a", "sql-drop:b"]),
    ("def f(c):\n    c.execute('ALTER TABLE a DROP COLUMN note')\n", ["sql-drop:note"]),
    ("def f(c):\n    c.execute('TRUNCATE TABLE a')\n", ["sql-delete:a"]),
    ("def f(c):\n    c.execute('INSERT OR REPLACE INTO a VALUES (1)')\n", ["sql-replace:a"]),
    ("def f(c):\n    c.execute('REPLACE INTO a VALUES (1)')\n", ["sql-replace:a"]),
    ("def f(c, cols):\n    c.execute(f'INSERT OR REPLACE INTO a ({cols}) VALUES (1)')\n",
     ["sql-replace:a"]),
    ("SQL = 'DELETE FROM \"Chat_Turns\" ' 'WHERE x = 1'\n", ["sql-delete:chat_turns"]),
])
def test_every_form_of_delete_is_found(source, kinds):
    assert sorted(kind for _, kind, _ in guard.find_in_source(source)) == sorted(kinds)


@pytest.mark.parametrize("source", [
    "def f(items, x):\n    items.remove(x)\n",
    "def f(s):\n    return s.replace('a', 'b')\n",
    "import os\ndef f(a, b):\n    os.replace(a, b)\n",
    '"""Notes: DELETE FROM users cascades."""\n',
    'def f():\n    """DROP TABLE is never run here."""\n    return 1\n',
    "SCHEMA = 'user_id TEXT REFERENCES users(user_id) ON DELETE CASCADE'\n",
    "# os.remove(path) would lose the record\n",
    "def remove(x):\n    return x\ndef f(x):\n    return remove(x)\n",
])
def test_what_is_not_a_delete_is_left_alone(source):
    assert guard.find_in_source(source) == []


def test_one_delete_cannot_be_swapped_for_another(tmp_path):
    _tree(tmp_path, "def f(c):\n    c.execute('DELETE FROM error_issues_archive')\n")
    listed = "core/thing.py | f | sql-delete:error_issues | 1 | kept | copied to the archive first"

    problems = guard.check(tmp_path, _allow(tmp_path, listed))

    assert [p.split(":")[0] for p in problems] == ["NEW delete", "STALE entry"]


def test_a_new_delete_cannot_be_listed_as_pending(tmp_path):
    _tree(tmp_path, "def f(p):\n    p.unlink()\n")
    line = "core/thing.py | f | unlink | 1 | pending | a later step will archive it"

    [problem] = guard.check(tmp_path, _allow(tmp_path, line))

    assert "'pending' is only for the records still deleted" in problem


def test_the_pending_places_and_the_lists_pending_lines_are_the_same():
    # Step B takes a place out of both as it archives it.
    listed = {tuple(part.strip() for part in line.split("|")[:3])
              for line in guard.ALLOWLIST.read_text(encoding="utf-8").splitlines()
              if line and not line.startswith("#") and line.split("|")[4].strip() == "pending"}
    assert listed == set(guard.PENDING)


ENTRY = "core/thing.py | f | unlink | {n} | temp | the half-written file this made"
TWO = "def f(a, b):\n    a.unlink()\n    b.unlink()\n"


def test_a_listed_delete_passes_and_one_more_than_listed_fails(tmp_path):
    _tree(tmp_path, TWO)
    assert guard.check(tmp_path, _allow(tmp_path, ENTRY.format(n=2))) == []
    [problem] = guard.check(tmp_path, _allow(tmp_path, ENTRY.format(n=1)))
    assert "2 found, 1 allowed" in problem


def test_an_entry_with_nothing_behind_it_fails(tmp_path):
    _tree(tmp_path, TWO)
    stale = "core/gone.py | g | rmtree | 1 | temp | a folder this code made once"
    problems = guard.check(tmp_path, _allow(tmp_path, ENTRY.format(n=3), stale))
    assert [p.split(":")[0] for p in problems] == ["STALE entry", "STALE entry"]


@pytest.mark.parametrize("line, says", [
    ("core/thing.py | f | unlink | 2 | rubbish | the half-written file this made", "unknown class"),
    ("core/thing.py | f | unlink | 2 | temp | tidy up", "give the reason"),
    ("core/thing.py | f | unlink | none | temp | the half-written file this made", "count"),
    ("core/thing.py | f | unlink | 2 | temp", "needs 'path"),
])
def test_a_line_without_a_class_a_count_or_a_reason_fails(tmp_path, line, says):
    _tree(tmp_path, TWO)
    assert any(says in problem for problem in guard.check(tmp_path, _allow(tmp_path, line)))


def test_two_entries_for_one_place_fail(tmp_path):
    _tree(tmp_path, TWO)
    problems = guard.check(tmp_path, _allow(tmp_path, ENTRY.format(n=1), ENTRY.format(n=2)))
    assert any("a second entry" in p for p in problems)


def test_a_missing_list_fails(tmp_path):
    assert "missing" in guard.check(tmp_path, tmp_path / "nowhere.txt")[0]


def test_ci_runs_the_guard():
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "run: python scripts/ci/check_deletions.py" in workflow
