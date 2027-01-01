"""DATA-1: which copies stay, how large each store is, when the volume is full,
and the brake that stops the console archive before it is."""
from __future__ import annotations

import base64
import json
import logging
import shutil
import sqlite3
from collections import namedtuple
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from core.config import settings
from core.ops.watchdog import checks
from services.data import backup, offsite
from services.data.stores import console_archive as ca
from services.data.stores import log_store, store_sizes

MB = 1_000_000
Usage = namedtuple("Usage", "total used free")


# -- the off-site rota ----------------------------------------------------------------------

class Bucket:
    """A store that only holds names."""

    def __init__(self) -> None:
        self.names: set[str] = set()

    def list(self):
        return sorted(self.names)

    def delete(self, name):
        self.names.remove(name)

    def add(self, day: date, clock: str = "180000") -> str:
        name = f"stockagent-backup-{day:%Y%m%d}-{clock}.zip"
        self.names |= {name + offsite.ENC_SUFFIX, name + offsite.SIDECAR_SUFFIX}
        return name

    def days(self) -> list[date]:
        return [datetime.strptime(n[18:26], "%Y%m%d").date()
                for n in self.list() if n.endswith(offsite.ENC_SUFFIX)]


def test_a_walk_through_430_nights_keeps_23_copies_that_reach_back_a_year():
    bucket, start = Bucket(), date(2026, 12, 29)
    for n in range(430):
        today = start + timedelta(days=n)
        bucket.add(today)
        offsite.prune_remote(bucket, keep=7)
        held = bucket.days()
        ages = sorted((today - d).days for d in held)
        assert len(bucket.names) == 2 * len(held)              # never a manifest without its copy
        assert len(held) <= 23
        assert ages[:7] == list(range(min(n + 1, 7)))          # the last 7 nights, each one
        if n >= 35:                                            # then a week apart at most
            assert all(b - a <= 7 for a, b in zip(ages[6:], ages[7:11]))
        assert all(b - a <= 35 for a, b in zip(ages, ages[1:]))      # then a month apart
        if 33 <= n <= 365:                                     # the first full month is still held
            assert min(held) <= date(2027, 1, 31)
        if n >= 410:
            assert len(held) == 23 and ages[-1] >= 330


def test_missed_nights_do_not_use_up_the_nights_kept():
    bucket, start = Bucket(), date(2027, 3, 1)
    kept = [bucket.add(start + timedelta(days=n)) for n in (0, 1, 2, 9, 10, 11, 12)]
    assert offsite.prune_remote(bucket, keep=7) == 0
    assert len(bucket.days()) == len(kept)


def test_two_copies_of_one_night_count_once_and_the_newer_stays():
    bucket = Bucket()
    bucket.add(date(2027, 3, 1), "180000")
    bucket.add(date(2027, 3, 1), "193000")
    assert offsite.prune_remote(bucket, keep=7) == 1
    assert [n[27:33] for n in bucket.list()] == ["193000", "193000"]


def test_a_name_without_a_real_date_is_never_dropped():
    odd = "stockagent-backup-20269999-180000.zip"
    names = [odd] + [f"stockagent-backup-202703{d:02d}-180000.zip" for d in range(1, 29)]
    assert odd in offsite.rota(names, 1)


# -- the local copies -----------------------------------------------------------------------

@pytest.fixture()
def data_dir(tmp_path):
    data = tmp_path / "vol"
    data.mkdir()
    conn = sqlite3.connect(data / "scores.db")
    conn.execute("CREATE TABLE s (x)")
    conn.executemany("INSERT INTO s VALUES (?)", [(1,), (2,), (3,)])
    conn.commit()
    conn.close()
    return data


@pytest.mark.parametrize("offsite_ok, left", [(True, 3), (False, 7)])
def test_three_local_copies_stay_only_when_tonight_is_confirmed_off_site(
        data_dir, tmp_path, monkeypatch, offsite_ok, left):
    dest = data_dir / "backups"
    dest.mkdir()
    for day in range(1, 10):
        (dest / f"stockagent-backup-202609{day:02d}-180000.zip").write_bytes(b"old")
    monkeypatch.setattr(settings, "BACKUP_OFFSITE_TARGET", "dir" if offsite_ok else "")
    monkeypatch.setattr(settings, "BACKUP_OFFSITE_DIR", str(tmp_path / "elsewhere"))
    monkeypatch.setattr(settings, "BACKUP_ENCRYPTION_KEY",
                        base64.b64encode(bytes(range(32))).decode())
    summary = backup.run_backup_job(data_dir=data_dir)
    assert summary["offsite_confirmed"] is offsite_ok
    archives = backup.list_archives(dest)
    assert len(archives) == left and archives[-1].name == Path(summary["archive"]).name


# -- the nightly sizes ----------------------------------------------------------------------

