"""PORT-UI-4: "are the newer picks better than the Nifty?". Every expected figure is worked out by
hand in the comments, never read back from the implementation.

The Nifty in these books: 100 on every day before 20 Nov 2026, 105 from 20 Nov, 110 from 15 Dec.
The valuation day is Tue 15 Dec 2026.
"""
from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from backend.shared.schemas.portfolio import Holding, TradeCosts, TransactionRecord
from core.portfolio import buys_view as BV
from core.portfolio import costs
from core.portfolio.store import PortfolioStore

AS_OF = date(2026, 12, 15)
NOV3, NOV20 = date(2026, 11, 3), date(2026, 11, 20)


def nifty(d: date) -> float:
    if d >= date(2026, 12, 15):
        return 110.0
    return 105.0 if d >= NOV20 else 100.0


_n = 0


def txn(side, sym, day, qty, price, after, *, source="autopilot", charge=None, value=None):
    global _n
    _n += 1
    c = None
    if side in ("BUY", "SELL"):
        c = TradeCosts(total=float(charge or 0.0))
    return TransactionRecord(
        txn_id=f"t{_n:04d}", date=day.isoformat(), ts=f"{day.isoformat()}T11:00:00+00:00",
        user_id="u1", symbol=sym, side=side, qty=qty, price=price,
        value=qty * price if value is None else value, cash_before=1.0, cash_after=0.0,
        holding_qty_after=after, source=source, costs=c)


def build(txns, *, held=None, marks=None, close_on=nifty, as_of=AS_OF, moves=()):
    held = held or {}
    marks = marks if marks is not None else {s: (120.0, as_of) for s in held}
    return BV.build(txns, holdings=held, marks=marks, as_of=as_of,
                    nifty_close_on=close_on, moves=moves)


def only_buy(out):
    (month,) = out["months"]
    (b,) = month["buys"]
    return b


def test_a_held_buy_is_marked_at_the_valuation_day_after_its_buying_charges():
    # 10 shares at 100 and 10 of charges: 1,010 in. Worth 1,200: +18.81%. Nifty 100 -> 110: +10%.
    b = only_buy(build([txn("BUY", "AAA", NOV3, 10, 100.0, 10, charge=10)], held={"AAA": 10}))
    assert b["pct"] == pytest.approx(190 / 1010 * 100, abs=0.01)
    assert b["nifty_pct"] == pytest.approx(10.0, abs=0.01)
    assert b["gap"] == pytest.approx(190 / 1010 * 100 - 10, abs=0.01)
    assert b["status"] == "held" and b["sold_on"] is None


def test_a_sold_stock_stays_in_and_the_nifty_stops_on_the_day_it_was_sold():
    # Bought at 100, sold at 80 on 20 Nov: -20%. The Nifty over the same days is 100 -> 105,
    # not the 110 of the valuation day.
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 10),
                 txn("SELL", "AAA", NOV20, 10, 80.0, 0)])
    b = only_buy(out)
    assert b["status"] == "sold" and b["sold_on"] == "2026-11-20"
    assert b["pct"] == pytest.approx(-20.0, abs=0.01)
    assert b["nifty_pct"] == pytest.approx(5.0, abs=0.01)
    assert out["months"][0]["n"] == 1 and out["months"][0]["sold"] == 1


def test_the_selling_charges_come_out_of_the_result():
    # 1,000 in; sold for 1,100 less 30 of charges = 1,070: +7%.
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 10),
                 txn("SELL", "AAA", NOV20, 10, 110.0, 0, charge=30)])
    assert only_buy(out)["pct"] == pytest.approx(7.0, abs=0.01)


def test_a_part_sale_is_the_same_money_in_the_nifty_for_the_same_days():
    # Half sold at 150 on 20 Nov (750), half held at 120 (600): 1,350 for 1,000, +35%.
    # The Nifty: 500 to 20 Nov (x1.05 = 525) and 500 to 15 Dec (x1.10 = 550): 1,075, +7.5%.
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 10),
                 txn("SELL", "AAA", NOV20, 5, 150.0, 5)], held={"AAA": 5})
    b = only_buy(out)
    assert b["status"] == "part sold"
    assert b["pct"] == pytest.approx(35.0, abs=0.01)
    assert b["nifty_pct"] == pytest.approx(7.5, abs=0.01)


