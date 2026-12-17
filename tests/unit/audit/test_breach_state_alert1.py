"""ALERT-1 item 2: a standing breach is told when it starts, changes or ends, not
every night. From 21 Aug to 2 Dec 2026 the same hit-rate breach went out 55
times, once a night, because the alert's dedupe key holds the date."""
from unittest.mock import patch

import pytest

import core.audit.thresholds as th


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setattr(th, "_STATE_PATH", tmp_path / "audit_breach_state.json")


@pytest.fixture(autouse=True)
def _defaults(monkeypatch):
    monkeypatch.setattr(th, "_cfg", lambda key, default: default)


class Mailbox:
    """Stands for emit_owner_alerts: what one owner's send returns."""

    def __init__(self, **result):
        self.result = {"emitted": 1, "delivered": True, "queued": False} | result
        self.batches = []

    def __call__(self, events, title="", sent_log=None):
        self.batches.append(list(events))
        return {"users": {"owner": dict(self.result)}, "emitted": self.result["emitted"]}

    @property
    def kinds(self):
        return [[e.kind for e in batch] for batch in self.batches]


def report(hit=0.35, n=700, spread=3.0, lag=None):
    return {"min_n": 30, "hit_rate": {"60": {"n": n, "value": hit}},
            "conviction_spread": spread, "portfolio_excess_pct": lag}


def night(box, **kw):
    """One night of the 23:45 job's breach check."""
    r = report(**kw)
    with patch.object(th, "emit_owner_alerts", box):
        return th.emit_breaches(th.evaluate_breaches(r), th.readings(r))


HIT = "audit_min_hit_rate_60d"
CLEARED = "audit_min_hit_rate_60d_cleared"


def test_a_standing_breach_is_sent_once():
    box = Mailbox()
    night(box, hit=0.363)
    night(box, hit=0.352)          # the figure moves a little every night
    night(box, hit=0.349)
    assert box.kinds == [[HIT]]


def test_a_breach_that_moves_a_step_is_sent_again_with_what_it_was():
    box = Mailbox()
    night(box, hit=0.36)
    night(box, hit=0.30)           # 6 points worse than the last message
    assert box.kinds == [[HIT], [HIT]]
    second = box.batches[1][0].message
    assert "30.0%" in second and "36.0%" in second
    night(box, hit=0.31)           # measured from the last message, not the first
    assert len(box.batches) == 2


def test_an_ended_breach_is_sent_once_and_a_returned_one_is_sent_again():
    box = Mailbox()
    night(box, hit=0.36)
    night(box, hit=0.50)
    night(box, hit=0.52)
    assert box.kinds == [[HIT], [CLEARED]]
    assert "50.0%" in box.batches[1][0].message
    assert box.batches[1][0].severity == "info"
    night(box, hit=0.40)
    assert box.kinds == [[HIT], [CLEARED], [HIT]]


def test_hovering_at_the_floor_does_not_send_every_night():
    box = Mailbox()
    night(box, hit=0.449)
    for hit in (0.451, 0.449, 0.455, 0.448):
        night(box, hit=hit)
    assert box.kinds == [[HIT]]


def test_a_figure_that_cannot_be_judged_is_not_an_ended_breach():
    box = Mailbox()
    night(box, hit=0.36)
    night(box, hit=0.90, n=3)      # thin sample: nothing is known
    night(box, spread=None, hit=None)
    assert box.kinds == [[HIT]]


def test_every_rule_keeps_its_own_state():
    box = Mailbox()
    night(box, hit=0.36)
    night(box, hit=0.36, spread=0.2)
    night(box, hit=0.36, spread=0.2, lag=-15.0)
    night(box, hit=0.36, spread=4.0, lag=-15.0)
    assert box.kinds == [[HIT], ["audit_conviction_flat_spread"],
                         ["audit_max_bench_lag_pct"],
                         ["audit_conviction_flat_spread_cleared"]]


@pytest.mark.parametrize("failed", [
    {"delivered": False},                                   # no channel took it
    {"emitted": 0, "delivered": False, "error": "disk full"},
])
def test_a_message_that_reached_nobody_is_sent_again_next_night(failed):
    night(Mailbox(**failed), hit=0.36)
    box = Mailbox()
    night(box, hit=0.36)
    night(box, hit=0.36)
    assert box.kinds == [[HIT]]


