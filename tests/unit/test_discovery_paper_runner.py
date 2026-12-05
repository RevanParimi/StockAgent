"""Compass Phase B — paper envelopes + weekly paper reviews for shelf ideas."""
from datetime import date, datetime, timezone

import pytest

import core.discovery.paper_lane as pl
from backend.shared.schemas.discovery import Shelf, ShelfIdea
from core.intelligence.rl.nse_calendar import IST


def _idea(symbol="AAA", status="active"):
    return ShelfIdea(symbol=symbol, sector="pharma", added="2026-07-04",
                     conviction=0.7, status=status)


def test_ensure_paper_envelope_generates_once(monkeypatch, tmp_path):
    monkeypatch.setattr(pl.settings, "PAPER_PREDICTION_DATA_DIR", str(tmp_path))
    envelopes = {}

    class _FakeStore:
        def __init__(self, ticker, sector=None, base_dir=None):
            self._key = f"{ticker}|{sector}|{base_dir}"
        def current_cycle_id(self):
            return "AAA_2026-07"
        def load_envelope(self, cycle_id):
            return envelopes.get(cycle_id)
    monkeypatch.setattr(pl, "PredictionStore", _FakeStore)

    calls = []
    def fake_generate(ticker, sector="automobile", paper=False):
        assert paper is True
        calls.append(ticker)
        envelopes["AAA_2026-07"] = object()
        class _E: cycle_id = "AAA_2026-07"
        return _E()
    monkeypatch.setattr(pl, "generate_forecast", fake_generate)

    assert pl.ensure_paper_envelope(_idea()) == "AAA_2026-07"
    assert pl.ensure_paper_envelope(_idea()) == "AAA_2026-07"
    assert calls == ["AAA"]                       # generated exactly once


def test_run_paper_reviews_weekly(monkeypatch):
    ideas = [_idea("AAA"), _idea("BBB"), _idea("OLD", status="dropped")]
    shelf = Shelf(ideas=ideas)
    saved = []

    class _FakeShelfStore:
        def load(self):
            return shelf
        def save(self, s):
            saved.append(s)
    monkeypatch.setattr(pl, "ShelfStore", _FakeShelfStore)
    monkeypatch.setattr(pl, "ensure_paper_envelope", lambda idea: "X_2026-07")
    monkeypatch.setattr(pl, "is_trading_day", lambda d: d.weekday() < 5)

    reviews = []
    def fake_review(ticker, review_date, sector="automobile", paper=False):
        assert paper is True
        if ticker == "BBB":
            raise RuntimeError("boom")
        reviews.append((ticker, review_date.isoformat(), sector))
        return {"status": "completed"}
    monkeypatch.setattr(pl, "run_daily_review", fake_review)

    result = pl.run_paper_reviews(on=date(2026, 7, 4))    # Saturday
    assert result["reviewed"] == ["AAA"]
    assert result["failed"] == ["BBB"]
    assert result["skipped"] == []                        # dropped idea not counted
    assert reviews == [("AAA", "2026-07-03", "pharma")]   # last trading day = Friday
    assert shelf.ideas[0].last_paper_review == "2026-07-03"
    assert shelf.ideas[0].paper_cycle_id == "X_2026-07"
    assert saved                                          # shelf persisted


def test_ensure_paper_envelope_regenerates_poisoned_nan_base(monkeypatch, tmp_path):
    # RISHABH 2026-07-18: a NaN yfinance close was saved as base_close=nan;
    # "generate only when missing" would have kept the poisoned envelope forever.
    monkeypatch.setattr(pl.settings, "PAPER_PREDICTION_DATA_DIR", str(tmp_path))

    class _PoisonedEnv:
        base_close = float("nan")

    envelopes = {"AAA_2026-07": _PoisonedEnv()}

    class _FakeStore:
        def __init__(self, ticker, sector=None, base_dir=None):
            pass
        def current_cycle_id(self):
            return "AAA_2026-07"
        def load_envelope(self, cycle_id):
            return envelopes.get(cycle_id)
    monkeypatch.setattr(pl, "PredictionStore", _FakeStore)

    calls = []
    def fake_generate(ticker, sector="automobile", paper=False):
        calls.append(ticker)
        class _E:
            cycle_id = "AAA_2026-07"
            base_close = 100.0
        envelopes["AAA_2026-07"] = _E()
        return _E()
    monkeypatch.setattr(pl, "generate_forecast", fake_generate)

    assert pl.ensure_paper_envelope(_idea()) == "AAA_2026-07"
    assert calls == ["AAA"]                      # regenerated despite existing
    assert pl.ensure_paper_envelope(_idea()) == "AAA_2026-07"
    assert calls == ["AAA"]                      # healthy envelope → no regen