def test_a_split_between_the_buy_and_the_sale_changes_nothing():
    # 10 at 100; a 1:2 split; all 20 sold at 60 = 1,200: +20%.
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 10),
                 txn("SELL", "AAA", NOV20, 20, 60.0, 0)])
    b = only_buy(out)
    assert b["status"] == "sold"
    assert b["pct"] == pytest.approx(20.0, abs=0.01)


def test_a_split_after_the_last_trade_is_read_from_the_holding():
    # 10 at 100, now 20 shares at 60 = 1,200: +20%.
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 10)], held={"AAA": 20},
                marks={"AAA": (60.0, AS_OF)})
    assert only_buy(out)["pct"] == pytest.approx(20.0, abs=0.01)


def test_a_sale_takes_the_oldest_shares_first():
    oct5 = date(2026, 10, 5)
    out = build([txn("BUY", "AAA", oct5, 10, 100.0, 10),
                 txn("BUY", "AAA", NOV3, 10, 200.0, 20),
                 txn("SELL", "AAA", NOV20, 10, 300.0, 10)], held={"AAA": 10},
                marks={"AAA": (180.0, AS_OF)})
    newer, older = out["months"]
    assert [m["month"] for m in out["months"]] == ["2026-11", "2026-10"]   # newest first
    assert older["buys"][0]["status"] == "sold"
    assert older["buys"][0]["pct"] == pytest.approx(200.0, abs=0.01)       # 1,000 -> 3,000
    assert newer["buys"][0]["status"] == "held"
    assert newer["buys"][0]["pct"] == pytest.approx(-10.0, abs=0.01)       # 2,000 -> 1,800


def test_a_dividend_counts_for_the_shares_held_when_it_was_paid():
    oct5 = date(2026, 10, 5)
    div = txn("DIV", "AAA", date(2026, 11, 10), 0, 3.0, 20, value=60.0)
    out = build([txn("BUY", "AAA", oct5, 10, 100.0, 10),
                 txn("BUY", "AAA", NOV3, 10, 100.0, 20), div], held={"AAA": 20},
                marks={"AAA": (100.0, AS_OF)})
    # 60 over 20 shares: 30 to each buy of 10, +3% each.
    assert [m["buys"][0]["pct"] for m in out["months"]] == pytest.approx([3.0, 3.0], abs=0.01)


def test_a_dividend_before_a_buy_is_not_that_buys():
    oct5 = date(2026, 10, 5)
    div = txn("DIV", "AAA", date(2026, 10, 20), 0, 3.0, 10, value=30.0)
    out = build([txn("BUY", "AAA", oct5, 10, 100.0, 10), div,
                 txn("BUY", "AAA", NOV3, 10, 100.0, 20)], held={"AAA": 20},
                marks={"AAA": (100.0, AS_OF)})
    newer, older = out["months"]
    assert older["buys"][0]["pct"] == pytest.approx(3.0, abs=0.01)
    assert newer["buys"][0]["pct"] == pytest.approx(0.0, abs=0.01)


def test_a_holding_you_added_yourself_is_not_a_pick_but_its_shares_are_sold_first():
    oct5 = date(2026, 10, 5)
    out = build([txn("BUY", "AAA", oct5, 10, 50.0, 10, source="manual"),
                 txn("BUY", "AAA", NOV3, 10, 100.0, 20),
                 txn("SELL", "AAA", NOV20, 10, 130.0, 10)], held={"AAA": 10})
    b = only_buy(out)
    assert b["bought"] == "2026-11-03" and b["status"] == "held"
    assert b["pct"] == pytest.approx(20.0, abs=0.01)


def test_shares_held_from_before_the_ledger_are_not_credited_to_the_pick():
    # 30 shares with no purchase on record, then a top-up of 10 (40 held): the top-up alone counts,
    # and a sale of 30 takes the older shares.
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 40),
                 txn("SELL", "AAA", NOV20, 30, 500.0, 10)], held={"AAA": 10})
    b = only_buy(out)
    assert b["status"] == "held"
    assert b["pct"] == pytest.approx(20.0, abs=0.01)


def test_the_index_sleeve_is_not_a_pick():
    park = txn("BUY", "NIFTYBEES.NS", NOV3, 10, 100.0, 10)
    park = park.model_copy(update={"verdict": "PARK"})
    out = build([park], held={})
    assert out["months"] == [] and out["n"] == 0


