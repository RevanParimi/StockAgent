"""FIX-065 — the Saturday paper review grades on the session's own close.

Sat 12 Dec 2026, 13:00 IST: the paper review of Fri 11 Dec reviewed 14 of the
44 active shelf ideas. Yahoo's last bar was Thu 10 Dec. For 13 ideas NSE's
answer could not be read; for 11, NSE answered with Friday's close, inside
the 1 % tolerance of Yahoo's Thursday close, so the cross-check kept Yahoo's
figure as "agree" and dated it Thursday. The data gate stopped all 24, and
rightly: no close of the session was in hand. Yet Friday's official
bhavcopy, written Fri 19:00 IST, held every one of them.

The hand-worked figures used throughout:

  Thursday's close (Yahoo's last bar)     1,000.00
  Friday's close (NSE's row, bhavcopy)    1,004.00   0.4 % above Thursday's,
                                                     inside the 1 % tolerance
  before FIX-065  NSE unreadable  -> 1,000.00 dated Thu, "yfinance": gated
                  NSE answered    -> 1,000.00 dated Thu, "agree":    gated
  after           either          -> 1,004.00 dated Fri, "nse":      reviewed

A session with no close anywhere (no file, a suspended stock, a row with no
trade) stays gated: never another day's close. The job's row counts the
reviews against the ideas due, and a large shortfall alerts the owner: on
12 Dec, 14 of 42 due (2 of the 44 were added that day and not due).
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

import backend.shared.data.fetchers.symbol_resolver as sr
import core.intelligence.rl.workflows.daily_review as dr
from backend.shared.schemas.discovery import Shelf, ShelfIdea
from core.config import settings
from core.intelligence.rl.nse_calendar import IST
from core.intelligence.rl.stores.prediction_store import PredictionStore
from core.schemas.feedback import DailyForecast, PredictionEnvelope
from services.data.fetchers import close_verifier
from services.data.stores.eod_store import COLUMNS, EodStore

REPO = Path(__file__).resolve().parents[2]
THU, FRI, MON = date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 14)
SAT_1300 = datetime(2026, 12, 12, 13, 0, tzinfo=IST)     # the weekly job's paper stage
TICKER = "ACMEIND"                                        # not in the instrument registry
THURSDAY, FRIDAY = 1_000.00, 1_004.00


class NseUnreadable(ValueError):
    """What NSE's history ask raised on 12 Dec: its answer was not JSON."""


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    close_verifier._NSE_CLOSE_CACHE.clear()
    monkeypatch.setattr(settings, "CLOSE_VERIFY_ENABLED", True, raising=False)
    monkeypatch.setattr(settings, "CLOSE_VERIFY_TOLERANCE_PCT", 1.0, raising=False)
    monkeypatch.setattr(settings, "DISCOVERY_BHAVCOPY_DIR", str(tmp_path / "bhavcopy"))
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(REPO / "config" / "instruments.yaml"))
    monkeypatch.setattr(sr, "_CACHE_FILE", tmp_path / "yf_symbol_cache.json")
    monkeypatch.setattr(sr, "_cache", None)
    yield
    close_verifier._NSE_CLOSE_CACHE.clear()


def _yahoo(symbol: str, bars: dict) -> pd.DataFrame:
    """yf.download's shape: one row per session, columns (Price, Ticker)."""
    cols = pd.MultiIndex.from_tuples([("Close", symbol), ("Open", symbol)],
                                     names=["Price", "Ticker"])
    days = sorted(bars)
    return pd.DataFrame([[bars[d], bars[d]] for d in days],
                        index=pd.DatetimeIndex([pd.Timestamp(d) for d in days]), columns=cols)


def _nse_module(w):
    """The `nse` package, faked: `w.nse` is an exception NSE raises, or its
    answer {session: close}, one history row per session."""
    class NSE:
        def __init__(self, download_folder=None):
            self.dir = None

        def fetch_equity_historical_data(self, symbol, from_date=None, to_date=None):
            w.asked.append((symbol, to_date))
            if isinstance(w.nse, Exception):
                raise w.nse
            return [{"mtimestamp": d.strftime("%d-%b-%Y"), "chClosingPrice": c}
                    for d, c in sorted(w.nse.items())]

        def exit(self):
            pass
    return SimpleNamespace(NSE=NSE)


