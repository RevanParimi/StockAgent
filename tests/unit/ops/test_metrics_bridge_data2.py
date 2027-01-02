"""DATA-2: the nightly bridge turns each closed day's raw rows into metrics.db."""
from __future__ import annotations

import gzip
import json
import math
import sqlite3
import statistics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from core.config import settings
from core.ops import metrics_bridge
from core.ops.watchdog import checks
from services.data.stores import log_store, metrics_store
from services.data.stores.metrics_cards import CARDS

IST = timezone(timedelta(hours=5, minutes=30))
TODAY = date(2027, 1, 20)
NOW = datetime(2027, 1, 20, 6, 30, tzinfo=IST)
DAYS = [TODAY - timedelta(days=n) for n in range(7, 0, -1)]       # the 7 days before today


@pytest.fixture(autouse=True)
def _the_check_reads_the_tests_clock(monkeypatch):
    monkeypatch.setattr(checks, "_now_ist", lambda: NOW)


def utc(day: date, hour: int = 12, minute: int = 0) -> str:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST).astimezone(timezone.utc).isoformat()


def telemetry() -> sqlite3.Connection:
    path = Path(settings.TELEMETRY_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(log_store._SCHEMA)
    return conn


def put(table: str, **row) -> None:
    conn = telemetry()
    with conn:
        conn.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                     tuple(row.values()))
    conn.close()


def call(day: date, caller: str = "unified_analyst:MARUTI", latency: int = 100, hour: int = 12,
         tokens: int = 10, success: int = 1) -> None:
    put("llm_calls", ts=utc(day, hour), caller=caller, model="m1", input_tokens=tokens,
        output_tokens=tokens * 2, latency_ms=latency, success=success, user_id="u-secret", ticker="MARUTI")