def test_a_deposit_is_not_a_buy():
    dep = txn("DEPOSIT", "CASH", NOV3, 0, 0.0, 0, source="manual", value=1000.0)
    assert build([dep])["n"] == 0


def test_a_month_is_weighted_by_the_money_in_each_buy():
    # 1,000 up 10% and 9,000 down 10%: 10,000 -> 9,200, -8%. An average of the two would say 0.
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 10), txn("SELL", "AAA", NOV20, 10, 110.0, 0),
                 txn("BUY", "BBB", NOV3, 90, 100.0, 90), txn("SELL", "BBB", NOV20, 90, 90.0, 0)])
    (m,) = out["months"]
    assert m["n"] == 2 and m["ahead"] == 1            # AAA +10% beat the Nifty's +5%; BBB did not
    assert m["pct"] == pytest.approx(-8.0, abs=0.01)
    assert m["nifty_pct"] == pytest.approx(5.0, abs=0.01)
    assert m["gap"] == pytest.approx(-13.0, abs=0.01)


def test_a_buy_with_no_price_is_named_and_left_out_of_both_sides():
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 10), txn("SELL", "AAA", NOV20, 10, 110.0, 0),
                 txn("BUY", "BBB", NOV3, 90, 100.0, 90)], held={"BBB": 90}, marks={"BBB": None})
    (m,) = out["months"]
    assert m["n"] == 2 and m["unpriced"] == 1
    assert m["pct"] == pytest.approx(10.0, abs=0.01) and m["nifty_pct"] == pytest.approx(5.0, abs=0.01)
    bad = next(b for b in m["buys"] if b["symbol"] == "BBB")
    assert bad["pct"] is None and bad["nifty_pct"] is None and bad["gap"] is None
    assert bad["reason"] == "no recent price"


def test_an_old_last_price_still_counts_and_says_its_day():
    # A stock that has not traded since 27 Nov at 40: left out, it would flatter the result.
    # -60%, and the Nifty stops on the same day (105).
    b = only_buy(build([txn("BUY", "AAA", NOV3, 10, 100.0, 10)], held={"AAA": 10},
                       marks={"AAA": (40.0, date(2026, 11, 27))}))
    assert b["pct"] == pytest.approx(-60.0, abs=0.01)
    assert b["nifty_pct"] == pytest.approx(5.0, abs=0.01)
    assert b["priced_on"] == "2026-11-27"


def test_a_price_of_the_valuation_day_needs_no_date_of_its_own():
    b = only_buy(build([txn("BUY", "AAA", NOV3, 10, 100.0, 10)], held={"AAA": 10}))
    assert b["priced_on"] is None


def test_a_price_from_before_the_buy_cannot_value_it():
    # Bought on the 15th; the newest bar there is, is the 14th. No Nifty -100%, no points ahead.
    out = build([txn("BUY", "AAA", AS_OF, 10, 100.0, 10), txn("BUY", "BBB", NOV3, 10, 100.0, 10)],
                held={"AAA": 10, "BBB": 10},
                marks={"AAA": (99.0, date(2026, 12, 14)), "BBB": (120.0, AS_OF)})
    (m,) = [m for m in out["months"] if m["month"] == "2026-12"]
    assert m["buys"][0]["pct"] is None and m["buys"][0]["nifty_pct"] is None
    assert m["buys"][0]["reason"] == "no price since it was bought"
    assert m["pct"] is None


def test_a_sale_dated_before_its_buy_is_not_given_a_figure():
    buy = txn("BUY", "AAA", NOV20, 10, 100.0, 10)
    sell = txn("SELL", "AAA", NOV3, 10, 110.0, 0)         # written later, dated earlier
    b = only_buy(build([buy, sell]))
    assert b["pct"] is None and b["nifty_pct"] is None
    assert b["reason"] == "the trade record does not show how it ended"


def test_a_missing_nifty_close_leaves_the_buy_unpriced():
    def broken(d):
        raise KeyError(d)
    b = only_buy(build([txn("BUY", "AAA", NOV3, 10, 100.0, 10)], held={"AAA": 10}, close_on=broken))
    assert b["pct"] is None and b["reason"] == "no Nifty 50 price for a needed day"


def test_shares_that_left_without_a_sale_on_record_are_not_guessed():
    b = only_buy(build([txn("BUY", "AAA", NOV3, 10, 100.0, 10)], held={}))
    assert b["pct"] is None and b["reason"] == "the trade record does not show how it ended"


