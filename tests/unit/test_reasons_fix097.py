"""FIX-097: the reasons a user reads say what happened.

Four texts on production were false or left the point out (28 Dec 2026):

1. MOTILALOFS was sold on a director's resignation and its "details" said "a
   structural breakdown in its price action": the model had been given the bare
   code `case_broken`.
2. At 88.4% in stocks against a goal of 50% the review card said "We had
   reached the share of money we wanted", and "27 of the 25 holdings".
3. A day whose only buys were top-ups said "bought nothing new".
4. One resignation, filed twice, was told as two pieces of bad news.

Every expected figure is worked by hand from the fixture. The holding is
bought at the close of Monday 5 October 2026 and reviewed on session 10,
Monday 19 October (test_early_bad_news_fix082.py counts the sessions).
"""
from __future__ import annotations

import json
import re
from datetime import date
from types import SimpleNamespace

import pytest

from backend.shared.schemas.events import CompanyEvent
from backend.shared.schemas.portfolio import Holding, TransactionRecord
from core.portfolio import explain, narrative_cache, narrator
from core.portfolio import exit_shadow as xs
from core.portfolio import plain_words as words
from core.portfolio.advisor import AdvisorSignals, decide

REVIEW = date(2026, 10, 19)
CODE = re.compile(r"\b[A-Za-z]+(?:_[A-Za-z0-9]+)+\b")

CHIEF = ("Resignation", "Garware Hi-Tech Films Limited has informed the Exchange regarding "
         "Resignation of Dr. Shashikant B. Garware as Chairman & Managing Director and Director of "
         "the company w.e.f. November 30, 2026.")
CHIEF_AGAIN = ("Updates", "We hereby intimate the Exchanges regarding the resignation of Mr. S. B. "
               "Garware from the position of Managing Director of the Company.")
OTHER_CHIEF = ("Resignation", "Garware Hi-Tech Films Limited has informed the Exchange regarding "
               "Resignation of Mr. Ram Walase as Chief Executive Officer of the company w.e.f. "
               "November 30, 2026.")
AUDITOR = ("Resignation of Statutory Auditor", "Sadbhav Engineering Limited has informed the "
           "Exchange about Resignation of Statutory Auditor")
# MOTILALOFS, 16 Dec 2026: one whole-time director's resignation, filed twice.
UNNAMED = ("Resignation of Director/KMP/SMP", "Motilal Oswal Financial Services Limited has "
           "informed the Exchange about Resignation of Director/KMP/SMP")
DIRECTOR = ("Resignation", "We hereby intimate the Exchanges regarding the resignation of Mr. Ajay "
            "Menon as a Whole-time Director of the Company.")


def _holding(**over) -> Holding:
    return Holding(**{**dict(symbol="AAA", sector="automobile", qty=10, avg_buy_price=500.0,
                             adj_avg_price=500.0, adj_qty=10, buy_date="2026-10-05"), **over})


def _filing(told, n=1, at="2026-10-15T14:10:00+05:30", **over) -> CompanyEvent:
    title, text = told
    fields = dict(id=f"nse:{n}", symbol="AAA", what=f"The managing director resigned ({n}).",
                  title=title, text=text, category="management", direction="negative",
                  materiality="high", source="nse_announcement", published_at=at,
                  fetched_at="2026-10-15T18:30:00+05:30", classifier="a model")
    return CompanyEvent(**{**fields, **over})


def _signals(**over) -> AdvisorSignals:
    return AdvisorSignals(**{**dict(
        symbol="AAA", sector="automobile", close=500.0, atr_stop_pct=12.0, unrealised_pnl_pct=0.0,
        holding_age_days=14, forecast_gate="actionable"), **over})


def _evidence(*events, holding=None, outstanding=None):
    return xs.exit_evidence(holding or _holding(), REVIEW, events=events, outstanding=outstanding)


def _verdict(evidence) -> str:
    return decide(_signals(), _holding(), "balanced", exit_rule="evidence",
                  evidence=evidence).verdict


def _ids(rows) -> list[str]:
    return [r["id"] for r in rows]