@pytest.fixture
def world(monkeypatch):
    """Saturday 13:00: Yahoo's last bar is Thursday's; NSE's answer cannot be
    read. Each test changes what it needs."""
    w = SimpleNamespace(yahoo={THU: THURSDAY}, nse=NseUnreadable("Expecting value: line 1"),
                        asked=[], yahoo_asked=[])

    def download(symbol, *a, **k):
        w.yahoo_asked.append(symbol)
        return _yahoo(symbol, w.yahoo)
    monkeypatch.setattr("yfinance.download", download)
    monkeypatch.setattr(dr, "get_price_history", lambda *a, **k: pd.DataFrame())
    monkeypatch.setitem(sys.modules, "nse", _nse_module(w))
    return w


def _bhavcopy(day: date, rows: list[tuple]) -> None:
    """`day`'s file as the 19:00 sync writes it. A row is (symbol, series,
    close, volume) or, with a fifth item, the date the row carries."""
    records = []
    for row in rows:
        symbol, series, close, volume = row[:4]
        records.append({
            "symbol": symbol, "series": series,
            "date": row[4] if len(row) > 4 else day.isoformat(),
            "prev_close": THURSDAY, "open": close, "high": close, "low": close,
            "close": close, "volume": volume, "traded_value_cr": 1.0,
            "delivery_qty": volume, "delivery_pct": 50.0})
    EodStore(settings.DISCOVERY_BHAVCOPY_DIR).save_day(day, pd.DataFrame(records, columns=COLUMNS))


# ---------------------------------------------------------------------------
# 1 and 2: the two causes of 12 Dec, each now dated the session
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("series", ["EQ", "BE", "SM"])
def test_nse_unreadable_and_yahoo_a_day_behind_take_fridays_bhavcopy(world, series):
    _bhavcopy(FRI, [("OTHERCO", "EQ", 55.0, 900), (TICKER, series, FRIDAY, 52_000)])

    got = dr._fetch_session_close(TICKER, FRI)

    assert got == dr.SessionClose(FRIDAY, FRI, "nse")
    assert got.fresh_for(FRI)
    assert world.asked == [(TICKER, FRI)]                 # NSE asked once, as before


def test_nse_answered_friday_inside_the_tolerance_takes_nses_row(world):
    world.nse = {THU: THURSDAY, FRI: FRIDAY}               # 0.4 % from Yahoo's Thursday

    got = dr._fetch_session_close(TICKER, FRI)

    assert got == dr.SessionClose(FRIDAY, FRI, "nse")
    assert got.fresh_for(FRI)
    assert world.asked == [(TICKER, FRI)]                 # NSE's cached row: no second ask
    assert not Path(settings.DISCOVERY_BHAVCOPY_DIR).exists()


# ---------------------------------------------------------------------------
# 3 and 4: no close of the session anywhere stays gated
# ---------------------------------------------------------------------------

def test_no_file_for_the_session_keeps_thursdays_close_unfresh(world):
    _bhavcopy(THU, [(TICKER, "EQ", THURSDAY, 48_000)])     # Friday's sync has not run

    got = dr._fetch_session_close(TICKER, FRI)

    assert got == dr.SessionClose(THURSDAY, THU, "yfinance")
    assert not got.fresh_for(FRI)


def test_nse_without_fridays_row_and_no_folder_stays_unfresh_and_makes_no_folder(world):
    world.nse = {THU: THURSDAY}                            # NSE has no Friday row either

    got = dr._fetch_session_close(TICKER, FRI)

    assert got == dr.SessionClose(THURSDAY, THU, "agree")
    assert not got.fresh_for(FRI)
    assert not Path(settings.DISCOVERY_BHAVCOPY_DIR).exists()


@pytest.mark.parametrize("rows", [
    [("OTHERCO", "EQ", 55.0, 900)],                        # suspended: not in the file
    [(TICKER, "EQ", FRIDAY, 0)],                           # in the file, no trade
    [(TICKER, "N1", FRIDAY, 300)],                         # only its bonds traded
    [(TICKER, "EQ", FRIDAY, 500, THU.isoformat())],        # a row dated another day
    [(TICKER, "EQ", float("nan"), 500)],                   # no valid price
    [(TICKER, "EQ", 0.0, 500)],
], ids=["absent", "no-trade", "debt-only", "other-date", "nan", "zero"])
def test_a_session_with_no_tradeable_close_stays_gated(world, rows):
    _bhavcopy(FRI, rows)

    got = dr._fetch_session_close(TICKER, FRI)

    assert got == dr.SessionClose(THURSDAY, THU, "yfinance")
    assert not got.fresh_for(FRI)


