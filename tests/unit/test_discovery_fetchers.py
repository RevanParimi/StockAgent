"""Compass Phase B — bulk/block + surveillance guard-data fetchers."""
from datetime import date, datetime
from types import SimpleNamespace

import pytest

import services.data.fetchers.bulk_block as bb
import services.data.fetchers.surveillance as surv


class _FakeNSE:
    """NSE's deal report as its CSV download (FIX-039): each deal's row for
    the asked dates, oldest first."""
    base_url = "https://www.nseindia.com/api"

    def __init__(self, bulk=None, block=None, boom=False):
        self._bulk, self._block = bulk or [], block or []
        self._boom = boom

    def _req(self, url, params=None):
        if self._boom:
            raise ConnectionError("403")
        lo, hi = (datetime.strptime(params[k], "%d-%m-%Y").date() for k in ("from", "to"))
        rows = self._bulk if params["optionType"] == "bulk_deals" else self._block
        lines = ['"Date ","Symbol ","Buy / Sell ","Quantity Traded "'] + [
            f'"{r["BD_DT_DATE"]}","{r["BD_SYMBOL"]}","{r["BD_BUY_SELL"]}","{r["BD_QTY_TRD"]}"'
            for r in rows
            if lo <= datetime.strptime(r["BD_DT_DATE"], "%d-%b-%Y").date() <= hi]
        return SimpleNamespace(content="\n".join(lines).encode())

    def exit(self):
        pass


class _July3(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 7, 3, 12, 30, tzinfo=tz)


def test_refresh_and_net_accumulation(tmp_path, monkeypatch):
    deals = [
        {"BD_SYMBOL": "AAA", "BD_BUY_SELL": "BUY",  "BD_QTY_TRD": "10000",
         "BD_DT_DATE": "01-Jul-2026"},
        {"BD_SYMBOL": "AAA", "BD_BUY_SELL": "SELL", "BD_QTY_TRD": "2000",
         "BD_DT_DATE": "02-Jul-2026"},
        {"BD_SYMBOL": "BBB", "BD_BUY_SELL": "SELL", "BD_QTY_TRD": "5000",
         "BD_DT_DATE": "02-Jul-2026"},
    ]
    monkeypatch.setattr(bb, "datetime", _July3)
    monkeypatch.setattr(bb, "_make_nse_client", lambda: _FakeNSE(bulk=deals))
    cache = bb.refresh_bulk_block(weeks=4, cache_path=str(tmp_path / "bb.json"))
    assert cache["degraded"] is False
    assert len(cache["deals"]) == 3

    net = bb.net_accumulation(cache)
    assert net["AAA"] == 8000.0
    assert net["BBB"] == 0.0            # net seller floored at 0


def test_refresh_degrades_and_keeps_stale(tmp_path, monkeypatch):
    path = str(tmp_path / "bb.json")
    monkeypatch.setattr(bb, "datetime", _July3)
    monkeypatch.setattr(bb, "_make_nse_client", lambda: _FakeNSE(
        bulk=[{"BD_SYMBOL": "AAA", "BD_BUY_SELL": "BUY", "BD_QTY_TRD": "100",
               "BD_DT_DATE": "30-Jun-2026"},
              {"BD_SYMBOL": "AAA", "BD_BUY_SELL": "BUY", "BD_QTY_TRD": "100",
               "BD_DT_DATE": "01-Jul-2026"}]))
    assert bb.refresh_bulk_block(weeks=4, cache_path=path)["complete"] is True

    monkeypatch.setattr(bb, "_wait", lambda s: None)       # FIX-071: one more try
    monkeypatch.setattr(bb, "_make_nse_client", lambda: _FakeNSE(boom=True))
    cache = bb.refresh_bulk_block(weeks=4, cache_path=path)
    assert cache["degraded"] is True
    assert len(cache["deals"]) == 2     # stale deals kept


def test_float_mcap_cr(monkeypatch):
    monkeypatch.setattr(surv, "_yf_info",
                        lambda t: {"floatShares": 100_000_000, "currentPrice": 250.0})
    assert surv.float_mcap_cr("AAA") == pytest.approx(2500.0)
    monkeypatch.setattr(surv, "_yf_info", lambda t: {})
    assert surv.float_mcap_cr("AAA") is None
