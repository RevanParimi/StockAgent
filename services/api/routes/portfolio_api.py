"""
services/api/routes/portfolio_api.py
=====================================
Compass Phase A — virtual portfolio + advisor REST surface.

Endpoints (identity comes from the bearer session (M0); AUTH_REQUIRED=false
maps anonymous to the owner)
---------------------------------------------------------------------
GET    /portfolio                      Holdings + watchlist, marked to market
POST   /portfolio/holdings             Add virtual buy (priced at real NSE close)
DELETE /portfolio/holdings/{symbol}
POST   /portfolio/watchlist
DELETE /portfolio/watchlist/{symbol}
POST   /portfolio/import-csv           Raw CSV body: symbol,sector,qty,avg_buy_price,buy_date
GET    /portfolio/advice               Advice-ledger tail
GET    /portfolio/digest/latest
GET    /portfolio/scorecard            Weekly results scorecard rows (own rows only)
GET    /portfolio/record               The record on one page (own account, read only)
POST   /portfolio/run-advisor          Manual pipeline trigger (202, background)
POST   /portfolio/deposit              Add paper capital: one dated DEPOSIT (owner only)

Authentication (M0.1): bearer session on all user routes; run-advisor and
deposit are owner-or-machine (require_owner) — browsers never need
X-Scheduler-Key.
USER DECISION 2026-07-06: hard lockdown deferred while portfolio is virtual.
All output is research/analysis, never "advice". No auto-trading, ever.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable

from fastapi import (APIRouter, BackgroundTasks, Depends, HTTPException,
                     Query, Request)
from pydantic import BaseModel, Field

from core.ops.background_owner import manual_run
from core.config import settings
from services.api import behind
from services.api.auth import get_current_user, require_owner
from backend.sectors.registry import SectorRegistry
from backend.shared.schemas.portfolio import Holding, TransactionRecord, WatchlistItem
from core.portfolio import (books, buys_view, compare_view, corp_actions, costs, explain, parking,
                            period_view, record_page, results, sizing)
from core.portfolio.autopilot import make_txn_id
from core.portfolio.identity_reconcile import applied_moves
from core.portfolio.pipeline import run_post_review_pipeline
from core.portfolio.pricing import PriceUnavailableError, close_on, session_close
from core.portfolio.promotion import demote_symbol, is_valid_sector, promote_symbol
from core.portfolio.store import PortfolioStore, bought_as, import_csv
from core.intelligence.rl.workflows.daily_review import SessionClose
from core.utils.atomic_io import atomic_write_text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/portfolio", tags=["Portfolio"])

# The value chart's ranges, in value points (one per review day). The screen
# slices its chart by these and shows the server's figures for each.
RANGE_POINTS = {"1W": 5, "1M": 22, "3M": 66, "6M": 132, "1Y": 252,
                "All": 1_000_000}      # PORT-UI-2: from the first valuation
HISTORY_SHOWN = 400          # value points sent for the chart


def _store(user_id: str | None) -> PortfolioStore:
    try:
        return PortfolioStore(user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


def _explanations(user_id: str, store: PortfolioStore) -> dict[str, dict]:
    """PR-007: this user's stored plain words, from their own folder only.
    None with `advisor.plain_reasons` off (the rollback), and unreadable words
    never fail a page: the screen then shows the audit text."""
    if not settings.ADVISOR_PLAIN_REASONS:
        return {}
    try:
        return explain.ExplanationStore(user_id, str(store._dir.parent)).load()
    except Exception as exc:
        logger.warning("[portfolio_api] explanations unread for a user: %s", exc)
        return {}


def _promote(user_id: str, symbol: str, sector: str, origin: str) -> dict:
    """The managed list follows a user's edit; a guest book's leaves it alone
    (FRESH-1)."""
    if books.is_guest(user_id):
        return {**books.NOT_MANAGED, "symbol": symbol}
    return promote_symbol(symbol, sector, origin=origin)


def _demote(user_id: str, symbol: str) -> bool:
    return False if books.is_guest(user_id) else demote_symbol(symbol)


def _resolve_sector(symbol: str, sector: str | None) -> str:
    """Explicit sector wins; otherwise the registry maps the symbol."""
    return SectorRegistry.key_for(symbol, sector)


class HoldingIn(BaseModel):
    symbol: str
    sector: str | None = None          # omitted -> SectorRegistry.resolve(symbol)
    qty: float
    buy_date: str                      # ISO date
    price: float | None = None         # omitted -> real NSE close on buy_date


class WatchlistIn(BaseModel):
    symbol: str
    sector: str | None = None          # omitted -> SectorRegistry.resolve(symbol)
    reason: str = ""


class DepositIn(BaseModel):
    amount: float = Field(gt=0, le=1e9)    # rupees
    reference: str = Field(min_length=1, max_length=80)   # the owner's label for it


# -- Marking holdings (FIX: the Portfolio screen took minutes to load) ---------------
# One close per symbol and session, shared by every request, so a screen open does not
# refetch what the last one just read. A bar that is the session itself is final for it;
# an older bar carried forward, or a failed fetch, is asked again after a short wait.
_MARK_STALE_TTL_S = 300.0
_MARK_FAIL_TTL_S = 60.0
_MARK_SETTLES_IST = (18, 0)     # a bar dated today is provisional until then (NSE's close lands late)
_MARK_MAX_PARALLEL = 4          # fetches in flight at once, per request
_MARK_CACHE_MAX = 512
_mark_cache: dict[tuple[str, date], tuple[float, object, bool]] = {}   # key -> (stored at, quote|None, final)
_mark_locks: dict[tuple[str, date], threading.Lock] = {}
_mark_guard = threading.Lock()


def _reset_mark_cache() -> None:
    with _mark_guard:
        _mark_cache.clear()
        _mark_locks.clear()


# B-285: a close that has SETTLED never changes, so it also lives on disk and a restart
# (every push redeploys) does not download one close per holding on the first open.
_SETTLED_FILE = "settled_closes.json"
_SETTLED_SESSIONS_KEPT = 5       # newest sessions kept in the file; older ones are dropped
_settled_lock = threading.Lock()


def _settled_path() -> Path:
    return Path(settings.PORTFOLIO_DATA_DIR) / _SETTLED_FILE


@contextlib.contextmanager
def _settled_file_lock():
    """An exclusive lock across the app's worker processes (the thread lock reaches only
    one). Where file locks are unavailable it does nothing; if the lock call itself fails the save is skipped (a close not kept is only fetched again)."""
    try:
        import fcntl
        path = _settled_path().with_suffix(".lock")
        path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(path, "a")
    except (ImportError, OSError):
        yield
        return
    try:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield
    finally:
        fh.close()               # closing releases the lock


def _settled_read() -> dict:
    """{"SYMBOL|YYYY-MM-DD": [close, bar_date, source]}; {} when absent or damaged."""
    try:
        data = json.loads(_settled_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _settled_load(key: tuple[str, date]):
    """The settled close kept on disk for `key`, or None (never trusts a bad row)."""
    row = _settled_read().get(f"{key[0]}|{key[1].isoformat()}")
    try:
        close, bar_date, source = row
        if not isinstance(close, (int, float)) or isinstance(close, bool) or close <= 0:
            return None
        if date.fromisoformat(bar_date) != key[1]:
            return None
        return SessionClose(float(close), key[1], str(source))
    except (TypeError, ValueError):
        return None


def _settled_save(key: tuple[str, date], quote) -> None:
    """Keep a FINAL close (its bar is the session, fetched after it settled)."""
    try:
        with _settled_lock, _settled_file_lock():
            data = _settled_read()
            data[f"{key[0]}|{key[1].isoformat()}"] = [quote.close, key[1].isoformat(), quote.source]
            keep = sorted({k.split("|", 1)[1] for k in data})[-_SETTLED_SESSIONS_KEPT:]
            data = {k: v for k, v in data.items() if k.split("|", 1)[1] in keep}
            atomic_write_text(_settled_path(), json.dumps(data, sort_keys=True))
    except Exception as exc:           # the disk copy is a speed-up, never a reason to fail an open
        logger.warning("[portfolio_api] settled close not saved for %s: %s", key[0], exc)


def _is_final(quote, session: date, at=None) -> bool:
    """Judged when the bar is FETCHED, never when it is read: a bar that IS the session,
    fetched once that session's close has settled (after 18:00 IST on the day itself;
    the provider's bar can hold the last trade, not NSE's official close, for a while
    after 15:30; at any time on a later day)."""
    if quote is None or quote.bar_date != session:
        return False
    from core.intelligence.rl.nse_calendar import now_ist
    now = at or now_ist()          # `at`: when the fetch STARTED
    return session < now.date() or (now.hour, now.minute) >= _MARK_SETTLES_IST


def _mark_cached(key: tuple[str, date]):
    """(hit, quote) for a live entry; hit False when absent or past its wait."""
    entry = _mark_cache.get(key)
    if entry is None:
        return False, None
    stored_at, quote, final = entry
    if final:
        return True, quote
    ttl = _MARK_FAIL_TTL_S if quote is None else _MARK_STALE_TTL_S
    return (time.monotonic() - stored_at < ttl), quote


def _store_mark(key: tuple[str, date], quote, final: bool = False) -> None:
    with _mark_guard:
        if len(_mark_cache) >= _MARK_CACHE_MAX:
            for k in [k for k in _mark_cache if k[1] != key[1]]:
                _mark_cache.pop(k, None)
                _mark_locks.pop(k, None)
            if len(_mark_cache) >= _MARK_CACHE_MAX:
                _mark_cache.clear()
                _mark_locks.clear()
        _mark_cache[key] = (time.monotonic(), quote, final)


def _marked_close(symbol: str, session: date):
    """The close of `symbol` at settled session `session` (SessionClose), cached.
    Raises what `session_close` raises when there is none. When a refetch fails and an
    earlier close is known, that close (with its own date) is kept rather than none."""
    key = (symbol.upper(), session)
    hit, quote = _mark_cached(key)
    if not hit:
        with _mark_guard:
            lock = _mark_locks.setdefault(key, threading.Lock())
        with lock:                      # one fetch per key; a second request waits for it
            hit, quote = _mark_cached(key)
            if not hit:
                kept = _settled_load(key)
                if kept is not None:    # settled on an earlier run of the app: no download
                    _store_mark(key, kept, True)
                    return kept
                known = quote           # the expired entry's quote: None, or an older bar
                from core.intelligence.rl.nse_calendar import now_ist
                started = now_ist()     # a fetch begun before 18:00 is provisional, however long it takes
                try:
                    fresh, _s = session_close(symbol, session)
                except Exception:
                    _store_mark(key, known)          # a recent miss is not hammered
                    if known is None:
                        raise
                    return known
                final = _is_final(fresh, session, started)
                _store_mark(key, fresh, final)
                if final:
                    _settled_save(key, fresh)
                return fresh
    if quote is None:
        raise PriceUnavailableError(f"No close for {symbol} at session {session} (recent miss)")
    return quote


class CloseNotOutError(PriceUnavailableError):
    """FIX-086: the close a hand trade books is still to come; the text says when."""


def _daily_file_in(session: date) -> bool:
    """Whether NSE's list of everything traded that session (the 19:00 IST sync) is on disk
    and can be read. Never raises; a missing folder is not created."""
    folder = Path(settings.DISCOVERY_BHAVCOPY_DIR)
    if not folder.is_dir():
        return False
    from services.data.stores.eod_store import EodStore
    day = EodStore(str(folder)).load_day(session)
    return day is not None and not day.empty


def _newest_close(symbol: str, session: date) -> tuple[SessionClose, date]:
    """FIX-086: `session_close` of `session`, the newest one that has closed, or
    CloseNotOutError. NSE lists a day's close hours after 15:30 and until then answers with
    the day before's, which wins over Yahoo's when they are more than 1% apart. Such an older
    close (or an undated one) is the stock's last price only when the day's own file is in:
    the fetcher reads it first, so the stock did not trade that day.

    Example: closed at 1,000 on Thursday and 900 on Friday. Friday 16:00: refused, where
    1,000 was booked. 19:10, the file is in: 900."""
    listed = _daily_file_in(session)     # before the ask: a file that lands during it corrected nothing
    quote, asked = session_close(symbol, session)
    if quote.bar_date != session and not listed:
        raise CloseNotOutError(f"NSE's closing price of {session} is not in yet. It usually "
                               "comes by 19:00 IST on the day; try again later.")
    return quote, asked


def _sale_close(symbol: str) -> tuple[SessionClose, date]:
    """FIX-086: the close a sale by hand books now: the newest session's. None is asked for
    between 09:00 and 15:30 on a trading day, when that is the day before's."""
    from core.intelligence.rl.nse_calendar import market_session
    market = market_session()
    if market["state"] in ("PRE_OPEN", "OPEN"):
        raise CloseNotOutError("a sale books the day's closing price, which is struck at "
                               "15:30 IST. Try again after that.")
    return _newest_close(symbol, market["last_close_day"])