def test_the_nifty_is_read_at_the_marks_own_day():
    # The last bar is 11 Dec (Nifty 105), so the same days end on the 11th.
    b = only_buy(build([txn("BUY", "AAA", NOV3, 10, 100.0, 10)], held={"AAA": 10},
                       marks={"AAA": (120.0, date(2026, 12, 11))}))
    assert b["nifty_pct"] == pytest.approx(5.0, abs=0.01)


def test_a_changed_company_code_keeps_the_buy():
    from datetime import datetime, timezone
    move = costs.IdentityMove(datetime(2026, 11, 10, tzinfo=timezone.utc), "AAA",
                              (("NEW", 2.0, 1.0),))
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 10),
                 txn("SELL", "NEW", NOV20, 20, 55.0, 0)], moves=[move])
    b = only_buy(out)
    assert b["symbol"] == "AAA" and b["status"] == "sold"
    assert b["pct"] == pytest.approx(10.0, abs=0.01)


def test_a_demerger_splits_one_buy_over_two_codes():
    from datetime import datetime, timezone
    move = costs.IdentityMove(datetime(2026, 11, 10, tzinfo=timezone.utc), "AAA",
                              (("AAA", 1.0, 0.75), ("KID", 1.0, 0.25)))
    # 1,000 in. AAA's 10 shares sold at 90 (900), KID's 10 held at 30 (300): 1,200, +20%.
    # The Nifty: 750 to 20 Nov (787.5) and 250 to 15 Dec (275): 1,062.5, +6.25%.
    out = build([txn("BUY", "AAA", NOV3, 10, 100.0, 10),
                 txn("SELL", "AAA", NOV20, 10, 90.0, 0)], moves=[move],
                held={"KID": 10}, marks={"KID": (30.0, AS_OF)})
    b = only_buy(out)
    assert b["status"] == "part sold"
    assert b["pct"] == pytest.approx(20.0, abs=0.01)
    assert b["nifty_pct"] == pytest.approx(6.25, abs=0.01)


# -- the verdict: under 30 buys of 30 sessions each, too early to judge ----------

def _many(n_old, n_new, sell_at=120.0):
    rows = []
    for i in range(n_old):
        s = f"OLD{i}"
        rows += [txn("BUY", s, date(2026, 9, 1), 10, 100.0, 10),
                 txn("SELL", s, date(2026, 11, 24), 10, sell_at, 0)]
    for i in range(n_new):
        s = f"NEW{i}"
        rows += [txn("BUY", s, date(2026, 12, 10), 10, 100.0, 10),
                 txn("SELL", s, date(2026, 12, 14), 10, 10.0, 0)]
    return rows


def test_29_buys_of_30_sessions_is_too_early_whatever_they_made():
    v = build(_many(29, 40))["verdict"]
    assert v["state"] == "too_early" and v["matured"] == 29 and v["needed"] == 30
    assert v["gap"] is None


def test_30_buys_of_30_sessions_are_judged_and_the_young_buys_stay_out_of_it():
    # Each old buy +20%, the Nifty 100 -> 105 = +5%: 15 points ahead. The 40 buys from 10 Dec lost
    # 90% and have had three sessions: they are not in the verdict.
    v = build(_many(30, 40))["verdict"]
    assert v["state"] == "ahead" and v["matured"] == 30
    assert v["pct"] == pytest.approx(20.0, abs=0.01)
    assert v["nifty_pct"] == pytest.approx(5.0, abs=0.01)
    assert v["gap"] == pytest.approx(15.0, abs=0.01)


def test_behind_the_nifty():
    v = build(_many(30, 0, sell_at=95.0))["verdict"]
    assert v["state"] == "behind" and v["gap"] == pytest.approx(-10.0, abs=0.01)


def test_within_a_twentieth_of_a_point_is_level():
    v = build(_many(30, 0, sell_at=105.0))["verdict"]
    assert v["state"] == "level"


def test_a_stock_sold_after_three_days_counts_once_30_sessions_have_passed():
    rows = [txn("BUY", "AAA", date(2026, 9, 1), 10, 100.0, 10),
            txn("SELL", "AAA", date(2026, 9, 4), 10, 90.0, 0)]
    assert build(rows)["verdict"]["matured"] == 1


