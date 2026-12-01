"""FIX-038: the price-history readers on what Yahoo really returns.

yfinance 1.3.0 names every column (field, ticker), even for one ticker, and on
pandas 3 `float()` of a one-item row raises. Each reader below caught that and
returned nothing, so in production every stop was the 12% floor, the trailing
stop could not fire and no investment case had a price level. The old tests
built frames with one level of columns, the shape no download ever had.

Every frame here is built the way yfinance 1.3.0's `download` builds it
(`yfinance/multi.py`: one frame per ticker, concatenated under the keys
(Ticker, Price), the levels swapped to (Price, Ticker) and sorted), and is
served by a stand-in for `yf.download` that keeps Yahoo's exclusive `end`.
The expected figures are worked by hand, not by the code under test.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from backend.shared.schemas.portfolio import AppliedCorpAction, Holding, Portfolio
from core.intelligence.algorithms.indicators import fetcher
from core.portfolio import advisor, cases
from core.portfolio.corp_actions import ActionRecord

ROOT = Path(__file__).resolve().parents[2]


# -- yfinance's shape -------------------------------------------------------------------------

def yahoo_frame(symbol: str, bars: list[tuple[str, float, float, float, float]]) -> pd.DataFrame:
    """`bars`: (day, high, low, close, volume). As yfinance 1.3.0 returns one ticker."""
    idx = pd.DatetimeIndex([pd.Timestamp(b[0]) for b in bars], name="Date")
    one = pd.DataFrame({"Close": [b[3] for b in bars], "High": [b[1] for b in bars],
                        "Low": [b[2] for b in bars], "Open": [b[3] for b in bars],
                        "Volume": [b[4] for b in bars]}, index=idx)
    data = pd.concat([one], axis=1, sort=True, keys=[symbol], names=["Ticker", "Price"])
    data.index = pd.to_datetime(data.index, utc=False)
    data.columns = data.columns.swaplevel(0, 1)
    return data.sort_index(level=0, axis=1)


def sessions(first: str, n: int) -> list[str]:
    return [d.date().isoformat() for d in pd.bdate_range(first, periods=n)]


@pytest.fixture
def yahoo(monkeypatch):
    """Serve `frames[symbol]` for yf.download, honouring start and the exclusive end."""
    frames: dict[str, pd.DataFrame] = {}
    asked: list[tuple[str, str, str]] = []

    def download(sym, start=None, end=None, **_kw):
        asked.append((sym, start, end))
        df = frames.get(sym)
        if df is None:
            return pd.DataFrame()
        keep = [(start is None or d.date().isoformat() >= start)
                and (end is None or d.date().isoformat() < end) for d in df.index]
        return df[keep]

    monkeypatch.setattr(fetcher.yf, "download", download)
    monkeypatch.setattr(fetcher, "_nse_ticker", lambda t: f"{t}.NS")
    return SimpleNamespace(frames=frames, asked=asked)


def flat_bars(days: list[str], close: float, range_pct: float, volume: float = 1000.0):
    """Every session closes at `close` with a high-low range of `range_pct` of it, so
    each true range, and the ATR, is exactly `range_pct` % of the close."""
    half = close * range_pct / 200.0
    return [(d, close + half, close - half, close, volume) for d in days]


# -- the fetcher returns one level ------------------------------------------------------------

def test_the_stand_in_has_yfinance_two_levels():
    df = yahoo_frame("X.NS", flat_bars(sessions("2026-06-01", 3), 100.0, 5.0))
    assert isinstance(df.columns, pd.MultiIndex)
    assert list(df.columns.names) == ["Price", "Ticker"]
    assert ("Close", "X.NS") in df.columns
    assert isinstance(df["Close"], pd.DataFrame)          # the shape that broke the readers


def test_get_price_history_returns_one_level_of_columns(yahoo):
    yahoo.frames["X.NS"] = yahoo_frame("X.NS", flat_bars(sessions("2026-06-01", 30), 100.0, 5.0))
    df = fetcher.get_price_history("X", years=1)
    assert not isinstance(df.columns, pd.MultiIndex)
    assert {"Open", "High", "Low", "Close", "Volume"} <= set(df.columns)
    assert isinstance(df["Close"], pd.Series)
    assert df.attrs["symbol"] == "X.NS"
    assert len(df) == len([d for d in sessions("2026-06-01", 30) if d < date.today().isoformat()])


def test_one_ticker_columns_keeps_only_the_named_symbol():
    a = yahoo_frame("A.NS", flat_bars(sessions("2026-06-01", 3), 100.0, 5.0))
    b = yahoo_frame("B.NS", flat_bars(sessions("2026-06-01", 3), 50.0, 5.0))
    both = pd.concat([a, b], axis=1).sort_index(level=0, axis=1)
    assert fetcher.one_ticker_columns(both, "B.NS")["Close"].tolist() == [50.0] * 3
    # another instrument's prices are never read as this one's
    assert fetcher.one_ticker_columns(both, "C.NS").empty
    flat = a.droplevel(1, axis=1)
    assert fetcher.one_ticker_columns(flat, "A.NS") is flat


def test_through_reaches_the_review_day(yahoo):
    days = sessions("2026-06-01", 30)
    yahoo.frames["X.NS"] = yahoo_frame("X.NS", flat_bars(days, 100.0, 5.0))
    df = fetcher.get_price_history("X", years=1, through=date.fromisoformat(days[-1]))
    assert df.index[-1].date().isoformat() == days[-1]
    assert yahoo.asked[-1][2] == (date.fromisoformat(days[-1]) + timedelta(days=1)).isoformat()


# -- every reader of the card's table works on a healthy download -----------------------------

def _healthy(yahoo, symbol="X", n=60, close=100.0, range_pct=5.0, first="2026-06-01"):
    days = sessions(first, n)
    yahoo.frames[f"{symbol}.NS"] = yahoo_frame(f"{symbol}.NS", flat_bars(days, close, range_pct))
    return days


def test_advisor_atr_is_the_true_range_share_of_the_close(yahoo):
    _healthy(yahoo)
    df = fetcher.get_price_history("X", years=1)
    # each true range is 5.00 on a close of 100: ATR(20) is 5.00, 5% of the close
    assert advisor.atr_pct(df, 20) == pytest.approx(5.0)


def test_atr_of_5_percent_gives_a_15_percent_stop(yahoo):
    _healthy(yahoo)
    df = fetcher.get_price_history("X", years=1)
    # 3 x 5% = 15%, inside the mid bucket's 12% to 18%; balanced keeps the bucket
    assert advisor.compute_stop_pct(advisor.atr_pct(df, 20), "mid", "balanced") == 15.0


def test_forecast_atr_reads_the_download(yahoo):
    from core.intelligence.rl.algorithms.price_interpolator import compute_atr_pct
    _healthy(yahoo, range_pct=4.0)
    assert compute_atr_pct(fetcher.get_price_history("X", years=1)) == pytest.approx(4.0)


def test_thesis_reviewer_atr_and_its_trigger(yahoo):
    from core.intelligence.rl.agents.thesis_reviewer import ThesisReviewer
    _healthy(yahoo, range_pct=4.0)
    reviewer = ThesisReviewer.__new__(ThesisReviewer)      # no model client is needed here
    assert reviewer._compute_atr_pct("X") == pytest.approx(4.0)
    # designed trigger: max(1.5%, 1.5 x 4%) = 6%. A 3% miss in the right direction is
    # not reviewed (at the 1.5% floor it was), a 6.5% one is.
    assert reviewer.should_review(3.0, True, "magnitude", ticker="X") is False
    assert reviewer.should_review(6.5, True, "magnitude", ticker="X") is True


def test_the_forecast_profile_is_told_the_real_atr(yahoo, monkeypatch):
    from core.intelligence.rl.workflows import generate_forecast as gf
    _healthy(yahoo, range_pct=4.0)
    told: list[float] = []

    def get_profile(self, *, atr_pct, verdict, **_kw):
        told.append(atr_pct)
        return self._static_fallback(verdict, atr_pct)

    monkeypatch.setattr(gf.PriceInterpolator, "get_profile", get_profile)
    from core.intelligence.regime import detector
    monkeypatch.setattr(detector.RegimeDetector, "detect",
                        lambda self, *a, **k: SimpleNamespace(regime_label="NORMAL"))
    store = SimpleNamespace(load_recent_feedback_entries=lambda **k: [])
    report = SimpleNamespace(verdict="BUY", conviction_drivers=[], final_score=0.6)
    gf._compute_forecast_profile("X", "it", report, store, as_of=date(2026, 9, 1))
    assert told and told[0] == pytest.approx(4.0)


def test_session_volume_ratio_reads_the_session_own_bar(yahoo):
    from core.intelligence.rl.workflows import daily_review as dr
    days = sessions("2026-06-01", 25)
    bars = [(d, 101.0, 99.0, 100.0, 1000.0) for d in days[:-1]]
    bars.append((days[-1], 101.0, 99.0, 100.0, 2900.0))
    yahoo.frames["X.NS"] = yahoo_frame("X.NS", bars)
    session = date.fromisoformat(days[-1])
    # 20 sessions to the review day: 19 x 1,000 + 2,900 = 21,900, mean 1,095; 2,900 / 1,095
    assert dr.session_volume_ratio(dr.session_history("X", session), session) == \
        round(2900 / 1095, 2)


def test_session_volume_ratio_is_none_without_the_session_bar(yahoo):
    from core.intelligence.rl.workflows import daily_review as dr
    days = _healthy(yahoo, n=25)
    later = date.fromisoformat(days[-1]) + timedelta(days=3)
    # an older day's volume is never read as the session's
    assert dr.session_volume_ratio(dr.session_history("X", later), later) is None


def test_seasonal_pattern_on_one_day_of_history(yahoo):
    _healthy(yahoo, n=1)
    df = fetcher.get_price_history("X", years=1)
    assert len(df) == 1
    assert fetcher.get_seasonal_pattern(df) == {}


def test_technicals_of_a_stock_listed_yesterday_say_why(yahoo, monkeypatch):
    last_session = (pd.Timestamp(date.today()) - pd.offsets.BDay(1)).date()
    _healthy(yahoo, n=1, first=last_session.isoformat())
    monkeypatch.setattr(fetcher, "get_peer_correlation",
                        lambda *a, **k: {"unavailable": "test", "sessions": 0})
    out = fetcher.get_technical_result("X", sector="it")
    assert out.status == "empty"
    assert "Insufficient price data" in out.text


# -- Yahoo's newest row comes without prices ---------------------------------------------------

def _priceless_last_row(days: list[str], close=100.0, range_pct=5.0) -> pd.DataFrame:
    """As read in production at 06:33 IST on 1 Dec for all 12 held symbols asked: the
    newest session's row has a volume and no open, high, low or close."""
    nan = float("nan")
    bars = flat_bars(days[:-1], close, range_pct) + [(days[-1], nan, nan, nan, 5000.0)]
    return yahoo_frame("X.NS", bars)