def _entry_close(symbol: str, on: date) -> float:
    """FIX-086: the close an add without a price books: that of the buy date's session, a
    weekend or a holiday walking back as in `close_on`, once it has closed."""
    from core.intelligence.rl.nse_calendar import market_session, now_ist, session_close_at
    now = now_ist()
    session = market_session(session_close_at(on))["last_close_day"]
    try:
        if session_close_at(session) > now:
            raise CloseNotOutError(f"the closing price of {session} is struck at 15:30 IST "
                                   "that day. Try again after that.")
        if session == market_session(now)["last_close_day"]:
            return _newest_close(symbol, session)[0].close
    except CloseNotOutError as exc:
        raise CloseNotOutError(f"{symbol} was not added: {exc} Or type the buy "
                               "price.") from exc
    return close_on(symbol, on)          # its day's file may be gone: they are kept for a time


# FIX-079: how long a screen waits for NSE's list of bonuses, splits and dividends. The read
# goes on without it, so the next open has the answer.
_ACTIONS_WAIT_S = 4.0


async def _marks(symbols: list[str], session: date) -> dict[str, SessionClose]:
    """{symbol: its close at `session`}; a symbol with no price is left out."""
    gate = asyncio.Semaphore(_MARK_MAX_PARALLEL)
    quotes: dict[str, SessionClose] = {}

    async def _mark(symbol: str) -> None:
        try:
            async with gate:
                quotes[symbol] = await asyncio.to_thread(_marked_close, symbol, session)
        except Exception as exc:
            logger.warning("[portfolio_api] mark failed for %s: %s", symbol, exc)

    await asyncio.gather(*(_mark(s) for s in symbols))
    return quotes


