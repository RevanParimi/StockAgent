"""
FIX-084 — a shelf idea's price line in the rupees of the close it is set against.

An idea keeps three prices from its deep dive (or, for a watchlist BUY, its
analysis): the two ends of its entry band and its invalidation level. It may
be bought for DISCOVERY_REDIVE_AFTER_DAYS after. A bonus or a split that goes
ex in between lowers the close and not the stored prices, so a buy is judged
against `EntryBands(session)(idea)`, never against the idea as stored.

Example: dived at ₹1,000, band ₹970 to ₹1,020. The price runs up to ₹1,100
and a 1:10 bonus makes it ₹1,000. The band is now ₹881.82 to ₹927.27, and
₹1,000 is 7.8% above it.

The ratios are those the case writer uses for the same idea
(`cases.level_at_buy`), from NSE's list for the whole market
(`corp_actions._market_rows`), which also answers for a stock nobody holds. It
names no small company (SME), so NSE is asked for such a stock by itself
(`rows_of_unnamed`). No answer, or a change NSE gives no ratio for, and the
band has a `gap`: no position opens on it that day (`sizing.entry_check`). The
idea itself is never changed: the case written after the buy converts its
level again.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import date
from typing import Iterable

logger = logging.getLogger(__name__)

Listed = tuple[dict[str, list[dict]] | None, str, str]


@dataclass(frozen=True)
class EntryBand:
    """An idea's three prices, comparable with the session's close. When a
    bonus or a split changed them, `at_dive` holds them as stored and
    `adjusted` says by what. With a `gap` they are 0 and it says why."""
    entry_low: float = 0.0
    entry_high: float = 0.0
    invalidation_level: float = 0.0
    at_dive: tuple[float, float, float] | None = None
    adjusted: str = ""
    gap: str = ""


def listed_actions(first: date, on: date) -> Listed:
    """({NSE code: its rows}, the first ex-date covered, "") from NSE's list
    for every equity, or (None, "", why). A seam: the suite answers it."""
    from core.portfolio.corp_actions import _market_rows
    return _market_rows(first, on)


def rows_of_unnamed(code: str, on: date) -> tuple[list[dict] | None, str]:
    """(NSE's rows, "") for a stock the whole market's list does not name, or
    (None, why nobody can tell). None at all for a company on the main board,
    whose every action that list holds; else NSE's own list for the stock,
    where no row is no answer: it is empty for a small company that had a
    bonus too (B-380; `corp_actions.basis_changed` reads it so). A seam: the
    suite answers it."""
    from core.audit.price_basis import _always_listed
    from services.data.fetchers.bhavcopy import load_listing
    from services.data.fetchers.corporate_action_list import known_rows_of
    if _always_listed(code, load_listing() or {}):
        return [], ""
    rows, why = known_rows_of(code, on)
    if rows is not None and not rows:
        return None, (f"NSE's own list for {code} is empty, as it is for a small company that "
                      "had a bonus")
    return rows, why


class EntryBands:
    """One review session's bands. NSE's list is asked for once, from the
    earliest dive of the ideas known then, and again only for an idea dived
    before that; a stock that list does not name is asked for by itself, once.
    A list that could not be read is not asked for again. `read` them before
    taking a portfolio's lock. Never raises."""

    def __init__(self, on: date, ideas: Iterable = ()) -> None:
        self.on = on
        self._ideas = list(ideas)
        self._asked_from: date | None = None
        self._rows: dict[str, list[dict]] | None = None
        self._covers_from = ""
        self._why_not = ""
        self._unnamed: dict[str, tuple[list[dict] | None, str]] = {}

    def read(self, ideas: Iterable) -> None:
        ideas = list(ideas)
        self._read_market(ideas)
        for idea in ideas if self._rows is not None else ():
            try:
                self._rows_of(idea.symbol)
            except Exception as exc:               # `_convert` meets it again and says so
                logger.debug("[entry_basis] %s: %s", getattr(idea, "symbol", "?"), exc)

    def _read_market(self, ideas: list) -> None:
        from core.discovery.shelf import last_dived
        dives = [min(d, self.on) for d in map(last_dived, ideas) if d is not None]
        if not dives or (self._asked_from is not None and self._asked_from <= min(dives)):
            return
        self._asked_from = min(dives)
        try:
            rows, covers_from, why = listed_actions(self._asked_from, self.on)
        except Exception as exc:
            rows, covers_from, why = None, "", f"NSE's list failed ({type(exc).__name__})"
        if rows is None:
            self._why_not = why
            logger.warning("[entry_basis] no list of corporate actions from %s to %s, so no new "
                           "position opens on an idea it does not cover: %s",
                           self._asked_from, self.on, why)
            return
        self._rows, self._covers_from = rows, covers_from

    def _rows_of(self, symbol: str) -> tuple[list[dict] | None, str, str]:
        """(NSE's rows of `symbol`, the first ex-date they answer for, ""), or
        (None, "", why). A stock's own list says no first day: "", and it
        answers from its earliest row on."""
        from backend.shared.data.fetchers.symbol_resolver import nse_symbol
        code = nse_symbol(symbol, self.on)
        if self._rows.get(code):
            return self._rows[code], self._covers_from, ""
        if code not in self._unnamed:
            self._unnamed[code] = rows_of_unnamed(code, self.on)
        rows, why = self._unnamed[code]
        return rows, "" if rows else self._covers_from, why

    def __call__(self, idea) -> EntryBand | None:
        """`idea`'s prices in the session's rupees; None for no idea."""
        if idea is None:
            return None
        self.read([*self._ideas, idea])
        try:
            return self._convert(idea)
        except Exception as exc:
            logger.warning("[entry_basis] %s: its price line could not be converted: %s",
                           getattr(idea, "symbol", "?"), exc)
            return EntryBand(gap=f"its price basis could not be worked out ({type(exc).__name__})")

    def _convert(self, idea) -> EntryBand:
        from core.discovery.shelf import last_dived
        from core.portfolio.cases import level_at_buy
        from core.portfolio.corp_actions import action_record
        stored = (float(getattr(idea, "entry_low", 0.0) or 0.0),
                  float(getattr(idea, "entry_high", 0.0) or 0.0),
                  float(getattr(idea, "invalidation_level", 0.0) or 0.0))
        dived = last_dived(idea)
        if dived is None:
            return EntryBand(gap="the day of its deep dive cannot be read")
        if self._rows is None:
            return EntryBand(gap=self._why_not)
        rows, covers_from, why = self._rows_of(idea.symbol)
        if rows is None:
            return EntryBand(gap=why)
        record = action_record(rows, idea.symbol)
        record = replace(record, covers_from=covers_from or record.covers_from)
        share, note, gap, _unread = level_at_buy(1.0, dived, self.on, idea.symbol, record)
        if gap:
            return EntryBand(gap=gap)
        if not note:
            return EntryBand(*stored)
        # To a hundredth of a paisa: 1,100 / 1.1 is 999.9999999999999, and a close of 1,000 is
        # not above it.
        return EntryBand(*(round(price * share, 4) for price in stored), at_dive=stored,
                         adjusted=note.split(" at the dive, ", 1)[-1])