def test_a_row_without_prices_does_not_zero_the_atr(yahoo):
    from core.intelligence.rl.algorithms.price_interpolator import compute_atr_pct
    days = sessions("2026-06-01", 40)
    yahoo.frames["X.NS"] = _priceless_last_row(days)
    df = fetcher.get_price_history("X", years=1)
    assert pd.isna(df["Close"].iloc[-1])          # the fetcher passes the row on as sent
    assert advisor.atr_pct(df, 20) == pytest.approx(5.0)
    assert compute_atr_pct(df) == pytest.approx(5.0)
    assert advisor.peak_close_since(df, date(2026, 6, 1)) == 100.0


def test_a_row_without_prices_gives_no_volume_ratio(yahoo):
    from core.intelligence.rl.workflows import daily_review as dr
    days = sessions("2026-06-01", 40)
    yahoo.frames["X.NS"] = _priceless_last_row(days)
    session = date.fromisoformat(days[-1])
    assert dr.session_volume_ratio(dr.session_history("X", session), session) is None


def test_technicals_read_the_last_complete_session(yahoo):
    days = sessions("2026-06-01", 40)
    yahoo.frames["X.NS"] = _priceless_last_row(days, close=250.0)
    df = fetcher.get_price_history("X", years=1)
    tech = fetcher.compute_technicals(df)
    assert tech["current_price"] == 250.0               # not NaN
    assert fetcher._last_bar_date(df) == days[-2]       # the as-of is the last close


