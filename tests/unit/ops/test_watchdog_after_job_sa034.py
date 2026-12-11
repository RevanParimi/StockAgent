"""SA-034 step B: the watchdog right after a job, and new kinds of warning.

A fault a job leaves behind is told minutes after it, not at 06:30 the next
day; the morning run does not tell it again; and a run in between never makes
the morning run repeat itself.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from core.config import settings
from core.ops.watchdog import after_job
from core.ops.watchdog import checks as C
from core.ops.watchdog import runner as R
from core.ops.watchdog.engine import evaluate, evaluate_after_job
from core.ops.watchdog.registry import load_registry
from services.data.stores import log_store, source_health
from services.scheduler.python import job_runs as jr

IST = ZoneInfo("Asia/Kolkata")
REAL_ENABLED = after_job._enabled      # conftest switches it off for every test
REAL_BROADCAST = R._broadcast          # the `box` fixture replaces it


def ist(day, hour=6, minute=30):
    return datetime.fromisoformat(f"{day}T{hour:02d}:{minute:02d}:00").replace(tzinfo=IST)


def utc(day, hour, minute=0):
    return ist(day, hour, minute).astimezone(timezone.utc).isoformat()


@pytest.fixture()
def box(tmp_path, monkeypatch):
    """An empty data folder, telemetry.db and watchdog state, and the notices
    the watchdog sends."""
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH",
                        str(tmp_path / "telemetry.db"), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    monkeypatch.setattr(C, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(C, "_outbox_in_use", lambda: False)
    monkeypatch.setattr(R, "_STATE_PATH", tmp_path / "watchdog_state.json")
    sent: list = []
    monkeypatch.setattr(R, "_broadcast", lambda events, title: sent.extend(events))
    yield sent
    # A check run that outlived the test would go on with the real state file.
    assert after_job.wait_idle(10)
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


@pytest.fixture()
def hooked(box, monkeypatch):
    """The hook as production runs it: switched on, with the real wrapper."""
    monkeypatch.setattr(after_job, "_enabled", REAL_ENABLED)
    monkeypatch.setattr(jr, "BEFORE_RUN_HOOKS", [])
    return box


def about(sent, entry_id):
    return [e for e in sent if e.kind.startswith(f"watchdog_{entry_id}_")]


def registry_of(monkeypatch, tmp_path, *ids):
    """The shipped registry cut down to `ids`, for a morning run."""
    import yaml
    with open("config/milestones.yaml", encoding="utf-8") as fh:
        shipped = yaml.safe_load(fh)
    keep = [m for m in shipped["invariants"] if m["id"] in ids]
    assert len(keep) == len(ids)
    path = tmp_path / "cut.yaml"
    path.write_text(yaml.safe_dump({"invariants": keep}), encoding="utf-8")
    monkeypatch.setattr(R, "_REGISTRY_PATH", path)
    # A morning that falls on a Sunday would also send the real heartbeat.
    monkeypatch.setattr(R, "_maybe_heartbeat", lambda *a: None)


def refresh(ladders_read, asked=5):
    status = "ok" if ladders_read == asked else "partial"
    jr.run_recorded("ipo_refresh_pm", lambda: jr.outcome(
        status, expected={"ladders": asked}, produced={"ladders": ladders_read}))
    assert after_job.wait_idle(20)


# --- after a job --------------------------------------------------------------

def test_a_refresh_that_read_no_ladder_is_told_when_it_ends_and_not_next_morning(
        hooked, monkeypatch, tmp_path):
    refresh(ladders_read=0)

    (told,) = about(hooked, "ipo_ladders_read")
    assert "read 0 of 5 bid ladders" in told.status
    assert "ipo_refresh_pm" in told.headline
    assert told.next_step                       # the first thing to do

    registry_of(monkeypatch, tmp_path, "ipo_ladders_read")
    tomorrow = datetime.now(IST) + timedelta(days=1)
    R.run_watchdog(now=tomorrow.replace(hour=6, minute=30))
    assert len(about(hooked, "ipo_ladders_read")) == 1


def test_the_morning_run_after_a_recovery_closes_what_the_job_run_told(
        hooked, monkeypatch, tmp_path):
    refresh(ladders_read=0)
    refresh(ladders_read=5)
    assert len(about(hooked, "ipo_ladders_read")) == 1     # a recovery waits for the morning

    registry_of(monkeypatch, tmp_path, "ipo_ladders_read")
    R.run_watchdog(now=(datetime.now(IST) + timedelta(days=1)).replace(hour=6, minute=30))
    assert [e.kind for e in about(hooked, "ipo_ladders_read")][-1].endswith("_resolved")


def test_a_healthy_refresh_and_one_with_no_open_issue_say_nothing(hooked):
    refresh(ladders_read=5)
    refresh(ladders_read=0, asked=0)
    assert about(hooked, "ipo_ladders_read") == []


def test_the_same_fault_at_the_next_refresh_is_not_told_again(hooked):
    refresh(ladders_read=0)
    refresh(ladders_read=0)
    assert len(about(hooked, "ipo_ladders_read")) == 1


def test_a_source_that_starts_failing_later_the_same_day_is_still_told(hooked):
    for _ in range(6):
        source_health.record_source_result("nse.bid_ladder", False, "AttributeError")
    refresh(ladders_read=5)
    for _ in range(6):
        source_health.record_source_result("tavily", False, "http_401")
    refresh(ladders_read=5)

    first, second = about(hooked, "outside_sources_working")
    assert "nse.bid_ladder" in first.status and "tavily" in second.status
    # emit_alerts drops a second event with the same date, kind and symbol.
    assert first.key() != second.key()


def test_the_job_never_waits_for_its_checks(hooked, monkeypatch):
    release, seen = threading.Event(), []

    def slow(job_id):
        seen.append((job_id, threading.current_thread() is threading.main_thread()))
        release.wait(20)

    monkeypatch.setattr(R, "run_after_job", slow)
    try:
        jr.run_recorded("ipo_refresh_pm", lambda: jr.outcome("ok"))   # returns while slow() waits
        assert not after_job.wait_idle(0.2)
    finally:
        release.set()
    assert after_job.wait_idle(20)
    assert seen == [("ipo_refresh_pm", False)]


def test_a_check_run_that_blows_up_does_not_stop_the_next(hooked, monkeypatch):
    seen = []

    def explode(job_id):
        seen.append(job_id)
        raise RuntimeError("boom")

    monkeypatch.setattr(R, "run_after_job", explode)
    for job_id in ("ipo_refresh_am", "ipo_refresh_pm"):
        jr.run_recorded(job_id, lambda: jr.outcome("ok"))
    assert after_job.wait_idle(20)
    assert seen == ["ipo_refresh_am", "ipo_refresh_pm"]


def test_a_job_with_no_checks_of_its_own_starts_nothing(hooked, monkeypatch):
    seen = []
    monkeypatch.setattr(R, "run_after_job", seen.append)
    jr.run_recorded("atlas_retention", lambda: jr.outcome("ok"))
    jr.run_recorded("ops_watchdog", lambda: jr.outcome("ok"))
    assert after_job.wait_idle(5)
    assert seen == []


@pytest.mark.parametrize("key", ["watchdog.enabled", "watchdog.degradation.after_job_enabled"])
def test_either_switch_turns_the_run_after_a_job_off(hooked, monkeypatch, key):
    from backend.shared.config.settings import loader
    real = loader.cfg
    monkeypatch.setattr(loader, "cfg",
                        lambda k, *a, **kw: False if k == key else real(k, *a, **kw))
    assert after_job.checks_for("ipo_refresh_pm") == []


def test_the_hook_is_registered_and_names_only_shipped_invariants_and_real_jobs(monkeypatch):
    from backend.shared.config.settings.loader import cfg
    monkeypatch.setattr(after_job, "_enabled", REAL_ENABLED)
    assert after_job.job_finished in jr.AFTER_RUN_HOOKS
    mapping = cfg("watchdog.degradation.after_job")
    entries = {e.id: e for e in load_registry("config/milestones.yaml")}
    assert set(mapping) <= set(jr.JOB_IDS)
    assert "ops_watchdog" not in mapping
    for job_id, ids in mapping.items():
        for entry_id in ids:
            entry = entries[entry_id]
            assert entry.kind == "invariant", (job_id, entry_id)
            assert entry.deadline is None and entry.window is None, (job_id, entry_id)
    # The card's example: the evening refresh looks at its ladders, the NSE
    # sources and the captures; the design adds new kinds of warning.
    assert {"ipo_ladders_read", "outside_sources_working", "ipo_capture_current",
            "new_kinds_of_warning"} <= set(mapping["ipo_refresh_pm"])


@pytest.fixture()
def channels(box, monkeypatch):
    """The real delivery path down to the channels: `emit_owner_alerts` never
    raises, so only what it returns says whether anything took the notice."""
    from core.delivery import alerts
    state = {"up": True, "sent": []}

    def deliver(title, body, **kwargs):
        if not state["up"]:
            return {"delivered": False, "reason": "no channel delivered"}
        state["sent"].append(body)
        return {"delivered": True}

    monkeypatch.setattr(R, "_broadcast", REAL_BROADCAST)
    monkeypatch.setattr(alerts, "deliver", deliver)
    monkeypatch.setattr(alerts, "_owner_account_ids", lambda: ["the-owner"])
    monkeypatch.setattr(after_job, "_enabled", REAL_ENABLED)
    return state


def failed_refresh_on_record():
    assert log_store.log_job_run(job_id="ipo_refresh_pm", started_at=utc("2026-12-09", 17, 45),
                                 finished_at=utc("2026-12-09", 17, 46), status="failed")


def test_a_notice_no_channel_took_is_not_marked_as_told(channels):
    failed_refresh_on_record()
    channels["up"] = False
    assert R.run_after_job("ipo_refresh_pm", now=ist("2026-12-09", 17, 46))["notified"] == 0
    assert "ipo_ladders_read" not in R._load_state().get("entries", {})

    channels["up"] = True
    assert R.run_after_job("ipo_refresh_pm", now=ist("2026-12-09", 17, 47))["notified"] >= 1
    assert sum("bid ladders" in body for body in channels["sent"]) == 1
    assert "ipo_ladders_read" in R._load_state()["entries"]


def test_a_fault_is_sent_once_even_if_the_state_cannot_be_saved(channels, monkeypatch):
    failed_refresh_on_record()
    monkeypatch.setattr(R, "_save_state", lambda state: None)      # a full disk
    R.run_after_job("ipo_refresh_pm", now=ist("2026-12-09", 17, 46))
    R.run_after_job("ipo_refresh_pm", now=ist("2026-12-09", 18, 40))
    assert len(channels["sent"]) == 1

    for _ in range(6):                                              # something new joins
        source_health.record_source_result("tavily", False, "http_401")
    monkeypatch.setattr(C, "_now_ist", lambda: datetime.now(IST))
    R.run_after_job("ipo_refresh_pm", now=ist("2026-12-09", 18, 50))
    assert len(channels["sent"]) == 2
    assert "tavily" in channels["sent"][1]
    assert "bid ladders" not in channels["sent"][1]                 # told already


def test_a_fault_that_cleared_and_came_back_the_same_day_is_sent_again(
        channels, monkeypatch, tmp_path):
    """The morning run can come after a job (it has hours of misfire grace), so
    "told, resolved, back again" fits in one day. The sent-log must not drop
    the return as a repeat: the owner's last word would be "resolved"."""
    registry_of(monkeypatch, tmp_path, "ipo_ladders_read")
    failed_refresh_on_record()
    R.run_after_job("ipo_refresh_pm", now=ist("2026-12-09", 17, 46))
    assert log_store.log_job_run(job_id="ipo_refresh_pm", started_at=utc("2026-12-09", 17, 50),
                                 finished_at=utc("2026-12-09", 17, 51), status="ok")
    R.run_watchdog(now=ist("2026-12-09", 18, 0))                    # resolved
    assert len(channels["sent"]) == 2
    assert log_store.log_job_run(job_id="ipo_refresh_pm", started_at=utc("2026-12-09", 18, 30),
                                 finished_at=utc("2026-12-09", 18, 31), status="failed")
    R.run_after_job("ipo_refresh_pm", now=ist("2026-12-09", 18, 32))
    assert len(channels["sent"]) == 3


