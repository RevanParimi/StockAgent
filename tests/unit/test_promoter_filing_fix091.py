"""FIX-091: a promoter's Regulation 29 filing is read by what its row holds, and
beside what the company's other promoters filed for the same days.

Two faults, both found by FIX-081 on NSE's list of the year to 25 Dec 2026:

- A family's transfer filed as "Others" sold the holding. A father gives 4% to
  a family trust: his filing says "sold", the trust's says "acquired", the same
  shares on the same day. The promoters own what they did.
- NSE marks a filing with two sides "Both", mostly with one row for each side.
  A row holding only a sale was read as a purchase, without its size, so a
  real promoter sale was missed.

The review is Friday 13 November 2026, of a stock held since 1 October. A filing
of Thursday evening is the first it can act on. Every expected figure is worked
out by hand from the rows: the company has 10,00,00,000 shares, so 10,00,000
shares are 1%.
"""
from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from backend.shared.schemas.cases import InvestmentCase, Pillar
from backend.shared.schemas.portfolio import Holding
from core.events import disclosures as dz
from core.events.store import EventStore
from core.portfolio import cases as C
from core.portfolio import exit_shadow as xs
from core.portfolio.advisor import AdvisorSignals, decide

IST = ZoneInfo("Asia/Kolkata")
THURSDAY, REVIEW, MONDAY = date(2026, 11, 12), date(2026, 11, 13), date(2026, 11, 16)
DAY = "10-NOV-2026 to 10-NOV-2026"


def _row(who, *, sold=None, bought=None, side=None, mode="Others", days=DAY, promoter="Y",
         filed="12-Nov-2026 17:08", n=1, reg="Reg29(2)", symbol="AAA"):
    """One row of NSE's list: `sold` and `bought` in % of the company."""
    def shares(pct):
        return None if pct is None else str(round(pct * 1_000_000))

    def percent(pct):
        return None if pct is None else f"{pct:g}"

    if side is None:
        side = "Sale" if sold is not None else "Acquisition"
    return {"acqSaleType": side, "acqType": "Equity shares", "acquirerDate": days,
            "acquirerName": who, "acquisitionMode": mode, "application_no": str(1000 + n),
            "noOfShareSale": shares(sold), "totSaleShare": percent(sold),
            "noOfShareAcq": shares(bought), "totAcqShare": percent(bought),
            "noOfShareAft": "5000000", "totAftShare": "5", "promoterType": promoter,
            "regType": reg, "remarks": None, "symbol": symbol, "sysTime": filed, "timestamp": filed}


FATHER = _row("Ramesh Kumar", sold=4, n=1)
TRUST = _row("Kumar Family Trust", bought=4, n=2)


def _typed(*rows):
    """The rows as the feed types them (Monday morning's clock, so none is ahead)."""
    now = datetime(2026, 11, 16, 8, 15, tzinfo=IST)
    out = []
    for code in sorted({r["symbol"] for r in rows}):
        events, _, ahead = dz.sast_events([r for r in rows if r["symbol"] == code], code, code, now,
                                          now.isoformat(), date(2026, 11, 1))
        assert ahead == 0
        out += events
    return out


def _review(tmp_path, *rows, on=REVIEW, stored=()):
    """(the evidence, the verdict) of `on`'s review with the rows' events in
    the store, under the evidence rule: a flat stock, so only a filing sells it."""
    store = EventStore(tmp_path)
    for event in [*_typed(*rows), *stored]:
        store.append_new(event.symbol, [event])
    held = Holding(symbol="AAA", sector="automobile", qty=10, avg_buy_price=500.0,
                   adj_avg_price=500.0, adj_qty=10, buy_date="2026-10-01")
    evidence = xs.EvidenceReader(event_store=store, score_records=lambda s: []).read(held, on)
    signals = AdvisorSignals(symbol="AAA", sector="automobile", close=500.0, atr_stop_pct=12.0,
                             unrealised_pnl_pct=0.0, holding_age_days=43,
                             forecast_gate="actionable")
    advice = decide(signals, held, "balanced", exit_rule="evidence", evidence=evidence)
    assert (advice.verdict == "EXIT") == bool(evidence.negative_events)
    return evidence, advice.verdict


