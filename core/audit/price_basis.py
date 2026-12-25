"""FIX-076: both closes of a grade in one price basis.

A 1:1 bonus halves the raw close and a 5-for-1 split leaves a fifth of it; the holder's value
does not move. The advice, alert, shelf and switch lanes (outcomes.py) therefore read what NSE
lists between a call and its horizon, and multiply the horizon's close by the ratio of every
bonus and split in between. Where no ratio does it (a demerger, a row that cannot be read, a
change so near the call that its stored close may be on either side of it), there is no grade.

The rule is the exit rule's own, `exit_shadow.horizon_in_basis`; this module only feeds it:
the list, the days a stored close may belong to, and the closes.

The list is NSE's for the whole market (data/discovery/corporate_actions.json, read at 19:00 on
weekdays), not one request per stock: one local read, complete from its first day, so a stock it
does not name had no change.

Imports of the portfolio and the fetchers stay inside the functions, as in outcomes.py.
"""
from __future__ import annotations

import logging
import tempfile
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, NamedTuple

from core.intelligence.rl.nse_calendar import is_trading_day, next_trading_day, trading_days_ago

logger = logging.getLogger(__name__)

_ALWAYS_ROWS_DAYS = 60      # the market lists rows in any two months: none is no answer

Lookup = Callable[[str], object]        # symbol -> corp_actions.ActionRecord | None


class Close(NamedTuple):
    """A close with its session and source: the fields `horizon_in_basis` reads."""
    close: float
    bar_date: date | None
    source: str


class NoBasis(Exception):
    """The two closes cannot be put in one price basis. `lasting`: no later read changes that."""

    def __init__(self, why: str, lasting: bool) -> None:
        super().__init__(why)
        self.lasting = lasting


def last_session(day: date) -> date:
    """`day`, or the last session before it."""
    return day if is_trading_day(day) else trading_days_ago(day, 1)


def stored_edges(issued: date) -> tuple[date, date]:
    """(the session before the call's, the session after it). A close stored with a call names
    neither its session nor its source, so a change ex on the call's session or on the next one
    may be in it already or not: between these two days, no grade."""
    return trading_days_ago(last_session(issued), 1), next_trading_day(issued)


def read_close(price_fn: Callable, symbol: str, on: date) -> Close:
    """What `price_fn` gives for `on`, with its session and source. A plain number is NSE's raw
    close of that session."""
    value = price_fn(symbol, on)
    if hasattr(value, "bar_date"):
        return value
    return Close(float(value), last_session(on), "nse")


# -- NSE's list --------------------------------------------------------------------

def _behind(listed, needed: date) -> str:
    """Why the list does not answer for the sessions up to `needed` ("" when it does)."""
    from services.data.fetchers.corporate_events import _parse_nse_date
    if listed is None:
        return "none is stored"
    if not listed.covers_from:
        return "it does not say where it starts"
    read_to = min(listed.fetched_on, listed.covers_to)
    if read_to < needed.isoformat():
        return f"it was read for days up to {read_to or '?'}"
    since = (needed - timedelta(days=_ALWAYS_ROWS_DAYS)).isoformat()
    if not any(since <= (_parse_nse_date(str(row.get("exDate") or "")) or "")
               <= needed.isoformat() for row in listed.rows):
        return f"it has no row in the two months to {needed}"
    return ""


def _read_again(listed):
    """NSE's list as it is now, or None. Kept in a folder of its own: an empty answer is written
    like any other, and the 16:30 review reads the shared file."""
    from services.data.fetchers.corporate_action_list import load_action_list, refresh_action_list
    first = date.fromisoformat(listed.covers_from) if listed and listed.covers_from else None
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "corporate_actions.json"
        refresh_action_list(first=first, path=path)
        return load_action_list(path)


