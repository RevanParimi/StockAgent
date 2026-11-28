"""FIX-034: one read view of the price store, each share's own price history.

The card's invariants, each built from numbers worked out here, not from the
view's code: a 5-for-1 split with the same value traded reads as no split; a
debt, partly paid or same-day-settlement row changes nothing; a bonus of
preference shares changes no price; an ex-date after the read's last session
changes nothing; a demerger inside a window is named and its fall never read;
a missing or old corporate-action list is named; the stored files are never
changed. Plus the watchlist's band (no look-ahead), the bulk deals' shares, the
moves with nothing on NSE's list, and the list's fetch and cache.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import date, datetime
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import core.discovery.guards as guards
import core.discovery.screen as scr
from backend.shared.schemas.portfolio import WatchlistItem
from core.config import settings
from core.discovery import candidates as cands_mod
from core.discovery.deep_dive import _atr_pct, entry_levels
from core.discovery.price_view import one_row_a_day, read_view
from core.discovery.signals import (
    sig_delivery_surge, sig_high_52wk_rs, sig_momentum, sig_volume_breakout)
from services.data.fetchers import corporate_action_list as cal
from services.data.fetchers.corporate_action_list import ActionList
from services.data.stores.eod_store import COLUMNS, EodStore

N = 300                                   # sessions: more than the 252 momentum reads
DAYS = [d.date().isoformat() for d in pd.bdate_range(end="2026-11-27", periods=N)]
LAST = DAYS[-1]
SPLIT_AT = 200                            # inside both momentum lookbacks (126 and 252)
SPLIT = "Face Value Split (Sub-Division) - From Rs 5/- Per Share To Re 1/- Per Share"


def _nse_day(iso: str) -> str:
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%d-%b-%Y")


def _list(*rows, fetched_on=LAST, covers_from=DAYS[0]) -> ActionList:
    return ActionList(rows=tuple({"symbol": s, "series": "EQ", "subject": subj,
                                  "exDate": _nse_day(ex)} for s, subj, ex in rows),
                      covers_from=covers_from, covers_to=fetched_on, fetched_on=fetched_on)


def _path(seed: int) -> np.ndarray:
    """A close path in one basis: a drift and a wobble, never flat."""
    t = np.arange(N)
    return 100.0 * (1.0 + 0.0015 * seed) ** t * (1.0 + 0.03 * np.sin(t / (3.0 + seed)))


def _rows(symbol: str, closes, *, volume=None, prev=None, series="EQ") -> list[dict]:
    """One store row a session, as NSE's file gives it: the previous close is
    the stored close before, unless `prev` says otherwise."""
    closes = list(closes)
    volume = list(volume) if volume is not None else [2_000_000.0 + 50_000.0 * (i % 9)
                                                      for i in range(len(closes))]
    out = []
    for i, c in enumerate(closes):
        p = (prev or {}).get(i, closes[i - 1] if i else c)
        out.append({"symbol": symbol, "series": series, "date": DAYS[i], "prev_close": p,
                    "open": c * 0.995, "high": c * 1.02, "low": c * 0.98, "close": c,
                    "volume": volume[i], "traded_value_cr": c * volume[i] / 1e7,
                    "delivery_qty": volume[i] * 0.45, "delivery_pct": 45.0})
    return out


def _frame(*groups) -> pd.DataFrame:
    return pd.DataFrame([r for g in groups for r in g], columns=COLUMNS)


def _filler() -> list[dict]:
    return _rows("BBB", _path(2)) + _rows("CCC", _path(3)[::-1].copy())


def _split_pair():
    """(the store's rows with A's 5-for-1 split ex SPLIT_AT, as NSE's file
    gives them; the same history had A always traded in Re 1 shares)."""
    after = _path(1)
    vol_after = np.array([2_000_000.0 + 50_000.0 * (i % 9) for i in range(N)])
    raw = after.copy()
    raw[:SPLIT_AT] *= 5.0                 # Rs 5 shares before the ex-date
    vol_raw = vol_after.copy()
    vol_raw[:SPLIT_AT] /= 5.0             # a fifth as many of them: the same rupees traded
    split = _frame(_rows("AAA", raw, volume=vol_raw), _filler())
    plain = _frame(_rows("AAA", after, volume=vol_after), _filler())
    return split, plain


def _only(frame, symbol):
    return frame[frame["symbol"] == symbol].sort_values("date")


# ---------------------------------------------------------------------------
# A split reads as no split
# ---------------------------------------------------------------------------
def test_a_five_for_one_split_reads_as_no_split():
    split, plain = _split_pair()
    actions = _list(("AAA", SPLIT, DAYS[SPLIT_AT]))
    view = read_view(split, actions).current
    same = read_view(plain, _list()).current
    for signal in (sig_momentum, sig_high_52wk_rs, sig_volume_breakout, sig_delivery_surge):
        assert signal(view)["AAA"] == pytest.approx(signal(same)["AAA"], rel=1e-9), signal
    assert _atr_pct(_only(view, "AAA")) == pytest.approx(_atr_pct(_only(same, "AAA")), rel=1e-9)
    close = float(_only(same, "AAA")["close"].iloc[-1])
    assert entry_levels(close, _only(view, "AAA")) == entry_levels(close, _only(same, "AAA"))
    # The stored rows, read raw, take the split for a fall of four fifths.
    assert sig_momentum(split)["AAA"] < sig_momentum(same)["AAA"] - 1.0


def test_the_ex_dates_previous_close_is_put_in_the_new_shares_once():
    """NSE's file gives the ex-date's previous close in the old shares
    (Rs 3,143.30 before KMEW's 5-for-1, a close of Rs 652.80): it reads Rs
    628.66. A file that already restated it (Rs 628.66) is not divided again."""
    closes = [3100.0, 3143.30, 652.80, 660.0]
    rows = _rows("KMEW", closes)
    for r, d in zip(rows, ("2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09")):
        r["date"] = d
    actions = _list(("KMEW", SPLIT, "2026-11-06"))
    view = read_view(pd.DataFrame(rows), actions).current
    assert list(view["close"].round(2)) == [620.0, 628.66, 652.80, 660.0]
    assert view["prev_close"].round(2).tolist()[2] == 628.66
    rows[2]["prev_close"] = 628.66                                   # restated by NSE
    view = read_view(pd.DataFrame(rows), actions).current
    assert view["prev_close"].round(2).tolist()[2] == 628.66


# ---------------------------------------------------------------------------
# Other series change nothing (B-57)
# ---------------------------------------------------------------------------
def test_debt_partly_paid_and_same_day_rows_change_no_signal_floor_or_range(monkeypatch):
    split, plain = _split_pair()
    others = []
    for i in range(0, N, 3):            # M&MFIN's debentures at Rs 2,343.95, and others
        for series, price in (("N3", 2343.95), ("P1", 12.5), ("T0", 1.0)):
            others.append(dict(_rows("AAA", _path(1))[i], series=series, close=price,
                               high=price, low=price, open=price, prev_close=price,
                               traded_value_cr=0.01))
    noisy = pd.concat([plain, pd.DataFrame(others, columns=COLUMNS)], ignore_index=True)
    view = read_view(noisy, _list())
    clean = read_view(plain, _list()).current
    assert view.other_rows == len(others)
    pd.testing.assert_frame_equal(view.current.reset_index(drop=True),
                                  clean.reset_index(drop=True))
    for signal in (sig_momentum, sig_high_52wk_rs, sig_volume_breakout, sig_delivery_surge):
        assert signal(view.current)["AAA"] == pytest.approx(signal(clean)["AAA"])
    _no_network(monkeypatch)
    assert guards.apply_guards(["AAA"], view.current)[:2] == guards.apply_guards(["AAA"],
                                                                                 clean)[:2]
    # Read raw, the screen's signal takes the debenture's price on its days.
    assert sig_momentum(noisy)["AAA"] != pytest.approx(sig_momentum(clean)["AAA"])


def test_a_bonus_of_preference_shares_changes_no_price():
    """TVSHLTD, 8 Sep 2026: "Scheme Of Arrangement - Bonus Ncrps 46:1" is not
    47 equity shares for one. The price did not move: read through, marked."""
    split, plain = _split_pair()
    actions = _list(("AAA", "Scheme Of Arrangement - Bonus Ncrps 46:1", DAYS[SPLIT_AT]),
                    ("BBB", "Bonus Preference Shares 21:1", DAYS[SPLIT_AT]))
    view = read_view(plain, actions)
    pd.testing.assert_frame_equal(view.current, read_view(plain, _list()).current)
    for sym in ("AAA", "BBB"):
        (mark,) = view.marks[sym]
        assert not mark.breaks and "read through" in mark.why


# ---------------------------------------------------------------------------
# No look-ahead
# ---------------------------------------------------------------------------
def test_an_ex_date_after_the_reads_last_session_changes_nothing():
    split, plain = _split_pair()
    later = _list(("AAA", "Bonus 1:1", "2026-12-04"), ("BBB", SPLIT, "2026-11-30"),
                  fetched_on="2026-11-28")
    pd.testing.assert_frame_equal(read_view(plain, later).current,
                                  read_view(plain, _list()).current)
    # Read as of an earlier session, the split of SPLIT_AT is still to come.
    as_of = DAYS[SPLIT_AT - 1]
    view = read_view(split, _list(("AAA", SPLIT, DAYS[SPLIT_AT])), as_of=as_of).current
    raw = split[split["date"] <= as_of]
    assert _only(view, "AAA")["close"].tolist() == _only(raw, "AAA")["close"].tolist()


def test_an_ex_date_on_the_last_session_leaves_that_sessions_prices_as_filed():
    split, _plain = _split_pair()
    actions = _list(("BBB", "Bonus 1:1", LAST))
    view = _only(read_view(split, actions).current, "BBB")
    filed = _only(split, "BBB")
    last_v, last_f = view.iloc[-1], filed.iloc[-1]
    for col in ("open", "high", "low", "close", "volume", "traded_value_cr", "delivery_qty"):
        assert last_v[col] == pytest.approx(last_f[col]), col
    assert view["close"].iloc[-2] == pytest.approx(filed["close"].iloc[-2] / 2.0)
    assert view["volume"].iloc[-2] == pytest.approx(filed["volume"].iloc[-2] * 2.0)


# ---------------------------------------------------------------------------
# What no ratio converts
# ---------------------------------------------------------------------------
def _demerged():
    closes = _path(1).copy()
    closes[SPLIT_AT:] *= 0.35                  # VEDL, 30 Apr 2026: -65% on the ex-date
    return _frame(_rows("AAA", closes), _filler())


def test_a_demerger_inside_a_window_is_marked_and_its_fall_never_read():
    frame = _demerged()
    view = read_view(frame, _list(("AAA", "Demerger", DAYS[SPLIT_AT])))
    (mark,) = view.marks["AAA"]
    assert mark.breaks and mark.day == DAYS[SPLIT_AT]
    assert "demerger ex" in mark.why and "-65%" in mark.why
    current = _only(view.current, "AAA")
    assert current["date"].iloc[0] == DAYS[SPLIT_AT]          # nothing before it is read
    assert "AAA" not in sig_momentum(view.current).index      # no return across it
    assert view.named(["AAA", "BBB"], DAYS[-252]) == [f"price_basis:AAA {mark.why}"]
    assert view.named(["AAA"], DAYS[SPLIT_AT + 1]) == []      # out of a window that starts later


def test_a_small_demerger_is_read_through_and_named():
    """HINDUNILVR, 5 Dec 2025: -5.0% on the ex-date, under 10%."""
    closes = _path(1).copy()
    closes[SPLIT_AT:] *= 0.95
    frame = _frame(_rows("AAA", closes), _filler())
    view = read_view(frame, _list(("AAA", "Demerger", DAYS[SPLIT_AT])))
    (mark,) = view.marks["AAA"]
    assert not mark.breaks and "read through" in mark.why
    assert len(_only(view.current, "AAA")) == N


def test_moves_with_nothing_on_nses_list():
    """CCAVENUE's 10:1 merge (+840%, on no list) ends the history read; a 36%
    fall (POLICYBZR) is named and read as a fall; a 20% lower circuit is
    neither."""
    big = _path(1).copy()
    big[SPLIT_AT:] *= 9.40
    fall = _path(2).copy()
    fall[SPLIT_AT:] *= 0.64
    band = _path(3).copy()
    band[SPLIT_AT:] *= 0.80 * (1.0 + 0.03 * math.sin((SPLIT_AT - 1) / 6.0)) / (
        1.0 + 0.03 * math.sin(SPLIT_AT / 6.0))                   # exactly -20% that session
    view = read_view(_frame(_rows("BIG", big), _rows("FALL", fall), _rows("BAND", band)), _list())
    (b,) = view.marks["BIG"]
    assert b.breaks and "earlier prices not read" in b.why
    assert _only(view.current, "BIG")["date"].iloc[0] == DAYS[SPLIT_AT]
    (f,) = view.marks["FALL"]
    assert not f.breaks and "read as it is" in f.why
    assert len(_only(view.current, "FALL")) == N
    assert "BAND" not in view.marks


# ---------------------------------------------------------------------------
# The list's state is named in the screen's output
# ---------------------------------------------------------------------------
def _no_network(monkeypatch):
    monkeypatch.setattr(guards, "pledge_snapshots", lambda syms: {})
    monkeypatch.setattr(guards, "surveillance_list", lambda session: (None, None))
    monkeypatch.setattr(guards, "float_mcap_cr", lambda sym: None)


def _screen(monkeypatch, tmp_path, frame, actions):
    _no_network(monkeypatch)
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path))

    class _Store:
        def load_window(self, end, sessions):
            return frame

        def latest_day(self):
            return date.fromisoformat(LAST)
    monkeypatch.setattr(scr, "EodStore", _Store)
    monkeypatch.setattr(scr, "load_listing",
                        lambda: {s: {"series": "EQ", "isin": f"INE00000{i}01X"}
                                 for i, s in enumerate(("AAA", "BBB", "CCC"))})
    monkeypatch.setattr(scr, "load_bulk_block", lambda: {"degraded": True, "deals": []})
    monkeypatch.setattr(scr, "usable_insider_trades",
                        lambda on: (None, "insider_buying: no insider-trade cache"))
    monkeypatch.setattr(scr, "load_action_list", lambda: actions)
    return scr.run_screen(on=date.fromisoformat("2026-11-28"))


def test_the_screen_names_a_missing_or_old_list(monkeypatch, tmp_path):
    split, _plain = _split_pair()
    none = _screen(monkeypatch, tmp_path, split, None)
    assert any(c.startswith("corporate_actions: no list") for c in none.degraded_checks)
    old = _screen(monkeypatch, tmp_path, split,
                  _list(("AAA", SPLIT, DAYS[SPLIT_AT]), fetched_on="2026-11-20"))
    assert ("corporate_actions: the list was read on 2026-11-20, before the session read "
            f"({LAST})") in old.degraded_checks
    short = _screen(monkeypatch, tmp_path, split,
                    _list(("AAA", SPLIT, DAYS[SPLIT_AT]), covers_from=DAYS[100]))
    assert any(c.startswith(f"corporate_actions: the list starts {DAYS[100]}")
               for c in short.degraded_checks)
    fine = _screen(monkeypatch, tmp_path, split, _list(("AAA", SPLIT, DAYS[SPLIT_AT])))
    assert not [c for c in fine.degraded_checks if c.startswith(("corporate_actions",
                                                                 "price_basis"))]


def test_the_screen_ranks_the_split_stock_as_if_unsplit_and_names_a_demerger(monkeypatch,
                                                                            tmp_path):
    split, plain = _split_pair()
    as_split = _screen(monkeypatch, tmp_path, split, _list(("AAA", SPLIT, DAYS[SPLIT_AT])))
    as_plain = _screen(monkeypatch, tmp_path, plain, _list())
    assert len(as_plain.candidates) == 3                  # the floors pass all three
    assert [(c.symbol, c.composite) for c in as_split.candidates] == \
        [(c.symbol, c.composite) for c in as_plain.candidates]
    demerged = _screen(monkeypatch, tmp_path, _demerged(),
                       _list(("AAA", "Demerger", DAYS[SPLIT_AT])))
    assert [c for c in demerged.degraded_checks if c.startswith("price_basis:AAA demerger ex")]
    aaa = next(c for c in demerged.candidates if c.symbol == "AAA")
    assert aaa.signal_ranks["momentum"] == 0.5          # unread, not read as a fall


def test_the_bulk_deals_are_counted_in_todays_shares():
    split, _plain = _split_pair()
    view = read_view(split, _list(("AAA", SPLIT, DAYS[SPLIT_AT])))
    cache = {"deals": [{"symbol": "AAA", "side": "BUY", "qty": 1000.0, "date": DAYS[SPLIT_AT - 1]},
                       {"symbol": "AAA", "side": "BUY", "qty": 1000.0, "date": DAYS[SPLIT_AT]},
                       {"symbol": "BBB", "side": "BUY", "qty": 700.0, "date": DAYS[10]}]}
    deals = view.deals_in_basis(cache)["deals"]
    assert [d["qty"] for d in deals] == [5000.0, 1000.0, 700.0]
    assert cache["deals"][0]["qty"] == 1000.0                 # the cache itself is not changed


# ---------------------------------------------------------------------------
# The watchlist's band: converted up to its analysis, never after
# ---------------------------------------------------------------------------
def _watch(monkeypatch, ex: str):
    monkeypatch.setattr(settings, "DISCOVERY_STALE_DAYS", 60)
    monkeypatch.setattr(settings, "DISCOVERY_REDIVE_AFTER_DAYS", 30)
    monkeypatch.setattr(settings, "DISCOVERY_MIN_CONVICTION", 0.55)
    days = [d.date().isoformat() for d in pd.bdate_range(end="2026-07-13", periods=40)]
    raw = [500.0 if d < ex else 100.0 for d in days]
    rows = [{"symbol": "W", "series": "EQ", "date": d, "prev_close": raw[i - 1] if i else c,
             "open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1000.0,
             "traded_value_cr": 10.0, "delivery_qty": 400.0, "delivery_pct": 40.0}
            for i, (d, c) in enumerate(zip(days, raw))]
    record = {"ticker": "W", "run_at": "2026-07-10T11:00:00", "final_score": 0.80,
              "verdict": "BUY", "investment_thesis": "x",
              "report_json": json.dumps({"decision_gate": {"status": "actionable",
                                                           "run_id": "r", "reasons": []},
                                         "model_verdict": "BUY"})}
    item = WatchlistItem(symbol="W", sector="pharma", added="2026-07-01", source="user")
    return cands_mod.watchlist_idea(
        item, date(2026, 7, 13), lambda s, before: record, pd.DataFrame(rows, columns=COLUMNS),
        {"W": {"series": "EQ", "isin": "INE000001W1X"}}, {"W": "pharma"},
        actions=_list(("W", SPLIT, ex), fetched_on="2026-07-13"))


def test_a_watchlist_band_reads_a_split_before_its_analysis_in_the_new_shares(monkeypatch):
    """Split ex 1 Jul, analysis on 10 Jul at Rs 100: the range is 2% of the
    close (high 1%, low 1% each session), not the gap from Rs 500."""
    idea, why = _watch(monkeypatch, "2026-07-01")
    assert why == ""
    assert (idea.entry_low, idea.entry_high, idea.close_at_add) == (97.0, 102.0, 100.0)
    assert idea.invalidation_level == 92.0                      # the 8% floor: 3 x 2% is 6%


def test_a_watchlist_band_keeps_its_analysis_rupees_when_the_split_comes_after(monkeypatch):
    """Split ex 13 Jul, analysis on 10 Jul at Rs 500: the band stays in the
    rupees the analysis read, as a deep dive's does."""
    idea, why = _watch(monkeypatch, "2026-07-13")
    assert why == ""
    assert (idea.entry_low, idea.entry_high, idea.close_at_add) == (485.0, 510.0, 500.0)


# ---------------------------------------------------------------------------
# The stored files, and the list's fetch
# ---------------------------------------------------------------------------
def test_the_stored_files_are_unchanged(monkeypatch, tmp_path):
    split, _plain = _split_pair()
    store = EodStore(base_dir=str(tmp_path / "eod"))
    for d in DAYS:
        store.save_day(date.fromisoformat(d), split[split["date"] == d])
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (tmp_path / "eod").glob("*.parquet")}
    view = read_view(store.load_window(end=date.fromisoformat(LAST), sessions=N),
                     _list(("AAA", SPLIT, DAYS[SPLIT_AT])))
    assert view.ratios == {"AAA": ((DAYS[SPLIT_AT], 5.0),)}
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in (tmp_path / "eod").glob("*.parquet")}
    assert before == after and len(before) == N
    raw = store.load_window(end=date.fromisoformat(LAST), sessions=N)
    assert _only(raw, "AAA")["close"].iloc[0] == pytest.approx(_path(1)[0] * 5.0)


