"""EXPIRY-1 — one calendar of what lapses, warned 7 days ahead by the watchdog.

A sign-in, a key or a pack of credits that runs out stops something without an
error until it has. config/expiries.yaml lists them; the 06:30 watchdog reads
it, and reads the OpenRouter key's own end date live.
"""
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from core.ops import expiry
from core.ops.watchdog import checks as C
from core.ops.watchdog.engine import evaluate
from core.ops.watchdog.registry import load_registry

ROOT = Path(__file__).resolve().parents[3]
IST = ZoneInfo("Asia/Kolkata")
TODAY = date(2027, 3, 10)

ONE = """\
warn_days: 7
items:
  - id: thing
    title: The thing's key
    expires: {when}
    action: Make a new one.
"""


@pytest.fixture
def calendar(tmp_path, monkeypatch):
    """Write a calendar the check will read; today is TODAY, the key never ends."""
    path = tmp_path / "expiries.yaml"
    monkeypatch.setattr(expiry, "CALENDAR", path)
    monkeypatch.setattr(C, "_today", lambda: TODAY)
    key(monkeypatch)

    def write(when="2027-06-01", text=None):
        path.write_text(text if text is not None else ONE.format(when=when), encoding="utf-8")
        return path

    return write


def key(monkeypatch, status="ok", expires=None, error_type=None):
    monkeypatch.setattr(C, "_openrouter_key_expiry", lambda: {
        "status": status, "expires": expires, "error_type": error_type})


# --- the check ------------------------------------------------------------

@pytest.mark.parametrize("when, state", [
    ("2027-03-18", "satisfied"),     # 8 days ahead
    ("2027-03-17", "pending"),       # 7
    ("2027-03-11", "pending"),       # 1
    ("2027-03-10", "pending"),       # today
    ("2027-03-01", "pending"),       # ended, and still on the list
])
def test_it_warns_from_seven_days_ahead_and_keeps_warning(calendar, when, state):
    calendar(when)
    assert C.run_check("expiries_ahead").state == state


@pytest.mark.parametrize("when, words", [
    ("2027-03-17", "The thing's key ends in 7 days, on 17 Mar 2027."),
    ("2027-03-11", "The thing's key ends in 1 day, on 11 Mar 2027."),
    ("2027-03-10", "The thing's key ends today, 10 Mar 2027."),
    ("2027-03-08", "The thing's key ended on 8 Mar 2027, 2 days ago."),
])
def test_the_warning_names_the_thing_the_date_and_what_to_do(calendar, when, words):
    calendar(when)
    detail = C.run_check("expiries_ahead").detail
    assert words in detail
    assert "Make a new one." in detail
    assert "config/expiries.yaml" in detail     # where the new date goes


def test_only_what_is_due_is_named_soonest_first(calendar):
    calendar(text="""\
warn_days: 7
items:
  - {id: later, title: Later, expires: 2027-03-16, action: B.}
  - {id: far, title: Far off, expires: 2027-09-01, action: C.}
  - {id: sooner, title: Sooner, expires: 2027-03-12, action: A.}
""")
    result = C.run_check("expiries_ahead")
    assert result.evidence["due"] == ["sooner", "later"]
    assert result.detail.index("Sooner") < result.detail.index("Later")
    assert "Far off" not in result.detail


def test_with_nothing_due_it_says_what_comes_next(calendar):
    calendar("2027-06-01")
    result = C.run_check("expiries_ahead")
    assert result.state == "satisfied"
    assert "The thing's key" in result.detail and "1 Jun 2027" in result.detail


def test_the_openrouter_keys_own_date_is_warned_without_an_entry(calendar, monkeypatch):
    calendar("2027-06-01")
    key(monkeypatch, expires=date(2027, 3, 14))
    result = C.run_check("expiries_ahead")
    assert result.state == "pending"
    assert "OpenRouter key ends in 4 days" in result.detail
    assert "OPENROUTER_API_KEY" in result.detail
    key(monkeypatch, expires=date(2027, 6, 1))
    assert C.run_check("expiries_ahead").state == "satisfied"