# ---------------------------------------------------------------------------
# 5: SA-008, the listed code's row and never another instrument's
# ---------------------------------------------------------------------------

def test_an_alias_takes_its_listed_codes_row(world):
    assert sr.nse_symbol("TVSMOTORS", FRI) == "TVSMOTOR"   # the shipped registry holds it
    _bhavcopy(FRI, [("TVSMOTORS", "EQ", 999.0, 700), ("TVSMOTOR", "EQ", FRIDAY, 52_000)])

    assert dr._fetch_session_close("TVSMOTORS", FRI) == dr.SessionClose(FRIDAY, FRI, "nse")
    assert world.yahoo_asked[0] == "TVSMOTOR.NS"


def test_an_alias_never_takes_a_row_under_its_own_name(world):
    _bhavcopy(FRI, [("TVSMOTORS", "EQ", 999.0, 700)])

    got = dr._fetch_session_close("TVSMOTORS", FRI)

    assert got == dr.SessionClose(THURSDAY, THU, "yfinance")


# ---------------------------------------------------------------------------
# 6: a fresh close needs no file
# ---------------------------------------------------------------------------

def test_a_fresh_close_that_agrees_is_nses_and_reads_no_file(world, monkeypatch):
    world.yahoo = {THU: THURSDAY, FRI: 1_004.50}
    world.nse = {THU: THURSDAY, FRI: FRIDAY}
    _bhavcopy(FRI, [(TICKER, "EQ", FRIDAY, 52_000)])
    reads, real = [], pd.read_parquet
    monkeypatch.setattr(pd, "read_parquet", lambda *a, **k: reads.append(a) or real(*a, **k))

    # NSE's 1,004.00, not Yahoo's 1,004.50, since FIX-080.
    assert dr._fetch_session_close(TICKER, FRI) == dr.SessionClose(FRIDAY, FRI, "agree")
    assert reads == []


# ---------------------------------------------------------------------------
# 7: end to end, the Saturday paper stage with the data gate enforcing
# ---------------------------------------------------------------------------

def _envelope(symbol: str, first: date) -> PredictionEnvelope:
    rows = [DailyForecast(day=i + 1, date=(first + timedelta(days=i)).isoformat(),
                          predicted_close=1_002.0, predicted_verdict="BUY",
                          predicted_agent_scores={"risk": 0.5, "fundamentals": 0.5},
                          confidence=0.5, data_gate="actionable")
            for i in range(3)]
    return PredictionEnvelope(ticker=symbol, sector="pharma", cycle_id=f"{symbol}_2026-12",
                              generated_at="2026-12-01T00:00:00", base_close=THURSDAY,
                              daily_forecasts=rows)


@pytest.fixture
def shelf(world, tmp_path, monkeypatch):
    """Two active ideas: ACMEIND, due for Friday; NEWCO, added Saturday, whose
    envelope starts Monday, so Friday is not due for it."""
    from tests.unit.intelligence.rl.test_paper_lane_isolation import _patch_common
    import core.discovery.paper_lane as pl

    real_close = dr._fetch_session_close
    _patch_common(dr, monkeypatch)
    monkeypatch.setattr(dr, "_fetch_session_close", real_close)   # the close under test
    monkeypatch.setattr(dr, "get_price_history", lambda *a, **k: None)
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "enforce")
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path / "real"))
    monkeypatch.setattr(settings, "PAPER_PREDICTION_DATA_DIR", str(tmp_path / "paper"))
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path / "discovery"))
    for symbol, first in ((TICKER, FRI), ("NEWCO", MON)):
        PredictionStore(symbol, sector="pharma", base_dir=str(tmp_path / "paper")) \
            .save_envelope(_envelope(symbol, first))
    monkeypatch.setattr(pl, "ensure_paper_envelope", lambda idea: f"{idea.symbol}_2026-12")
    pl.ShelfStore().save(Shelf(ideas=[
        ShelfIdea(symbol=TICKER, sector="pharma", added="2026-11-28", conviction=0.7),
        ShelfIdea(symbol="NEWCO", sector="pharma", added="2026-12-12", conviction=0.7),
    ]))
    return pl


def _last_reviews(pl) -> dict:
    return {i.symbol: i.last_paper_review for i in pl.ShelfStore().load().ideas}


