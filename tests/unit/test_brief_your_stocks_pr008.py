"""PR-008: "Your stocks" at the top of the morning brief.

The invariants are the card's, and every expected result is worked out by
hand from the fixtures, not read back from the code:

- the brief opens with the company events published since the previous brief
  for the user's own holdings (most material first, then the larger holding),
  then their watchlist, then the shelf's ideas, at most 8 lines, and the
  holdings with nothing new collapse into one line;
- an event shown in a recent brief is not shown again, keyed on the event's
  identity, so a later stage worded alike is shown;
- one user's brief, headline and narration never hold another user's holdings,
  watchlist or case;
- with the event store empty or failing the brief still builds and says the
  section is unavailable;
- the text, the HTML and the in-app view show one order (the view's half is
  tests/frontend/no_invented_figures.test.mjs, on the same fixture file);
- the headline opens with the most material company item, and the narration
  runs on advisor.narrate_model with PR-007's checks.

Every transport is fixture-backed: an event store and portfolios in tmp
folders, a stub narrator and a stub delivery channel. The hermetic suite fails
any test that reaches out.
"""
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

import core.delivery.brief as br
from backend.shared.schemas.cases import InvestmentCase, Pillar, PillarChallenge
from backend.shared.schemas.events import CompanyEvent
from backend.shared.schemas.portfolio import Holding, Portfolio, WatchlistItem
from core.events.store import EventStore
from core.portfolio.cases import CaseStore
from core.portfolio.store import PortfolioStore

IST = ZoneInfo("Asia/Kolkata")
FRI, MON, TUE, WED = date(2026, 10, 9), date(2026, 10, 12), date(2026, 10, 13), date(2026, 10, 14)
FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "pr008_brief.json"
_REAL_NARRATOR = br._call_narrator          # the autouse fixture stubs it; one test needs it


# -- fixtures -------------------------------------------------------------------

@pytest.fixture
def events(tmp_path, monkeypatch):
    store = EventStore(base_dir=tmp_path / "events")
    monkeypatch.setattr(br, "_event_store", lambda: store)
    monkeypatch.setattr(br.settings, "EVENTS_ENABLED", True)
    monkeypatch.setattr(br.settings, "DELIVERY_BRIEF_MAX_COMPANY_ITEMS", 8)
    monkeypatch.setattr(br.settings, "DELIVERY_BRIEF_COMPANY_MIN_MATERIALITY", "medium")
    return store


@pytest.fixture(autouse=True)
def _quiet_collectors(monkeypatch):
    """Every other section is empty and nothing reaches a network or a model."""
    monkeypatch.setattr(br, "_before_the_open", lambda on: [])
    monkeypatch.setattr(br, "_read_regime", lambda: {"label": "RISK_OFF"})
    monkeypatch.setattr(br, "_overnight_items", lambda on, recent: ([], {}))
    monkeypatch.setattr(br, "_shelf_events_since", lambda since: [])
    monkeypatch.setattr(br, "_earnings_soon", lambda symbols, on: [])
    monkeypatch.setattr(br, "_ipo_watch", lambda on=None: [])
    monkeypatch.setattr(br, "upcoming_lockin_alerts", lambda on, symbols=None: [])
    monkeypatch.setattr(br, "_active_shelf_symbols", lambda: [])
    monkeypatch.setattr(br, "_call_narrator", lambda prompt: json.dumps(
        {"headline": "A cautious morning for the book.", "overnight_notes": []}))


def _run(store: EventStore, at: str, status: str = "ok") -> None:
    store.append_run({"slot": "morning", "started_at": at, "status": status})


def _ev(symbol, eid, what, *, category="order", direction="positive", materiality="high",
        source="nse_announcement", published="2026-10-12T07:30:00+05:30"):
    return CompanyEvent(id=eid, symbol=symbol, what=what, category=category, direction=direction,
                        materiality=materiality, source=source, published_at=published,
                        fetched_at="2026-10-12T08:15:00+05:30")


