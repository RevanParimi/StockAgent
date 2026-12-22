"""FIX-039: the bulk and block deal cache holds the whole window, or says what
it lacks, and the screen never reads a cut answer as complete.

The fake below is NSE's deal report as measured on 3 Dec 2026, not the fetcher
turned inside out: a book of deals per kind; an answer holds the book's rows
for the asked dates, oldest first, as the CSV download writes them (a BOM,
headers ending in a space, dates like 27-NOV-2026, Indian digit grouping); and
a row limit, when set, keeps the first `cap` rows (as NSE's JSON answer does,
70) or the last. Each test judges the cache against the book itself.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pandas as pd
import pytest

import core.discovery.ipo_tracker as it
import core.discovery.screen as scr
import services.data.fetchers.bulk_block as bb

END = date(2026, 11, 28)                    # a Saturday, as the weekly run
START = END - timedelta(weeks=4)            # 31 Oct
SESSIONS = [d.date() for d in pd.bdate_range(START, END)]
HEADER = ('"Date ","Symbol ","Security Name ","Client Name ","Buy / Sell ",'
          '"Quantity Traded ","Trade Price / Wght. Avg. Price ","Remarks "')


def _indian(n: int) -> str:
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ",".join(([head] if head else []) + groups + [tail])


def _book(per_day: dict[str, int], seed: int = 7) -> dict[str, list[tuple]]:
    """Deals of each kind on each session: (date, symbol, side, qty). AAA buys
    500,000 on the window's last session and BBB 500,000 on its first, in
    bulk; the rest is filler."""
    rnd = random.Random(seed)
    book: dict[str, list[tuple]] = {}
    for kind, n in per_day.items():
        rows = []
        for day in SESSIONS:
            for i in range(n):
                rows.append((day, f"F{rnd.randrange(400):03d}",
                             rnd.choice(("BUY", "SELL")), rnd.randrange(1_000, 900_000)))
        book[kind] = rows
    book["bulk"].append((SESSIONS[-1], "AAA", "BUY", 500_000))
    book["bulk"].insert(0, (SESSIONS[0], "BBB", "BUY", 500_000))
    return book


class _Report:
    """NSE's deal report: `_req` answers the CSV download, `bulkdeals` the
    JSON route, which is cut at 70 rows."""
    base_url = "https://www.nseindia.com/api"

    def __init__(self, book, cap: int | None = None, keep: str = "oldest",
                 broken: str | None = None):
        self.book, self.cap, self.keep, self.broken = book, cap, keep, broken
        self.asked: list[tuple] = []

    def _req(self, url, params=None):
        assert url.endswith("/historicalOR/bulk-block-short-deals")
        assert params["csv"] == "true"
        kind = {"bulk_deals": "bulk", "block_deals": "block"}[params["optionType"]]
        lo = date(*map(int, reversed(params["from"].split("-"))))
        hi = date(*map(int, reversed(params["to"].split("-"))))
        self.asked.append((kind, lo, hi))
        if self.broken:
            return SimpleNamespace(content=self.broken.encode())
        rows = sorted((r for r in self.book[kind] if lo <= r[0] <= hi), key=lambda r: r[0])
        if self.cap is not None and len(rows) > self.cap:
            rows = rows[:self.cap] if self.keep == "oldest" else rows[-self.cap:]
        lines = [HEADER] + [
            f'"{d.strftime("%d-%b-%Y").upper()}","{s}","{s} LTD","A FUND","{side}",'
            f'"{_indian(q)}","123.45","-"' for d, s, side, q in rows]
        return SimpleNamespace(content=("﻿" + "\n".join(lines) + "\n").encode("utf-8"))

    def bulkdeals(self, option_type, fromdate, todate):
        """The JSON route as measured: at most 70 rows, oldest first."""
        kind = {"bulk_deals": "bulk", "block_deals": "block"}[option_type]
        lo, hi = fromdate.date(), todate.date()
        self.asked.append((kind, lo, hi))
        rows = sorted((r for r in self.book[kind] if lo <= r[0] <= hi), key=lambda r: r[0])[:70]
        if not rows:
            raise RuntimeError(f"No {option_type} data available")
        return [{"BD_DT_DATE": d.strftime("%d-%b-%Y").upper(), "BD_SYMBOL": s,
                 "BD_BUY_SELL": side, "BD_QTY_TRD": q} for d, s, side, q in rows]

    def exit(self):
        pass


class _Clock(datetime):
    """The weekly run's clock: Saturday 28 Nov 2026, 12:30."""
    @classmethod
    def now(cls, tz=None):
        return datetime(END.year, END.month, END.day, 12, 30, tzinfo=tz)


