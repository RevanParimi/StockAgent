"""FRESH-1 — four whole evenings with a guest book and without one: the main
book's files are the same, byte for byte.

One folder, laid out as production's, is copied for each run, and the same days
are lived in each copy at the same clock:

    Tue 14 to Fri 17 July 2026
      16:30  the main book's advice, trades, value point and digest (the real pipeline)
      18:30  the company events of its stocks (the real feed)
      20:00  the registered `guest_book_daily` (its real reviews, forecasts and trades)
    Sat 18 July  what the weekly dives take from the books

`alone` has no second book. `guest` opens one on Tuesday morning with
scripts/ops/open_guest_book.py. `member` is the control: an ordinary account
with the same kind of stocks and no marker, which must change the main book's
inputs, or these runs could not see a leak. Only prices, NSE's answers, the
news search, the model and the clock are fixed.

The stocks (sessions Mon 13 to Thu 16), every close 100 but these:
- OLD: the main book paid 200 in June, so its stop sells it on Tuesday. It is
  still a shelf idea at 100, so the guest buys it that same evening.
- TOP and G1: the two ideas the main book has room for, bought on Tuesday.
- FALLS: main never holds it. The guest (and the member) sells it on Friday,
  after Thursday's close of 60.
- G2, G3: the guest alone buys them, with OLD and FALLS; it also buys TOP and
  G1, which it then reads from the main book's reviews.
"""
from __future__ import annotations

import datetime as real
import importlib.util
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import services.api.log_buffer as lb
import services.data.stores.log_store as log_store
import services.data.stores.user_store as user_store
from backend.shared.schemas.discovery import SectorReading, Shelf, ShelfIdea
from backend.shared.schemas.portfolio import Holding, Portfolio
from core.audit import benchmark
from core.config import settings
from core.discovery import shelf as shelf_mod
from core.events import feed
from core.intelligence.rl import nse_calendar
from core.portfolio import autopilot as ap
from core.portfolio import deployment, parking, pipeline, promotion
from core.portfolio.pricing import SessionClose
from core.portfolio.store import PortfolioStore
from services.data.stores import job_outcomes as jo
from tests.unit.test_guest_book_job_fresh1 import _main_ran
from tests.unit.test_guest_lane_fresh1 import forecast, review  # noqa: F401  (fixtures)

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "open_guest_book.py"
IST = real.timezone(real.timedelta(hours=5, minutes=30))
MAIN, OTHER, EMAIL = "primary", "u_second", "second@example.invalid"
JOB = "guest_book_daily"
EVENINGS = [real.date(2026, 7, d) for d in (14, 15, 16, 17)]
SATURDAY = real.date(2026, 7, 18)
SECTORS = ["pharma", "chemicals", "it_sector", "fmcg"]
KEPT = [f"KEEP{n}" for n in range(1, 7)]                  # the main book's, all four days
IDEAS = ["TOP", "OLD", "G1", "FALLS", "G2", "G3"]         # the shelf, best first


# ---------------------------------------------------------------------------
# One clock for everything
# ---------------------------------------------------------------------------

class _Real(type):
    """isinstance() of a frozen class answers for the real one."""

    def __instancecheck__(cls, obj):
        return isinstance(obj, cls.__mro__[1])


class Clock:
    """`date.today()`, `datetime.now()` and `datetime.utcnow()` in every module
    of the app that has been imported, at a time the test sets."""

    def __init__(self, monkeypatch) -> None:
        clock = self
        self.patch, self.now = monkeypatch, None

        class Date(real.date, metaclass=_Real):
            @classmethod
            def today(cls):
                return clock.now.date()

        class DateTime(real.datetime, metaclass=_Real):
            @classmethod
            def now(cls, tz=None):
                return clock.now.astimezone(tz) if tz else clock.now.replace(tzinfo=None)

            @classmethod
            def utcnow(cls):
                return clock.now.astimezone(real.timezone.utc).replace(tzinfo=None)
        self.frozen = {real.date: Date, real.datetime: DateTime}

    def set(self, day: real.date, hour: int, minute: int = 0) -> None:
        self.now = real.datetime.combine(day, real.time(hour, minute), IST)
        for name, module in list(sys.modules.items()):
            if name.split(".")[0] not in ("core", "services", "backend"):
                continue
            for attr, value in list(vars(module).items()):
                if isinstance(value, type) and value in self.frozen:
                    self.patch.setattr(module, attr, self.frozen[value])


# ---------------------------------------------------------------------------
# The world
# ---------------------------------------------------------------------------