def _holding(symbol, qty=100.0, cost=100.0, bought="2026-09-01"):
    return Holding(symbol=symbol, sector="x", qty=qty, avg_buy_price=cost, adj_avg_price=cost,
                   adj_qty=qty, buy_date=bought)


def _user(tmp_path, user_id, holdings, watch=(), closes=None) -> PortfolioStore:
    store = PortfolioStore(user_id=user_id, base_dir=str(tmp_path / "portfolio"))
    store.save(Portfolio(user_id=user_id, holdings=list(holdings),
                         watchlist=[WatchlistItem(symbol=s, added="2026-09-01") for s in watch]))
    store.save_digest({"date": "2026-10-09", "user_id": user_id, "portfolio_value": 0.0,
                       "total_pnl_pct": 0.0, "escalations": [],
                       "holdings": [{"symbol": s, "verdict": "HOLD", "close": c, "pnl_pct": 0.0,
                                     "reason": "", "notes": []}
                                    for s, c in (closes or {}).items()]})
    return store


def _build(store: PortfolioStore, on: date, *, save=True) -> dict:
    """Build `on`'s brief as the 08:50 job does, stamped 08:50 IST that day."""
    brief = br.build_morning_brief(store.user_id, on, store=store)
    brief["generated_at"] = datetime(on.year, on.month, on.day, 8, 50, tzinfo=IST).isoformat()
    if save:
        store.save_brief(brief)
    return brief


def _bullets(text: str) -> list[str]:
    return re.findall(r"^  • (\S+)", text, flags=re.M)


# -- the order: holdings by materiality then weight, then the quiet line ---------

def test_ten_holdings_three_with_news_lists_them_first_then_the_other_seven(tmp_path, events):
    # Ten holdings of 100 shares; their weights follow the closes below.
    closes = {"H01": 50.0, "H02": 60.0, "H03": 300.0, "H04": 70.0, "H05": 200.0,
              "H06": 80.0, "H07": 90.0, "H08": 100.0, "H09": 110.0, "H10": 120.0}
    store = _user(tmp_path, "u1", [_holding(s) for s in closes], closes=closes)
    _run(events, "2026-10-12T08:15:00+05:30")
    events.append_new("H03", [_ev("H03", "a3", "H03 appoints a new chief financial officer.",
                                  category="management", materiality="medium")])
    events.append_new("H07", [_ev("H07", "a7", "H07 wins a ₹120 crore order from the railways.")])
    events.append_new("H05", [_ev("H05", "a5", "H05 wins a ₹900 crore metro order.")])

    brief = _build(store, MON)
    ys = brief["your_stocks"]
    # High before medium; between the two high ones, the larger holding (H05 at
    # 200 against H07 at 90) first. H03 is the largest holding but only medium.
    assert [i["symbol"] for i in ys["items"]] == ["H05", "H07", "H03"]
    assert (ys["holdings"], ys["quiet"], ys["more"]) == (10, 7, 0)

    text = br.render_brief_text(brief)
    assert _bullets(text)[:3] == ["H05", "H07", "H03"]
    assert text.index("H03 appoints") < text.index("No news on your other 7 holdings.")
    html = br.render_brief_html(brief)
    html = html[html.index(">Your stocks"):]
    assert html.index("H05 wins") < html.index("H07 wins") < html.index("H03 appoints") \
        < html.index("No news on your other 7 holdings.")
    # The headline opens with the most material company item.
    assert brief["headline"].startswith("H05: H05 wins a ₹900 crore metro order.")


