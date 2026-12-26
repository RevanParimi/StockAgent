"""FIX-082: bad news in the first days after a buy is not lost.

`case_broken` waits until a holding has been held 10 sessions, and a negative
filing counted for 5 closes. A filing of sessions 1 to 5 was therefore gone
before the rule could first act on it.

Now an event published after the buy keeps counting while the rule waits, and
then for 5 closes from the first at which the rule may act. Everything else
stays: the wait, 5 closes for any other event, and what kind of event sells.

The buy is at the close of Monday 5 October 2026. Its sessions, by hand from
NSE's calendar (Tuesday 20 October is a holiday):

    1 Tue 6   2 Wed 7   3 Thu 8   4 Fri 9   5 Mon 12  6 Tue 13  7 Wed 14
    8 Thu 15  9 Fri 16  10 Mon 19 11 Wed 21 12 Thu 22 13 Fri 23 14 Mon 26
    15 Tue 27 16 Wed 28
"""
from __future__ import annotations

from datetime import date

import pytest

from backend.shared.schemas.events import CompanyEvent
from backend.shared.schemas.portfolio import Holding
from core.config import settings
from core.events.store import EventStore
from core.intelligence.rl.nse_calendar import trading_dates
from core.portfolio import exit_shadow as xs
from core.portfolio import explain
from core.portfolio.advisor import AdvisorSignals, case_broken_reasons, decide

BOUGHT = date(2026, 10, 5)
SESSION = dict(enumerate([
    BOUGHT, date(2026, 10, 6), date(2026, 10, 7), date(2026, 10, 8), date(2026, 10, 9),
    date(2026, 10, 12), date(2026, 10, 13), date(2026, 10, 14), date(2026, 10, 15),
    date(2026, 10, 16), date(2026, 10, 19), date(2026, 10, 21), date(2026, 10, 22),
    date(2026, 10, 23), date(2026, 10, 26), date(2026, 10, 27), date(2026, 10, 28)]))


def test_the_calendar_and_the_settings_of_the_example():
    assert trading_dates(BOUGHT, SESSION[16]) == list(SESSION.values())
    assert settings.ADVISOR_MIN_HOLD_SESSIONS == 10 and xs.CASE_EVENT_SESSIONS == 5


def _holding(buy_date: str = BOUGHT.isoformat()) -> Holding:
    return Holding(symbol="AAA", sector="automobile", qty=10, avg_buy_price=500.0,
                   adj_avg_price=500.0, adj_qty=10, buy_date=buy_date)


def _event(session: int, at: str = "14:10", **over) -> CompanyEvent:
    """An auditor's resignation filed on that session of the holding."""
    published = f"{SESSION[session].isoformat()}T{at}:00+05:30"
    fields = dict(id=f"AAA-{published}", symbol="AAA",
                  what="The statutory auditor resigned with immediate effect.",
                  category="management", direction="negative", materiality="high",
                  source="nse_announcement", published_at=published,
                  fetched_at="2026-10-28T18:30:00+05:30", classifier="rules")
    return CompanyEvent(**{**fields, **over})


def _review(session: int, *events, holding: Holding | None = None, unread: str = ""):
    """(the evidence, the verdict) of the review of that session: a flat stock
    under the evidence rule, so only the event can sell it. `unread`: why that
    day's bonuses and splits could not be read (FIX-075)."""
    holding = holding or _holding()
    evidence = xs.exit_evidence(holding, SESSION[session], events=events)
    signals = AdvisorSignals(symbol="AAA", sector="automobile", close=500.0, atr_stop_pct=12.0,
                             unrealised_pnl_pct=0.0, holding_age_days=14,
                             forecast_gate="actionable", actions_unread=unread)
    return evidence, decide(signals, holding, "balanced", exit_rule="evidence",
                            evidence=evidence)


def _counts(event) -> list[int]:
    return [n for n in SESSION if _review(n, event)[0].negative_events]


def _sells(event) -> list[int]:
    return [n for n in SESSION if _review(n, event)[1].verdict == "EXIT"]


# -- The card's case ----------------------------------------------------------------------

def test_an_auditor_who_resigns_on_session_2_sells_the_holding_at_session_10():
    event = _event(2)
    evidence, advice = _review(10, event)
    assert evidence.sessions_held == 10
    assert (advice.verdict, advice.triggers) == ("EXIT", ["case_broken"])
    assert case_broken_reasons(evidence, 500.0) == [
        "negative management event of 2026-10-07: The statutory auditor resigned with "
        "immediate effect."]
    # The wait itself stays: known since session 2, it sells nothing before session 10.
    for n in range(2, 10):
        evidence, advice = _review(n, event)
        assert (advice.verdict, advice.triggers) == ("HOLD", [])
        assert len(case_broken_reasons(evidence, 500.0)) == 1


@pytest.mark.parametrize("session, at, counts", [
    # The evening of the buy: after the close the buy was decided on.
    (0, "18:10", range(1, 15)),
    (0, "15:30", range(1, 15)),        # at the close itself: known after it
    (1, "14:10", range(1, 15)),
    (4, "14:10", range(4, 15)),
    (5, "18:10", range(6, 15)),        # was counted at session 10 before, and still is
    (9, "14:10", range(9, 15)),
    # From session 10 on an event has its 5 closes, as any event has.
    (9, "18:10", range(10, 15)),
    (10, "14:10", range(10, 15)),
    (10, "18:10", range(11, 16)),
    (11, "14:10", range(11, 16)),
])
def test_which_reviews_count_and_which_sell(session, at, counts):
    event = _event(session, at)
    assert _counts(event) == list(counts)
    assert _sells(event) == [n for n in counts if n >= 10]


