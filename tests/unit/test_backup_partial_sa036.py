"""SA-036 step C — one bad file no longer stops the nightly backup, and local
rotation keeps the last archive that passed its drill (SA-007 review F2, I1).

Independent invariants. Expected values come from the fixture (the bytes
written, the rows inserted, the names chosen here), never from the code under
test, and each bad database is really corrupted on disk, three ways:

- the file has SQLite's header and garbage after it, so the snapshot itself
  fails ("file is not a database");
- a valid database whose index page is overwritten, so integrity_check
  raises ("database disk image is malformed", the review's probe P2);
- a valid database whose index holds a wrong key, so integrity_check answers
  with text ("row 8 missing from index ...") instead of "ok".

In every case the night still produces an archive with every other file, the
ledgers byte for byte; the bad database is named (manifest, sidecar, drill,
status, the job's partial outcome, the watchdog). Such an archive passed its
drill, so it goes off-site (the decision recorded in the receipt), and a
failed drill still never does. Rotation never deletes the newest archive that
passed its drill, nor the newest that passed with nothing left out.
"""
from __future__ import annotations

import base64
import functools
import itertools
import json
import os
import sqlite3
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core.ops.watchdog import checks as C
from services.data import backup, offsite, restore

KEY = base64.b64encode(bytes(range(32))).decode()
LEDGER = (b'{"txn_id": "t0", "cash_before": 100.0, "cash_after": 90.0}\n'
          b'{"txn_id": "t1", "cash_before": 90.0, "cash_after": 75.5}\n')
ADVICE = b'{"ticker": "SUZLON", "action": "HOLD"}\n'


# --------------------------------------------------------------------------
# Fixtures: a volume, and three real ways a database goes bad
# --------------------------------------------------------------------------

def _garbage_db(path: Path) -> str:
    path.write_bytes(b"SQLite format 3\x00" + os.urandom(4000))
    return "file is not a database"


def _broken_index_page_db(path: Path) -> str:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA page_size=1024")
    conn.execute("CREATE TABLE t (k TEXT PRIMARY KEY, v)")
    conn.executemany("INSERT INTO t VALUES (?, ?)", [(f"k{i:04d}", "x" * 50) for i in range(400)])
    conn.commit()
    root = conn.execute("SELECT rootpage FROM sqlite_master WHERE type = 'index'").fetchone()[0]
    conn.close()
    raw = bytearray(path.read_bytes())
    raw[(root - 1) * 1024] = 0xFF                    # the index root page's type byte
    path.write_bytes(bytes(raw))
    return "malformed"


def _wrong_index_key_db(path: Path) -> str:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE t (k TEXT PRIMARY KEY, v)")
    conn.executemany("INSERT INTO t VALUES (?, ?)", [(f"k{i:04d}", "x") for i in range(20)])
    conn.commit()
    root = conn.execute("SELECT rootpage FROM sqlite_master WHERE type = 'index'").fetchone()[0]
    size = conn.execute("PRAGMA page_size").fetchone()[0]
    conn.close()
    raw = bytearray(path.read_bytes())
    at = raw.index(b"k0007", (root - 1) * size, root * size)
    raw[at + 1] = ord("9")                           # k0007 -> k9007, in the index only
    path.write_bytes(bytes(raw))
    return "missing from index"


CORRUPTIONS = {"snapshot fails": _garbage_db, "integrity raises": _broken_index_page_db,
               "integrity answers": _wrong_index_key_db}


@pytest.fixture()
def data_dir(tmp_path):
    """A healthy ledger, a healthy database, and room for a bad one."""
    d = tmp_path / "data"
    user = d / "portfolio" / "primary"
    user.mkdir(parents=True)
    (user / "transactions.jsonl").write_bytes(LEDGER)
    (user / "advice_ledger.jsonl").write_bytes(ADVICE)
    (user / "portfolio.json").write_text('{"cash_deployable": 75.5}')
    conn = sqlite3.connect(d / "users.db")
    conn.execute("CREATE TABLE users (user_id TEXT PRIMARY KEY)")
    conn.executemany("INSERT INTO users VALUES (?)", [("primary",), ("u2",), ("u3",)])
    conn.commit()
    conn.close()
    return d


@pytest.fixture()
def clock(monkeypatch):
    """Distinct archive names for several nights in one test."""
    base = datetime.now(timezone.utc).replace(microsecond=0)
    ticks = itertools.count()

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return base + timedelta(seconds=next(ticks))
    monkeypatch.setattr(backup, "datetime", Clock)


