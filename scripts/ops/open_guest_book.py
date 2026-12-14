"""Open the guest book (FRESH-1): a second paper portfolio of Rs 1,00,00,000 on
an account that exists and has never traded.

    GUEST_BOOK_EMAIL  the account's email; asked for when it is not set

    python scripts/ops/open_guest_book.py            say what it would do, write nothing
    python scripts/ops/open_guest_book.py --apply    open the book

Run it from the app's folder (/app in the container). It writes three files in
the account's own portfolio folder, in this order: the marker that makes it a
guest book (core/portfolio/books.py), one DEPOSIT row, and the cash with the
autopilot on and the main book's risk profile. The job `guest_book_daily`
trades it from its next run, by the main book's switches.

It refuses an account that is the main book's, that the scheduler does not run
or that has anything in its book, and names every reason. A watchlist counts: a
guest's own watched stocks leave the shared reviews. Morning briefs and weekly
reviews do not: those jobs save one for every account.

The marker records the baseline: the Nifty 50 and Sensex closes of the session
the book's first evening will value. Each must be that session's own close; an
older one is refused, not taken.

Exit code: 0 done (or the dry run found nothing against it), 1 a write failed
and the book is not open, 2 refused and nothing written. Neither the email nor
the account's id is printed. A dry run writes nothing about any account; like
every process of the app it keeps a console log (data/logs/console) and counts
its two index reads (data/telemetry.db).
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sqlite3
import sys
from contextlib import closing
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

# Repo root + src/ on sys.path (mirrors pyproject pythonpath = [".", "src"])
_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from backend.shared.schemas.portfolio import Portfolio, TransactionRecord  # noqa: E402
from core.audit import benchmark                                           # noqa: E402
from core.config import settings                                           # noqa: E402
from core.intelligence.rl import nse_calendar                              # noqa: E402
from core.portfolio import books, deployment, parking                      # noqa: E402
from core.portfolio.autopilot import make_txn_id                           # noqa: E402
from core.portfolio.store import PortfolioStore, active_user_ids           # noqa: E402
from core.utils.atomic_io import atomic_write_text                         # noqa: E402
from services.data.stores import atlas_store, user_store                   # noqa: E402

CAPITAL, CAPITAL_WORDS = 10_000_000.0, "Rs 1,00,00,000"
JOB_AT = time(20, 0)          # guest_book_daily, Monday to Friday, IST
INDEXES = {"nifty50": ("Nifty 50", "^NSEI"), "sensex": ("Sensex", "^BSESN")}
RECORDS = ("transactions.jsonl", "value_history.jsonl", "advice_ledger.jsonl")
OK, FAILED, REFUSED = 0, 1, 2


class Refused(Exception):
    """Every reason this account's book is not opened, none naming a user."""

    def __init__(self, *reasons: str) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons


def _rows(db: Path, sql: str, *args: str) -> list[tuple]:
    """One read of a database of the app's. The stores' own connections create
    the file and its tables when they are missing; this one cannot."""
    if not db.exists():
        return []
    with closing(sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=5)) as conn:
        return conn.execute(sql, args).fetchall()


def find_account() -> tuple[str, str, str]:
    """(user id, role, the day it was made) of the named account."""
    try:
        email = os.environ.get("GUEST_BOOK_EMAIL") or getpass.getpass("The account's email: ")
    except EOFError:
        email = ""
    email = email.strip().lower()             # as user_store.create_user keeps it
    if not email:
        raise Refused("no account named: set GUEST_BOOK_EMAIL")
    try:
        found = _rows(user_store.db_path(),
                      "SELECT user_id, role, created_at FROM users WHERE email=?", email)
    except sqlite3.Error as exc:
        raise Refused(f"the accounts cannot be read ({type(exc).__name__})") from exc
    if not found:
        raise Refused("no account has that email")
    user_id, role, created = found[0]
    if user_id == settings.PORTFOLIO_DEFAULT_USER_ID or role == "owner":
        raise Refused("that is the main book's account")
    return user_id, role, str(created)[:10]