def test_every_byte_is_counted_once_and_rows_are_counted(data_dir):
    (data_dir / "scores.db-wal").write_bytes(b"w" * 100)
    for name, body in {"logs/console/a.log": b"x" * 10, "logs/console/b.log.gz": b"y" * 5,
                       "logs/runs.jsonl": b"{}\n{}\n", "archive/news/2026.json": b"{}",
                       "portfolio/someone/transactions.jsonl": b"{}\n{}\n{}\n",
                       "bad/broken.db": b"SQLite format 3\x00" + b"\xff" * 200}.items():
        (data_dir / name).parent.mkdir(parents=True, exist_ok=True)
        (data_dir / name).write_bytes(body)
    on_disk = sum(p.stat().st_size for p in data_dir.rglob("*") if p.is_file())
    sizes = {s["store"]: s for s in store_sizes.measure(data_dir)}
    assert set(sizes) == {"scores.db", "logs", "logs/console", "archive/news", "portfolio", "bad"}
    assert sum(s["bytes"] for s in sizes.values()) == on_disk
    assert (sizes["scores.db"]["files"], sizes["scores.db"]["rows"]) == (2, 3)
    assert sizes["portfolio"]["rows"] == 3 and sizes["logs"]["rows"] == 2
    assert sizes["logs/console"]["rows"] is None                # nothing to count
    assert sizes["bad"]["rows"] is None and sizes["bad"]["bytes"] > 200     # unknown, not 0


def test_a_night_is_kept_once_and_read_back(data_dir):
    # Far ahead: a test that runs the backup job may have kept today's sizes before.
    assert store_sizes.record_store_sizes(data_dir, "2099-01-02")
    assert store_sizes.record_store_sizes(data_dir, "2099-01-02")
    rows = log_store.store_size_rows("2099-01-01")
    assert [(r["day"], r["store"], r["rows"]) for r in rows] == [("2099-01-02", "scores.db", 3)]
    assert log_store.store_size_rows("2099-01-03") == []


def test_the_backup_job_keeps_the_sizes_also_when_the_backup_fails(monkeypatch):
    from types import SimpleNamespace
    from services.scheduler.python.scheduler import AutomobileScheduler
    kept = []
    monkeypatch.setattr(store_sizes, "record_store_sizes", lambda: kept.append(1))

    def fail():
        raise backup.BackupError("drill failed")
    monkeypatch.setattr(backup, "run_backup_job", fail)
    with pytest.raises(backup.BackupError):
        AutomobileScheduler._backup_job(SimpleNamespace())
    assert kept == [1]


# -- the date the volume is full --------------------------------------------------------------

def _nights(count: int, today: date, **stores) -> list[dict]:
    """`count` nights up to the one before `today`; each store is a function of the night."""
    return [{"day": (today - timedelta(days=count - n)).isoformat(), "store": store,
             "bytes": int(size(n)), "files": 1, "rows": None}
            for n in range(count) for store, size in stores.items()]


def test_a_volume_that_fills_at_a_known_pace_gives_the_right_date():
    today = date(2027, 3, 1)
    rows = _nights(30, today, a=lambda n: 100 * MB + 10 * MB * n, b=lambda n: 50 * MB + 4 * MB * n)
    found = store_sizes.growth(rows, room_bytes=1400 * MB, today=today)
    assert found.bytes_per_day == pytest.approx(14 * MB)
    assert found.days_left == 100 and found.full_on == "2027-06-09"
    assert found.fastest == [("a", 10 * MB), ("b", 4 * MB)] and found.doubled == []


def test_a_clean_up_never_hides_what_still_grows():
    today = date(2027, 3, 1)
    rows = _nights(30, today, a=lambda n: 100 * MB + 10 * MB * n,
                   cleaned=lambda n: 900 * MB if n < 20 else 10 * MB)
    assert store_sizes.growth(rows, room_bytes=1000 * MB, today=today).days_left == 100


def test_a_short_history_names_no_date():
    today = date(2027, 3, 1)
    found = store_sizes.growth(_nights(5, today, a=lambda n: 10 * MB * (n + 1)),
                               room_bytes=MB, today=today)
    assert found.days_left is None and "not known yet" in found.text
    assert store_sizes.growth([], room_bytes=MB, today=today).days_left is None


def _run_check(monkeypatch, rows, free_mb):
    monkeypatch.setattr(checks, "_store_size_rows", lambda: rows)
    monkeypatch.setattr(checks, "_now_ist", lambda: datetime(2027, 3, 1, 6, 30, tzinfo=ca.IST))
    monkeypatch.setattr(shutil, "disk_usage", lambda p: Usage(4838 * MB, 0, free_mb * MB))
    monkeypatch.setattr(settings, "VOLUME_FREE_WARN_MB", 500, raising=False)
    monkeypatch.setattr(settings, "VOLUME_WARN_DAYS_AHEAD", 60, raising=False)
    return checks.run_check("volume_free_space")


@pytest.mark.parametrize("free_mb, state", [(500 + 14 * 60, "pending"), (500 + 14 * 61, "satisfied")])
def test_the_morning_check_warns_60_days_ahead_once_a_week(monkeypatch, free_mb, state):
    rows = _nights(30, date(2027, 3, 1), a=lambda n: 100 * MB + 14 * MB * n)
    result = _run_check(monkeypatch, rows, free_mb)
    assert result.state == state
    assert "It grows about 420 MB a month" in result.detail
    assert result.evidence["growth"]["days_left"] == (free_mb - 500) // 14
    json.dumps(result.evidence)
    if state == "pending":
        assert result.repeat_days == 7 and "2027-04-30" in result.detail