def test_the_calendar_is_only_pointed_to_for_what_is_listed_in_it(calendar, monkeypatch):
    """A key read live has no line there: telling the owner to set its date
    would send them to add one."""
    calendar("2027-06-01")
    key(monkeypatch, expires=date(2027, 3, 14))
    assert "config/expiries.yaml" not in C.run_check("expiries_ahead").detail
    # With a listed item due as well, the sentence is there.
    calendar("2027-03-12")
    assert "config/expiries.yaml" in C.run_check("expiries_ahead").detail


def test_a_key_date_that_cannot_be_read_is_never_a_pass(calendar, monkeypatch):
    calendar("2027-06-01")
    key(monkeypatch, status="dark", error_type="http_503")
    result = C.run_check("expiries_ahead")
    assert result.state == "unknown"
    assert "http_503" in result.detail
    # What the calendar does know is still said.
    calendar("2027-03-12")
    result = C.run_check("expiries_ahead")
    assert result.state == "pending" and "The thing's key ends in 2 days" in result.detail
    assert "OpenRouter key's end date could not be read" in result.detail


@pytest.mark.parametrize("error", ["http_401", "http_403"])
def test_a_refused_key_is_called_refused_not_unreadable(calendar, monkeypatch, error):
    """A key that has ended or been revoked is refused: say that, and what to do."""
    calendar("2027-06-01")
    key(monkeypatch, status="dark", error_type=error)
    result = C.run_check("expiries_ahead")
    assert result.state == "pending"
    assert "OpenRouter refused the key" in result.detail
    assert "OPENROUTER_API_KEY" in result.detail
    assert result.evidence["due"] == []


def test_without_an_openrouter_key_the_calendar_alone_is_judged(calendar, monkeypatch):
    calendar("2027-06-01")
    key(monkeypatch, status="no_key", error_type="no_key")
    assert C.run_check("expiries_ahead").state == "satisfied"


@pytest.mark.parametrize("text", [
    "warn_days: 7\nitems: []\n",                      # watches nothing
    "items:\n  - {id: a, title: A, expires: 2027-01-01, action: x}\n",   # no warn_days
    "warn_days: 7\nitems:\n  - {id: a, title: A, action: x}\n",          # no date
    "warn_days: 7\nitems:\n  - {id: a, title: A, expires: soon, action: x}\n",
    "warn_days: 7\nitems:\n  - {id: a, title: A, expires: 2027-02-30, action: x}\n",
    "warn_days: 7\nitems:\n  - {id: a, title: A, expires: 2027-01-01, action: x, expire: y}\n",
    "warn_days: 7\nitems:\n  - {id: a, title: A, expires: 2027-01-01, action: x}\n"
    "  - {id: a, title: B, expires: 2027-01-01, action: x}\n",
    "warn_days: 7\nitems:\n  - {id: a, title: A, expires: 2027-01-01, action: x, signin: c}\n",
    "just a string\n",
    "warn_days: 7\nitems: 5\n",
    "warn_days: 7\nitems:\n  - {id: a, title: , expires: 2027-01-01, action: x}\n",
    "warn_days: 7\nitems:\n  - {id: a, title: A, expires: 2027-01-01, action: \"  \"}\n",
    "warn_days: [\n",
])
def test_a_broken_calendar_is_told_never_read_as_empty(calendar, text):
    path = calendar(text=text)
    with pytest.raises(expiry.CalendarError):
        expiry.load(path)
    assert C.run_check("expiries_ahead").state == "unknown"


def test_a_missing_calendar_is_told(calendar):
    assert C.run_check("expiries_ahead").state == "unknown"


# --- the OpenRouter key's date -----------------------------------------------

class _Answer:
    def __init__(self, status_code=200, body=None):
        self.status_code, self._body = status_code, body

    def json(self):
        return self._body


