"""FIX-058: queued is not delivered, and a short outage does not kill a message.

The real alerts layer, `deliver()`, outbox and drainer over a temp atlas.db;
only the two transports (and the clock) are fakes. Each case counts what the
transports were asked to send: that is what a person would receive."""
import json
from datetime import datetime, timedelta, timezone

import pytest
import requests

import core.delivery.alerts as alerts
import core.delivery.channels as channels
import core.delivery.outbox as outbox
import services.data.stores.atlas_store as atlas_store
from core.config import settings
from core.delivery.channels import SendResult

OK = SendResult(1, accepted_by="fake")
DOWN = SendResult(reason="transient: SMTPServerDisconnected")
NO_SUB = SendResult(reason="no push subscriptions registered", permanent=True)
REJECTED = SendResult(reason="permanent: SMTP login rejected", permanent=True)
UNKNOWN = SendResult(reason="unknown outcome: the connection failed during the send",
                     permanent=True)


class _Wire:
    """Both transports: what each was asked to send, and what it answers."""

    def __init__(self):
        self.push: list = []        # (minute, title)
        self.email: list = []       # (minute, idempotency key)
        self.answer = {"push": lambda minute: OK, "email": lambda minute: OK}
        self.minute = 0.0
        self.start = datetime(2026, 12, 8, 6, 0, tzinfo=timezone.utc)

    def now(self):
        return self.start + timedelta(minutes=self.minute)


@pytest.fixture()
def wire(tmp_path, monkeypatch):
    monkeypatch.setattr(atlas_store, "_DB_PATH", tmp_path / "atlas.db")
    monkeypatch.setattr(atlas_store, "_conn_holder", {"conn": None})
    atlas_store._reset_for_tests()
    monkeypatch.setenv("ATLAS_ENABLED", "true")
    for name in ("DELIVERY_ENABLED", "DELIVERY_PUSH_ENABLED", "DELIVERY_EMAIL_ENABLED"):
        monkeypatch.setattr(settings, name, True)
    conn = atlas_store._get_conn()
    conn.execute("INSERT INTO users (user_id, email, pw_hash, created_at, consent_at)"
                 " VALUES ('u_1','u1@example.invalid','h','2026-01-01','2026-01-01')")
    conn.commit()
    w = _Wire()

    def push(title, body, url="/", user_id=None):
        w.push.append((w.minute, title))
        return w.answer["push"](w.minute)

    def email(title, body, html_body=None, to="", idempotency_key=""):
        w.email.append((w.minute, idempotency_key))
        return w.answer["email"](w.minute)

    monkeypatch.setattr(channels, "send_push_result", push)
    monkeypatch.setattr(channels, "send_email_result", email)
    monkeypatch.setattr(channels, "resolve_recipient",
                        lambda uid: channels.Recipient("u1@example.invalid", ""))
    monkeypatch.setattr(outbox, "_now", w.now)
    w.log = tmp_path / "alerts_sent.jsonl"
    yield w
    atlas_store._reset_for_tests()


def _emit(w, symbol="AAA"):
    event = alerts.AlertEvent(date="2026-12-08", kind="advisor_exit", symbol=symbol,
                              message="stop breached", severity="critical")
    return alerts.emit_alerts([event], user_id="u_1", sent_log=str(w.log))


def _records(w):
    return [json.loads(line) for line in w.log.read_text("utf-8").splitlines()]


def _rows():
    return atlas_store._get_conn().execute(
        "SELECT id, channel, status, attempts, last_error, dedupe_key FROM outbox"
        " ORDER BY id").fetchall()


def _drain_until(w, minutes):
    """The drainer once a minute from now up to `minutes` after the start."""
    while w.minute <= minutes:
        outbox.drain_once()
        w.minute += 1


def test_a_queued_alert_is_recorded_queued_not_delivered(wire):
    out = _emit(wire)
    assert (out["delivered"], out["queued"]) == (False, True)
    (record,) = _records(wire)
    assert record["delivered"] is None and record["queued"] is True
    assert record["outbox_ids"] == [r["id"] for r in _rows()]
    assert wire.push == [] and wire.email == []


def test_while_queued_and_once_sent_it_is_not_sent_again(wire):
    _emit(wire)
    assert _emit(wire) == {"emitted": 0}          # still waiting
    outbox.drain_once()
    assert [r["status"] for r in _rows()] == ["delivered", "delivered"]
    assert _emit(wire) == {"emitted": 0}
    outbox.drain_once()
    assert (len(wire.push), len(wire.email), len(_rows())) == (1, 1, 2)