def test_a_store_that_doubles_in_a_night_is_named(monkeypatch):
    rows = _nights(10, date(2027, 3, 1), calm=lambda n: 100 * MB + n,
                   loud=lambda n: 30 * MB if n < 9 else 61 * MB,
                   small=lambda n: MB if n < 9 else 3 * MB)
    result = _run_check(monkeypatch, rows, 4000)
    assert result.state == "pending"
    assert "data/loud doubled in a night: 30 MB on 2027-02-27, 61 MB on 2027-02-28" in result.detail
    assert "small" not in result.detail.split(". ")[0] and "calm" not in result.detail.split(". ")[0]


# -- the brake --------------------------------------------------------------------------------

class Disk:
    def __init__(self, monkeypatch, free_mb: int) -> None:
        self.free_mb = free_mb
        monkeypatch.setattr(ca, "_free_bytes", lambda folder: self.free_mb * MB)
        monkeypatch.setattr(settings, "LOG_ARCHIVE_STOP_FREE_MB", 300, raising=False)


def _archive(tmp_path):
    clock = [datetime(2027, 3, 1, 12, 0, tzinfo=ca.IST).timestamp()]
    handler = ca.ConsoleArchiveHandler(tmp_path / "console", clock=lambda: clock[0], background=False)

    def say(text, later=0.0):
        clock[0] += later
        record = logging.LogRecord("core.test", logging.INFO, __file__, 1, text, (), None)
        record.created = clock[0]
        handler.handle(record)

    def lines():
        return (tmp_path / "console" / "2027-03-01.log").read_text(encoding="utf-8").splitlines()
    return say, lines


def test_the_archive_stops_with_one_marker_and_goes_on_when_there_is_room(tmp_path, monkeypatch):
    disk = Disk(monkeypatch, 301)
    say, lines = _archive(tmp_path)
    say("before")
    disk.free_mb = 299
    for n in range(500):
        say(f"loop {n}", later=1.0)
    stopped = lines()
    assert "before" in stopped[0]
    assert sum("STOPPED: the volume has 299 MB free, under the 300 MB line" in x for x in stopped) == 1
    assert sum("loop" in x for x in stopped) <= ca.SPACE_EVERY_S       # at most one look's worth
    disk.free_mb = 320                                                  # over the line, not by enough
    say("still stopped", later=10)
    assert lines() == stopped
    disk.free_mb = 351
    say("after", later=10)
    assert "GOES ON" in lines()[-2] and "after" in lines()[-1]
    kept = sum("loop" in x for x in stopped)
    assert f"{500 - kept + 1} record(s)" in lines()[-2]


def test_the_stop_deletes_nothing_and_is_said_outside_the_archive(tmp_path, monkeypatch, caplog):
    old = tmp_path / "console" / "2027-02-01.log.gz"
    old.parent.mkdir()
    old.write_bytes(b"old")
    Disk(monkeypatch, 100)
    say, lines = _archive(tmp_path)
    with caplog.at_level(logging.WARNING, logger=ca.__name__):
        say("one")
        for thread in __import__("threading").enumerate():
            if thread.name == ca.COMPLAINT_THREAD:
                thread.join(5)
    assert old.read_bytes() == b"old" and len(lines()) == 1
    assert any("STOPPED" in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize("limit, unreadable", [(0, False), (300, True)])
def test_no_brake_when_it_is_off_or_the_volume_cannot_be_read(tmp_path, monkeypatch, limit, unreadable):
    Disk(monkeypatch, 1)
    monkeypatch.setattr(settings, "LOG_ARCHIVE_STOP_FREE_MB", limit, raising=False)
    if unreadable:
        def gone(folder):
            raise OSError("gone")
        monkeypatch.setattr(ca, "_free_bytes", gone)
    say, lines = _archive(tmp_path)
    say("kept")
    assert len(lines()) == 1 and "kept" in lines()[0]


def test_free_space_is_read_before_the_folder_exists(tmp_path):
    assert ca._free_bytes(tmp_path / "not" / "there") == shutil.disk_usage(tmp_path).free \
        or ca._free_bytes(tmp_path / "not" / "there") > 0


def test_the_shipped_settings():
    import yaml
    shipped = yaml.safe_load((Path(__file__).resolve().parents[3] / "config.yaml").read_text("utf-8"))
    assert shipped["logging"]["console_archive"]["stop_below_free_mb"] == 300
    assert shipped["watchdog"]["volume_warn_days_ahead"] == 60
    assert (backup.BACKUP_KEEP, backup.BACKUP_KEEP_ALONE) == (3, 7)
    assert (offsite.DEFAULT_KEEP, offsite.KEEP_WEEKS, offsite.KEEP_MONTHS) == (7, 4, 12)
