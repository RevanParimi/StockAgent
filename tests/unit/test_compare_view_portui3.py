"""PORT-UI-3: the comparison the Portfolio screen opens with. Every expected figure is worked
out by hand in the comments, never read back from the implementation.

The book: ₹10,00,000 in on Mon 5 Jan, ₹2,00,000 more on Mon 19 Jan, valued 12,10,000 on the
19th (after the deposit) and 12,40,000 on Fri 6 Feb. Nifty 50: 100, 125, 110. Sensex: 1000,
1100, 1210.
"""
from __future__ import annotations

from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from backend.shared.schemas.portfolio import Holding
from core.portfolio import compare_view as CV
from core.portfolio import period_view as PV
from core.portfolio import results as R
from core.portfolio.store import PortfolioStore

D1, D2, D3 = date(2026, 1, 5), date(2026, 1, 19), date(2026, 2, 6)
POINTS = [{"date": "2026-01-05", "total_equity": 1_000_000.0, "capital_in": 1_000_000.0},
          {"date": "2026-01-19", "total_equity": 1_210_000.0, "capital_in": 1_200_000.0},
          {"date": "2026-02-06", "total_equity": 1_240_000.0, "capital_in": 1_200_000.0}]
FLOWS = [R.Flow(D1, 1_000_000.0), R.Flow(D2, 200_000.0)]
NIFTY = {D1: 100.0, D2: 125.0, D3: 110.0}
SENSEX = {D1: 1000.0, D2: 1100.0, D3: 1210.0}
LISTS = {"NIFTY 100": ["AAA"], "NIFTY MIDCAP 150": ["BBB"], "NIFTY SMALLCAP 250": ["DDD"]}
SIZE_CLOSES = {"NIFTY 100": {"2026-01-05": 100.0, "2026-01-19": 125.0, "2026-02-06": 110.0}}


def _h(sym, qty, cost):
    return Holding(symbol=sym, sector="power", qty=qty, avg_buy_price=cost,
                   adj_avg_price=cost, adj_qty=qty, buy_date="2026-01-06")


def _close(table):
    def close_on(d):
        if d not in table:
            raise KeyError(d)
        return table[d]
    return close_on


def _build(points=POINTS, flows=FLOWS, sensex=SENSEX, nifty=NIFTY, lists=LISTS,
           closes=SIZE_CLOSES, periods=None):
    return CV.build(points, flows, nifty_close_on=_close(nifty),
                    sensex_close_on=_close(sensex) if sensex is not None else None,
                    holdings=[_h("AAA", 10, 100.0)], lists=lists, closes=closes, periods=periods)


def test_since_the_start_every_line_is_the_money_weighted_return_to_that_day():
    per = _build()["periods"]["Start"]
    assert per["dates"] == ["2026-01-05", "2026-01-19", "2026-02-06"]
    you, nifty, sensex = (per["lines"][k]["pct"] for k in ("you", "nifty", "sensex"))
    # you: (10,00,000 - 10,00,000) / 10,00,000 = 0%; (12,10,000 - 12,00,000) / 12,00,000
    # = +0.8333%; (12,40,000 - 12,00,000) / 12,00,000 = +3.3333%
    assert you == pytest.approx([0.0, 0.8333, 3.3333], abs=1e-4)
    # nifty: 10,000 units; + 1,600 = 11,600. 10,000 x 100 = 10,00,000 -> 0%;
    # 11,600 x 125 = 14,50,000 -> (14,50,000 - 12,00,000) / 12,00,000 = +20.8333%;
    # 11,600 x 110 = 12,76,000 -> +6.3333%
    assert nifty == pytest.approx([0.0, 20.8333, 6.3333], abs=1e-4)
    # sensex: 1,000 units + 200,000 / 1,100 = 181.818 = 1,181.818; x 1,100 = 13,00,000 ->
    # +8.3333%; x 1,210 = 14,30,000 -> (14,30,000 - 12,00,000) / 12,00,000 = +19.1667%
    assert sensex == pytest.approx([0.0, 8.3333, 19.1667], abs=1e-4)
    # the gap is you minus the line, in points: 3.3333 - 6.3333 = -3.0 against the Nifty
    assert per["gaps"]["nifty"][-1] == pytest.approx(-3.0, abs=1e-4)
    assert per["gaps"]["sensex"][-1] == pytest.approx(3.3333 - 19.1667, abs=1e-4)


def test_a_period_starts_every_line_at_zero_and_a_deposit_is_not_growth():
    per = _build(periods={"P2": 2})["periods"]["P2"]
    assert per["dates"] == ["2026-01-19", "2026-02-06"]
    assert all(per["lines"][k]["pct"][0] == 0.0 for k in CV.LINES)
    # from the 19 Jan valuation (12,10,000, after the deposit; no money in since):
    # you (12,40,000 - 12,10,000) / 12,10,000 = +2.4793%
    assert per["lines"]["you"]["pct"][-1] == pytest.approx(2.4793, abs=1e-4)
    # nifty 11,600 units: 14,50,000 -> 12,76,000 = -12.0%
    assert per["lines"]["nifty"]["pct"][-1] == pytest.approx(-12.0, abs=1e-4)
    # the Sensex over the same two days: 1,300,000 -> 1,430,000 = +10.0%
    assert per["lines"]["sensex"]["pct"][-1] == pytest.approx(10.0, abs=1e-4)


