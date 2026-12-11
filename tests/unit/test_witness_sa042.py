"""SA-042 — an outside witness for missed jobs (Healthchecks.io → Telegram).

Independent invariants (expected values are written out by hand from the
card, never read back from the code under test):

- The card's ten jobs are configured, each slug names a job the scheduler
  registers, and each slug is one Healthchecks.io accepts.
- A run sends its start, then its result: ok and a gated run ping success
  ("ok", "skipped:gate"), partial and failed ping fail with their reason
  ("partial:ladders 0/5", "failed:ValueError"). A crashing job sends fail.
- A slow, failing, timing-out or unreachable witness changes nothing about
  the job: same return value, same recorded outcome, no delay, no raise.
- Only the slug and the status word leave the process: no note, ticker,
  user text or exception message, and the key never reaches a log line.
- With HC_PING_KEY unset no connection is attempted (the blocked-transport
  harness, tests/hermetic.py, sees none), while with it set the harness does
  see one: the first check is not vacuous.

Every test here starts at most two threads (the witness's one sender and,
in one test, nothing else), far under the box's 100-thread rule for tests.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from pathlib import Path

import pytest
import requests
import yaml

import core.ops.witness as witness
import services.data.stores.job_outcomes as jo
import services.scheduler.python.job_runs as jr
import services.scheduler.python.scheduler as sch
from tests import hermetic

REPO = Path(__file__).resolve().parents[2]
KEY = "Tst-ping_KEY0123456789a"          # shaped like a Healthchecks.io ping key
BASE = "https://hc-ping.com"

# The card's list, written out by hand (SA-042 "Acceptance criteria").
CARD_CHECKS = {
    "ops_watchdog", "ipo_refresh_am", "ipo_refresh_pm", "morning_brief", "rl_daily_review",
    "ipo_deep_dive", "bhavcopy_daily_sync", "data_backup_nightly", "audit_nightly",
    "weekly_review",
}


class FakeTransport:
    """Records every ping; answers with `code`, raises `exc`, or waits for
    `gate` first (a slow witness)."""

    def __init__(self, code: int = 200, exc: BaseException | None = None,
                 gate: threading.Event | None = None) -> None:
        self.code, self.exc, self.gate = code, exc, gate
        self.sent: list[tuple[str, bytes, float]] = []

    def __call__(self, url: str, body: bytes, timeout: float) -> int:
        if self.gate is not None:
            self.gate.wait(10)
        self.sent.append((url, body, timeout))
        if self.exc is not None:
            raise self.exc
        return self.code


@pytest.fixture
def settings():
    return witness._settings()


@pytest.fixture
def witness_on(monkeypatch, settings):
    """The witness switched on, with a fake transport; every queued ping is
    tried before the test's patches are undone."""
    monkeypatch.setattr(settings, "HC_PING_KEY", KEY, raising=False)
    fake = FakeTransport()
    monkeypatch.setattr(witness, "_transport", fake)
    yield fake
    if fake.gate is not None:
        fake.gate.set()
    assert witness.flush(15), "the witness's queue did not drain"


def _sent(fake: FakeTransport) -> list[tuple[str, bytes]]:
    assert witness.flush(5)
    return [(url, body) for url, body, _ in fake.sent]


# --------------------------------------------------------------------------
# The inventory
# --------------------------------------------------------------------------

def _every_switch_on(monkeypatch):
    from backend.shared.config import settings as macro_settings
    for name in ("DISCOVERY_ENABLED", "DELIVERY_ENABLED", "EVENTS_ENABLED",
                 "SCORECARD_ENABLED", "RL_EVENT_INGEST_ENABLED", "RL_RESEARCH_LOOP_ENABLED"):
        monkeypatch.setattr(sch.settings, name, True, raising=False)
    monkeypatch.setattr(macro_settings, "MACRO_NEWS_ENABLED", True, raising=False)
    monkeypatch.setattr(sch.settings, "EVENTS_MORNING", "08:15", raising=False)
    monkeypatch.setattr(sch.settings, "EVENTS_EVENING", "18:30", raising=False)
    real_cfg = sch.cfg
    monkeypatch.setattr(sch, "cfg", lambda key, fallback=None, **kw: True
                        if key.endswith(".enabled") else real_cfg(key, fallback=fallback, **kw))