def _price(sym: str, day: real.date) -> float:
    if sym == parking.PARK_SYMBOL:
        return 250.0
    return 60.0 if sym == "FALLS" and day >= real.date(2026, 7, 16) else 100.0


def _quote(sym, day):
    return SessionClose(_price(sym, day), day, "agree"), day


def _holding(sym: str, sector: str, qty: float, cost: float = 100.0) -> Holding:
    return Holding(symbol=sym, sector=sector, qty=qty, avg_buy_price=cost, adj_avg_price=cost,
                   adj_qty=qty, buy_date="2026-06-01")


def _idea(sym: str, n: int) -> ShelfIdea:
    """Dived on 8 July, in its band at 100, a BUY by its own model too."""
    sector = SECTORS[n % len(SECTORS)]
    return ShelfIdea(symbol=sym, sector=sector, added="2026-07-01", dived="2026-07-08",
                     conviction=0.9 - n / 100, data_gate="actionable", entry_low=96.0,
                     entry_high=104.0, invalidation_level=80.0, thesis=f"why {sym}",
                     verdict="BUY", model_verdict="BUY",
                     sector_reading=SectorReading(answer=sector, reason="stub analysis"))


def _seed(folder: Path, monkeypatch) -> None:
    """The folder every run starts from, written by the app's own stores."""
    monkeypatch.chdir(folder)
    user_store.create_user("o@example.invalid", "pw-for-tests-1", "O", role="owner", user_id=MAIN)
    user_store.create_user(EMAIL, "pw-for-tests-1", "S", user_id=OTHER)
    user_store._conn_holder["conn"].close()
    user_store._conn_holder["conn"] = None
    held = [_holding(s, SECTORS[n % 4], 1000) for n, s in enumerate(KEPT)]
    PortfolioStore(user_id=MAIN).save(Portfolio(
        user_id=MAIN, holdings=[*held, _holding("OLD", "chemicals", 10, cost=200.0)],
        cash_deployable=180_000.0, capital_in=800_000.0, autopilot=True))
    PortfolioStore(user_id=OTHER).save(Portfolio(user_id=OTHER))
    shelf_mod.ShelfStore().save(Shelf(ideas=[_idea(s, n) for n, s in enumerate(IDEAS)]))
    lb._MANAGED_TICKERS_PATH.write_text(json.dumps([
        {"sym": h, "name": h, "sector": SECTORS[n % 4], "enabled": True, "origin": "held",
         "cadence": "daily", "promoted_at": "2026-06-01"} for n, h in enumerate(KEPT)]
        + [{"sym": "OLD", "name": "OLD", "sector": "chemicals", "enabled": True, "origin": "held",
            "cadence": "daily", "promoted_at": "2026-06-01"}], indent=2), encoding="utf-8")