def test_a_backup_fault_is_not_told_at_night_and_again_in_the_morning(
        box, monkeypatch, tmp_path):
    """`backup_recoverable` repeats daily, so a run right after the 23:30
    backup would only say what 06:30 says seven hours later."""
    import json
    folder = tmp_path / "backups"
    folder.mkdir()
    (folder / "backup_status.json").write_text(json.dumps(
        {"last_run_at": datetime.now(timezone.utc).isoformat(), "archive": "b.zip",
         "drill": {"ok": False, "errors": ["a file would not open"]}}), encoding="utf-8")
    monkeypatch.setattr(after_job, "_enabled", REAL_ENABLED)
    registry_of(monkeypatch, tmp_path, "backup_recoverable")
    tonight = datetime.now(IST).replace(hour=23, minute=36)
    R.run_after_job("data_backup_nightly", now=tonight)
    R.run_watchdog(now=(tonight + timedelta(days=1)).replace(hour=6, minute=30))
    assert len(about(box, "backup_recoverable")) == 1


# --- the engine: a run in between ---------------------------------------------

def _entry(entry_id="outside_sources_working"):
    return next(e for e in load_registry("config/milestones.yaml") if e.id == entry_id)


def _fault(*names):
    return C.CheckResult("pending", ",".join(names), repeat_days=7,
                         speak_when_new=True, subjects=names)


