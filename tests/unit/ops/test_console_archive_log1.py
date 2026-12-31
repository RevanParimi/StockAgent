"""LOG-1: the console archive on the volume.

Each property is checked from outside: what is in the files after logging
through the handler, with real second processes for "two workers"."""
from __future__ import annotations

import gzip
import json
import logging
import os
import re
import subprocess
import sys
import textwrap
import threading
import time
import warnings
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from filelock import FileLock
from uvicorn.config import LOGGING_CONFIG

from core.config import settings
from services.data.stores import console_archive as ca
from services.data.stores import log_store

REPO = Path(__file__).resolve().parents[3]


def _epoch(text: str) -> float:
    """"2026-11-29 18:29:59" in UTC, as seconds."""
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp()


def _ist(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=ca.IST)


class Clock:
    def __init__(self, text: str) -> None:
        self.now = _ist(text).timestamp()

    def __call__(self) -> float:
        return self.now


# The loggers uvicorn's own logging setup cuts off from the root: read from
# uvicorn, not from the module under test.
_CUT_OFF = sorted(name for name, conf in LOGGING_CONFIG["loggers"].items()
                  if conf.get("propagate") is False)


def _handler(directory: Path, at: str = "2026-11-30 12:00:00") -> ca.ConsoleArchiveHandler:
    return ca.ConsoleArchiveHandler(directory, clock=Clock(at), background=False)


def _record(message, *args, level=logging.INFO, name="core.test", at: str | None = None,
            exc_info=None) -> logging.LogRecord:
    record = logging.LogRecord(name, level, __file__, 1, message, args, exc_info)
    if at is not None:
        record.created = _ist(at).timestamp()
        record.msecs = 0
    return record


def _read(path: Path) -> str:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            return stream.read()
    return path.read_text(encoding="utf-8")


def _let_complaints_land() -> None:
    """The archive says its failures from a thread of their own."""
    for thread in threading.enumerate():
        if thread.name == ca.COMPLAINT_THREAD:
            thread.join(10)


_THREAD_CAP = 6


def _capped_threads(monkeypatch) -> list[threading.Thread]:
    """Give the archive a `threading` that refuses to start more than
    _THREAD_CAP threads, and return the ones it started. The box allows 1,000
    in all and an uncapped version of these cases filled it on 30 Nov 2026, so
    a chain of threads is stopped here and counted."""
    guard, asked, started = threading.Lock(), [], []

    class Capped(threading.Thread):
        def start(self) -> None:
            with guard:
                if len(asked) >= _THREAD_CAP:
                    raise RuntimeError("the test's thread cap")
                asked.append(self)
            super().start()
            started.append(self)

    monkeypatch.setattr(ca, "threading", SimpleNamespace(
        Thread=Capped, current_thread=threading.current_thread, local=threading.local))
    return started


def _join_all(started: list[threading.Thread]) -> None:
    """Join them in order. A thread has listed its children before it ends."""
    done = 0
    while done < len(started):
        started[done].join(10)
        assert not started[done].is_alive(), started[done].name
        done += 1


def _names(directory: Path) -> list[str]:
    return sorted(p.name for p in directory.iterdir() if p.name != ca.LOCK_NAME)


@pytest.fixture()
def logging_state():
    """Restore the root and uvicorn loggers and warnings.showwarning."""
    watched = [logging.getLogger()] + [logging.getLogger(n) for n in _CUT_OFF]
    saved = [(lg, lg.handlers[:], lg.level, lg.propagate) for lg in watched]
    shown = warnings.showwarning
    yield
    for lg, handlers, level, propagate in saved:
        lg.handlers, lg.propagate = handlers, propagate
        lg.setLevel(level)
    warnings.showwarning = shown


# ---------------------------------------------------------------------------
# What is written, and under which day
# ---------------------------------------------------------------------------