def test_a_deposit_inside_the_period_is_added_to_the_base_not_counted_as_a_gain():
    # P3 runs from 5 Jan (12 months not needed): you (12,40,000 - 10,00,000 - 2,00,000) /
    # (10,00,000 + 2,00,000) = +3.3333%, the same as since the start here
    per = _build(periods={"P3": 3})["periods"]["P3"]
    assert per["lines"]["you"]["pct"][-1] == pytest.approx(3.3333, abs=1e-4)
    assert per["lines"]["you"]["pct"][1] == pytest.approx(0.8333, abs=1e-4)


def test_the_last_point_the_matrix_cell_and_the_servers_own_comparison_agree():
    """The figure on the chip (results.vs_nifty over the same dates) is the last point of
    the line and the matrix cell, for the portfolio and the Nifty, since the start and over
    a two-point window."""
    out = _build(periods={"Start": None, "P2": 2})
    ref = R.portfolio_vs_nifty(POINTS, [], close_on=_close(NIFTY), stock_close_on=None,
                               ranges={"P2": 2}, flows=FLOWS)
    chips = {"Start": ref["since_start"], "P2": ref["ranges"]["P2"]}
    for name, chip in chips.items():
        assert chip["available"] is True
        assert out["matrix"]["you"][name]["pct"] == pytest.approx(chip["portfolio_pct"], abs=0.006)
        assert out["matrix"]["nifty"][name]["pct"] == pytest.approx(chip["nifty_pct"], abs=0.006)
        assert out["matrix"]["nifty"][name]["gap_points"] == pytest.approx(chip["gap_points"], abs=0.006)
        per = out["periods"][name]
        for key in CV.LINES:
            assert per["lines"][key]["pct"][-1] == out["matrix"][key][name].get("pct")


def test_the_size_line_is_the_yardstick_over_the_same_dates():
    out = _build(periods={"Start": None, "P2": 2})
    # AAA is a large company: the size mix is all NIFTY 100 (100, 125, 110), so the size line
    # is the Nifty's own here: 0, +20.8333, +6.3333 since the start
    assert out["periods"]["Start"]["lines"]["size"]["pct"] == pytest.approx([0.0, 20.8333, 6.3333], abs=1e-4)
    yard = PV.yardstick({"available": True, "from": "2026-01-05", "to": "2026-02-06"},
                        {"large": 1.0}, SIZE_CLOSES, FLOWS)
    assert out["matrix"]["size"]["Start"]["pct"] == pytest.approx(yard["pct"], abs=1e-3)


def test_a_book_younger_than_the_period_says_so_instead_of_claiming_it():
    out = _build(periods={"1M": 22, "Start": None})
    assert out["periods"]["1M"] == {"available": False, "reason": "younger"}
    assert out["matrix"]["you"]["1M"] == {"available": False, "reason": "younger"}
    assert out["matrix"]["you"]["Start"]["available"] is True


def test_one_valuation_is_not_a_comparison():
    out = _build(points=POINTS[:1], flows=FLOWS[:1])
    assert out["periods"]["Start"]["available"] is False
    assert out["matrix"]["nifty"]["Start"]["available"] is False


def test_a_day_with_no_sensex_close_is_a_gap_and_the_other_lines_are_whole():
    sensex = {D1: 1000.0, D2: 1100.0}                      # 6 Feb is missing
    per = _build(sensex=sensex)["periods"]["Start"]
    s = per["lines"]["sensex"]
    assert s["pct"][-1] is None and s["available"] is False and "Sensex" in s["reason"]
    assert per["gaps"]["sensex"][-1] is None
    assert per["lines"]["nifty"]["available"] is True and per["lines"]["you"]["available"] is True


def test_no_sensex_series_at_all_is_unavailable_with_a_reason_and_nothing_else_breaks():
    out = _build(sensex=None)
    cell = out["matrix"]["sensex"]["Start"]
    assert cell["available"] is False and "Sensex" in cell["reason"]
    assert out["matrix"]["nifty"]["Start"]["available"] is True


def test_a_deposit_that_could_not_be_valued_makes_the_lines_unavailable_not_a_guess():
    flows = [R.Flow(D1, 1_000_000.0), R.Flow(D2, None, "no close for ZZZ")]
    out = _build(flows=flows)
    for key in ("you", "nifty", "sensex", "size"):
        cell = out["matrix"][key]["Start"]
        assert cell["available"] is False and cell["reason"] == "a deposit could not be valued"
    # the first point (before the unvalued deposit) is still told
    assert out["periods"]["Start"]["lines"]["you"]["pct"][0] == 0.0