@pytest.fixture
def prompts(monkeypatch):
    """The prompts the narrator's model is sent; it answers "Told."."""
    asked: list[str] = []

    def create(**kw):
        asked.append(kw["messages"][0]["content"])
        message = SimpleNamespace(content='{"narrative": "Told."}')
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    kept: dict = {}
    monkeypatch.setattr(narrator.settings, "ADVISOR_NARRATE", True)
    monkeypatch.setattr(narrator, "get_llm_client", lambda: client)
    monkeypatch.setattr(narrator, "record_llm_call", lambda *a, **k: None)
    monkeypatch.setattr(narrative_cache, "get", kept.get)
    monkeypatch.setattr(narrative_cache, "put", kept.__setitem__)
    return asked


# -- 1. The model is given words ---------------------------------------------------------------

def _rec(verdict="EXIT", triggers=(), notes=(), **over):
    from backend.shared.schemas.portfolio import AdviceRecord
    return AdviceRecord(**{**dict(date="2026-10-19", user_id="u", symbol="AAA", verdict=verdict,
                                  close=500.0, unrealised_pnl_pct=0.0, stop_pct=12.0,
                                  triggers=list(triggers), notes=list(notes)), **over})


def test_a_sale_on_a_resignation_tells_the_model_what_broke(prompts):
    """The card's case: the model had `case_broken` and wrote of "price action"."""
    evidence = _evidence(_filing(CHIEF))
    rec = decide(_signals(), _holding(), "balanced", exit_rule="evidence", evidence=evidence)
    assert (rec.verdict, rec.triggers) == ("EXIT", ["case_broken"])
    broken = words.case_broken_parts(evidence.model_dump(), rec.close)
    narrator.narrate(rec, _signals(broken=broken))
    [prompt] = prompts
    assert "case_broken" not in prompt
    assert ("the reason to own the stock broke: bad news came out on 15 Oct 2026: The managing "
            "director resigned (1)") in prompt
    # nothing that did not happen is offered as a possible cause
    assert "price at its invalidation level" not in prompt and "SELL research" not in prompt


def test_the_pipeline_gives_the_model_the_filing_that_sold(prompts, monkeypatch, tmp_path):
    """The real pipeline over a real event store: the ledger's sale carries what the model was told."""
    import core.portfolio.pipeline as pipeline
    from core.events.store import EventStore
    from tests.unit.test_exit_evidence_pr009 import D, _pipeline_world
    store = _pipeline_world(monkeypatch, tmp_path, "evidence")
    monkeypatch.setattr(pipeline, "narrate", narrator.narrate)       # that world's stand-in goes
    EventStore(tmp_path / "events").append_new("DDD", [
        _filing(CHIEF, symbol="DDD", at="2026-10-21T14:10:00+05:30")])
    assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
    [sale] = [t for t in store.load_transactions() if t.side == "SELL" and t.symbol == "DDD"]
    assert sale.triggers == ["case_broken"] and sale.reason.startswith("Told.")
    [prompt] = [p for p in prompts if "Stock: DDD" in p]
    assert "broke: bad news came out on 21 Oct 2026: The managing director resigned (1)" in prompt
    assert not any("The managing director" in p for p in prompts if p != prompt)


def test_a_reason_that_cannot_be_worded_costs_only_its_words(monkeypatch):
    import core.portfolio.pipeline as pipeline
    evidence = _evidence(_filing(CHIEF))
    rec = _rec(triggers=["case_broken"])
    assert len(pipeline.what_broke(rec, evidence)) == 1
    assert pipeline.what_broke(_rec(triggers=["stop_breach"]), evidence) == []
    monkeypatch.setattr(pipeline, "broken_phrase", lambda part: 1 / 0)
    assert pipeline.what_broke(rec, evidence) == []


def test_a_broken_case_with_no_record_of_why_says_no_more_than_that(prompts):
    narrator.narrate(_rec(triggers=["case_broken"]), _signals())
    assert "Reasons: the reason to own the stock broke\n" in prompts[0]
    assert "invalidation" not in prompts[0]