def test_a_subject_missing_in_between_is_not_told_again_the_next_morning():
    """Step A's Opus check: a midday run that no longer sees `b` must not
    make `b` new again at 06:30."""
    e = _entry()
    _, state = evaluate([e], {e.id: _fault("a", "b")}, ist("2026-12-09"), {})
    notes, state = evaluate_after_job([e], {e.id: _fault("a")},
                                      ist("2026-12-09", 17, 46), state)
    assert notes == []
    notes, _ = evaluate([e], {e.id: _fault("a", "b")}, ist("2026-12-10"), state)
    assert notes == []


@pytest.mark.parametrize("result", [C.CheckResult("satisfied", "fine"),
                                    C.CheckResult("unknown", "cannot say")])
def test_only_a_fault_speaks_in_between_and_the_state_is_left_alone(result):
    e = _entry()
    _, state = evaluate([e], {e.id: _fault("a")}, ist("2026-12-09"), {})
    notes, after = evaluate_after_job([e], {e.id: result}, ist("2026-12-09", 17, 46), state)
    assert notes == [] and after == state


def test_the_weekly_reminder_is_the_mornings_alone():
    e = _entry()
    _, state = evaluate([e], {e.id: _fault("a")}, ist("2026-12-01"), {})
    notes, _ = evaluate_after_job([e], {e.id: _fault("a")}, ist("2026-12-09", 17, 46), state)
    assert notes == []
    notes, _ = evaluate([e], {e.id: _fault("a")}, ist("2026-12-09"), state)
    assert len(notes) == 1


