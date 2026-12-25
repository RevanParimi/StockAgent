"""FRESH-1 part C — the guest books' own evening job (`guest_book_daily`, 20:00 IST).

Each test runs the job as the scheduler does, the registered job through its
recorder, and reads what the owner reads: the run's record. The evening is
Tue 14 Jul 2026; the session under review is Mon 13 Jul. The main book's own
record for the day is written by the code that writes it in production. In
most tests the review, the forecast, the events and the pipeline are fakes
that say who called them, in order; the last test runs the real review and
the real forecast, and compares the disk.

What each test expects, worked by hand:
- no guest book: the job is a gate (`skipped_by_gate`) and calls nothing;
- it trades only after the main book's run of that evening has ended, however
  it ended; if it has not, the lost day is `failed`, not skipped;
- it reviews the guest's stocks the main book's reviews do not cover daily,
  each once a session, then makes this month's missing forecasts, then trades;
- a forecast made tonight starts at the next session, so a new stock's review
  is "not due", never a failure;
- past its time budget nothing new starts, and the trades still run;
- whatever is missing is named in the job's own record and its own alerts;
  the main book's record is never touched.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import pytest

import services.data.stores.job_outcomes as jo
from backend.shared.pipeline.no_analysis import AnalysisUnavailable
from core.config import settings
from core.intelligence.rl import nse_calendar
from core.intelligence.rl.stores.prediction_store import PredictionStore
from core.intelligence.rl.workflows import review_outcomes as ro
from core.schemas.feedback import DailyForecast, FeedbackEntry, PredictionEnvelope
from services.scheduler.python import review_runs
from services.scheduler.python.scheduler import AutomobileScheduler
from tests.unit import test_guest_lane_fresh1 as lane
from tests.unit.test_guest_lane_fresh1 import forecast, review  # noqa: F401  (fixtures)
from tests.unit.test_job_runs_sa036 import db  # noqa: F401  (fixture)
from tests.unit.test_second_book_fresh1 import (  # noqa: F401  (world is a fixture)
    GUEST, MAIN, MEMBER, _book, _entry, _h, _mark, _write_managed, world)

IST = timezone(timedelta(hours=5, minutes=30))
TUE, MON = date(2026, 7, 14), date(2026, 7, 13)
HOLIDAY, AFTER_IT, BEFORE_IT = date(2026, 9, 14), date(2026, 9, 15), date(2026, 9, 11)
JOB = "guest_book_daily"


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), IST)


class Evening:
    """The outside of the job: what each call returns, and who was called."""

    def __init__(self, monkeypatch) -> None:
        self._patch = monkeypatch
        self.calls: list[tuple] = []
        self.review: dict[str, object] = {}      # symbol -> status word, or what it raises
        self.forecast: dict[str, Exception] = {}
        self.feed: object = {"status": "ok"}
        self.pipeline: object = {"status": "completed", "users": 1, "holdings": 0,
                                 "not_advised": [], "steps_failed": {}}
        self.alerts: list[str] = []
        self.minutes = 0.0                       # the job's stopwatch
        self.takes: dict[str, float] = {}        # symbol -> minutes its review or forecast takes
        self.clock(_at(TUE, 20))

    def clock(self, now: datetime) -> None:
        self._patch.setattr(nse_calendar, "now_ist", lambda: now)
        self._patch.setattr(jo, "_now", lambda: now.astimezone(timezone.utc).isoformat())

    def _answer(self, what):
        if isinstance(what, Exception):
            raise what
        return what

    def run_review(self, symbol, day, sector="automobile", **kw):
        self.calls.append(("review", symbol, day, sector, kw))
        self.minutes += self.takes.get(symbol, 0)
        status = self._answer(self.review.get(symbol, "completed"))
        return {"status": status, "ticker": symbol, "date": day.isoformat()}

    def run_forecast(self, symbol, sector="automobile", **kw):
        self.calls.append(("forecast", symbol, sector, kw))
        self.minutes += self.takes.get(symbol, 0)
        self._answer(self.forecast.get(symbol))

    def run_feed(self):
        self.calls.append(("feed",))
        return self._answer(self.feed)

    def run_pipeline(self, day, **kw):
        self.calls.append(("pipeline", day, kw))
        return self._answer(self.pipeline)

    def did(self, kind: str) -> list[str]:
        return [c[1] for c in self.calls if c[0] == kind]

    def order(self) -> list[str]:
        return list(dict.fromkeys(c[0] for c in self.calls))

    def run(self) -> dict:
        """Run the registered job; its entry in the last-run view."""
        AutomobileScheduler()._scheduler.get_job(JOB).func()
        return jo.load_job_outcomes()[JOB]


@pytest.fixture
def job(world, db, monkeypatch):  # noqa: F811
    import core.delivery.alerts as alerts
    import core.events.feed as feed
    import core.intelligence.rl.workflows.daily_review as dr
    import core.intelligence.rl.workflows.generate_forecast as gf
    import core.portfolio.pipeline as pipeline
    import services.scheduler.python.guest_book as guest_book
    evening = Evening(monkeypatch)
    monkeypatch.setattr(settings, "GUEST_DATA_DIR", str(world / "guest"))
    monkeypatch.setattr(feed, "run_guest_event_feed", evening.run_feed)
    monkeypatch.setattr(dr, "run_daily_review", evening.run_review)
    monkeypatch.setattr(gf, "generate_forecast", evening.run_forecast)
    monkeypatch.setattr(pipeline, "run_post_review_pipeline", evening.run_pipeline)
    monkeypatch.setattr(guest_book, "_clock", lambda: evening.minutes * 60)
    monkeypatch.setattr(alerts, "emit_owner_alerts",
                        lambda events, **kw: evening.alerts.extend(e.kind for e in events))
    return evening


def _guest(world, *symbols: str, sector: str = "pharma") -> None:  # noqa: F811
    _book(world, MAIN, [_h("MMM")])
    _book(world, GUEST, [_h(s, sector=sector) for s in symbols])
    _mark(world)


def _main_ran(day: date = TUE, session: date = MON, *, status: str = "completed",
              pipeline: str = "completed") -> None:
    """The main book's scheduled run of `day`, as the 16:30 job records it."""
    record = ro.summarize(session.isoformat(), ["MMM"], {"MMM": ro.classify(
        "MMM", session.isoformat(), {"status": status})})
    out = review_runs.review_outcome(record, "", pipeline)
    jo.record_job_run(review_runs.REVIEW_JOB_ID, status=out["status"],
                      scheduled_for=_at(day, 16, 30).isoformat(),
                      started_at=_at(day, 16, 30).astimezone(timezone.utc).isoformat(),
                      finished_at=_at(day, 17, 25).astimezone(timezone.utc).isoformat(),
                      expected=out["expected"], produced=out["produced"], note=out["note"],
                      detail=out["detail"])