class TestWrites:
    def test_info_and_above_are_written_with_time_level_process_and_logger(self, tmp_path):
        handler = _handler(tmp_path)
        handler.handle(_record("job %s started", "daily_review", at="2026-11-30 16:30:00"))
        text = _read(tmp_path / "2026-11-30.log")
        assert text == (f"2026-11-30 16:30:00.000 IST INFO     [pid {os.getpid()}] "
                        "[core.test] job daily_review started\n")

    def test_debug_is_left_out(self, tmp_path, logging_state):
        root = logging.getLogger()
        root.handlers = [_handler(tmp_path)]
        root.setLevel(logging.DEBUG)
        logging.getLogger("core.test").debug("noise")
        logging.getLogger("core.test").info("kept")
        written = "".join(_read(p) for p in tmp_path.glob("*.log"))
        assert "kept" in written and "noise" not in written

    def test_a_traceback_is_kept_whole(self, tmp_path):
        handler = _handler(tmp_path)
        try:
            raise KeyError("missing-close")
        except KeyError:
            handler.handle(_record("price read failed", level=logging.ERROR,
                                   at="2026-11-30 09:00:00", exc_info=sys.exc_info()))
        text = _read(tmp_path / "2026-11-30.log")
        assert "Traceback (most recent call last)" in text and "KeyError: 'missing-close'" in text

    @pytest.mark.parametrize("utc, day", [
        ("2026-11-29 18:29:59", "2026-11-29"),      # 23:59:59 IST
        ("2026-11-29 18:30:00", "2026-11-30"),      # midnight IST
    ])
    def test_the_file_is_the_ist_day_of_the_record(self, tmp_path, utc, day):
        record = _record("x")
        record.created = _epoch(utc)
        _handler(tmp_path, "2026-11-29 12:00:00").handle(record)   # nothing has ended yet
        assert _names(tmp_path) == [f"{day}.log"]

    def test_a_missing_folder_is_made(self, tmp_path):
        _handler(tmp_path / "logs" / "console").handle(_record("x", at="2026-11-30 10:00:00"))
        assert (tmp_path / "logs" / "console" / "2026-11-30.log").exists()

    def test_the_default_folder_is_on_the_volume_and_follows_logs_dir(self, monkeypatch):
        monkeypatch.delenv("LOGS_DIR", raising=False)
        assert ca.ConsoleArchiveHandler().directory == Path("data/logs/console")
        monkeypatch.setenv("LOGS_DIR", "elsewhere")
        assert ca.ConsoleArchiveHandler().directory == Path("elsewhere/console")

    def test_a_record_that_cannot_be_formatted_is_still_kept(self, tmp_path):
        handler = _handler(tmp_path)
        handler.handle(_record("count %d", "not-a-number", at="2026-11-30 10:00:00"))
        handler.handle(_record("next", at="2026-11-30 10:00:01"))
        today = _read(next(tmp_path.glob("*.log")))
        assert "unformattable record" in today and "count %d" in today and "next" in today


# ---------------------------------------------------------------------------
# Gzipping finished days: nothing is ever lost
# ---------------------------------------------------------------------------