def test_the_daily_review_atr_is_passed_to_the_thesis_trigger(monkeypatch):
    from core.intelligence.rl.agents.thesis_reviewer import ThesisReviewer
    reviewer = ThesisReviewer.__new__(ThesisReviewer)
    monkeypatch.setattr(fetcher, "get_price_history",
                        lambda *a, **k: pytest.fail("a second download"))
    assert reviewer.should_review(5.0, True, "magnitude", ticker="X", atr_pct=4.0) is False
    assert reviewer.should_review(6.5, True, "magnitude", ticker="X", atr_pct=4.0) is True
    # an unread ATR keeps the 1.5% floor
    assert reviewer.should_review(1.6, True, "magnitude", ticker="X", atr_pct=0.0) is True


# -- the trailing stop ------------------------------------------------------------------------

class _NoStore:
    """A prediction store with nothing in it: build_signals' sub-reads fail softly."""
    def __getattr__(self, name):
        def fail(*a, **k):
            raise LookupError(name)
        return fail


def _holding(**over) -> Holding:
    d = dict(symbol="X", sector="it", qty=100.0, avg_buy_price=100.0, adj_avg_price=100.0,
             adj_qty=100.0, buy_date="2026-06-01")
    d.update(over)
    return Holding(**d)


def _signals(yahoo, holding: Holding, close: float, review: date, record=None):
    df = fetcher.get_price_history(holding.symbol, years=1)
    portfolio = Portfolio(user_id="u", holdings=[holding])
    return advisor.build_signals(holding, portfolio, review, _NoStore(), {}, close,
                                 ohlcv_df=df, corp_record=record)


