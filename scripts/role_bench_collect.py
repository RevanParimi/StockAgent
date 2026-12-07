"""
PR-012: collect the role bench's inputs (scripts/role_bench.py), read-only.

It runs where the records live, so in production, at the owner's word:
    python scripts/role_bench_collect.py --user primary --news 20 > inputs.json
It calls no model and writes no store. It reads the user's ledger, investment
cases and stored briefs, and fetches public NSE filings, as the event feed
does; with --news N it also spends one Serper search on each of the first N
stocks (the feed's own news search). The output names no user, email or
token: company facts, brief facts and public items, each under a bench id.

  explain  the newest purchases with recorded company facts, one per holding
           opened (the facts production gives the model: explain.company_facts)
  brief    the newest stored briefs, as production narrates them
           (brief._narration_facts)
  events   the tracked stocks in the feed's order: their NSE filings of the
           last --days days and, with --news, news that names the company,
           newest first, at most events.max_items_per_call (one call's worth)
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for _p in (str(REPO), str(REPO / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from core.config import settings  # noqa: E402


def explain_inputs(user_id: str, n: int, base_dir: str | None = None) -> list[dict]:
    """The newest autopilot purchases' company facts, one per holding opened."""
    from core.intelligence.rl.nse_calendar import session_close_at
    from core.portfolio import explain
    from core.portfolio.cases import CaseStore
    from core.portfolio.store import PortfolioStore
    base = base_dir or settings.PORTFOLIO_DATA_DIR
    ledger = PortfolioStore(user_id=user_id, base_dir=base).load_transactions(limit=1_000_000)
    cases = CaseStore(user_id, base)
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    buys = [t for t in ledger if t.side == "BUY" and t.source == "autopilot"]
    for txn in sorted(buys, key=lambda t: t.date, reverse=True):
        opened = explain.opened_on(ledger, txn.symbol, txn)
        if not opened or (txn.symbol, opened) in seen:
            continue
        seen.add((txn.symbol, opened))
        case = explain.case_for(cases, txn.symbol, opened)
        bundle = None
        if case is None:
            bundle = explain._company_inputs(
                txn.symbol, session_close_at(date.fromisoformat(opened)), [])
        facts = explain.company_facts(case, bundle)
        if not facts.why_lines:
            continue
        out.append({"id": f"x{len(out) + 1:02d}", "symbol": txn.symbol, "opened": opened,
                    "origin": facts.origin, "why_lines": facts.why_lines,
                    "risk_lines": facts.risk_lines})
        if len(out) >= n:
            break
    return out


def brief_inputs(user_id: str, n: int, base_dir: str | None = None,
                 today: date | None = None) -> list[dict]:
    """The newest stored briefs' facts, newest first."""
    from core.delivery import brief
    from core.portfolio.store import PortfolioStore
    store = PortfolioStore(user_id=user_id, base_dir=base_dir or settings.PORTFOLIO_DATA_DIR)
    briefs = store.load_recent_briefs(before=(today or date.today()) + timedelta(days=1), n=n)
    return [{"id": f"b{k + 1:02d}", "date": b.get("date", ""),
             "facts": brief._narration_facts(b),
             "has_items": bool(brief._lead_sentence(b.get("your_stocks")))}
            for k, b in enumerate(reversed(briefs))]


def event_set(symbol: str, on: date, since: date, now: datetime, *, nse, news: bool) -> dict | None:
    """One stock's items as the feed builds them, without its store or model."""
    from core.events import feed
    from core.events.sources import (announcement_items, board_meeting_items,
                                     mentions_company, name_phrases, news_items)
    code = feed._nse_code(symbol, on)
    items, names = [], []
    if nse is not None:
        filings = feed._fetch_filings(nse, code, since, on)
        if not filings.get("error"):
            items += announcement_items(filings.get("announcements") or [], code, now)[0]
            items += board_meeting_items(filings.get("board_meetings") or [], code, now, since)[0]
            names += feed._nse_names(filings, code)
    query, company = feed._news_query(symbol)
    if company:
        names.insert(0, company)
    if news:
        results, _status = feed._search_news(query)
        phrases = name_phrases(names)
        items += [i for i in news_items(results or [], now)
                  if mentions_company(i, phrases, {symbol, code})]
    unique: dict = {}
    for item in items:
        unique.setdefault(item.source_id, item)
    chosen = sorted(unique.values(), key=lambda i: (i.published_at is not None, i.published_at or ""),
                    reverse=True)[:max(1, settings.EVENTS_MAX_ITEMS_PER_CALL)]
    if not chosen:
        return None
    return {"symbol": symbol, "company": names[0] if names else symbol,
            "items": [dataclasses.asdict(i) for i in chosen]}


def events_inputs(n: int, days: int, news: int) -> list[dict]:
    from core.events import feed
    from core.intelligence.rl.nse_calendar import IST
    on = date.today()
    since = on - timedelta(days=days)
    nse = feed._make_nse()
    out: list[dict] = []
    try:
        for k, (symbol, _group) in enumerate(feed.tracked_symbols()):
            if len(out) >= n:
                break
            if feed._identity_issue(symbol, on):
                continue
            one = event_set(symbol, on, since, datetime.now(IST), nse=nse, news=k < news)
            if one:
                out.append({"id": f"e{len(out) + 1:02d}", **one})
    finally:
        if nse is not None:
            feed._close_nse(nse)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="PR-012: the role bench's inputs, read-only")
    p.add_argument("--user", required=True)
    p.add_argument("--n", type=int, default=20, help="inputs per role")
    p.add_argument("--days", type=int, default=30, help="the event sets' window")
    p.add_argument("--news", type=int, default=0,
                   help="Serper searches to spend: one each for the first N stocks")
    a = p.parse_args(argv)
    logging.disable(logging.WARNING)
    doc = {"version": 1, "collected_at": datetime.now().isoformat(timespec="seconds"),
           "explain": explain_inputs(a.user, a.n), "brief": brief_inputs(a.user, a.n),
           "events": events_inputs(a.n, a.days, a.news)}
    json.dump(doc, sys.stdout, ensure_ascii=False)
    print(f"explain {len(doc['explain'])}, brief {len(doc['brief'])}, events "
          f"{len(doc['events'])} sets, {sum(len(e['items']) for e in doc['events'])} items",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