class TestGzip:
    def _day_file(self, folder: Path, day: str, text: str = "line one\nline two\n") -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{day}.log"
        path.write_bytes(text.encode())
        return path

    @pytest.mark.parametrize("now, gzipped", [
        ("2026-11-30 00:14:59", False),      # inside the grace after midnight
        ("2026-11-30 00:15:00", True),
        ("2026-12-02 10:00:00", True),       # a day the service slept through
    ])
    def test_a_day_is_gzipped_once_it_has_ended(self, tmp_path, now, gzipped):
        self._day_file(tmp_path, "2026-11-29")
        ca.compress_finished_days(tmp_path, _ist(now))
        if gzipped:
            assert _names(tmp_path) == ["2026-11-29.log.gz"]
        else:
            assert _names(tmp_path) == ["2026-11-29.log"]
        assert _read(tmp_path / _names(tmp_path)[0]) == "line one\nline two\n"

    @pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
    def test_the_archive_files_are_for_their_owner_only(self, tmp_path):
        old = os.umask(0o022)
        try:
            handler = _handler(tmp_path, "2026-11-30 12:00:00")
            handler.handle(_record("old", at="2026-11-29 10:00:00"))
            ca.compress_finished_days(tmp_path, _ist("2026-11-30 12:00:00"))
            handler.handle(_record("new", at="2026-11-30 10:00:00"))
        finally:
            os.umask(old)
        assert {p.name: p.stat().st_mode & 0o777 for p in tmp_path.glob("*.log*")
                if p.name != ca.LOCK_NAME} == {"2026-11-29.log.gz": 0o600, "2026-11-30.log": 0o600}

    def test_todays_file_is_never_gzipped(self, tmp_path):
        self._day_file(tmp_path, "2026-11-30")
        ca.compress_finished_days(tmp_path, _ist("2026-11-30 23:59:59"))
        assert _names(tmp_path) == ["2026-11-30.log"]

    def test_the_first_record_of_a_new_process_gzips_the_days_before_it(self, tmp_path):
        self._day_file(tmp_path, "2026-11-28", "before the redeploy\n")
        _handler(tmp_path, "2026-11-30 12:00:00").handle(_record("boot", at="2026-11-30 12:00:00"))
        assert _names(tmp_path) == ["2026-11-28.log.gz", "2026-11-30.log"]
        assert _read(tmp_path / "2026-11-28.log.gz") == "before the redeploy\n"

    def test_yesterday_is_gzipped_by_a_later_record_not_only_at_start(self, tmp_path):
        clock = Clock("2026-11-29 23:00:00")
        handler = ca.ConsoleArchiveHandler(tmp_path, clock=clock, background=False)
        handler.handle(_record("evening", at="2026-11-29 23:00:00"))
        clock.now = _ist("2026-11-30 00:20:00").timestamp()
        handler.handle(_record("night", at="2026-11-30 00:20:00"))
        assert _names(tmp_path) == ["2026-11-29.log.gz", "2026-11-30.log"]
        assert "evening" in _read(tmp_path / "2026-11-29.log.gz")

    def test_the_sweep_waits_between_runs(self, tmp_path, monkeypatch):
        runs = []
        monkeypatch.setattr(ca, "compress_finished_days", lambda *a: runs.append(1))
        clock = Clock("2026-11-30 12:00:00")
        handler = ca.ConsoleArchiveHandler(tmp_path, clock=clock, background=False)
        for step in (0, 1, ca.SWEEP_EVERY_S - 1, ca.SWEEP_EVERY_S, ca.SWEEP_EVERY_S + 1):
            clock.now = _ist("2026-11-30 12:00:00").timestamp() + step
            handler.handle(_record("x"))
        assert len(runs) == 2

    def test_in_the_background_the_sweep_runs_on_its_own_thread(self, tmp_path, monkeypatch):
        seen = []
        done = threading.Event()

        def sweep(directory, now):
            seen.append(threading.current_thread().name)
            done.set()

        monkeypatch.setattr(ca, "compress_finished_days", sweep)
        ca.ConsoleArchiveHandler(tmp_path).handle(_record("x"))
        assert done.wait(5)
        assert seen == ["console-archive-gzip"]

    def test_a_late_line_never_rewrites_an_existing_archive(self, tmp_path):
        self._day_file(tmp_path, "2026-11-29", "first\n")
        ca.compress_finished_days(tmp_path, _ist("2026-11-30 01:00:00"))
        original = (tmp_path / "2026-11-29.log.gz").read_bytes()
        self._day_file(tmp_path, "2026-11-29", "late\n")
        ca.compress_finished_days(tmp_path, _ist("2026-11-30 02:00:00"))
        assert _names(tmp_path) == ["2026-11-29.2.log.gz", "2026-11-29.log.gz"]
        assert (tmp_path / "2026-11-29.log.gz").read_bytes() == original
        assert _read(tmp_path / "2026-11-29.2.log.gz") == "late\n"

    def test_a_removal_cut_short_does_not_archive_the_day_twice(self, tmp_path):
        self._day_file(tmp_path, "2026-11-29", "once\n")
        ca.compress_finished_days(tmp_path, _ist("2026-11-30 01:00:00"))
        self._day_file(tmp_path, "2026-11-29", "once\n")      # as if unlink never ran
        ca.compress_finished_days(tmp_path, _ist("2026-11-30 02:00:00"))
        assert _names(tmp_path) == ["2026-11-29.log.gz"]

    def test_a_copy_that_does_not_read_back_keeps_the_plain_file(self, tmp_path, monkeypatch):
        self._day_file(tmp_path, "2026-11-29", "precious\n")
        real = ca.shutil.copyfileobj
        monkeypatch.setattr(ca.shutil, "copyfileobj",
                            lambda src, dst: dst.write(src.read()[:-3]))   # truncated copy
        ca.compress_finished_days(tmp_path, _ist("2026-11-30 01:00:00"))
        assert _names(tmp_path) == ["2026-11-29.log"]
        assert (tmp_path / "2026-11-29.log").read_bytes() == b"precious\n"
        monkeypatch.setattr(ca.shutil, "copyfileobj", real)
        ca.compress_finished_days(tmp_path, _ist("2026-11-30 02:00:00"))
        assert _read(tmp_path / "2026-11-29.log.gz") == "precious\n"

    def test_a_line_added_while_gzipping_is_not_lost(self, tmp_path, monkeypatch):
        path = self._day_file(tmp_path, "2026-11-29", "a\n")
        real = ca.shutil.copyfileobj

        def copy_then_append(src, dst):
            real(src, dst)
            with open(path, "ab") as other:
                other.write(b"b\n")

        monkeypatch.setattr(ca.shutil, "copyfileobj", copy_then_append)
        ca.compress_finished_days(tmp_path, _ist("2026-11-30 01:00:00"))
        assert _names(tmp_path) == ["2026-11-29.log"]
        assert path.read_bytes() == b"a\nb\n"

    def test_while_another_worker_gzips_this_one_leaves_the_files(self, tmp_path):
        self._day_file(tmp_path, "2026-11-29")
        with FileLock(str(tmp_path / ca.LOCK_NAME)):
            assert ca.compress_finished_days(tmp_path, _ist("2026-11-30 01:00:00")) == []
            assert (tmp_path / "2026-11-29.log").exists()
        assert ca.compress_finished_days(tmp_path, _ist("2026-11-30 01:00:00")) \
            == ["2026-11-29.log.gz"]

    def test_one_bad_file_does_not_stop_the_others(self, tmp_path):
        (tmp_path / "2026-11-27.log").mkdir()          # cannot be read as a file
        self._day_file(tmp_path, "2026-11-28")
        self._day_file(tmp_path, "not-a-day", "other\n")
        (tmp_path / "2026-13-45.log").write_bytes(b"no such date\n")
        assert ca.compress_finished_days(tmp_path, _ist("2026-11-30 01:00:00")) \
            == ["2026-11-28.log.gz"]
        assert (tmp_path / "2026-13-45.log").exists() and (tmp_path / "not-a-day.log").exists()

    def test_a_missing_folder_is_nothing_to_do(self, tmp_path):
        assert ca.compress_finished_days(tmp_path / "absent", _ist("2026-11-30 01:00:00")) == []


# ---------------------------------------------------------------------------
# Two workers write the same file
# ---------------------------------------------------------------------------