def _folder(user_id: str) -> Path:
    return Path(settings.PORTFOLIO_DATA_DIR) / user_id


def _read_book(user_id: str) -> Portfolio | None:
    """portfolio.json as it lies, None when there is none. Not the store's
    load(), which renames a file it cannot read."""
    path = _folder(user_id) / "portfolio.json"
    if not path.exists():
        return None
    try:
        return Portfolio(**json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError(f"portfolio.json cannot be read ({type(exc).__name__})") from exc


def _in_the_book(p: Portfolio) -> list[str]:
    return [words for words, found in (
        (f"it has {len(p.holdings)} holding(s)", p.holdings),
        ("it has money parked in the index", p.parked is not None),
        (f"it has a watchlist of {len(p.watchlist)}", p.watchlist),
        ("its cash is set", p.cash_deployable is not None),
        ("its capital is set", p.capital_in),
        ("its autopilot is on", p.autopilot),
    ) if found]


def _in_the_records(user_id: str) -> list[str]:
    why = []
    for name in RECORDS:
        path = _folder(user_id) / name
        try:
            if path.exists() and path.read_bytes().strip():
                why.append(f"{name} has rows")
        except OSError as exc:
            why.append(f"{name} cannot be read ({type(exc).__name__})")
    return why


def _not_run(user_id: str) -> list[str]:
    """With Atlas on, the jobs run for its accounts only (active_user_ids)."""
    if not atlas_store.enabled():
        return []
    try:
        known = _rows(atlas_store._DB_PATH, "SELECT 1 FROM users WHERE user_id=?", user_id)
    except sqlite3.Error as exc:
        return [f"the scheduler's accounts cannot be read ({type(exc).__name__})"]
    return [] if known else ["the scheduler does not run this account: it is not in atlas.db"]


def reasons_against(user_id: str) -> list[str]:
    """Why this account's book may not be opened; [] when it may."""
    why = _not_run(user_id)
    if books.is_guest(user_id):
        why.append(f"it is a guest book already ({books.MARKER})")
    if any(_folder(user_id).glob("portfolio.json.corrupt-*")):
        why.append("a corrupt portfolio.json was set aside in its folder")
    try:
        why += _in_the_book(_read_book(user_id) or Portfolio(user_id=user_id))
    except ValueError as exc:
        why.append(f"its {exc}")
    why += _in_the_records(user_id)

    main = settings.PORTFOLIO_DEFAULT_USER_ID
    try:
        if _read_book(main) is None:
            why.append("the main book has no portfolio.json")
    except ValueError as exc:
        why.append(f"the main book's {exc}")
    if not (settings.AUTOPILOT_ENABLED and deployment.breadth(main).deploy
            and parking.switched_on(main)):
        why.append("the main book's buying rules are off: this book would never buy")
    return why


def first_session(now: datetime) -> date:
    """The session the book's first evening values: the trading day before the
    job's next run. The job runs on a weekday holiday too; a weekend day needs
    no step to its Monday, the trading day before both is the same."""
    run = now.date() + timedelta(days=int(now.time() >= JOB_AT))
    return nse_calendar.trading_days_ago(run, 1)


def read_baseline(session: date) -> dict:
    """Both indexes' close of `session` itself. `BenchmarkSeries.close_on`
    answers an older bar without saying so, so the bars are read here."""
    closes, why = {}, []
    for key, (name, ticker) in INDEXES.items():
        bars = benchmark._fetch_index_bars(ticker, session - timedelta(days=7), session) or {}
        closes[key] = bars.get(session)
        if not closes[key] or closes[key] <= 0:
            why.append(f"no {name} close for {session} from the provider")
    if why:
        raise Refused(*why)
    return {"session": session.isoformat(), **closes}


def open_book(user_id: str, baseline: dict, now: datetime) -> None:
    """Write the marker, the row, then the cash: whatever stops it half way
    leaves a book with no cash, which no run trades, and a next run refuses."""
    store = PortfolioStore(user_id=user_id)
    with store.locked():
        why = reasons_against(user_id)        # again: the app may have written since
        if why:
            raise Refused(*why)
        main = _read_book(settings.PORTFOLIO_DEFAULT_USER_ID)
        atomic_write_text(books.marker_path(user_id), json.dumps(
            {"opened": now.isoformat(timespec="seconds"), "capital": CAPITAL,
             "baseline": baseline}, indent=2))
        day, ref = now.date().isoformat(), f"deposit|{CAPITAL:.2f}|guest book opened"
        store.append_transaction(TransactionRecord(
            txn_id=make_txn_id(user_id, day, "CASH", "DEPOSIT", ref), date=day,
            ts=now.astimezone(timezone.utc).isoformat(), user_id=user_id, symbol="CASH",
            side="DEPOSIT", qty=0.0, price=0.0, value=CAPITAL, cash_before=0.0,
            cash_after=CAPITAL, holding_qty_after=0.0, source="manual", advice_ref=ref,
            note="paper capital added: guest book opened"))
        p = store.load()
        p.cash_deployable = p.capital_in = CAPITAL
        p.autopilot, p.risk_profile = True, main.risk_profile
        store.save(p)


def not_ready(user_id: str) -> list[str]:
    """What is missing for tonight's job to trade the opened book."""
    p = PortfolioStore(user_id=user_id).load()
    return [words for words, ready in (
        ("the scheduler does not list it", user_id in active_user_ids()),
        ("it is not a guest book", books.is_guest(user_id)),
        ("it would not buy", deployment.active(p)),
        ("it would not park its cash", parking.active(p)),
    ) if not ready]


def run(apply: bool) -> int:
    now = nse_calendar.now_ist()
    user_id, role, made = find_account()
    print(f"The named account: {role}, made {made}.")
    why, baseline = reasons_against(user_id), {}
    try:
        baseline = read_baseline(first_session(now))
    except Refused as exc:
        why += exc.reasons
    if why:
        raise Refused(*why)
    main = _read_book(settings.PORTFOLIO_DEFAULT_USER_ID)
    print(f"Its book is empty. To open it: one deposit of {CAPITAL_WORDS} dated {now.date()}, "
          f"the autopilot on, risk profile {main.risk_profile} (the main book's).\n"
          f"Baseline, session {baseline['session']}: "
          + ", ".join(f"{name} {baseline[key]:,.2f}" for key, (name, _) in INDEXES.items()) + ".")
    if not apply:
        print("Dry run: nothing written. Run it again with --apply to open the book.")
        return OK
    try:
        open_book(user_id, baseline, now)
    except (OSError, RuntimeError) as exc:    # the words could hold the account's folder
        left = [n for n in (books.MARKER, "transactions.jsonl") if (_folder(user_id) / n).exists()]
        print(f"FAILED ({type(exc).__name__}): the book is not open and holds no cash. Left in its "
              f"folder: {', '.join(left) or 'nothing'}; remove them before the next try.",
              file=sys.stderr)
        return FAILED
    missing = not_ready(user_id)
    if missing:
        print(f"Written, but it will not trade: {'; '.join(missing)}.", file=sys.stderr)
        return FAILED
    print("Opened. guest_book_daily trades it from its next run (20:00 IST, Monday to Friday).")
    return OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Open the guest book (FRESH-1).")
    parser.add_argument("--apply", action="store_true",
                        help="write it (without this, a dry run)")
    args = parser.parse_args(argv)
    try:
        return run(args.apply)
    except Refused as exc:
        print("REFUSED, nothing written:", *(f"- {r}" for r in exc.reasons), sep="\n",
              file=sys.stderr)
        return REFUSED


if __name__ == "__main__":
    raise SystemExit(main())