def _read(tmp_path, *rows):
    """{the filer: its event} as the screens read them (`EventStore.read`)."""
    store = EventStore(tmp_path)
    for event in _typed(*rows):
        store.append_new(event.symbol, [event])
    return {e.facts["acquirer"]: e for e in store.read("AAA")}


# -- The first fault: a family's transfer filed as "Others" -----------------------------------

def test_a_sale_the_familys_trust_took_does_not_sell_the_holding(tmp_path):
    evidence, verdict = _review(tmp_path, FATHER, TRUST)
    assert verdict == "HOLD" and evidence.negative_events == []


def test_the_same_sale_alone_sells_it_as_before(tmp_path):
    evidence, verdict = _review(tmp_path, FATHER)
    assert verdict == "EXIT"
    assert [e["id"] for e in evidence.negative_events] == ["nsesast:1001"]


def test_both_sides_are_neutral_and_say_why(tmp_path):
    seen = _read(tmp_path, FATHER, TRUST)
    father, trust = seen["Ramesh Kumar"], seen["Kumar Family Trust"]
    assert (father.direction, father.materiality) == ("neutral", "high")    # its size still shows it
    assert (trust.direction, trust.materiality) == ("neutral", "high")
    assert father.what == (
        "Ramesh Kumar (promoter group) sold 4.00% of the company (40,00,000 shares) on 10 Nov 2026 "
        "and now holds 5.00%. SAST Regulation 29(2) filing, filed with NSE on 12 Nov 2026. "
        "Promoters bought 40,00,000 shares on the same days, so this is not read as promoter selling.")
    assert trust.what.endswith(
        "Promoters sold 40,00,000 shares on the same days, so this is not read as promoter buying.")


def test_the_file_keeps_each_event_as_it_was_filed(tmp_path):
    """An event is stored once. The pair is worked out at each reading."""
    _read(tmp_path, FATHER, TRUST)
    assert [e.direction for e in EventStore(tmp_path).load("AAA")] == ["negative", "positive"]


@pytest.mark.parametrize("mode", ["Others", "Open Market", "Inter-se transfer", None])
def test_it_does_not_matter_how_the_other_side_was_filed(tmp_path, mode):
    trust = _row("Kumar Family Trust", bought=4, n=2, mode=mode)
    assert _review(tmp_path, FATHER, trust)[1] == "HOLD"


def test_a_sale_filed_as_open_market_is_read_the_same_way(tmp_path):
    """20 Jul 2026, WAAREEENER: 44.14% given to a family trust was filed as "Open Market"."""
    father = _row("Ramesh Kumar", sold=4, n=1, mode="Open Market")
    assert _review(tmp_path / "a", father, TRUST)[1] == "HOLD"
    assert _review(tmp_path / "b", father)[1] == "EXIT"


@pytest.mark.parametrize("rows", [
    # Three of the family give to one trust.
    [_row("A Kumar", sold=2.5, n=1), _row("B Kumar", sold=3, n=2), _row("C Kumar", sold=0.5, n=3),
     _row("Trust", bought=6, n=4)],
    # One gives to two sons, the same number to each.
    [_row("A Kumar", sold=5, n=1), _row("B Kumar", bought=2.5, n=2), _row("C Kumar", bought=2.5, n=3)],
    # The promoters bought more than they sold.
    [_row("A Kumar", sold=2.5, n=1), _row("New Promoter Ltd", bought=9, n=2)],
    # One filing sent twice, by the same person for the same shares.
    [_row("A Kumar", sold=4, n=1), _row("A  KUMAR", sold=4, n=2, filed="12-Nov-2026 18:30"),
     _row("Trust", bought=4, n=3)],
])
def test_what_the_family_sold_and_bought_is_added_up(tmp_path, rows):
    assert _review(tmp_path, *rows)[1] == "HOLD"


