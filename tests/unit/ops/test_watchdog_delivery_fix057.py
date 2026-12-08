"""FIX-057 — a dead channel, a stuck queue and a missing brief or review are
named to the owner in words.

The queue is the real outbox in a temporary atlas.db, driven by the real
drainer with the two transports stubbed; no message leaves the process.
"""
import sqlite3
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

import core.delivery.channels as channels
import core.delivery.outbox as outbox
import services.data.stores.atlas_store as atlas_store
from core.config import settings
from core.delivery import alerts
from core.delivery.channels import SendResult
from core.ops.watchdog import checks as C
from core.ops.watchdog import runner as R
from services.data.stores import log_store

IST = ZoneInfo("Asia/Kolkata")
OWNER = "u_owner"


def ist(day: str, hour: int = 6, minute: int = 30) -> datetime:
    return datetime.fromisoformat(day).replace(hour=hour, minute=minute, tzinfo=IST)


def utc(day: str, hour: int, minute: int = 0) -> str:
    """An IST wall-clock time, stored the way the outbox stores it."""
    return ist(day, hour, minute).astimezone(timezone.utc).isoformat(timespec="seconds")


@pytest.fixture()
def queue(tmp_path, monkeypatch):
    monkeypatch.setattr(atlas_store, "_DB_PATH", tmp_path / "atlas.db")
    monkeypatch.setattr(atlas_store, "_conn_holder", {"conn": None})
    atlas_store._reset_for_tests()
    monkeypatch.setenv("ATLAS_ENABLED", "true")
    for name in ("DELIVERY_ENABLED", "DELIVERY_EMAIL_ENABLED", "DELIVERY_PUSH_ENABLED"):
        monkeypatch.setattr(settings, name, True)
    monkeypatch.setattr(C, "_now_ist", lambda: ist("2026-12-08"))
    monkeypatch.setattr(alerts, "owner_audience", lambda: [OWNER])
    conn = atlas_store._get_conn()
    conn.execute("INSERT INTO users (user_id, email, pw_hash, created_at, consent_at)"
                 " VALUES (?,?,?,?,?)", (OWNER, "o@x.invalid", "h", "2026-01-01", "2026-01-01"))
    conn.commit()
    yield conn
    atlas_store._reset_for_tests()


_serial = [0]


def row(conn, channel, status, at, *, error=None, user=OWNER):
    """One outbox row as the drainer would have left it at `at`."""
    _serial[0] += 1
    conn.execute(
        "INSERT INTO outbox (user_id, channel, kind, payload_ref, dedupe_key, status,"
        " created_at, claimed_at, delivered_at, last_error) VALUES (?,?,'alert','{}',?,?,?,?,?,?)",
        (user, channel, f"k{_serial[0]}", status, at,
         None if status == "queued" else at, at if status == "delivered" else None, error))
    conn.commit()


def dead_email(conn, n=7):
    row(conn, "email", "delivered", utc("2026-11-26", 17, 22))
    for i in range(n):
        row(conn, "email", "dead", utc("2026-11-26", 18, 16 + i),
            error="permanent: SMTP authentication failed")
    row(conn, "push", "delivered", utc("2026-12-07", 9, 0))


# --- the channel checks ------------------------------------------------------

def test_a_dead_channel_is_named_in_words_with_counts_and_times(queue):
    dead_email(queue)
    result = C.run_check("delivery_email")
    assert result.state == "pending"
    assert result.detail == (
        "Email is failing: 7 messages could not be sent since 26 Nov 18:16 IST; "
        "the last one that went out was 26 Nov 17:22 IST. Push still works.")
    assert C.run_check("delivery_push").state == "satisfied"


def test_a_working_channel_and_one_stray_failure_say_nothing(queue):
    row(queue, "email", "delivered", utc("2026-12-07", 9, 0))
    assert C.run_check("delivery_email").state == "satisfied"
    row(queue, "email", "dead", utc("2026-12-07", 10, 0), error="unknown outcome: timeout")
    assert C.run_check("delivery_email").state == "satisfied"      # below the 2 of config
    row(queue, "email", "dead", utc("2026-12-07", 11, 0), error="unknown outcome: timeout")
    assert C.run_check("delivery_email").state == "pending"


def test_failures_before_the_last_message_that_went_out_do_not_count(queue):
    for hour in (9, 10, 11):
        row(queue, "email", "dead", utc("2026-12-06", hour), error="permanent: refused")
    row(queue, "email", "delivered", utc("2026-12-07", 9, 0))
    assert C.run_check("delivery_email").state == "satisfied"


