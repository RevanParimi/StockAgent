"""
tests/unit/test_import_sector_fix085.py
=======================================
FIX-085: an imported row's sector is filed as Add holding files it.

`import_csv` kept the text as typed. A row saying "Pharma" was held under
"Pharma", which is not our key "pharma": the 30% sector cap did not count it
and the reviews' forecasts, kept in the folder "pharma", were never read.

Worked by hand. A book of ₹10,00,000: ₹7,50,000 of cash and 1,000 SUNPHARMA
imported at ₹250 (₹2,50,000, 25%). An idea in pharma at ₹100 asks for
₹2,00,000. The position cap (10%) allows ₹1,00,000; the sector cap (30%,
₹3,00,000) leaves ₹50,000. So 500 shares, not 1,000.
"""
from __future__ import annotations

import random
from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.portfolio_api as papi
from backend.shared.schemas.feedback import DailyForecast, PredictionEnvelope
from core.config import settings
from core.ops.watchdog import checks as wd
from core.portfolio import autopilot as ap
from core.portfolio import sizing
from core.portfolio.advisor import build_signals
from core.portfolio.store import PortfolioStore, import_csv
from core.intelligence.rl.stores.prediction_store import PredictionStore
from services.data.verdict_store import VerdictStore
from tests.unit.test_deploy_idle_cash_sa049 import D, _idea, _pinned, _pipeline_world  # noqa: F401

HEADER = "symbol,sector,qty,avg_buy_price,buy_date\n"
MON = date(2026, 6, 8)


def _import(tmp_path, *rows: str, **kw) -> dict:
    return import_csv(HEADER + "\n".join(rows) + "\n", user_id="primary",
                      base_dir=str(tmp_path), **kw)


def _store(tmp_path) -> PortfolioStore:
    return PortfolioStore(user_id="primary", base_dir=str(tmp_path))


def _held(tmp_path) -> dict[str, str]:
    return {h.symbol: h.sector for h in _store(tmp_path).load().holdings}


def _cash(tmp_path, cash: float) -> None:
    s = _store(tmp_path)
    p = s.load()
    p.cash_deployable = p.capital_in = cash
    s.save(p)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(papi.settings, "PORTFOLIO_DATA_DIR", str(tmp_path / "books"))
    monkeypatch.setattr(papi, "close_on", lambda sym, d: 250.0)
    monkeypatch.setattr(papi, "promote_symbol", lambda *a, **k: {"status": "test"})
    monkeypatch.setattr(papi, "demote_symbol", lambda *a, **k: False)
    app = FastAPI()
    app.include_router(papi.router)
    return TestClient(app)


# ---------------------------------------------------------------------------
# The card's two rows, and what each cost
# ---------------------------------------------------------------------------

def test_pharma_with_a_capital_and_a_blank_are_the_key(tmp_path):
    """"Pharma" is "pharma"; a blank is the registry's key (SBIN: banking_bfsi)."""
    out = _import(tmp_path, "SUNPHARMA,Pharma,10,250,2026-06-01", "SBIN,,10,800,2026-06-01",
                  "CIPLA,  PHARMA ,10,1500,2026-06-01", "TCS,   ,10,3000,2026-06-01")
    assert out == {"imported": 4, "errors": []}
    assert _held(tmp_path) == {"SUNPHARMA": "pharma", "SBIN": "banking_bfsi",
                               "CIPLA": "pharma", "TCS": "it_sector"}


@pytest.mark.parametrize("typed", ["Pharma", ""])
def test_an_imported_quarter_of_the_book_counts_against_the_sector_cap(tmp_path, typed):
    _cash(tmp_path, 750_000.0)
    _import(tmp_path, f"SUNPHARMA,{typed},1000,250,2026-06-01")
    p = _store(tmp_path).load()
    marks = {"SUNPHARMA": 250.0}
    assert sizing.weights(p, marks).sector_pct == {"pharma": 25.0}
    size = sizing.size_buy(p, marks, symbol="NEWPHARMA", sector="pharma", price=100.0,
                           wanted=200_000.0, floor_cash=0.0)
    assert (size.qty, size.binding) == (500.0, "sector cap")


