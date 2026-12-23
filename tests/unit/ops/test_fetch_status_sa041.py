"""SA-041: scripts/ops/fetch_status.py, the command that asks production for its
status, run against a stub server on this machine.

Invariants, written from the card:

- It leaves with 0, 1 or 2 for GREEN, AMBER or RED, and with 3 for anything that
  is not an answer: never 1 or 2 for a fault of its own.
- The token goes to the configured address and nowhere else: not to a
  redirect's target, not through a proxy on plain http, not over plain http to
  another host.
- The token is in neither output, also when an answer repeats it.

One thread serves the stub; a second one only where two addresses are needed.
"""
from __future__ import annotations

import importlib.util
import json
import os
import socket
import subprocess
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "ops" / "fetch_status.py"
TOKEN = "ops-read-token-for-sa041-tests"
PROXIES = ("http_proxy", "https_proxy", "all_proxy", "no_proxy")


def report(verdict: str = "GREEN", **changes) -> dict:
    """A report in the route's shape, by hand, with the card's example figures."""
    return {
        "schema": 1, "generated_at": "2026-12-10T17:50:00+05:30", "verdict": verdict,
        "deploy": {"id": "d9c459ae-1111", "commit": "e8df088aaaaa"},
        "reasons": [],
        "jobs": [
            {"id": "ipo_refresh_pm", "critical": True, "state": "ok",
             "due": "2026-12-10T17:45:00+05:30", "started": "2026-12-10T17:45:02+05:30",
             "result": "ok"},
            {"id": "rl_daily_review", "critical": True, "state": "missed",
             "due": "2026-12-10T16:30:00+05:30", "started": None, "result": None}],
        "background": {"state": "running", "since": "2026-12-10T05:12:00+05:30",
                       "last_sign": "2026-12-10T17:49:40+05:30", "running": ["ipo_deep_dive"],
                       "losses": 0, "second_container": False},
        "sources": {"state": "read", "window_days": 2, "sources": [
            {"source": "nse.bid_ladder", "today_ok": 8, "today_calls": 8},
            {"source": "smtp", "today_ok": 0, "today_calls": 0}]},
        "new_warnings": {"state": "read", "hours": 48, "kinds": 2, "newest": []},
        "freshness": {
            "eod_prices": {"newest": "2026-12-09", "due": "2026-12-09", "late": False},
            "morning_brief": {"newest": "2026-12-10", "due": "2026-12-10", "late": False},
            "ipo": {"state": "read", "open": [
                {"symbol": "VARMORA", "captured": "2026-12-10T17:45:00+05:30"}]},
            "backup": {"drill_ok": True, "flagged": 0, "offsite": False}},
        "budgets": {
            "balances": [
                {"provider": "openrouter", "remaining": None, "unit": None, "days_left": None},
                {"provider": "serper", "remaining": 28398, "unit": "credits", "days_left": 61.5}],
            "searches": [{"provider": "tavily", "calls": 40, "budget": 500}]},
        "alerts": [{"id": "sector_keys_named", "level": "warning", "standing": True}],
        "watch_report": None, **changes}


class Stub:
    """What the server answers, and what it was asked: (path, headers)."""

    def __init__(self, address: str) -> None:
        self.address = address
        self.code, self.body, self.headers = 200, json.dumps(report()).encode(), {}
        self.asked: list[tuple[str, dict]] = []

    def says(self, body: object, code: int = 200, **headers: str) -> None:
        self.body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.code, self.headers = code, headers


@contextmanager
def serving():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            stub.asked.append((self.path, {k.lower(): v for k, v in self.headers.items()}))
            self.send_response(stub.code)
            for name, value in stub.headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(stub.body)))
            self.end_headers()
            self.wfile.write(stub.body)

        def log_message(self, *_args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    stub = Stub(f"http://127.0.0.1:{server.server_port}")
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01},
                              daemon=True)
    thread.start()
    try:
        yield stub
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


