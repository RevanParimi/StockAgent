"""FIX-064 — a dead NSE feed must not look fresh, and a closed IPO must show
its final book.

B-167 (a): `refresh_ipo_cache` stamped `fetched_at` with "now" even when NSE
could not be read and the old lists were kept, so the watchdog's
`ipo_cache_fresh` stayed satisfied on a list of any age.

B-259 (b): when the close day's refresh failed, the morning brief printed
"bidding closed" beside the book of an earlier day for as long as the issue
stayed on NSE's list. The final book FIX-063 reads again goes to the capture
ledger, not to the cache row the brief read.
"""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

import core.delivery.brief as br
import services.data.fetchers.ipo as ipo_mod
from core.ipo.signals import IpoSignalSnapshot, IpoSignalStore
from core.ops.watchdog import checks as C
from services.data.fetchers.ipo import refresh_ipo_cache


class _DeadNSE:
    def listPastIPO(self, *_):
        raise ConnectionError("NSE unreachable")

    def exit(self):
        pass


class _QuietNSE:
    """Answers, with nothing listed."""

    def listPastIPO(self, *_):
        return []

    def listCurrentIPO(self):
        return []

    def listUpcomingIPO(self):
        return []

    def exit(self):
        pass


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    store = IpoSignalStore(base_dir=str(tmp_path / "ipo"))
    monkeypatch.setattr(br, "_ipo_signal_store", lambda: store)
    return store


def _cache_file(tmp_path, monkeypatch, hours_old=None):
    """The cache where the watchdog reads it; `hours_old` writes a good read
    of that age, None leaves no file."""
    monkeypatch.setattr(C, "_DATA_DIR", tmp_path)
    path = tmp_path / "market_cache" / "ipo.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = None
    if hours_old is not None:
        stamp = (datetime.now(timezone.utc) - timedelta(hours=hours_old)).isoformat()
        path.write_text(json.dumps({"fetched_at": stamp, "degraded": False,
                                    "current": [], "upcoming": [], "past": []}),
                        encoding="utf-8")
    return path, stamp


def _refresh(path, tmp_path, monkeypatch, nse):
    monkeypatch.setattr(ipo_mod, "_make_nse_client", lambda: nse)
    return refresh_ipo_cache(cache_path=str(path), signals_dir=str(tmp_path / "ipo"))


# ── B-167 (a) ───────────────────────────────────────────────────────────────

def test_a_failed_read_keeps_the_time_of_the_last_good_one(tmp_path, monkeypatch):
    path, last_good = _cache_file(tmp_path, monkeypatch, hours_old=72)
    result = _refresh(path, tmp_path, monkeypatch, _DeadNSE())
    assert result["degraded"] is True
    assert result["fetched_at"] == last_good
    assert json.loads(path.read_text(encoding="utf-8"))["fetched_at"] == last_good


def test_a_good_read_stamps_the_cache_again(tmp_path, monkeypatch):
    path, last_good = _cache_file(tmp_path, monkeypatch, hours_old=72)
    result = _refresh(path, tmp_path, monkeypatch, _QuietNSE())
    assert result["degraded"] is False
    assert result["fetched_at"] > last_good
    assert C.run_check("ipo_cache_fresh").state == "satisfied"


def test_the_watchdog_sees_a_feed_that_has_failed_for_three_days(tmp_path, monkeypatch):
    """The path the fault took: the refresh job runs, fails to read NSE, and
    the 06:30 watchdog reads the file it left."""
    path, _ = _cache_file(tmp_path, monkeypatch, hours_old=72)
    _refresh(path, tmp_path, monkeypatch, _DeadNSE())
    result = C.run_check("ipo_cache_fresh")
    assert result.state == "pending"
    assert "NSE's IPO lists were last read" in result.detail


def test_one_failed_read_inside_the_limit_does_not_alarm(tmp_path, monkeypatch):
    path, _ = _cache_file(tmp_path, monkeypatch, hours_old=10)
    _refresh(path, tmp_path, monkeypatch, _DeadNSE())
    assert C.run_check("ipo_cache_fresh").state == "satisfied"


def test_a_cache_that_never_had_a_good_read_says_so(tmp_path, monkeypatch):
    path, _ = _cache_file(tmp_path, monkeypatch)
    result = _refresh(path, tmp_path, monkeypatch, _DeadNSE())
    assert result["fetched_at"] == ""
    check = C.run_check("ipo_cache_fresh")
    assert check.state == "pending"
    assert "never been read" in check.detail