def _rise_to_140(days: list[str]) -> list[tuple]:
    """Bought at 100; 140 from the 6th session on, each range 5% of 140 (7.00)."""
    out = [(d, 101.0 + 8.0 * i, 99.0 + 8.0 * i, 100.0 + 8.0 * i, 1000.0)
           for i, d in enumerate(days[:5])]
    return out + [(d, 143.5, 136.5, 140.0, 1000.0) for d in days[5:]]


def test_a_peak_of_140_fires_the_trailing_stop_at_119(yahoo):
    days = sessions("2026-06-01", 40)
    yahoo.frames["X.NS"] = yahoo_frame("X.NS", _rise_to_140(days))
    review = date.fromisoformat(days[-1]) + timedelta(days=1)
    holding = _holding()
    sig = _signals(yahoo, holding, 119.0, review)
    assert sig.atr_stop_pct == 15.0                   # ATR 7.00 on 140: 5%, 3 x 5% = 15%
    assert sig.peak_close_since_entry == 140.0
    rec = advisor.decide(sig, holding, "balanced")
    assert "trailing_stop_breach" in rec.triggers    # 140 less 15% is 119
    sig = _signals(yahoo, holding, 120.0, review)
    rec = advisor.decide(sig, holding, "balanced")   # 14.3% below the peak
    assert "trailing_stop_breach" not in rec.triggers


def _bonus_after_peak(days: list[str], restated: bool) -> list[tuple]:
    """Bought at 100, a peak of 140, a 1:1 bonus ex days[30]. Unrestated, the closes
    before the ex-date stay in the old rupees, as Yahoo shows them for some days."""
    out = []
    for i, (d, h, lo, c, v) in enumerate(_rise_to_140(days)):
        if i >= 30:
            out.append((d, 71.75, 68.25, 70.0, v * 2))
        elif restated:
            out.append((d, h / 2, lo / 2, c / 2, v * 2))
        else:
            out.append((d, h, lo, c, v))
    return out


@pytest.mark.parametrize("restated", [False, True])
def test_a_bonus_inside_the_holding_window_does_not_fire_the_trailing_stop(yahoo, restated):
    days = sessions("2026-06-01", 40)
    yahoo.frames["X.NS"] = yahoo_frame("X.NS", _bonus_after_peak(days, restated))
    bonus = AppliedCorpAction(key=f"X|{days[30]}|Bonus 1:1", ex_date=days[30], kind="bonus",
                              desc="Bonus 1:1", ratio=2.0, applied_on=days[30])
    # the sync has applied it: the cost reads 50 in the new rupees
    holding = _holding(adj_avg_price=50.0, adj_qty=200.0, applied_actions=[bonus])
    review = date.fromisoformat(days[-1]) + timedelta(days=1)
    sig = _signals(yahoo, holding, 68.0, review)
    # read from the ex-date: the peak is a new-rupee close, 68 is 2.9% under it
    assert sig.peak_close_since_entry == 70.0
    rec = advisor.decide(sig, holding, "balanced")
    assert "trailing_stop_breach" not in rec.triggers
    assert rec.verdict != "EXIT"