def test_a_sent_row_moved_to_the_archive_still_counts_as_sent(queue):
    row(queue, "email", "dead", utc("2026-12-01", 9), error="permanent: refused")
    row(queue, "email", "dead", utc("2026-12-01", 10), error="permanent: refused")
    from services.data.stores import record_archive
    row(queue, "email", "delivered", utc("2026-12-02", 9))
    ids = [r[0] for r in queue.execute("SELECT id FROM outbox WHERE status='delivered'")]
    record_archive.move_rows(queue, "outbox", ids, reason="test",
                             delete_sql="DELETE FROM outbox WHERE id IN ({marks})")
    queue.commit()
    assert C.run_check("delivery_email").state == "satisfied"


def test_an_account_without_push_or_email_is_not_a_failing_channel(queue, monkeypatch):
    """Driven through the real drainer, so the refusal texts it stores are the
    ones the check leaves out."""
    queue.execute("INSERT INTO users (user_id, email, pw_hash, created_at, consent_at)"
                  " VALUES ('u_two','','h','2026-01-01','2026-01-01')")
    queue.commit()
    monkeypatch.setattr(settings, "VAPID_PRIVATE_KEY", "k")
    monkeypatch.setattr(channels, "webpush", lambda **kw: None)
    monkeypatch.setattr(channels.PushStore, "list", lambda self, user_id=None: [])
    from services.data.stores import user_store
    monkeypatch.setattr(user_store, "get_user", lambda uid: {"email": ""})
    for body in ("one", "two", "three"):
        assert outbox.enqueue_message("u_two", "T", body) == 2
    assert outbox.drain_once()["dead"] == 6
    assert C.run_check("delivery_push").state == "satisfied"
    assert C.run_check("delivery_email").state == "satisfied"


def test_the_owners_pruned_push_subscription_is_a_failing_channel(queue, monkeypatch):
    """The one subscription answers 410: the first row prunes it, every later
    row finds none. Through the real drainer."""
    class Gone(Exception):
        response = type("R", (), {"status_code": 410, "headers": {}})()

    subs = [{"endpoint": "https://push.invalid/1"}]

    def refuse(**kw):
        raise Gone()

    monkeypatch.setattr(settings, "VAPID_PRIVATE_KEY", "k")
    monkeypatch.setattr(settings, "DELIVERY_EMAIL_ENABLED", False)
    monkeypatch.setattr(channels, "webpush", refuse)
    monkeypatch.setattr(channels.PushStore, "list", lambda self, user_id=None: list(subs))
    monkeypatch.setattr(channels.PushStore, "remove",
                        lambda self, endpoint, user_id=None: subs.clear())
    for body in ("one", "two"):
        assert outbox.enqueue_message(OWNER, "T", body) == 1
        assert outbox.drain_once()["dead"] == 1
    assert subs == []
    monkeypatch.setattr(C, "_now_ist", lambda: datetime.now(IST))
    result = C.run_check("delivery_push")
    assert result.state == "pending"
    assert "Push is failing: 2 messages" in result.detail


def test_the_other_channel_is_not_said_to_work_without_proof(queue):
    """Push last sent before email's trouble began: that says nothing about now."""
    row(queue, "push", "delivered", utc("2026-11-20", 9, 0))
    for hour in (9, 10):
        row(queue, "email", "dead", utc("2026-12-07", hour), error="permanent: refused")
    detail = C.run_check("delivery_email").detail
    assert detail.startswith("Email is failing") and "Push" not in detail
    row(queue, "push", "delivered", utc("2026-12-07", 11, 0))
    assert C.run_check("delivery_email").detail.endswith("Push still works.")


def test_both_channels_failing_says_so(queue):
    dead_email(queue)
    queue.execute("DELETE FROM outbox WHERE channel='push'")
    for hour in (9, 10):
        row(queue, "push", "dead", utc("2026-12-07", hour), error="unconfigured: VAPID unset")
    assert C.run_check("delivery_email").detail.endswith("Push is failing too.")


def test_the_other_channel_only_stuck_is_not_called_failing(queue):
    dead_email(queue)
    row(queue, "push", "queued", utc("2026-12-08", 3, 0))
    assert C.run_check("delivery_email").detail.endswith("Push is stuck too.")


