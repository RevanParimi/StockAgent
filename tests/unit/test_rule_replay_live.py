"""PR-026: the live rules' replay set beside the live book. Made-up ledgers and prices."""
from __future__ import annotations

import json

import pytest

from backend.shared.schemas.portfolio import TransactionRecord
from scripts import rule_replay as rr
from scripts import rule_replay_live as live
from tests.unit.test_rule_replay import (action_list, bar, history, no_parking,  # noqa: F401
                                         split_row, weekdays, write_store)


def txn(day, symbol, side, qty, price, after, cash_after=0.0, verdict="", source="autopilot"):
    return TransactionRecord(
        txn_id=f"{day}{symbol}{side}", date=day, ts=f"{day}T11:00:00+00:00", user_id="primary",
        symbol=symbol, side=side, qty=qty, price=price, value=qty * price, cash_before=0.0,
        cash_after=cash_after, holding_qty_after=after, source=source, verdict=verdict)


def test_the_starting_book_is_the_ledger_s(tmp_path):
    """10 bought at 500, a 1:5 split, 10 more at 110, 20 sold: 40 left at 101.67 (5,000 for 50
    and 1,100 for 10 are 6,100 for 60). The peak is read from the split's ex-date on."""
    days = weekdays(30)
    hist = history(write_store(tmp_path / "eod", days, {
        "AAA": [bar(500)] * 8 + [bar(700)] * 2 + [bar(140)] + [bar(110)] * 19,
        "BBB": [bar(50)] * 30}), [split_row("AAA", days[10])])
    rows = [txn(days[2], "AAA", "BUY", 10, 500, 10, source="seed"),
            txn(days[3], "BBB", "BUY", 5, 50, 5, source="seed"),
            txn(days[12], "AAA", "BUY", 10, 110, 60, verdict="ADD"),
            txn(days[14], "AAA", "SELL", 20, 110, 40),
            txn(days[15], "BBB", "SELL", 5, 50, 0, cash_after=777.0),
            txn(days[21], "AAA", "SELL", 40, 110, 0, cash_after=9.0)]      # after the start
    hist.to_close(days[19])
    pf, peaks = live.start_book(rows, hist, {"AAA": "steel"})
    (held,) = pf.holdings
    assert (held.symbol, held.sector, held.adj_qty) == ("AAA", "steel", 40)
    assert held.adj_avg_price == pytest.approx(6100 / 60)
    assert pf.cash_deployable == 777.0 and peaks == {"AAA": 140}


def test_a_ledger_that_does_not_add_up_is_refused(tmp_path):
    days = weekdays(8)
    hist = history(write_store(tmp_path / "eod", days, {"AAA": [bar(100)] * 8}))
    hist.to_close(days[5])
    with pytest.raises(ValueError, match="row 2"):
        live.start_book([txn(days[1], "AAA", "BUY", 10, 100, 10),
                         txn(days[2], "AAA", "SELL", 4, 100, 5)], hist, {})


def test_money_paid_in_is_no_return():
    """100 to 110, 900 paid in, 1,010 to 1,111: 10% twice, 21% in all."""
    days = ["a", "b", "c", "d"]
    equity = {"a": 100.0, "b": 110.0, "c": 1010.0, "d": 1111.0}
    assert live.chained(equity, {"c": 900.0}, days) == pytest.approx([0, 10, 10, 21])


def dive(symbol, day, verdict="BUY", band=(97.0, 102.0), level=90.0, conviction=0.7):
    row = {"row": "dive", "symbol": symbol, "dive_date": day, "verdict": verdict,
           "conviction": conviction, "sector": "steel", "data_gate": "actionable"}
    return {**row, "entry_low": band[0], "entry_high": band[1],
            "invalidation_level": level} if band else row


def shelf(day, *events):
    """The shelf's log of one day: ("AAA", "added"), ..."""
    return [{"ts": f"{day}T08:00:00.{n:06d}+00:00", "event": what, "symbol": symbol, "detail": ""}
            for n, (symbol, what) in enumerate(events)]