def _read(answer, api_key="test-key"):
    asked = []

    def get(url, headers=None, timeout=None):
        asked.append(url)
        return answer

    return expiry.read_openrouter_key_expiry(
        get=get, api_key=api_key, base_url="https://openrouter.test/api/v1"), asked


def test_a_key_that_never_ends_reads_ok_with_no_date():
    got, asked = _read(_Answer(body={"data": {"expires_at": None, "limit": None}}))
    assert got == {"status": "ok", "expires": None, "error_type": None}
    assert asked == ["https://openrouter.test/api/v1/key"]


@pytest.mark.parametrize("stamp, day", [
    ("2027-03-14T10:00:00Z", date(2027, 3, 14)),
    ("2027-03-14T20:00:00+00:00", date(2027, 3, 15)),     # past midnight in India
    ("2027-03-14T20:00:00", date(2027, 3, 15)),           # no offset: UTC
])
def test_a_keys_end_date_is_the_day_in_india(stamp, day):
    got, _ = _read(_Answer(body={"data": {"expires_at": stamp}}))
    assert got["expires"] == day


@pytest.mark.parametrize("answer, error", [
    (_Answer(401, {}), "http_401"),
    (_Answer(body={"data": {}}), "malformed"),              # the field is gone
    (_Answer(body={"data": {"expires_at": "never"}}), "malformed"),
    (_Answer(body={"data": {"expires_at": 5}}), "malformed"),
    (_Answer(body=[]), "malformed"),
])
def test_an_answer_that_cannot_be_read_is_dark_not_endless(answer, error):
    got, _ = _read(answer)
    assert got == {"status": "dark", "expires": None, "error_type": error}


def test_a_network_failure_is_dark():
    def get(url, headers=None, timeout=None):
        raise ConnectionError("down")

    got = expiry.read_openrouter_key_expiry(get=get, api_key="test-key", base_url="https://x")
    assert got == {"status": "dark", "expires": None, "error_type": "ConnectionError"}


def test_an_errors_text_never_leaves_the_read():
    """requests can quote the request in an exception; the key rides on it."""
    def get(url, headers=None, timeout=None):
        raise RuntimeError(f"failed with {headers}")

    got = expiry.read_openrouter_key_expiry(get=get, api_key="sk-secret-1", base_url="https://x")
    assert "sk-secret-1" not in str(got)


def test_with_no_key_nothing_is_asked():
    got, asked = _read(_Answer(body={}), api_key="")
    assert got["status"] == "no_key" and asked == []


# --- what is shipped ----------------------------------------------------------

def test_the_shipped_calendar_holds_what_the_owner_named():
    warn_days, items = expiry.load(ROOT / "config" / "expiries.yaml")
    assert warn_days == 7
    by_id = {i.id: i for i in items}
    assert {"serper_credits", "claude_signin_a", "claude_signin_b"} <= set(by_id)
    assert by_id["claude_signin_a"].signin == "a" and by_id["claude_signin_b"].signin == "b"
    # The owner's date (10 Dec 2026: credits bought that day, valid 6 months), not an estimate.
    assert by_id["serper_credits"].basis.startswith("the owner's date")
    assert str(by_id["serper_credits"].expires) == "2027-06-10"


def test_the_watchdog_runs_it_every_day_and_tells_the_owner():
    entries = {m.id: m for m in load_registry(ROOT / "config" / "milestones.yaml")}
    entry = entries["nothing_lapses_soon"]
    assert (entry.kind, entry.check, entry.schedule) == ("invariant", "expiries_ahead", "daily")
    assert entry.window is None and entry.deadline is None
    due = C.CheckResult("pending", "The thing's key ends in 7 days, on 17 Mar 2027.")
    notes, _ = evaluate([entry], {entry.id: due}, datetime(2027, 3, 10, 6, 30, tzinfo=IST), {})
    assert len(notes) == 1 and notes[0].level == "warning"
