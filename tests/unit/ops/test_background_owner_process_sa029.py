"""SA-029, on real processes: two uvicorn workers, one of which runs the
background work. What must hold whatever the code looks like:

- the owner is killed (SIGKILL, as the memory killer does) while the other
  worker lives: the background work goes on within a bound, in one process;
- no due time is ever run twice;
- a stop of the whole app never makes the worker that is left start the work.

The app is tests/fixtures/background_owner_app.py. At most 4 processes (the
supervisor, two workers and one replacement).
"""
from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CHECK_SECONDS = 0.2
BOUND_SECONDS = 5.0         # generous for a busy box; the product's own check is every 5 s

pytestmark = pytest.mark.skipif(os.name == "nt", reason="POSIX signals")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class App:
    def __init__(self, folder: Path, **settings: str) -> None:
        self.folder, self.port = folder, _free_port()
        env = {**os.environ, "SINGLETON_LOCK_PORT": str(_free_port()),
               "SA029_CHECK_SECONDS": str(CHECK_SECONDS), "PYTHONDONTWRITEBYTECODE": "1", **settings}
        self.log = open(folder / "app.log", "w", encoding="utf-8")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "tests.fixtures.background_owner_app:app",
             "--app-dir", str(REPO), "--port", str(self.port), "--workers", "2"],
            cwd=folder, env=env, stdout=self.log, stderr=subprocess.STDOUT,
            start_new_session=True)

    def ask(self, path: str = "/who", timeout: float = 10) -> dict:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=timeout) as r:
            return json.load(r)

    def workers(self, seconds: float = 20) -> dict[int, bool]:
        """{pid: is it the owner}, as the workers themselves say. Asks until both
        have answered: the system shares connections out as it likes, and 30
        in a row went to one worker in 6% of samples on a busy box."""
        seen: dict[int, bool] = {}
        deadline = time.monotonic() + seconds
        while len(seen) < 2 and time.monotonic() < deadline:
            try:
                answer = self.ask()
            except OSError:
                time.sleep(0.1)
                continue
            seen[answer["pid"]] = answer["owner"]
        return seen

    def ticks(self) -> list[tuple[datetime, int]]:
        path = self.folder / "ticks.txt"
        if not path.exists():
            return []
        rows = [line.split() for line in path.read_text(encoding="utf-8").splitlines()]
        return [(datetime.fromisoformat(due), int(pid)) for due, pid in rows]


def _until(check, seconds: float, what: str):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if value := check():
            return value
        time.sleep(0.05)
    pytest.fail(f"not within {seconds:.0f} s: {what}")


@contextmanager
def _running(folder: Path, **settings: str):
    app = App(folder, **settings)
    try:
        assert len(app.workers(40)) == 2, "both workers answer"
        _until(lambda: len(app.ticks()) >= 2, 10, "the background work runs")
        yield app
    except BaseException:
        app.log.flush()
        print((folder / "app.log").read_text(encoding="utf-8")[-4000:])
        raise
    finally:
        try:
            os.killpg(app.process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        app.process.wait(10)
        app.log.close()


def _kill_the_owner(app: App, owner: int, standby: int) -> None:
    """Kill the owner and see the worker that was left take the work over. The
    supervisor is held still meanwhile: the replacement it starts tries the lock
    too, and on a slow machine could get it first. That is good service and a
    different case; these tests are about the worker that was left."""
    os.kill(app.process.pid, signal.SIGSTOP)
    os.kill(owner, signal.SIGKILL)
    _until(lambda: any(pid == standby for _, pid in app.ticks()), BOUND_SECONDS,
           "the worker that was left takes the work over")
    os.kill(app.process.pid, signal.SIGCONT)


def _no_due_time_twice(ticks) -> None:
    twice = {due: n for due, n in Counter(due for due, _ in ticks).items() if n > 1}
    assert not twice, f"run more than once: {twice}"


def test_a_killed_owner_is_followed_by_the_worker_that_is_left(tmp_path):
    with _running(tmp_path) as app:
        workers = app.workers()
        assert sorted(workers.values()) == [False, True], "one owner, one standby"
        owner = next(pid for pid, owns in workers.items() if owns)
        standby = next(pid for pid, owns in workers.items() if not owns)
        assert {pid for _, pid in app.ticks()} == {owner}

        _kill_the_owner(app, owner, standby)
        _until(lambda: sum(pid == standby for _, pid in app.ticks()) >= 3, 6,
               "the worker that was left goes on running it")

        ticks = app.ticks()
        assert {pid for _, pid in ticks} == {owner, standby}, "never a third process"
        _no_due_time_twice(ticks)
        # The replacement the supervisor started is a standby like any other.
        workers = app.workers()
        assert len(workers) == 2, "the supervisor's replacement answers"
        assert workers[standby] is True and sum(workers.values()) == 1


def test_stopping_the_app_never_moves_the_work_to_the_worker_left_open(tmp_path):
    with _running(tmp_path) as app:
        owner = next(pid for pid, owns in app.workers().items() if owns)
        held: list[dict] = []

        def hold() -> None:
            held.append(app.ask("/hold"))

        # Open connections until the standby holds one: the owner answers at once.
        callers = []
        for _ in range(200):
            callers.append(threading.Thread(target=hold, daemon=True))
            callers[-1].start()
            callers[-1].join(0.5)
            if callers[-1].is_alive():
                break
        assert callers[-1].is_alive(), "no connection reached the standby"

        os.kill(app.process.pid, signal.SIGTERM)
        stopped = time.monotonic()
        app.process.wait(20)
        # The standby really was open long enough to have tried the free lock.
        assert time.monotonic() - stopped > 5 * CHECK_SECONDS
        callers[-1].join(5)
        assert any(answer["pid"] != owner for answer in held)
        assert {pid for _, pid in app.ticks()} == {owner}
        _no_due_time_twice(app.ticks())


@pytest.mark.parametrize("port, told", [("4321", "4321"), (None, "8000")])
def test_the_image_starts_the_server_as_the_containers_first_process(tmp_path, port, told):
    """A container is stopped by a SIGTERM to its first process. A shell there
    does not pass it on, and the app is killed later without a word: the next
    owner would take every restart for a death. So the shell that fills in
    $PORT must become the server. The image's own line runs here, with a
    server that only says which process it is."""
    lines = (REPO / "Dockerfile").read_text(encoding="utf-8").splitlines()
    starts = [line[4:] for line in lines if line.startswith("CMD ")]
    assert len(starts) == 1 and not starts[0].startswith("["), "one start line, run by a shell"
    server = tmp_path / "uvicorn"
    server.write_text('#!/bin/sh\necho "$$ $*"\n', encoding="utf-8")
    server.chmod(0o755)
    env = {"PATH": f"{tmp_path}:/usr/bin:/bin", **({"PORT": port} if port else {})}
    shell = subprocess.Popen(["/bin/sh", "-c", starts[0]], env=env, stdout=subprocess.PIPE,
                             text=True)
    pid, _, arguments = shell.communicate(timeout=10)[0].strip().partition(" ")
    assert int(pid) == shell.pid, "the server is a child of the shell"
    assert arguments.startswith("services.api.server:app ")
    assert f"--port {told} " in arguments and "--workers 2" in arguments