def _by_hand(trigger: str, session: date = MON, **pipeline) -> None:
    """A run by hand (or a deploy's self-heal), recorded by its own writer."""
    reviews = {session.isoformat(): {"MMM": ro.ReviewOutcome("MMM", ro.COMPLETED)}}
    review_runs.record_manual_reviews(trigger, _at(TUE, 18).isoformat(), reviews, **pipeline)


def _has_forecast(symbol: str, cycle_day: date = TUE, sector: str = "pharma") -> None:
    PredictionStore(symbol, sector=sector, base_dir=str(
        Path(settings.GUEST_DATA_DIR) / "predictions")).save_envelope(PredictionEnvelope(
            ticker=symbol, sector=sector, cycle_id=f"{symbol}_{cycle_day:%Y-%m}",
            generated_at=f"{cycle_day.isoformat()}T00:00:00", base_close=100.0,
            daily_forecasts=[DailyForecast(
                day=1, date=cycle_day.isoformat(), predicted_close=100.0, predicted_verdict="BUY",
                predicted_agent_scores={"risk": 0.5}, confidence=0.5)]))


def _was_reviewed(symbol: str, session: date, cycle: str) -> None:
    PredictionStore(symbol, sector="pharma", base_dir=str(
        Path(settings.GUEST_DATA_DIR) / "predictions")).append_feedback_entry(FeedbackEntry(
            day=1, date=session.isoformat(), predicted_close=100.0, actual_close=99.0,
            price_error_pct=-1.0, predicted_verdict="BUY", actual_direction="DOWN",
            direction_correct=False), f"{symbol}_{cycle}")


# ---------------------------------------------------------------------------
# When it runs, and when it does not
# ---------------------------------------------------------------------------

def test_it_is_due_at_2000_ist_on_weekdays_only():
    """After the 19:00 close file, before the 23:00 jobs. From a Friday
    evening just past it, the next is Monday's."""
    trigger = AutomobileScheduler()._scheduler.get_job(JOB).trigger
    friday = _at(date(2026, 7, 17), 20)
    assert trigger.get_next_fire_time(None, friday) == friday
    assert trigger.get_next_fire_time(friday, friday + timedelta(seconds=1)) == _at(
        date(2026, 7, 20), 20)