@pytest.fixture()
def stub(monkeypatch):
    with serving() as found:
        monkeypatch.setenv("OPS_BASE_URL", found.address)
        monkeypatch.setenv("OPS_READ_TOKEN", TOKEN)
        for name in PROXIES:
            monkeypatch.delenv(name, raising=False)
            monkeypatch.delenv(name.upper(), raising=False)
        yield found


@pytest.fixture()
def run(capsys):
    """Run the command in this process: (exit code, stdout, stderr). Whatever
    happens, the token is in neither."""
    spec = importlib.util.spec_from_file_location("fetch_status", SCRIPT)
    command = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(command)

    def call(*args: str) -> tuple[int, str, str]:
        code = command.main(list(args))
        out, err = capsys.readouterr()
        assert TOKEN not in out + err
        return code, out, err
    return call


def no_answer(result: tuple[int, str, str], words: str) -> None:
    code, out, err = result
    assert (code, out) == (3, "")
    assert err.splitlines()[-1].startswith("no answer: ")
    assert words in err


# ---------------------------------------------------------------------------
# An answer
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("verdict,code", [("GREEN", 0), ("AMBER", 1), ("RED", 2)])
def test_the_exit_code_is_the_verdict(stub, run, verdict, code):
    stub.says(report(verdict))
    found, out, err = run()
    assert (found, err) == (code, "")
    assert out.splitlines()[0] == (
        f"StockAgent status, 12-10 17:50 IST, deploy d9c459ae @ e8df088a: {verdict}")
    (path, headers), = stub.asked
    assert path == "/ops/status"
    assert headers["x-ops-token"] == TOKEN
    assert "authorization" not in headers


def test_the_summary_says_each_part_and_every_reason(stub, run):
    stub.says(report("RED", reasons=[
        {"level": "RED", "line": "job rl_daily_review: was due 10 Dec 16:30 IST and left no run"},
        {"level": "AMBER", "line": "alert discovery: open (warning)"}]))
    _code, out, _err = run()
    assert out.splitlines()[1:] == [
        "  jobs     1 of 2 critical jobs are up to date; last run ipo_refresh_pm 12-10 17:45 ok",
        "  owner    scheduler running since 12-10 05:12; now: ipo_deep_dive",
        "  sources  nse.bid_ladder 8/8",
        "  warnings 2 new kinds in 48 h",
        "  fresh    prices 2026-12-09 · brief 2026-12-10 · IPO captures: VARMORA 12-10 17:45",
        "  budget   openrouter unknown · serper 28,398 credits (~61.5 days) · "
        "tavily 40 of 500 searches",
        "  alerts   sector_keys_named (standing)",
        "  RED    job rl_daily_review: was due 10 Dec 16:30 IST and left no run",
        "  AMBER  alert discovery: open (warning)"]


def test_parts_that_are_off_or_unreadable_say_so(stub, run):
    """"unreadable", "off" and "unknown" stand in for any part of the report."""
    stub.says(report("AMBER", jobs="unreadable", background="unreadable", sources={"state": "off"},
                     new_warnings={"state": "unknown"}, freshness="unreadable",
                     budgets={"balances": "off", "searches": "unreadable"}, alerts="unreadable",
                     deploy={"id": None, "commit": None}))
    code, out, _err = run()
    assert code == 1
    assert out.splitlines() == [
        "StockAgent status, 12-10 17:50 IST, deploy unknown @ unknown: AMBER",
        "  jobs     unreadable", "  owner    unreadable", "  sources  off", "  warnings unknown", "  fresh    unreadable",
        "  budget   off · unreadable", "  alerts   unreadable"]


def test_an_app_from_before_the_owners_record_still_prints(stub, run):
    older = report()
    del older["background"]
    stub.says(older)
    code, out, _err = run()
    assert code == 0 and "  owner    not said" in out.splitlines()


