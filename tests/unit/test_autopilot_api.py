"""Autopilot API routes (spec §6). Reuses the test_portfolio_api fixture style."""
from datetime import date, datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from backend.shared.schemas.portfolio import Holding, TransactionRecord
from core.intelligence.rl import nse_calendar
from core.intelligence.rl.workflows.daily_review import SessionClose
from core.portfolio.store import PortfolioStore


# FIX-086: a sale by hand waits for the close, so these are made on a Friday evening.
FRIDAY_EVENING = datetime(2026, 10, 23, 19, 30, tzinfo=nse_calendar.IST)


class _FlatNifty:
    def preload(self, start, end):
        return True

    def close_on(self, d):
        return 100.0


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Same pattern as tests/unit/test_portfolio_api.py: patch the module-level
    # `settings` object papi imports from core.config, so PortfolioStore()
    # (constructed with no base_dir inside the route handlers) resolves to
    # tmp_path too.
    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    # keep promotion machinery away from the real data/managed_tickers.json
    monkeypatch.setattr(papi, "promote_symbol", lambda *a, **k: {"status": "test"})
    monkeypatch.setattr(papi, "demote_symbol", lambda *a, **k: False)
    # /portfolio/performance compares with the Nifty (SA-051): a flat index
    # and flat stock closes, never the network.
    monkeypatch.setattr(papi, "_benchmark", _FlatNifty)
    monkeypatch.setattr(papi, "_sensex", _FlatNifty)
    monkeypatch.setattr(papi, "_stock_closes", lambda: (lambda symbol, d: 100.0))
    app = FastAPI()
    app.include_router(papi.router)
    return TestClient(app)


def _seed_store(tmp_path, cash=10000.0):
    s = PortfolioStore(user_id="primary", base_dir=str(tmp_path))
    p = s.load()
    p.holdings = [Holding(symbol="MARUTI", sector="automobile", qty=10,
                          avg_buy_price=100.0, adj_avg_price=100.0, adj_qty=10,
                          buy_date="2026-06-01")]
    p.cash_deployable, p.capital_in, p.autopilot = cash, 11000.0, True
    s.save(p)
    s.append_transaction(TransactionRecord(
        txn_id="t1", date="2026-07-13", ts=datetime.now(timezone.utc).isoformat(),
        user_id="primary", symbol="MARUTI", side="SELL", qty=2, price=110.0,
        value=220.0, cash_before=0.0, cash_after=220.0, holding_qty_after=8,
        realized_pnl=20.0, verdict="TRIM"))
    s.append_value_point({"date": "2026-07-12", "market_value": 900.0, "cash": cash,
                          "total_equity": 900.0 + cash, "capital_in": 11000.0,
                          "day_change_pct": None})
    s.append_value_point({"date": "2026-07-13", "market_value": 1000.0, "cash": cash,
                          "total_equity": 1000.0 + cash, "capital_in": 11000.0,
                          "day_change_pct": 0.91})
    return s


def test_transactions_newest_first(client, tmp_path):
    _seed_store(tmp_path)
    r = client.get("/portfolio/transactions?limit=10")
    assert r.status_code == 200
    assert r.json()["transactions"][0]["txn_id"] == "t1"


def test_performance_from_value_history(client, tmp_path):
    _seed_store(tmp_path, cash=10000.0)
    r = client.get("/portfolio/performance")
    assert r.status_code == 200
    d = r.json()
    assert d["cash"] == 10000.0
    assert d["market_value"] == 1000.0
    assert d["total_equity"] == 11000.0
    assert d["realized_pnl"] == 20.0
    assert d["unrealized_pnl"] == pytest.approx(-20.0)   # total 0 − realized 20
    assert d["day_change_pct"] == 0.91
    assert d["autopilot"] is True
    assert len(d["history"]) == 2
    assert d["as_of"] == "2026-07-13"            # AUD-008: figure's reference date