def test_a_missed_review_of_session_10_does_not_lose_the_news():
    """The first review that may act is then a later one, up to 5 closes on."""
    assert [_review(n, _event(1))[1].verdict for n in (11, 14, 15)] == ["EXIT", "EXIT", "HOLD"]


def test_a_day_on_which_the_stock_is_left_alone_only_delays_the_sale():
    """FIX-075 trades nothing while NSE's list of bonuses and splits is unread.
    On session 10 that is a review that could not act: session 11 sells."""
    evidence, advice = _review(10, _event(2), unread="NSE did not answer")
    assert len(evidence.negative_events) == 1 and advice.verdict == "HOLD"
    assert _review(11, _event(2))[1].verdict == "EXIT"


# -- What must not change -----------------------------------------------------------------

def test_news_from_before_the_buy_has_its_5_closes_only():
    """Filed at 15:29 on the buy day: the review that bought could read it."""
    event = _event(0, "15:29")
    assert _counts(event) == [0, 1, 2, 3, 4] and _sells(event) == []


def test_an_old_holding_keeps_the_5_closes():
    held = _holding("2026-06-01")
    seen = [n for n in SESSION if _review(n, _event(2), holding=held)[0].negative_events]
    assert seen == [2, 3, 4, 5, 6]


@pytest.mark.parametrize("over, sold", [
    ({}, True),
    ({"source": "news"}, False),
    ({"materiality": "medium"}, False),
    ({"direction": "neutral"}, False),
    ({"direction": "positive"}, False),
    ({"published_at": None}, False),
])
def test_what_kind_of_event_sells_is_unchanged(over, sold):
    evidence, advice = _review(10, _event(2, **over))
    assert (advice.verdict == "EXIT") is sold
    # A news article stays what it was: watched, for as long.
    assert len(evidence.watch_events) == (over.get("source") == "news")


def test_an_unreadable_buy_date_keeps_the_5_closes_and_sells_nothing():
    broken = _holding("not a date")
    evidence, advice = _review(6, _event(2), holding=broken)
    assert len(evidence.negative_events) == 1 and advice.verdict == "HOLD"
    assert _review(7, _event(2), holding=broken)[0].negative_events == []


@pytest.mark.parametrize("wait, counts", [(0, range(2, 7)), (3, range(2, 8)), (15, range(2, 17))])
def test_the_wait_is_the_setting_not_a_10(monkeypatch, wait, counts):
    """No wait: 5 closes. 3 sessions: 5 closes from session 3. 15: the example's end."""
    monkeypatch.setattr(settings, "ADVISOR_MIN_HOLD_SESSIONS", wait)
    assert _counts(_event(2)) == list(counts)


# -- The path it takes: the stored filing, the screen's words, the sale -----------------------

def test_the_screen_keeps_saying_the_bad_news_until_the_rule_may_act():
    """On session 8 the row still says why the holding is doubted, and that it
    waits: the words the app already had, which were gone after session 6."""
    holding = _holding()
    evidence, advice = _review(8, _event(2))
    ctx = explain.Context(holding=holding, rec=advice, evidence=evidence.model_dump())
    digest = {"holdings": [{"symbol": "AAA", "verdict": "HOLD", "pnl_pct": 0.0}]}
    portfolio = type("P", (), {"holdings": [holding], "cash_deployable": 1.0,
                               "autopilot": True})()
    explain.plain_rows(digest, {"AAA": ctx}, portfolio, "evidence")
    why = " ".join(str(v) for v in digest["holdings"][0]["plain"].values())
    assert "auditor resigned" in why and "10 trading days" in why


def test_the_autopilot_sells_on_the_stored_filing(monkeypatch, tmp_path):
    """The real pipeline over a real event store: DDD, held 10 sessions, up
    3.3%, its auditor's resignation stored on session 2. Without the filing
    the same run keeps it."""
    import core.portfolio.pipeline as pipeline
    from tests.unit.test_exit_evidence_pr009 import D, _bought, _pipeline_world
    assert D == SESSION[13]
    filed = _event(5, id="DDD-1", symbol="DDD")       # 12 Oct: session 2 of a buy on 8 Oct
    assert _bought(10) == "2026-10-08"
    sold = {}
    for name, events in (("with", [filed]), ("without", [])):
        store = _pipeline_world(monkeypatch, tmp_path / name, "evidence")
        portfolio = store.load()
        next(h for h in portfolio.holdings if h.symbol == "DDD").buy_date = _bought(10)
        store.save(portfolio)
        EventStore(tmp_path / name / "events").append_new("DDD", events)
        assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
        sold[name] = [(t.qty, t.triggers) for t in store.load_transactions()
                      if t.side == "SELL" and t.symbol == "DDD"]
        row = next(r for r in store.load_exit_shadow() if r["symbol"] == "DDD")
        assert row["evidence"]["event_ids"] == [e.id for e in events]
    assert sold == {"with": [(10.0, ["case_broken"])], "without": []}