def test_the_card_checks_are_configured_and_each_names_a_registered_job(monkeypatch, settings):
    checks = yaml.safe_load((REPO / "config.yaml").read_text(encoding="utf-8"))["ops"]["witness"]["checks"]
    assert set(checks) == CARD_CHECKS
    assert settings.WITNESS_CHECKS == checks
    _every_switch_on(monkeypatch)
    registered = {j.id for j in sch.AutomobileScheduler()._scheduler.get_jobs()}
    unregistered = sorted(set(checks) - registered)
    assert unregistered == [], f"ops.witness.checks names jobs nobody registers: {unregistered}"
    for job_id, slug in checks.items():
        # Healthchecks.io slugs: lowercase letters, digits, underscores, hyphens.
        assert isinstance(slug, str) and slug and set(slug) <= set(
            "abcdefghijklmnopqrstuvwxyz0123456789_-"), (job_id, slug)


def test_the_wrapper_registers_the_witness_hooks():
    assert jr.BEFORE_RUN_HOOKS == [witness.job_started]
    assert jr.AFTER_RUN_HOOKS[0] == witness.job_finished     # SA-034's follows it


# --------------------------------------------------------------------------
# What a run sends
# --------------------------------------------------------------------------

@pytest.mark.parametrize("record, ping", [
    ({"status": "ok", "produced": {"evaluated": 3}}, ("success", "ok")),
    ({"status": "skipped_by_gate", "note": "not a trading day"}, ("success", "skipped:gate")),
    ({"status": "partial", "expected": {"ladders": 5}, "produced": {"ladders": 0}},
     ("fail", "partial:ladders 0/5")),
    ({"status": "partial", "expected": {"reviews": 16}, "produced": {"reviews": 13},
      "note": "index for RELIANCE missing"}, ("fail", "partial:reviews 13/16")),
    ({"status": "partial", "expected": None, "produced": None, "note": "a stage fell over"},
     ("fail", "partial")),
    ({"status": "failed", "error_type": "TimeoutError", "note": "read timed out"},
     ("fail", "failed:TimeoutError")),
    ({"status": "failed", "expected": {"reviews": 16}, "produced": {"reviews": 0}},
     ("fail", "failed:reviews 0/16")),
    ({"status": "failed"}, ("fail", "failed")),
    ({"status": "done"}, ("fail", "failed")),
])
def test_each_status_maps_to_the_cards_ping(record, ping):
    assert witness.status_word(record) == ping


def test_a_status_word_carries_no_record_text_and_fits_100_characters():
    # Counts keyed by anything but a code-style unit (a ticker, an address)
    # and an error "class" that is really a message are left out.
    record = {"status": "partial", "expected": {"RELIANCE": 2, "a@b.in": 1, "reviews": 3},
              "produced": {"RELIANCE": 0, "a@b.in": 0, "reviews": 2}}
    assert witness.status_word(record) == ("fail", "partial:reviews 2/3")
    assert witness.status_word({"status": "failed", "error_type": "user a@b.in lost"}) == (
        "fail", "failed")
    many = {f"unit_{i:02d}": 9 for i in range(40)}
    kind, word = witness.status_word({"status": "partial", "expected": many, "produced": {}})
    assert kind == "fail" and len(word) == 100 and word.startswith("partial:unit_00 0/9")


def test_a_partial_run_sends_start_then_fail_with_its_reason(witness_on):
    returned = jr.outcome("partial", expected={"ladders": 5}, produced={"ladders": 0},
                          note="bid ladders 0 of 5")
    assert jr.run_recorded("ipo_refresh_pm", lambda: returned) is returned
    assert _sent(witness_on) == [
        (f"{BASE}/{KEY}/ipo_refresh_pm/start", b"start"),
        (f"{BASE}/{KEY}/ipo_refresh_pm/fail", b"partial:ladders 0/5"),
    ]


def test_an_ok_run_sends_success_with_the_3_second_timeout(witness_on):
    jr.run_recorded("audit_nightly", lambda: jr.outcome("ok", produced={"graded": 12}))
    assert witness.flush(5)
    assert witness_on.sent == [
        (f"{BASE}/{KEY}/audit_nightly/start", b"start", 3.0),
        (f"{BASE}/{KEY}/audit_nightly", b"ok", 3.0),
    ]