def test_a_run_in_between_keeps_the_rest_of_the_state():
    e = _entry()
    prior = {"last_run_ts": 5.0, "watches": {"w": {"told_violations": 1}},
             "entries": {"another": {"last_state": "pending"}}}
    notes, state = evaluate_after_job([e], {e.id: _fault("a")},
                                      ist("2026-12-09", 17, 46), prior)
    assert len(notes) == 1
    assert state["last_run_ts"] == 5.0 and state["watches"] == prior["watches"]
    assert state["entries"]["another"] == {"last_state": "pending"}
    assert state["entries"][e.id]["told_subjects"] == ["a"]
    assert "entries" in prior and e.id not in prior["entries"]     # pure


# --- a capture is judged as soon as its refresh is recorded -------------------

def test_the_refresh_that_just_ended_counts_towards_a_stale_capture(box, monkeypatch):
    from core.ops.watchdog import degradation
    from core.intelligence.rl import nse_calendar
    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS", set())
    last_capture, now = ist("2026-12-08", 17, 46), ist("2026-12-09", 17, 46)

    assert degradation._refreshes_missed(last_capture, now) == 1      # 17:45 may be running
    assert log_store.log_job_run(job_id="ipo_refresh_pm", started_at=utc("2026-12-09", 17, 45),
                                 finished_at=utc("2026-12-09", 17, 46), status="partial")
    assert degradation._refreshes_missed(last_capture, now) == 2      # it has ended