class _Nse:
    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def actions(self, segment, from_date=None, to_date=None):
        self.asked.append((segment, from_date.date(), to_date.date()))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def exit(self):
        pass


def test_the_list_is_read_a_year_at_a_time_and_cached_whole(monkeypatch, tmp_path):
    row = {"symbol": "KMEW", "series": "EQ", "subject": SPLIT, "exDate": "06-Nov-2026",
           "comp": "Kmew Ltd"}
    nse = _Nse([[], [row]])
    monkeypatch.setattr(cal, "_make_nse_client", lambda: nse)
    path = tmp_path / "corporate_actions.json"
    out = cal.refresh_action_list(end=date(2026, 11, 27), first=date(2025, 10, 1), path=path)
    assert out["fresh"] and out["rows"] == 1
    assert nse.asked == [("equities", date(2025, 10, 1), date(2026, 9, 30)),
                         ("equities", date(2026, 10, 1), date(2026, 11, 27))]
    listed = cal.load_action_list(path)
    assert listed.rows == ({"symbol": "KMEW", "series": "EQ", "subject": SPLIT,
                            "exDate": "06-Nov-2026"},)
    assert (listed.covers_from, listed.covers_to) == ("2025-10-01", "2026-11-27")


def test_a_failed_read_leaves_the_cached_list_as_it_was(monkeypatch, tmp_path):
    path = tmp_path / "corporate_actions.json"
    path.write_text(json.dumps({"fetched_on": "2026-11-26", "from": "2025-10-01",
                                "to": "2026-11-26", "rows": [{"symbol": "A"}]}))
    before = path.read_bytes()
    nse = _Nse([[], RuntimeError("NSE answered 503")])
    monkeypatch.setattr(cal, "_make_nse_client", lambda: nse)
    out = cal.refresh_action_list(end=date(2026, 11, 27), first=date(2025, 10, 1), path=path)
    assert not out["fresh"] and "503" in out["error"]
    assert path.read_bytes() == before
    monkeypatch.setattr(cal, "_make_nse_client", lambda: _Nse([{"data": "oops"}]))
    out = cal.refresh_action_list(end=date(2026, 11, 27), first=date(2026, 1, 1), path=path)
    assert not out["fresh"] and path.read_bytes() == before
    path.write_text("{not json")
    assert cal.load_action_list(path) is None


def test_one_row_a_day_prefers_the_equity_series():
    rows = [{"symbol": "X", "series": s, "date": "2026-11-27", "close": c}
            for s, c in (("N3", 2343.95), ("BE", 101.0), ("EQ", 100.0), ("T0", 99.0))]
    kept, other = one_row_a_day(pd.DataFrame(rows))
    assert kept["close"].tolist() == [100.0] and other == 3