def test_json_prints_the_whole_report(stub, run):
    stub.says(report("AMBER"))
    code, out, _err = run("--json")
    assert code == 1
    assert json.loads(out) == report("AMBER")


def test_the_watch_report_is_asked_for_and_printed(stub, run):
    stub.says(report(watch_report={
        "generated_at": "2026-12-06T20:00:00+05:30", "counts": {"passed": 1},
        "headline": "Production watches: 1 passed", "passed_earlier": [],
        "watches": [{"id": "PR-010-W1", "status": "passed", "line": "PR-010-W1: 5 sends"}]}))
    code, out, _err = run("--watch-report")
    assert code == 0
    assert stub.asked[0][0] == "/ops/status?watch_report=true"
    assert out.splitlines()[-2:] == ["  watches  Production watches: 1 passed (12-06 20:00)",
                                     "    PR-010-W1: 5 sends"]


@pytest.mark.parametrize("ending", ["/", "//"])
def test_a_slash_at_the_end_of_the_address_is_fine(stub, run, monkeypatch, ending):
    monkeypatch.setenv("OPS_BASE_URL", f" {stub.address}{ending} ")
    assert run()[0] == 0
    assert stub.asked[0][0] == "/ops/status"


def test_an_answer_that_repeats_the_token_is_printed_without_it(stub, run):
    stub.says(report("AMBER", reasons=[{"level": "AMBER", "line": f"seen {TOKEN} here"}]))
    for args in ((), ("--json",)):
        code, out, _err = run(*args)                    # `run` looks for the token
        assert code == 1
        assert "seen [token] here" in out


# ---------------------------------------------------------------------------
# No answer: always 3, with a reason
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("code,words", [
    (401, "HTTP 401: the token was refused"), (403, "HTTP 403"),
    (404, "HTTP 404: the status page is switched off"), (422, "HTTP 422"),
    (429, "HTTP 429: too many reads"), (500, "HTTP 500"), (503, "HTTP 503")])
def test_a_refusal_is_no_answer(stub, run, code, words):
    """Also when its body is a report: a verdict counts only with a 200."""
    stub.says(report("GREEN", line=TOKEN), code)
    no_answer(run(), words)


@pytest.mark.parametrize("body", [
    b"", b"<html>a login page</html>", b"[]", b"null", b'"GREEN"', b"{}", b"\xff\xfe\x00",
    b'{"schema": 1}', b'{"schema": 1, "verdict": "BLUE"}', b'{"verdict": "GREEN"}',
    b'{"schema": 2, "verdict": "GREEN"}', b'{"schema": 1, "verdict": ["GREEN"]}',
    b'{"schema": 1, "verdict": "GREEN"}',                 # a verdict with nothing under it
], ids=lambda body: repr(body)[:40])
def test_an_answer_that_is_not_a_report_is_no_answer(stub, run, body):
    stub.says(body)
    no_answer(run(), "no answer: ")


def test_an_endless_answer_is_not_read_to_its_end(stub, run):
    stub.says(report("GREEN", padding="x" * 2_000_000))
    no_answer(run(), "not a status report")


def test_nobody_listens_there(run, stub, monkeypatch):
    with socket.socket() as taken:                        # bound, never listening
        taken.bind(("127.0.0.1", 0))
        monkeypatch.setenv("OPS_BASE_URL", f"http://127.0.0.1:{taken.getsockname()[1]}")
        no_answer(run(), "could not be reached (ConnectionRefusedError)")


def test_an_app_that_never_answers_is_given_up(run, stub, monkeypatch):
    with socket.socket() as silent:                       # takes the call, says nothing
        silent.bind(("127.0.0.1", 0))
        silent.listen(1)
        monkeypatch.setenv("OPS_BASE_URL", f"http://127.0.0.1:{silent.getsockname()[1]}")
        no_answer(run("--timeout", "0.2"), "could not be reached (TimeoutError)")


