"""FRESH-1 — scripts/ops/open_guest_book.py opens a second paper book, once.

The folder is laid out as production's is: an accounts database with the owner
and one member, the main book with a holding, and the member's folder with what
the morning brief and the weekly review leave in every account's folder. Only
the clock and the index provider are fixed. Every case runs the command itself
and reads its exit code, its words and the files on the disk.

Expected, worked by hand:
- no `--apply`, or any reason against it: not one file is added or changed;
- `--apply`: one DEPOSIT of 1,00,00,000 and the same cash and capital, the
  autopilot on, the main book's risk profile, the marker, and nothing else
  anywhere; the book then trades by the main book's switches;
- the baseline is both indexes' close of the session the first 20:00 run will
  value: the trading day before that run's day;
- neither the email nor the account's id is ever printed or logged.
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

import services.data.stores.atlas_store as atlas_store
import services.data.stores.user_store as user_store
from backend.shared.schemas.portfolio import (
    AdviceRecord, Holding, Portfolio, TransactionRecord, WatchlistItem)
from core.audit import benchmark
from core.config import settings
from core.intelligence.rl import nse_calendar
from core.portfolio import books, deployment, parking
from core.portfolio.reconcile import reconcile
from core.portfolio.store import PortfolioStore

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "open_guest_book.py"
IST = timezone(timedelta(hours=5, minutes=30))
MAIN, EMAIL, CRORE = "primary", "guest@example.invalid", 10_000_000.0
TUE, MON, FRI = date(2026, 7, 14), date(2026, 7, 13), date(2026, 7, 10)
CLOSES = {"^NSEI": 25_111.5, "^BSESN": 82_222.25}


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)


class Disk:
    """The folder, the command, and what the outside answers."""

    def __init__(self, root: Path, monkeypatch, capsys, caplog) -> None:
        self.root, self.patch, self._capsys, self._caplog = root, monkeypatch, capsys, caplog
        self.bars: dict[str, dict[date, float] | None] = {
            t: {FRI: close - 100, MON: close} for t, close in CLOSES.items()}
        self.asked: list[tuple] = []
        self.member = ""
        self.clock(_at(TUE, 10))

    def clock(self, now: datetime) -> None:
        self.patch.setattr(nse_calendar, "now_ist", lambda: now)

    def fetch(self, ticker, start, end):
        self.asked.append((ticker, start, end))
        bars = self.bars[ticker]
        return None if bars is None else {d: v for d, v in bars.items() if start <= d <= end}

    def folder(self, name: str = "") -> Path:
        return self.root / "data" / "portfolio" / (name or self.member)

    def book(self, **fields) -> None:
        """The member's portfolio.json, written by the app's own store."""
        store = PortfolioStore(user_id=self.member)
        store.save(Portfolio(user_id=self.member, **fields))

    def files(self) -> dict[str, bytes]:
        """Every file but SQLite's shared-memory index, which any reader touches."""
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in sorted(self.root.rglob("*"))
                if p.is_file() and not p.name.endswith("-shm")}

    def run(self, *args: str) -> tuple[int, str]:
        """(exit code, everything it said)."""
        spec = importlib.util.spec_from_file_location("open_guest_book", SCRIPT)
        command = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(command)
        self._caplog.clear()
        code = command.main(list(args))
        out, err = self._capsys.readouterr()
        said = out + err
        for secret in (EMAIL, self.member, "primary"):
            assert secret not in said + self._caplog.text
        return code, said

    def refused(self, *words: str) -> str:
        """Both ways of running it are refused and leave every file alone."""
        before = self.files()
        for args in ((), ("--apply",)):
            code, said = self.run(*args)
            assert code == 2, said
            for w in words:
                assert w in said
            assert self.files() == before
        return said


