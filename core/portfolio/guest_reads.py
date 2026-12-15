"""
core/portfolio/guest_reads.py — what the pipeline reads for a guest book (FRESH-1).

A guest's stock is reviewed in the guest's own stores (guest_lane.py) unless
the main book's reviews cover it every day. So for a guest, and only for one:

- **forecasts and feedback** come from whoever reviews the stock daily
  (`verdicts`): the main book's store under the managed record's sector, where
  its reviews write, else the guest's own under the holding's;
- **analyses** (the score history) and **company events** count from both, as
  a deep dive or an earlier feed of the main book's may hold the newer fact.
  The newest analysis speaks; an event in both stores counts once, in the main
  book's reading of it.

Read-only. The stores are opened at each read, so one that cannot be read
fails that read alone, and its caller's own fail-closed rule applies. The main
book's run never comes here.
"""
from __future__ import annotations

from datetime import datetime

from core.portfolio import books
from services.data.stores import guest_lane
from services.data.verdict_store import VerdictStore

RECORDS = 90            # ScoreStore.get_records' own default


class GuestReads:
    """One run's readers for a guest book."""

    def __init__(self) -> None:
        self._reviewed_by_main = books.main_reviews_daily()

    def verdicts(self, holding) -> VerdictStore:
        symbol = holding.symbol.strip().upper()
        if symbol in self._reviewed_by_main:
            return VerdictStore(holding.symbol, sector=self._reviewed_by_main[symbol])
        return VerdictStore(holding.symbol, sector=holding.sector, guest=True)

    @staticmethod
    def _histories() -> list:
        from services.data.stores.score_store import ScoreStore
        with guest_lane.guest_lane():
            own = ScoreStore()
        return [ScoreStore(), own]

    def latest_before(self, symbol: str, before: datetime) -> dict | None:
        """`ScoreStore.get_latest_before` over both histories."""
        rows = [r for s in self._histories() if (r := s.get_latest_before(symbol, before))]
        return max(rows, key=_run_at, default=None)

    def records(self, symbol: str) -> list[dict]:
        """`ScoreStore.get_records` over both, newest first."""
        rows = [r for s in self._histories() for r in s.get_records(symbol, RECORDS)]
        return sorted(rows, key=_run_at, reverse=True)[:RECORDS]

    def load(self, symbol: str) -> list:
        """`EventStore.load` over both."""
        from core.events.store import EventStore
        events = EventStore().load(symbol)
        known = {e.id for e in events}
        return events + [e for e in EventStore(guest_lane.events_root()).load(symbol)
                         if e.id not in known]


def _run_at(row: dict) -> str:
    """Naive UTC text, ordered as the store's own SQL orders it."""
    return str(row.get("run_at") or "")
