"""SA-029: what the owner reads when the background work was lost
(core/delivery/ops_alerts.py, alert_background_lost).

- each kind of loss says what happened, when (IST), which run was cut, and that
  it is not repeated;
- one message a day for each kind, yet a second and a third death on one day
  are each told: the second may have cut the review;
- the worker that took the jobs over never waits for push or mail, and no
  failure in sending reaches it.

That it reaches the owner only: test_operator_notices_owner_only_fix008.py.
"""
from __future__ import annotations

import logging
import threading

import pytest

from core.delivery import alerts, ops_alerts

AT, SEEN = "2026-12-23T11:12:05+00:00", "2026-12-23T11:11:40+00:00"     # 16:42, 16:41 IST
REVIEW = {"rl_daily_review": "2026-12-23T11:00:02+00:00"}               # 16:30 IST


def _died(count: int = 1, jobs: dict | None = None, **changes) -> dict:
    return {"kind": "owner_died", "count": count, "jobs": jobs or {}, "last_seen": SEEN, "at": AT,
            **changes}


def _stopped(back: bool, jobs: dict | None = None) -> dict:
    return {"kind": "scheduler_stopped", "back": back, "told_down": False, "jobs": jobs or {},
            "last_seen": SEEN, "at": AT}


@pytest.fixture
def sent(monkeypatch):
    events: list = []
    monkeypatch.setattr(ops_alerts, "_dispatch", lambda send, name="": send())
    monkeypatch.setattr(alerts, "emit_owner_alerts",
                        lambda batch, title: events.extend(batch) or {"emitted": len(batch)})
    return events


def test_a_death_that_cut_the_review_says_so(sent):
    ops_alerts.alert_background_lost(_died(jobs=REVIEW))
    (event,) = sent
    assert (event.kind, event.severity) == ("background_owner_lost", "critical")
    for words in ("died", "took them over at 16:42 IST 23 Dec", "last sign of life was at 16:41 IST",
                  "Cut while running: rl_daily_review (started 16:30 IST 23 Dec)"):
        assert words in event.headline, words
    assert "not repeated" in event.next_step
    assert event.headline in event.message and event.next_step in event.message


def test_a_death_with_nothing_running_says_that(sent):
    ops_alerts.alert_background_lost(_died(last_seen=None, at="?"))
    (event,) = sent
    assert "No job was running." in event.headline and "an unknown time" in event.headline
    assert "last sign" not in event.headline and "death number" not in event.headline


def test_each_of_the_first_three_deaths_has_its_own_message(sent):
    for count in (1, 2, 3, 4, 9):
        ops_alerts.alert_background_lost(_died(count))
    assert [e.kind for e in sent] == ["background_owner_lost", "background_owner_lost_2",
                                      "background_owner_lost_3", "background_owner_lost_3",
                                      "background_owner_lost_3"]
    assert "death number 2 since the last deploy" in sent[1].headline


def test_a_scheduler_that_is_down_and_one_that_is_back_read_differently(sent):
    ops_alerts.alert_background_lost(_stopped(back=False, jobs=REVIEW))
    ops_alerts.alert_background_lost(_stopped(back=True))
    down, back = sent
    assert (down.kind, back.kind) == ("scheduler_down", "scheduler_back")
    assert "No scheduled job starts." in down.headline and "rl_daily_review" in down.headline
    assert "restart the app" in down.next_step
    assert "runs again since 16:42 IST 23 Dec" in back.headline
    assert "due in between runs now or you are told" in back.next_step      # SA-037


def test_a_long_outage_after_a_short_one_is_told_from_start_to_end(sent):
    """Alerts go out once a day and kind. The "stopped" message promises word
    when the scheduler runs again, also on a day that had a short outage."""
    ops_alerts.alert_background_lost(_stopped(back=True))
    ops_alerts.alert_background_lost(_stopped(back=False))
    ops_alerts.alert_background_lost({**_stopped(back=True), "told_down": True})
    assert "tells you when it runs again" in sent[1].next_step
    assert "runs again since" in sent[2].headline
    assert len({event.kind for event in sent}) == 3


def test_the_worker_does_not_wait_for_the_message(monkeypatch):
    asked, released, sender = threading.Event(), threading.Event(), []

    def slow(batch, title):
        sender.append(threading.current_thread())
        asked.set()
        released.wait(10)
        return {"emitted": 1}
    monkeypatch.setattr(alerts, "emit_owner_alerts", slow)
    ops_alerts.alert_background_lost(_died())               # returns while the mail server hangs
    assert asked.wait(5) and sender[0] is not threading.current_thread()
    assert sender[0].is_alive(), "still at the mail server"
    released.set()
    sender[0].join(5)


@pytest.mark.parametrize("notice", [_died(), {"kind": "owner_died"}, {}])
def test_a_message_that_cannot_be_sent_raises_nothing(monkeypatch, caplog, notice):
    def breaks(batch, title):
        raise OSError("mail server at 10.0.0.9 refused")
    monkeypatch.setattr(ops_alerts, "_dispatch", lambda send, name="": send())
    monkeypatch.setattr(alerts, "emit_owner_alerts", breaks)
    ops_alerts.alert_background_lost(notice)
    (line,) = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert "background alert failed" in line and "10.0.0.9" not in line