def test_performance_empty_portfolio_accounting_on(client, tmp_path):
    """Cash accounting ON + no holdings + no value history yet (transient
    state right after opt-in): market value is 0.0 — known, not unknown —
    so total_equity == cash and the P&L fields compute (no nulls)."""
    s = PortfolioStore(user_id="primary", base_dir=str(tmp_path))
    p = s.load()
    p.cash_deployable, p.capital_in, p.autopilot = 10000.0, 10000.0, True
    s.save(p)
    r = client.get("/portfolio/performance")
    assert r.status_code == 200
    d = r.json()
    assert d["market_value"] == 0.0
    assert d["total_equity"] == 10000.0          # == cash
    assert d["autopilot"] is True
    assert d["total_return_pct"] is not None     # capital_in > 0 — computes
    assert d["total_return_pct"] == pytest.approx(0.0)
    assert d["unrealized_pnl"] is not None


def test_manual_add_records_txn_and_capital(client, tmp_path):
    _seed_store(tmp_path)
    r = client.post("/portfolio/holdings", json={
        "symbol": "MARUTI", "sector": "automobile", "qty": 5,
        "buy_date": "2026-07-13", "price": 120.0})
    assert r.status_code == 200
    assert r.json()["transaction"]["source"] == "manual"
    s = PortfolioStore(user_id="primary", base_dir=str(tmp_path))
    p = s.load()
    # SA-048: fresh money pays for the shares and their buy charges. On
    # ₹600: STT ₹0.60 -> ₹1 (to the rupee), stamp ₹0.09, NSE 0.00307% ₹0.02,
    # SEBI ₹0.00, GST 18% of ₹0.02 = ₹0.00: ₹1.11.
    assert p.capital_in == pytest.approx(11000.0 + 600.0 + 1.11, abs=0.001)
    assert p.cash_deployable == pytest.approx(10000.0)   # unchanged — fresh money


def test_manual_delete_sells_and_credits_cash(client, tmp_path, monkeypatch):
    _seed_store(tmp_path)
    monkeypatch.setattr(papi, "session_close",
                        lambda sym, d: (SessionClose(130.0, d, "agree"), d))
    monkeypatch.setattr(papi.corp_actions, "known_rows", lambda held, on: ({}, {}))   # FIX-079
    monkeypatch.setattr(nse_calendar, "now_ist", lambda: FRIDAY_EVENING)
    r = client.delete("/portfolio/holdings/MARUTI")
    assert r.status_code == 200
    t = r.json()["transaction"]
    assert t["side"] == "SELL" and t["qty"] == 10 and t["price"] == 130.0
    s = PortfolioStore(user_id="primary", base_dir=str(tmp_path))
    p = s.load()
    assert p.holdings == []
    # SA-048: the sale's charges leave cash with it. On ₹1,300: STT ₹1.30 ->
    # ₹1, NSE ₹0.04, SEBI ₹0.00, GST ₹0.01, DP ₹15.34: ₹16.39.
    assert p.cash_deployable == pytest.approx(10000.0 + 1300.0 - 16.39, abs=0.001)
    assert t["costs"]["total"] == pytest.approx(16.39, abs=0.001)


def test_scheduler_daily_review_future_date_422():
    """AUD-044: same guard on the scheduler trigger route."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import services.api.routes.scheduler_api as sapi

    app = FastAPI()
    app.include_router(sapi.router)
    client = TestClient(app)
    resp = client.post("/scheduler/daily-review?review_date=2027-01-05")
    assert resp.status_code == 422
    assert "future" in resp.json()["detail"].lower()


@pytest.mark.parametrize("hour, minute, status", [(11, 0, 422), (15, 29, 422), (15, 30, 202)])
def test_scheduler_daily_review_refuses_a_session_that_has_not_closed(monkeypatch, hour, minute,
                                                                     status):
    """FIX-024: today before 15:30 IST has no close to grade, and the pipeline
    after the reviews would book trades at the session before's closes."""
    import core.intelligence.rl.nse_calendar as cal
    import services.api.routes.scheduler_api as sapi
    monkeypatch.setattr(cal, "now_ist", lambda: datetime.combine(
        date.today(), datetime.min.time().replace(hour=hour, minute=minute), cal.IST))
    ran = []

    async def no_reviews(tickers, dates, skip_existing=False, trigger=""):
        ran.append((dates, trigger))
    monkeypatch.setattr(sapi, "_review_task", no_reviews)
    app = FastAPI()
    app.include_router(sapi.router)
    resp = TestClient(app).post(f"/scheduler/daily-review?review_date={date.today().isoformat()}")
    assert resp.status_code == status
    if status == 422:
        assert "has not closed yet (15:30 IST)" in resp.json()["detail"] and ran == []
    else:
        # SA-036 step D: the run is recorded as this route's.
        assert ran == [([date.today()], "POST /scheduler/daily-review")]