_WRITER = textwrap.dedent('''
    import logging, sys
    from pathlib import Path
    from services.data.stores import console_archive as ca
    who, folder, count = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3])
    handler = ca.ConsoleArchiveHandler(folder, background=False)
    log = logging.getLogger("worker"); log.addHandler(handler); log.setLevel(logging.INFO)
    sys.stdin.readline()                       # start together
    for n in range(count):
        log.info("%s|%d|%s|end", who, n, who * (20000 if n % 50 == 0 else 120))
''')


def test_two_processes_write_one_file_without_mixing_lines(tmp_path):
    count, writers = 600, ("a", "b", "c")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(REPO), str(REPO / "src")]),
           "CONFIG_FILE": str(REPO / "config.yaml")}
    running = [subprocess.Popen([sys.executable, "-c", _WRITER, who, str(tmp_path), str(count)],
                                env=env, stdin=subprocess.PIPE, text=True) for who in writers]
    for process in running:
        process.stdin.write("go\n")
        process.stdin.close()
    for process in running:
        assert process.wait(timeout=120) == 0
    written = "".join(_read(p) for p in sorted(tmp_path.glob("*.log*")) if p.name != ca.LOCK_NAME)
    seen: dict[str, list[int]] = {w: [] for w in writers}
    for line in written.splitlines():
        match = re.fullmatch(r".* IST INFO     \[pid \d+\] \[worker\] (\w)\|(\d+)\|(\1+)\|end", line)
        assert match, f"a broken line: {line[:80]!r} ... {line[-40:]!r}"
        seen[match[1]].append(int(match[2]))
    assert seen == {w: list(range(count)) for w in writers}


# ---------------------------------------------------------------------------
# It never raises into the code that logs
# ---------------------------------------------------------------------------

class TestNeverRaises:
    def test_an_unwritable_archive_is_said_once_an_hour_and_nothing_raises(
            self, tmp_path, logging_state):
        blocker = tmp_path / "console"
        blocker.write_text("a file where the folder should be")
        clock = Clock("2026-11-30 12:00:00")
        handler = ca.ConsoleArchiveHandler(blocker, clock=clock, background=False)
        heard: list[str] = []

        class Listen(logging.Handler):
            def emit(self, record):
                heard.append(record.getMessage())

        root = logging.getLogger()
        root.handlers = [handler, Listen()]
        root.setLevel(logging.INFO)
        for _ in range(5):
            logging.getLogger("core.test").info("x")
        _let_complaints_land()
        complaints = [m for m in heard if m.startswith("[console_archive] write failed")]
        assert len(complaints) == 1
        assert heard.count("x") == 5          # the other handlers heard every record
        clock.now += ca.COMPLAIN_EVERY_S
        logging.getLogger("core.test").info("x")
        _let_complaints_land()
        assert len([m for m in heard if m.startswith("[console_archive] write failed")]) == 2

    def test_a_failing_archive_never_complains_about_its_own_complaint(
            self, tmp_path, monkeypatch, logging_state):
        """With both throttles at 0 only the shape of the code is left to stop
        it. The complaint is a record for this same handler, fails to be written
        too, and must end there."""
        blocker = tmp_path / "console"
        blocker.write_text("a file where the folder should be")
        monkeypatch.setattr(ca, "COMPLAIN_EVERY_S", 0)
        monkeypatch.setattr(ca, "SWEEP_EVERY_S", 0)
        started = _capped_threads(monkeypatch)
        heard: list[str] = []

        class Listen(logging.Handler):
            def emit(self, record):
                heard.append(record.getMessage())

        root = logging.getLogger()
        root.handlers = [ca.ConsoleArchiveHandler(blocker), Listen()]
        root.setLevel(logging.INFO)
        logging.getLogger("core.test").info("one line")
        _join_all(started)
        # one line asks for one complaint and one sweep, and neither asks for more
        assert sorted(t.name for t in started) == ["console-archive-complaint",
                                                   "console-archive-gzip"]
        assert [m.split(":")[0] for m in heard] == [
            "one line", "[console_archive] write failed (the console is unaffected)"]

    @pytest.mark.parametrize("how", ["one day cannot be gzipped", "the whole sweep fails"])
    def test_what_the_gzip_step_logs_is_archived_and_starts_nothing_more(
            self, tmp_path, monkeypatch, logging_state, how):
        """A sweep that fails says so from its own thread. That line belongs in
        the archive, which can still be written, and must not start the next
        sweep or, from the complaint it leads to, another complaint."""
        (tmp_path / "2026-11-28.log").write_bytes(b"an old day\n")

        def refuse(*args):
            raise OSError("no space left") if how.startswith("one") else RuntimeError("disk gone")

        monkeypatch.setattr(ca, "_gzip_day" if how.startswith("one")
                            else "compress_finished_days", refuse)
        monkeypatch.setattr(ca, "COMPLAIN_EVERY_S", 0)
        monkeypatch.setattr(ca, "SWEEP_EVERY_S", 0)
        started = _capped_threads(monkeypatch)
        root = logging.getLogger()
        root.handlers = [ca.ConsoleArchiveHandler(tmp_path)]
        root.setLevel(logging.INFO)
        logging.getLogger("core.test").info("one line")
        _join_all(started)
        said = ("could not gzip 2026-11-28.log" if how.startswith("one")
                else "[console_archive] gzip failed")
        expected = ["console-archive-gzip"] if how.startswith("one") \
            else ["console-archive-complaint", "console-archive-gzip"]
        assert sorted(t.name for t in started) == expected
        written = "".join(_read(p) for p in tmp_path.glob("*.log")
                          if p.name != "2026-11-28.log")
        assert written.count(said) == 1 and "one line" in written
        assert (tmp_path / "2026-11-28.log").read_bytes() == b"an old day\n"

    def test_a_volume_that_takes_no_writes_never_hangs_the_code_that_logs(self, tmp_path):
        """Found by the Opus check: telemetry.db cannot open and the archive
        cannot write, as on a read-only volume. The first warning then waited
        for ever on telemetry's own lock. In a process of its own, with a time
        limit: the failure is a hang."""
        (tmp_path / "blocker").write_text("a file, so nothing can be made under it")
        script = textwrap.dedent("""
            import logging, warnings
            from services.data.stores import log_store
            log_store.configure_logging()
            # First, while the archive's one complaint an hour is unspent: a
            # warning raised while telemetry's lock is held. A complaint logged
            # on this thread would come back for that lock.
            with log_store._lock:
                warnings.warn("raised while telemetry's lock is held")
            print("past the held lock", flush=True)
            logging.getLogger("x").warning("first warning")
            logging.getLogger("x").warning("second warning")
            print("returned", flush=True)
        """)
        env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(REPO), str(REPO / "src")]),
               "CONFIG_FILE": str(REPO / "config.yaml"), "CONSOLE_ARCHIVE_ENABLED": "true",
               "TELEMETRY_DB_PATH": "blocker/telemetry.db", "LOGS_DIR": "blocker/logs"}
        done = subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=env,
                              capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stderr[-2000:]
        assert done.stdout.split() == ["past", "the", "held", "lock", "returned"]
        assert "second warning" in done.stderr          # the console still hears all

    @pytest.mark.parametrize("breaks", ["the database cannot be opened", "a column cannot be added"])
    def test_telemetry_never_logs_while_it_holds_its_lock(
            self, tmp_path, monkeypatch, logging_state, breaks):
        free: list[bool] = []

        class LockProbe(logging.Handler):
            def emit(self, record):
                if record.name == log_store.__name__:
                    got = log_store._lock.acquire(blocking=False)
                    free.append(got)
                    if got:
                        log_store._lock.release()

        root = logging.getLogger()
        root.handlers = [LockProbe()]
        monkeypatch.setattr(log_store, "_conn", None)
        if breaks == "the database cannot be opened":
            (tmp_path / "blocker").write_text("x")
            monkeypatch.setattr(settings, "TELEMETRY_DB_PATH", str(tmp_path / "blocker/t.db"))
        else:
            def refuse(*args):
                raise RuntimeError("database is locked")

            monkeypatch.setattr(settings, "TELEMETRY_DB_PATH", str(tmp_path / "t.db"))
            monkeypatch.setattr(log_store, "_add_column", refuse)
        conn = log_store._get_conn()
        assert (conn is None) == (breaks == "the database cannot be opened")
        if conn is not None:
            conn.close()
        assert free == [True]

    def test_a_failing_sweep_never_reaches_the_caller(self, tmp_path, monkeypatch):
        def boom(*a):
            raise RuntimeError("disk gone")

        monkeypatch.setattr(ca, "compress_finished_days", boom)
        _handler(tmp_path).handle(_record("still written", at="2026-11-30 10:00:00"))
        assert "still written" in _read(tmp_path / "2026-11-30.log")