def _manifest(archive: Path) -> dict:
    with zipfile.ZipFile(archive) as z:
        return json.loads(z.read(backup.MANIFEST_NAME))


def _sidecar(archive: Path) -> dict:
    return json.loads(backup.sidecar_path(archive).read_text())


def _rezip(src: Path, dst: Path, manifest: dict, sidecar_update: dict | None = None) -> None:
    """Copy an archive with a replaced manifest and a VALID sidecar, so only
    the drill's manifest checks can catch the change."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for name in zin.namelist():
            data = (json.dumps(manifest).encode() if name == backup.MANIFEST_NAME
                    else zin.read(name))
            zout.writestr(name, data)
    side = _sidecar(src)
    side.update(sidecar_update or {})
    side.update(archive=dst.name, **backup.file_digest(dst))
    backup.sidecar_path(dst).write_text(json.dumps(side))


# --------------------------------------------------------------------------
# The archive: everything else goes in, the bad database is named
# --------------------------------------------------------------------------

@pytest.mark.parametrize("how", sorted(CORRUPTIONS))
def test_a_bad_database_leaves_every_other_file_archived(data_dir, how):
    expected_error = CORRUPTIONS[how](data_dir / "atlas.db")
    archive = backup.create_backup_archive(data_dir=data_dir)

    with zipfile.ZipFile(archive) as z:
        names = set(z.namelist())
        assert z.read("portfolio/primary/transactions.jsonl") == LEDGER
        assert z.read("portfolio/primary/advice_ledger.jsonl") == ADVICE
        users = z.read("users.db")
    assert "atlas.db" not in names
    restored = data_dir.parent / "users-restored.db"
    restored.write_bytes(users)
    assert sqlite3.connect(restored).execute("SELECT COUNT(*) FROM users").fetchone()[0] == 3

    manifest = _manifest(archive)
    assert [e["path"] for e in manifest["not_archived"]] == ["atlas.db"]
    assert manifest["not_archived"][0]["kind"] == "sqlite"
    assert expected_error in manifest["not_archived"][0]["error"]
    assert "atlas.db" not in {e["path"] for e in manifest["files"]}
    side = _sidecar(archive)
    assert side["not_archived"] == ["atlas.db"]
    assert side["files"] == 4                         # 2 ledgers, portfolio.json, users.db


@pytest.mark.parametrize("how", sorted(CORRUPTIONS))
def test_the_drill_passes_and_names_the_file_left_out(data_dir, how):
    CORRUPTIONS[how](data_dir / "atlas.db")
    archive = backup.create_backup_archive(data_dir=data_dir)
    result = restore.verify_archive(archive, protected=(data_dir,))
    assert result.ok and not result.clean, result.as_dict()
    assert result.warnings[0].startswith("atlas.db: NOT archived")
    assert result.checked["not_archived"] == 1 and result.checked["files"] == 4


def test_a_healthy_volume_lists_nothing_and_drills_clean(data_dir):
    archive = backup.create_backup_archive(data_dir=data_dir)
    assert _manifest(archive)["not_archived"] == [] and _sidecar(archive)["not_archived"] == []
    result = restore.verify_archive(archive, protected=(data_dir,))
    assert result.clean and result.checked["not_archived"] == 0


def test_two_bad_databases_are_both_named(data_dir):
    _garbage_db(data_dir / "atlas.db")
    (data_dir / "chat").mkdir()
    _wrong_index_key_db(data_dir / "chat" / "chat.db")
    archive = backup.create_backup_archive(data_dir=data_dir)
    assert sorted(e["path"] for e in _manifest(archive)["not_archived"]) == ["atlas.db",
                                                                            "chat/chat.db"]
    assert restore.verify_archive(archive, protected=(data_dir,)).checked["not_archived"] == 2


def test_an_unreadable_ledger_is_named_and_the_rest_archived(data_dir, monkeypatch):
    ledger = data_dir / "portfolio/primary/advice_ledger.jsonl"
    real = backup._stable_read

    def refuse(path, attempts=3):
        if path == ledger:
            raise PermissionError(13, "Permission denied", str(path))
        return real(path, attempts)
    monkeypatch.setattr(backup, "_stable_read", refuse)
    archive = backup.create_backup_archive(data_dir=data_dir)
    left = _manifest(archive)["not_archived"]
    assert [(e["path"], e["kind"]) for e in left] == [("portfolio/primary/advice_ledger.jsonl",
                                                       "ledger")]
    assert "PermissionError" in left[0]["error"]
    with zipfile.ZipFile(archive) as z:
        assert z.read("portfolio/primary/transactions.jsonl") == LEDGER


def test_a_file_that_vanished_after_listing_is_skipped_not_failed(data_dir, monkeypatch):
    gone = data_dir / "portfolio/primary/portfolio.json"
    real = backup._stable_read

    def vanish(path, attempts=3):
        if path == gone:
            path.unlink()
        return real(path, attempts)
    monkeypatch.setattr(backup, "_stable_read", vanish)
    archive = backup.create_backup_archive(data_dir=data_dir)
    assert _manifest(archive)["not_archived"] == []
    assert "portfolio/primary/portfolio.json" not in zipfile.ZipFile(archive).namelist()
    assert restore.verify_archive(archive, protected=(data_dir,)).clean


def test_an_error_writing_the_zip_still_aborts_the_whole_archive(data_dir, monkeypatch):
    """Only the reading side is forgiven: a half-written zip is never kept."""
    def disk_full(self, *args, **kwargs):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(zipfile.ZipFile, "write", disk_full)
    with pytest.raises(OSError):
        backup.create_backup_archive(data_dir=data_dir)
    assert list((data_dir / "backups").iterdir()) == []


# --------------------------------------------------------------------------
# The drill keeps the list honest
# --------------------------------------------------------------------------

def test_an_archive_made_before_step_c_still_drills_clean(data_dir, tmp_path):
    archive = backup.create_backup_archive(data_dir=data_dir)
    old_manifest = {k: v for k, v in _manifest(archive).items() if k != "not_archived"}
    old = tmp_path / "stockagent-backup-20260901-180000.zip"
    _rezip(archive, old, old_manifest)
    side = _sidecar(old)
    del side["not_archived"]
    backup.sidecar_path(old).write_text(json.dumps(side))
    result = restore.verify_archive(old, protected=(data_dir,))
    assert result.clean, result.as_dict()


@pytest.mark.parametrize("tamper, needle", [
    (lambda m: m.update(not_archived=[{"path": "users.db", "error": "x"}]), "also as archived"),
    (lambda m: m.update(not_archived="atlas.db"), "not a list"),
    (lambda m: m.update(not_archived=[{"error": "no path"}]), "unreadable not_archived entry"),
])
def test_a_self_contradicting_list_fails_the_drill(data_dir, tmp_path, tamper, needle):
    archive = backup.create_backup_archive(data_dir=data_dir)
    manifest = _manifest(archive)
    tamper(manifest)
    bad = tmp_path / "stockagent-backup-20260902-180000.zip"
    _rezip(archive, bad, manifest)
    result = restore.verify_archive(bad, protected=(data_dir,))
    assert not result.ok and any(needle in e for e in result.errors), result.as_dict()


def test_a_sidecar_that_hides_a_file_left_out_fails_the_drill(data_dir, tmp_path):
    _garbage_db(data_dir / "atlas.db")
    archive = backup.create_backup_archive(data_dir=data_dir)
    bad = tmp_path / "stockagent-backup-20260903-180000.zip"
    _rezip(archive, bad, _manifest(archive), {"not_archived": []})
    result = restore.verify_archive(bad, protected=(data_dir,))
    assert any("disagree on the files not archived" in e for e in result.errors)


# --------------------------------------------------------------------------
# The night: off-site, status, the job's outcome, the watchdog
# --------------------------------------------------------------------------

@pytest.fixture()
def dir_target(tmp_path, monkeypatch):
    root = tmp_path / "second-disk"
    for name, value in {"BACKUP_OFFSITE_TARGET": "dir", "BACKUP_ENCRYPTION_KEY": KEY,
                        "BACKUP_OFFSITE_DIR": str(root)}.items():
        monkeypatch.setattr(f"core.config.settings.{name}", value, raising=False)
    return root


@pytest.fixture()
def no_email(monkeypatch):
    def _refuse(*args, **kwargs):
        raise AssertionError("the backup job tried to send an email")
    monkeypatch.setattr("core.delivery.channels.send_email", _refuse)
    monkeypatch.setattr("core.delivery.channels.send_email_result", _refuse)


def test_the_night_with_a_bad_database_goes_off_site_and_restores_the_ledgers(
        data_dir, dir_target, no_email, tmp_path, monkeypatch):
    _broken_index_page_db(data_dir / "atlas.db")
    summary = backup.run_backup_job(data_dir=data_dir)          # no raise

    assert [e["path"] for e in summary["not_archived"]] == ["atlas.db"]
    assert summary["drill_ok"] is True and summary["offsite_confirmed"] is True
    assert summary["files"] == 4
    status = json.loads((data_dir / "backups" / backup.STATUS_NAME).read_text())
    assert [e["path"] for e in status["not_archived"]] == ["atlas.db"]
    assert "malformed" in status["not_archived"][0]["error"]

    # The off-site copy alone restores the ledgers and still names the gap.
    cfg = offsite.OffsiteConfig(target="dir", encryption_key=KEY, dir_path=str(dir_target))
    got = offsite.fetch(None, tmp_path / "download", cfg, data_dir=data_dir)
    result = restore.verify_archive(got, tmp_path / "restored", protected=(data_dir,))
    assert result.ok and result.warnings[0].startswith("atlas.db: NOT archived")
    assert (tmp_path / "restored/portfolio/primary/transactions.jsonl").read_bytes() == LEDGER

    monkeypatch.setattr(C, "_DATA_DIR", data_dir)
    r = C.run_check("backup_recoverable")
    assert r.state == "pending" and r.repeat_days == 1
    assert "atlas.db could not be archived" in r.detail and "malformed" in r.detail
    assert "confirmed off-site" in r.detail and r.evidence["not_archived"] == ["atlas.db"]


def test_a_failed_drill_still_never_leaves_the_volume(data_dir, dir_target, no_email,
                                                     monkeypatch):
    _garbage_db(data_dir / "atlas.db")
    monkeypatch.setattr(restore, "verify_archive",
                        lambda *a, **k: restore.DrillResult("x", errors=["users.db: bad"]))
    with pytest.raises(backup.BackupError, match="failed its restore drill"):
        backup.run_backup_job(data_dir=data_dir)
    assert not dir_target.exists()


def test_the_scheduler_records_the_night_partial_and_names_the_file(
        data_dir, no_email, monkeypatch):
    """Through the real wrapper and the real job: production today has no
    off-site target, so before step C this night was `ok` or a crash."""
    import services.scheduler.python.job_runs as jr
    import services.scheduler.python.scheduler as sch
    from services.data.stores import job_outcomes as jo

    monkeypatch.setattr("core.config.settings.BACKUP_OFFSITE_TARGET", "", raising=False)
    _garbage_db(data_dir / "atlas.db")
    monkeypatch.setattr(backup, "run_backup_job",
                        functools.partial(backup.run_backup_job, data_dir=data_dir))
    host = sch.AutomobileScheduler.__new__(sch.AutomobileScheduler)
    jr.run_recorded("data_backup_nightly", host._backup_job)
    entry = jo.load_job_outcomes()["data_backup_nightly"]
    assert entry["status"] == "partial"
    assert entry["produced"] == {"archives": 1, "offsite_copies": 0, "files_not_archived": 1}
    assert "not archived: atlas.db" in entry["note"]


@pytest.mark.parametrize("offsite_state, target, phrase", [
    ({"target": "s3", "confirmed": True, "reason": None}, "s3", "confirmed off-site"),
    ({"target": None, "confirmed": False,
      "reason": "not configured: BACKUP_OFFSITE_TARGET is unset"}, None,
     "no off-site target is configured"),
    ({"target": "s3", "confirmed": False, "reason": "HTTP 503"}, "s3", "HTTP 503"),
])
def test_the_watchdog_names_the_file_every_morning(tmp_path, monkeypatch, offsite_state,
                                                   target, phrase):
    now = datetime.now(timezone.utc)
    status = {"last_run_at": (now - timedelta(hours=7)).isoformat(timespec="seconds"),
              "archive": "stockagent-backup-20261129-180000.zip",
              "not_archived": [{"path": "atlas.db", "error": "DatabaseError: malformed"},
                               {"path": "chat/chat.db", "error": "DatabaseError: x"}],
              "drill": {"ok": True, "errors": [], "warnings": ["atlas.db: NOT archived (...)"]},
              "offsite": offsite_state,
              "last_offsite_confirmed_at": None if target is None else
              (now - timedelta(hours=7)).isoformat(timespec="seconds")}
    (tmp_path / "backups").mkdir()
    (tmp_path / "backups" / "backup_status.json").write_text(json.dumps(status))
    monkeypatch.setattr(C, "_DATA_DIR", tmp_path)
    r = C.run_check("backup_recoverable")
    assert r.state == "pending" and r.repeat_days == 1          # daily, never the weekly pace
    assert r.detail.startswith("atlas.db could not be archived last night (DatabaseError: "
                               "malformed) (and 1 more)")
    assert phrase in r.detail


# --------------------------------------------------------------------------
# Rotation keeps the last archive that passed its drill (SA-007 I1)
# --------------------------------------------------------------------------

def _night(dest: Path, day: int, drill_ok: bool | None, left_out: list[str] | None = None) -> str:
    name = f"stockagent-backup-202611{day:02d}-180000.zip"
    (dest / name).write_bytes(b"zip")
    side = {"format": backup.FORMAT, "archive": name, "files": 1,
            "not_archived": left_out or []}
    if drill_ok is not None:
        side["drill"] = {"ok": drill_ok, "checked_at": "2026-11-01T18:00:00+00:00"}
    (dest / (name + backup.SIDECAR_SUFFIX)).write_text(json.dumps(side))
    return name


def _left(dest: Path) -> list[str]:
    return sorted(p.name for p in dest.glob("*.zip"))


def test_seven_failed_drills_do_not_delete_the_last_good_archive(tmp_path):
    dest = tmp_path / "backups"
    dest.mkdir()
    good = [_night(dest, d, True) for d in (1, 2)]
    failed = [_night(dest, d, False) for d in range(3, 10)]
    assert backup.prune_backups(dest, keep=7) == 1                # day 1 only
    assert _left(dest) == [good[1]] + failed
    assert (dest / (good[1] + backup.SIDECAR_SUFFIX)).exists()     # its sidecar stays too


def test_the_last_whole_archive_is_kept_while_a_database_is_bad(tmp_path):
    """Day 2 is the last archive with every file; days 3 to 9 passed their
    drill without atlas.db. Day 2 holds the last good atlas.db."""
    dest = tmp_path / "backups"
    dest.mkdir()
    _night(dest, 1, True)
    whole = _night(dest, 2, True)
    partial = [_night(dest, d, True, ["atlas.db"]) for d in range(3, 10)]
    backup.prune_backups(dest, keep=7)
    assert _left(dest) == [whole] + partial


def test_both_the_newest_passed_and_the_newest_whole_are_kept(tmp_path):
    dest = tmp_path / "backups"
    dest.mkdir()
    whole = _night(dest, 1, True)
    passed = _night(dest, 2, True, ["atlas.db"])
    failed = [_night(dest, d, False) for d in range(3, 10)]
    assert backup.prune_backups(dest, keep=7) == 0
    assert _left(dest) == [whole, passed] + failed


@pytest.mark.parametrize("mark", [None, "ok", {"ok": "true"}, {"ok": 1}])
def test_unmarked_or_oddly_marked_archives_rotate_by_count(tmp_path, mark):
    dest = tmp_path / "backups"
    dest.mkdir()
    names = [_night(dest, d, None) for d in range(1, 10)]
    first = dest / (names[0] + backup.SIDECAR_SUFFIX)
    side = json.loads(first.read_text())
    if mark is not None:
        side["drill"] = mark
    first.write_text(json.dumps(side))
    (dest / (names[1] + backup.SIDECAR_SUFFIX)).write_text("{not json")
    assert backup.prune_backups(dest, keep=7) == 2
    assert _left(dest) == names[2:]


def test_eight_failed_nights_through_the_job_keep_the_first_good_one(data_dir, no_email,
                                                                    clock, monkeypatch):
    first = Path(backup.run_backup_job(data_dir=data_dir)["archive"]).name
    assert _sidecar(data_dir / "backups" / first)["drill"]["ok"] is True
    monkeypatch.setattr(restore, "verify_archive",
                        lambda *a, **k: restore.DrillResult("x", errors=["schema differs"]))
    for _ in range(8):
        with pytest.raises(backup.BackupError):
            backup.run_backup_job(data_dir=data_dir)
    left = _left(data_dir / "backups")
    assert len(left) == 8 and left[0] == first                    # 7 newest + the good one
    assert all(_sidecar(data_dir / "backups" / n)["drill"]["ok"] is False for n in left[1:])


def test_an_unmarkable_sidecar_never_breaks_the_night(tmp_path):
    archive = tmp_path / "stockagent-backup-20261101-180000.zip"
    archive.write_bytes(b"zip")
    assert backup.mark_drill(archive, True) is False              # no sidecar: no raise
    backup.sidecar_path(archive).write_text("[1, 2]")
    assert backup.mark_drill(archive, True) is False              # not an object: no raise