async def _counted(p, quotes: dict[str, SessionClose], session: date) -> tuple:
    """FIX-079: (a copy of the book with each position's shares as its close
    counts them, the dividend rows not booked yet). The book as it is stored
    when no list answers in time. Writes nothing."""
    days = {symbol: quote.bar_date or session for symbol, quote in quotes.items()}
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(corp_actions.counted_at, p, days), _ACTIONS_WAIT_S)
    except asyncio.TimeoutError:
        logger.warning("[portfolio_api] NSE's corporate actions took over %.0f s; shares are "
                       "shown as stored", _ACTIONS_WAIT_S)
        return p, []


async def _marked_holdings(p, session: date) -> list[dict]:
    """Each holding as a dict with its last close at `session` (the close's own
    date beside it), its shares and average as that close counts them (FIX-079)
    and its P&L % on them; a holding with no price has None for all three."""
    quotes = await _marks([h.symbol for h in p.holdings], session)
    counted, _due = await _counted(p, quotes, session)
    return _holding_rows(counted, quotes)


def _holding_rows(counted, quotes: dict[str, SessionClose]) -> list[dict]:
    rows = []
    for h in counted.holdings:
        quote = quotes.get(h.symbol)
        rows.append({
            **h.model_dump(), "last_close": quote.close if quote else None,
            "last_close_date": quote.bar_date.isoformat() if quote and quote.bar_date else None,
            "pnl_pct": round(h.unrealised_pnl_pct(quote.close), 2) if quote else None})
    return rows


# -- FIX-101: the Portfolio screen opens from stored prices and never waits ------------------
_STORED_SESSIONS = 5             # how far back a stored close is looked for


def _day_closes(symbols: list[str], session: date) -> dict[str, float]:
    from services.data.fetchers.close_verifier import bhavcopy_session_closes
    return bhavcopy_session_closes(symbols, session)


def _sessions_back(session: date, count: int) -> list[date]:
    """`session` and the sessions before it, newest first."""
    from core.intelligence.rl.nse_calendar import trading_days_ago
    return [session] + [trading_days_ago(session, n) for n in range(1, count)]


def _on_hand(symbols: list[str], session: date) -> tuple[dict[str, SessionClose], list[str]]:
    """({symbol: the close of `session` or a recent answer for it}, the symbols that
    need a fetch). Reads memory, the settled file and the session's own day file;
    asks nobody."""
    quotes: dict[str, SessionClose] = {}
    rest: list[str] = []
    for symbol in symbols:
        key = (symbol.upper(), session)
        hit, quote = _mark_cached(key)
        if not hit:
            quote = _settled_load(key)
            if quote is not None:
                _store_mark(key, quote, True)
                hit = True
        if not hit:
            rest.append(symbol)
        elif quote is not None:
            quotes[symbol] = quote
    for symbol, close in _day_closes(rest, session).items():     # NSE's official close
        quotes[symbol] = SessionClose(close, session, "nse")
        _store_mark((symbol.upper(), session), quotes[symbol], True)
    return quotes, [s for s in rest if s not in quotes]


def _last_stored(symbols: list[str], upto: date) -> dict[str, SessionClose]:
    """{symbol: its newest close kept on this machine, dated `upto` or before}: from
    the settled file and the exchange's day files. Each carries its own date."""
    best: dict[str, SessionClose] = {}
    kept = _settled_read()
    for symbol in symbols:
        days = sorted((k.split("|", 1)[1] for k in kept if k.split("|", 1)[0] == symbol.upper()),
                      reverse=True)
        for day in days:
            if day <= upto.isoformat():
                quote = _settled_load((symbol.upper(), date.fromisoformat(day)))
                if quote is not None:
                    best[symbol] = quote
                    break
    for day in _sessions_back(upto, _STORED_SESSIONS):
        older = [s for s in symbols if s not in best or best[s].bar_date < day]
        for symbol, close in _day_closes(older, day).items():
            best[symbol] = SessionClose(close, day, "nse")
    return best


def _fetch_behind(p, missing: list[str], session: date) -> None:
    """What the open did not wait for: NSE's list of bonuses and splits, then each
    missing close. The list goes first, so that a new close is not shown before the
    shares it belongs to are known; a list slower than `_ACTIONS_WAIT_S` does not
    hold the closes back."""
    days = {h.symbol: session for h in p.holdings}
    reader = threading.Thread(target=corp_actions.counted_at, args=(p, days),
                              name="actions-behind", daemon=True)
    reader.start()
    reader.join(_ACTIONS_WAIT_S)

    def mark(symbol: str) -> None:
        try:
            _marked_close(symbol, session)
        except Exception as exc:
            logger.warning("[portfolio_api] mark failed for %s: %s", symbol, exc)

    if missing:
        with ThreadPoolExecutor(max_workers=_MARK_MAX_PARALLEL) as pool:
            list(pool.map(mark, missing))
    reader.join()


def _screen_holdings(p, session: date) -> tuple[list[dict], bool]:
    """(the holdings at the newest close on hand, whether a fetch is still going).
    Nothing here asks a provider: what is missing is fetched behind the page. A close
    older than the session is served under its own date, never as the session's."""
    from services.data.fetchers.corporate_action_list import read_short_of
    symbols = [h.symbol for h in p.holdings]
    if not symbols:
        return [], False
    _quotes, missing = _on_hand(symbols, session)
    work = f"marks:{p.user_id}:{session}:{','.join(missing)}"
    behind.run(work, lambda: _fetch_behind(p, missing, session))
    running = behind.busy(work)          # asked before the reads below, so no arrival is missed
    quotes, missing = _on_hand(symbols, session)          # what already came in
    stored = _last_stored([s for s in symbols
                           if s not in quotes or quotes[s].bar_date != session], session)
    for symbol in symbols:
        entry = _mark_cache.get((symbol.upper(), session))
        known = quotes.get(symbol) or (entry[1] if entry else None)
        older = stored.get(symbol)
        if older is not None and (known is None or known.bar_date is None
                                  or older.bar_date > known.bar_date):
            known = older
        if known is not None:
            quotes[symbol] = known
    # FIX-079: shares and price belong together. A close newer than the list of actions on
    # hand gives way, for this open, to a stored one the list answers for.
    days = [q.bar_date for q in quotes.values() if q.bar_date]
    short = read_short_of(max(days)) if days else None
    newer: list[str] = []
    if short is not None:
        newer = [s for s, q in quotes.items() if q.bar_date and q.bar_date > short]
        quotes.update(_last_stored(newer, short))
    counted, _due = corp_actions.counted_at(
        p, {s: q.bar_date or session for s, q in quotes.items()}, ask=False)
    return _holding_rows(counted, quotes), bool(missing or newer) and running