def test_holdings_come_before_the_watchlist_and_the_shelf_whatever_the_materiality(
        tmp_path, events, monkeypatch):
    store = _user(tmp_path, "u1", [_holding("HELD")], watch=["WATCHED"], closes={"HELD": 100.0})
    monkeypatch.setattr(br, "_active_shelf_symbols", lambda: ["IDEA", "HELD"])
    _run(events, "2026-10-12T08:15:00+05:30")
    events.append_new("HELD", [_ev("HELD", "h1", "HELD files a routine outcome.",
                                   category="other", materiality="medium")])
    events.append_new("WATCHED", [_ev("WATCHED", "w1", "WATCHED gets a tax demand.",
                                      category="regulatory", direction="negative")])
    events.append_new("IDEA", [_ev("IDEA", "i1", "IDEA announces a buyback.",
                                   category="corporate_action")])
    ys = _build(store, MON)["your_stocks"]
    assert [(i["symbol"], i["group"]) for i in ys["items"]] == [
        ("HELD", "holding"), ("WATCHED", "watchlist"), ("IDEA", "shelf")]
    text = br.render_brief_text({"date": "2026-10-12", "your_stocks": ys})
    assert "WATCHED (watchlist) — Regulator · Mon 12 Oct" in text
    assert "IDEA (shelf idea) — Corporate action · Mon 12 Oct" in text


def test_at_most_eight_lines_and_the_rest_are_counted(tmp_path, events):
    syms = [f"S{n:02d}" for n in range(1, 11)]
    store = _user(tmp_path, "u1", [_holding(s) for s in syms], closes={s: 100.0 for s in syms})
    _run(events, "2026-10-12T08:15:00+05:30")
    for s in syms:
        events.append_new(s, [_ev(s, f"e-{s}", f"{s} wins an order.")])
    ys = _build(store, MON)["your_stocks"]
    assert len(ys["items"]) == 8 and ys["more"] == 2 and ys["quiet"] == 0
    assert "2 more company items are not shown." in br.render_brief_text(
        {"date": "2026-10-12", "your_stocks": ys})


def test_routine_undated_ahead_and_stale_events_take_no_line(tmp_path, events):
    store = _user(tmp_path, "u1", [_holding("AAA")], closes={"AAA": 100.0})
    _run(events, "2026-10-12T08:15:00+05:30")
    events.append_new("AAA", [
        _ev("AAA", "low", "AAA publishes its newspaper notice.", category="other",
            materiality="low"),
        _ev("AAA", "nodate", "AAA wins an order.", published=None),
        _ev("AAA", "ahead", "AAA wins a later order.", published="2026-10-13T10:00:00+05:30"),
        # Monday's floor is the previous trading day, Friday 9 Oct.
        _ev("AAA", "stale", "AAA wins an old order.", published="2026-10-08"),
        _ev("AAA", "fri", "AAA wins Friday's order.", published="2026-10-09"),
    ])
    ys = _build(store, MON)["your_stocks"]
    assert [i["event_key"]["ids"] for i in ys["items"]] == [["fri"]]
    c = ys["counts"]
    assert (c["routine"], c["undated"], c["ahead"], c["stale"], c["shown"]) == (1, 1, 1, 1, 1)


# -- no repeats, keyed on the event itself ---------------------------------------

def test_an_event_shown_yesterday_is_not_shown_again_but_a_new_filing_is(tmp_path, events):
    store = _user(tmp_path, "u1", [_holding("AAA")], closes={"AAA": 100.0})
    _run(events, "2026-10-12T08:15:00+05:30")
    events.append_new("AAA", [_ev("AAA", "nse-1", "AAA's board approves Q2 results.",
                                  category="results")])
    monday = _build(store, MON)
    assert [i["symbol"] for i in monday["your_stocks"]["items"]] == ["AAA"]

    # After Monday's brief: another outlet's copy of the same story, and a
    # second NSE filing on the same results the same day.
    _run(events, "2026-10-12T18:30:00+05:30")
    events.append_new("AAA", [
        _ev("AAA", "news-1", "AAA reports Q2 results.", category="results", source="news",
            published="2026-10-12"),
        _ev("AAA", "nse-2", "AAA files its Q2 investor presentation.", category="results",
            published="2026-10-12T17:10:00+05:30"),
    ])
    tuesday = _build(store, TUE)["your_stocks"]
    # The shown event and the news copy are not shown; the new filing is.
    assert [i["event_key"]["ids"] for i in tuesday["items"]] == [["nse-2"]]
    assert tuesday["counts"]["repeats"] == 2


