"""
core/portfolio/books.py — which portfolio is a guest's (FRESH-1).

A **guest book** is a second paper portfolio that trades by the main book's
rules and must not change what the main book buys or sells. A portfolio is a
guest's when the marker file `guest_book.json` lies beside its portfolio.json:

    data/portfolio/<user>/guest_book.json    {"opened": ..., "baseline": ...}

The file's existence alone decides; its content is for people. It is a file of
its own, not a field of portfolio.json, so a guest whose portfolio.json was
quarantined is still known as a guest, and no older build can drop it on a
save. The main book (`portfolio.default_user_id`) is never a guest, whatever
lies in its folder. With no marker anywhere, nothing here changes anything.

What follows from it:

- everything the books share sees the main book and any ordinary member, never
  a guest: Saturday's re-dives (core/discovery/shelf.py), the managed list
  (promotion.py), the event feed (core/events/feed.py), the 16:30 pipeline;
- a guest reads the main book's entry in `portfolio.overrides` (`rules_id`),
  so both trade by one set of switches and no account id enters config.yaml;
- a guest's stock is reviewed apart (services/data/stores/guest_lane.py) unless
  the main book's reviews cover it every day (`main_reviews_daily`).

User plane: core/intelligence may not import this module.
"""
from __future__ import annotations

import logging
from pathlib import Path

from core.config import settings

logger = logging.getLogger(__name__)

MARKER = "guest_book.json"
NOT_MANAGED = {"status": "guest_book",
               "detail": "a guest book's stocks are reviewed apart from the managed list"}


def marker_path(user_id: str) -> Path:
    return Path(settings.PORTFOLIO_DATA_DIR) / user_id / MARKER


def is_guest(user_id: str | None) -> bool:
    """Whether `user_id` is a guest book's account. No id is the main book."""
    user_id = (user_id or "").strip()
    if not user_id or user_id == settings.PORTFOLIO_DEFAULT_USER_ID:
        return False
    return marker_path(user_id).exists()


def rules_id(user_id: str) -> str:
    """Whose entry in `portfolio.overrides` this book trades by."""
    return settings.PORTFOLIO_DEFAULT_USER_ID if is_guest(user_id) else user_id


def without_guests(user_ids) -> list[str]:
    """`user_ids` less the guests, the main book first (model and search limits
    are shared, so it never waits for another), the rest in their order."""
    kept = [u for u in user_ids if not is_guest(u)]
    return sorted(kept, key=lambda u: u != settings.PORTFOLIO_DEFAULT_USER_ID)


def guests_of(user_ids) -> list[str]:
    return [u for u in user_ids if is_guest(u)]


def guest_holdings() -> dict[str, str]:
    """{symbol: sector} over every guest book the scheduler runs. A stock two
    guests hold keeps the first one's sector; an unreadable book is skipped."""
    from core.portfolio.store import PortfolioStore, active_user_ids
    out: dict[str, str] = {}
    for user_id in guests_of(active_user_ids()):
        try:
            holdings = PortfolioStore(user_id=user_id).load().holdings
        except Exception as exc:
            logger.warning("[books] a guest book could not be read, its stocks skipped: %s", exc)
            continue
        for h in holdings:
            if h.symbol:
                out.setdefault(h.symbol.strip().upper(), h.sector)
    return out


def main_reviews_daily() -> dict[str, str]:
    """{symbol: sector} of the managed stocks the 16:30 reviews cover every
    trading day (enabled, and not on the weekly cadence, as
    `promotion.due_for_review`), with the sector those reviews write under.
    Read-only: a list that is missing or cannot be read covers nothing, and is
    never seeded."""
    from services.api.log_buffer import read_managed_tickers
    return {str(t["sym"]).strip().upper(): t.get("sector", "automobile")
            for t in read_managed_tickers() or []
            if t.get("sym") and t.get("enabled", True) and t.get("cadence", "daily") != "weekly"}
