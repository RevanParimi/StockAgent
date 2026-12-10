"""FIX-063 — is the last book we hold the FINAL one, and if not, can NSE still
give it?

A post-close verdict claims to rest on the completed book. The capture ledger
cannot promise that by itself: when the close day's 17:45 refresh fails, its
last reading is a day or two old, and most of the bids of a Mainboard issue
arrive on the last afternoon. MATANGI (closed 3 Dec 2026) was judged `mixed`
on its 2 Dec book; its final book says `strong`.

Two facts, read in production on 10 Dec 2026, make the rule:

  - the 17:45 reading of the close day gives the same lean as NSE's final book
    (21 of 21 issues), so a reading from 17:00 IST on that day counts as final;
  - NSE serves a closed issue's final book per symbol for months, stamped about
    19:00 on the close day (24 of 24), so a missing one can be read again.

An answer counts only with a total and with NSE's own stamp at or after that
moment: without the stamp nothing says which day's book it is. What is
accepted goes into the capture ledger like any other reading, so every later
read (the verdict, the audit, the rebuild) sees the same book.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, time, timezone
from typing import Any, Callable
from zoneinfo import ZoneInfo

from core.ipo.signals import IpoSignalSnapshot, IpoSignalStore, _as_utc
from core.ipo.velocity import final_demand_snapshot

logger = logging.getLogger(__name__)

_IST = ZoneInfo("Asia/Kolkata")
# NSE takes bids until 17:00 IST on the last day.
FINAL_FROM = time(17, 0)
# "Updated as on 04-Dec-2026 19:00:00"
_NSE_STAMP = re.compile(r"(\d{1,2}-[A-Za-z]{3}-\d{4})\s+(\d{1,2}:\d{2}:\d{2})")

FetchLadder = Callable[..., "dict | None"]


def _final_moment(close_date: str) -> datetime | None:
    try:
        return datetime.combine(date.fromisoformat(close_date), FINAL_FROM, tzinfo=_IST)
    except (TypeError, ValueError):
        return None


def is_final_at(captured_at: str, close_date: str) -> bool:
    """Was a reading captured at `captured_at` (ISO, UTC) taken once the book
    of an issue closing on `close_date` was complete?"""
    moment, taken = _final_moment(close_date), _as_utc(captured_at)
    return moment is not None and taken is not None and taken >= moment


def nse_stamp(updated_at: object) -> datetime | None:
    """NSE's own "Updated as on ..." as an IST moment, or None."""
    found = _NSE_STAMP.search(str(updated_at or ""))
    if not found:
        return None
    try:
        return datetime.strptime(" ".join(found.groups()), "%d-%b-%Y %H:%M:%S").replace(tzinfo=_IST)
    except ValueError:
        return None


def _switched_on() -> bool:
    """The re-read asks NSE for a ladder and writes the ledger: either switch
    turned off stops it, as it stops the refresh."""
    from core.config import settings
    return bool(getattr(settings, "IPO_BID_LADDER_ENABLED", True)
                and getattr(settings, "IPO_SIGNALS_ENABLED", True))


def _same_book(snap: IpoSignalSnapshot | None, ladder: dict[str, Any]) -> bool:
    return (snap is not None
            and snap.combined == (ladder.get("combined") or {})
            and snap.nse_only == (ladder.get("nse_only") or {})
            and snap.cutoff_share == ladder.get("cutoff_share"))


def ensure_final_book(store: IpoSignalStore, symbol: str, *, close_date: str,
                      state: str, issue_start: str = "", issue_price: float | None = None,
                      fetch_ladder: FetchLadder | None = None) -> bool:
    """True when the ledger's last book for `symbol` is the final one, after
    asking NSE for it at most once. False stores nothing: the caller must not
    judge the issue this evening.

    The ledger is read again after the append rather than trusted: it refuses
    a second reading inside one hour, and it keeps no second copy of a book
    equal to its newest (nobody bid after that reading, so it IS the final
    book). Only "the last book equals NSE's answer" covers both.
    """
    if (held := final_demand_snapshot(store.load_symbol(symbol))) is not None \
            and is_final_at(held.captured_at, close_date):
        return True
    if not _switched_on():
        return False
    if fetch_ladder is None:
        from services.data.fetchers.ipo_bids import fetch_bid_ladder
        fetch_ladder = fetch_bid_ladder
    ladder = fetch_ladder(symbol, issue_price)
    if not ladder or (ladder.get("combined") or {}).get("total") is None:
        logger.warning("[ipo_final_book] %s (closed %s): its last reading is from before the "
                       "close and NSE gave no book", symbol, close_date)
        return False
    stamp, moment = nse_stamp(ladder.get("updated_at")), _final_moment(close_date)
    if stamp is None or moment is None or stamp < moment:
        logger.warning("[ipo_final_book] %s (closed %s): NSE's book is not the final one (%s)",
                       symbol, close_date, ladder.get("updated_at") or "no stamp")
        return False
    store.append(IpoSignalSnapshot(
        symbol=symbol, captured_at=datetime.now(timezone.utc).isoformat(), state=state,
        issue_start=issue_start, issue_end=close_date,
        combined=ladder.get("combined") or {}, nse_only=ladder.get("nse_only") or {},
        cutoff_share=ladder.get("cutoff_share")))
    if not _same_book(final_demand_snapshot(store.load_symbol(symbol)), ladder):
        logger.warning("[ipo_final_book] %s (closed %s): the final book could not be stored "
                       "(a reading of this hour is already there)", symbol, close_date)
        return False
    logger.info("[ipo_final_book] %s (closed %s): final book read again from NSE, total %sx",
                symbol, close_date, ladder["combined"]["total"])
    return True