def test_a_later_stage_worded_alike_is_shown(tmp_path, events):
    proposes = "Board proposes a final dividend of ₹5 per share."
    declares = "Board declares a final dividend of ₹5 per share."
    # PR-003's headline rule, reused unchanged, would call the later stage a repeat.
    stop = frozenset(br.settings.DELIVERY_BRIEF_OVERNIGHT_STOPWORDS)
    assert br._repeats(br._story_key(declares, [], stop), br._story_key(proposes, [], stop),
                       br.settings.DELIVERY_BRIEF_OVERNIGHT_REPEAT_MIN_SHARED,
                       br.settings.DELIVERY_BRIEF_OVERNIGHT_REPEAT_MAX_NEW_SHARE)

    store = _user(tmp_path, "u1", [_holding("DIVCO")], closes={"DIVCO": 100.0})
    _run(events, "2026-10-12T08:15:00+05:30")
    events.append_new("DIVCO", [_ev("DIVCO", "p1", proposes, category="corporate_action",
                                    published="2026-10-09T18:00:00+05:30")])
    assert _build(store, MON)["your_stocks"]["items"][0]["what"] == proposes

    _run(events, "2026-10-14T08:15:00+05:30")
    events.append_new("DIVCO", [_ev("DIVCO", "d1", declares, category="corporate_action",
                                    published="2026-10-13T17:00:00+05:30")])
    wednesday = _build(store, WED)["your_stocks"]
    assert [i["what"] for i in wednesday["items"]] == [declares]


def test_one_company_type_and_day_is_one_line_naming_its_related_items(tmp_path, events):
    store = _user(tmp_path, "u1", [_holding("RES")], closes={"RES": 100.0})
    _run(events, "2026-10-12T08:15:00+05:30")
    events.append_new("RES", [
        _ev("RES", "n1", "RES posts a 12% rise in profit.", category="results", source="news",
            published="2026-10-12"),
        _ev("RES", "f1", "RES's board approves Q2 results; profit up 12%.", category="results",
            published="2026-10-12T07:00:00+05:30"),
        _ev("RES", "n2", "RES beats estimates.", category="results", source="news",
            materiality="medium", published="2026-10-12"),
    ])
    ys = _build(store, MON)["your_stocks"]
    # The filing leads (most material, a filing before news); all three ids are remembered.
    assert len(ys["items"]) == 1
    item = ys["items"][0]
    assert item["what"] == "RES's board approves Q2 results; profit up 12%."
    assert item["related"] == 2 and item["event_key"]["ids"] == ["f1", "n1", "n2"]
    assert "RES — Results · Mon 12 Oct (+2 related)" in br.render_brief_text(
        {"date": "2026-10-12", "your_stocks": ys})


def test_an_event_filed_under_another_company_is_never_shown_there(tmp_path, events):
    store = _user(tmp_path, "u1", [_holding("AAA")], closes={"AAA": 100.0})
    _run(events, "2026-10-12T08:15:00+05:30")
    events.base_dir.mkdir(parents=True, exist_ok=True)
    stray = _ev("BBB", "x1", "BBB wins an order.")
    (events.base_dir / "AAA.jsonl").write_text(stray.model_dump_json() + "\n", encoding="utf-8")
    ys = _build(store, MON)["your_stocks"]
    assert ys["items"] == [] and ys["counts"]["foreign"] == 1
    assert "BBB" not in br.render_brief_text(_build(store, MON, save=False))


# -- who can see what ------------------------------------------------------------