@router.get("", summary="Portfolio with mark-to-market P&L")
async def get_portfolio(
    user: dict = Depends(get_current_user),
) -> dict:
    from core.intelligence.rl.nse_calendar import market_session
    store = _store(user["user_id"])
    p = store.load()
    # The last SETTLED session, not today: while the market is open today's bar is not
    # final and a fetch for it missed, slept and fetched again (the 30 s load). The
    # bar's date is still shown beside the price (SA-051).
    session = market_session()["last_close_day"]
    # FIX-101: from stored prices; nothing here waits for a provider.
    holdings, refreshing = await asyncio.to_thread(_screen_holdings, p, session)
    return {
        "refreshing": refreshing,        # a newer price is being fetched: read again
        "user_id": p.user_id,
        "risk_profile": p.risk_profile,
        "holdings": holdings,
        # FLOOR-1: idle cash parked in the index; never one of the holdings.
        "parked": p.parked.model_dump() if p.parked is not None else None,
        "watchlist": [w.model_dump() for w in p.watchlist],
        "disclaimer": "Research/analysis output for the portfolio owner — not investment advice.",
    }


def store_held_closes() -> dict:
    """FIX-101: the evening job's step, after the day file and NSE's actions are in:
    keep the settled close of every held stock, of every account, so that no screen
    has to fetch it. A stock the day file holds costs no request.

    Returns {"session", "held", "stored", "unread"}."""
    from core.intelligence.rl.nse_calendar import market_session
    from core.portfolio.store import list_user_ids
    from services.data.fetchers.corporate_action_list import load_action_list, refresh_action_list

    session = market_session()["last_close_day"]
    held: dict[str, date | None] = {}          # symbol -> its first purchase in any account
    for user_id in list_user_ids():
        try:
            positions = parking.positions(PortfolioStore(user_id=user_id).load())
        except Exception as exc:
            logger.warning("[portfolio_api] a book could not be read for the evening closes: %s",
                           type(exc).__name__)
            continue
        for h in positions:
            symbol, bought = h.symbol.upper(), corp_actions._bought_on(h)
            first = held.get(symbol)
            held[symbol] = min(first, bought) if first and bought else (first or bought)
    day = _day_closes(list(held), session)
    stored, unread = 0, []
    for symbol in sorted(held):
        key = (symbol, session)
        try:
            if symbol in day:
                quote = SessionClose(day[symbol], session, "nse")
                _store_mark(key, quote, True)
                _settled_save(key, quote)
            else:                               # not in the day file: asked as a screen asks
                _marked_close(symbol, session)
        except Exception as exc:
            logger.warning("[portfolio_api] no settled close for %s: %s", symbol, exc)
        if _settled_load(key) is not None:
            stored += 1
        else:
            unread.append(symbol)
    # The list the price view keeps begins at the price store's first day; a purchase
    # older than that would have a screen ask NSE. A failed read leaves the list as it was.
    oldest = min((d for d in held.values() if d), default=None)
    listed = load_action_list()
    if oldest and listed and listed.covers_from > oldest.isoformat():
        refresh_action_list(first=oldest)
    return {"session": session.isoformat(), "held": len(held), "stored": stored,
            "unread": len(unread)}


@router.post("/holdings", summary="Add a virtual holding (mock money, real prices)")
async def add_holding(
    body: HoldingIn,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
) -> dict:
    symbol = body.symbol.strip().upper()
    sector = _resolve_sector(symbol, body.sector)
    if not is_valid_sector(sector):
        raise HTTPException(
            status_code=422,
            detail=(
                f"Invalid sector key '{body.sector}' — use a lowercase token like "
                f"'pharma' or 'banking_bfsi' (letters/digits/underscore)."
            ),
        )
    try:
        buy_date = date.fromisoformat(body.buy_date)
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid buy_date '{body.buy_date}'. Use ISO format: YYYY-MM-DD.",
        )
    if body.price is not None:
        price = body.price
    else:
        try:
            price = await asyncio.to_thread(_entry_close, symbol, buy_date)
        except PriceUnavailableError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
    holding = Holding(
        symbol=symbol, sector=sector, qty=body.qty, avg_buy_price=price,
        adj_avg_price=price, adj_qty=body.qty, buy_date=body.buy_date,
    )
    charges = costs.trade_costs("BUY", round(body.qty * price, 2))
    store = _store(user["user_id"])
    txn = None
    # One critical section for the whole read-modify-write (AUD-001/007).
    with store.locked():
        p = store.load()
        if symbol == parking.symbol_of(p) and parking.involved(p):
            # FLOOR-1: the autopilot parks idle cash in it; as a holding too, the
            # two would share one symbol in the ledger.
            raise HTTPException(status_code=422, detail=(
                f"{symbol} is the index fund this portfolio parks idle cash in; it cannot "
                "also be added as a holding."))
        opens = not any(h.symbol == symbol for h in p.holdings)   # PR-005: a new position
        # State-derived txn id: an identical same-day resubmit (client retry
        # after timeout) produces the same id and is skipped ENTIRELY — no
        # double holding merge, no double capital_in (AUD-007).
        ref = f"manual-add|{body.buy_date}|{body.qty:g}|{price:g}"
        tid = make_txn_id(store.user_id, body.buy_date, symbol, "BUY", ref)
        if p.cash_deployable is not None and any(
                t.txn_id == tid for t in store.load_transactions(limit=2000)):
            logger.info("[portfolio_api] duplicate manual add ignored: %s %s", symbol, ref)
            return {"holding": holding.model_dump(),
                    "promotion": {"status": "already_managed", "symbol": symbol},
                    "transaction": None, "duplicate": True}
        try:
            store.add_holding(holding)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        p = store.load()
        if p.cash_deployable is not None:
            value = round(holding.qty * price, 2)
            # Fresh money in: the shares and what buying them cost (SA-048).
            # No cash moves, so the charges are in capital_in, not cash.
            p.capital_in = round(p.capital_in + value + charges.total, 2)
            txn = TransactionRecord(
                txn_id=tid,
                date=body.buy_date, ts=datetime.now(timezone.utc).isoformat(),
                # FIX-077: in the holding's own shares, as holding_qty_after is.
                user_id=p.user_id, symbol=symbol, side="BUY", qty=holding.adj_qty,
                price=holding.adj_avg_price, value=value, cash_before=p.cash_deployable,
                cash_after=p.cash_deployable,
                holding_qty_after=next((h.adj_qty for h in p.holdings
                                        if h.symbol == symbol), body.qty),
                source="manual", note="manual add (fresh capital)" + bought_as(holding),
                costs=charges)
            store.append_transaction(txn)
            store.save(p)
    promotion = _promote(store.user_id, symbol, sector, origin="held")
    if opens and settings.ADVISOR_CASE_WRITE:
        # PR-005: the investment case, when an analysis or a shelf idea exists,
        # after the response (one reasoning-tier call); never fails the add.
        background_tasks.add_task(_write_manual_case, store, symbol, buy_date, price,
                                  p.risk_profile, sector)
    return {"holding": holding.model_dump(), "promotion": promotion,
            "transaction": (txn.model_dump() if txn else None)}