def test_a_gated_run_does_not_page(witness_on):
    jr.run_recorded("morning_brief", lambda: jr.skipped("not a trading day"))
    assert _sent(witness_on) == [(f"{BASE}/{KEY}/morning_brief/start", b"start"),
                                 (f"{BASE}/{KEY}/morning_brief", b"skipped:gate")]


def test_a_crashing_job_sends_fail_and_still_raises(witness_on):
    def crash():
        raise ValueError("RELIANCE for owner@example.com, token sk-or-123")
    with pytest.raises(ValueError, match="RELIANCE"):
        jr.run_recorded("ipo_deep_dive", crash)
    sent = _sent(witness_on)
    assert sent == [(f"{BASE}/{KEY}/ipo_deep_dive/start", b"start"),
                    (f"{BASE}/{KEY}/ipo_deep_dive/fail", b"failed:ValueError")]
    assert jo.load_job_outcomes()["ipo_deep_dive"]["status"] == "failed"


def test_only_the_slug_and_the_status_word_leave_the_process(witness_on):
    """A run whose note, detail and counts hold user text, tickers and a
    secret-looking string sends none of them."""
    private = ("HDFCBANK", "owner@example.com", "sk-or-v1-abc", "portfolio of user 7")
    jr.run_recorded("rl_daily_review", lambda: jr.outcome(
        "partial", expected={"reviews": 2}, produced={"reviews": 1},
        note=" ".join(private), detail={"tickers": ["HDFCBANK"], "user": "owner@example.com"}))
    sent = _sent(witness_on)
    assert sent == [(f"{BASE}/{KEY}/rl_daily_review/start", b"start"),
                    (f"{BASE}/{KEY}/rl_daily_review/fail", b"partial:reviews 1/2")]
    for url, body in sent:
        for text in private:
            assert text not in url and text.encode() not in body


def test_the_real_transport_posts_the_word_alone(monkeypatch):
    calls = []

    class Answer:
        status_code = 200

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return Answer()
    monkeypatch.setattr(requests, "post", fake_post)
    assert witness._post(f"{BASE}/{KEY}/audit_nightly", b"ok", 3.0) == 200
    assert calls == [(f"{BASE}/{KEY}/audit_nightly", {
        "data": b"ok", "timeout": 3.0, "headers": {"Content-Type": "text/plain; charset=utf-8"}})]


def test_a_job_outside_the_checks_sends_nothing(witness_on):
    jr.run_recorded("macro_daily_news", lambda: jr.outcome("ok"))
    assert _sent(witness_on) == []


def test_runs_ping_in_the_order_they_ran(witness_on):
    """One sender, oldest first: a fast run's result never overtakes its
    start, which would leave Healthchecks.io waiting for a success that
    already came."""
    order = ["ops_watchdog", "ipo_refresh_am", "morning_brief", "ops_watchdog", "weekly_review"]
    for job_id in order:
        jr.run_recorded(job_id, lambda: jr.skipped("gate"))
    expected = []
    for job_id in order:
        expected += [(f"{BASE}/{KEY}/{job_id}/start", b"start"),
                     (f"{BASE}/{KEY}/{job_id}", b"skipped:gate")]
    assert _sent(witness_on) == expected


# --------------------------------------------------------------------------
# A slow or dead witness cannot touch the job
# --------------------------------------------------------------------------

def _visible(entry: dict) -> dict:
    return {k: entry[k] for k in ("status", "expected", "produced", "error_type", "note")}


@pytest.mark.parametrize("answer", [
    {"code": 200},                                                   # success
    {"code": 500},                                                   # the witness fails
    {"exc": requests.Timeout("read timed out")},                     # timeout
    {"exc": requests.ConnectionError("Name or service not known")},  # unreachable
], ids=["success", "fail", "timeout", "unreachable"])
def test_the_job_result_is_the_same_whatever_the_witness_answers(witness_on, answer):
    witness_on.code = answer.get("code", 200)
    witness_on.exc = answer.get("exc")
    returned = jr.outcome("partial", expected={"ladders": 5}, produced={"ladders": 4},
                          note="bid ladders 4 of 5")
    assert jr.run_recorded("ipo_refresh_am", lambda: returned) is returned
    assert witness.flush(5)
    assert len(witness_on.sent) == 2              # one try each, never retried
    assert _visible(jo.load_job_outcomes()["ipo_refresh_am"]) == {
        "status": "partial", "expected": {"ladders": 5}, "produced": {"ladders": 4},
        "error_type": None, "note": "bid ladders 4 of 5"}