@pytest.mark.parametrize("other", [
    _row("Some Fund", bought=4, n=2, promoter="N"),                             # an outsider took them
    _row("Trust", bought=4, n=2, days="09-NOV-2026 to 09-NOV-2026"),            # another day
    _row("Trust", bought=4, n=2, days="01-JUN-2026 to 10-NOV-2026"),            # months of buying
    _row("Trust", bought=4, n=2, days="10-NOV-2026 to 12-NOV-2026"),            # it ended on another day
    _row("Trust", bought=4, n=2, days=""),                                      # no day given
    _row("Trust", bought=4, n=2, mode="Preferential Allotment"),                # new shares, from the
    _row("Trust", bought=4, n=2, mode="Rights Issue"),                          # company itself
    _row("Trust", bought=4, n=2, mode="Public Issue"),
    _row("Trust", bought=4, n=2, symbol="BBB"),                                 # another company
    _row("Kumar", sold=4, n=2),                                                 # another sale
    _row("Trust", bought=2, n=2),                                               # half of them: 2% left
])
def test_a_sale_nothing_answers_still_sells(tmp_path, other):
    assert _review(tmp_path, FATHER, other)[1] == "EXIT"


def test_two_filings_without_days_do_not_answer_each_other(tmp_path):
    """Nothing says that the two were one transfer."""
    rows = [_row("Ramesh Kumar", sold=4, n=1, days=""), _row("Kumar Family Trust", bought=4, n=2, days="")]
    assert _review(tmp_path, *rows)[1] == "EXIT"


def test_another_companys_purchase_answers_nothing_in_one_list():
    """The store has a file for each stock, but the exit rule takes any list of events and a symbol."""
    events = _typed(FATHER, _row("Kumar Family Trust", bought=4, n=2, symbol="BBB"))
    assert {e.symbol: e.direction for e in dz.beside_other_promoters(events)} == {
        "AAA": "negative", "BBB": "positive"}
    assert [e.symbol for e in xs.recent_negative_events(events, "AAA", REVIEW)] == ["AAA"]
    assert xs.recent_negative_events(_typed(FATHER, TRUST), "AAA", REVIEW) == []


def test_one_purchase_answers_one_sale_not_two(tmp_path):
    """Two promoters sell 4% each and one trust buys 4%: 4% left the family."""
    evidence, verdict = _review(tmp_path, FATHER, _row("Suresh Kumar", sold=4, n=3), TRUST)
    assert verdict == "EXIT" and len(evidence.negative_events) == 2
    seen = _read(tmp_path / "read", FATHER, _row("Suresh Kumar", sold=4, n=3), TRUST)
    assert seen["Ramesh Kumar"].what == _typed(FATHER)[0].what          # as filed, no word added
    assert seen["Kumar Family Trust"].direction == "neutral"            # the family did not buy


def test_a_purchase_filed_twice_answers_one_sale(tmp_path):
    again = _row("KUMAR FAMILY TRUST.", bought=4, n=4, filed="12-Nov-2026 18:30")
    assert _review(tmp_path, FATHER, _row("Suresh Kumar", sold=4, n=3), TRUST, again)[1] == "EXIT"


@pytest.mark.parametrize("bought, size, verdict", [
    (3.99, "low", "HOLD"),          # 0.01% left the family
    (3, "medium", "HOLD"),          # 1.00%
    (2.01, "medium", "HOLD"),       # 1.99%
    (2, "high", "EXIT"),            # 2.00%
    (1, "high", "EXIT"),
])
def test_a_sale_counts_for_what_the_family_sold_in_all(tmp_path, bought, size, verdict):
    trust = _row("Kumar Family Trust", bought=bought, n=2)
    assert _review(tmp_path, FATHER, trust)[1] == verdict
    event = _read(tmp_path / "read", FATHER, trust)["Ramesh Kumar"]
    assert (event.direction, event.materiality) == ("negative", size)
    assert event.what.endswith(
        f"Promoters bought {dz.shares(bought * 1_000_000)} shares on the same days, so together they "
        f"sold {4 - bought:.2f}% of the company.")