def _write_manual_case(store: PortfolioStore, symbol: str, buy_date: date, price: float,
                       risk_profile: str, sector: str) -> None:
    """PR-005: the case of a manual add that opened a position. Never raises."""
    from core.portfolio import cases
    try:
        from core.discovery.shelf import ShelfStore
        ideas = list(ShelfStore().load().ideas)
    except Exception as exc:
        logger.warning("[portfolio_api] shelf unread for the investment case: %s", exc)
        ideas = []
    case, why = cases.write_for_buy(
        store.user_id, symbol=symbol, opened_on=buy_date, entry_price=price, buy_path="manual",
        risk_profile=risk_profile, sector=sector, ideas=ideas,
        base_dir=str(store._dir.parent))
    if case is None:
        logger.info("[portfolio_api] no investment case for %s/%s: %s", store.user_id, symbol,
                    why)


@router.get("/cases", summary="The signed-in user's investment cases (PR-005)")
async def get_cases(
    symbol: str | None = Query(None, description="every version of this symbol's cases"),
    user: dict = Depends(get_current_user),
) -> dict:
    """The newest version of each of the user's cases, or with `symbol` every
    version of that symbol's, oldest first. Only the signed-in user's own."""
    from core.portfolio.cases import CaseStore
    owner = _store(user["user_id"])
    store = CaseStore(owner.user_id, str(owner._dir.parent))
    try:
        found = store.versions(symbol) if symbol else store.all_latest()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"cases": [c.model_dump() for c in found], "count": len(found)}


@router.delete("/holdings/{symbol}", summary="Remove a holding")
async def delete_holding(
    symbol: str,
    user: dict = Depends(get_current_user),
) -> dict:
    store = _store(user["user_id"])
    p = store.load()
    h = next((x for x in p.holdings if x.symbol == symbol.upper()), None)
    if h is None:
        raise HTTPException(status_code=404, detail=f"No holding {symbol.upper()}")
    txn = None
    if p.cash_deployable is not None:
        # Price BEFORE the lock (network call) — the critical section below
        # stays milliseconds wide (AUD-001/007).
        quote, by_code = None, {}
        try:
            quote, asked = await asyncio.to_thread(_sale_close, h.symbol)
        except CloseNotOutError as exc:     # waiting costs nothing; another day's price is for good
            raise HTTPException(status_code=409, detail=f"{h.symbol} was not removed: {exc}")
        except Exception as exc:
            logger.warning("[portfolio_api] sell price failed for %s, "
                           "falling back to adj_avg_price: %s", h.symbol, exc)
        if quote is not None:
            # FIX-079: a close from an ex-date on is a price of the new shares. When
            # nobody can say whether there is one, half the money could be lost for
            # good, and waiting loses nothing. (At cost, both counts are worth the same.)
            priced_on = quote.bar_date or asked
            by_code, unread = await asyncio.to_thread(corp_actions.rows_to_sell, h, priced_on)
            if unread:
                logger.warning("[portfolio_api] hand sale of %s refused: %s", h.symbol, unread)
                raise HTTPException(status_code=503, detail=(
                    f"{h.symbol} was not removed: NSE's list of bonuses, splits and dividends "
                    "could not be read, so the number of shares to sell is not known. Try again "
                    "in a few minutes."))
        # ONE atomic critical section: sell + cash credit + txn + single save
        # (AUD-007: the old 3-write sequence could crash after the holding was
        # removed but before the cash credit — money vanished, ledger silent).
        with store.locked():
            p = store.load()
            h = next((x for x in p.holdings if x.symbol == symbol.upper()), None)
            if h is None:   # deleted concurrently between check and lock
                raise HTTPException(status_code=404,
                                    detail=f"No holding {symbol.upper()}")
            due: list[TransactionRecord] = []
            if quote is not None:          # as the evening sync would, before the sale
                _n, due = corp_actions.book_actions(
                    p, h, corp_actions.pending_actions(h, by_code, priced_on), priced_on)
            # The cost is read here, beside the shares: a sync since the read above
            # changes both.
            price = quote.close if quote is not None else h.adj_avg_price
            qty = h.adj_qty
            cash_before = p.cash_deployable
            # Stamped like an autopilot sale, so the weekly scorecard can
            # count this round trip's result rather than report it unknown.
            cost_basis = round(h.adj_avg_price, 4)
            charges = costs.trade_costs("SELL", round(qty * price, 2))
            realized = h.sell(qty, price)
            p.holdings = [x for x in p.holdings if x.symbol != h.symbol]
            p.cash_deployable = round(p.cash_deployable + qty * price - charges.total, 2)
            today = date.today().isoformat()
            txn = TransactionRecord(
                txn_id=make_txn_id(p.user_id, today, h.symbol, "SELL",
                                   f"manual-delete|{today}|{qty:g}|{price:g}"),
                date=today, ts=datetime.now(timezone.utc).isoformat(),
                user_id=p.user_id, symbol=h.symbol, side="SELL", qty=qty, price=price,
                value=round(qty * price, 2), cash_before=cash_before,
                cash_after=p.cash_deployable, holding_qty_after=0.0,
                realized_pnl=realized, source="manual", note="manual delete",
                cost_basis=cost_basis, costs=charges,
                pnl_pct=(round(realized / (cost_basis * qty) * 100, 2)
                         if cost_basis > 0 and qty > 0 else None))
            recorded = {t.txn_id for t in store.load_transactions(limit=2000)}
            for row in (*due, txn):
                if row.txn_id not in recorded:
                    store.append_transaction(row)
            store.save(p)
    else:
        if not store.remove_holding(symbol):
            raise HTTPException(status_code=404, detail=f"No holding {symbol.upper()}")
    # FIX-032: demote_symbol asks every portfolio, this one included, whether
    # the stock is still held or on a user's own watchlist.
    demoted = _demote(store.user_id, symbol)
    return {"removed": symbol.upper(), "demoted": demoted,
            "transaction": (txn.model_dump() if txn else None)}


@router.post("/watchlist", summary="Add a watchlist symbol")
async def add_watchlist(
    body: WatchlistIn,
    user: dict = Depends(get_current_user),
) -> dict:
    symbol = body.symbol.strip().upper()
    sector = _resolve_sector(symbol, body.sector)
    if not is_valid_sector(sector):
        raise HTTPException(
            status_code=422,
            detail=(
                f"Invalid sector key '{body.sector}' — use a lowercase token like "
                f"'pharma' or 'banking_bfsi' (letters/digits/underscore)."
            ),
        )
    promotion = _promote(user["user_id"], symbol, sector, origin="watchlist")
    item = WatchlistItem(
        symbol=symbol, sector=sector, added=date.today().isoformat(),
        reason=body.reason, source="user",
    )
    _store(user["user_id"]).add_watchlist(item)
    return {"watchlist_item": item.model_dump(), "promotion": promotion}


@router.delete("/watchlist/{symbol}", summary="Remove a watchlist symbol")
async def delete_watchlist(
    symbol: str,
    user: dict = Depends(get_current_user),
) -> dict:
    store = _store(user["user_id"])
    if not store.remove_watchlist(symbol):
        raise HTTPException(status_code=404, detail=f"No watchlist entry {symbol.upper()}")
    # FIX-032: demote_symbol asks every portfolio, this one included.
    return {"removed": symbol.upper(), "demoted": _demote(store.user_id, symbol)}