def test_a_matured_buy_that_cannot_be_priced_does_not_count_towards_the_30():
    rows = _many(29, 0) + [txn("BUY", "GONE", date(2026, 9, 1), 10, 100.0, 10)]
    out = build(rows, held={"GONE": 10}, marks={"GONE": None})
    assert out["verdict"]["state"] == "too_early" and out["verdict"]["matured"] == 29
    assert out["unpriced"] == 1


def test_the_verdict_counts_the_matured_buys_it_had_to_leave_out():
    rows = _many(30, 0) + [txn("BUY", "GONE", date(2026, 9, 1), 10, 100.0, 10)]
    v = build(rows, held={"GONE": 10}, marks={"GONE": None})["verdict"]
    assert v["state"] == "ahead" and v["matured"] == 30 and v["left_out"] == 1


def test_no_nifty_at_all_is_unavailable_and_never_too_early():
    def down(d):
        raise LookupError(d)
    v = build(_many(40, 0), close_on=down)["verdict"]
    assert v["state"] == "unavailable" and v["gap"] is None and v["left_out"] == 40


def test_a_young_buy_left_out_is_not_one_of_the_verdicts():
    rows = _many(30, 0) + [txn("BUY", "NEWGONE", date(2026, 12, 10), 10, 100.0, 10)]
    v = build(rows, held={"NEWGONE": 10}, marks={"NEWGONE": None})["verdict"]
    assert v["left_out"] == 0


# -- the route: the caller's own book, read only --------------------------------

def _client(tmp_path, monkeypatch, user_id):
    stores = {}

    def store_for(uid):
        return stores.setdefault(uid, PortfolioStore(uid, base_dir=str(tmp_path)))

    monkeypatch.setattr(papi, "_store", store_for)
    monkeypatch.setattr(papi, "_benchmark", lambda: SimpleNamespace(
        preload=lambda a, b: True, close_on=nifty))
    monkeypatch.setattr(papi, "_marked_close",
                        lambda sym, session: SimpleNamespace(close=120.0, bar_date=AS_OF))
    import core.intelligence.rl.nse_calendar as cal
    monkeypatch.setattr(cal, "market_session", lambda *a, **k: {"last_close_day": AS_OF})
    app = FastAPI()
    app.include_router(papi.router)
    app.dependency_overrides[papi.get_current_user] = lambda: {"user_id": user_id}
    return TestClient(app), store_for


def test_the_route_answers_from_the_callers_own_ledger(tmp_path, monkeypatch):
    client, store_for = _client(tmp_path, monkeypatch, "u1")
    mine = store_for("u1")
    mine.append_transaction(txn("BUY", "AAA", NOV3, 10, 100.0, 10))
    mine.add_holding(Holding(symbol="AAA", sector="power", qty=10, avg_buy_price=100.0,
                             adj_avg_price=100.0, adj_qty=10, buy_date="2026-11-03"))
    other = store_for("u2")
    other.append_transaction(txn("BUY", "SECRET", NOV3, 10, 100.0, 10))
    res = client.get("/portfolio/buys")
    assert res.status_code == 200
    body = res.json()
    assert "SECRET" not in res.text
    assert body["as_of"] == "2026-12-15" and body["n"] == 1
    assert body["months"][0]["buys"][0]["pct"] == pytest.approx(20.0, abs=0.01)


def test_the_route_with_no_buys_answers_an_empty_record(tmp_path, monkeypatch):
    client, _ = _client(tmp_path, monkeypatch, "u3")
    body = client.get("/portfolio/buys").json()
    assert body["n"] == 0 and body["months"] == [] and body["verdict"]["state"] == "too_early"


def test_the_route_still_answers_when_the_nifty_cannot_be_read(tmp_path, monkeypatch):
    client, store_for = _client(tmp_path, monkeypatch, "u1")
    store_for("u1").append_transaction(txn("BUY", "AAA", NOV3, 10, 100.0, 10))
    store_for("u1").add_holding(Holding(symbol="AAA", sector="power", qty=10, avg_buy_price=100.0,
                                        adj_avg_price=100.0, adj_qty=10, buy_date="2026-11-03"))

    def down():
        raise RuntimeError("provider down")

    monkeypatch.setattr(papi, "_benchmark", down)
    body = client.get("/portfolio/buys").json()
    assert body["n"] == 1 and body["unpriced"] == 1
    assert body["months"][0]["buys"][0]["reason"] == "no Nifty 50 price for a needed day"