def test_a_refresh_not_yet_due_is_not_counted_as_missed(box, monkeypatch):
    from core.ops.watchdog import degradation
    from core.intelligence.rl import nse_calendar
    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS", set())
    due = ist("2026-12-09", settings.IPO_REFRESH_HOUR, 0)
    by_hand = (due - timedelta(minutes=4)).astimezone(timezone.utc)
    assert log_store.log_job_run(job_id="ipo_refresh_am", started_at=by_hand.isoformat(),
                                 finished_at=by_hand.isoformat(), status="ok")
    assert degradation._refreshes_missed(ist("2026-12-08", 18, 0),
                                         due - timedelta(minutes=2)) == 0


def test_a_refresh_that_started_a_moment_before_its_time_still_counts(box, monkeypatch):
    from core.ops.watchdog import degradation
    from core.intelligence.rl import nse_calendar
    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS", set())
    early = (ist("2026-12-09", 17, 45) - timedelta(seconds=1)).astimezone(timezone.utc)
    assert log_store.log_job_run(job_id="ipo_refresh_pm", started_at=early.isoformat(),
                                 finished_at=utc("2026-12-09", 17, 46), status="ok")
    assert degradation._refreshes_missed(ist("2026-12-08", 17, 46),
                                         ist("2026-12-09", 17, 46)) == 2


# --- new kinds of warning -----------------------------------------------------

def warn(message, name="services.data.fetchers.ipo"):
    record = logging.LogRecord(name, logging.WARNING, __file__, 1, message, None, None)
    source_health.record_signature(record, message)


def test_a_new_kind_of_warning_names_the_part_and_error_but_not_the_text(box, monkeypatch):
    source_health.new_signatures(datetime.now(timezone.utc))      # history loaded
    warn("bid ladder read failed for 'secret words here': AttributeError")
    result = C.run_check("new_warning_kinds")
    assert result.state == "pending"
    assert "services.data.fetchers.ipo" in result.detail
    assert "AttributeError" in result.detail
    assert "IST" in result.detail                                  # since when
    assert "secret" not in result.detail and "bid ladder" not in result.detail   # B-267
    assert len(result.subjects) == 1


def test_no_new_warning_is_quiet_and_closes_without_a_notice(box):
    e = _entry("new_kinds_of_warning")
    result = C.run_check("new_warning_kinds")
    assert result.state == "satisfied"
    _, state = evaluate([e], {e.id: _fault("x")}, ist("2026-12-09"), {})
    notes, _ = evaluate([e], {e.id: result}, ist("2026-12-11"), state)
    assert notes == []          # "now satisfied" would be a message about nothing


def test_a_day_the_warnings_could_not_be_read_is_closed_when_they_can(box):
    """"Could not answer, treating as UNRESOLVED" needs its closing notice."""
    e = _entry("new_kinds_of_warning")
    notes, state = evaluate([e], {e.id: C.CheckResult("unknown", "no read")},
                            ist("2026-12-09"), {})
    assert len(notes) == 1
    notes, _ = evaluate([e], {e.id: C.run_check(e.check)}, ist("2026-12-10"), state)
    assert [n.level for n in notes] == ["resolved"]