@pytest.fixture
def disk(tmp_path, monkeypatch, capsys, caplog):
    caplog.set_level("INFO")          # what the app prints and keeps (configure_logging)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ATLAS_ENABLED", "false")
    monkeypatch.setenv("GUEST_BOOK_EMAIL", EMAIL)
    for store, name in ((user_store, "users.db"), (atlas_store, "atlas.db")):
        monkeypatch.setattr(store, "_DB_PATH", tmp_path / "data" / name)
        monkeypatch.setattr(store, "_conn_holder", {"conn": None})
    for name, value in {
        "PORTFOLIO_DATA_DIR": str(tmp_path / "data" / "portfolio"),
        "PORTFOLIO_DEFAULT_USER_ID": MAIN, "AUTOPILOT_ENABLED": True,
        "AUTOPILOT_DEPLOY_IDLE_CASH": False, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX": False,
        "PORTFOLIO_OVERRIDES": {MAIN: {"deploy_idle_cash": True, "park_idle_cash_in_index": True}},
    }.items():
        monkeypatch.setattr(settings, name, value)
    disk = Disk(tmp_path, monkeypatch, capsys, caplog)
    monkeypatch.setattr(benchmark, "_fetch_index_bars", disk.fetch)

    user_store.create_user("o@example.invalid", "pw-for-tests-1", "O", role="owner", user_id=MAIN)
    disk.member = user_store.create_user(EMAIL, "pw-for-tests-1", "G")["user_id"]
    main = PortfolioStore(user_id=MAIN)
    main.save(Portfolio(user_id=MAIN, cash_deployable=5_000.0, capital_in=50_000.0, autopilot=True,
                        risk_profile="aggressive", holdings=[_holding()]))
    disk.book()
    for left in ("briefs/2026-07-13.json", "weekly/2026-07-11.json"):
        path = disk.folder() / left
        path.parent.mkdir()
        path.write_text("{}", encoding="utf-8")
    yield disk
    for store in (user_store, atlas_store):
        if store._conn_holder["conn"] is not None:
            store._conn_holder["conn"].close()


def _holding(sym: str = "MMM") -> Holding:
    return Holding(symbol=sym, sector="pharma", qty=10, avg_buy_price=100.0,
                   adj_avg_price=100.0, adj_qty=10, buy_date="2026-06-01")


# ---------------------------------------------------------------------------
# The dry run
# ---------------------------------------------------------------------------

def test_the_dry_run_says_what_it_would_do_and_writes_nothing(disk):
    before = disk.files()
    code, said = disk.run()
    assert code == 0
    assert disk.files() == before
    for words in ("member", "1,00,00,000", "2026-07-13", "25,111.50", "82,222.25",
                  "aggressive", "Dry run", "--apply"):
        assert words in said


def test_the_email_is_asked_for_when_the_environment_names_none(disk, monkeypatch):
    monkeypatch.delenv("GUEST_BOOK_EMAIL")
    monkeypatch.setattr("getpass.getpass", lambda prompt="": f"  {EMAIL.upper()} ")
    assert disk.run()[0] == 0

    def closed(prompt=""):
        raise EOFError
    monkeypatch.setattr("getpass.getpass", closed)
    disk.refused("no account named")


# ---------------------------------------------------------------------------
# --apply
# ---------------------------------------------------------------------------

def test_apply_opens_the_book_and_touches_nothing_else(disk):
    before = disk.files()
    code, said = disk.run("--apply")
    assert code == 0, said

    mine = f"data/portfolio/{disk.member}/"
    after = disk.files()
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    assert {p.removeprefix(mine) for p in changed} - {"portfolio.lock"} == {
        "guest_book.json", "portfolio.json", "transactions.jsonl",
        "archive/portfolio.dropped.jsonl"}

    store = PortfolioStore(user_id=disk.member)
    p = store.load()
    assert (p.cash_deployable, p.capital_in, p.autopilot, p.risk_profile) == (
        CRORE, CRORE, True, "aggressive")
    assert (p.holdings, p.watchlist, p.parked) == ([], [], None)
    (row,) = store.load_transactions()
    assert (row.date, row.symbol, row.side, row.qty, row.value) == (
        "2026-07-14", "CASH", "DEPOSIT", 0.0, CRORE)
    assert (row.cash_before, row.cash_after, row.source) == (0.0, CRORE, "manual")
    assert reconcile(store)["status"] == "clean"
    assert json.loads((disk.folder() / "guest_book.json").read_text(encoding="utf-8")) == {
        "opened": "2026-07-14T10:00:00+05:30", "capital": CRORE,
        "baseline": {"session": "2026-07-13", "nifty50": 25_111.5, "sensex": 82_222.25}}


def test_the_opened_book_trades_by_the_main_books_switches(disk):
    """The override names the main book alone, and both switches are off for
    everyone else: only the marker can turn them on here."""
    store = PortfolioStore(user_id=disk.member)
    assert not deployment.breadth(disk.member).deploy and not parking.switched_on(disk.member)
    assert disk.run("--apply")[0] == 0
    p = store.load()
    assert books.is_guest(disk.member)
    assert deployment.active(p) and parking.active(p)


def test_a_second_run_is_refused_and_changes_nothing(disk):
    assert disk.run("--apply")[0] == 0
    disk.refused("guest book already", "transactions.jsonl", "cash", "capital", "autopilot")