def _two_users(tmp_path, events, monkeypatch):
    monkeypatch.setattr(br, "_active_shelf_symbols", lambda: ["SHELFCO"])
    u1 = _user(tmp_path, "u1", [_holding("ALPHA")], watch=["BETA"], closes={"ALPHA": 100.0})
    u2 = _user(tmp_path, "u2", [_holding("GAMMA")], watch=["DELTA"], closes={"GAMMA": 100.0})
    _run(events, "2026-10-12T08:15:00+05:30")
    for s in ("ALPHA", "BETA", "GAMMA", "DELTA", "SHELFCO"):
        events.append_new(s, [_ev(s, f"e-{s}", f"{s} wins a large order.")])
    for store, sym, claim in ((u1, "ALPHA", "Alpha's order book keeps growing."),
                              (u2, "GAMMA", "Gamma's order book keeps growing.")):
        CaseStore(store.user_id, base_dir=str(tmp_path / "portfolio")).append(InvestmentCase(
            symbol=sym, user_id=store.user_id, opened_on="2026-09-01", entry_price=100.0,
            pillars=[Pillar(claim=claim, watch_categories=["order"])], written="after_purchase",
            author="deterministic", buy_path="backfill", created_at="2026-09-02T10:00:00+05:30",
            as_of="2026-09-02T10:00:00+05:30"))
    return u1, u2


def test_a_user_sees_only_their_own_holdings_watchlist_and_case(tmp_path, events, monkeypatch):
    u1, u2 = _two_users(tmp_path, events, monkeypatch)
    prompts: list[str] = []

    def narrator(prompt):
        prompts.append(prompt)
        return json.dumps({"headline": "Orders lift the book.", "overnight_notes": []})
    monkeypatch.setattr(br, "_call_narrator", narrator)

    for store, own, others in ((u1, {"ALPHA", "BETA"}, ("GAMMA", "DELTA", "Gamma's")),
                               (u2, {"GAMMA", "DELTA"}, ("ALPHA", "BETA", "Alpha's"))):
        brief = _build(store, MON)
        shown = {i["symbol"] for i in brief["your_stocks"]["items"]}
        assert shown == own | {"SHELFCO"}             # shelf ideas are shared market facts
        rendered = br.render_brief_text(brief) + br.render_brief_html(brief) + json.dumps(
            br.enrich_brief_for_api(brief)) + prompts[-1]
        for other in others:
            assert other not in rendered, (store.user_id, other)
    case_lines = [i["case"] for i in _build(u1, MON, save=False)["your_stocks"]["items"]]
    assert case_lines == ["Bears on the case: Alpha's order book keeps growing.", "", ""]


# -- why it matters to the case --------------------------------------------------

def test_the_case_clause_comes_from_the_holdings_own_case(tmp_path, events):
    store = _user(tmp_path, "u1", [_holding("CASECO")], closes={"CASECO": 100.0})
    pillars = [Pillar(claim="Margins stay above 20%.", watch_categories=["guidance"]),
               Pillar(claim="The order book keeps growing.", watch_categories=["order"],
                      status="challenged",
                      challenges=[PillarChallenge(event_id="old-cut", published_at="2026-10-09",
                                                  source="nse_announcement", category="order",
                                                  what="An order was cut.", on="2026-10-09",
                                                  why="negative order event")])]
    CaseStore("u1", base_dir=str(tmp_path / "portfolio")).append(InvestmentCase(
        symbol="CASECO", user_id="u1", opened_on="2026-09-01", entry_price=100.0, pillars=pillars,
        written="after_purchase", author="deterministic", buy_path="backfill",
        created_at="2026-09-02T10:00:00+05:30", as_of="2026-09-02T10:00:00+05:30"))
    case = CaseStore("u1", base_dir=str(tmp_path / "portfolio")).latest("CASECO", "2026-09-01")
    ev = lambda **k: _ev("CASECO", k.pop("eid", "e"), "x", **k)
    # A recorded challenge, a negative watched event, a positive one, results
    # (which test every pillar), and a category no pillar watches.
    assert br._case_clause(case, ev(eid="old-cut")) == \
        "Against the case: The order book keeps growing."
    assert br._case_clause(case, ev(category="order", direction="negative")) == \
        "Against the case: The order book keeps growing."
    assert br._case_clause(case, ev(category="order", direction="negative",
                                    materiality="low")) == \
        "Bears on the case: The order book keeps growing."
    assert br._case_clause(case, ev(category="guidance")) == \
        "Bears on the case: Margins stay above 20%."
    assert br._case_clause(case, ev(category="results", direction="negative")) == \
        "Against the case: Margins stay above 20%."
    assert br._case_clause(case, ev(category="management", direction="negative")) == ""
    assert br._case_clause(None, ev(category="order")) == ""