# ---------------------------------------------------------------------------
# No secret is ever written
# ---------------------------------------------------------------------------

# (what is logged, the part that must not survive, a part that must)
_SECRETS = [
    ("POST failed with key sk-or-v1-8c41f0a9b2d7e6f1a0c3", "8c41f0a9b2d7", "POST failed"),
    ("tavily key tvly-dev-Kq92mZxP4rT8 refused", "Kq92mZxP4rT8", "refused"),
    ("clone with ghp_AbCdEfGh1234567890AbCdEfGh123456 failed", "AbCdEfGh1234567890", "clone"),
    ("resend re_Ab12Cd34Ef56Gh78Ij90 rejected", "Ab12Cd34Ef56Gh78", "rejected"),
    ("got eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1MSJ9.s1gN4tur3xx", "s1gN4tur3xx", "got"),
    ("headers {'Authorization': 'Bearer 9fQ2abLmN0pQrStUv'}", "9fQ2abLmN0pQrStUv", "headers"),
    ("Authorization: Bearer opaquetokenwithoutanydigitsatall", "opaquetokenwithout", "Bearer"),
    ("offered ['sa.bearer', 'Zm9vYmFyMTIz4567'] on ws", "Zm9vYmFyMTIz4567", "on ws"),
    ('10.0.0.1:5 - "WebSocket /ws/stream?token=s3cr3tSessionValue" [accepted]',
     "s3cr3tSessionValue", "/ws/stream?token="),
    ('GET https://newsapi.org/v2/everything?q=auto&apiKey=0a1b2c3d4e5f HTTP/1.1',
     "0a1b2c3d4e5f", "q=auto"),
    ("GET /x?code=4%2F0AbCdEf&state=1", "0AbCdEf", "state=1"),
    ("connect postgres://admin:Hunter2pass@db.internal:5432/app failed", "Hunter2pass",
     "db.internal:5432/app"),
    ("smtp password=correcthorse rejected", "correcthorse", "rejected"),
    ('body {"access_token": "plainwordsonlyhere", "user": "u1"}', "plainwordsonlyhere", '"u1"'),
    ("x-scheduler-key: 7Hd8sKq2Lm0P sent", "7Hd8sKq2Lm0P", "sent"),
    ("SERPER_API_KEY=abcdef0123456789abcdef", "abcdef0123456789", "SERPER_API_KEY="),
    ("push to https://fcm.googleapis.com/fcm/send/dQw4w9WgXcQ:APA91bHPRgkF failed",
     "APA91bHPRgkF", "https://fcm.googleapis.com/"),
    ("request Cookie: session=abc123def456; theme=dark", "abc123def456", "request Cookie:"),
    ("sent the brief to priya.k+test@example.co.in today", "priya.k", "sent the brief to <email>"),
    # the shipped app unsubscribes with the push endpoint, percent-encoded, in the query
    ('10.0.0.1:5 - "DELETE /delivery/push/subscribe?endpoint=https%3A%2F%2Ffcm.googleapis.com'
     '%2Ffcm%2Fsend%2FdQw4w9WgXcQ-APA91bHPRgkF HTTP/1.1" 200', "APA91bHPRgkF",
     "DELETE /delivery/push/subscribe?endpoint="),
    ("GET https://b.s3.example.com/k?X-Amz-Date=2026&X-Amz-Signature=deadbeefcafe1234",
     "deadbeefcafe1234", "X-Amz-Date=2026"),
    # made up; in two pieces so that no secret scanner reads it as a real one
    ("POST https://api.telegram.org/bot123456789:" "AAHk3x9pQ2mZrLs8vN4tYw6uJcB1dE0fGhI/sendMessage",
     "AAHk3x9pQ2mZrLs8vN4tYw6uJcB1dE0fGhI", "/sendMessage"),
]