def test_with_no_guest_book_the_job_is_a_gate(world, job):  # noqa: F811
    """Today's state: the main book and an ordinary member. Nothing is called,
    and the guest folder is not made."""
    _book(world, MAIN, [_h("MMM")])
    _book(world, MEMBER, [_h("AAA")])
    _main_ran()
    out = job.run()
    assert (out["status"], out["note"], job.calls) == ("skipped_by_gate", "no guest book", [])
    assert not (world / "guest").exists() and job.alerts == []


# ---------------------------------------------------------------------------
# The main book first
# ---------------------------------------------------------------------------

def _never() -> None:
    """Nothing is on record: the run is still going, or a deploy killed it."""


def _self_heal() -> None:
    """A deploy that evening reviewed a missed stock, and traded nothing."""
    _by_hand("startup self-heal")


def _self_heal_after_yesterday() -> None:
    """Yesterday's run reviewed the Friday before and traded; tonight's deploy
    reviewed Monday's session again, and tonight's own run never ended."""
    _main_ran(MON, date(2026, 7, 10))
    _self_heal()


def _backfill_of_an_older_session() -> None:
    """A rerun by hand tonight, trades included, but of Friday's session."""
    _by_hand("backfill", date(2026, 7, 10), pipeline_date="2026-07-10", pipeline="completed")


@pytest.mark.parametrize("main", [_never, _self_heal, _self_heal_after_yesterday,
                                  _backfill_of_an_older_session],
                         ids=lambda f: f.__name__.strip("_"))
def test_a_guest_waits_for_the_main_book_and_says_so(world, job, caplog, main):  # noqa: F811
    _guest(world, "OWN")
    main()
    with caplog.at_level(logging.ERROR):
        out = job.run()
    assert out["status"] == "failed" and "main book" in out["note"]
    assert job.calls == []
    assert any("main book" in r.getMessage() for r in caplog.records
               if r.levelno >= logging.ERROR)


def test_yesterdays_run_of_the_same_session_is_not_tonights(world, job):  # noqa: F811
    """Mon 14 Sep 2026 is a holiday: its 16:30 run reviewed Friday's session,
    and Tuesday's must review that session again. Its record, for the same
    session and with the pipeline run, is a day old."""
    _guest(world, "OWN")
    job.clock(_at(AFTER_IT, 20))
    _main_ran(HOLIDAY, BEFORE_IT)
    assert job.run()["status"] == "failed" and job.calls == []


def test_a_crash_that_kept_an_older_runs_detail_is_not_tonights_run(world, job):  # noqa: F811
    """A failed run with no detail of its own keeps the earlier run's in the
    view. Tonight's end time beside yesterday's review of the same session
    does not say that tonight's trades were made."""
    _guest(world, "OWN")
    job.clock(_at(AFTER_IT, 20))
    _main_ran(HOLIDAY, BEFORE_IT)
    jo.record_job_run(review_runs.REVIEW_JOB_ID, status="failed", error_type="OSError",
                      started_at=_at(AFTER_IT, 18).isoformat())
    entry = jo.load_job_outcomes()[review_runs.REVIEW_JOB_ID]
    assert entry["detail_from"] and entry["detail"]["pipeline_status"] == "completed"
    assert job.run()["status"] == "failed" and job.calls == []


def _scheduled() -> None:
    _main_ran()


def _scheduled_and_short() -> None:
    _main_ran(status="no_envelope", pipeline="failed")


def _crashed() -> None:
    jo.record_job_run(review_runs.REVIEW_JOB_ID, status="failed", error_type="OSError",
                      scheduled_for=_at(TUE, 16, 30).isoformat(),
                      started_at=_at(TUE, 16, 30).isoformat())


def _backfill_with_trades() -> None:
    _by_hand("backfill", pipeline_date=MON.isoformat(), pipeline="completed")


@pytest.mark.parametrize("main", [_scheduled, _scheduled_and_short, _crashed,
                                  _backfill_with_trades], ids=lambda f: f.__name__.strip("_"))