@router.post("/import-csv", summary="Bulk import holdings from CSV text")
async def import_csv_endpoint(
    request: Request,
    user: dict = Depends(get_current_user),
) -> dict:
    _store(user["user_id"])  # validate the user's store before running the import
    text = (await request.body()).decode("utf-8", errors="replace")
    result = await asyncio.to_thread(
        import_csv, text, user_id=user["user_id"],
        price_lookup=lambda sym, d: _entry_close(sym, date.fromisoformat(d)),
    )
    # Promote successfully imported symbols (held origin).
    p = _store(user["user_id"]).load()
    for h in p.holdings:
        try:
            _promote(p.user_id, h.symbol, h.sector, origin="held")
        except Exception as exc:
            logger.warning("[portfolio_api] promotion failed for %s: %s", h.symbol, exc)
    return result


@router.get("/advice", summary="Advice-ledger tail")
async def get_advice(
    user: dict = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=500),
) -> dict:
    records = _store(user["user_id"]).load_advice(limit=limit)
    # DATA-4: what was running is the operator's, not a member's.
    return {"records": [r.model_dump(exclude={"versions"}) for r in records]}


@router.get("/digest/latest", summary="Latest EOD digest")
async def get_latest_digest(
    user: dict = Depends(get_current_user),
    format: str | None = Query(default=None, description="'text' → rendered text"),
) -> dict:
    store = _store(user["user_id"])
    digest = store.load_latest_digest()
    if digest is None:
        raise HTTPException(status_code=404, detail="No digest yet — run the advisor first.")
    # PR-007: the last review's buying in plain words, drafted when it ran.
    if not settings.ADVISOR_PLAIN_REASONS:     # the rollback: rows lose theirs too
        digest = dict(digest, holdings=[{k: v for k, v in row.items() if k != "plain"}
                                        for row in digest.get("holdings", [])])
    review = _explanations(user["user_id"], store).get(explain.review_key(str(digest.get("date"))))
    if review:
        digest = dict(digest, plain_review=explain.shown(review))
    if format == "text":
        from core.portfolio.digest_text import render_digest_text
        return {"date": digest.get("date"), "text": render_digest_text(digest)}
    return digest


@router.get("/transactions", summary="Transaction audit trail (newest first)")
async def get_transactions(
    user: dict = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=1000),
) -> dict:
    store = _store(user["user_id"])
    records = store.load_transactions(limit=limit)
    # A trade from before costs were charged shows its costs estimated, never
    # as none (SA-048); a dividend has none.
    rates = costs.cost_rates()
    out = []
    for r in reversed(records):
        row, c = r.model_dump(), costs.costs_of(r, rates)
        row["costs"] = c.model_dump() if c is not None else None
        out.append(row)
    # PR-007: each trade's plain words, drafted once when it was made.
    explain.attach_transactions(out, _explanations(user["user_id"], store))
    return {"transactions": out}


def _equity_shares(market_value, cash) -> tuple[float | None, float | None]:
    """(in stocks %, cash %) of total equity (the two together), to one
    decimal, adding to 100."""
    if cash is None or market_value is None or market_value + cash <= 0:
        return None, None
    cash_pct = round(cash / (market_value + cash) * 100.0, 1)
    return round(100.0 - cash_pct, 1), cash_pct


def _benchmark():
    """The Nifty series (a seam: tests answer it without the network)."""
    from core.audit.benchmark import BenchmarkSeries
    return BenchmarkSeries()


def _sensex():
    """The Sensex series, beside the Nifty (a seam, as above)."""
    from core.audit.benchmark import BenchmarkSeries
    return BenchmarkSeries("^BSESN")


def _stock_closes():
    """The NSE close an added holding is valued at (a seam, as above)."""
    return results.stock_close_fn()


def _nifty_comparison(points: list[dict], txns: list, *, holdings=None) -> dict:
    """results.portfolio_vs_nifty with one Nifty download for every value
    point's date. Never raises: a failure reads as unavailable.
    PORT-UI-2: with `holdings` it adds `period_view` (the yardstick, the
    decision-change markers and the before-vs-after rows), built from the same
    comparison and the same Nifty series; a failure there leaves it out."""
    try:
        days = sorted(d for d in (results._day(p.get("date")) for p in points) if d)
        series = _benchmark()
        if days:
            series.preload(days[0], days[-1])
        stock_close = _stock_closes()
        # The flows are valued once and shared by the comparison and the period view.
        flows = results.capital_flows(points, txns, stock_close)
        out = results.portfolio_vs_nifty(
            points, txns, close_on=series.close_on,
            stock_close_on=stock_close, ranges=RANGE_POINTS, flows=flows)
        if holdings is not None:
            lists, closes = period_view.stored_size_data()
            try:
                windows = dict(out.get("ranges", {}))
                out["period_view"] = period_view.build(
                    points, txns, results.closed_trades(parking.stock_trades(txns)),
                    windows, holdings=holdings, lists=lists, closes=closes,
                    close_on=series.close_on, stock_close_on=stock_close, flows=flows)
            except Exception as exc:
                logger.warning("[portfolio_api] period view failed (non-fatal): %s", exc)
            # PORT-UI-3: the screen's first answer: you, the Nifty 50, the Sensex and the
            # same-size companies, from the same deposits, one figure per period.
            try:
                sensex_close = None
                try:
                    sensex = _sensex()
                    if days:
                        sensex.preload(days[0], days[-1])
                    sensex_close = sensex.close_on
                except Exception as exc:
                    logger.warning("[portfolio_api] Sensex series not read (non-fatal): %s", exc)
                out["compare"] = compare_view.build(
                    points, flows, nifty_close_on=series.close_on, sensex_close_on=sensex_close,
                    holdings=holdings, lists=lists, closes=closes)
            except Exception as exc:
                logger.warning("[portfolio_api] comparison failed (non-fatal): %s", exc)
        return out
    except Exception as exc:
        logger.warning("[portfolio_api] Nifty comparison failed: %s", exc)
        return {"line": [], "ranges": {},
                "since_start": {"available": False, "reason": "could not be computed"}}