def test_no_trigger_note_mood_or_verdict_reaches_the_model_as_a_code(prompts):
    """Every code the advisor can write, one prompt each."""
    from core.portfolio.advisor import TRIGGER_PLAIN
    moods = ["NORMAL", "RISK_ON", "RISK_OFF", "MACRO_CRISIS", "MOMENTUM_EXTENDED", "OVERSOLD"]
    for code in [*TRIGGER_PLAIN, "a_rule_with_no_words_yet"]:
        narrator.narrate(_rec("SWITCH", [code]), _signals())
    for note in [*words.NOTE_ORDER, "A_NOTE_WITH_NO_WORDS"]:
        if note != "ACTIONS_UNREAD":                 # told in fixed words, no model
            narrator.narrate(_rec("HOLD", (), [note]), _signals())
    for mood in moods:
        for verdict in ("EXIT", "TRIM", "ADD", "HOLD", "SWITCH"):
            narrator.narrate(_rec(verdict), _signals(regime_label=mood))
    assert len(prompts) == len(TRIGGER_PLAIN) + 1 + len(words.NOTE_ORDER) + 30
    for prompt in prompts:
        assert not CODE.search(prompt), CODE.search(prompt).group()
        assert not re.search(r"\b(?:EXIT|TRIM|SWITCH|HOLD|ADD|NORMAL|OVERSOLD)\b", prompt), prompt


def test_the_fallback_text_has_no_code_either():
    text = narrator.fallback_narrative(_rec(triggers=["new_rule"], notes=["NEW_NOTE"]))
    assert not CODE.search(text), text


def test_a_day_whose_mood_was_not_read_is_not_told_the_kept_one(prompts):
    why = "market regime unavailable for 2026-10-19: India VIX did not answer"
    narrator.narrate(_rec("HOLD"), _signals(regime_label="RISK_OFF", regime_unavailable=why))
    assert "Market: not known for this day" in prompts[0] and "Cautious" not in prompts[0]


def test_two_books_with_different_reasons_do_not_share_one_text(prompts):
    """One stock, one day, one code: one book's own price level broke, the other's news did."""
    news = words.case_broken_parts(_evidence(_filing(CHIEF)).model_dump(), 500.0)
    level = [{"kind": "level", "close": 500.0, "level": 510.0, "at_dive": 510.0}]
    for broken in (news, level, news):
        narrator.narrate(_rec(triggers=["case_broken"]), _signals(broken=broken))
    assert len(prompts) == 2 and "510.00" not in prompts[0] and "510.00" in prompts[1]


# -- 2. The review card, far over its goal -------------------------------------------------------

def _dep(**over) -> dict:
    """16 Dec 2026: ₹88.4 lakh of ₹1 crore in 27 stocks; a cautious market's goal is 50%."""
    return {**dict(
        date="2026-12-16", regime="RISK_OFF", target_share_pct=50.0, target_pct=50.0,
        target_holdings=25, max_holdings=30, position_inr=320_000.0, equity=10_000_000.0,
        invested_before_pct=88.4, invested_after_pct=88.4, holdings_before=27, holdings_after=27,
        bought=[], ideas=[],
        reasons=["regime RISK_OFF, target reached: 88.4% invested against a target of 50.0% "
                 "(₹50,00,000)"]), **over}


def test_a_book_far_over_its_goal_says_so_and_why_nothing_is_sold():
    parts = explain.review_parts(_dep(), "2026-12-16")
    assert "We had reached" not in parts["why"]
    assert parts["why"] == (
        "88.4% of the money was in stocks, above our goal of 50.0% for the market's condition, so "
        "we opened no more positions; the goal only limits opening new ones, and no stock is sold to "
        "get back to it.")
    assert parts["wrong_if"] == "We buy a new stock again once the share in stocks is below the goal."
    assert "27 of the 25" not in parts["next"]
    assert parts["next"].startswith(
        "Now we hold 27 stocks, 2 more than the 25 we aim for, and 88.4% of the money is in stocks "
        "against a goal of 50.0%.")
    assert words.check_parts(parts) == ""


def test_a_goal_just_reached_still_reads_as_reached():
    """A buy may pass the goal by one position: 3.2% of the book. 83.2 is that; 83.3 is not."""
    reason = ["regime NORMAL, target reached: 83.2% invested against a target of 80.0% (₹80,00,000)"]
    at = lambda pct: explain.review_parts(_dep(                           # noqa: E731
        target_pct=80.0, invested_after_pct=pct, holdings_after=25, reasons=reason), "x")
    assert at(83.2)["why"] == "We had reached the share of money we wanted in stocks."
    assert at(83.3)["why"].startswith("83.3% of the money was in stocks, above our goal of 80.0%")
    assert "we hold 25 of the 25 holdings we aim for" in at(83.2)["next"]