# -- the event store empty or failing --------------------------------------------

def _section(text: str) -> str:
    start = text.index("YOUR STOCKS")
    return text[start:text.index("\n\n", start)]


@pytest.mark.parametrize("setup, reason", [
    ("empty", "the company-event feed has not run since the last brief"),
    ("raises", "the company-event store could not be read"),
    ("off", "the company-event feed is off"),
    ("failed_run", "the company-event feed failed in every run since the last brief"),
    ("run_before_last_brief", "the company-event feed has not run since the last brief"),
])
def test_with_the_event_store_empty_or_failing_the_brief_builds_and_says_so(
        tmp_path, events, monkeypatch, setup, reason):
    store = _user(tmp_path, "u1", [_holding("AAA")], closes={"AAA": 100.0})
    if setup != "empty":
        events.append_new("AAA", [_ev("AAA", "e1", "AAA wins an order.")])
    if setup == "raises":
        def boom():
            raise OSError("disk unreadable")
        monkeypatch.setattr(br, "_event_store", boom)
    elif setup == "off":
        monkeypatch.setattr(br.settings, "EVENTS_ENABLED", False)
    elif setup == "failed_run":
        _run(events, "2026-10-12T08:15:00+05:30", status="failed")
    elif setup == "run_before_last_brief":
        _run(events, "2026-10-09T08:15:00+05:30")
        store.save_brief({"date": "2026-10-09", "kind": "morning_brief", "headline": "h",
                          "generated_at": "2026-10-09T08:50:00+05:30"})
    brief = _build(store, MON)
    ys = brief["your_stocks"]
    assert ys["available"] is False and ys["items"] == [] and ys["unavailable"] == reason
    text = br.render_brief_text(brief)
    assert _section(text) == f"YOUR STOCKS\n  Company news is unavailable today: {reason}."
    assert "No news" not in text                       # never "no news" when nothing was read
    assert "YOUR PORTFOLIO" in text and brief["headline"]
    assert "Company news is unavailable today" in br.render_brief_html(brief)


def test_one_unreadable_stock_is_named_and_the_others_still_show(tmp_path, events, monkeypatch):
    store = _user(tmp_path, "u1", [_holding("AAA"), _holding("BBB"), _holding("CCC")],
                  closes={"AAA": 100.0, "BBB": 100.0, "CCC": 100.0})
    _run(events, "2026-10-12T08:15:00+05:30", status="partial")
    events.append_new("AAA", [_ev("AAA", "e1", "AAA wins an order.")])
    real = events.load

    def load(symbol):
        if symbol == "BBB":
            raise OSError("bad file")
        return real(symbol)
    monkeypatch.setattr(events, "load", load)
    ys = _build(store, MON)["your_stocks"]
    assert [i["symbol"] for i in ys["items"]] == ["AAA"]
    assert ys["unread"] == ["BBB"] and ys["quiet"] == 1
    assert br._your_stocks_notes(ys) == [
        "No news on your other holding.", "Not read today: BBB.",
        "Some company sources did not answer in the last check."]


def test_no_news_at_all_says_so_for_every_holding(tmp_path, events):
    store = _user(tmp_path, "u1", [_holding("AAA"), _holding("BBB")],
                  closes={"AAA": 100.0, "BBB": 100.0})
    _run(events, "2026-10-12T08:15:00+05:30")
    ys = _build(store, MON)["your_stocks"]
    assert ys["available"] and ys["items"] == []
    assert br._your_stocks_notes(ys) == ["No news on your 2 holdings."]


# -- the narration -----------------------------------------------------------------