def _refresh(monkeypatch, tmp_path, report):
    monkeypatch.setattr(bb, "_make_nse_client", lambda: report)
    monkeypatch.setattr(bb, "datetime", _Clock)
    monkeypatch.setattr(bb, "_wait", lambda s: None)       # FIX-071: one more try
    return bb.refresh_bulk_block(weeks=4, cache_path=str(tmp_path / "bb.json"))


def _per_day(rows) -> Counter:
    return Counter((d if isinstance(d, str) else d.isoformat()) for d, *_ in rows)


def _held(cache, kind) -> Counter:
    return Counter(d["date"] for d in cache["deals"] if d["kind"] == kind)


def _assert_whole_or_says(cache, book):
    """The card's acceptance: every day of the window held whole, or the
    record says which days it covers, every covered day is whole and nothing
    outside them is held."""
    for kind, rows in book.items():
        rec = cache["kinds"][kind]
        truth = _per_day(r for r in rows if START <= r[0] <= END)
        held = _held(cache, kind)
        if rec["whole"]:
            assert held == truth, kind
            continue
        assert rec["why"], kind
        if rec["covered_from"] is None:
            assert held == Counter(), kind
            continue
        lo, hi = rec["covered_from"], rec["covered_to"]
        assert (lo, hi) != (START.isoformat(), END.isoformat()), kind
        assert held == Counter({d: n for d, n in truth.items() if lo <= d <= hi}), kind


# ---------------------------------------------------------------------------
# The fetch
# ---------------------------------------------------------------------------
def test_a_report_cut_at_70_rows_is_never_saved_as_whole(monkeypatch, tmp_path):
    """Production's case: about 100 bulk deals a session and 5 block deals,
    answers cut at 70 rows, oldest first."""
    book = _book({"bulk": 100, "block": 5})
    report = _Report(book, cap=70)
    cache = _refresh(monkeypatch, tmp_path, report)

    assert cache["degraded"] is True and cache["complete"] is False
    _assert_whole_or_says(cache, book)
    assert cache["kinds"]["bulk"]["covered_from"] is None       # one day of 70: unprovable
    assert cache["kinds"]["block"]["covered_from"] == START.isoformat()
    assert cache["kinds"]["block"]["covered_to"] < END.isoformat()
    assert len(report.asked) <= 6
    assert json.loads((tmp_path / "bb.json").read_text()) == cache

    usable, checks = bb.usable_bulk_block(cache, END)
    assert usable is None
    assert any(c.startswith("bulk_block: bulk deals cover no day") for c in checks)
    assert any(c.startswith("bulk_block: block deals cover 2026-10-31 to ") for c in checks)


def test_an_uncut_report_is_held_whole_in_six_asks(monkeypatch, tmp_path):
    book = _book({"bulk": 110, "block": 5})
    report = _Report(book)
    cache = _refresh(monkeypatch, tmp_path, report)

    assert cache["degraded"] is False and cache["complete"] is True
    assert cache["window"] == {"from": START.isoformat(), "to": END.isoformat()}
    _assert_whole_or_says(cache, book)
    assert all(cache["kinds"][k]["whole"] for k in ("bulk", "block"))
    assert len(report.asked) == 6
    assert bb.usable_bulk_block(cache, END) == (cache, [])
    net = bb.net_accumulation(cache)
    assert net["AAA"] >= 500_000 and net["BBB"] >= 500_000


@pytest.mark.parametrize("keep", ["oldest", "newest"])
@pytest.mark.parametrize("cap", [70, 333, 1_000, 2_150])
def test_a_cut_of_any_size_at_either_end_keeps_only_whole_days(monkeypatch, tmp_path, cap, keep):
    book = _book({"bulk": 110, "block": 5})
    cache = _refresh(monkeypatch, tmp_path, _Report(book, cap=cap, keep=keep))
    _assert_whole_or_says(cache, book)
    assert cache["kinds"]["bulk"]["whole"] is False       # 2,202 bulk rows, more than any cap here
    assert cache["degraded"] is True