def test_without_stored_size_indices_the_size_line_says_why_and_the_rest_stands():
    out = _build(lists=None)
    cell = out["matrix"]["size"]["Start"]
    assert cell["available"] is False and "not stored" in cell["reason"]
    assert out["matrix"]["you"]["Start"]["available"] is True


def test_a_missing_size_close_is_a_gap_never_another_days_close():
    closes = {"NIFTY 100": {"2026-01-05": 100.0, "2026-02-06": 110.0}}    # 19 Jan missing
    per = _build(closes=closes)["periods"]["Start"]["lines"]["size"]
    assert per["pct"][1] is None and per["pct"][2] is None   # the deposit of 19 Jan has no close
    assert per["available"] is False and "2026-01-19" in per["reason"]


# -- Through the endpoint -------------------------------------------------------------

@pytest.fixture
def client(tmp_path, monkeypatch):
    class Series:
        def __init__(self, table):
            self.table = table

        def preload(self, a, b):
            return True

        def close_on(self, d):
            return self.table[d]

    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(papi, "_benchmark", lambda: Series(NIFTY))
    monkeypatch.setattr(papi, "_sensex", lambda: Series(SENSEX))
    monkeypatch.setattr(papi, "_stock_closes", lambda: (lambda symbol, d: 100.0))
    monkeypatch.setattr(PV, "stored_size_data", lambda: (LISTS, SIZE_CLOSES))
    s = PortfolioStore(user_id="primary", base_dir=str(tmp_path))
    p = s.load()
    p.cash_deployable, p.capital_in, p.autopilot = 1_000_000.0, 1_200_000.0, True
    p.holdings = [_h("AAA", 10, 100.0)]
    s.save(p)
    for pt in POINTS:
        s.append_value_point(pt)
    app = FastAPI()
    app.include_router(papi.router)
    app.dependency_overrides[papi.get_current_user] = lambda: {"user_id": "primary", "role": "owner"}
    return TestClient(app)


def test_performance_carries_the_comparison_and_its_figure_is_the_chip(client):
    d = client.get("/portfolio/performance").json()
    cmp_ = d["compare"]
    assert set(cmp_["matrix"]) == {"you", "nifty", "sensex", "size"}
    start = cmp_["matrix"]["nifty"]["Start"]
    assert start["pct"] == pytest.approx(d["vs_nifty"]["nifty_pct"], abs=0.01)
    assert cmp_["matrix"]["you"]["Start"]["pct"] == pytest.approx(d["vs_nifty"]["portfolio_pct"], abs=0.01)
    assert cmp_["matrix"]["sensex"]["Start"]["pct"] == pytest.approx(19.1667, abs=1e-3)
    assert cmp_["matrix"]["you"]["1W"] == {"available": False, "reason": "younger"}


def test_a_sensex_that_cannot_be_read_leaves_the_page_whole(client, monkeypatch):
    def boom():
        raise RuntimeError("no network")
    monkeypatch.setattr(papi, "_sensex", boom)
    r = client.get("/portfolio/performance")
    assert r.status_code == 200
    m = r.json()["compare"]["matrix"]
    assert m["sensex"]["Start"]["available"] is False and m["nifty"]["Start"]["available"] is True


def test_a_failing_comparison_leaves_the_rest_of_the_page_whole(client, monkeypatch):
    monkeypatch.setattr(CV, "build", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    r = client.get("/portfolio/performance")
    assert r.status_code == 200
    d = r.json()
    assert d["compare"] is None and d["vs_nifty"]["available"] is True and d["period_view"] is not None


def test_the_size_line_is_not_worked_when_an_earlier_deposit_could_not_be_valued():
    # Opus check 16 Dec: a deposit before the period that could not be valued leaves the index
    # lines workable (their units are constant) but the size mix depends on every deposit, so
    # period_view.yardstick says unavailable for the same dates; the size line must agree.
    flows = [R.Flow(D1, None, "no close for ZZZ"), R.Flow(D2, 200_000.0)]
    per = _build(flows=flows, periods={"P2": 2})["periods"]["P2"]
    assert per["lines"]["nifty"]["available"] is True           # constant units: still told
    size = per["lines"]["size"]
    assert size["available"] is False and size["reason"] == "a deposit could not be valued"


def test_the_reason_is_the_one_that_stops_the_last_point_not_the_first_gap():
    # 19 Jan has no Nifty close (an earlier, passing gap); on 6 Feb a deposit could not be valued,
    # which is what leaves the cell unavailable.
    nifty = {D1: 100.0, D3: 110.0}
    flows = [R.Flow(D1, 1_000_000.0), R.Flow(D3, None, "no close for ZZZ")]
    out = _build(flows=flows, nifty=nifty)
    cell = out["matrix"]["nifty"]["Start"]
    assert cell["available"] is False and cell["reason"] == "a deposit could not be valued"