def test_no_rule_sells_a_stock_because_the_book_is_over_its_goal():
    """What the card says of the rule: at 88.4% in a cautious market a holding is kept."""
    kept = decide(_signals(regime_label="RISK_OFF", position_weight_pct=3.3), _holding(),
                  "balanced", exit_rule="evidence", evidence=_evidence())
    assert (kept.verdict, kept.triggers) == ("HOLD", [])


# -- 3. A day whose only buys are top-ups --------------------------------------------------------

def _buy(symbol, qty, verdict="ADD", **over) -> dict:
    return TransactionRecord(**{**dict(
        txn_id=f"{verdict}-{symbol}", date="2026-12-28", ts="2026-12-28T11:00:00+00:00",
        user_id="u", symbol=symbol, side="BUY", qty=qty, price=100.0, value=qty * 100.0,
        cash_before=1e6, cash_after=1e6 - qty * 100.0, holding_qty_after=qty, verdict=verdict,
        source="autopilot"), **over}).model_dump()


def _day(trades, **dep) -> dict:
    digest = {"date": "2026-12-28", "trades": trades, "holdings": [],
              "deployment": _dep(date="2026-12-28", **dep)}
    return digest


def _stored(tmp_path, digest) -> dict:
    """The day's card as the pipeline drafts and stores it."""
    explain.explain_run("u", date(2026, 12, 28), base_dir=str(tmp_path), txns=[], contexts={},
                        digest=digest, model=False)
    return explain.ExplanationStore("u", str(tmp_path)).load()["review:2026-12-28"]["parts"]


def test_a_day_of_top_ups_names_them(tmp_path):
    """28 Dec 2026: NITINSPIN 29 and COFORGE 9 more, no new stock."""
    did = _stored(tmp_path, _day([_buy("NITINSPIN", 29), _buy("COFORGE", 9)]))["did"]
    assert did == ("At the review of 28 Dec 2026 we bought no new stock, and bought more of 2 we "
                   "already held: NITINSPIN (29 shares) and COFORGE (9 shares).")


def test_every_kind_of_buy_is_named_once_and_a_sale_or_an_index_unit_never(tmp_path):
    trades = [_buy("AUROPHARMA", 22), _buy("NEWCO", 5, "DEPLOY"), _buy("SWAPIN", 7, "SWITCH"),
              _buy("NIFTYBEES", 40, "PARK"), {**_buy("GONE", 3, "EXIT"), "side": "SELL"}]
    did = _stored(tmp_path, _day(trades, bought=["NEWCO"]))["did"]
    assert did == ("At the review of 28 Dec 2026 we bought 1 new stock: NEWCO, moved the money from "
                   "a sale into SWAPIN, and bought more of 1 we already held: AUROPHARMA (22 "
                   "shares).")


def test_a_day_with_no_buy_and_a_failed_step_keep_their_words(tmp_path):
    assert _stored(tmp_path / "a", _day([]))["did"] == (
        "At the review of 28 Dec 2026 we bought nothing new.")
    assert _stored(tmp_path / "b", _day([_buy("AUROPHARMA", 22)], error="boom"))["did"] == (
        "At the review of 28 Dec 2026 we bought no new stock, and bought more of 1 we already held: "
        "AUROPHARMA (22 shares).")


def test_the_digest_text_without_plain_words_names_the_top_ups_and_no_code():
    from core.portfolio.digest_text import render_digest_text
    text = render_digest_text(_day([_buy("AUROPHARMA", 22)]))
    assert "topped up AUROPHARMA (22 shares)" in text
    assert "RISK_OFF" not in text and "Cautious" in text


# -- 4. One event told twice --------------------------------------------------------------------

def _pit(n, count, at="2026-10-15T15:00:00+05:30") -> CompanyEvent:
    """An insider-trade filing of `count` shares sold, worded as disclosures.py does."""
    from core.events.disclosures import shares
    return _filing(("Insider trading disclosure (7(2))", ""), n, at, source="nse_insider",
                   category="insider", id=f"nsepit:{n}", classifier="rules",
                   what=f"The promoter group sold {shares(count)} shares worth ₹40.0 crore in the "
                        "market on 14 Oct 2026. Filed with NSE on 15 Oct 2026.")