def test_a_message_waiting_too_long_is_a_stuck_channel(queue):
    row(queue, "email", "queued", utc("2026-12-08", 5, 0))           # 90 minutes old
    assert C.run_check("delivery_email").state == "satisfied"
    row(queue, "push", "queued", utc("2026-12-08", 3, 0))            # 210 minutes old
    result = C.run_check("delivery_push")
    assert result.state == "pending"
    assert "Push is stuck" in result.detail and "since 8 Dec 03:00 IST" in result.detail


def test_a_switched_off_channel_is_not_reported(queue, monkeypatch):
    dead_email(queue)
    monkeypatch.setattr(settings, "DELIVERY_EMAIL_ENABLED", False)
    assert C.run_check("delivery_email").state == "satisfied"


def test_an_unreadable_queue_is_unknown_never_healthy(queue, monkeypatch):
    def broken():
        raise sqlite3.OperationalError("disk I/O error")
    monkeypatch.setattr(atlas_store, "_get_conn", broken)
    assert C.run_check("delivery_email").state == "unknown"


# --- told once, again weekly, resolved, and again at once when it returns -----

def _registry(tmp_path, monkeypatch, *names):
    reg = tmp_path / "milestones.yaml"
    reg.write_text("invariants:\n" + "".join(
        f"  - {{id: {n}, kind: invariant, title: '{n}', check: {n}}}\n" for n in names),
        encoding="utf-8")
    monkeypatch.setattr(R, "_REGISTRY_PATH", reg)
    monkeypatch.setattr(R, "_STATE_PATH", tmp_path / "watchdog_state.json")
    monkeypatch.setattr(R, "_maybe_heartbeat", lambda *a: None)