def test_an_alert_that_died_on_every_channel_is_tried_once_more_and_only_once(wire):
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: REJECTED}
    _emit(wire)
    outbox.drain_once()
    assert [r["status"] for r in _rows()] == ["dead", "dead"]

    again = _emit(wire)
    assert again["emitted"] == 1 and again["queued"] is True
    assert len(_rows()) == 4                       # new rows; the dead ones stay
    outbox.drain_once()
    assert [r["status"] for r in _rows()] == ["dead"] * 4

    for _ in range(3):                             # no flood
        assert _emit(wire) == {"emitted": 0}
        outbox.drain_once()
    assert (len(wire.push), len(wire.email)) == (2, 2)
    assert [r.get("retry", False) for r in _records(wire)] == [False, True]


def test_the_second_try_that_goes_out_ends_it(wire):
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: REJECTED}
    _emit(wire)
    outbox.drain_once()
    wire.answer = {"push": lambda m: OK, "email": lambda m: OK}   # fixed by then
    _emit(wire)
    outbox.drain_once()
    assert _emit(wire) == {"emitted": 0}
    assert [r["status"] for r in _rows()] == ["dead", "dead", "delivered", "delivered"]
    # Resend drops a repeat of the same message: both tries carry the same key.
    assert wire.email[0][1] == wire.email[1][1] != ""


@pytest.mark.parametrize("push, email", [
    (OK, REJECTED),          # one channel got it
    (NO_SUB, OK),
    (NO_SUB, UNKNOWN),       # the mail server may have accepted it
])
def test_no_second_try_when_a_channel_got_it_or_may_have(wire, push, email):
    wire.answer = {"push": lambda m: push, "email": lambda m: email}
    _emit(wire)
    outbox.drain_once()
    assert _emit(wire) == {"emitted": 0}
    assert len(_rows()) == 2


def test_a_send_cut_off_by_a_stopped_process_is_not_tried_again(wire):
    _emit(wire)
    conn = atlas_store._get_conn()
    conn.execute("UPDATE outbox SET status='sending', claimed_at=?",
                 (wire.start.isoformat(timespec="seconds"),))
    conn.commit()
    wire.minute = 120
    assert outbox.recover_interrupted() == 2
    assert _emit(wire) == {"emitted": 0}


def test_unreadable_or_missing_rows_do_not_send_again(wire):
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: REJECTED}
    _emit(wire)
    outbox.drain_once()
    ids = [r["id"] for r in _rows()]
    assert outbox.all_failed(ids) is True
    assert outbox.all_failed(ids + [999]) is False      # one row not found
    assert outbox.all_failed([]) is False
    assert outbox.all_failed(["not a number"]) is False


def test_each_alert_gets_its_own_second_try(wire):
    """AAA died; BBB, new in the same batch as the retry, is not held back."""
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: REJECTED}
    _emit(wire, "AAA")
    outbox.drain_once()
    events = [alerts.AlertEvent(date="2026-12-08", kind="advisor_exit", symbol=s,
                                message="stop breached", severity="critical")
              for s in ("AAA", "BBB")]
    out = alerts.emit_alerts(events, user_id="u_1", sent_log=str(wire.log))
    assert out["emitted"] == 2 and out["queued"] is True
    assert [(r["symbol"], r.get("retry", False)) for r in _records(wire)] == [
        ("AAA", False), ("AAA", True), ("BBB", False)]


def test_the_inbox_lists_a_retried_alert_once(wire):
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: REJECTED}
    _emit(wire, "OTHER")
    _emit(wire, "AAA")
    outbox.drain_once()
    _emit(wire, "AAA")
    listed = alerts.load_recent_alerts(user_id="u_1", sent_log=str(wire.log))
    assert [(r["symbol"], r.get("retry", False)) for r in listed] == [
        ("AAA", True), ("OTHER", False)]


def test_an_outage_of_two_hours_does_not_lose_the_message(wire):
    """The mail server is down for 120 minutes. With the configured waits the
    message still goes out, once."""
    wire.answer["push"] = lambda m: OK
    wire.answer["email"] = lambda m: DOWN if m < 120 else OK
    _emit(wire)
    _drain_until(wire, 300)
    email_row = next(r for r in _rows() if r["channel"] == "email")
    assert (email_row["status"], email_row["attempts"]) == ("delivered", 5)
    minutes = [m for m, _ in wire.email]
    assert len(minutes) == 5 and minutes[-1] >= 120