def _sast(n, count, who="A Promoter", at="2026-10-15T16:00:00+05:30", pct=3.0) -> CompanyEvent:
    return _filing(("Substantial acquisition disclosure (Reg29(2))", ""), n, at, source="nse_sast",
                   category="deal", id=f"nsesast:{n}", classifier="rules",
                   what=f"{who} (promoter group) sold {pct:.2f}% of the company.",
                   occurred_from="2026-10-14", occurred_to="2026-10-14",
                   facts={"acquirer": who, "promoter": True, "action": "sale", "mode": "Market Sale",
                          "change_pct": pct, "shares": float(count)})


def test_one_resignation_filed_twice_is_one_piece_of_bad_news():
    evidence = _evidence(_filing(CHIEF, 1), _filing(CHIEF_AGAIN, 2, "2026-10-15T18:00:00+05:30"))
    assert _ids(evidence.negative_events) == ["nse:1"] and _ids(evidence.watch_events) == ["nse:2"]
    assert len(words.case_broken_parts(evidence.model_dump(), 500.0)) == 1
    assert _verdict(evidence) == "EXIT"                      # the rule still acts on it, once


def test_two_people_who_left_are_two_pieces_of_bad_news():
    """The managing director and the chief executive: both happened, so both are told."""
    evidence = _evidence(_filing(CHIEF, 1), _filing(OTHER_CHIEF, 2))
    assert _ids(evidence.negative_events) == ["nse:1", "nse:2"]
    assert len(words.case_broken_parts(evidence.model_dump(), 500.0)) == 2


def test_one_sale_told_by_three_filings_is_one_piece_of_bad_news():
    """1,00,000 shares: the insider filing, the Regulation 29 one and an announcement."""
    told = ("Updates", "The promoter has sold 1,00,000 equity shares of the Company in the market.")
    evidence = _evidence(_pit(1, 100_000), _sast(2, 100_000),
                         _filing(told, 3, "2026-10-15T17:00:00+05:30"), outstanding=3_333_333.0)
    assert _ids(evidence.negative_events) == ["nsepit:1"]
    assert _ids(evidence.watch_events) == ["nsesast:2", "nse:3"]
    assert _verdict(evidence) == "EXIT"


@pytest.mark.parametrize("events", [
    (_pit(1, 100_000), _sast(2, 250_000)),                              # two sizes
    (_sast(1, 100_000, "A Promoter"), _sast(2, 100_000, "B Promoter")),  # two sellers, one size
    (_pit(1, 100_000), _pit(2, 100_000)),            # no name is kept, so they cannot be called one
])
def test_two_sales_are_two_pieces_of_bad_news(events):
    assert len(_evidence(*events).negative_events) == 2


def test_an_old_filing_told_twice_before_the_purchase_stays_in_the_record():
    """Read on session 2, both filings are from before the buy: one counts, one is watched, as before."""
    events = [_filing(CHIEF, 1, "2026-10-01T14:00:00+05:30"), _filing(CHIEF_AGAIN, 2, "2026-10-02T14:00:00+05:30")]
    evidence = xs.exit_evidence(_holding(), date(2026, 10, 7), events=events)
    assert _ids(evidence.negative_events) == ["nse:1"] and _ids(evidence.watch_events) == ["nse:2"]


@pytest.mark.parametrize("second, reasons", [("3", 1), ("4.5", 2)])
def test_a_size_said_only_as_a_share_of_the_company_is_compared_too(second, reasons):
    """1,00,000 of 33,33,333 shares is 3.00%: "3% stake" is that sale, "4.5% stake" another."""
    told = ("Updates", f"Promoters sold {second}% stake in the Company through a block deal.")
    evidence = _evidence(_pit(1, 100_000), _filing(told, 2, "2026-10-15T17:00:00+05:30"),
                         outstanding=3_333_333.0)
    assert len(evidence.negative_events) == reasons


