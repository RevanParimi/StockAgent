"""PORT-UI-2: the Portfolio screen's period chips: the size-matched yardstick, the
dated decision changes and "before vs after". Every expected figure is worked
out by hand in the comments, never read back from the implementation.
"""
from __future__ import annotations

from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from backend.shared.schemas.portfolio import Holding
from core.audit import size_yard
from core.portfolio import period_view as PV
from core.portfolio import results as R
from core.portfolio.store import PortfolioStore

LISTS = {"NIFTY 100": ["AAA"], "NIFTY MIDCAP 150": ["BBB"], "NIFTY SMALLCAP 250": ["DDD"]}


def _h(sym, qty, cost):
    return Holding(symbol=sym, sector="power", qty=qty, avg_buy_price=cost,
                   adj_avg_price=cost, adj_qty=qty, buy_date="2026-01-06")


# -- The dated list --------------------------------------------------------------

def test_the_dated_list_is_oldest_first_and_skips_a_bad_row(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("changes:\n"
                 "  - {id: B, date: 2026-12-05, label: second}\n"
                 "  - {id: A, date: 2026-12-01, label: first}\n"
                 "  - {id: BAD, date: not-a-day, label: no}\n"
                 "  - {date: 2026-12-02, label: no id}\n")
    assert PV.load_changes(f) == [{"id": "A", "date": "2026-12-01", "label": "first"},
                                  {"id": "B", "date": "2026-12-05", "label": "second"}]


def test_an_unreadable_list_is_no_markers_not_an_error(tmp_path):
    assert PV.load_changes(tmp_path / "missing.yaml") == []
    (tmp_path / "bad.yaml").write_text("changes: [unclosed")
    assert PV.load_changes(tmp_path / "bad.yaml") == []


def test_the_shipped_list_is_well_formed():
    rows = PV.load_changes()
    assert rows, "the repository's decision_changes.yaml holds at least one change"
    import re
    internal = re.compile(r"\b(verdicts?|convictions?|shelf|shelved|regimes?|aggregator|dossier|dimensions?)\b", re.I)
    for r in rows:
        assert not internal.search(r["label"]), f"{r['id']}: a member reads this label in plain words"
    assert {r["id"] for r in rows} >= {"FLOOR-1"}
    for r in rows:
        assert date.fromisoformat(r["date"]) and r["label"]
    assert [r["date"] for r in rows] == sorted(r["date"] for r in rows)


def test_the_second_search_split_is_marked_from_its_first_saturday():
    """PR-044 changes what half the deep dives read. It could first act in the
    discovery run of Saturday 26 Dec 2026, so that is the day the curve marks."""
    marked = {r["id"]: r for r in PV.load_changes()}
    assert marked["PR-044"]["date"] == "2026-12-26"
    assert "half" in marked["PR-044"]["label"].lower()


# -- The size mix and the yardstick ------------------------------------------------

def test_the_mix_is_each_size_s_share_of_what_was_paid():
    """AAA large: 10 x 100 = 1,000. BBB mid: 10 x 300 = 3,000. CCC is in no list,
    so micro: 10 x 100 = 1,000. A holding with no cost (0) counts for nothing.
    Total 5,000: large 0.2, mid 0.6, micro 0.2."""
    mix = PV.size_mix([_h("AAA", 10, 100.0), _h("BBB", 10, 300.0), _h("CCC", 10, 100.0),
                       _h("DDD", 0, 50.0)], LISTS)
    assert mix == pytest.approx({"large": 0.2, "mid": 0.6, "micro": 0.2})
    assert PV.size_mix([], LISTS) == {}


CLOSES = {"NIFTY 100": {"2026-01-05": 100.0, "2026-02-06": 110.0},
          "NIFTY MIDCAP 150": {"2026-01-05": 200.0, "2026-02-06": 190.0},
          "NIFTY MICROCAP 250": {"2026-01-05": 50.0, "2026-02-06": 60.0}}
WINDOW = {"available": True, "from": "2026-01-05", "to": "2026-02-06"}
MIX = {"large": 0.2, "mid": 0.6, "micro": 0.2}
ONE_DEPOSIT = [R.Flow(date(2026, 1, 5), 1_000_000.0)]


def test_the_yardstick_weights_each_index_move_by_the_mix():
    """One deposit on the start day. NIFTY 100 100 -> 110 = +10%; MIDCAP 150
    200 -> 190 = -5%; MICROCAP 250 50 -> 60 = +20%. 0.2 x 10 + 0.6 x (-5) +
    0.2 x 20 = 2 - 3 + 4 = +3.0%."""
    y = PV.yardstick(WINDOW, MIX, CLOSES, ONE_DEPOSIT)
    assert y["available"] is True
    assert y["pct"] == pytest.approx(3.0)
    assert (y["from"], y["to"]) == ("2026-01-05", "2026-02-06")
    assert "cash not counted" in y["basis"] and "same deposits" in y["basis"]


def test_the_yardstick_is_money_weighted_a_mid_period_deposit_buys_at_its_own_days_close():
    """50/50 large and mid. Large: 100 on 5 Jan, 125 on 19 Jan, 110 on 6 Feb.
    Mid: 200, 200, 220. Deposits: 10,00,000 on 5 Jan and 2,00,000 on 19 Jan.
    First deposit at 6 Feb: 0.5 x 110/100 + 0.5 x 220/200 = 1.10 -> 11,00,000.
    Second: 0.5 x 110/125 + 0.5 x 220/200 = 0.44 + 0.55 = 0.99 -> 1,98,000.
    End 12,98,000; start 10,00,000; inside 2,00,000:
    (12,98,000 - 10,00,000 - 2,00,000) / 12,00,000 = +8.17%. Taking each index's
    own move since 5 Jan with no regard to the deposit would say +10.0%."""
    closes = {"NIFTY 100": {"2026-01-05": 100.0, "2026-01-19": 125.0, "2026-02-06": 110.0},
              "NIFTY MIDCAP 150": {"2026-01-05": 200.0, "2026-01-19": 200.0, "2026-02-06": 220.0}}
    flows = [R.Flow(date(2026, 1, 5), 1_000_000.0), R.Flow(date(2026, 1, 19), 200_000.0)]
    y = PV.yardstick(WINDOW, {"large": 0.5, "mid": 0.5}, closes, flows)
    assert y["available"] is True
    assert y["pct"] == pytest.approx(98_000 / 1_200_000 * 100, abs=1e-6)   # 8.1667
    assert y["pct"] != pytest.approx(10.0)


def test_deposits_before_the_window_keep_their_growth():
    """Window 19 Jan to 6 Feb, 100% large (NIFTY 100: 100, 125, 110). Deposits:
    10,00,000 on 5 Jan = 10,000 units; 2,00,000 on 19 Jan, the window's first
    day, so already in the start = 1,600 units. Start 11,600 x 125 = 14,50,000;
    end 11,600 x 110 = 12,76,000; nothing deposited inside, so
    (12,76,000 - 14,50,000) / 14,50,000 = -12.0%. Taking the deposits at face
    value (12,00,000) would say +6.3%, a gain that never happened."""
    closes = {"NIFTY 100": {"2026-01-05": 100.0, "2026-01-19": 125.0, "2026-02-06": 110.0}}
    flows = [R.Flow(date(2026, 1, 5), 1_000_000.0), R.Flow(date(2026, 1, 19), 200_000.0)]
    window = {"available": True, "from": "2026-01-19", "to": "2026-02-06"}
    y = PV.yardstick(window, {"large": 1.0}, closes, flows)
    assert y["available"] is True
    assert y["pct"] == pytest.approx(-12.0, abs=1e-6)


def test_a_deposit_day_with_no_stored_close_is_unavailable():
    closes = {"NIFTY 100": {"2026-01-05": 100.0, "2026-02-06": 110.0}}
    flows = [R.Flow(date(2026, 1, 5), 1_000_000.0), R.Flow(date(2026, 1, 19), 200_000.0)]
    y = PV.yardstick(WINDOW, {"large": 1.0}, closes, flows)
    assert y["available"] is False
    assert "NIFTY 100" in y["reason"] and "2026-01-19" in y["reason"]


def test_a_deposit_that_could_not_be_valued_makes_the_yardstick_unavailable():
    flows = [R.Flow(date(2026, 1, 5), 1_000_000.0),
             R.Flow(date(2026, 1, 19), None, "no close for ZZZ")]
    closes = {"NIFTY 100": {"2026-01-05": 100.0, "2026-02-06": 110.0}}
    y = PV.yardstick(WINDOW, {"large": 1.0}, closes, flows)
    assert y["available"] is False and y["reason"] == "no close for ZZZ"


def test_a_day_with_no_stored_close_is_unavailable_never_another_days_close():
    closes = {**CLOSES, "NIFTY MIDCAP 150": {"2026-01-04": 199.0, "2026-01-05": 200.0}}
    y = PV.yardstick(WINDOW, MIX, closes, ONE_DEPOSIT)   # the 6 Feb close is missing
    assert y["available"] is False
    assert "NIFTY MIDCAP 150" in y["reason"] and "2026-02-06" in y["reason"]
    assert "pct" not in y


@pytest.mark.parametrize("window,mix,closes,part", [
    (None, MIX, CLOSES, "no period"),
    ({"available": False, "reason": "younger"}, MIX, CLOSES, "no period"),
    (WINDOW, {}, CLOSES, "no holdings"),
    (WINDOW, MIX, {}, "not stored"),
    (WINDOW, {"large": 1.0}, {"NIFTY 100": {"2026-01-05": 0.0, "2026-02-06": 110.0}}, "not usable"),
])
def test_the_yardstick_says_why_it_is_unavailable(window, mix, closes, part):
    y = PV.yardstick(window, mix, closes, ONE_DEPOSIT)
    assert y["available"] is False and part in y["reason"]


def test_stored_size_data_reads_the_cache_files_and_nothing_else(tmp_path, monkeypatch):
    (tmp_path / "members.json").write_text(
        '{"fetched_on": "2026-12-01", "lists": {"NIFTY 100": ["AAA"], '
        '"NIFTY MIDCAP 150": [], "NIFTY SMALLCAP 250": []}}')
    (tmp_path / "closes.json").write_text('{"NIFTY 100": {"2026-01-05": 100.0}}')
    monkeypatch.setattr(size_yard, "_fetch_members",
                        lambda *a, **k: pytest.fail("the page must not read NSE"))
    monkeypatch.setattr(size_yard, "_fetch_closes",
                        lambda *a, **k: pytest.fail("the page must not read NSE"))
    lists, closes = PV.stored_size_data(str(tmp_path))
    assert lists["NIFTY 100"] == ["AAA"] and closes["NIFTY 100"]["2026-01-05"] == 100.0
    assert PV.stored_size_data(str(tmp_path / "nothing")) == (None, {})


# -- Before vs after a change -------------------------------------------------------

def _pt(day, equity, capital):
    return {"date": day, "market_value": 0.0, "cash": equity, "total_equity": equity,
            "capital_in": capital, "recorded_at": f"{day}T11:30:00+00:00"}


POINTS = [_pt("2026-01-05", 1_000_000.0, 1_000_000.0),
          _pt("2026-01-19", 1_210_000.0, 1_200_000.0),      # 2,00,000 in on 19 Jan
          _pt("2026-02-06", 1_240_000.0, 1_200_000.0)]
NIFTY = {date(2026, 1, 5): 100.0, date(2026, 1, 19): 125.0, date(2026, 2, 6): 110.0}


def _trade(closed, pct=5.0):
    return R.Trade(symbol="X", opened=date(2026, 1, 6), closed=date.fromisoformat(closed),
                   realized=pct, cost=100.0, source="autopilot")


def _rows(changes, trades, **kw):
    return PV.before_after(changes, POINTS, [], trades, close_on=NIFTY.__getitem__,
                           stock_close_on=None, **kw)


def test_before_and_after_the_portfolio_against_the_nifty():
    """A change on 19 Jan. After: from the last valuation before it (5 Jan,
    ₹10,00,000) to 6 Feb (₹12,40,000) with ₹2,00,000 deposited between:
    (12,40,000 - 10,00,000 - 2,00,000) / 12,00,000 = +3.33%. The Nifty: 10,000
    units at 100 plus 1,600 bought at 125 = 11,600 x 110 = ₹12,76,000, so
    (12,76,000 - 10,00,000 - 2,00,000) / 12,00,000 = +6.33%. Before: to 18 Jan,
    the last valuation is 5 Jan, the first deposit's own day: 0% against 0%."""
    [row] = _rows([{"id": "X-1", "date": "2026-01-19", "label": "x"}], [])
    after = row["after"]["portfolio_vs_nifty"]
    assert after["available"] is True
    assert after["portfolio_pct"] == pytest.approx(3.3333, abs=1e-3)
    assert after["nifty_pct"] == pytest.approx(6.3333, abs=1e-3)
    assert (after["from"], after["to"]) == ("2026-01-05", "2026-02-06")
    before = row["before"]["portfolio_vs_nifty"]
    assert before["available"] is True and before["to"] == "2026-01-05"
    assert before["portfolio_pct"] == pytest.approx(0.0) and before["nifty_pct"] == pytest.approx(0.0)


def test_a_change_after_the_last_valuation_has_no_after_figure():
    [row] = _rows([{"id": "X-2", "date": "2026-03-01", "label": "x"}], [])
    assert row["after"]["portfolio_vs_nifty"]["available"] is False
    assert "no valuation since" in row["after"]["portfolio_vs_nifty"]["reason"]


def test_the_before_figure_is_told_even_when_the_change_is_after_the_last_valuation():
    """A change on 1 Mar, the last valuation 6 Feb: no after figure, but the
    before figure (first deposit to 6 Feb) exists. Portfolio: (12,40,000 -
    12,00,000 deposited) / 12,00,000 = +3.33%; the Nifty: 11,600 units x 110 =
    12,76,000, so +6.33%."""
    [row] = _rows([{"id": "X-2", "date": "2026-03-01", "label": "x"}], [])
    before = row["before"]["portfolio_vs_nifty"]
    assert before["available"] is True
    assert before["portfolio_pct"] == pytest.approx(3.3333, abs=1e-3)
    assert before["nifty_pct"] == pytest.approx(6.3333, abs=1e-3)
    assert row["after"]["portfolio_vs_nifty"]["available"] is False


def test_too_few_closed_trades_says_too_early_and_states_the_minimum():
    """Closes by day: 10 Jan, 12 Jan before the 19 Jan change; 25 Jan after.
    With a minimum of 2 the after side has 1, so: too early."""
    trades = [_trade("2026-01-10"), _trade("2026-01-12"), _trade("2026-01-25")]
    [row] = _rows([{"id": "X-1", "date": "2026-01-19", "label": "x"}], trades, min_trades=2)
    assert (row["before"]["trades"]["known"], row["after"]["trades"]["known"]) == (2, 1)
    assert row["verdict"] == "too_early"
    assert row["note"] == ("too early to judge: it needs 2 closed trades on each side, "
                           "there are 2 before and 1 after")


def test_enough_trades_on_both_sides_shows_the_figures_and_no_note():
    """A trade closed on the change's own day counts after it (on or after)."""
    trades = [_trade("2026-01-10", 10.0), _trade("2026-01-12", -4.0),
              _trade("2026-01-19", 2.0), _trade("2026-01-25", -6.0)]
    [row] = _rows([{"id": "X-1", "date": "2026-01-19", "label": "x"}], trades, min_trades=2)
    assert row["verdict"] == "enough" and row["note"] is None
    b, a = row["before"]["trades"], row["after"]["trades"]
    assert (b["closed"], a["closed"]) == (2, 2)
    assert b["win_rate_pct"] == 50.0 and b["expectancy_pct"] == pytest.approx(3.0)   # (10 - 4) / 2
    assert a["expectancy_pct"] == pytest.approx(-2.0)                                # (2 - 6) / 2


def test_the_shipped_minimum_is_ten_and_a_trade_with_no_cost_is_not_counted():
    assert PV.MIN_TRADES == 10
    unknown = R.Trade(symbol="X", opened=None, closed=date(2026, 1, 10), realized=1.0,
                      cost=None, source="import")
    trades = [unknown] * 12 + [_trade("2026-01-25")] * 12
    [row] = _rows([{"id": "X-1", "date": "2026-01-19", "label": "x"}], trades)
    assert row["before"]["trades"]["closed"] == 12 and row["before"]["trades"]["known"] == 0
    assert row["verdict"] == "too_early"


# -- Through the endpoint -------------------------------------------------------------

@pytest.fixture
def client(tmp_path, monkeypatch):
    class Nifty:
        def preload(self, a, b):
            return True

        def close_on(self, d):
            return NIFTY[d]

    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(papi, "_benchmark", Nifty)
    monkeypatch.setattr(papi, "_sensex", Nifty)
    monkeypatch.setattr(papi, "_stock_closes", lambda: (lambda symbol, d: 100.0))
    f = tmp_path / "changes.yaml"
    f.write_text("changes:\n  - {id: X-1, date: 2026-01-19, label: a change}\n")
    monkeypatch.setattr(PV, "CHANGES_PATH", f)
    s = PortfolioStore(user_id="primary", base_dir=str(tmp_path))
    p = s.load()
    p.cash_deployable, p.capital_in, p.autopilot = 1_000_000.0, 1_000_000.0, True
    p.holdings = [_h("AAA", 10, 100.0)]
    s.save(p)
    for pt in POINTS:
        s.append_value_point(pt)
    app = FastAPI()
    app.include_router(papi.router)
    app.dependency_overrides[papi.get_current_user] = lambda: {"user_id": "primary", "role": "owner"}
    return TestClient(app)


def test_performance_carries_all_the_yardstick_the_markers_and_before_after(client, monkeypatch):
    monkeypatch.setattr(PV, "stored_size_data", lambda: (
        LISTS, {"NIFTY 100": {"2026-01-05": 100.0, "2026-01-19": 125.0, "2026-02-06": 110.0}}))
    calls = []
    real = R.capital_flows
    monkeypatch.setattr(R, "capital_flows", lambda *a, **k: calls.append(1) or real(*a, **k))
    d = client.get("/portfolio/performance").json()
    assert len(calls) == 1, "the deposits are valued once for the whole screen"
    assert d["range_points"]["All"] > 1000 and d["ranges"]["All"]["available"] is True
    pv = d["period_view"]
    assert pv["changes"] == [{"id": "X-1", "date": "2026-01-19", "label": "a change"}]
    # the one holding is large (AAA in NIFTY 100); the same two deposits (10,00,000 on 5 Jan,
    # 2,00,000 on 19 Jan) put in it at their own days' closes 100 and 125, worth 110 on 6 Feb:
    # 11,00,000 + 1,76,000 = 12,76,000; (12,76,000 - 10,00,000 - 2,00,000) / 12,00,000 = +6.33%
    assert pv["yardstick"]["All"]["available"] is True
    assert pv["yardstick"]["All"]["pct"] == pytest.approx(6.3333, abs=1e-3)
    assert (pv["yardstick"]["All"]["from"], pv["yardstick"]["All"]["to"]) == ("2026-01-05", "2026-02-06")
    assert pv["before_after"][0]["id"] == "X-1" and pv["min_trades"] == 10
    assert pv["before_after"][0]["verdict"] == "too_early"


def test_with_no_stored_index_data_the_yardstick_is_unavailable_and_the_page_still_loads(client, monkeypatch):
    monkeypatch.setattr(PV, "stored_size_data", lambda: (None, {}))
    r = client.get("/portfolio/performance")
    assert r.status_code == 200
    y = r.json()["period_view"]["yardstick"]["All"]
    assert y["available"] is False and "not stored" in y["reason"]
    assert r.json()["vs_nifty"]["available"] is True        # the Nifty comparison is untouched


def test_a_failing_period_view_leaves_the_rest_of_the_page_whole(client, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(PV, "build", boom)
    r = client.get("/portfolio/performance")
    assert r.status_code == 200
    d = r.json()
    assert d["period_view"] is None
    assert d["vs_nifty"]["available"] is True and d["ranges"]["1M"]["available"] is True


# -- PORT-UI-3: a deposit on a day the exchange was shut ------------------------------

def test_a_deposit_on_a_saturday_stands_on_the_friday_close_not_unavailable():
    """11 Jul 2026 was a Saturday (the owner's phone said 'the NIFTY MIDCAP 150 close for
    2026-07-11 is not stored yet'). 10,00,000 put in on Sat 11 Jul buys at Friday 10 Jul's
    close, 100; worth 110 on Fri 7 Aug: 11,00,000 against 10,00,000 = +10.0%."""
    closes = {"NIFTY 100": {"2026-07-10": 100.0, "2026-08-07": 110.0}}
    flows = [R.Flow(date(2026, 7, 11), 1_000_000.0)]
    window = {"available": True, "from": "2026-07-11", "to": "2026-08-07"}
    y = PV.yardstick(window, {"large": 1.0}, closes, flows)
    assert y["available"] is True, y
    assert y["pct"] == pytest.approx(10.0, abs=1e-6)


def test_a_trading_day_with_no_stored_close_is_still_unavailable_after_the_weekend_rule():
    closes = {"NIFTY 100": {"2026-07-10": 100.0}}          # Fri 7 Aug (a session) is missing
    flows = [R.Flow(date(2026, 7, 11), 1_000_000.0)]
    window = {"available": True, "from": "2026-07-11", "to": "2026-08-07"}
    y = PV.yardstick(window, {"large": 1.0}, closes, flows)
    assert y["available"] is False and "2026-08-07" in y["reason"]