@pytest.fixture
def days(tmp_path, monkeypatch, review, forecast):  # noqa: F811
    """`days(kind)` lives the days in a copy of the folder of its own and
    returns (every file, Saturday's inputs)."""
    import core.portfolio.cases as cases
    monkeypatch.setenv("ATLAS_ENABLED", "false")
    monkeypatch.setenv("GUEST_BOOK_EMAIL", EMAIL)
    for name, value in {
        "PORTFOLIO_DATA_DIR": "data/portfolio", "PREDICTION_DATA_DIR": "data/predictions",
        "SCORE_DB_PATH": "data/scores.db", "DISCOVERY_DATA_DIR": "data/discovery",
        "EVENTS_DATA_DIR": "data/events", "GUEST_DATA_DIR": "data/guest",
        "PORTFOLIO_DEFAULT_USER_ID": MAIN, "AUTOPILOT_ENABLED": True, "ADVISOR_ENABLED": True,
        "ADVISOR_NARRATE": False, "ADVISOR_PLAIN_REASONS": False, "ADVISOR_CASE_WRITE": False,
        "AUTOPILOT_DEPLOY_IDLE_CASH": False, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX": False,
        "PORTFOLIO_OVERRIDES": {MAIN: {"deploy_idle_cash": True, "park_idle_cash_in_index": True}},
        # Nine places in the main feed's plan: some ideas only the guest holds get none.
        "EVENTS_MAX_SYMBOLS": 9,
        "EVENTS_ENABLED": True, "EVENTS_DISCLOSE_INSIDER": False, "EVENTS_DISCLOSE_SAST": False,
        "EVENTS_DISCLOSE_PLEDGE": False, "EVENTS_DISCLOSE_OWNERSHIP": False,
    }.items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(lb, "_MANAGED_TICKERS_PATH", Path("data/managed_tickers.json"))
    monkeypatch.setattr(jo, "_OUTCOMES_PATH", Path("data/scheduler_job_outcomes.json"))
    monkeypatch.setattr(user_store, "_DB_PATH", Path("data/users.db"))
    monkeypatch.setattr(user_store, "_conn_holder", {"conn": None})
    monkeypatch.setattr(promotion, "resolve_company_name", lambda sym: f"{sym} Ltd")
    monkeypatch.setattr(benchmark, "_fetch_index_bars",
                        lambda ticker, start, end: {end: 25_000.0})

    monkeypatch.setattr(ap, "session_close", _quote)
    monkeypatch.setattr(ap, "surveillance_report", lambda session: (
        {s: {"status": "A", "measures": []} for s in [*IDEAS, *KEPT, parking.PARK_SYMBOL]},
        session.isoformat()))
    monkeypatch.setattr(deployment, "recorded_regime", lambda on: "NORMAL")
    monkeypatch.setattr(pipeline, "session_close", _quote)
    # DATA-4: an advice's id is new for every row; one constant here, so that the
    # files of two weeks can be compared byte for byte.
    monkeypatch.setattr(pipeline, "uuid", SimpleNamespace(
        uuid4=lambda: SimpleNamespace(hex="0" * 32)))
    monkeypatch.setattr(pipeline, "sync_corp_actions", lambda store, d: {})
    monkeypatch.setattr(pipeline, "refresh_events_calendar", lambda symbols: {"events": {}})
    monkeypatch.setattr(pipeline, "get_price_history", lambda sym, years=1: None)
    monkeypatch.setattr(pipeline, "float_mcap_read", lambda sym: (None, "not read"))
    monkeypatch.setattr(cases, "review_pillars", lambda *a, **k: None)
    monkeypatch.setattr("core.delivery.alerts.emit_alerts", lambda *a, **k: {"emitted": 0})
    monkeypatch.setattr("core.delivery.channels.deliver", lambda *a, **k: {"delivered": False})

    monkeypatch.setattr(feed, "_identity_issue", lambda s, on: "")
    monkeypatch.setattr(feed, "_nse_code", lambda s, on: s)
    monkeypatch.setattr(feed, "_make_nse", lambda: object())
    monkeypatch.setattr(feed, "_close_nse", lambda nse: None)
    monkeypatch.setattr(feed, "_fetch_filings", lambda nse, code, since, until: {
        "announcements": [], "board_meetings": [], "errors": {}})
    monkeypatch.setattr(feed, "_news_query", lambda s: (s, s))
    monkeypatch.setattr(feed, "_search_news", lambda q: ([], "ok"))
    monkeypatch.setattr(feed, "_search_usage", lambda: {})

    from services.scheduler.python.scheduler import AutomobileScheduler
    clock = Clock(monkeypatch)
    start = tmp_path / "start"
    (start / "data").mkdir(parents=True)
    clock.set(real.date(2026, 7, 13), 9)
    _seed(start, monkeypatch)

    def live(kind: str):
        home = tmp_path / kind
        shutil.copytree(start, home)
        monkeypatch.chdir(home)
        monkeypatch.setattr(log_store, "_conn", None)
        clock.set(EVENINGS[0], 10)
        if kind == "guest":
            assert _open_guest_book() == 0
        if kind == "member":
            PortfolioStore(user_id=OTHER).save(Portfolio(
                user_id=OTHER, cash_deployable=50_000.0, capital_in=100_000.0, autopilot=True,
                holdings=[_holding("OLD", "chemicals", 100), _holding("FALLS", "it_sector", 100),
                          _holding("G1", "fmcg", 100)]))
        for day in EVENINGS:
            session = nse_calendar.trading_days_ago(day, 1)
            clock.set(day, 16, 30)
            assert pipeline.run_post_review_pipeline(session)["status"] == "completed"
            _main_ran(day, session)
            clock.set(day, 18, 30)
            assert feed.run_event_feed("evening")["status"] == "ok"
            clock.set(day, 20)
            AutomobileScheduler()._scheduler.get_job(JOB).func()
            live.jobs.setdefault(kind, []).append(jo.load_job_outcomes()[JOB])
        clock.set(SATURDAY, 9)
        sold = shelf_mod.autopilot_sales()
        saturday = {
            "sold": sold, "not held": shelf_mod.no_longer_held(IDEAS),
            "dived again": [i.symbol for i in shelf_mod.ShelfStore().redive_due(SATURDAY, sold)],
            "events planned": feed.tracked_symbols()}
        return _files(), saturday
    live.jobs = {}
    yield live
    if log_store._conn is not None:
        log_store._conn.close()