def test_manual_delete_is_idempotent_and_atomic(client, tmp_path, monkeypatch):
    """AUD-007: delete = ONE critical section; repeating it must 404 and must
    not double-record the SELL in the ledger."""
    _seed_store(tmp_path)
    monkeypatch.setattr(papi, "session_close",
                        lambda sym, d: (SessionClose(120.0, d, "agree"), d))
    monkeypatch.setattr(papi.corp_actions, "known_rows", lambda held, on: ({}, {}))   # FIX-079
    monkeypatch.setattr(nse_calendar, "now_ist", lambda: FRIDAY_EVENING)
    r1 = client.delete("/portfolio/holdings/MARUTI")
    assert r1.status_code == 200
    r2 = client.delete("/portfolio/holdings/MARUTI")
    assert r2.status_code == 404
    s = PortfolioStore(user_id="primary", base_dir=str(tmp_path))
    sells = [t for t in s.load_transactions() if t.side == "SELL" and t.source == "manual"]
    assert len(sells) == 1
    p = s.load()
    assert p.holdings == []
    # Charged once (SA-048): on ₹1,200, STT ₹1, NSE ₹0.04, GST ₹0.01, DP ₹15.34.
    assert p.cash_deployable == pytest.approx(10000.0 + 10 * 120.0 - 16.39, abs=0.001)


def test_manual_add_identical_retry_dedupes(client, tmp_path, monkeypatch):
    """AUD-007: manual txn ids are state-derived — an identical same-day retry
    (client timeout + resubmit) must not double-record in the ledger."""
    _seed_store(tmp_path)
    monkeypatch.setattr(papi, "close_on", lambda sym, d: 50.0)
    body = {"symbol": "TCS", "sector": "it_sector", "qty": 5, "buy_date": "2026-07-01"}
    r1 = client.post("/portfolio/holdings", json=body)
    r2 = client.post("/portfolio/holdings", json=body)
    assert r1.status_code == 200 and r2.status_code == 200
    s = PortfolioStore(user_id="primary", base_dir=str(tmp_path))
    buys = [t for t in s.load_transactions() if t.side == "BUY" and t.symbol == "TCS"]
    assert len(buys) == 1, "identical same-day manual add must dedupe in the ledger"


def test_import_csv_credits_capital_in(client, tmp_path):
    """AUD-007 parity: CSV import must credit capital_in like POST /holdings."""
    _seed_store(tmp_path)
    csv_text = "symbol,sector,qty,avg_buy_price,buy_date\nINFY,it_sector,4,1500,2026-07-01\n"
    resp = client.post("/portfolio/import-csv", content=csv_text)
    assert resp.status_code == 200 and resp.json()["imported"] == 1
    p = PortfolioStore(user_id="primary", base_dir=str(tmp_path)).load()
    # With the buy charges (SA-048). On ₹6,000: STT ₹6, stamp ₹0.90, NSE
    # ₹0.18, SEBI ₹0.01, GST 18% of ₹0.19 = ₹0.03: ₹7.12.
    assert p.capital_in == pytest.approx(11000.0 + 4 * 1500.0 + 7.12, abs=0.001)