def test_a_hanging_witness_never_delays_a_job_and_never_piles_up_threads(witness_on, caplog):
    caplog.set_level(logging.WARNING, logger="core.ops.witness")
    witness_on.gate = threading.Event()           # every ping waits until released
    threads_before = threading.active_count()
    began = time.monotonic()
    for _ in range(60):                           # 120 pings against a queue of 64
        jr.run_recorded("data_backup_nightly", lambda: jr.outcome("ok"))
    elapsed = time.monotonic() - began
    assert elapsed < 2.0, f"60 runs took {elapsed:.2f}s behind a hanging witness"
    assert threading.active_count() - threads_before <= 1
    assert "pings waiting" in caplog.text and "dropped" in caplog.text
    witness_on.gate.set()
    assert witness.flush(15)
    assert 0 < len(witness_on.sent) <= witness.QUEUE_LIMIT + 1


def test_the_key_never_reaches_a_log_line(witness_on, caplog):
    caplog.set_level(logging.WARNING, logger="core.ops.witness")
    witness_on.exc = requests.ConnectionError(
        f"HTTPSConnectionPool(host='hc-ping.com'): Max retries exceeded with url: /{KEY}/ops_watchdog")
    jr.run_recorded("ops_watchdog", lambda: jr.outcome("ok"))
    assert witness.flush(5)
    witness_on.exc, witness_on.code = None, 404
    jr.run_recorded("ops_watchdog", lambda: jr.outcome("ok"))
    assert witness.flush(5)
    assert "ConnectionError" in caplog.text and "HTTP 404" in caplog.text
    assert KEY not in caplog.text


# --------------------------------------------------------------------------
# Off without the key
# --------------------------------------------------------------------------

def _crash():
    raise RuntimeError("the deep dive fell over")


def _three_runs():
    jr.run_recorded("ops_watchdog", lambda: jr.outcome("ok"))
    jr.run_recorded("morning_brief", lambda: jr.skipped("gate"))
    with pytest.raises(RuntimeError):
        jr.run_recorded("ipo_deep_dive", _crash)


def test_without_the_key_nothing_is_queued_and_no_thread_starts(monkeypatch, settings):
    monkeypatch.setattr(settings, "HC_PING_KEY", "", raising=False)
    fake = FakeTransport()
    monkeypatch.setattr(witness, "_transport", fake)
    started = []
    monkeypatch.setattr(witness, "_ensure_worker", lambda: started.append(1))
    _three_runs()
    assert fake.sent == [] and started == [] and witness._queue.unfinished_tasks == 0


@pytest.mark.parametrize("bad_key", ["has space", "a/b", "x" * 101])
def test_a_malformed_key_is_off_too(witness_on, monkeypatch, settings, bad_key):
    monkeypatch.setattr(settings, "HC_PING_KEY", bad_key)
    _three_runs()
    assert _sent(witness_on) == []


def test_the_blocked_transport_harness_sees_no_connection_without_the_key(monkeypatch, settings):
    """The real transport, under tests/hermetic.py's network block: with the
    key unset the harness records no attempt; set, it records the witness's
    one connection to hc-ping.com (so the first half proves something)."""
    monkeypatch.setattr(settings, "HC_PING_KEY", "", raising=False)
    with hermetic.expect_blocked() as off:
        _three_runs()
        assert witness.flush(5)
    assert off.attempts == []

    monkeypatch.setattr(settings, "HC_PING_KEY", KEY)
    with hermetic.expect_blocked() as on:
        jr.run_recorded("ops_watchdog", lambda: jr.skipped("gate"))
        assert witness.flush(15)
    hosts = {target.split(":")[0] for _, target, _ in on.attempts}
    assert hosts == {"hc-ping.com"}
    assert all("witness-ping" in frame for _, _, frame in on.attempts)
    monkeypatch.setattr(settings, "HC_PING_KEY", "")


def test_the_settings_read_the_key_from_the_environment_only():
    base = (REPO / "src/backend/shared/config/settings/base.py").read_text(encoding="utf-8")
    assert 'HC_PING_KEY: str = os.getenv("HC_PING_KEY", "")' in base
    config = (REPO / "config.yaml").read_text(encoding="utf-8")
    assert re.search(r"^\s*hc_ping_key\s*:", config, re.IGNORECASE | re.MULTILINE) is None