def test_a_row_that_never_gets_through_dies_after_the_last_wait(wire):
    wire.answer = {"push": lambda m: OK, "email": lambda m: DOWN}
    _emit(wire)
    _drain_until(wire, 400)
    email_row = next(r for r in _rows() if r["channel"] == "email")
    assert (email_row["status"], email_row["attempts"]) == ("dead", 5)
    assert email_row["last_error"].startswith("retries exhausted (5/5)")


def test_a_permanent_failure_still_dies_at_once(wire):
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: REJECTED}
    _emit(wire)
    _drain_until(wire, 300)
    assert (len(wire.push), len(wire.email)) == (1, 1)


def test_the_configured_waits_cover_two_hours_and_are_not_called_stuck():
    """The shipped config: every wait the attempts use adds up to at least two
    hours, and the watchdog's "stuck" limit sits above that whole window."""
    waits = outbox._backoff_minutes()[: outbox._max_attempts() - 1]
    assert len(waits) == outbox._max_attempts() - 1
    assert sum(waits) >= 120
    assert int(settings.OUTBOX_WAITING_WARN_MINUTES) > sum(waits)


# -- the job counts and the callers that ask "did it go?" ----------------------

def test_the_heartbeat_and_the_watch_report_take_queued_as_sent_on_its_way(monkeypatch):
    from core.ops.watchdog import report, runner
    queued = {"users": {"p": {"emitted": 1, "delivered": False, "queued": True}}}
    nothing = {"users": {"p": {"emitted": 1, "delivered": False, "queued": False}}}
    for answer, expected in ((queued, True), (nothing, False)):
        monkeypatch.setattr(alerts, "emit_owner_alerts", lambda *a, **k: answer)
        assert runner._send_heartbeat("body", datetime(2026, 12, 8).date()) is expected
    assert report._any_user(queued, "queued") and not report._any_user(queued, "delivered")


@pytest.mark.parametrize("job, target, result, produced", [
    ("_morning_brief_job", "core.delivery.brief.run_morning_brief",
     {"status": "completed", "users": 2, "users_due": 2, "queued": 2},
     {"briefs": 2, "queued": 2}),
    ("_weekly_review_job", "core.delivery.weekly.run_weekly_review",
     {"status": "completed", "users": 2, "users_due": 2, "queued": 1},
     {"reviews": 2, "queued": 1}),
])
def test_the_job_counts_say_queued(monkeypatch, job, target, result, produced):
    from services.scheduler.python.scheduler import AutomobileScheduler
    monkeypatch.setattr(target, lambda: result)
    monkeypatch.setattr("core.delivery.index_watch.run_index_watch",
                        lambda: {"degraded": []})
    out = getattr(AutomobileScheduler, job)(AutomobileScheduler.__new__(AutomobileScheduler))
    assert (out["status"], out["produced"]) == ("ok", produced)


def test_the_watch_report_job_counts_a_queued_report(monkeypatch):
    from services.scheduler.python.scheduler import AutomobileScheduler
    monkeypatch.setattr("core.ops.watchdog.report.run_watch_report",
                        lambda: {"listed": 3, "delivered": False, "queued": True,
                                 "counts": {}})
    out = AutomobileScheduler.__new__(AutomobileScheduler)._watch_report_job()
    assert out["status"] == "ok"
    assert out["produced"] == {"watches": 3, "delivered": 0, "queued": 1}


@pytest.mark.parametrize("module, run", [("brief", "run_morning_brief"),
                                         ("weekly", "run_weekly_review")])
def test_a_run_counts_the_users_whose_message_was_only_queued(monkeypatch, module, run):
    import importlib
    from datetime import date
    mod = importlib.import_module(f"core.delivery.{module}")

    class _Store:
        def __init__(self, user_id):
            self.user_id = user_id

        def save_brief(self, brief):
            pass

        def save_weekly(self, review):
            pass

    monkeypatch.setattr(mod, "PortfolioStore", _Store)
    monkeypatch.setattr(mod, "active_user_ids", lambda: ["a", "b", "c"])
    monkeypatch.setattr(mod, "deliver", lambda *a, user_id, **k: (
        {"delivered": False, "queued": 0} if user_id == "c"
        else {"delivered": False, "queued": 2}))
    if module == "brief":
        monkeypatch.setattr(mod, "is_trading_day", lambda d: True)
        monkeypatch.setattr(mod, "_before_the_open", lambda d: [])
        monkeypatch.setattr(mod, "build_morning_brief",
                            lambda *a, **k: {"lockin_flags": []})
        monkeypatch.setattr(mod, "render_brief_text", lambda b: "t")
        monkeypatch.setattr(mod.settings, "DELIVERY_BRIEF_HTML_ENABLED", False)
    else:
        monkeypatch.setattr(mod, "_benchmark_close_fn", lambda: None)
        monkeypatch.setattr(mod, "build_weekly_review", lambda *a, **k: {})
        monkeypatch.setattr(mod, "render_weekly_text", lambda r: "t")
    out = getattr(mod, run)(date(2026, 12, 7))
    assert (out["users"], out["queued"]) == (3, 2)