def jsonl(path: Path, *rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(row if isinstance(row, str) else json.dumps(row))
            fh.write("\n")


def run(now: datetime = NOW) -> dict:
    return metrics_bridge.run_bridge(now)


def asked(name: str, days: int = 7, **kwargs) -> dict:
    return metrics_store.query(name, days, today=TODAY, **kwargs)


def day_of(answer: dict, day: date) -> dict:
    return next(d for d in answer["days"] if d["day"] == day.isoformat())


def dump() -> list:
    conn = sqlite3.connect(settings.METRICS_DB_PATH)
    rows = [conn.execute(f"SELECT * FROM {t} ORDER BY 1, 2, 3, 4").fetchall() for t in ("metrics", "days")]
    conn.close()
    return rows


def test_seven_days_of_model_calls_equal_the_raw_rows_exactly():
    latencies = {}
    for n, day in enumerate(DAYS):
        latencies[day] = [50 + 37 * i + n for i in range(n + 3)]
        for i, latency in enumerate(latencies[day]):
            call(day, latency=latency, tokens=i + 1, success=i % 2)
    run()
    conn = telemetry()
    raw = conn.execute("SELECT date(ts, '+5 hours', '+30 minutes') AS d, COUNT(*), SUM(input_tokens), "
                       "SUM(latency_ms), SUM(success) FROM llm_calls GROUP BY d").fetchall()
    conn.close()
    assert len(raw) == 7
    for day, count, tokens, latency, ok in raw:
        day = date.fromisoformat(day)
        assert day_of(asked("llm_calls"), day)["count"] == count
        assert day_of(asked("llm_calls.input_tokens"), day)["sum"] == tokens
        assert day_of(asked("llm_calls.latency_ms"), day)["sum"] == latency
        assert day_of(asked("llm_calls", where={"success": "1"}), day)["count"] == ok


def test_a_day_is_the_ist_day_and_today_is_not_counted():
    call(DAYS[0], hour=0)               # 00:00 IST, the day before in UTC
    call(DAYS[0], hour=23)
    call(TODAY, hour=1)
    run()
    assert day_of(asked("llm_calls"), DAYS[0])["count"] == 2
    assert all(d["day"] < TODAY.isoformat() for d in asked("llm_calls")["days"])


def test_no_label_names_a_stock_or_a_user():
    call(DAYS[-1])
    run()
    everything = json.dumps(dump())
    assert "unified_analyst" in everything
    assert "MARUTI" not in everything and "u-secret" not in everything
    assert all(label not in ("user_id", "user", "ticker", "symbol")
               for card in CARDS for label in card.labels)


def test_a_second_run_changes_nothing_and_a_closed_day_is_never_recounted():
    for day in DAYS:
        call(day)
    run()
    first = dump()
    run()
    assert dump() == first
    call(DAYS[2])                       # a row that turns up late in a closed day
    run()
    assert dump() == first


def test_steps_give_a_p95_over_days_within_the_band_width():
    values = [int(20 * 1.07 ** i) + 1 for i in range(100)]
    for i, value in enumerate(values):
        call(DAYS[i % 7], latency=value)
    run()
    true = sorted(values)[math.ceil(0.95 * len(values)) - 1]
    assert asked("llm_calls.latency_ms")["total"]["p95"] == pytest.approx(true, rel=0.05)
    assert asked("llm_calls.latency_ms")["total"]["p50"] == pytest.approx(statistics.median(values), rel=0.1)


def test_steps_keep_the_sign():
    steps = {metrics_store.band(v): 1 for v in (-50.0, -1.0, 0.0, 2.0, 80.0)}
    assert metrics_store.quantile(steps, 0.0) == pytest.approx(-50, rel=0.05)
    assert metrics_store.quantile(steps, 0.5) == 0
    assert metrics_store.quantile(steps, 1.0) == pytest.approx(80, rel=0.05)
    assert metrics_store.quantile({}, 0.5) is None


def outcome_line(issued: date, horizon: int, excess: float, ref: str = "x") -> dict:
    return {"ref": f"{issued}|{ref}|h", "issued_on": issued.isoformat(), "horizon_td": horizon,
            "lane": "advice", "verdict": "SELL", "correct": excess < 0, "excess_pct": excess,
            "return_pct": excess + 1.0, "user_id": "u-secret", "symbol": "MARUTI"}


def outcomes(user: str = "u1") -> Path:
    return Path(settings.PORTFOLIO_DATA_DIR) / user / "advice_outcomes.jsonl"


def test_a_result_is_counted_on_the_day_of_the_question_and_that_day_stays_open():
    asked_on = TODAY - timedelta(days=60)
    jsonl(outcomes(), outcome_line(asked_on, 10, -2.0))
    run()
    assert day_of(asked("advice_results.excess_pct", 70), asked_on)["sum"] == -2.0
    jsonl(outcomes("u2"), outcome_line(asked_on, 30, 5.0))     # it matured later, for another account
    run()
    later = day_of(asked("advice_results.excess_pct", 70), asked_on)
    assert (later["count"], later["sum"], later["open"]) == (2, 3.0, True)


def test_a_result_day_closes_once_no_grade_can_still_arrive():
    old = TODAY - timedelta(days=metrics_bridge.OPEN_DAYS["result"] + 1)
    back = (TODAY - old).days
    jsonl(outcomes(), outcome_line(old, 10, 1.0))
    run()
    jsonl(outcomes(), outcome_line(old, 90, 9.0, ref="late"))
    run()
    closed = day_of(asked("advice_results", back), old)
    assert (closed["count"], closed["open"]) == (1, False)


def test_a_result_day_stays_open_past_the_longest_grading_horizon():
    """A year holds about 245 NSE sessions; an IPO verdict is also dated before the listing."""
    from core.audit.idea_lanes import idea_horizons
    from core.audit.outcomes import _horizons, _ipo_horizons

    sessions = max(*_horizons(), *idea_horizons(), *_ipo_horizons())
    assert metrics_bridge.OPEN_DAYS["result"] >= sessions * 365 / 245 + 60


def test_a_card_that_reads_little_says_so_and_its_day_stays_open():
    path = metrics_bridge.logs_dir() / "agent_calls.jsonl"
    good = {"ts": utc(DAYS[-1]), "phase": "agent", "agent": "news", "model": "m", "cost_usd": 0.1,
            "duration_ms": 5, "prompt_tokens": 1, "completion_tokens": 2, "serper_queries": 0}
    jsonl(path, good, {"time": utc(DAYS[-1]), "renamed": 1}, "{ not json")
    run()
    flagged = day_of(asked("agent_calls"), DAYS[-1])
    assert flagged["count"] is None and "1 of 3 rows" in flagged["not_known"]
    assert metrics_store.days_of("agent_calls")[DAYS[-1].isoformat()]["closed"] is False
    assert "agent_calls" in checks.run_check("metrics_current").detail


def test_half_the_usual_rows_is_not_known_never_zero():
    for back in (29, 22, 15, 8):        # the same weekday as DAYS[-1]
        for _ in range(40):
            call(DAYS[-1] - timedelta(days=back - 1))
    for _ in range(19):
        call(DAYS[-1])
    put("app_logs", ts=utc(DAYS[-3]), level="ERROR", logger="core.x", message="m")
    run()
    flagged = day_of(asked("llm_calls"), DAYS[-1])
    assert flagged["count"] is None and "usually 40" in flagged["not_known"]
    nothing = day_of(asked("app_logs"), DAYS[-2])             # too little history for a usual
    assert nothing["count"] is None and nothing["not_known"] == "no rows"
    assert "19 rows, usually 40" in checks.run_check("metrics_current").detail


def test_a_source_that_fails_is_named_and_filled_in_the_next_night(monkeypatch):
    path = metrics_bridge.logs_dir() / "api_usage_events.jsonl"
    row = {"serper": {"this_run": 2}, "tavily": {"this_run": 1}}
    jsonl(path, {"timestamp": utc(DAYS[-2]), **row})
    run(NOW - timedelta(days=1))
    call(DAYS[-1])
    held = path.read_text(encoding="utf-8")
    path.unlink()
    run()
    result = checks.run_check("metrics_current")
    assert result.state == "pending" and "api_usage_events" in result.subjects
    assert day_of(asked("llm_calls"), DAYS[-1])["count"] == 1        # the others still counted
    assert DAYS[-1].isoformat() not in metrics_store.days_of("api_usage_events")
    path.write_text(held, encoding="utf-8")
    jsonl(path, {"timestamp": utc(DAYS[-1]), **row})
    run()
    assert day_of(asked("api_usage_events.serper"), DAYS[-1])["sum"] == 2
    assert checks.run_check("metrics_current").state == "satisfied"


def test_a_night_that_did_not_run_is_named():
    call(DAYS[-1])
    run(NOW - timedelta(days=2))
    result = checks.run_check("metrics_current")
    assert result.state == "pending" and "has not run since" in result.detail


def test_every_other_kind_of_store_is_counted():
    day = DAYS[-1]
    put("request_attempts", ts=utc(day), kind="search", provider="serper", outcome="ok", latency_ms=90,
        credits=1.0)
    put("app_logs", ts=utc(day), level="WARNING", logger="core.x", message="about MARUTI")
    put("job_runs", job_id="audit_nightly", started_at=utc(day, 3), finished_at=utc(day, 3, 2), status="ok")
    put("store_sizes", day=day.isoformat(), store="logs/console", bytes=500, files=2, rows=None)
    put("source_health_day", day=day.isoformat(), source="nse", ok=7, fail=1)
    put("page_times", ts=utc(day), route="/ui/bootstrap", method="GET", status=200, ms=812.0)
    jsonl(Path(settings.PORTFOLIO_DATA_DIR) / "u1" / "advice_ledger.jsonl",
          {"date": day.isoformat(), "verdict": "HOLD", "user_id": "u1", "symbol": "MARUTI"})
    jsonl(Path(settings.PORTFOLIO_DATA_DIR) / "u1" / "transactions.jsonl",
          {"date": day.isoformat(), "ts": utc(day), "side": "BUY", "user_id": "u1", "symbol": "MARUTI"})
    console = metrics_bridge.logs_dir() / "console"
    console.mkdir(parents=True, exist_ok=True)
    with gzip.open(console / f"{day}.log.gz", "wt", encoding="utf-8") as fh:
        fh.write(f"{day} 10:00:00.000 IST INFO     [pid 7] [core.a] started\n"
                 "Traceback (most recent call last):\n  a line of it\n"
                 f"{day} 10:00:01.000 IST ERROR    [pid 7] [core.a] broke\n")
    run()

    def only(name, **where):
        return day_of(asked(name, where=where or None), day)

    assert only("request_attempts.credits", provider="serper")["sum"] == 1.0
    assert only("app_logs", level="WARNING")["count"] == 1
    assert only("job_runs.duration_s", job_id="audit_nightly")["sum"] == 120.0
    assert only("store_sizes.bytes", store="logs/console")["sum"] == 500
    assert only("source_health.fail", source="nse")["sum"] == 1
    assert only("page_times.ms", screen="Today")["sum"] == 812.0
    assert only("advice", verdict="HOLD")["count"] == 1
    assert only("trades", side="BUY")["count"] == 1
    assert only("console")["count"] == 2                   # a traceback is not a record of its own
    assert "MARUTI" not in json.dumps(dump())


def test_every_card_has_a_kind_the_card_page_names():
    kinds = {"event", "result", "state", "ledger", "copy", "text"}
    assert {card.kind for card in CARDS} <= kinds
    assert len({card.source for card in CARDS}) == len(CARDS)


def test_switched_off_it_counts_nothing(monkeypatch):
    call(DAYS[-1])
    monkeypatch.setattr(settings, "METRICS_ENABLED", False)
    run()
    assert not Path(settings.METRICS_DB_PATH).exists()
    assert checks.run_check("metrics_current").state == "satisfied"


def test_only_the_bridge_the_check_and_the_command_read_metrics():
    """No reader of a live decision reads metrics.db."""
    root = Path(__file__).resolve().parents[3]
    allowed = {"core/ops/metrics_bridge.py", "core/ops/watchdog/checks.py", "scripts/ops/metrics.py",
               "services/data/stores/metrics_store.py",
               "services/data/stores/history.py"}       # DATA-3: which days are counted, before a log leaves
    readers = set()
    for top in ("core", "services", "scripts", "src/backend"):
        for path in (root / top).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            if "metrics_store" in text or "METRICS_DB_PATH" in text:
                readers.add(path.relative_to(root).as_posix())
    assert readers - {"src/backend/shared/config/settings/base.py"} <= allowed


def test_the_0630_job_counts_before_it_checks_and_goes_on_when_the_bridge_fails(monkeypatch):
    from core.ops.watchdog import runner
    from services.scheduler.python.scheduler import AutomobileScheduler
    seen = []

    def bridge(now=None):
        seen.append("bridge")
        raise RuntimeError("disk")

    monkeypatch.setattr(metrics_bridge, "run_bridge", bridge)
    monkeypatch.setattr(runner, "run_watchdog",
                        lambda: seen.append("checks") or {"evaluated": 1, "notified": 0, "levels": {}})
    monkeypatch.setattr(AutomobileScheduler, "_tell_witness_status", staticmethod(lambda: None))
    result = AutomobileScheduler._watchdog_job(object.__new__(AutomobileScheduler))
    assert seen == ["bridge", "checks"] and result["status"] == "ok"


def ledger(name: str, **row) -> None:
    jsonl(Path(settings.PORTFOLIO_DATA_DIR) / "u1" / name, row)


def test_a_trade_is_counted_on_the_day_it_was_recorded_not_its_trade_date():
    """A buy typed in today may carry a trade date months old: that day is long closed."""
    ledger("transactions.jsonl", date=DAYS[0].isoformat(), ts=utc(DAYS[0]), side="BUY")
    run(NOW - timedelta(days=2))
    ledger("transactions.jsonl", date=DAYS[0].isoformat(), ts=utc(DAYS[-1]), side="BUY")
    run()
    assert day_of(asked("trades"), DAYS[0])["count"] == 1
    assert day_of(asked("trades"), DAYS[-1])["count"] == 1
    assert asked("trades")["total"]["count"] == 2


def test_an_advice_day_stays_open_a_week_for_a_review_run_again():
    ledger("advice_ledger.jsonl", date=DAYS[-3].isoformat(), verdict="HOLD")
    ledger("advice_ledger.jsonl", date=DAYS[0].isoformat(), verdict="HOLD")
    run(NOW - timedelta(days=1))
    ledger("advice_ledger.jsonl", date=DAYS[-3].isoformat(), verdict="SELL")
    run()
    again = day_of(asked("advice"), DAYS[-3])
    assert (again["count"], again["open"]) == (2, True)
    old = metrics_store.days_of("advice")[DAYS[0].isoformat()]
    assert old["closed"] is True           # 7 days old this morning


def test_the_command_lists_splits_filters_and_refuses_an_unknown_name(capsys):
    from scripts.ops import metrics

    real = datetime.now(IST).date()
    call(real - timedelta(days=1), caller="unified_analyst:MARUTI", latency=100)
    call(real - timedelta(days=1), caller="news_agent", latency=400, success=0)
    metrics_bridge.run_bridge()
    assert metrics.main(["--list"]) == 0
    assert "llm_calls: " in capsys.readouterr().out
    assert metrics.main(["llm_calls.latency_ms", "1", "--by", "caller"]) == 0
    said = capsys.readouterr().out
    assert "caller=unified_analyst" in said and "caller=news_agent" in said and "MARUTI" not in said
    assert metrics.main(["llm_calls", "1", "--where", "success=0"]) == 0
    assert "total of 1 known days".ljust(28) + "1".rjust(14) in capsys.readouterr().out
    assert metrics.main(["llm_calls.nonsense", "1"]) == 2
    assert metrics.main(["nonsense"]) == 2
    assert metrics.main(["llm_calls", "0"]) == 2


def run_log(name: str = "agent_calls.jsonl") -> Path:
    return metrics_bridge.logs_dir() / name


def agent_row(day: date, **more) -> dict:
    return {"ts": utc(day), "phase": "agent", "agent": "news", "model": "m", "cost_usd": 0.1,
            "duration_ms": 5, "prompt_tokens": 1, "completion_tokens": 2, "serper_queries": 0, **more}


def renamed_row(day: date) -> dict:
    row = agent_row(day)
    row["time"] = row.pop("ts")
    return row


def closed(source: str, day: date) -> bool:
    return metrics_store.days_of(source)[day.isoformat()]["closed"]


def test_rows_whose_date_field_was_renamed_hold_every_later_day_open():
    jsonl(run_log(), agent_row(DAYS[1]), renamed_row(DAYS[4]))
    run()
    assert [closed("agent_calls", d) for d in DAYS[1:]] == [False] * 6
    assert day_of(asked("agent_calls"), DAYS[-1])["count"] is None


def test_days_between_the_unreadable_rows_and_the_next_readable_one_stay_open():
    jsonl(run_log(), agent_row(DAYS[1]), renamed_row(DAYS[3]), agent_row(DAYS[5]))
    run()
    assert [closed("agent_calls", d) for d in DAYS[1:6]] == [False] * 5
    assert closed("agent_calls", DAYS[6]) is True


def test_one_accounts_unreadable_last_row_holds_its_later_days_open():
    """The next account's file starts at an older day; it must not end the run of doubt."""
    last, between, older = TODAY - timedelta(days=30), TODAY - timedelta(days=20), TODAY - timedelta(days=40)
    account = Path(settings.PORTFOLIO_DATA_DIR)
    jsonl(account / "u1" / "advice_ledger.jsonl", {"date": last.isoformat(), "verdict": "HOLD"}, "{ not json")
    jsonl(account / "u2" / "advice_ledger.jsonl", {"date": older.isoformat(), "verdict": "HOLD"})
    run()
    assert closed("advice", between) is False
    assert closed("advice", older) is True


def test_an_unreadable_first_line_belongs_to_the_first_dated_day_only():
    jsonl(run_log(), "{ not json", *[agent_row(DAYS[-1])] * 30)
    run()
    assert closed("agent_calls", DAYS[-1]) is True
    jsonl(run_log(), agent_row(TODAY))
    run(NOW + timedelta(days=1))
    assert metrics_store.days_of("agent_calls")[TODAY.isoformat()] == {
        "read": 1, "understood": 1, "closed": True, "kind": "event"}


def console_day(day: date, *lines: str) -> None:
    folder = metrics_bridge.logs_dir() / "console"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{day}.log").write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def good_line(day: date) -> str:
    return f"{day} 10:00:00.000 IST INFO     [pid 7] [core.a] started"


def test_a_console_line_the_card_cannot_read_is_charged_to_its_own_day():
    console_day(DAYS[2], good_line(DAYS[2]))
    console_day(DAYS[4], f"{DAYS[4]} 10:00:00.000 IST INFO [core.a] a new format")
    run()
    assert closed("console", DAYS[2]) is True
    assert metrics_store.days_of("console")[DAYS[4].isoformat()] == {
        "read": 1, "understood": 0, "closed": False, "kind": "text"}


def test_a_console_file_with_no_record_line_at_all_holds_its_day_open():
    console_day(DAYS[2], good_line(DAYS[2]))
    console_day(DAYS[4], "18/01/2027 10:00:00 INFO a new date format")
    run()
    assert closed("console", DAYS[4]) is False


def test_the_next_night_counts_the_ist_day_from_the_evening_before_in_utc():
    call(DAYS[-2])
    run(NOW - timedelta(days=1))
    call(DAYS[-1], hour=1)               # 19:30 UTC of the day before
    run()
    assert day_of(asked("llm_calls"), DAYS[-1])["count"] == 1


def test_the_next_night_reads_the_console_day_that_closed():
    console_day(DAYS[-2], good_line(DAYS[-2]))
    run(NOW - timedelta(days=1))
    console_day(DAYS[-1], good_line(DAYS[-1]))
    run()
    assert day_of(asked("console"), DAYS[-1])["count"] == 1
    assert day_of(asked("console"), DAYS[-2])["count"] == 1


def test_a_grade_known_to_be_wrong_is_not_counted():
    day = DAYS[0]
    wrong = {**outcome_line(day, 10, -70.0), "ref": "shelf:2026-10-24|KMEW"}
    jsonl(outcomes(), wrong, outcome_line(day, 10, 1.0))
    run()
    assert day_of(asked("advice_results.excess_pct"), day)["sum"] == 1.0


def test_a_figure_that_is_not_a_number_is_not_understood_and_stops_nothing():
    jsonl(run_log(), agent_row(DAYS[-1]), agent_row(DAYS[-1], cost_usd=float("nan")),
          agent_row(DAYS[-1], duration_ms=float("inf")))
    result = run()
    assert "agent_calls" not in result["failed"]
    held = metrics_store.days_of("agent_calls")[DAYS[-1].isoformat()]
    assert (held["read"], held["understood"]) == (3, 1)


def test_an_nse_holiday_is_not_called_too_quiet(monkeypatch):
    from core.intelligence.rl import nse_calendar

    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS", frozenset({DAYS[-1]}))
    for back in (29, 22, 15, 8):
        for _ in range(40):
            call(DAYS[-1] - timedelta(days=back - 1))
    run()
    assert day_of(asked("llm_calls"), DAYS[-1])["not_known"] is None
    assert day_of(asked("llm_calls"), DAYS[-1])["count"] == 0


def test_a_run_that_stops_part_way_is_named(monkeypatch):
    call(DAYS[-1])
    run(NOW - timedelta(days=1))
    real = metrics_store.note_run

    def flaky(source, ran_on, error):
        if source == "app_logs":
            raise sqlite3.OperationalError("database is locked")
        real(source, ran_on, error)

    monkeypatch.setattr(metrics_store, "note_run", flaky)
    result = run()
    assert result["failed"] == ["app_logs"]
    assert metrics_store.runs()["trades"]["ran_on"] == TODAY.isoformat()    # the others went on
    check = checks.run_check("metrics_current")
    assert check.state == "pending" and tuple(check.subjects) == ("app_logs",)


def test_a_store_that_was_never_counted_is_named():
    call(DAYS[-1])
    run()
    conn = sqlite3.connect(settings.METRICS_DB_PATH)
    with conn:
        conn.execute("DELETE FROM runs WHERE source = 'llm_calls'")
    conn.close()
    check = checks.run_check("metrics_current")
    assert check.state == "pending" and tuple(check.subjects) == ("llm_calls",)


def test_the_command_shows_rows_it_could_not_read(capsys):
    from scripts.ops import metrics

    yesterday = datetime.now(IST).date() - timedelta(days=1)
    jsonl(run_log(), *[agent_row(yesterday)] * 30, "{ not json")
    metrics_bridge.run_bridge()
    assert metrics.main(["agent_calls", "1"]) == 0
    assert "(1 unread)" in capsys.readouterr().out


def test_one_torn_line_is_named_for_a_month_not_for_ever(monkeypatch):
    # DAYS[2] is a Friday and DAYS[5] a Monday: nothing is logged on the weekend between.
    jsonl(run_log(), *[agent_row(DAYS[2])] * 30, "{ torn", *[agent_row(DAYS[5])] * 30, *[agent_row(DAYS[6])] * 30)
    run()
    assert checks.run_check("metrics_current").state == "pending"
    later = NOW + timedelta(days=90)
    monkeypatch.setattr(checks, "_now_ist", lambda: later)
    run(later)
    assert checks.run_check("metrics_current").state == "satisfied"
    assert closed("agent_calls", DAYS[3]) is False       # it stays open and not known for good


def test_a_source_already_named_for_a_low_day_is_named_anew_when_it_fails():
    """Only a new subject is said at once: a failure must not hide behind an old low day."""
    jsonl(run_log(), agent_row(DAYS[-1]), "{ torn")
    run(NOW)
    low = checks.run_check("metrics_current")
    run_log().unlink()
    run(NOW)
    failed = checks.run_check("metrics_current")
    assert set(failed.subjects) - set(low.subjects)


def test_a_table_row_whose_time_cannot_be_read_holds_its_day_open():
    call(DAYS[-2])
    run(NOW - timedelta(days=1))
    call(DAYS[-1])
    noon = datetime(DAYS[-1].year, DAYS[-1].month, DAYS[-1].day, 12, tzinfo=IST)
    put("llm_calls", ts=str(int(noon.timestamp())), caller="a", model="m1")
    put("llm_calls", ts="19/01/2027 12:00", caller="a", model="m1")
    run()
    assert metrics_store.days_of("llm_calls")[DAYS[-1].isoformat()] == {
        "read": 3, "understood": 1, "closed": False, "kind": "event"}


# Sorted before every ISO date, or after; the last two have a date's form and are none.
unreadable_times = pytest.mark.parametrize("ts", ["19/01/2027 12:00", "no time", "2026-13-40", "2027-13-40"])


def unreadable_call(ts: str) -> None:
    put("llm_calls", ts=ts, caller="a", model="m1")


def morning_after(day: date) -> dict:
    return run(datetime(day.year, day.month, day.day, 6, 30, tzinfo=IST) + timedelta(days=1))


def call_days() -> dict:
    return {d: (v["read"], v["understood"], v["closed"]) for d, v in metrics_store.days_of("llm_calls").items()}


@unreadable_times
def test_an_unreadable_row_after_a_day_with_no_rows_holds_its_own_day_open(ts):
    """B-429 (a): the row before the window's first readable one was lost, and the day read as complete."""
    call(DAYS[0])
    morning_after(DAYS[1])                  # DAYS[1] had no row
    unreadable_call(ts)
    call(DAYS[2])
    morning_after(DAYS[2])
    assert call_days()[DAYS[2].isoformat()] == (2, 1, False)


@unreadable_times
def test_an_unreadable_row_is_charged_to_every_day_it_may_belong_to_not_the_next_one_only(ts):
    """B-429 (a): nights were missed, and the unreadable row came on the first of those days."""
    call(DAYS[0])
    morning_after(DAYS[1])
    unreadable_call(ts)
    for _ in range(30):
        call(DAYS[3])
    morning_after(DAYS[3])
    assert call_days()[DAYS[2].isoformat()] == (1, 0, False)
    assert call_days()[DAYS[3].isoformat()] == (31, 30, True)
    assert call_days()[DAYS[0].isoformat()] == (1, 1, True)


@unreadable_times
def test_an_old_unreadable_row_is_not_charged_to_a_later_day_with_no_rows(ts):
    """B-429 (a): with no readable row in the window every old one was read again, a false alarm."""
    for _ in range(30):
        call(DAYS[0])
    unreadable_call(ts)
    call(DAYS[0], hour=13)
    for day in DAYS[:4]:
        morning_after(day)
    assert call_days() == {DAYS[0].isoformat(): (32, 31, True),
                           **{d.isoformat(): (0, 0, True) for d in DAYS[1:4]}}


def test_a_message_line_that_starts_with_another_days_date_is_no_record():
    day = DAYS[4]
    console_day(day, good_line(day), "2026-06-01 1234.5", good_line(day))
    run()
    assert "2026-06-01" not in metrics_store.days_of("console")
    assert closed("console", day) is True


def test_a_source_that_holds_nothing_is_said_not_called_counted():
    call(DAYS[-1])
    run()
    result = checks.run_check("metrics_current")
    assert result.state == "satisfied" and "search_shadow" in result.detail
    assert "llm_calls" not in result.detail