def test_the_watchdog_tells_it_once_then_weekly_then_resolved_then_anew(
        queue, tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(R, "_broadcast", lambda events, title: sent.extend(events))
    _registry(tmp_path, monkeypatch, "delivery_email")

    def morning(day):
        before = len(sent)
        monkeypatch.setattr(C, "_now_ist", lambda: ist(day))
        R.run_watchdog(now=ist(day))
        return [e.message for e in sent[before:]]

    assert morning("2026-11-26") == []                     # nothing is wrong yet
    dead_email(queue)
    assert "Email is failing: 7 messages" in morning("2026-11-27")[0]
    assert morning("2026-11-28") == []
    assert morning("2026-12-03") == []
    assert len(morning("2026-12-04")) == 1                 # 7 days on
    row(queue, "email", "delivered", utc("2026-12-04", 12, 0))
    told = morning("2026-12-05")
    assert "Now satisfied" in told[0] and "4 Dec 12:00 IST" in told[0]
    for hour in (13, 14):                                  # dies again, days later
        row(queue, "email", "dead", utc("2026-12-05", hour), error="permanent: refused")
    assert "Email is failing: 2 messages" in morning("2026-12-06")[0]


def test_the_notice_reaches_the_inbox_and_the_push_queue(queue, tmp_path, monkeypatch):
    dead_email(queue)
    _registry(tmp_path, monkeypatch, "delivery_email")
    monkeypatch.setattr(alerts, "owner_audience", lambda: [OWNER])
    R.run_watchdog(now=ist("2026-12-08"))
    inbox = alerts.load_recent_alerts(user_id=OWNER)
    assert any("Email is failing" in r["message"] for r in inbox)
    queued = queue.execute("SELECT payload_ref FROM outbox WHERE channel='push'"
                           " AND status='queued'").fetchall()
    assert any("Email is failing" in r[0] for r in queued)


def test_a_day_the_check_cannot_answer_does_not_delay_a_new_fault(
        queue, tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(R, "_broadcast", lambda events, title: sent.extend(events))
    _registry(tmp_path, monkeypatch, "delivery_email")
    answer = {}
    monkeypatch.setattr(C, "run_check", lambda name: answer["now"])
    fault = C.CheckResult("pending", "Email is failing.", repeat_days=7, speak_when_new=True)
    unknown = C.CheckResult("unknown", "could not read")

    def morning(day, result):
        before = len(sent)
        answer["now"] = result
        R.run_watchdog(now=ist(day))
        return len(sent) - before

    assert morning("2026-12-01", C.CheckResult("satisfied", "fine")) == 0
    assert morning("2026-12-02", unknown) == 1
    assert morning("2026-12-03", fault) == 1          # new, so told at once
    assert morning("2026-12-04", unknown) == 1
    assert morning("2026-12-05", fault) == 0          # the same fault: weekly


def test_a_new_entry_whose_first_answer_was_unknown_still_tells_its_first_fault():
    from core.ops.watchdog.engine import evaluate
    from core.ops.watchdog.registry import Milestone
    entry = Milestone(id="e", kind="invariant", title="Email", check="delivery_email")
    _, state = evaluate([entry], {"e": C.CheckResult("unknown", "x")}, ist("2026-12-02"), {})
    fault = C.CheckResult("pending", "x", repeat_days=7, speak_when_new=True)
    notes, state = evaluate([entry], {"e": fault}, ist("2026-12-03"), state)
    assert len(notes) == 1
    assert evaluate([entry], {"e": fault}, ist("2026-12-04"), state)[0] == []


@pytest.mark.parametrize("before,told", [("pending", 0), ("satisfied", 1)])
def test_a_state_written_before_this_change_is_read(before, told):
    """No `last_known_state` key: `last_state` stands in for it."""
    from core.ops.watchdog.engine import evaluate
    from core.ops.watchdog.registry import Milestone
    entry = Milestone(id="e", kind="invariant", title="Email", check="delivery_email")
    prior = {"entries": {"e": {"last_level": "warning", "last_notified_date": "2026-12-01",
                               "last_state": before}}}
    fault = C.CheckResult("pending", "x", repeat_days=7, speak_when_new=True)
    assert len(evaluate([entry], {"e": fault}, ist("2026-12-03"), prior)[0]) == told


def test_a_members_missing_setup_is_left_out_beside_the_owners(queue):
    queue.execute("INSERT INTO users (user_id, email, pw_hash, created_at, consent_at)"
                  " VALUES ('u_two','','h','2026-01-01','2026-01-01')")
    for hour, user in ((9, "u_two"), (10, "u_two"), (11, OWNER)):
        row(queue, "push", "dead", utc("2026-12-07", hour), user=user,
            error=f"{channels.NO_PUSH_SUBSCRIPTION} (enable alerts in the PWA)")
    assert outbox.channel_health("push")["failed"] == 1


# --- the morning brief and the Sunday review ----------------------------------

@pytest.fixture()
def history(tmp_path, monkeypatch):
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH",
                        str(tmp_path / "telemetry.db"), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    monkeypatch.setattr(settings, "DELIVERY_ENABLED", True)
    from core.intelligence.rl import nse_calendar
    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS",
                        {datetime(2026, 12, 7).date()})      # a Monday holiday for the test
    yield
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


def ran(job_id, day, hour, minute, status="ok"):
    at = utc(day, hour, minute)
    assert log_store.log_job_run(job_id=job_id, started_at=at, finished_at=at, status=status)


def _brief_at(monkeypatch, now):
    monkeypatch.setattr(C, "_now_ist", lambda: now)
    return C.run_check("morning_brief_ran")


def test_a_brief_missing_on_a_trading_day_is_named_with_its_day(history, monkeypatch):
    ran("morning_brief", "2026-12-08", 8, 50)                       # Tuesday ran
    result = _brief_at(monkeypatch, ist("2026-12-10"))              # Wednesday did not
    assert result.state == "pending"
    assert "The morning brief did not run on Wed 9 Dec" in result.detail
    ran("morning_brief", "2026-12-09", 8, 50)
    assert _brief_at(monkeypatch, ist("2026-12-10")).state == "satisfied"


def test_a_holiday_and_a_weekend_ask_for_no_brief(history, monkeypatch):
    ran("morning_brief", "2026-12-04", 8, 50)                       # Friday
    for day in ("2026-12-05", "2026-12-06", "2026-12-07", "2026-12-08"):
        assert _brief_at(monkeypatch, ist(day)).state == "satisfied", day


def test_the_brief_is_not_called_missing_before_its_grace(history, monkeypatch):
    ran("morning_brief", "2026-12-08", 8, 50)
    assert _brief_at(monkeypatch, ist("2026-12-09", 11, 49)).state == "satisfied"
    assert _brief_at(monkeypatch, ist("2026-12-09", 11, 50)).state == "pending"


def test_a_sunday_without_the_review_is_named(history, monkeypatch):
    ran("weekly_review", "2026-11-29", 18, 0)
    monkeypatch.setattr(C, "_now_ist", lambda: ist("2026-12-07"))   # Monday
    result = C.run_check("weekly_review_ran")
    assert result.state == "pending"
    assert "The Sunday review did not run on Sun 6 Dec" in result.detail
    ran("weekly_review", "2026-12-06", 19, 30)                      # a late start counts
    assert C.run_check("weekly_review_ran").state == "satisfied"


def test_an_empty_job_history_is_unknown_not_a_missed_job(history, monkeypatch):
    monkeypatch.setattr(C, "_now_ist", lambda: ist("2026-12-10"))
    assert C.run_check("morning_brief_ran").state == "unknown"


def test_the_times_the_check_expects_are_the_schedulers(monkeypatch):
    from services.scheduler.python.scheduler import AutomobileScheduler
    monkeypatch.setattr(settings, "DELIVERY_ENABLED", True)
    sched = AutomobileScheduler()
    for job_id, at in (("morning_brief", C._BRIEF_AT), ("weekly_review", C._REVIEW_AT)):
        fields = {f.name: str(f) for f in sched._scheduler.get_job(job_id).trigger.fields}
        assert (int(fields["hour"]), int(fields["minute"])) == at


def test_the_four_checks_are_in_the_shipped_registry():
    from core.ops.watchdog.registry import load_registry
    names = {e.check for e in load_registry("config/milestones.yaml")}
    assert {"delivery_email", "delivery_push", "morning_brief_ran",
            "weekly_review_ran"} <= names


# --- the Sunday heartbeat ------------------------------------------------------

SUNDAY = ist("2026-12-06")


def _heartbeat_setup(tmp_path, monkeypatch):
    reg = tmp_path / "milestones.yaml"
    reg.write_text("invariants:\n  - {id: a, kind: invariant, title: Probe, check: probe}\n",
                   encoding="utf-8")
    monkeypatch.setattr(R, "_REGISTRY_PATH", reg)
    monkeypatch.setattr(R, "_STATE_PATH", tmp_path / "watchdog_state.json")
    monkeypatch.setattr(C, "run_check", lambda name: C.CheckResult("satisfied", "fine"))
    monkeypatch.setattr(alerts, "owner_audience", lambda: [OWNER])


def test_the_heartbeat_goes_by_push_email_and_the_inbox(queue, tmp_path, monkeypatch):
    _heartbeat_setup(tmp_path, monkeypatch)
    assert R.run_watchdog(now=SUNDAY)["heartbeat"] == "sent"
    rows = queue.execute("SELECT channel, payload_ref FROM outbox").fetchall()
    assert sorted(r[0] for r in rows) == ["email", "push"]
    assert all("Watchdog heartbeat" in r[1] for r in rows)
    inbox = alerts.load_recent_alerts(user_id=OWNER)
    assert [r["kind"] for r in inbox] == ["watchdog_heartbeat"]
    # a second run the same day sends nothing more, and that is not a failure
    assert R.run_watchdog(now=SUNDAY)["heartbeat"] == "sent"
    assert queue.execute("SELECT COUNT(*) FROM outbox").fetchone()[0] == 2


def test_a_heartbeat_no_channel_takes_is_recorded_as_failed(queue, tmp_path, monkeypatch):
    _heartbeat_setup(tmp_path, monkeypatch)
    monkeypatch.setattr(settings, "DELIVERY_ENABLED", False)
    assert R.run_watchdog(now=SUNDAY)["heartbeat"] == "failed"
    inbox = alerts.load_recent_alerts(user_id=OWNER)
    assert [r["delivered"] for r in inbox] == [False]


def test_the_watchdog_job_records_a_failed_heartbeat_as_partial(monkeypatch):
    from services.scheduler.python.scheduler import AutomobileScheduler
    out = {"evaluated": 3, "notified": 0, "levels": [], "heartbeat": "failed"}
    monkeypatch.setattr(R, "run_watchdog", lambda: out)
    result = AutomobileScheduler()._watchdog_job()
    assert result["status"] == "partial"
    assert result["note"] == "the Sunday heartbeat could not be sent"
    monkeypatch.setattr(R, "run_watchdog", lambda: {**out, "heartbeat": "sent"})
    assert AutomobileScheduler()._watchdog_job()["status"] == "ok"


def test_a_weekday_run_has_no_heartbeat(queue, tmp_path, monkeypatch):
    _heartbeat_setup(tmp_path, monkeypatch)
    assert "heartbeat" not in R.run_watchdog(now=ist("2026-12-08"))