def test_a_cut_on_a_day_boundary_is_still_found(monkeypatch, tmp_path):
    """The cap equals the first ten sessions' rows exactly: the answer ends on a
    whole day and looks complete; asked again from that day it is not."""
    book = _book({"bulk": 50, "block": 0})
    first_ten = sum(n for d, n in _per_day(book["bulk"]).items() if d <= SESSIONS[9].isoformat())
    cache = _refresh(monkeypatch, tmp_path, _Report(book, cap=first_ten))
    rec = cache["kinds"]["bulk"]
    assert rec["whole"] is False
    assert rec["covered_to"] < SESSIONS[10].isoformat()
    _assert_whole_or_says(cache, book)


def test_a_window_without_block_deals_is_whole_and_empty(monkeypatch, tmp_path):
    book = _book({"bulk": 20, "block": 0})
    cache = _refresh(monkeypatch, tmp_path, _Report(book))
    assert cache["kinds"]["block"]["whole"] is True and _held(cache, "block") == Counter()
    assert cache["complete"] is True


def test_enough_covered_is_read_and_named_too_little_is_dark(monkeypatch, tmp_path):
    """A cut near the window's end leaves most of it whole: the signal reads it
    and the check names what it lacks. A cut early leaves it dark."""
    book = _book({"bulk": 100, "block": 0})
    late = sum(_per_day(book["bulk"]).values()) - 150      # cut in the last two sessions
    cache = _refresh(monkeypatch, tmp_path, _Report(book, cap=late))
    rec = cache["kinds"]["bulk"]
    span = (END - START).days + 1
    covered = (date.fromisoformat(rec["covered_to"])
               - date.fromisoformat(rec["covered_from"])).days + 1
    assert covered >= bb.MIN_COVERED_SHARE * span
    usable, checks = bb.usable_bulk_block(cache, END)
    assert usable is cache
    assert [c for c in checks if c.startswith(f"bulk_block: bulk deals cover {START.isoformat()}")]

    cache = _refresh(monkeypatch, tmp_path, _Report(book, cap=800))   # 8 sessions of 20
    usable, checks = bb.usable_bulk_block(cache, END)
    assert usable is None and checks


def test_a_failed_fetch_keeps_the_last_cache_and_says_so(monkeypatch, tmp_path):
    book = _book({"bulk": 30, "block": 2})
    good = _refresh(monkeypatch, tmp_path, _Report(book))
    failed = _refresh(monkeypatch, tmp_path, _Report(book, broken="<html>Access Denied</html>"))
    assert failed["degraded"] is True and "refresh_error" in failed
    assert failed["deals"] == good["deals"] and failed["window"] == good["window"]
    usable, checks = bb.usable_bulk_block(failed, END)
    assert usable is failed
    assert any(c.startswith("bulk_block: refresh failed") for c in checks)


def test_a_cache_written_before_fix039_is_not_read(monkeypatch, tmp_path):
    """Production's cache of 28 Nov: 70 bulk rows of one day, saved whole."""
    legacy = {"fetched_at": "2026-11-28T07:00:00+00:00", "degraded": False,
              "deals": [{"symbol": f"S{i}", "side": "BUY", "qty": 1000.0, "kind": "bulk",
                         "date": "2026-11-02"} for i in range(70)]}
    usable, checks = bb.usable_bulk_block(legacy, END)
    assert usable is None
    assert checks == ["bulk_block: the deal cache does not say what it covers "
                      "(written before FIX-039)"]
    assert bb.usable_bulk_block(bb.load_bulk_block(str(tmp_path / "none.json")), END)[0] is None