def test_an_account_with_no_portfolio_file_yet_can_be_opened(disk):
    (disk.folder() / "portfolio.json").unlink()
    assert disk.run()[0] == 0
    assert disk.run("--apply")[0] == 0
    assert PortfolioStore(user_id=disk.member).load().cash_deployable == CRORE


def test_a_write_that_fails_half_way_leaves_no_cash_and_the_next_run_names_it(disk, monkeypatch):
    def full(self, p):
        raise RuntimeError(f"Write failed for {disk.member}: disk full")
    with monkeypatch.context() as broken:
        broken.setattr(PortfolioStore, "save", full)
        code, said = disk.run("--apply")
    assert code == 1
    assert "guest_book.json" in said and "transactions.jsonl" in said
    p = PortfolioStore(user_id=disk.member).load()
    assert (p.cash_deployable, p.capital_in, p.autopilot) == (None, 0.0, False)
    disk.refused("guest book already", "transactions.jsonl")


def test_a_book_that_changes_before_the_lock_is_taken_is_refused(disk):
    """The checks run again inside the lock: here the account's owner turns
    cash accounting on while the index closes are being read."""
    def fetch(ticker, start, end):
        if ticker == "^BSESN":
            disk.book(cash_deployable=500.0)
        return disk.fetch(ticker, start, end)
    disk.patch.setattr(benchmark, "_fetch_index_bars", fetch)
    code, said = disk.run("--apply")
    assert code == 2 and "cash" in said
    assert not (disk.folder() / "guest_book.json").exists()
    assert not (disk.folder() / "transactions.jsonl").exists()
    assert PortfolioStore(user_id=disk.member).load().cash_deployable == 500.0


# ---------------------------------------------------------------------------
# What it refuses
# ---------------------------------------------------------------------------

def test_an_unknown_email_and_a_missing_database_are_refused(disk, monkeypatch):
    monkeypatch.setenv("GUEST_BOOK_EMAIL", "nobody@example.invalid")
    disk.refused("no account")
    monkeypatch.setattr(user_store, "_DB_PATH", disk.root / "elsewhere" / "users.db")
    disk.refused("no account")
    assert not (disk.root / "elsewhere").exists()


def test_the_main_books_account_is_refused(disk, monkeypatch):
    """By its id, whatever its role says."""
    monkeypatch.setenv("GUEST_BOOK_EMAIL", "o@example.invalid")
    disk.refused("main book's account")
    with closing(sqlite3.connect(user_store.db_path())) as db:
        db.execute("UPDATE users SET role='member' WHERE user_id=?", (MAIN,))
        db.commit()
    disk.refused("main book's account")


def test_an_owner_under_another_id_is_refused(disk, monkeypatch):
    user_store.create_user("o2@example.invalid", "pw-for-tests-1", "O2", role="owner")
    monkeypatch.setenv("GUEST_BOOK_EMAIL", "o2@example.invalid")
    disk.refused("main book")


@pytest.mark.parametrize("fields, word", [
    ({"cash_deployable": 0.0}, "cash"),
    ({"cash_deployable": 25.0}, "cash"),
    ({"capital_in": 1.0}, "capital"),
    ({"autopilot": True}, "autopilot"),
    ({"holdings": [_holding()]}, "1 holding"),
    ({"parked": _holding("NIFTYBEES")}, "parked"),
    ({"watchlist": [WatchlistItem(symbol="TCS", added="2026-07-01")]}, "watchlist"),
], ids=["cash-zero", "cash", "capital", "autopilot", "holding", "parked", "watchlist"])
def test_anything_in_the_portfolio_file_is_refused(disk, fields, word):
    disk.book(**fields)
    disk.refused(word)


def test_any_line_in_its_records_is_refused_and_every_reason_is_named(disk):
    store = PortfolioStore(user_id=disk.member)
    store.append_transaction(TransactionRecord(
        txn_id="t1", date="2026-07-01", ts="2026-07-01T10:00:00+00:00", user_id=disk.member,
        symbol="TCS", side="BUY", qty=1, price=1.0, value=1.0, cash_before=1.0, cash_after=0.0,
        holding_qty_after=1.0))
    disk.refused("transactions.jsonl")
    store.append_value_point({"date": "2026-07-01", "equity": 1.0})
    store.append_advice(AdviceRecord(date="2026-07-01", user_id=disk.member, symbol="TCS",
                                     verdict="HOLD", close=1.0, unrealised_pnl_pct=0.0,
                                     stop_pct=10.0))
    disk.refused("transactions.jsonl", "value_history.jsonl", "advice_ledger.jsonl")