@pytest.mark.parametrize("told, again", [(AUDITOR, AUDITOR), (CHIEF, CHIEF_AGAIN)])
def test_news_known_at_the_purchase_does_not_sell_when_it_is_told_again(told, again):
    """Filed on Friday 2 October, bought on Monday the 5th, filed again on the 7th. The first
    filing never sells (it was known when we bought); the second is the same event."""
    before = _filing(told, 1, "2026-10-02T14:00:00+05:30")
    after = _filing(again, 2, "2026-10-07T14:00:00+05:30")
    assert _verdict(_evidence(before)) == "HOLD"
    evidence = _evidence(before, after)
    assert evidence.negative_events == [] and _ids(evidence.watch_events) == ["nse:2"]
    assert _verdict(evidence) == "HOLD"


def test_a_second_real_event_after_the_purchase_still_sells():
    """The managing director's resignation was known; the chief executive's was not."""
    evidence = _evidence(_filing(CHIEF, 1, "2026-10-02T14:00:00+05:30"),
                         _filing(OTHER_CHIEF, 2, "2026-10-07T14:00:00+05:30"))
    assert _ids(evidence.negative_events) == ["nse:2"] and _verdict(evidence) == "EXIT"


def test_the_same_words_long_after_are_a_new_event():
    """An auditor who left on 1 September is not the one who leaves on 7 October."""
    evidence = _evidence(_filing(AUDITOR, 1, "2026-09-01T14:00:00+05:30"),
                         _filing(AUDITOR, 2, "2026-10-07T14:00:00+05:30"))
    assert _verdict(evidence) == "EXIT"


@pytest.mark.parametrize("events", [
    (_filing(UNNAMED, 1),), (_filing(UNNAMED, 1), _filing(DIRECTOR, 2))])
def test_the_motilalofs_sale_judged_again_on_one_event_or_on_both_is_a_hold(events):
    """16 Dec 2026: a whole-time director is not one whose leaving sells (FIX-092)."""
    evidence = _evidence(*events)
    assert evidence.negative_events == [] and _verdict(evidence) == "HOLD"


# -- What the screens are sent ---------------------------------------------------------------------

def test_the_brief_names_the_market_in_words_only():
    from core.delivery.brief import render_brief_html, render_brief_text
    brief = {"date": "2026-12-16", "regime": {"label": "RISK_OFF"}}
    for text in (render_brief_text(brief), render_brief_html(brief)):
        assert "Cautious" in text and "RISK_OFF" not in text


def test_the_chats_digest_answer_words_the_verdict(tmp_path, monkeypatch):
    import services.api.routes.ui_data as ui
    from core.config import settings
    from core.portfolio.store import PortfolioStore
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    PortfolioStore(user_id="u", base_dir=str(tmp_path)).save_digest(
        {"date": "2026-12-16", "holdings": [{"symbol": "AAA", "verdict": "NO_DATA", "reason": "x"},
                                            {"symbol": "BBB", "verdict": "EXIT", "reason": "y"}]})
    text = ui._chat_tool_portfolio_brief("u")
    assert "NO_DATA" not in text and "AAA: Not reviewed" in text and "BBB: Consider exiting" in text


# -- The older rows ---------------------------------------------------------------------------------

GUESS = "The sale follows a structural breakdown in its price action. Your position: +3.4% vs a 8.0% stop."