@pytest.mark.parametrize("typed", ["Pharma", ""])
def test_the_review_reads_an_imported_holdings_forecast(tmp_path, monkeypatch, typed):
    """The daily review keeps SUNPHARMA's forecast under "pharma": ₹250 falling to ₹225, 10%
    down. The advisor opens the holding's store as the pipeline does and must see DOWN; from
    another folder it sees nothing (FLAT), and only the price rules can sell."""
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path / "predictions"))
    days = ["2026-06-08", "2026-06-09", "2026-06-10", "2026-06-11", "2026-06-12"]
    PredictionStore("SUNPHARMA", sector="pharma").save_envelope(PredictionEnvelope(
        ticker="SUNPHARMA", sector="pharma", cycle_id="SUNPHARMA_2026-06",
        generated_at="2026-06-01T09:00:00", base_close=250.0,
        daily_forecasts=[DailyForecast(day=i + 1, date=d, predicted_close=250.0 - 5 * (i + 1),
                                       predicted_verdict="SELL", confidence=0.7)
                         for i, d in enumerate(days)]))
    _import(tmp_path, f"SUNPHARMA,{typed},1000,250,2026-06-01")
    p = _store(tmp_path).load()
    [h] = p.holdings
    sig = build_signals(h, p, MON, VerdictStore(h.symbol, sector=h.sector), {}, close=250.0)
    assert sig.envelope_direction == "DOWN"


@pytest.mark.parametrize("typed, shares", [("Pharma", 500.0), ("", 500.0), ("chemicals", 666.0)])
def test_the_review_after_an_import_buys_what_the_sector_cap_leaves(tmp_path, monkeypatch, typed, shares):
    """From the file to the ledger, by the real pipeline. ₹7,50,000 of cash, the same import, and one idea in
    pharma at ₹100: a purchase is a twelfth of the 80% target, ₹66,666 (666 shares), and the sector cap leaves
    ₹50,000 (500). Filed under another sector, the import leaves the purchase whole."""
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    _pipeline_world(tmp_path, monkeypatch, [], 750_000.0, [_idea("NEWX", 100.0, 0.9, "pharma")],
                    {"SUNPHARMA": 250.0, "NEWX": 100.0})
    root = str(tmp_path / "pf")
    import_csv(HEADER + f"SUNPHARMA,{typed},1000,250,2026-06-01\n", user_id="u", base_dir=root)
    assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
    assert [(t.symbol, t.qty, t.price) for t in PortfolioStore("u", root).load_transactions()
            if t.source != "manual"] == [("NEWX", shares, 100.0)]


def test_a_blank_for_a_stock_the_registry_does_not_know_is_generic_and_named(tmp_path, monkeypatch):
    """As Add holding files it; the watchdog's weekly line then asks for its key."""
    _import(tmp_path, "ZZZQ,,10,100,2026-06-01")
    assert _held(tmp_path) == {"ZZZQ": "generic"}
    monkeypatch.setattr(wd, "_active_shelf_ideas", lambda: [])
    monkeypatch.setattr(wd, "_held_positions", lambda: _store(tmp_path).load().holdings)
    assert wd.sector_keys().detail == "holding ZZZQ generic."


# ---------------------------------------------------------------------------
# A text that is no key at all: refused, as Add holding refuses it
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("typed", ["Real Estate", "Pharma!!", "../../outside", "x" * 40, "9pharma"])
def test_a_text_that_cannot_be_a_key_is_that_rows_error(tmp_path, monkeypatch, typed):
    """The row is refused before its price is asked for; the other row is imported whole:
    TCS's 10 at ₹3,000 and nothing of SUNPHARMA's in the money put in."""
    _cash(tmp_path, 100_000.0)
    asked = []
    out = _import(tmp_path, f"SUNPHARMA,{typed},10,,2026-06-01", "TCS,it_sector,10,3000,2026-06-01",
                  price_lookup=lambda sym, d: asked.append(sym) or 250.0)
    assert out["imported"] == 1 and [e["row"] for e in out["errors"]] == [2]
    assert f"'{typed}'" in out["errors"][0]["error"] and "sector" in out["errors"][0]["error"]
    assert asked == [] and _held(tmp_path) == {"TCS": "it_sector"}
    [row] = _store(tmp_path).load_transactions()
    assert row.symbol == "TCS"
    assert _store(tmp_path).load().capital_in == pytest.approx(130_000.0 + row.costs.total)