def test_a_purchase_counts_for_what_the_family_bought_in_all(tmp_path):
    """A promoter buys 4%, another sells 3.5%: together 0.50% bought."""
    seen = _read(tmp_path, _row("A Kumar", sold=3.5, n=1), _row("B Kumar", bought=4, n=2))
    assert (seen["B Kumar"].direction, seen["B Kumar"].materiality) == ("positive", "low")
    assert seen["B Kumar"].what.endswith("so together they bought 0.50% of the company.")
    assert seen["A Kumar"].direction == "neutral"


# -- An event is stored once, and the other side may be filed later ----------------------------

LATE = _row("Kumar Family Trust", bought=4, n=2, filed="13-Nov-2026 19:02")


def test_a_purchase_filed_after_the_close_counts_from_the_next_review(tmp_path):
    """The sale is known on Friday and the trust's purchase only that evening:
    Friday's review sells, as it must on what was known. A holding that Friday
    kept (it was too young, or the review did not run) is not sold on Monday."""
    assert _review(tmp_path / "friday", FATHER, LATE)[1] == "EXIT"
    assert _review(tmp_path / "monday", FATHER, LATE, on=MONDAY)[1] == "HOLD"
    assert _review(tmp_path / "alone", FATHER, on=MONDAY)[1] == "EXIT"       # it still counts then


@pytest.mark.parametrize("filed, verdict", [("13-Nov-2026 15:29", "HOLD"), ("13-Nov-2026 15:30", "EXIT")])
def test_known_means_before_the_reviews_close(tmp_path, filed, verdict):
    trust = _row("Kumar Family Trust", bought=4, n=2, filed=filed)
    assert _review(tmp_path, FATHER, trust)[1] == verdict


def test_a_sale_already_in_the_file_is_answered_too(tmp_path):
    """Both events were stored before this fix: nothing is typed again."""
    assert _review(tmp_path, stored=_typed(FATHER, TRUST))[1] == "HOLD"


# -- The second fault: a filing marked "Both" ---------------------------------------------------

def test_a_row_marked_both_that_holds_only_a_sale_is_a_sale_of_its_size(tmp_path):
    row = _row("Ramesh Kumar", sold=4, side="Both", mode="Open Market")
    (event,) = _typed(row)
    assert (event.direction, event.materiality) == ("negative", "high")
    assert event.what.startswith("Ramesh Kumar (promoter group) sold 4.00% of the company "
                                 "(40,00,000 shares) on 10 Nov 2026 and now holds 5.00%.")
    assert event.facts["action"] == "sale"
    assert (event.facts["change_pct"], event.facts["shares"]) == (4.0, 4_000_000.0)
    assert _review(tmp_path, row)[1] == "EXIT"


def test_a_row_marked_both_that_holds_only_a_purchase_is_a_purchase():
    (event,) = _typed(_row("Ramesh Kumar", bought=4, side="Both"))
    assert (event.direction, event.materiality, event.facts["action"]) == (
        "positive", "high", "acquisition")
    assert " acquired 4.00% of the company (40,00,000 shares) on " in event.what


def test_an_empty_side_written_as_zero_is_not_a_side():
    (event,) = _typed(_row("Ramesh Kumar", sold=4, bought=0, side="Both"))
    assert (event.direction, event.facts["action"]) == ("negative", "sale")
    assert "acquired" not in event.what


def test_the_two_rows_of_one_filing_answer_each_other(tmp_path):
    """One promoter's filing marked "Both": a row for what he sold, a row for what he bought."""
    rows = [_row("Ramesh Kumar", sold=4, side="Both", n=1), _row("Ramesh Kumar", bought=4, side="Both", n=2)]
    assert _review(tmp_path, *rows)[1] == "HOLD"