def test_it_runs_once_the_main_run_has_ended_however_it_ended(world, job, main):  # noqa: F811
    _guest(world, "OWN")
    _has_forecast("OWN")
    main()
    before = jo.load_job_outcomes()[review_runs.REVIEW_JOB_ID]
    assert job.run()["status"] == "ok"
    assert job.order() == ["feed", "review", "pipeline"]
    assert jo.load_job_outcomes()[review_runs.REVIEW_JOB_ID] == before


def test_the_last_run_view_alone_is_enough(world, job, monkeypatch):  # noqa: F811
    """The history file cannot be read; the view still says tonight's run
    reviewed the session and traded."""
    import services.data.stores.log_store as log_store
    _guest(world, "OWN")
    _main_ran()
    monkeypatch.setattr(log_store, "job_run_rows", lambda *a, **k: [])
    job.run()
    assert job.did("pipeline") == [MON]


# ---------------------------------------------------------------------------
# Which stocks, and in what order
# ---------------------------------------------------------------------------

def test_it_reviews_what_the_main_book_does_not_then_forecasts_then_trades(world, job):  # noqa: F811
    """BOTH is on the main book's daily reviews. WEEK is reviewed there on
    Fridays only, OFF no longer, OWN never was: those three are the guest's,
    each under its holding's sector, in the guest's stores. OWN has this
    month's forecast already; the other two get theirs."""
    _guest(world, "OWN", "BOTH", "WEEK", "OFF", sector="it")
    _write_managed(_entry("MMM"), _entry("BOTH"), _entry("WEEK", "watchlist"),
                   _entry("OFF", enabled=False))
    _has_forecast("OWN", sector="it")
    _main_ran()
    out = job.run()
    guest = {"guest": True}
    assert job.calls[0] == ("feed",) and job.calls[-1] == ("pipeline", MON, {"guests": True})
    assert sorted(job.calls[1:4]) == [("review", s, MON, "it", guest) for s in
                                      ("OFF", "OWN", "WEEK")]
    assert sorted(job.calls[4:-1]) == [("forecast", s, "it", guest) for s in ("OFF", "WEEK")]
    assert (out["status"], out["note"]) == ("ok", None)
    assert out["expected"] == out["produced"] == {"reviews": 3, "forecasts": 2}


def test_a_guest_with_no_stock_yet_still_trades(world, job):  # noqa: F811
    """Its first evening: cash only. The pipeline is what buys."""
    _guest(world)
    _main_ran()
    out = job.run()
    assert out["status"] == "ok" and job.order() == ["feed", "pipeline"]
    assert out["expected"] == {"reviews": 0, "forecasts": 0}


def test_a_session_already_reviewed_is_not_reviewed_again(world, job):  # noqa: F811
    """Tue 1 Sep 2026 reviews Mon 31 Aug. HERE's review of it is in August's
    file; LATE's is in July's, whose 30-session forecast covered the day; OWN
    was reviewed for another session only."""
    _guest(world, "HERE", "LATE", "OWN")
    tuesday, monday = date(2026, 9, 1), date(2026, 8, 31)
    job.clock(_at(tuesday, 20))
    _main_ran(tuesday, monday)
    _was_reviewed("HERE", monday, "2026-08")
    _was_reviewed("LATE", monday, "2026-07")
    _was_reviewed("OWN", date(2026, 8, 28), "2026-08")
    out = job.run()
    assert job.did("review") == ["OWN"] and out["expected"]["reviews"] == 1
    assert sorted(out["detail"]["already_reviewed"]) == ["HERE", "LATE"]


def test_on_a_market_holiday_no_events_are_read_and_the_rest_runs(world, job):  # noqa: F811
    """As the main book's evening: its feed does not run on a holiday, its
    16:30 job does, for the last session."""
    _guest(world, "OWN")
    _has_forecast("OWN", HOLIDAY)
    job.clock(_at(HOLIDAY, 20))
    _main_ran(HOLIDAY, BEFORE_IT)
    assert job.run()["status"] == "ok"
    assert [c[0] for c in job.calls] == ["review", "pipeline"] and job.calls[0][2] == BEFORE_IT


# ---------------------------------------------------------------------------
# A new stock's first days
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("answer, has, forecasts", [
    ("no_envelope", False, 1), ("no_forecast_row", True, 0)])
def test_a_new_stocks_review_is_not_due_until_its_forecast_starts(world, job, answer, has,  # noqa: F811
                                                                 forecasts):
    """The evening after it was bought NEW has no forecast: one is made. The
    evening after that its forecast starts a session later than the one under
    review. Neither is a failure, and nobody is alerted."""
    _guest(world, "NEW")
    if has:
        _has_forecast("NEW")
    job.review["NEW"] = answer
    _main_ran()
    out = job.run()
    assert out["status"] == "ok" and job.alerts == []
    assert out["expected"] == out["produced"] == {"reviews": 0, "forecasts": forecasts}
    assert out["detail"]["not_due"] == ["NEW"] and len(job.did("forecast")) == forecasts