# ── B-259 (b) ───────────────────────────────────────────────────────────────

_EARLY = {"qib": 0.4, "retail": 3.1, "total": 2.2, "fii": 0.1, "dom_fi": 0.2,
          "mutual_fund": 0.3}
_FINAL = {"qib": 41.0, "retail": 12.5, "total": 28.7, "fii": 11.0, "dom_fi": 9.0,
          "mutual_fund": 7.0}


def _cache_row(monkeypatch, **extra):
    """A cache row still carrying the early ladder, as the refresh leaves it."""
    row = {"symbol": "LATECO", "company": "Late Co", "status": "current",
           "issue_start": "2026-12-01", "issue_end": "2026-12-03",
           "qib_x": _EARLY["qib"], "retail_x": _EARLY["retail"],
           "total_x": _EARLY["total"], "total_x_nse_only": False,
           "cutoff_share": 0.31, "issue_price": 100.0, "issue_size_cr": 500.0,
           "bid_ladder": {"combined": _EARLY}, **extra}
    monkeypatch.setattr(br, "load_ipo_cache",
                        lambda: {"current": [row], "upcoming": []})


def _reading(ledger, captured_at, combined, cutoff):
    assert ledger.append(IpoSignalSnapshot(
        symbol="LATECO", captured_at=captured_at, issue_end="2026-12-03",
        combined=combined, cutoff_share=cutoff))


def _figures(row):
    return (row["qib_x"], row["retail_x"], row["total_x"], row["cutoff_share"],
            row["fii_x"], row["dom_fi_x"], row["mutual_fund_x"])


_EARLY_FIGURES = (0.4, 3.1, 2.2, 0.31, 0.1, 0.2, 0.3)
_FINAL_FIGURES = (41.0, 12.5, 28.7, 0.82, 11.0, 9.0, 7.0)


def test_a_closed_issue_shows_the_final_book_from_the_ledger(ledger, monkeypatch):
    _cache_row(monkeypatch)
    _reading(ledger, "2026-12-02T12:15:00+00:00", _EARLY, 0.31)
    _reading(ledger, "2026-12-04T13:31:00+00:00", _FINAL, 0.82)    # read again by the sweep
    row = br._ipo_watch(on=date(2026, 12, 5))[0]
    assert row["state"] == "closed"
    assert _figures(row) == _FINAL_FIGURES
    assert "28.7× overall" in br._ipo_demand(row)


def test_the_final_books_figures_come_from_one_reading(ledger, monkeypatch):
    """A figure the final reading does not have stays empty: filling it from
    the early row would join two moments into a book that never existed."""
    _cache_row(monkeypatch)
    _reading(ledger, "2026-12-03T12:15:00+00:00", {"total": 28.7}, None)
    row = br._ipo_watch(on=date(2026, 12, 5))[0]
    assert _figures(row) == (None, None, 28.7, None, None, None, None)


def test_an_nse_only_total_is_replaced_and_no_longer_marked(ledger, monkeypatch):
    _cache_row(monkeypatch, total_x=1.9, total_x_nse_only=True)
    _reading(ledger, "2026-12-03T12:15:00+00:00", _FINAL, 0.82)
    row = br._ipo_watch(on=date(2026, 12, 5))[0]
    assert row["total_x"] == 28.7 and row["total_x_nse_only"] is False


def test_a_ledger_reading_from_before_the_close_replaces_nothing(ledger, monkeypatch):
    """16:59 IST on the close day: bids were still coming in."""
    _cache_row(monkeypatch)
    _reading(ledger, "2026-12-03T11:29:00+00:00", _FINAL, 0.82)
    assert _figures(br._ipo_watch(on=date(2026, 12, 5))[0]) == _EARLY_FIGURES


def test_an_open_issue_keeps_the_figures_of_the_list(ledger, monkeypatch):
    _cache_row(monkeypatch)
    _reading(ledger, "2026-12-03T12:15:00+00:00", _FINAL, 0.82)
    row = br._ipo_watch(on=date(2026, 12, 2))[0]
    assert row["state"] == "open"
    assert _figures(row) == _EARLY_FIGURES


def test_a_closed_issue_with_no_reading_keeps_the_figures_of_the_list(ledger, monkeypatch):
    _cache_row(monkeypatch)
    assert _figures(br._ipo_watch(on=date(2026, 12, 5))[0]) == _EARLY_FIGURES