@pytest.mark.parametrize("sold, bought, direction, size, action, net", [
    (4, 4, "neutral", "high", None, 0),             # KMSUGAR, 4 Jun 2026: 15.55% out and in
    (0.01, 2.37, "positive", "high", "acquisition", 2.36),
    (5.25, 1.89, "negative", "high", "sale", 3.36),
    (1.5, 1.2, "negative", "low", "sale", 0.3),
])
def test_a_row_that_holds_both_sides_is_read_by_their_difference(sold, bought, direction, size,
                                                                 action, net):
    (event,) = _typed(_row("Ramesh Kumar", sold=sold, bought=bought, side="Both"))
    assert (event.direction, event.materiality, event.facts["action"]) == (direction, size, action)
    assert event.facts["change_pct"] == pytest.approx(net)
    assert event.facts["shares"] == pytest.approx(net * 1_000_000)
    assert (f" acquired {bought:.2f}% of the company ({dz.shares(bought * 1_000_000)} shares) and sold "
            f"{sold:.2f}% ({dz.shares(sold * 1_000_000)} shares) on 10 Nov 2026") in event.what
    assert event.facts["sold"] == {"pct": sold, "shares": sold * 1_000_000}
    assert event.facts["acquired"] == {"pct": bought, "shares": bought * 1_000_000}


def test_a_two_sided_rows_difference_is_answered_by_the_others(tmp_path):
    """One promoter sold 5% and bought 1%; the trust bought the other 4%."""
    rows = [_row("Ramesh Kumar", sold=5, bought=1, side="Both", n=1), TRUST]
    assert _review(tmp_path / "a", *rows)[1] == "HOLD"
    assert _review(tmp_path / "b", rows[0])[1] == "EXIT"


@pytest.mark.parametrize("side", ["Both", "Others", ""])
def test_a_row_with_no_figures_claims_nothing(side):
    """26 rows of the year are marked "Others" and hold neither a sale nor a purchase."""
    (event,) = _typed(dict(_row("Ramesh Kumar", side="x"), acqSaleType=side))
    assert (event.direction, event.materiality, event.facts["action"]) == ("neutral", "low", None)
    assert event.what.startswith("Ramesh Kumar (promoter group) reported a change in its holding on "
                                 "10 Nov 2026 and now holds 5.00%.")


@pytest.mark.parametrize("side, direction, action", [("Sale", "negative", "sale"),
                                                     ("Acquisition", "positive", "acquisition")])
def test_a_named_side_without_figures_is_read_as_before(side, direction, action):
    (event,) = _typed(_row("Ramesh Kumar", side=side))
    assert (event.direction, event.materiality, event.facts["action"]) == (direction, "low", action)


@pytest.mark.parametrize("side, direction, pct", [("Sale", "negative", 4.0), ("Acquisition", "positive", 1.0)])
def test_a_row_that_names_its_side_is_that_side_whatever_else_it_holds(side, direction, pct):
    """No row of the year does: only "Both" rows hold two sides."""
    (event,) = _typed(_row("Ramesh Kumar", sold=4, bought=1, side=side))
    assert (event.direction, event.facts["change_pct"]) == (direction, pct)
    assert "acquired" not in event.facts and " and sold " not in event.what


def test_a_transfer_marked_both_says_it_was_a_sale():
    """43 of the year's promoter transfers were filed so; their sentence said "acquired shares"."""
    (event,) = _typed(_row("Ramesh Kumar", sold=4, side="Both", mode="Inter-se transfer"))
    assert event.direction == "neutral"
    assert " sold 4.00% of the company (40,00,000 shares) by inter-se transfer on " in event.what


def test_an_outsiders_two_sided_row_stays_neutral():
    (event,) = _typed(_row("Some Fund", sold=5.25, side="Both", promoter="N"))
    assert (event.direction, event.facts["action"]) == ("neutral", "sale")
    assert event.what.startswith("Some Fund sold 5.25% of the company ")