# Ordinary lines the masking must leave exactly as written.
_ORDINARY = [
    "LLM_MAX_TOKENS=4000 input_tokens=1234 output_tokens: 5678",
    "[log_store] token count: 12 for MARUTI",
    "basic information about the stock was missing",
    "a risk-adjusted-return of 1.4 over the task-queue",
    '127.0.0.1:55 - "GET /ui/dashboard?sector=automobile&limit=20 HTTP/1.1" 200',
    "[tavily] Cache write failed for key 4f2a9c.json (non-fatal)",
    "sector_key=automobile price=₹1,234.50 at 16:30:00 IST",
    "chart.js and react@18 loaded",
    "error=Unauthorized status=401",
]


class TestMask:
    @pytest.mark.parametrize("line, secret, kept", _SECRETS)
    def test_the_secret_goes_and_the_line_stays_readable(self, line, secret, kept):
        masked = ca.mask(line)
        assert secret not in masked
        assert kept in masked

    @pytest.mark.parametrize("line", _ORDINARY)
    def test_an_ordinary_line_is_left_as_written(self, line):
        assert ca.mask(line) == line

    @pytest.mark.parametrize("line", [s[0] for s in _SECRETS] + _ORDINARY)
    def test_masking_a_masked_line_changes_nothing(self, line):
        """LOG-1-W1 reads the archive by counting lines the mask would still
        change: that count means something only if this holds."""
        once = ca.mask(line)
        assert ca.mask(once) == once

    @pytest.mark.parametrize("blob", [
        "a" * 200_000, "a." * 100_000, "token" * 40_000, "eyJ" * 66_000, "a://" * 50_000,
        "ab@cd " * 33_000, "eyJ-" * 50_000,
    ], ids=["letters", "dotted", "token", "jwt-start", "schemes", "at-signs", "jwt-hyphens"])
    def test_a_huge_unbroken_line_does_not_stall_the_code_that_logs_it(self, blob):
        # Linear time is tens of milliseconds. The quadratic patterns this
        # replaced took 1.4 s at a tenth of this length: minutes at this one.
        started = time.perf_counter()
        ca.mask(blob)
        assert time.perf_counter() - started < 5

    @pytest.mark.parametrize("line, kept", [
        ("mail from:priya@example.com ok", "mail from:<email> ok"),
        ("<priya.k+x@mail.example.co.in>", "<<email>>"),
        ("dsn=postgres://u:pw12345@h/db", "dsn=postgres://***@h/db"),
    ])
    def test_a_match_inside_other_punctuation_is_still_masked(self, line, kept):
        assert ca.mask(line) == kept

    def test_a_configured_secret_is_masked_whatever_its_shape(self, monkeypatch):
        monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", "plain-looking-words-with-no-shape")
        monkeypatch.setattr(settings, "TAVILY_API_KEY", "zzqqxx-settings-only-value", raising=False)
        masked = ca.mask("a plain-looking-words-with-no-shape b zzqqxx-settings-only-value c")
        assert masked == f"a {ca.MASK} b {ca.MASK} c"

    def test_a_short_or_unsecret_setting_does_not_mask_ordinary_words(self, monkeypatch):
        monkeypatch.setenv("SOME_PASSWORD", "abc")                      # too short
        monkeypatch.setenv("DEFAULT_SECTOR_KEY", "automobile")          # not a secret's name
        assert ca.mask("the automobile abc") == "the automobile abc"

    def test_the_file_never_holds_a_secret_not_even_from_a_traceback(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OPENROUTER_API_KEY", "or-live-9911ffee2233")
        handler = _handler(tmp_path)
        try:
            raise ValueError("401 for key or-live-9911ffee2233")
        except ValueError:
            handler.handle(_record("call with %s failed", "or-live-9911ffee2233",
                                   level=logging.ERROR, at="2026-11-30 10:00:00",
                                   exc_info=sys.exc_info()))
        written = _read(tmp_path / "2026-11-30.log")
        assert "or-live-9911ffee2233" not in written
        assert written.count(ca.MASK) >= 2 and "ValueError" in written


# ---------------------------------------------------------------------------
# Wiring: configure_logging, uvicorn's loggers, warnings
# ---------------------------------------------------------------------------

@pytest.fixture()
def archive_on(tmp_path, monkeypatch, logging_state):
    """configure_logging with the archive switched on, as in production, and
    uvicorn's loggers as uvicorn's own logging setup leaves them."""
    monkeypatch.setattr(settings, "CONSOLE_ARCHIVE_ENABLED", True)
    monkeypatch.setenv("LOGS_DIR", str(tmp_path / "logs"))
    monkeypatch.setattr(log_store, "_conn", None)
    monkeypatch.setattr(settings, "TELEMETRY_DB_PATH", str(tmp_path / "telemetry.db"),
                        raising=False)
    root = logging.getLogger()
    root.handlers = []
    for name in _CUT_OFF:
        lg = logging.getLogger(name)
        lg.handlers, lg.propagate = [], False
        lg.setLevel(logging.INFO)
    yield tmp_path / "logs" / "console"
    # Closed here: left to the garbage collector it warns "unclosed database"
    # during whichever test is running then, and that one is looking at warnings.
    if log_store._conn is not None:
        log_store._conn.close()


def _written(folder: Path) -> str:
    return "".join(_read(p) for p in sorted(folder.glob("*.log*")) if p.name != ca.LOCK_NAME)


def _archives(logger: logging.Logger) -> list:
    return [h for h in logger.handlers if isinstance(h, ca.ConsoleArchiveHandler)]


class TestWiring:
    def test_app_lines_access_lines_and_server_lines_all_reach_the_file(self, archive_on):
        log_store.configure_logging()
        logging.getLogger("core.jobs").info("job started")
        logging.getLogger("uvicorn.access").info(
            '%s - "%s %s HTTP/%s" %d', "10.1.2.3:99", "GET", "/health", "1.1", 200)
        logging.getLogger("uvicorn.error").info("Application startup complete.")
        written = _written(archive_on)
        assert "[core.jobs] job started" in written
        assert '[uvicorn.access] 10.1.2.3:99 - "GET /health HTTP/1.1" 200' in written
        assert "[uvicorn.error] Application startup complete." in written
        assert written.count("job started") == 1 and written.count("/health") == 1

    def test_configuring_twice_still_writes_each_line_once(self, archive_on):
        log_store.configure_logging()
        log_store.configure_logging()
        assert len(_archives(logging.getLogger())) == 1
        for name in _CUT_OFF:
            assert len(_archives(logging.getLogger(name))) == 1
        logging.getLogger("uvicorn.access").info("one access line")
        logging.getLogger("core.jobs").info("one app line")
        written = _written(archive_on)
        assert written.count("one access line") == 1 and written.count("one app line") == 1
        # the second run did not put the console's format on the archive
        assert re.search(r"IST INFO     \[pid \d+\] \[core\.jobs\] one app line", written)

    def test_a_uvicorn_logger_that_reaches_the_root_gets_no_second_handler(self, archive_on):
        for name in _CUT_OFF:
            logging.getLogger(name).propagate = True
        log_store.configure_logging()
        logging.getLogger("uvicorn.access").info("once only")
        assert _written(archive_on).count("once only") == 1

    def test_switched_off_nothing_is_attached_or_written(self, archive_on, monkeypatch):
        monkeypatch.setattr(settings, "CONSOLE_ARCHIVE_ENABLED", False)
        log_store.configure_logging()
        logging.getLogger("core.jobs").info("x")
        assert _archives(logging.getLogger()) == []
        assert not archive_on.exists()

    def test_a_broken_archive_never_blocks_startup(self, archive_on, monkeypatch):
        def boom(root=None):
            raise RuntimeError("no disk")

        monkeypatch.setattr(ca, "attach", boom)
        log_store.configure_logging()          # no exception = pass
        assert logging.getLogger().handlers

    def test_a_python_warning_is_archived_masked_and_still_shown_as_before(
            self, archive_on, monkeypatch):
        shown = []
        monkeypatch.setattr(warnings, "showwarning",
                            lambda message, *a, **k: shown.append(str(message)))
        log_store.configure_logging()
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            warnings.warn("key sk-abcdefgh12345678 is old", DeprecationWarning)
        written = _written(archive_on)
        assert "WARNING" in written and "[py.warnings]" in written
        assert "DeprecationWarning" in written and "sk-abcdefgh" not in written
        # the console path is unchanged (other warnings may arrive from anywhere)
        assert [m for m in shown if m.startswith("key sk-")] \
            == ["key sk-abcdefgh12345678 is old"]

    def test_warnings_never_reach_the_database_log(self, archive_on):
        log_store.configure_logging()
        log_store._get_conn()
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            warnings.warn("library notice")
        assert log_store._conn.execute("SELECT COUNT(*) FROM app_logs").fetchone()[0] == 0
        assert "library notice" in _written(archive_on)

    def test_configuring_twice_copies_each_warning_once(self, archive_on):
        log_store.configure_logging()
        log_store.configure_logging()
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            warnings.warn("only once please")
        assert _written(archive_on).count("UserWarning: only once please") == 1


# ---------------------------------------------------------------------------
# The model-call JSONL, the backup and the watchdog
# ---------------------------------------------------------------------------

def test_a_model_call_is_written_under_data_logs():
    from services.clients.llm_client import record_llm_call
    record_llm_call("Test", "some/model", 1, 2, 3, True)
    lines = [json.loads(line) for p in Path("data/logs/llm_log").glob("*.jsonl")
             for line in p.read_text(encoding="utf-8").splitlines()]
    assert [row["caller"] for row in lines] == ["Test"]
    assert not Path("outputs/llm_log").exists()


def test_the_backup_takes_finished_days_and_leaves_the_file_being_written(
        tmp_path, monkeypatch):
    from services.data.backup import create_backup_archive
    data = tmp_path / "data"
    console = data / "logs" / "console"
    console.mkdir(parents=True)
    today = "2026-01-04"
    monkeypatch.setattr(ca, "ist_day", lambda epoch: today)   # no race with midnight
    for name in (f"{today}.log", "2026-01-02.log", "2026-01-01.log.gz",
                 "2026-01-01.2.log.gz", "2026-01-03.log.gz.part", ca.LOCK_NAME):
        (console / name).write_bytes(b"x\n")
    (data / "logs" / "llm_log").mkdir()
    (data / "logs" / "llm_log" / "2026-01-01.jsonl").write_bytes(b"{}\n")
    (data / "other").mkdir()
    (data / "other" / f"{today}.log").write_bytes(b"not the console archive\n")
    archive = create_backup_archive(data, tmp_path / "out")
    with zipfile.ZipFile(archive) as z:
        names = set(z.namelist()) - {"MANIFEST.json"}
    assert names == {"logs/console/2026-01-02.log", "logs/console/2026-01-01.log.gz",
                     "logs/console/2026-01-01.2.log.gz", "logs/llm_log/2026-01-01.jsonl",
                     f"other/{today}.log"}
    assert (console / f"{today}.log").exists()          # left out, not removed


class TestSizeWatch:
    def _fill(self, folder: str, size: int, name: str = "a.log.gz") -> Path:
        path = Path("data/logs") / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"0" * size)
        return path

    def test_under_the_line_is_satisfied(self, monkeypatch):
        from core.ops.watchdog.checks import run_check
        monkeypatch.setattr(settings, "LOG_ARCHIVE_WARN_MB", 1)
        self._fill("console", 600_000)
        self._fill("llm_log", 300_000, "b.jsonl")
        result = run_check("log_archive_size")
        assert result.state == "satisfied" and result.evidence["bytes"] == 900_000

    def test_both_folders_together_pass_the_line_and_nothing_is_deleted(self, monkeypatch):
        from core.ops.watchdog.checks import run_check
        monkeypatch.setattr(settings, "LOG_ARCHIVE_WARN_MB", 1)
        files = [self._fill("console", 700_000), self._fill("llm_log", 400_000, "b.jsonl")]
        result = run_check("log_archive_size")
        assert result.state == "pending"
        assert "above the 1 MB line" in result.detail and "Nothing deletes it" in result.detail
        assert all(f.exists() for f in files)

    def test_no_archive_yet_is_satisfied(self):
        from core.ops.watchdog.checks import run_check
        assert run_check("log_archive_size").state == "satisfied"

    def test_a_folder_that_cannot_be_read_is_unknown_not_small(self, monkeypatch):
        from core.ops.watchdog import checks
        self._fill("console", 10)

        def denied(folder):
            raise PermissionError("denied")

        monkeypatch.setattr(checks, "_folder_bytes", denied)
        assert checks.run_check("log_archive_size").state == "unknown"

    def test_the_shipped_registry_runs_this_check(self):
        import yaml
        registry = yaml.safe_load((REPO / "config" / "milestones.yaml").read_text("utf-8"))
        assert any(e["check"] == "log_archive_size" for e in registry["invariants"])


def test_the_shipped_settings_switch_the_archive_on():
    import yaml
    shipped = yaml.safe_load((REPO / "config.yaml").read_text(encoding="utf-8"))
    assert shipped["logging"]["console_archive"] == {
        "enabled": True, "warn_above_mb": 250, "stop_below_free_mb": 300}