def test_the_ideas_are_what_the_shelf_held(tmp_path, no_parking):  # noqa: F811
    """Shelved after day 23's close, so bought on day 24's. BBB is taken off the next day it is
    looked at, CCC has no band on record and gets the live one from the close, DDD's analysis
    kept no verdict, EEE was rated a BUY and never shelved, FFF waits for its second dive's band."""
    days = weekdays(36)
    syms = ("AAA", "BBB", "CCC", "DDD", "EEE", "FFF")
    hist = history(write_store(tmp_path / "eod", days, {s: [bar(100)] * 36 for s in syms}))
    away = (1.0, 2.0)
    dives = [dive("AAA", days[23]), dive("BBB", days[22], band=away), dive("CCC", days[23], band=None),
             dive("DDD", days[23], ""), dive("EEE", days[23]), dive("FFF", days[22], band=away),
             dive("FFF", days[27]), dive("BBB", days[27])]
    events = [*shelf(days[27], ("FFF", "redived")),
              *shelf(days[22], ("BBB", "added"), ("FFF", "added")),
              *shelf(days[23], ("BBB", "dropped"), ("AAA", "added"), ("CCC", "added"),
                     ("DDD", "added"))]
    told = live.by_session(dives, events, hist)
    book = rr.Book(rr.RuleSet("live"), capital=1_000_000.0)
    rr.walk(hist, days, [book], lambda day: live.learn(book, told.get(day, []), hist))
    assert [(t["symbol"], t["day"]) for t in book.trades] == [
        ("AAA", days[25]), ("CCC", days[25]), ("FFF", days[29])]
    assert book.counts["ideas without a recorded band"] == 1


def test_a_shelf_event_counts_on_its_indian_day(tmp_path):
    """20:00 UTC is half past one the next morning in India: the next session's close is over
    before the idea can be bought on it, so it is one of the day after."""
    days = weekdays(6)
    hist = history(write_store(tmp_path / "eod", days, {"AAA": [bar(100)] * 6}))
    late = [{"ts": f"{days[2]}T20:00:00+00:00", "event": "added", "symbol": "AAA"}]
    told = live.by_session([dive("AAA", days[3])], late, hist)
    assert [(s, d["dive_date"]) for s, d in told[days[3]]] == [("AAA", days[3])]


def test_an_idea_shelved_without_its_dive_on_record_is_counted(tmp_path, no_parking):  # noqa: F811
    days = weekdays(27)
    hist = history(write_store(tmp_path / "eod", days, {"AAA": [bar(100)] * 27}))
    told = live.by_session([], shelf(days[23], ("AAA", "added")), hist)
    book = rr.Book(rr.RuleSet("live"))
    rr.walk(hist, days, [book], lambda day: live.learn(book, told.get(day, []), hist))
    assert not book.trades and book.counts["ideas left out: no dive of their day on record"] == 1


def test_what_live_turned_down_for_things_no_price_file_holds():
    """Surveillance is said in the list of ideas, which a day that opens nothing leaves empty: the
    last list still speaks. A missing sector is said every day, so each day speaks for itself.
    The band, a held stock and an old dive are this script's own to find."""
    digests = {
        "d1": {"ideas": [{"symbol": "AAA", "outcome": "surveillance"},
                         {"symbol": "BBB", "outcome": "band"}, {"symbol": "CCC", "outcome": "held"}]},
        "d3": {"ideas": [], "not_offered": [{"symbol": "DDD", "kind": "sector_unnamed"},
                                            {"symbol": "EEE", "kind": "stale"}]},
        "d4": {"ideas": [{"symbol": "AAA", "outcome": "waiting"}], "not_offered": []}}
    assert live.turned_down(digests, ["d0", "d1", "d2", "d3", "d4"]) == {
        "d0": set(), "d1": {"AAA"}, "d2": {"AAA"}, "d3": {"AAA", "DDD"}, "d4": set()}


def test_orders_from_the_ledger_are_followed(tmp_path, no_parking):  # noqa: F811
    """A top-up joins the holding, a switch sells one and opens another, and a top-up of a
    stock the book does not hold is left out and counted."""
    days = weekdays(34)
    hist = history(write_store(tmp_path / "eod", days, {
        "AAA": [bar(100)] * 29 + [bar(120)] * 5, "BBB": [bar(50)] * 34, "CCC": [bar(10)] * 34}))
    orders = live.orders_of([txn(days[24], "AAA", "BUY", 10, 100, 10, verdict="DEPLOY"),
                             txn(days[26], "AAA", "BUY", 30, 100, 40, verdict="ADD"),
                             txn(days[26], "CCC", "BUY", 5, 10, 5, verdict="ADD"),
                             txn(days[30], "AAA", "SELL", 40, 120, 0, verdict="SWITCH"),
                             txn(days[30], "BBB", "BUY", 100, 50, 100, verdict="SWITCH"),
                             txn(days[31], "NIFTYBEES", "BUY", 9, 1, 9, verdict="PARK")], hist, {})
    book = rr.Book(rr.RuleSet("x"), capital=100_000.0, orders=orders, own=False)
    rr.walk(hist, days, [book])
    assert [(t["day"], t["symbol"], t["side"], t["qty"]) for t in book.trades] == [
        (days[25], "AAA", "BUY", 10), (days[27], "AAA", "BUY", 30),
        (days[31], "AAA", "SELL", 40), (days[31], "BBB", "BUY", 100)]
    assert book.counts["orders left out: the book does not hold the stock"] == 1