# ---------------------------------------------------------------------------
# What reads it: the weekly screen and the IPO tracker
# ---------------------------------------------------------------------------
def _screen(monkeypatch, tmp_path, cache_path):
    """The real screen over four companies with equal, flat volumes and 25
    sessions: only delivery surge and bulk_block can be live."""
    days = [d.date().isoformat() for d in pd.bdate_range(end=END - timedelta(days=1), periods=25)]
    win = pd.DataFrame([{"symbol": s, "series": "EQ", "date": d, "prev_close": 100.0,
                         "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0,
                         "volume": 1_000_000.0, "traded_value_cr": 10.0,
                         "delivery_qty": 400_000.0, "delivery_pct": 40.0 + i}
                        for i, s in enumerate(("AAA", "BBB", "CCC", "DDD")) for d in days])

    class _Store:
        def load_window(self, end, sessions):
            return win

        def latest_day(self):
            return date.fromisoformat(days[-1])
    monkeypatch.setattr(scr.settings, "DISCOVERY_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(scr.settings, "DISCOVERY_SHORTLIST_SIZE", 4)
    monkeypatch.setattr(scr.settings, "DISCOVERY_MAX_CANDIDATES", 4)
    monkeypatch.setattr(scr, "EodStore", _Store)
    monkeypatch.setattr(scr, "build_universe", lambda w: ["AAA", "BBB", "CCC", "DDD"])
    monkeypatch.setattr(scr, "load_listing", lambda: None)
    monkeypatch.setattr(scr, "load_action_list", lambda: None)
    monkeypatch.setattr(scr, "usable_insider_trades", lambda on: (None, "insider_buying: none"))
    monkeypatch.setattr(scr, "apply_guards", lambda shortlist, w: (list(shortlist), {}, []))
    monkeypatch.setattr(scr, "load_bulk_block", lambda: bb.load_bulk_block(cache_path))
    return scr.run_screen(on=END)


def test_the_screen_leaves_a_cut_cache_dark_and_names_it(monkeypatch, tmp_path):
    book = _book({"bulk": 100, "block": 5})
    _refresh(monkeypatch, tmp_path, _Report(book, cap=70))
    result = _screen(monkeypatch, tmp_path, str(tmp_path / "bb.json"))
    assert "bulk_block" in result.dark_signals
    assert all("bulk_block" not in c.signal_ranks for c in result.candidates)
    assert [c for c in result.degraded_checks if c.startswith("bulk_block: bulk deals cover")]


def test_the_screen_reads_a_whole_cache_and_tells_the_buyers_apart(monkeypatch, tmp_path):
    book = _book({"bulk": 100, "block": 5})
    _refresh(monkeypatch, tmp_path, _Report(book))
    result = _screen(monkeypatch, tmp_path, str(tmp_path / "bb.json"))
    assert "bulk_block" not in result.dark_signals
    assert not [c for c in result.degraded_checks if c.startswith("bulk_block")]
    ranks = {c.symbol: c.signal_ranks["bulk_block"] for c in result.candidates}
    # AAA bought on the window's last session and BBB on its first: both are read.
    assert ranks["AAA"] > ranks["CCC"] and ranks["BBB"] > ranks["DDD"]


def test_the_screen_does_not_read_production_s_cache_of_28_nov(monkeypatch, tmp_path):
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps({"fetched_at": "2026-11-28T07:00:00+00:00", "degraded": False,
                                "deals": [{"symbol": "AAA", "side": "BUY", "qty": 5e5,
                                           "kind": "bulk", "date": "2026-11-02"}]}))
    result = _screen(monkeypatch, tmp_path, str(path))
    assert "bulk_block" in result.dark_signals
    assert ("bulk_block: the deal cache does not say what it covers (written before FIX-039)"
            in result.degraded_checks)


def _ipo_window():
    days = [d.date().isoformat() for d in pd.bdate_range(end=END, periods=10)]
    return pd.DataFrame([{"symbol": "NEWCO", "series": "EQ", "date": d, "prev_close": 110.0,
                          "open": 110.0, "high": 110.0, "low": 110.0, "close": 110.0,
                          "volume": 1_000_000, "traded_value_cr": 50.0,
                          "delivery_qty": 500_000, "delivery_pct": 50.0} for d in days])


def _ipo(monkeypatch, cache):
    monkeypatch.setattr(it, "load_bulk_block", lambda: cache)
    ipo_cache = {"fetched_at": "x", "degraded": False, "current": [], "upcoming": [],
                 "past": [{"symbol": "NEWCO", "company": "NewCo Ltd", "series": "EQ",
                           "listing_date": (END - timedelta(days=14)).isoformat(),
                           "issue_price": 100.0, "qib_x": 50.0, "retail_x": 5.0,
                           "total_x": 20.0, "status": "past"}]}
    (cand,) = it.build_ipo_candidates(END, window=_ipo_window(), cache=ipo_cache)
    return cand


def test_the_ipo_tracker_reads_bulk_accum_only_from_a_covered_cache(monkeypatch, tmp_path):
    book = _book({"bulk": 20, "block": 2})
    book["bulk"].append((SESSIONS[-2], "NEWCO", "BUY", 900_000))
    whole = _refresh(monkeypatch, tmp_path, _Report(book))
    cand = _ipo(monkeypatch, whole)
    assert cand.signal_ranks["bulk_accum"] == 1.0 and "bulk_dark" not in cand.flags

    cut = _refresh(monkeypatch, tmp_path, _Report(_book({"bulk": 100, "block": 5}), cap=70))
    cand = _ipo(monkeypatch, cut)
    assert "bulk_accum" not in cand.signal_ranks and "bulk_dark" in cand.flags