def test_each_kind_is_told_once_and_a_second_kind_is_not_held_back(box):
    e = _entry("new_kinds_of_warning")
    today = datetime.now(IST)
    warn("first thing broke: KeyError")
    notes, state = evaluate([e], {e.id: C.run_check(e.check)}, today, {})
    assert len(notes) == 1
    warn("first thing broke: KeyError")                          # the same kind again
    notes, state = evaluate_after_job([e], {e.id: C.run_check(e.check)}, today, state)
    assert notes == []
    warn("another thing broke: TimeoutError", name="core.ipo.signals")
    notes, state = evaluate_after_job([e], {e.id: C.run_check(e.check)}, today, state)
    assert len(notes) == 1 and "core.ipo.signals" in notes[0].status
    notes, _ = evaluate([e], {e.id: C.run_check(e.check)}, today + timedelta(days=1), state)
    assert notes == []


def test_one_lasting_cause_that_words_itself_differently_is_told_once(box):
    """A message names a company, a web site or a month, so one cause makes a
    new signature again and again. The notice shows only the part of the code
    and the error, so a second one would read like the first."""
    e = _entry("new_kinds_of_warning")
    today = datetime.now(IST)
    warn("no results for Tata Motors: KeyError")
    notes, state = evaluate([e], {e.id: C.run_check(e.check)}, today, {})
    assert len(notes) == 1
    warn("no results for Asian Paints: KeyError")
    assert len(source_health.new_signatures(today - timedelta(days=1))) == 2
    notes, state = evaluate_after_job([e], {e.id: C.run_check(e.check)}, today, state)
    assert notes == []
    warn("no results for Asian Paints: TimeoutError")          # another error is news
    notes, _ = evaluate_after_job([e], {e.id: C.run_check(e.check)}, today, state)
    assert len(notes) == 1 and "TimeoutError" in notes[0].status


def test_the_watchdogs_own_warnings_are_not_a_new_kind(box):
    """A check that raises already speaks as `unknown`; telling its log line as
    well would say the same thing twice."""
    warn("check 'x' raised: KeyError", name="core.ops.watchdog.checks")
    warn("checks after a job failed: KeyError", name="core.ops.watchdog.after_job")
    assert C.run_check("new_warning_kinds").state == "satisfied"
    warn("something else: KeyError", name="core.ops.witness")
    result = C.run_check("new_warning_kinds")
    assert result.state == "pending" and "1 new kind of warning" in result.detail
    assert "core.ops.watchdog" not in result.detail


def test_a_long_list_is_cut_and_every_kind_still_counts_as_told(box):
    for n in range(12):
        warn(f"part {chr(ord('a') + n)} broke: KeyError", name=f"core.part_{chr(ord('a') + n)}")
    result = C.run_check("new_warning_kinds")
    assert len(result.subjects) == 12
    assert "12 new kinds" in result.detail and "and 4 more" in result.detail
    assert result.detail.count("core.part_") == 8


def test_a_kind_older_than_the_window_has_been_had_its_say(box, monkeypatch):
    warn("an old one: KeyError")
    at = datetime.now(IST) + timedelta(hours=49)
    monkeypatch.setattr(C, "_now_ist", lambda: at)
    assert C.run_check("new_warning_kinds").state == "satisfied"


def test_signatures_that_cannot_be_read_are_unknown_not_quiet(box, monkeypatch):
    monkeypatch.setattr(source_health.log_store, "_get_conn", lambda: None)
    assert C.run_check("new_warning_kinds").state == "unknown"


def test_the_new_check_is_quiet_while_counting_is_switched_off(box, monkeypatch):
    warn("something new: KeyError")
    monkeypatch.setattr(settings, "SOURCE_HEALTH_ENABLED", False)
    assert C.run_check("new_warning_kinds").state == "satisfied"