@router.get("/performance", summary="P&L summary + daily equity curve")
async def get_performance(
    user: dict = Depends(get_current_user),
) -> dict:
    store = _store(user["user_id"])
    p = store.load()
    # Every point and row: the deposits and closed trades span the account's
    # whole life (retention keeps each point where capital_in changed); the
    # chart gets the last HISTORY_SHOWN points.
    points = store.load_value_history(limit=1_000_000)
    txns = store.load_transactions(limit=1_000_000)
    history = points[-HISTORY_SHOWN:]
    realized = round(sum(t.realized_pnl for t in txns), 2)
    cash = p.cash_deployable
    parked = 0.0                                # FLOOR-1: part of market_value
    if history:
        last = history[-1]
        market_value, day_change_pct = last.get("market_value"), last.get("day_change_pct")
        as_of = last.get("date")                # AUD-008: what the figure refers to
        parked = float(last.get("parked") or 0.0)
    else:
        market_value, day_change_pct = None, None
        as_of = None
        if p.holdings:   # no history yet — live mark like GET /portfolio
            quotes: dict[str, SessionClose] = {}
            for h in parking.positions(p):
                try:
                    quote, asked = await asyncio.to_thread(session_close, h.symbol, date.today())
                    quotes[h.symbol] = quote._replace(bar_date=quote.bar_date or asked)
                except Exception as exc:
                    logger.warning("[portfolio_api] mark failed for %s, "
                                   "falling back to adj_avg_price: %s", h.symbol, exc)
            # FIX-079: the shares as these closes count them, a dividend due in the cash.
            p, _due = await _counted(p, quotes, date.today())
            cash = p.cash_deployable
            marks = {symbol: quote.close for symbol, quote in quotes.items()}
            if p.parked is not None:
                parked = sizing.marked_value(p.parked, marks)
            market_value = round(sizing.holdings_value(p, marks) + parked, 2)
            as_of = date.today().isoformat()
        elif p.cash_deployable is not None:
            # Cash accounting on, empty portfolio (transient state right
            # after opt-in): market value is zero — known, not unknown.
            market_value = 0.0
            as_of = date.today().isoformat()
    total_equity = round((market_value or 0.0) + (cash or 0.0), 2) \
        if market_value is not None else None
    total_pnl = round(total_equity - p.capital_in, 2) \
        if total_equity is not None and p.capital_in > 0 else None
    in_stocks_pct, cash_pct = _equity_shares(market_value, cash)
    parked_pct = None
    if parked > 0 and in_stocks_pct is not None:
        parked_pct = round(parked / (market_value + cash) * 100.0, 1)
        in_stocks_pct = round(in_stocks_pct - parked_pct, 1)
    # The comparison, the trade record, the costs and the tax estimate need
    # cash accounting: without it no deposit or sale is recorded.
    comparison = closed = paid = tax = None
    if cash is not None:
        # FLOOR-1: the index sleeve's trades are not the picks' record.
        closed = results.trade_stats(results.closed_trades(parking.stock_trades(txns)))
        moves = applied_moves(store)            # FIX-022: changed codes keep their lots
        paid = costs.cost_summary(txns, moves=moves)
        tax = costs.tax_estimate(txns, moves=moves)
        if points:
            comparison = await asyncio.to_thread(
                lambda: _nifty_comparison(points, txns, holdings=list(p.holdings)))
    # Charged costs are already out of cash, so out of total_pnl; adding them
    # back keeps unrealized P&L the open holdings' price gain (SA-048).
    charged = paid["costs"]["charged"] if paid else 0.0
    line = {pt["date"]: pt["nifty_value"] for pt in (comparison or {}).get("line", [])}
    return {
        "cash": cash,
        "capital_in": p.capital_in,
        "market_value": market_value,
        "total_equity": total_equity,
        "in_stocks_pct": in_stocks_pct,
        "cash_pct": cash_pct,
        "parked": round(parked, 2),
        "parked_pct": parked_pct,
        "realized_pnl": realized,      # before costs, as always; `realized` splits it
        "realized": (paid or {}).get("realized"),
        "costs": (paid or {}).get("costs"),
        "tax_estimate": tax,
        "unrealized_pnl": round(total_pnl - realized + charged, 2)
            if total_pnl is not None else None,
        "total_return_pct": round(total_pnl / p.capital_in * 100, 2)
            if total_pnl is not None else None,
        "day_change_pct": day_change_pct,
        "as_of": as_of,
        "autopilot": p.autopilot,
        "history": [{**pt, "nifty_value": line.get(pt.get("date"))} for pt in history],
        "benchmark": "Nifty 50",
        "vs_nifty": (comparison or {}).get("since_start")
            or {"available": False, "reason": "no valuation recorded yet"},
        "ranges": (comparison or {}).get("ranges", {}),
        "range_points": RANGE_POINTS,
        "period_view": (comparison or {}).get("period_view"),
        "compare": (comparison or {}).get("compare"),
        "closed_trades": closed,
    }


def _buys_nifty(first: date, last: date) -> Callable[[date], float]:
    """The Nifty closes the buys are compared with, from one download. A failure answers
    every day with an error, so each buy reads "no Nifty 50 price" rather than a figure."""
    try:
        series = _benchmark()
        series.preload(first, last)
        return series.close_on
    except Exception as exc:
        logger.warning("[portfolio_api] Nifty series not read for the buys (non-fatal): %s", exc)

        def unread(d: date) -> float:
            raise LookupError(f"no Nifty series for {d}")
        return unread


@router.get("/buys", summary="Every buy by month, against the Nifty 50 over the same days")
async def get_buys(
    user: dict = Depends(get_current_user),
) -> dict:
    """PORT-UI-4, read only: the signed-in user's own ledger and holdings."""
    from core.intelligence.rl.nse_calendar import market_session
    store = _store(user["user_id"])
    p = store.load()
    txns = store.load_transactions(limit=1_000_000)
    session = market_session()["last_close_day"]
    picks = [d for t in parking.stock_trades(txns)
             if t.side == "BUY" and t.source == "autopilot" and (d := results._day(t.date))]
    held = {h.symbol: float(h.adj_qty) for h in p.holdings}
    marks: dict = {}
    close_on_day: Callable[[date], float] = lambda d: 0.0
    if picks:
        quotes = await _marks(list(held), session)
        marks = {symbol: (quote.close, quote.bar_date) for symbol, quote in quotes.items()}
        # FIX-079: the shares as these closes count them, with the dividends due.
        counted, due = await _counted(p, quotes, session)
        held = {h.symbol: float(h.adj_qty) for h in counted.holdings}
        recorded = {t.txn_id for t in txns}
        txns = txns + [t for t in due if t.txn_id not in recorded]
        close_on_day = await asyncio.to_thread(_buys_nifty, min(picks), session)
    moves = applied_moves(store)
    return await asyncio.to_thread(
        lambda: buys_view.build(txns, holdings=held, marks=marks, as_of=session,
                                nifty_close_on=close_on_day, moves=moves))


def _asked_once(close_on: Callable[[str, date], float]) -> Callable[[str, date], float]:
    """`close_on` for one request: a close that cannot be found is not fetched again
    (each miss costs two downloads and a wait), and fails the same way."""
    seen: dict[tuple[str, date], tuple] = {}

    def lookup(symbol: str, on: date) -> float:
        if (symbol, on) not in seen:
            try:
                seen[symbol, on] = (close_on(symbol, on), None)
            except Exception as exc:
                logger.warning("[portfolio_api] no close for %s on %s (record): %s",
                               symbol, on, exc)
                seen[symbol, on] = (None, exc)
        value, failed = seen[symbol, on]
        if failed is not None:
            raise failed
        return value
    return lookup