def test_the_saturday_review_grades_friday_on_its_bhavcopy(shelf):
    _bhavcopy(FRI, [(TICKER, "EQ", FRIDAY, 52_000)])

    result = shelf.run_paper_reviews(FRI + timedelta(days=1), now=SAT_1300)

    assert (result["review_date"], result["reviewed"], result["failed"],
            result["not_due"], result["active"]) == ("2026-12-11", [TICKER], [], ["NEWCO"], 2)
    assert _last_reviews(shelf) == {TICKER: "2026-12-11", "NEWCO": ""}


def test_without_fridays_file_the_idea_is_gated_and_counted_missed(shelf):
    result = shelf.run_paper_reviews(FRI + timedelta(days=1), now=SAT_1300)

    assert (result["reviewed"], result["failed"], result["not_due"], result["active"]) == (
        [], [TICKER], ["NEWCO"], 2)
    assert _last_reviews(shelf) == {TICKER: "", "NEWCO": ""}


# ---------------------------------------------------------------------------
# 8: the job's row says reviewed out of due, and a large shortfall alerts
# ---------------------------------------------------------------------------

def _paper(reviewed: int, failed: int, not_due: int = 0, skipped: int = 0) -> dict:
    def names(prefix, n):
        return [f"{prefix}{i}" for i in range(n)]
    return {"reviewed": names("R", reviewed), "failed": names("F", failed),
            "skipped": names("S", skipped), "not_due": names("N", not_due),
            "active": reviewed + failed + not_due + skipped, "review_date": "2026-12-11"}


@pytest.mark.parametrize("paper, status, due, note, alert", [
    # 12 Dec as it ran: 14 of the 44, 2 of them added that day.
    (_paper(14, 28, not_due=2), "partial", 42,
     "paper review 2026-12-11: 14 of 42 due reviewed (44 active, 2 not due)",
     ("partial", 14, 42)),
    (_paper(42, 0, not_due=2), "ok", 42, None, None),
    (_paper(0, 42), "partial", 42,
     "paper review 2026-12-11: 0 of 42 due reviewed (42 active, 0 not due)", ("zero", 0, 42)),
    # Over a tenth of those due and at least 3: 5 of 42 is; 4 of 42 and 2 of 4 are not.
    (_paper(37, 5, not_due=2), "partial", 42,
     "paper review 2026-12-11: 37 of 42 due reviewed (44 active, 2 not due)",
     ("partial", 37, 42)),
    (_paper(38, 4, not_due=2), "ok", 42,
     "paper review 2026-12-11: 38 of 42 due reviewed (44 active, 2 not due)", None),
    (_paper(2, 2), "ok", 4, "paper review 2026-12-11: 2 of 4 due reviewed (4 active, 0 not due)",
     None),
    # The recovery run of 12 Dec evening: 14 already reviewed, 24 now, 6 not due.
    (_paper(24, 0, not_due=6, skipped=14), "ok", 24, None, None),
], ids=["12-dec", "all", "none", "5-of-42", "4-of-42", "2-of-4", "rerun"])
def test_the_job_row_counts_reviews_against_ideas_due(monkeypatch, paper, status, due, note,
                                                      alert):
    import core.delivery.ops_alerts as oa
    import core.discovery as disc
    from tests.unit.test_job_runs_sa036 import _run

    alerts = []
    monkeypatch.setattr(oa, "alert_job_zero_output",
                        lambda job, produced, expected, detail="":
                        alerts.append(("zero", job, produced, expected)))
    monkeypatch.setattr(oa, "alert_job_partial_output",
                        lambda job, produced, expected, detail="":
                        alerts.append(("partial", job, produced, expected)))
    monkeypatch.setattr(disc, "run_discovery_cycle", lambda: {
        "candidates": 12, "deep_dives": 12, "errors": [], "universe_size": 900,
        "shelf": {"added": [], "displaced": [], "skipped": []}, "paper": paper})

    entry = _run("discovery_weekly", "_discovery_weekly_job")

    assert (entry["status"], entry["note"]) == (status, note)
    assert entry["expected"] == {"paper_reviewed": due}
    assert entry["produced"]["paper_reviewed"] == len(paper["reviewed"])
    paper_alerts = [(kind, p, e) for kind, job, p, e in alerts if job == "discovery_paper_reviews"]
    assert paper_alerts == ([alert] if alert else [])
    json.dumps(entry)                                      # the view stays plain JSON