# ---------------------------------------------------------------------------
# One rule: the same row by either door is filed alike or refused by both
# ---------------------------------------------------------------------------

def _by_add(client, symbol: str, typed: str) -> str | None:
    r = client.post("/portfolio/holdings", json={"symbol": symbol, "sector": typed, "qty": 1,
                                                 "buy_date": "2026-06-01", "price": 250.0})
    if r.status_code == 422:
        return None
    assert client.delete(f"/portfolio/holdings/{symbol}").status_code == 200
    return r.json()["holding"]["sector"]


def _by_import(client, symbol: str, typed: str) -> str | None:
    r = client.post("/portfolio/import-csv",
                    content=HEADER + f"{symbol},{typed},1,250,2026-06-01\n")
    assert r.status_code == 200
    if not r.json()["imported"]:
        assert len(r.json()["errors"]) == 1
        return None
    [h] = client.get("/portfolio").json()["holdings"]
    assert client.delete(f"/portfolio/holdings/{symbol}").status_code == 200
    return h["sector"]


def test_a_sector_not_sent_at_all_is_the_registrys_by_every_door(client, tmp_path, monkeypatch):
    """Add holding and the watchlist without the field or with null; a file whose last cell, the
    sector, is missing from the row. The watchlist also lowercases and refuses as the others do."""
    monkeypatch.setattr(papi, "session_close", lambda sym, d: (_ for _ in ()).throw(RuntimeError("no price needed")))
    for n, sent in enumerate(({}, {"sector": None}, {"sector": " Pharma "})):
        r = client.post("/portfolio/holdings", json={"symbol": "CIPLA", "qty": n + 1, "price": 250.0,
                                                     "buy_date": "2026-06-01", **sent})
        assert r.status_code == 200 and r.json()["holding"]["sector"] == "pharma"
        r = client.post("/portfolio/watchlist", json={"symbol": "SUNPHARMA", **sent})
        assert r.status_code == 200 and r.json()["watchlist_item"]["sector"] == "pharma"
    assert client.post("/portfolio/watchlist", json={"symbol": "DLF", "sector": "Real Estate"}).status_code == 422
    out = client.post("/portfolio/import-csv", content="symbol,qty,avg_buy_price,buy_date,sector\r\n"
                                                       "SBIN,10,800,2026-06-01\r\n").json()
    assert out == {"imported": 1, "errors": []}
    assert {h["symbol"]: h["sector"] for h in client.get("/portfolio").json()["holdings"]} == {
        "CIPLA": "pharma", "SBIN": "banking_bfsi"}


def test_add_holding_and_the_import_agree(client, monkeypatch):
    """120 random texts (keys in any case, with spaces, blank, or broken by a character no key
    has) on stocks the registry knows and one it does not."""
    rng = random.Random(85)
    keys = ["pharma", "banking_bfsi", "it_sector", "realestate", "biotech", "generic", ""]
    monkeypatch.setattr(papi, "session_close", lambda sym, d: (_ for _ in ()).throw(
        RuntimeError("no price needed")))
    seen = {"filed": 0, "refused": 0}
    for _ in range(120):
        text = "".join(c.upper() if rng.random() < 0.4 else c for c in rng.choice(keys))
        if rng.random() < 0.3:
            text += rng.choice(["!", " x", "/..", "-", "9"])
        text = " " * rng.randint(0, 2) + text + " " * rng.randint(0, 2)
        symbol = rng.choice(["SUNPHARMA", "SBIN", "ZZZQ"])
        added, imported = _by_add(client, symbol, text), _by_import(client, symbol, text)
        assert added == imported, (symbol, text)
        seen["refused" if added is None else "filed"] += 1
        if added is not None:
            assert added and added == added.strip().lower()
    assert min(seen.values()) > 10, seen