def test_an_undelivered_end_is_told_again():
    night(Mailbox(), hit=0.36)
    night(Mailbox(delivered=False), hit=0.50)
    box = Mailbox()
    night(box, hit=0.50)
    night(box, hit=0.50)
    assert box.kinds == [[CLEARED]]


def test_an_ended_notice_that_was_queued_and_died_is_sent_again(monkeypatch):
    night(Mailbox(), hit=0.36)
    night(Mailbox(delivered=False, queued=True, outbox_ids=[9]), hit=0.50)
    box = Mailbox()
    monkeypatch.setattr(th, "all_failed", lambda ids: False)
    night(box, hit=0.50)
    assert box.batches == []       # still waiting in the outbox
    monkeypatch.setattr(th, "all_failed", lambda ids: ids == [9])
    night(box, hit=0.50)
    night(box, hit=0.50)
    assert box.kinds == [[CLEARED]]


def test_a_breach_that_returns_after_a_queued_end_starts_again():
    night(Mailbox(), hit=0.36)
    night(Mailbox(delivered=False, queued=True, outbox_ids=[9]), hit=0.50)
    box = Mailbox()
    night(box, hit=0.36)
    assert box.kinds == [[HIT]] and "when last told" not in box.batches[0][0].message


@pytest.mark.parametrize("figure", [float("nan"), float("-inf")])
def test_a_figure_that_is_not_a_number_is_no_breach_and_no_end(figure):
    box = Mailbox()
    night(box, hit=0.50, lag=figure, spread=figure)
    assert box.batches == []
    night(box, hit=0.36)
    night(box, hit=figure)
    assert box.kinds == [[HIT]]


def test_a_queued_message_that_died_is_sent_again(monkeypatch):
    night(Mailbox(delivered=False, queued=True, outbox_ids=[7]), hit=0.36)
    box = Mailbox()
    monkeypatch.setattr(th, "all_failed", lambda ids: False)
    night(box, hit=0.36)
    assert box.batches == []       # still waiting in the outbox
    monkeypatch.setattr(th, "all_failed", lambda ids: ids == [7])
    night(box, hit=0.36)
    night(box, hit=0.36)
    assert box.kinds == [[HIT]]


def test_alerts_switched_off_keep_no_state(monkeypatch):
    monkeypatch.setattr(th, "_cfg",
                        lambda k, d: False if k == "audit.alerts_enabled" else d)
    box = Mailbox()
    night(box, hit=0.36)
    assert box.batches == []
    monkeypatch.setattr(th, "_cfg", lambda k, d: d)
    night(box, hit=0.36)
    assert box.kinds == [[HIT]]


def test_an_unreadable_state_file_sends_rather_than_stays_silent():
    th._STATE_PATH.write_text("not json", encoding="utf-8")
    box = Mailbox()
    night(box, hit=0.36)
    night(box, hit=0.36)
    assert box.kinds == [[HIT]]


def test_the_real_send_path_tells_a_standing_breach_once(tmp_path, monkeypatch):
    """Through emit_alerts and its sent log, as the job calls it."""
    import core.delivery.alerts as alerts

    sent = []
    monkeypatch.setattr(alerts, "deliver",
                        lambda title, body, **kw: sent.append(body) or {"delivered": True})
    monkeypatch.setattr(alerts, "owner_audience", lambda: ["owner"])
    monkeypatch.setattr(alerts, "_sent_log_path", lambda s: tmp_path / "sent.jsonl")
    r = report(hit=0.36)

    class Nights(th.date):
        """A new day each run: the sent log's date-and-kind dedupe cannot hide a repeat."""
        day = 0

        @classmethod
        def today(cls):
            return th.date(2026, 12, cls.day)

    monkeypatch.setattr(th, "date", Nights)
    for Nights.day in (1, 2, 3):
        th.emit_breaches(th.evaluate_breaches(r), th.readings(r))
    assert len(sent) == 1 and "36.0%" in sent[0]