@pytest.mark.parametrize("name", ["OPS_BASE_URL", "OPS_READ_TOKEN"])
@pytest.mark.parametrize("value", [None, "", "  "])
def test_a_variable_that_is_not_set(stub, run, monkeypatch, name, value):
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    no_answer(run(), "set OPS_BASE_URL and OPS_READ_TOKEN first")
    assert stub.asked == []


@pytest.mark.parametrize("args", [("--nonsense",), ("--timeout", "soon"), (TOKEN,)])
def test_a_wrong_argument_does_not_read_as_red(stub, run, args):
    """argparse would leave with 2, and would repeat what was typed."""
    no_answer(run(*args), "an argument was not understood")
    assert stub.asked == []


# ---------------------------------------------------------------------------
# Where the token may go
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("address", [
    "http://example.invalid", "http://127.0.0.1.example.invalid", "HTTP://example.invalid",
    "http://localhost@example.invalid", "ftp://127.0.0.1", "file:///etc/passwd",
    "example.invalid", "//example.invalid", "https://", "https://[::1",
    "https://user:pw@example.invalid", "https://example.invalid/?to=x",
    "https://example.invalid/#x"])
def test_an_address_the_token_must_not_go_to(stub, run, monkeypatch, address):
    import urllib.request

    def opened(*_a, **_k):
        raise AssertionError("the network was used")
    monkeypatch.setattr(urllib.request, "build_opener", opened)
    monkeypatch.setenv("OPS_BASE_URL", address)
    no_answer(run(), "OPS_BASE_URL ")


@pytest.mark.parametrize("code", [301, 302, 303, 307, 308])
def test_a_redirect_is_refused_and_its_target_never_called(stub, run, code):
    with serving() as other:
        stub.says(b"", code, Location=f"{other.address}/ops/status")
        no_answer(run(), f"HTTP {code}")
        assert other.asked == []
    assert len(stub.asked) == 1


@pytest.mark.parametrize("scheme", ["http", "HTTP"])
def test_plain_http_to_this_machine_goes_round_a_proxy(stub, run, monkeypatch, scheme):
    """A proxy would read the token: plain http is not encrypted."""
    with serving() as proxy:
        for name in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
            monkeypatch.setenv(name, proxy.address)
        monkeypatch.setenv("OPS_BASE_URL", stub.address.replace("http", scheme, 1))
        assert run()[0] == 0
        assert proxy.asked == []
    assert len(stub.asked) == 1


# ---------------------------------------------------------------------------
# As it is really run
# ---------------------------------------------------------------------------

def _shell(*args: str, **env: str) -> subprocess.CompletedProcess:
    """In a process of its own, with no installed package in reach (-I -S)."""
    kept = {k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "LANG")}
    return subprocess.run([sys.executable, "-I", "-S", str(SCRIPT), *args], timeout=60,
                          capture_output=True, text=True, encoding="utf-8",
                          env={**kept, "PYTHONIOENCODING": "utf-8", **env})


def test_as_a_command_with_the_standard_library_alone(stub):
    env = {"OPS_BASE_URL": stub.address, "OPS_READ_TOKEN": TOKEN}
    stub.says(report("RED"))
    red = _shell(**env)
    assert (red.returncode, red.stderr) == (2, "")
    assert red.stdout.splitlines()[0].endswith(": RED")
    stub.says(b"", 401)
    refused = _shell(**env)
    assert (refused.returncode, refused.stdout) == (3, "")
    assert refused.stderr == "no answer: HTTP 401: the token was refused, or the app has none set\n"
    wrong = _shell("--nonsense", **env)
    assert (wrong.returncode, wrong.stdout) == (3, "")
    assert _shell().returncode == 3                       # no variable set
    helped = _shell("--help")
    assert (helped.returncode, "3 no answer" in " ".join(helped.stdout.split())) == (0, True)
    for done in (red, refused, wrong, helped):
        assert TOKEN not in done.stdout + done.stderr
