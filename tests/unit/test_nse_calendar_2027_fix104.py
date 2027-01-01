"""FIX-104: NSE's 2027 holidays, and a holiday job that says when it fell back.

The dates are the card's, read from NSE circular NSE/CMTR/78111 (22 Dec 2026).
"""
import json
import logging
from datetime import date, datetime, timedelta

import pytest

import core.intelligence.rl.calendar_updater as updater
import core.intelligence.rl.nse_calendar as cal

WEEKDAY_HOLIDAYS_2027 = [
    date(2027, 1, 26), date(2027, 3, 10), date(2027, 3, 22), date(2027, 3, 26), date(2027, 4, 14),
    date(2027, 4, 15), date(2027, 4, 19), date(2027, 5, 17), date(2027, 6, 16), date(2027, 10, 29),
]
# Production's file for 2027, last written 5 May 2026.
SIX_FIXED_2027 = ["2027-01-26", "2027-04-14", "2027-05-01", "2027-08-15", "2027-10-02", "2027-12-25"]
WARNING = "only the fixed national dates"


@pytest.fixture
def holiday_file(tmp_path, monkeypatch):
    path = tmp_path / "nse_holidays.json"
    monkeypatch.setattr(cal, "_HOLIDAY_FILE", path)
    monkeypatch.setattr(updater, "_HOLIDAY_FILE", path)
    yield path
    monkeypatch.undo()
    cal.reload_holidays()


@pytest.fixture
def on_31_dec(monkeypatch):
    """Sets the day the job and the calendar see: 31 Dec 23:00 IST of a year."""
    def set_year(year):
        class Day(date):
            @classmethod
            def today(cls):
                return date(year, 12, 31)
        monkeypatch.setattr(updater, "date", Day)
        monkeypatch.setattr(cal, "now_ist", lambda: datetime(year, 12, 31, 23, 0, tzinfo=cal.IST))
    return set_year


@pytest.fixture
def nse_answers(monkeypatch):
    def answer(dates):
        monkeypatch.setattr(updater, "_fetch_from_nse_api", lambda _year: dates)
    monkeypatch.setattr(updater, "_fetch_from_yfinance", lambda _year: None)
    answer(None)
    return answer


def _write(path, years):
    path.write_text(json.dumps(years), encoding="utf-8")


def _run_job(monkeypatch):
    from services.scheduler.python import scheduler as sch
    return sch.AutomobileScheduler._calendar_update_job(object())


def _warned(caplog):
    return [r for r in caplog.records if r.levelno == logging.WARNING and WARNING in r.getMessage()]


# --- which days trade -------------------------------------------------------

@pytest.mark.parametrize("file_2027", [None, SIX_FIXED_2027], ids=["no file", "the six fixed dates"])
@pytest.mark.parametrize("day", WEEKDAY_HOLIDAYS_2027, ids=str)
def test_each_2027_weekday_holiday_is_not_a_trading_day(holiday_file, file_2027, day):
    if file_2027 is not None:
        _write(holiday_file, {"2027": file_2027})
    cal.reload_holidays()
    assert not cal.is_trading_day(day)


def test_every_other_weekday_of_2027_trades(holiday_file):
    cal.reload_holidays()
    days = [date(2027, 1, 1) + timedelta(days=n) for n in range(365)]
    closed = [d for d in days if d.weekday() < 5 and not cal.is_trading_day(d)]
    assert closed == WEEKDAY_HOLIDAYS_2027


def test_the_muhurat_evening_is_no_session(holiday_file):
    cal.reload_holidays()
    seen = cal.market_session(datetime(2027, 10, 29, 18, 30, tzinfo=cal.IST))
    assert (seen["state"], seen["last_close_day"]) == ("HOLIDAY", date(2027, 10, 28))


def test_a_holiday_only_the_file_knows_still_counts(holiday_file):
    _write(holiday_file, {"2027": SIX_FIXED_2027 + ["2027-02-10"]})
    cal.reload_holidays()
    assert not cal.is_trading_day(date(2027, 2, 10))


# --- the 31 December job ----------------------------------------------------

def test_the_fallback_is_not_ok_and_drops_no_2027_holiday(holiday_file, on_31_dec, nse_answers,
                                                          monkeypatch):
    on_31_dec(2026)
    _write(holiday_file, {"2026": ["2026-01-26"], "2027": SIX_FIXED_2027 + ["2027-02-10"]})
    result = _run_job(monkeypatch)
    assert result["status"] == "partial"
    assert "2027" in result["note"] and "built-in list" in result["note"]
    for day in WEEKDAY_HOLIDAYS_2027 + [date(2027, 2, 10)]:
        assert not cal.is_trading_day(day), day


def test_a_year_nobody_listed_is_partial_and_warns(holiday_file, on_31_dec, nse_answers,
                                                   monkeypatch, caplog):
    on_31_dec(2027)
    _write(holiday_file, {"2027": SIX_FIXED_2027})
    result = _run_job(monkeypatch)
    assert result["status"] == "partial"
    assert "2028" in result["note"] and "Moveable holidays are missing" in result["note"]
    assert _warned(caplog)


def test_nse_answering_with_the_fixed_dates_alone_is_not_ok(holiday_file, on_31_dec, nse_answers,
                                                            monkeypatch):
    on_31_dec(2027)
    nse_answers([date(2028, 1, 26), date(2028, 8, 15)])
    assert _run_job(monkeypatch)["status"] == "partial"


def test_a_full_list_from_nse_is_ok_and_replaces_the_year(holiday_file, on_31_dec, nse_answers,
                                                          monkeypatch, caplog):
    on_31_dec(2027)
    _write(holiday_file, {"2027": SIX_FIXED_2027, "2028": ["2028-02-01"]})
    nse_answers([date(2028, 1, 26), date(2028, 3, 1), date(2028, 12, 25)])
    result = _run_job(monkeypatch)
    assert (result["status"], result["note"]) == ("ok", None)
    assert json.loads(holiday_file.read_text())["2028"] == ["2028-01-26", "2028-03-01", "2028-12-25"]
    assert not cal.is_trading_day(date(2028, 3, 1))
    assert not _warned(caplog)


@pytest.mark.parametrize("entry", ["not-a-list", None, 7, [5, "2028-02-01"]])
def test_the_fallback_survives_a_malformed_entry(holiday_file, on_31_dec, nse_answers, monkeypatch,
                                                 entry):
    on_31_dec(2027)
    _write(holiday_file, {"2027": SIX_FIXED_2027, "2028": entry})
    assert _run_job(monkeypatch)["status"] == "partial"
    assert "2028-01-26" in json.loads(holiday_file.read_text())["2028"]


# --- the warning at a start -------------------------------------------------

@pytest.mark.parametrize("year_now, warns", [(2027, True), (2028, True), (2026, False)],
                         ids=["the year before", "the year itself", "two years before"])
def test_a_start_warns_while_the_year_holds_only_fixed_dates(holiday_file, on_31_dec, caplog,
                                                             year_now, warns):
    on_31_dec(year_now)
    _write(holiday_file, {"2028": ["2028-01-26", "2028-04-14", "2028-08-15"]})
    cal.reload_holidays()
    assert [("2028" in r.getMessage()) for r in _warned(caplog)] == ([True] if warns else [])


def test_no_warning_for_2027_which_the_built_in_list_holds(holiday_file, on_31_dec, caplog):
    on_31_dec(2026)
    _write(holiday_file, {"2027": SIX_FIXED_2027})
    cal.reload_holidays()
    assert not _warned(caplog)