@pytest.fixture
def root(tmp_path):
    """A live book that held AAA, was paid in nine times its money, opened BBB from its shelf and
    topped AAA up, all at flat prices, so only the charges differ. CCC was dived and never
    shelved; DDD was shelved and is under NSE's surveillance."""
    days = weekdays(60)
    write_store(tmp_path / "data" / "market_cache" / "bhavcopy", days, {
        "NIFTYBEES": [bar(200)] * 60, **{s: [bar(100)] * 60 for s in ("AAA", "BBB", "CCC", "DDD")}})
    data = tmp_path / "data"
    (data / "discovery").mkdir()
    (data / "discovery" / "corporate_actions.json").write_text(json.dumps({
        "rows": [], "from": "2019-01-01", "to": "2030-01-01",
        "fetched_on": "2030-01-01"}))
    (data / "discovery" / "dives.jsonl").write_text("".join(
        json.dumps(dive(s, days[41])) + "\n" for s in ("BBB", "CCC", "DDD")))
    (data / "discovery" / "shelf_events.jsonl").write_text("".join(
        json.dumps(e) + "\n" for e in shelf(days[41], ("BBB", "added"), ("DDD", "added"))))
    book = data / "portfolio" / "primary"
    book.mkdir(parents=True)
    rows = [txn(days[5], "AAA", "BUY", 30, 100, 30, 97_000, source="seed"),
            txn(days[42], "BBB", "BUY", 320, 100, 320, 965_000, "DEPLOY"),
            txn(days[45], "AAA", "BUY", 290, 100, 320, 936_000, "ADD")]
    (book / "transactions.jsonl").write_text("".join(r.model_dump_json() + "\n" for r in rows))
    values = [{"date": d, "total_equity": 100_000.0 if i < 41 else 1_000_000.0, "parked": 0.0,
               "capital_in": 100_000.0 if i < 41 else 1_000_000.0,
               "market_value": 3_000.0 if i < 42 else 35_000.0 if i < 45 else 64_000.0}
              for i, d in enumerate(days)]
    (book / "value_history.jsonl").write_text("".join(json.dumps(v) + "\n" for v in values))
    (book / "digests").mkdir()
    (book / "digests" / f"{days[42]}.json").write_text(json.dumps({"deployment": {
        "regime": "NORMAL", "ideas": [{"symbol": "BBB", "outcome": "bought"},
                                      {"symbol": "DDD", "outcome": "surveillance"}]}}))
    (book / "portfolio.json").write_text(json.dumps({"holdings": [
        {"symbol": "AAA", "sector": "steel"}]}))
    return tmp_path, days


def test_the_comparison_lands_on_a_live_book_that_did_the_same(root, no_parking):  # noqa: F811
    folder, days = root
    r = live.compare(folder, None, start=days[40])
    assert r["first_day"] == days[39] and r["last_day"] == days[-1]
    assert r["start_gap_pct"] == 0
    assert r["live"]["return_pct"] == 0
    own, helped, alone = r["books"]
    for b in (own, helped, alone):
        assert -0.1 < b["return_pct"] <= 0                       # the charges, nothing else
    assert own["opened"] == helped["opened"] == alone["opened"] == 1
    assert helped["same_stock"] == alone["same_stock"] == 1 and alone["same_day"] == 1
    assert own["topped_up"] == helped["topped_up"] == 1 and alone["topped_up"] == 0
    assert own["invested_pct"] == pytest.approx(r["live"]["invested_pct"], abs=0.5)


def test_the_report_names_no_stock_and_no_amount_and_writes_nothing(root, no_parking, capsys):  # noqa: F811
    folder, days = root
    before = sorted((p, p.stat().st_mtime_ns) for p in folder.rglob("*"))
    for extra in ([], ["--json"]):
        assert live.main(["--root", str(folder), "--from", days[40], *extra]) == 0
        text = capsys.readouterr().out
        assert "AAA" not in text and "BBB" not in text and "000,000" not in text
        assert "1000000" not in text and "the rules alone" in text
    assert sorted((p, p.stat().st_mtime_ns) for p in folder.rglob("*")) == before