def test_a_forecast_that_could_not_be_made_is_named(world, job):  # noqa: F811
    """AAA's analysis gave no answer (withheld) and BBB's raised; CCC's is
    made, and the trades run."""
    _guest(world, "AAA", "BBB", "CCC")
    job.forecast = {"AAA": AnalysisUnavailable("AAA", "pharma", "no model answer"),
                    "BBB": OSError("disk full")}
    _main_ran()
    out = job.run()
    assert out["status"] == "partial" and sorted(job.did("forecast")) == ["AAA", "BBB", "CCC"]
    assert out["expected"]["forecasts"] == 3 and out["produced"]["forecasts"] == 1
    assert "AAA" in out["note"] and "BBB" in out["note"] and "CCC" not in out["note"]
    assert job.order()[-1] == "pipeline"


# ---------------------------------------------------------------------------
# The time budget
# ---------------------------------------------------------------------------

def test_past_its_budget_nothing_new_starts_and_the_trades_still_run(world, job, monkeypatch):  # noqa: F811
    """120 minutes. Each review takes 70: the first starts at 0 and the second
    at 70; at 140 the third does not, and no forecast does."""
    monkeypatch.setattr(settings, "GUEST_REVIEW_BUDGET_MINUTES", 120)
    _guest(world, "AAA", "BBB", "CCC")
    job.takes = {"AAA": 70, "BBB": 70, "CCC": 70}
    _main_ran()
    out = job.run()
    assert len(job.did("review")) == 2 and job.did("forecast") == []
    assert job.did("pipeline") == [MON]
    assert out["status"] == "partial" and "not started" in out["note"]
    assert (out["expected"], out["produced"]) == ({"reviews": 3, "forecasts": 3},
                                                  {"reviews": 2, "forecasts": 0})


def test_the_budget_in_the_configuration_ends_before_the_2300_jobs():
    assert 0 < settings.GUEST_REVIEW_BUDGET_MINUTES < 180


# ---------------------------------------------------------------------------
# What went wrong, said once, under the job's own name
# ---------------------------------------------------------------------------

def _held_with_forecasts(world, n: int) -> list[str]:  # noqa: F811
    symbols = [f"S{i:02d}" for i in range(n)]
    _guest(world, *symbols)
    for s in symbols:
        _has_forecast(s)
    _main_ran()
    return symbols


def test_one_review_that_raises_leaves_the_others(world, job, caplog):  # noqa: F811
    """Two of three written: partial, named, logged as an error; too small a
    shortfall to alert the owner about."""
    _held_with_forecasts(world, 3)
    job.review["S01"] = ValueError("bad row")
    with caplog.at_level(logging.ERROR):
        out = job.run()
    assert sorted(job.did("review")) == ["S00", "S01", "S02"] and job.order()[-1] == "pipeline"
    assert out["status"] == "partial" and "S01" in out["note"] and "ValueError" in out["note"]
    assert (out["expected"]["reviews"], out["produced"]["reviews"]) == (3, 2)
    assert any("S01" in r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR)
    assert job.alerts == []


@pytest.mark.parametrize("held, missed, alerts", [
    (4, 3, [f"job_partial_output_{JOB}"]),      # 3 of 4
    (20, 2, []),                                # under 3
    (30, 3, []),                                # 3, but not over a tenth of 30
    (2, 2, [f"job_zero_output_{JOB}"]),         # none written
])
def test_a_large_shortfall_is_alerted_under_the_jobs_own_name(world, job, held, missed, alerts):  # noqa: F811
    symbols = _held_with_forecasts(world, held)
    job.review = {s: "data_gated" for s in symbols[:missed]}
    out = job.run()
    assert job.alerts == alerts and job.did("pipeline") == [MON]
    assert out["status"] == ("failed" if missed == held else "partial")


@pytest.mark.parametrize("result, status, said", [
    (RuntimeError("no close file"), "failed", "no close file"),
    ("nonsense", "failed", "malformed"),
    ({"status": "completed", "holdings": 1, "steps_failed": {"autopilot": 1}}, "partial",
     "autopilot failed"),
    ({"status": "disabled"}, "ok", None),
])
def test_the_pipelines_own_result_is_the_jobs(world, job, result, status, said):  # noqa: F811
    _held_with_forecasts(world, 1)
    job.pipeline = result
    out = job.run()
    assert out["status"] == status
    assert (said in out["note"]) if said else out["note"] is None