def test_an_empty_record_file_is_no_reason(disk):
    (disk.folder() / "advice_ledger.jsonl").write_text("\n", encoding="utf-8")
    assert disk.run()[0] == 0


def test_an_unreadable_or_quarantined_portfolio_is_refused_and_not_moved(disk):
    path = disk.folder() / "portfolio.json"
    path.write_text("{not json", encoding="utf-8")
    disk.refused("portfolio.json cannot be read")
    path.rename(path.with_name("portfolio.json.corrupt-20260701T000000"))
    disk.refused("corrupt")


def test_an_account_the_scheduler_does_not_run_is_refused(disk, monkeypatch):
    """With Atlas on, the Atlas accounts are the ones the jobs run for."""
    monkeypatch.setenv("ATLAS_ENABLED", "true")
    disk.refused("scheduler")
    assert not (disk.root / "data" / "atlas.db").exists()
    users = disk.root / "data" / "users.db"
    assert atlas_store.mirror_user(MAIN, users_db=users)
    disk.refused("scheduler")
    assert atlas_store.mirror_user(disk.member, users_db=users)
    assert disk.run()[0] == 0
    assert disk.run("--apply")[0] == 0


@pytest.mark.parametrize("name, value", [
    ("AUTOPILOT_ENABLED", False),
    ("PORTFOLIO_OVERRIDES", {MAIN: {"park_idle_cash_in_index": True}}),
    ("PORTFOLIO_OVERRIDES", {MAIN: {"deploy_idle_cash": True}}),
], ids=["no-autopilot", "no-deploy", "no-parking"])
def test_a_main_book_whose_buying_rules_are_off_is_refused(disk, monkeypatch, name, value):
    """The book would be funded and would never buy."""
    monkeypatch.setattr(settings, name, value)
    disk.refused("buying rules")


def test_a_main_book_that_cannot_be_read_is_refused(disk):
    (disk.folder(MAIN) / "portfolio.json").write_text("[]", encoding="utf-8")
    disk.refused("the main book's portfolio.json cannot be read")
    (disk.folder(MAIN) / "portfolio.json").unlink()
    disk.refused("the main book has no portfolio.json")


# ---------------------------------------------------------------------------
# The baseline
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("now, session", [
    (_at(TUE, 3), MON),
    (_at(TUE, 10), MON),
    (_at(TUE, 19, 59), MON),
    (_at(TUE, 20), TUE),
    (_at(date(2026, 7, 11), 12), FRI),                    # a Saturday
    (_at(FRI, 21), FRI),
    (_at(date(2026, 7, 12), 21), FRI),                    # a Sunday evening
    (_at(MON, 10), FRI),
    (_at(date(2026, 9, 14), 10), date(2026, 9, 11)),      # a Monday holiday: the job still runs
    (_at(date(2026, 9, 14), 21), date(2026, 9, 11)),
], ids=["tue-03", "tue-10", "tue-1959", "tue-20", "sat", "fri-21", "sun-21", "mon-10", "holiday-10",
        "holiday-21"])
def test_the_baseline_is_the_session_the_first_evening_values(disk, now, session):
    from services.scheduler.python.scheduler import AutomobileScheduler
    first_run = AutomobileScheduler()._scheduler.get_job("guest_book_daily").trigger \
        .get_next_fire_time(None, now + timedelta(seconds=1))
    assert nse_calendar.trading_days_ago(first_run.date(), 1) == session, "the job's own clock"

    disk.clock(now)
    disk.bars = {t: {session - timedelta(days=1): 1.0, session: 200.0 + i,
                     session + timedelta(days=1): 9.0} for i, t in enumerate(CLOSES)}
    assert disk.run("--apply")[0] == 0
    marker = json.loads((disk.folder() / "guest_book.json").read_text(encoding="utf-8"))
    assert marker["baseline"] == {"session": session.isoformat(), "nifty50": 200.0, "sensex": 201.0}
    assert {t for t, _, _ in disk.asked} == set(CLOSES)


@pytest.mark.parametrize("bars", [None, {}, {FRI: 82_000.0}, {FRI: 82_000.0, MON: 0.0}],
                         ids=["no-answer", "empty", "older-only", "zero"])
def test_a_provider_without_the_sessions_own_close_is_refused(disk, bars):
    """An older close is never taken for the session's."""
    disk.bars["^BSESN"] = bars
    said = disk.refused("Sensex", "2026-07-13")
    assert "Nifty 50 close" not in said
