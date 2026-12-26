"""FIX-088: the brief and digest say what their gain covers.

A book with ₹10,00,000 put in that lost on closed trades showed only its open
stocks, up 5% "since inception". With cash accounting on, the figure is the
whole book (stocks, index units, cash) and its return on the money put in, as
the Portfolio screen has it; without it, the words say "open holdings".
"""
import asyncio
from datetime import date

import pytest

import core.delivery.brief as br
from backend.shared.schemas.portfolio import Holding, Portfolio
from core.config import settings
from core.portfolio import autopilot
from core.portfolio.digest import build_digest
from core.portfolio.digest_text import render_digest_text
from core.portfolio.store import PortfolioStore

DAY = date(2026, 7, 8)


def _holding(symbol, qty, price):
    return Holding(symbol=symbol, sector="automobile", qty=qty, avg_buy_price=price,
                   buy_date="2026-05-04", adj_qty=qty, adj_avg_price=price)


def _book(cash=270000.0, capital_in=1000000.0):
    """Stocks ₹4,00,000 at cost, up 5%; index units ₹2,10,000; cash ₹2,70,000:
    ₹9,00,000 of the ₹10,00,000 put in."""
    return Portfolio(user_id="u1", holdings=[_holding("GOODCO", 4000, 100.0)],
                     parked=_holding("NIFTYBEES", 1000, 200.0),
                     cash_deployable=cash, capital_in=capital_in)


CLOSES = {"GOODCO": 105.0, "NIFTYBEES": 210.0}


def _brief(tmp_path, monkeypatch, digest):
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    store.save_digest(digest)
    monkeypatch.setattr(br, "_narrate_brief", lambda b: (br._fallback_headline(b), []))
    monkeypatch.setattr(br, "_before_the_open", lambda on: [])
    monkeypatch.setattr(br, "_read_regime", lambda: {})
    monkeypatch.setattr(br, "_overnight_items", lambda on, recent: ([], {}))
    monkeypatch.setattr(br, "_shelf_events_since", lambda since: [])
    monkeypatch.setattr(br, "_earnings_soon", lambda symbols, on: [])
    monkeypatch.setattr(br, "_ipo_watch", lambda on=None: [])
    monkeypatch.setattr(br, "upcoming_lockin_alerts", lambda on, symbols=None: [])
    return br.build_morning_brief("u1", date(2026, 7, 9), store=store, markets=[])


def test_a_cash_book_shows_total_equity_and_its_return_on_the_money_put_in(tmp_path, monkeypatch):
    brief = _brief(tmp_path, monkeypatch, build_digest("u1", DAY, [], _book(), CLOSES))
    assert brief["portfolio"]["portfolio_value"] == 900000.0
    assert brief["portfolio"]["total_pnl_pct"] == -10.0
    text = br.render_brief_text(brief)
    assert "₹900,000 — down 10.0% since inception." in text
    assert "open holdings" not in text.lower()
    html = br.render_brief_html(brief)
    assert "9,00,000" in html and "10.0% since inception" in html
    assert "Portfolio ₹900,000 (-10.0% overall)." in br._fallback_headline(brief)
    assert "value ₹900,000 (-10.0% since inception)" in br._narration_facts(brief)


@pytest.mark.parametrize("book", [_book(cash=None, capital_in=0.0),
                                  _book(capital_in=0.0)],
                         ids=["no cash accounting", "no money recorded"])
def test_a_book_without_the_money_put_in_says_open_holdings(tmp_path, monkeypatch, book):
    brief = _brief(tmp_path, monkeypatch, build_digest("u1", DAY, [], book, CLOSES))
    assert brief["portfolio"]["portfolio_value"] == 420000.0
    assert brief["portfolio"]["total_pnl_pct"] == pytest.approx(5.0)
    text = br.render_brief_text(brief)
    assert "₹420,000 in open holdings — up 5.0% on their cost." in text
    assert "since inception" not in text
    html = br.render_brief_html(brief)
    assert "5.0% on open holdings" in html and "since inception" not in html
    assert "Open holdings ₹420,000 (+5.0% on their cost)." in br._fallback_headline(brief)
    facts = br._narration_facts(brief)
    assert "open holdings ₹420,000 (+5.0% on their cost)" in facts
    assert "since inception" not in facts


def test_a_digest_stored_before_this_counted_open_holdings_only(tmp_path, monkeypatch):
    old = {"date": "2026-07-08", "user_id": "u1", "portfolio_value": 420000.0,
           "total_pnl_pct": 5.0, "holdings": [], "escalations": []}
    text = br.render_brief_text(_brief(tmp_path, monkeypatch, old))
    assert "in open holdings" in text and "since inception" not in text
    assert "Open holdings: ₹420,000 (+5.0% on their cost)" in render_digest_text(old)