# ── FIX-048: the paper stage reviews the last closed session ─────────────────

# Mon 26 Jan 2026 is a holiday here; every other weekday trades.
_HOLIDAY = date(2026, 1, 26)


def _calendar(monkeypatch):
    monkeypatch.setattr(pl, "is_trading_day",
                        lambda d: d.weekday() < 5 and d != _HOLIDAY)


def _ist(day, hour, minute=0):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)


def _run(monkeypatch, on, *, now=None, clock=None, last=None):
    """run_paper_reviews over one idea; returns (result, reviewed dates, idea).
    `clock` stands in for the IST clock when no `now` is passed."""
    _calendar(monkeypatch)
    idea = _idea("AAA")
    idea.last_paper_review = last or ""
    shelf = Shelf(ideas=[idea])

    class _FakeShelfStore:
        def load(self):
            return shelf

        def save(self, s):
            pass

    monkeypatch.setattr(pl, "ShelfStore", _FakeShelfStore)
    monkeypatch.setattr(pl, "ensure_paper_envelope", lambda idea: "X")
    if clock is not None:
        monkeypatch.setattr(pl, "now_ist", lambda: clock, raising=False)
    asked = []

    def fake_review(ticker, review_date, sector="automobile", paper=False):
        asked.append(review_date)
        return {"status": "completed"}

    monkeypatch.setattr(pl, "run_daily_review", fake_review)
    kwargs = {} if now is None else {"now": now}
    return pl.run_paper_reviews(on, **kwargs), asked, idea


# 2 Dec 2026 is the Wednesday of PR-037's catch-up, which began at 09:47 IST.
@pytest.mark.parametrize("on, clock, session", [
    (date(2026, 12, 2), (10, 30), date(2026, 12, 1)),   # market open
    (date(2026, 12, 2), (15, 45), date(2026, 12, 1)),   # closed, not settled
    (date(2026, 12, 2), (18, 59), date(2026, 12, 1)),
    (date(2026, 12, 2), (19, 0), date(2026, 12, 2)),    # settled
    (date(2026, 12, 2), (20, 0), date(2026, 12, 2)),
    (date(2026, 12, 7), (10, 30), date(2026, 12, 4)),   # Monday before close
    (date(2026, 1, 26), (20, 0), date(2026, 1, 23)),    # holiday Monday
    (date(2026, 1, 27), (10, 30), date(2026, 1, 23)),   # morning after it
    (date(2026, 12, 5), (12, 30), date(2026, 12, 4)),   # the Saturday job
    (date(2026, 12, 6), (23, 0), date(2026, 12, 4)),    # Sunday
])
def test_the_run_reviews_the_last_closed_session(monkeypatch, on, clock, session):
    result, asked, idea = _run(monkeypatch, on, clock=_ist(on, *clock))
    assert asked == [session]
    assert result["review_date"] == session.isoformat()
    assert idea.last_paper_review == session.isoformat()


@pytest.mark.parametrize("utc_hour, utc_minute, session", [
    (13, 29, date(2026, 12, 1)),    # 18:59 IST
    (13, 30, date(2026, 12, 2)),    # 19:00 IST
])
def test_a_passed_time_is_read_as_an_instant(monkeypatch, utc_hour, utc_minute, session):
    now = datetime(2026, 12, 2, utc_hour, utc_minute, tzinfo=timezone.utc)
    result, asked, _ = _run(monkeypatch, date(2026, 12, 2), now=now)
    assert asked == [session]


def test_a_past_run_day_keeps_its_own_session(monkeypatch):
    # The production clock is UTC: at 02:00 IST on Thursday the run's day is
    # still Wednesday, and Wednesday has closed.
    _, asked, _ = _run(monkeypatch, date(2026, 12, 2),
                       now=_ist(date(2026, 12, 3), 2, 0))
    assert asked == [date(2026, 12, 2)]


def test_a_morning_run_does_not_review_a_reviewed_session_again(monkeypatch):
    # Monday morning's catch-up after Saturday's run: Friday is done already.
    result, asked, idea = _run(monkeypatch, date(2026, 12, 7),
                               clock=_ist(date(2026, 12, 7), 10, 30),
                               last="2026-12-04")
    assert asked == []
    assert result["skipped"] == ["AAA"]
    assert idea.last_paper_review == "2026-12-04"