# -- The other readers ---------------------------------------------------------------------------

def test_a_family_transfer_challenges_no_pillar_of_the_case(tmp_path):
    held = Holding(symbol="AAA", sector="automobile", qty=10, avg_buy_price=500.0,
                   adj_avg_price=500.0, adj_qty=10, buy_date="2026-10-01")

    def challenged(folder, *rows):
        store = C.CaseStore("u1", base_dir=str(tmp_path / folder))
        assert store.append(InvestmentCase(
            symbol="AAA", user_id="u1", opened_on="2026-10-01", entry_price=500.0,
            written="at_purchase", author="model", buy_path="manual",
            as_of="2026-10-01T15:30:00+05:30", created_at="2026-10-01T16:40:00+05:30",
            pillars=[Pillar(claim="The founders are buying", watch_categories=["deal"])]))
        case = C.review_pillars(store, held, _typed(*rows), REVIEW)
        return case.pillars[0].status == "challenged"

    assert not challenged("pair", FATHER, TRUST)
    assert challenged("alone", FATHER)
    assert challenged("late", FATHER, LATE)             # read on Friday, before the trust filed


def test_a_case_is_written_on_what_was_known_then():
    """The bundle a buy's case is written from names the direction beside the sentence."""
    def label(*rows, at):
        bundle = C.build_bundle("AAA", at, events=_typed(*rows))
        return [i.label for i, _ in bundle.items if "nsesast" in i.label or "deal" in i.label]

    friday = datetime(2026, 11, 13, 15, 30, tzinfo=IST)
    assert [x.rsplit(", ", 1)[1] for x in label(FATHER, TRUST, at=friday)] == ["neutral", "neutral"]
    assert [x.rsplit(", ", 1)[1] for x in label(FATHER, LATE, at=friday)] == ["negative"]


def test_the_morning_brief_does_not_call_it_a_sale(tmp_path, monkeypatch):
    from core.config import settings
    from core.delivery import brief
    store = EventStore(tmp_path)
    store.append_new("AAA", _typed(FATHER, TRUST))
    store.append_run({"started_at": "2026-11-13T08:15:00+05:30", "status": "ok"})
    monkeypatch.setattr(settings, "EVENTS_ENABLED", True)
    monkeypatch.setattr(brief, "_event_store", lambda: store)
    monkeypatch.setattr(brief, "_case_store", lambda s: None)
    monkeypatch.setattr(brief, "_active_shelf_symbols", lambda: [])
    held = SimpleNamespace(symbol="AAA", adj_qty=10, adj_avg_price=500.0, buy_date="2026-10-01")
    section = brief._your_stocks(SimpleNamespace(user_id="u1"), REVIEW, [],
                                 None, SimpleNamespace(holdings=[held], watchlist=[]))
    assert [(i["direction"], i["related"]) for i in section["items"]] == [("neutral", 1)]


def test_the_api_reads_the_pair_even_when_one_side_is_older_than_asked(tmp_path):
    early = _row("Kumar Family Trust", bought=4, n=2, filed="11-Nov-2026 18:00")
    store = EventStore(tmp_path)
    store.append_new("AAA", _typed(FATHER, early))
    (event,) = store.read("AAA", since=THURSDAY)
    assert (event.facts["acquirer"], event.direction) == ("Ramesh Kumar", "neutral")


def test_events_of_other_kinds_pass_through_as_they_are():
    """The list keeps its order, its length and every other event's words."""
    pledge = dz.pledge_events([{"symbol": "AAA", "eventDetailsType": "Creation", "eventDetailsPerc": "3",
                                "eventDetailsHolding": "3000000", "seqId": "9",
                                "eventDetailsFromDate": "10-NOV-2026", "eventDetailsToDate": "10-NOV-2026",
                                "broadcastdate": "12-Nov-2026 17:00"}], "AAA", "AAA",
                              datetime(2026, 11, 13, 8, tzinfo=IST), "x", date(2026, 11, 1))[0]
    events = [*pledge, *_typed(FATHER, TRUST)]
    out = dz.beside_other_promoters(events)
    assert [e.id for e in out] == [e.id for e in events] and out[0] == pledge[0]
    assert dz.beside_other_promoters([]) == []
    assert [e.direction for e in events] == ["negative", "negative", "positive"]     # the input is not changed