def test_a_brief_stored_before_this_is_not_read_as_the_whole_book():
    """Its `portfolio` has no `basis` key at all, and the chat renders it as it
    was stored."""
    stored = {"date": "2026-07-09", "headline": "A quiet day.",
              "portfolio": {"portfolio_value": 420000.0, "total_pnl_pct": 5.0}}
    text = br.render_brief_text(stored)
    assert "in open holdings" in text and "since inception" not in text
    html = br.render_brief_html(stored)
    assert "on open holdings" in html and "since inception" not in html


def test_the_digest_text_says_which_total_it_is():
    assert ("Portfolio value: ₹900,000 (-10.0% total P&L)"
            in render_digest_text(build_digest("u1", DAY, [], _book(), CLOSES)))
    assert ("Open holdings: ₹420,000 (+5.0% on their cost)"
            in render_digest_text(build_digest("u1", DAY, [], _book(cash=None), CLOSES)))


def test_the_digest_total_is_the_value_point_the_portfolio_screen_reads(tmp_path):
    """A stock with no close is counted at cost in both."""
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    book = _book()
    book.holdings.append(_holding("NOPRICE", 100, 50.0))
    point = autopilot.record_value_point(store, book, CLOSES, DAY)
    digest = build_digest("u1", DAY, [], book, CLOSES)
    assert digest["portfolio_value"] == point["total_equity"] == 905000.0
    assert digest["total_pnl_pct"] == -9.5


@pytest.mark.parametrize("cash, words", [
    (270000.0, "value ₹900,000 (-10.0% since inception)"),
    (None, "open holdings ₹420,000 (+5.0% on their cost)")])
def test_the_chat_says_which_total_it_is_before_a_first_brief(tmp_path, monkeypatch, cash, words):
    from services.api.routes.ui_data import _dispatch_chat_tool
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    PortfolioStore(user_id="u1", base_dir=str(tmp_path)).save_digest(
        build_digest("u1", DAY, [], _book(cash=cash), CLOSES))
    out = asyncio.run(_dispatch_chat_tool("get_portfolio_brief", {}, user_id="u1"))
    assert words in out


def test_the_digest_total_counts_money_added_while_the_run_was_under_way(tmp_path, monkeypatch):
    """The run reads the book before its reviews and the value point after
    them. A deposit between the two is in the point, so it is in the digest."""
    import core.delivery.alerts as alerts_mod
    import core.delivery.channels as channels_mod
    import core.portfolio.pipeline as pipeline
    from core.portfolio.pricing import SessionClose

    monkeypatch.setenv("ATLAS_ENABLED", "false")
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    book = _book()
    book.parked = None
    store.save(book)

    def deposit_while_reviewing(rec, signals):
        with store.locked():
            now = store.load()
            now.cash_deployable += 500000.0
            now.capital_in += 500000.0
            store.save(now)
        return "Thesis intact."

    class _FakePredStore:
        def __init__(self, ticker, sector=None):
            pass

        def cycle_id_for(self, d):
            return "X_2026-07"

        def load_envelope(self, cid):
            return None

        def load_feedback_log(self, cid):
            return None

    monkeypatch.setattr(pipeline.settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(pipeline, "is_trading_day", lambda d: True)
    monkeypatch.setattr(pipeline, "sync_corp_actions", lambda s, d: {"applied": 0, "symbols": []})
    monkeypatch.setattr(pipeline, "refresh_events_calendar",
                        lambda syms, cache_path=None: {"events": {}})
    monkeypatch.setattr(pipeline, "load_events_calendar", lambda cache_path=None: {"events": {}})
    monkeypatch.setattr(pipeline, "session_close",
                        lambda sym, d: (SessionClose(105.0, d, "agree"), d))
    monkeypatch.setattr(pipeline, "get_price_history", lambda t, years=1: None)
    monkeypatch.setattr(pipeline, "narrate", deposit_while_reviewing)
    monkeypatch.setattr(pipeline, "VerdictStore", _FakePredStore)
    monkeypatch.setattr(alerts_mod, "emit_alerts", lambda *a, **k: {"emitted": 0})
    monkeypatch.setattr(channels_mod, "deliver", lambda *a, **k: {"delivered": False})

    assert pipeline.run_post_review_pipeline(DAY)["status"] == "completed"

    digest = store.load_latest_digest()
    point = store.load_value_history()[-1]
    # ₹4,20,000 of stock and ₹7,70,000 cash against ₹15,00,000 put in.
    assert digest["portfolio_value"] == point["total_equity"] == 1190000.0
    assert digest["total_pnl_pct"] == pytest.approx(-20.67)