def _open_guest_book() -> int:
    spec = importlib.util.spec_from_file_location("open_guest_book", SCRIPT)
    command = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(command)
    return command.main(["--apply"])


def _files() -> dict[str, bytes]:
    """Every file of the folder but the second account's own, the guest lane,
    the app's logs and call counts, and the accounts database's write log (it
    differs between two runs with no second book too: passwords are salted)."""
    skip = (f"data/portfolio/{OTHER}/", "data/guest/", "data/telemetry.db", "data/logs/",
            "data/users.db-")
    files = {p.as_posix(): p.read_bytes() for p in sorted(Path("data").rglob("*")) if p.is_file()}
    view = json.loads(files.pop("data/scheduler_job_outcomes.json"))
    view.pop(JOB)
    return {k: v for k, v in files.items() if not k.startswith(skip)} \
        | {"view": json.dumps(view, sort_keys=True).encode()}


def _differ(a: dict[str, bytes], b: dict[str, bytes]) -> set[str]:
    return {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}


def _trades(home: Path, user_id: str) -> list[tuple]:
    """(session, side, symbol) of every trade, the parked index fund's left out."""
    store = PortfolioStore(user_id=user_id, base_dir=str(home / "data" / "portfolio"))
    return [(t.date[-2:], t.side, t.symbol) for t in store.load_transactions()
            if t.symbol != parking.PARK_SYMBOL]


def test_four_days_with_a_guest_book_leave_the_main_books_files_as_they_are_without(days, tmp_path):
    """The guest trades, reviews and forecasts all week, and sells a stock the
    main book never held; every file outside its own folders is the same."""
    alone, saturday = days("alone")
    beside, saturday_beside = days("guest")
    assert _differ(alone, beside) == set()
    assert saturday_beside == saturday

    # What the main book did, and what Saturday's dives take from it.
    for home in ("alone", "guest"):
        assert _trades(tmp_path / home, MAIN) == [
            ("13", "SELL", "OLD"), ("13", "BUY", "TOP"), ("13", "BUY", "G1")]
    assert saturday["sold"] == {"OLD": EVENINGS[0]}
    assert saturday["not held"] == {"OLD", "FALLS", "G2", "G3"}
    assert saturday["dived again"] == ["OLD"]
    assert ("FALLS", "shelf") in saturday["events planned"]
    # The files compared hold the week: without them, equal would say nothing.
    assert {"data/managed_tickers.json", "data/events/runs.jsonl", "data/scores.db",
            "data/discovery/shelf.json", f"data/portfolio/{MAIN}/transactions.jsonl",
            f"data/portfolio/{MAIN}/value_history.jsonl",
            f"data/portfolio/{MAIN}/digests/2026-07-16.json"} <= alone.keys()

    # The guest was no bystander.
    assert _trades(tmp_path / "guest", OTHER) == [
        ("14", "DEPOSIT", "CASH"),
        ("13", "BUY", "TOP"), ("13", "BUY", "OLD"), ("13", "BUY", "G1"), ("13", "BUY", "FALLS"),
        ("13", "BUY", "G2"), ("14", "BUY", "G3"), ("16", "SELL", "FALLS")]
    assert [job["status"] for job in days.jobs["guest"]] == ["ok"] * 4
    done = [job["detail"] for job in days.jobs["guest"]]
    assert sorted(done[1]["forecasts"]["made"]) == ["FALLS", "G2", "OLD"]
    assert "OLD" in done[3]["reviewed"]
    lane = tmp_path / "guest" / "data" / "guest"
    assert (lane / "scores.db").exists() and (lane / "events" / "runs.jsonl").exists()
    assert (lane / "predictions" / "chemicals" / "OLD"
            / "OLD_2026-07_daily_feedback_log.json").exists()


def test_an_ordinary_member_with_the_same_stocks_does_change_them(days):
    """The control: the comparison above sees a second book that is not a
    guest's, in the managed list, the event plan and each of Saturday's inputs."""
    alone, saturday = days("alone")
    beside, saturday_beside = days("member")
    assert {"data/managed_tickers.json", "data/events/runs.jsonl"} <= _differ(alone, beside)
    assert [k for k in saturday if saturday[k] == saturday_beside[k]] == []