@pytest.mark.parametrize("result", [{"status": "partial"}, {"status": "failed", "error": "x"},
                                    RuntimeError("boom")])
def test_events_that_could_not_be_read_do_not_stop_the_evening(world, job, result):  # noqa: F811
    _held_with_forecasts(world, 1)
    job.feed = result
    out = job.run()
    assert job.order() == ["feed", "review", "pipeline"]
    assert out["status"] == "partial" and "events" in out["note"]


@pytest.mark.parametrize("result", [{"status": "disabled"}, {"status": "no_guest_stocks"}])
def test_no_events_to_read_is_no_shortfall(world, job, result):  # noqa: F811
    _held_with_forecasts(world, 1)
    job.feed = result
    assert job.run()["status"] == "ok"


# ---------------------------------------------------------------------------
# The real review and the real forecast
# ---------------------------------------------------------------------------

def test_an_evening_writes_the_guests_stores_and_its_own_record_only(
        world, db, monkeypatch, review, forecast, caplog):  # noqa: F811
    """The guest holds PAPERCO, with a forecast for the day, and NEWCO, with
    none. The evening reviews the first and forecasts the second, both on disk
    before the trades. Outside data/guest/ the only changes are the job's own
    entry in the last-run view and the shared logs (telemetry.db, and the data
    gate's log of skips, which names the run and which nothing reads back).
    Run again, it reviews and forecasts nothing.
    (These fixtures review the day the test runs on, so the session is fixed.)"""
    import core.events.feed as feed
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(nse_calendar, "now_ist", lambda: _at(lane.DAY, 20))
    monkeypatch.setattr(nse_calendar, "trading_days_ago", lambda day, n: lane.DAY)
    monkeypatch.setattr(jo, "_now", lambda: _at(lane.DAY, 20).astimezone(timezone.utc).isoformat())
    monkeypatch.setattr(feed, "run_guest_event_feed", lambda: {"status": "ok"})
    at_the_trades = []

    def trades(day, guests=False):
        at_the_trades.append((day, guests, {p for p in lane._files(lane.GUEST)}))
        return {"status": "completed"}
    monkeypatch.setattr(pipeline, "run_post_review_pipeline", trades)
    _guest(world, lane.TICKER, "NEWCO")
    lane._envelope(lane.MAIN)
    lane._envelope(lane.GUEST)
    _main_ran(lane.DAY, lane.DAY)

    def outside() -> dict[str, bytes]:
        files = {**lane._outside_the_lane(lane._files()),
                 **{f"world/{k}": v for k, v in lane._files(world).items()}}
        view = json.loads(files.pop("world/scheduler_job_outcomes.json"))
        view.pop(JOB, None)
        logs = ("telemetry.db", "decision_gate.jsonl", ".lock")
        return {k: v for k, v in files.items() if not any(x in k for x in logs)} | {"view": view}
    before = outside()
    run = AutomobileScheduler()._scheduler.get_job(JOB).func
    caplog.set_level(logging.INFO, logger=review.__name__)
    run()
    # FIX-072: NEWCO's missing forecast is expected, and alerts nobody.
    said = [r for r in caplog.records if "No prediction envelope" in r.getMessage()]
    assert [(r.levelno, r.args[0]) for r in said] == [(logging.INFO, "NEWCO")]
    out = jo.load_job_outcomes()[JOB]
    cycle = f"{lane.DAY:%Y-%m}"
    assert out["status"] == "ok", out["note"]
    assert out["produced"] == {"reviews": 1, "forecasts": 1}
    assert out["detail"]["not_due"] == ["NEWCO"]
    ((day, guests, written),) = at_the_trades
    assert (day, guests) == (lane.DAY, True)
    assert {f"pharma/{lane.TICKER}/{lane.TICKER}_{cycle}_daily_feedback_log.json",
            f"pharma/NEWCO/NEWCO_{cycle}_prediction_envelope.json"} <= written
    assert outside() == before

    run()
    again = jo.load_job_outcomes()[JOB]
    assert again["status"] == "ok" and again["expected"] == {"reviews": 0, "forecasts": 0}
    assert again["detail"]["already_reviewed"] == [lane.TICKER]