@pytest.mark.parametrize("answer, kept", [
    ("Orders lift the book while the market stays cautious.", True),
    ("The RISK_OFF mood weighs on the book.", False),            # a code
    ("The market regime is cautious today.", False),             # a banned word
    ("The book is up 12% on the orders.", False),                # a figure no fact has
    ("Seven companies reported news overnight.", False),         # a number in words, ungrounded
    ("Our advice is to stay cautious.", False),
    ("Calm. Steady. Quiet. Done.", False),                        # over three sentences
])
def test_the_narration_is_checked_and_the_headline_opens_with_the_top_item(
        tmp_path, events, monkeypatch, answer, kept):
    store = _user(tmp_path, "u1", [_holding("AAA")], closes={"AAA": 100.0})
    _run(events, "2026-10-12T08:15:00+05:30")
    events.append_new("AAA", [_ev("AAA", "e1", "AAA wins a ₹500 crore order.")])
    monkeypatch.setattr(br, "_call_narrator", lambda prompt: json.dumps(
        {"headline": answer, "overnight_notes": []}))
    brief = _build(store, MON, save=False)
    lead = "AAA: AAA wins a ₹500 crore order."
    assert brief["headline"].startswith(lead)
    rest = brief["headline"][len(lead):].strip()
    if kept:
        assert rest == answer and brief["narration"]["source"] == "model"
    else:
        assert rest == br._fallback_headline(brief) and brief["narration"]["source"] == "fallback"
        assert brief["narration"]["rejected"]
        assert "RISK_OFF" not in brief["headline"]       # the fallback names the mood plainly


def test_the_narration_runs_on_the_narrate_model_with_the_facts(monkeypatch):
    """The call itself: advisor.narrate_model (PR-007's tier), the user's
    company items in the prompt, a note with an ungrounded figure blanked."""
    seen = {}

    class _Resp:
        usage = None

        def __init__(self, content):
            self.choices = [type("C", (), {"message": type("M", (), {"content": content})()})()]

    class _Client:
        def with_options(self, **k):
            return self

        class chat:
            class completions:
                @staticmethod
                def create(**kw):
                    seen.update(kw)
                    return _Resp(json.dumps({"headline": "Orders lead the morning.",
                                             "overnight_notes": ["Crude up 5% hurts paint makers.",
                                                                 "Crude up 9% hurts airlines."]}))
    import services.clients.llm_client as llm
    monkeypatch.setattr(br, "_call_narrator", _REAL_NARRATOR)
    monkeypatch.setattr(llm, "get_llm_client", lambda: _Client())
    monkeypatch.setattr(llm, "record_llm_call", lambda *a, **k: None)
    monkeypatch.setattr(br.settings, "ADVISOR_NARRATE_MODEL", "narrate-tier-model")
    brief = {"portfolio": None, "advisor_flags": [], "regime": {"label": "RISK_OFF"},
             "your_stocks": {"items": [{"symbol": "AAA", "what": "AAA wins an order."}]},
             "overnight": [{"headline": "Crude jumps 5% on supply fears"},
                           {"headline": "Fed holds rates"}],
             "earnings_soon": [], "discovery_adds": []}
    headline, notes = br._narrate_brief(brief)
    assert seen["model"] == "narrate-tier-model"
    prompt = seen["messages"][0]["content"]
    assert "- AAA: AAA wins an order." in prompt and "Market mood: Cautious" in prompt
    assert "RISK_OFF" not in prompt
    assert headline == "Orders lead the morning."
    assert notes == ["Crude up 5% hurts paint makers.", ""]      # 9% is no fact's figure


# -- the three renderers show one order ---------------------------------------------

_TEXT_TITLES = {"summary": "SUMMARY", "portfolio": "YOUR PORTFOLIO", "your_stocks": "YOUR STOCKS",
                "needs_attention": "NEEDS ATTENTION", "before_the_open": "BEFORE THE OPEN",
                "market_news": "MARKET NEWS", "market_conditions": "MARKET CONDITIONS",
                "ideas": "IDEAS THE TOOL", "ipo_watch": "IPO WATCH", "lockin": "LOCK-IN EXPIRIES"}