@pytest.fixture
def old_book(tmp_path, monkeypatch):
    """Rows as production kept them before this fix: a card far over its goal, a day of
    top-ups, a day with nothing wrong, and a sale on one resignation told twice."""
    from core.config import settings
    from core.events.store import EventStore
    from core.portfolio.store import PortfolioStore
    monkeypatch.setattr(settings, "EVENTS_DATA_DIR", str(tmp_path / "events"))
    base = str(tmp_path / "pf")
    store, kept = PortfolioStore(user_id="u", base_dir=base), explain.ExplanationStore("u", base)
    reached = "We had reached the share of money we wanted in stocks."

    def card(day, trades=(), nxt="Now we hold 27 of the 25 holdings we aim for, and more.", why=reached,
             **dep):
        store.save_digest({"date": day, "holdings": [], "trades": list(trades),
                           "deployment": _dep(date=day, **dep)})
        kept.put({"key": f"review:{day}", "kind": "review", "date": day, "source": "template",
                  "parts": words.parts("At the review we bought nothing new.", why, "Later.", nxt)})
    card("2026-12-16")
    card("2026-12-28", [_buy("NITINSPIN", 29)], "Now.", "No other idea passed all our checks.",
         reasons=["no further qualifying idea"], holdings_after=20, invested_after_pct=40.0)
    card("2026-12-10", (), "Now.", "No other idea passed all our checks.",
         reasons=["no further qualifying idea"], holdings_after=20, invested_after_pct=40.0)
    kept.put({"key": "review:2026-12-01", "kind": "review", "date": "2026-12-01",
              "parts": words.parts("a", "b", "c", "d")})              # its digest is gone

    events = [_filing(UNNAMED, 1, "2026-12-15T18:01:00+05:30", what="A director resigned."),
              _filing(DIRECTOR, 2, "2026-12-15T18:04:00+05:30", what="Ajay Menon resigned.")]
    EventStore().append_new("AAA", events)
    (tmp_path / "pf" / "u" / "exit_shadow.jsonl").write_text(json.dumps(
        {"date": "2026-12-16", "symbol": "AAA", "evidence": {"event_ids": ["nse:1", "nse:2"]}}) + "\n")
    for n, day in enumerate(("2026-12-16", "2027-01-08")):            # the second is after the fix
        txn = TransactionRecord(**{**_buy("AAA", 10, "SWITCH"), "txn_id": f"s{n}", "date": day,
                                   "side": "SELL", "triggers": ["case_broken"], "reason": GUESS})
        store.append_transaction(txn)
        kept.put({"key": f"txn:s{n}", "kind": "trade", "side": "SELL", "date": day, "parts": words.parts(
            "We sold it.", "We sold because the reason we owned it broke: bad news came out on 15 Dec 2026: "
            "A director resigned; and bad news came out on 15 Dec 2026: Ajay Menon resigned."
            if not n else "We sold because the reason we owned it broke.", "Later.", "Cash.")})
    return base


def _reword(base, **over):
    from scripts.reword_reasons import reword
    return reword("u", **{**dict(before="2027-01-05", apply=False, base_dir=base, today="2027-01-06",
                                 out=lambda line: None), **over})


def test_the_script_counts_and_writes_nothing_without_the_flag(old_book):
    from pathlib import Path
    files = {p: p.read_bytes() for p in Path(old_book).rglob("*.json*")}
    assert _reword(old_book) == {"goal": 1, "holdings": 1, "top_ups": 1, "told_twice": 1, "cause_unknown": 1,
                                 "no_digest": 1, "no_words": 0, "rows": 3, "written": 0}
    assert {p: p.read_bytes() for p in Path(old_book).rglob("*.json*")} == files


def test_the_script_rewords_the_screens_and_a_second_run_finds_nothing(old_book):
    from pathlib import Path
    ledger = Path(old_book) / "u" / "transactions.jsonl"
    before, told = ledger.read_bytes(), Path(old_book) / "u" / "explanations.jsonl"
    old = told.read_bytes()
    assert _reword(old_book, apply=True)["written"] == 3
    assert ledger.read_bytes() == before and told.read_bytes().startswith(old)     # append-only
    rows = explain.ExplanationStore("u", old_book).load()
    assert rows["review:2026-12-16"]["parts"] == explain.review_parts(_dep(), "2026-12-16")
    assert "NITINSPIN (29 shares)" in rows["review:2026-12-28"]["parts"]["did"]
    assert "reworded_on" not in rows["review:2026-12-10"] and "reworded_on" not in rows["txn:s1"]
    assert rows["txn:s0"]["parts"]["why"] == (
        "We sold because the reason we owned it broke: bad news came out on 15 Dec 2026: A director resigned.")
    sent = [{"txn_id": "s0", "reason": GUESS}, {"txn_id": "s1", "reason": GUESS}]
    explain.attach_transactions(sent, rows)
    assert sent[0]["reason"] == (
        "The reason to own the stock broke: bad news came out on 15 Dec 2026: A director resigned. "
        "(Re-worded on 6 Jan 2027: the sentence first kept here was written by a model that had not "
        "been told which reason it was.)")
    assert sent[1]["reason"] == GUESS
    once = told.read_bytes()
    again = _reword(old_book, apply=True)
    assert again["rows"] == again["written"] == 0 and told.read_bytes() == once


def test_the_script_reads_one_user_only(old_book):
    from scripts.reword_reasons import reword
    assert reword("other", before="2027-01-05", apply=True, base_dir=old_book,
                  out=lambda line: None)["written"] == 0