def test_the_window_restarts_at_a_change_only_nse_lists(yahoo):
    days = sessions("2026-06-01", 40)
    holding = _holding()
    record = ActionRecord(basis_changes=((days[20], "demerger"),), covers_from="2026-01-01",
                          rows=1)
    review = date.fromisoformat(days[-1])
    assert advisor.trail_window_start(holding, record, review) == date.fromisoformat(days[20])
    later = ActionRecord(unparsed=(days[25],), covers_from="2026-01-01", rows=1)
    assert advisor.trail_window_start(holding, later, review) == date.fromisoformat(days[25])
    # before the buy, or after the review day: the buy day
    old = ActionRecord(basis_changes=(("2026-05-01", "demerger"), ("2027-01-04", "demerger")),
                       covers_from="2026-01-01", rows=2)
    assert advisor.trail_window_start(holding, old, review) == date(2026, 6, 1)
    assert advisor.trail_window_start(holding, None, review) == date(2026, 6, 1)


# -- the investment case gets its prices -------------------------------------------------------

def test_a_buy_gets_a_stop_price_and_an_invalidation_price(yahoo):
    days = _healthy(yahoo, n=40)
    buy_day = date.fromisoformat(days[30])
    atr, stop = cases.purchase_stop("X", buy_day, "balanced")
    assert (atr, stop) == (pytest.approx(5.0), 15.0)
    record = ActionRecord(covers_from="2026-01-01", rows=1)
    # entry 100: stop price 85.00 (15%), noise line 92.50 (1.5 x ATR 5%); a level of 90
    # set at a dive on the buy day lies inside the window
    inv = cases.invalidation_from("X", 90.0, buy_day, buy_day, 100.0, record, atr, stop)
    assert (inv.stop_price, inv.noise_line) == (85.0, 92.5)
    assert inv.price == 90.0 and not inv.gap


def test_purchase_stop_reads_only_to_the_buy_day(yahoo):
    days = sessions("2026-06-01", 60)
    bars = flat_bars(days[:40], 100.0, 5.0) + flat_bars(days[40:], 100.0, 10.0)
    yahoo.frames["X.NS"] = yahoo_frame("X.NS", bars)
    assert cases.purchase_stop("X", date.fromisoformat(days[39]), "balanced")[0] == \
        pytest.approx(5.0)


# -- it cannot hide again ---------------------------------------------------------------------

def test_the_installed_pandas_is_the_pinned_one():
    """The suite runs on the pandas production installs (FIX-038: production 3.1.1
    raised where the build box's 3.0.6 tests passed on frames of another shape)."""
    text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    pin = re.search(r"^pandas==([0-9.]+)", text, re.M)
    assert pin, "requirements.txt pins pandas to one version"
    assert pd.__version__ == pin.group(1), (
        f"pandas {pd.__version__} is installed, requirements.txt pins {pin.group(1)}: "
        "run bash scripts/setup_dev.sh")


@pytest.mark.parametrize("reader", ["atr", "peak", "forecast_atr"])
def test_a_reader_that_cannot_compute_says_so_at_warning(reader, caplog):
    from core.intelligence.rl.algorithms.price_interpolator import compute_atr_pct
    broken = yahoo_frame("X.NS", flat_bars(sessions("2026-06-01", 40), 100.0, 5.0))
    with caplog.at_level("WARNING"):
        if reader == "atr":
            assert advisor.atr_pct(broken, 20) == 0.0
        elif reader == "peak":
            assert advisor.peak_close_since(broken, date(2026, 6, 1)) is None
        else:
            assert compute_atr_pct(broken) == 0.0
    assert any(r.levelname == "WARNING" for r in caplog.records)