def _market_list(needed: date):
    """The stored list, or one read now when it does not reach `needed`; None when neither does."""
    from services.data.fetchers.corporate_action_list import load_action_list
    listed = load_action_list()
    stored = _behind(listed, needed)
    if not stored:
        return listed
    again = _read_again(listed)
    now = _behind(again, needed)
    if not now:
        return again
    logger.warning("[audit] NSE's corporate-action list does not reach %s, so tonight's grades "
                   "wait: stored, %s; read again, %s", needed, stored, now)
    return None


def market_actions(on: date) -> Lookup:
    """symbol -> what NSE lists for it (ActionRecord) up to the last session by `on`; None for
    every stock when no list reaches it. The list is read at the first symbol asked for, so a
    night with nothing to grade reads nothing."""
    by_symbol: dict[str, list[dict]] | None = None
    covers_from = ""
    read = False
    records: dict[str, object] = {}

    def lookup(symbol: str):
        nonlocal by_symbol, covers_from, read
        from backend.shared.data.fetchers.symbol_resolver import nse_symbol
        from core.portfolio.corp_actions import _row_ex_date, action_record
        if not read:
            read = True
            listed = _market_list(last_session(on))
            if listed is not None:
                covers_from, by_symbol = listed.covers_from, {}
                for row in listed.rows:
                    by_symbol.setdefault(str(row.get("symbol") or "").strip().upper(),
                                         []).append(row)
        if by_symbol is None:
            return None
        code = nse_symbol(symbol, on).upper()
        if code not in records:
            rows = by_symbol.get(code, [])
            # A row with no ex-date that can be read may be the change itself: with rows and no
            # start, `horizon_in_basis` gives no grade and asks again another night.
            dated = all(_row_ex_date(row) for row in rows)
            records[code] = replace(action_record(rows, code),
                                    covers_from=covers_from if dated else "")
        return records[code]

    return lookup


# -- One close in the other's basis ------------------------------------------------

def _in_basis(quote, record, start: date, decided: date) -> tuple[float, str]:
    from core.portfolio.exit_shadow import LASTING, horizon_in_basis
    close, note, gap, kind = horizon_in_basis(quote, record, start, decided)
    if close is None:
        raise NoBasis(gap, kind == LASTING)
    return close, note


def check_basis(symbol: str, start: date, decided: date, matured: date, lookup: Lookup | None):
    """The stock's record, once it is known that the days from `start` to `matured` can be put
    in one basis; else NoBasis. Tried with a made-up raw close, so that a stock that gets no
    grade costs no price read, tonight or on any later night."""
    from core.portfolio.exit_shadow import _actions, registry_break
    record = _actions(lookup, symbol)
    _in_basis(Close(1.0, matured, "nse"), record, start, decided)
    broken = registry_break(symbol, start, matured)
    if broken:
        raise NoBasis(broken, True)
    return record


def exit_in_basis(symbol: str, start: date, decided: date, matured: date,
                  price_fn: Callable, lookup: Lookup | None) -> tuple[float, str]:
    """(the close of `matured` in the basis of the call's close, the ratios applied). The call's
    close belongs to a session after `start` and by `decided`, or to `start` itself. Raises
    NoBasis, or what `price_fn` raises when there is no close."""
    record = check_basis(symbol, start, decided, matured, lookup)
    return _in_basis(read_close(price_fn, symbol, matured), record, start, decided)


def entry_in_basis(symbol: str, issued: date, matured: date,
                   price_fn: Callable, lookup: Lookup | None) -> tuple[float, date]:
    """(the raw close of the call's day, its session), for a call that stored none. It is read
    now, so its session is known; Yahoo's alone is refused when a change went ex after it, since
    Yahoo has already adjusted it."""
    asked = last_session(issued)
    record = check_basis(symbol, asked, asked, matured, lookup)
    quote = read_close(price_fn, symbol, issued)
    bar = quote.bar_date
    if bar is None:
        raise NoBasis("the close of the call's day is undated", False)
    return _in_basis(quote, record, bar, bar)[0], bar