# -- The fresh review's cases (27 Dec 2026): faults the cases above did not notice ----------------

def _beside(*rows):
    """{application number: (direction, materiality)} of the rows, each read beside the others."""
    return {e.announcement_id: (e.direction, e.materiality) for e in dz.beside_other_promoters(_typed(*rows))}


def test_exactly_two_percent_left_still_sells(tmp_path):
    """4.1% sold and 2.1% bought: 2.00%, though the division gives a hair less."""
    rows = [_row("A Kumar", sold=4.1, n=1), _row("Trust", bought=2.1, n=2)]
    assert _review(tmp_path, *rows)[1] == "EXIT"


def test_what_two_sellers_leave_is_the_size_of_each():
    """3% and 3% sold, 5% bought: 1% left the family. Neither sale is high, and the trust bought nothing new."""
    assert _beside(_row("A Kumar", sold=3, n=1), _row("B Kumar", sold=3, n=2), _row("Trust", bought=5, n=3)) == {
        "1001": ("negative", "medium"), "1002": ("negative", "medium"), "1003": ("neutral", "high")}


def test_crossing_five_percent_stays_medium_when_little_is_left():
    assert _beside(_row("A Kumar", sold=6, n=1, reg="Reg29(1)"), _row("Trust", bought=5.9, n=2))["1001"] == (
        "negative", "medium")


@pytest.mark.parametrize("missing", ["totSaleShare", "noOfShareSale"])
def test_a_sale_filed_without_one_of_its_figures_is_read_as_filed(missing):
    """No percentage: small, as before. No number of shares: nothing to add up, so nothing answers it."""
    rows = [dict(_row("A Kumar", sold=4, n=1), **{missing: None}), _row("Trust", bought=1, n=2)]
    assert _beside(*rows)["1001"] == ("negative", "low" if missing == "totSaleShare" else "high")


@pytest.mark.parametrize("published, verdict", [("2026-11-12T17:08:00", 0), (None, 1), ("not a time", 1)])
def test_a_purchase_counts_in_a_review_only_when_its_time_is_known(published, verdict):
    """A time without a zone is India's. Without a time nobody can say it was known at the close."""
    sale, bought = _typed(FATHER, TRUST)
    events = [sale, bought.model_copy(update={"published_at": published})]
    assert len(xs.recent_negative_events(events, "AAA", REVIEW)) == verdict


@pytest.mark.parametrize("change, direction, size", [
    ({"noOfShareAcq": "4000100"}, "positive", "low"),                               # 100 shares more bought, both 4.00%
    ({"noOfShareAcq": None, "noOfShareSale": None, "totAcqShare": "1"}, "negative", "high"),    # percentages alone: 3% sold
])
def test_a_two_sided_row_is_read_by_its_shares_and_without_them_by_its_percentages(change, direction, size):
    (event,) = _typed(dict(_row("Ramesh Kumar", sold=4, bought=4, side="Both"), **change))
    assert (event.direction, event.materiality) == (direction, size)


def test_a_transfer_named_so_keeps_its_own_words_and_the_market_sale_beside_it_sells():
    """A gives B 4%, both filed "Inter-se transfer"; C sells 4% in the market that day."""
    events = _typed(_row("A Kumar", sold=4, n=1, mode="Inter-se transfer"), _row("B Kumar", bought=4, n=2, mode="Inter-se transfer"),
                    _row("C Kumar", sold=4, n=3, mode="Open Market"))
    assert dz.beside_other_promoters(events) == events
    assert [e.announcement_id for e in xs.recent_negative_events(events, "AAA", REVIEW)] == ["1003"]