def test_a_message_that_used_up_its_retries_gets_the_second_try(wire):
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: DOWN}
    _emit(wire)
    _drain_until(wire, 200)
    assert [(r["status"], r["attempts"]) for r in _rows()] == [("dead", 1), ("dead", 5)]
    assert _emit(wire)["queued"] is True
    assert len(_rows()) == 4


def test_no_second_try_while_one_channel_still_waits(wire):
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: DOWN}
    _emit(wire)
    outbox.drain_once()                    # push dead, email waiting to retry
    assert _emit(wire) == {"emitted": 0}
    _drain_until(wire, 200)                # email dead too
    assert _emit(wire)["queued"] is True


def test_an_alert_that_shared_a_second_try_is_never_tried_a_third_time(wire):
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: REJECTED}
    events = [alerts.AlertEvent(date="2026-12-08", kind="advisor_exit", symbol=s,
                                message="stop breached", severity="critical")
              for s in ("AAA", "BBB")]
    emit = lambda: alerts.emit_alerts(events, user_id="u_1", sent_log=str(wire.log))
    _emit(wire, "AAA")
    outbox.drain_once()
    assert emit()["emitted"] == 2          # AAA again, BBB for the first time
    outbox.drain_once()
    assert emit()["emitted"] == 1          # BBB's one second try, not AAA's third
    outbox.drain_once()
    assert emit() == {"emitted": 0}
    assert [r["symbol"] for r in _records(wire)] == ["AAA", "AAA", "BBB", "BBB"]


@pytest.mark.parametrize("error, may_have_gone", [
    (requests.exceptions.ReadTimeout("Read timed out. (read timeout=20)"), True),
    (requests.exceptions.ConnectionError("Connection aborted."), True),
    (requests.exceptions.ConnectTimeout("connect timed out"), False),
])
def test_no_second_try_after_a_resend_request_that_got_no_answer(
        wire, monkeypatch, error, may_have_gone):
    """Resend may have accepted it: a second try could be a second email."""
    def post(*a, **k):
        raise error
    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(settings, "RESEND_API_KEY", "made-up")
    answer = channels._send_via_resend("s", "b", None, None, "u1@example.invalid", "k")
    wire.answer = {"push": lambda m: NO_SUB, "email": lambda m: answer}
    _emit(wire)
    _drain_until(wire, 200)
    assert [(r["status"], r["attempts"]) for r in _rows()] == [("dead", 1), ("dead", 5)]
    assert _emit(wire) == ({"emitted": 0} if may_have_gone else
                           {"emitted": 1, "delivered": False, "queued": True,
                            "kinds": ["advisor_exit"],
                            # ALERT-1: a queued send also names its rows
                            "outbox_ids": [3, 4]})


def test_a_queued_watch_report_names_its_passed_watch_once(tmp_path, monkeypatch):
    """The whole report run: queued counts as told, nothing queued does not."""
    from core.ops.watchdog import report
    watch = type("W", (), {"id": "W-1"})()
    result = type("R", (), {"state": "passed"})()
    monkeypatch.setattr(report, "load_watches", lambda path: [watch])
    monkeypatch.setattr(report, "run_watch", lambda w: result)
    monkeypatch.setattr(report, "build_report", lambda *a: {
        "watches": [{"id": "W-1", "status": "passed"}], "passed_earlier": [],
        "counts": {"passed": 1}})
    monkeypatch.setattr(report, "_message", lambda r, today: "event")
    monkeypatch.setattr(report, "_REPORT_PATH", tmp_path / "report.json")
    monkeypatch.setattr(report, "_STATE_PATH", tmp_path / "state.json")
    for queued, told in ((False, False), (True, True)):
        monkeypatch.setattr(report, "_send", lambda events, title: {
            "users": {"p": {"emitted": 1, "delivered": False, "queued": queued}}})
        out = report.run_watch_report(datetime(2026, 12, 13, 18, 0, tzinfo=timezone.utc))
        assert (out["delivered"], out["queued"]) == (False, queued)
        saved = json.loads((tmp_path / "state.json").read_text("utf-8"))
        assert ("W-1" in saved["reported_passed"]) is told