_HTML_TITLES = {"summary": None, "portfolio": ">Your portfolio<", "your_stocks": ">Your stocks",
                "needs_attention": ">Needs attention<", "before_the_open": ">Before the open",
                "market_news": ">Market news", "market_conditions": ">Market conditions<",
                "ideas": ">Ideas the tool", "ipo_watch": ">IPO watch", "lockin": ">Lock-in expiries<"}


def test_text_and_html_show_every_section_in_one_order():
    brief = json.loads(FIXTURE.read_text(encoding="utf-8"))
    text, html = br.render_brief_text(brief), br.render_brief_html(brief)
    at_text = [text.index(_TEXT_TITLES[s]) for s in br.SECTION_ORDER]
    assert at_text == sorted(at_text)
    at_html = [html.index(_HTML_TITLES[s]) for s in br.SECTION_ORDER if _HTML_TITLES[s]]
    assert at_html == sorted(at_html)
    assert html.index(brief["headline"]) < at_html[0]
    # Inside "Your stocks": the lines, the notes, then the results due.
    for rendered, title in ((text, "YOUR STOCKS"), (html, ">Your stocks")):
        seg = rendered[rendered.index(title):]
        assert seg.index("TCS wins") < seg.index("INFY board") < seg.index("HDFCBANK (watchlist)") \
            < seg.index("No news on your other 4 holdings.") < seg.index("Results due")


def test_the_view_fixture_is_what_the_server_sends():
    """The browser test feeds tests/fixtures/pr008_brief.json to the view as
    GET /delivery/brief/latest; its derived strings must be the server's."""
    brief = json.loads(FIXTURE.read_text(encoding="utf-8"))
    sent = br.enrich_brief_for_api(brief)["your_stocks"]
    assert [i["head"] for i in sent["items"]] == [i["head"] for i in brief["your_stocks"]["items"]]
    assert sent["notes"] == brief["your_stocks"]["notes"]
    assert sent["since_plain"] == brief["your_stocks"]["since_plain"]


# -- the 08:50 job, end to end, two users ---------------------------------------------

def test_the_0850_job_end_to_end_for_two_users(tmp_path, events, monkeypatch):
    u1, u2 = _two_users(tmp_path, events, monkeypatch)
    monkeypatch.setattr(br.settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "portfolio"))
    monkeypatch.setattr(br.settings, "DELIVERY_BRIEF_HTML_ENABLED", True)
    monkeypatch.setattr(br, "is_trading_day", lambda d: True)
    monkeypatch.setattr(br, "active_user_ids", lambda: ["u1", "u2"])
    sent: list[dict] = []
    monkeypatch.setattr(br, "deliver", lambda title, text, **kw: sent.append(
        {"title": title, "text": text, **kw}))

    assert br.run_morning_brief(MON) == {"status": "completed", "users": 2, "users_due": 2,
                                         "date": "2026-10-12"}
    by_user = {s["user_id"]: s for s in sent}
    assert set(by_user) == {"u1", "u2"}
    for uid, own, other in (("u1", "ALPHA", "GAMMA"), ("u2", "GAMMA", "ALPHA")):
        body = by_user[uid]["text"] + by_user[uid]["html_body"]
        assert own in body and "SHELFCO" in body and other not in body
        stored = PortfolioStore(user_id=uid, base_dir=str(tmp_path / "portfolio")).load_latest_brief()
        assert stored["your_stocks"]["items"][0]["symbol"] == own
        assert stored["headline"].startswith(f"{own}: {own} wins a large order.")

    # The next day, after a new feed run, nothing already told is told again.
    _run(events, datetime.now(timezone.utc).astimezone(IST).isoformat())
    sent.clear()
    br.run_morning_brief(TUE)
    for s in sent:
        assert "wins a large order" not in s["text"]
        assert "No news on your 1 holding." in s["text"]