def _record_of(store: PortfolioStore, portfolio, marked: list[dict]) -> dict:
    """PR-020: the record of `store`'s account up to today (IST). Reads only."""
    from core.audit.store import AuditOutcomeStore
    from core.portfolio.cases import CaseStore

    txns = store.load_transactions(limit=1_000_000)
    points = store.load_value_history(limit=1_000_000)
    today = results._today()
    days = sorted(d for d in (results._day(p.get("date")) for p in points) if d)
    close_on = _buys_nifty(min(days[0], record_page.RECORD_FROM) if days else today, today)
    # The deep dives are graded in the default user's store alone.
    owner = store.user_id == settings.PORTFOLIO_DEFAULT_USER_ID
    audit_rows = (AuditOutcomeStore(user_id=store.user_id, base_dir=store.base_dir).load_all()
                  if owner else None)

    explanations = _explanations(store.user_id, store)
    case_store = CaseStore(store.user_id, str(store._dir.parent))
    opening = record_page.opening_buys(parking.stock_trades(txns),
                                       {h["symbol"]: h["buy_date"] for h in marked})
    positions = []
    for h in marked:
        # The holding's own date ("first bought" on the Portfolio screen) keys its case.
        bought_on = h["buy_date"]
        buy = opening.get(h["symbol"])
        try:
            case = explain.case_for(case_store, h["symbol"], bought_on)
        except Exception as exc:
            logger.warning("[portfolio_api] case unread for %s (record): %s", h["symbol"], exc)
            case = None
        plain = explanations.get(explain.txn_key(buy.txn_id)) if buy is not None else None
        positions.append({
            "symbol": h["symbol"], "qty": h["adj_qty"], "bought_on": bought_on,
            "pnl_pct": h["pnl_pct"], "close_date": h["last_close_date"],
            "reason": record_page.reason_line(
                case, explain.shown(plain) if plain else None, buy)})

    return record_page.build_record(
        txns=txns, points=points, audit_rows=audit_rows,
        scorecards=store.load_scorecards(),
        executable_rows=store.load_executable_prices(),
        positions=sorted(positions, key=lambda r: (r["bought_on"], r["symbol"])),
        close_on=close_on, stock_close_on=_asked_once(_stock_closes()), today=today,
        record_from=record_page.RECORD_FROM if owner else None,
        moves=applied_moves(store), cash=portfolio.cash_deployable is not None)


@router.get("/record", summary="The record on one page (PR-020)")
async def get_record(
    user: dict = Depends(get_current_user),
) -> dict:
    """The signed-in user's own record, read only (core/portfolio/record_page.py)."""
    from core.intelligence.rl.nse_calendar import market_session
    store = _store(user["user_id"])
    p = store.load()
    marked = await _marked_holdings(p, market_session()["last_close_day"])
    return await asyncio.to_thread(_record_of, store, p, marked)


@router.get("/scorecard", summary="Weekly results scorecard rows (newest week first)")
async def get_scorecard(
    user: dict = Depends(get_current_user),
    limit: int = Query(default=12, ge=1, le=520),
) -> dict:
    """The signed-in user's stored rows only, written by the Sunday weekly
    review (core/portfolio/results.py). Nothing is computed here."""
    rows = _store(user["user_id"]).load_scorecards()
    rows.sort(key=lambda r: str(r.get("week", "")), reverse=True)
    return {"rows": rows[:limit]}


@router.post("/run-advisor", status_code=202, summary="Manually trigger the post-review pipeline")
async def run_advisor(
    background_tasks: BackgroundTasks,
    review_date: str | None = Query(default=None, description="ISO date; default today"),
    _owner: dict = Depends(require_owner),
) -> dict:
    if review_date:
        try:
            target = date.fromisoformat(review_date)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid date '{review_date}'. Use ISO format: YYYY-MM-DD.",
            )
    else:
        target = date.today()
    from core.intelligence.rl.nse_calendar import now_ist, session_close_at
    now = now_ist()
    if target > now.date():
        # AUD-044: a future date would stamp last_autopilot_run forward and
        # brick the executor's monotonic guard until that date passes.
        raise HTTPException(
            status_code=422,
            detail=f"review_date {target} is in the future (IST) — refusing.",
        )
    if session_close_at(target) > now:
        # FIX-024: the run books its trades at the review session's close;
        # before 15:30 IST that close does not exist, and every price would be
        # carried forward from the session before, under decisions made today.
        raise HTTPException(
            status_code=422,
            detail=(f"review_date {target} has not closed yet (15:30 IST); review the "
                    "previous session, or run after the close — refusing."),
        )

    async def _task() -> None:
        with manual_run("advisor"):
            result = await asyncio.to_thread(run_post_review_pipeline, target)
        logger.info("[portfolio_api] manual advisor run: %s", result)

    background_tasks.add_task(_task)
    return {"status": "accepted", "review_date": target.isoformat()}


def _deposit_day() -> date:
    """The IST calendar date a deposit is recorded on (a seam for tests)."""
    from core.intelligence.rl.nse_calendar import now_ist
    return now_ist().date()


@router.post("/deposit", summary="Add paper capital (owner only)")
async def deposit(
    body: DepositIn,
    owner: dict = Depends(require_owner),
) -> dict:
    """SA-049: paper capital into the caller's own portfolio (the machine key
    acts as the default user), as one DEPOSIT row dated today (IST). Cash and
    capital_in both rise by the amount, so the Nifty comparison buys the same
    money's Nifty units at the close of the session the first valuation
    holding it reviews (results.capital_flows): a deposit made before the
    16:30 run on day T at the previous session's close (the run reviews it),
    one made after it at T's close. Idempotent on (date, amount, reference):
    a retry writes nothing and says so."""
    amount = round(float(body.amount), 2)
    reference = body.reference.strip()
    if not reference:
        raise HTTPException(status_code=422, detail="A deposit needs a reference.")
    day = _deposit_day().isoformat()
    store = _store(owner["user_id"])
    ref = f"deposit|{amount:.2f}|{reference}"
    tid = make_txn_id(store.user_id, day, "CASH", "DEPOSIT", ref)
    with store.locked():
        p = store.load()
        if p.cash_deployable is None:
            raise HTTPException(status_code=409,
                                detail="Cash accounting is off for this portfolio: "
                                       "there is no cash to add to.")
        if any(t.txn_id == tid for t in store.load_transactions(limit=1_000_000)):
            logger.info("[portfolio_api] duplicate deposit ignored: %s", ref)
            return {"duplicate": True, "transaction": None,
                    "cash": p.cash_deployable, "capital_in": p.capital_in}
        cash_before = p.cash_deployable
        p.cash_deployable = round(cash_before + amount, 2)
        p.capital_in = round(p.capital_in + amount, 2)
        txn = TransactionRecord(
            txn_id=tid, date=day, ts=datetime.now(timezone.utc).isoformat(),
            user_id=p.user_id, symbol="CASH", side="DEPOSIT", qty=0.0, price=0.0,
            value=amount, cash_before=cash_before, cash_after=p.cash_deployable,
            holding_qty_after=0.0, source="manual", advice_ref=ref,
            note=f"paper capital added: {reference}")
        store.append_transaction(txn)
        store.save(p)
    logger.info("[portfolio_api] deposit of %.2f into %s on %s", amount, store.user_id, day)
    return {"duplicate": False, "transaction": txn.model_dump(),
            "cash": p.cash_deployable, "capital_in": p.capital_in}
