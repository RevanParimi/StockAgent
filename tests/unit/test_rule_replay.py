"""PR-026: the replay of the fixed rules reads nothing it could not have known, calls the
live rules, and its figures can be worked by hand."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd
import pytest

from core.config import settings
from core.portfolio import advisor
from scripts import rule_replay as rr
from services.data.fetchers.corporate_action_list import ActionList
from services.data.stores.eod_store import COLUMNS

START = date(2026, 1, 1)
SPLIT = "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share"


def weekdays(n, first=START):
    out, d = [], first
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def bar(close, open_=None, high=None, low=None, volume=1_000_000, delivery=50.0):
    return {"close": float(close), "open": float(close if open_ is None else open_),
            "high": float(close + 1 if high is None else high),
            "low": float(close - 1 if low is None else low),
            "volume": volume, "delivery_pct": delivery}


def write_store(folder, days, bars, series=None):
    """`bars`: {symbol: [bar or None for each day]}, one parquet file a day. A share more is
    traded each day, as no two real sessions are alike."""
    folder.mkdir(parents=True, exist_ok=True)
    last = {}
    for i, day in enumerate(days):
        rows = []
        for sym, each in bars.items():
            b = each[i]
            if b is None:
                continue
            b = {**b, "volume": b["volume"] + i}
            rows.append({"symbol": sym, "series": (series or {}).get(sym, "EQ"), "date": day,
                         "prev_close": last.get(sym, b["close"]), **b,
                         "traded_value_cr": b["volume"] * b["close"] / 1e7,
                         "delivery_qty": b["volume"] * b["delivery_pct"] / 100})
            last[sym] = b["close"]
        pd.DataFrame(rows)[COLUMNS].to_parquet(folder / f"{day}.parquet", index=False)
    return folder


def action_list(rows=()):
    return ActionList(rows=tuple(rows), covers_from="2019-01-01", covers_to="2030-01-01",
                      fetched_on="2030-01-01")


def split_row(symbol, ex):
    return {"symbol": symbol, "series": "EQ", "subject": SPLIT,
            "exDate": date.fromisoformat(ex).strftime("%d-%b-%Y")}


def history(folder, rows=(), deals=None):
    return rr.History([folder], action_list(rows), deals)


@pytest.fixture
def no_parking(monkeypatch):
    monkeypatch.setattr(settings, "PORTFOLIO_OVERRIDES", {"primary": {"deploy_idle_cash": True}})
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", False)


def idea(symbol="AAA", close=100.0, day="", level=80.0, conviction=0.7, sector="steel"):
    return rr.Idea(symbol=symbol, sector=sector, conviction=conviction,
                   entry_low=round(close * 0.97, 2), entry_high=round(close * 1.02, 2),
                   invalidation_level=level, made_on=day)


def run_book(hist, days, given, capital=1_000_000.0, rules=None, **kw):
    """One book over `days`; `given` {day: [ideas]} are known after that day's close."""
    book = rr.Book(rules or rr.RuleSet("live"), capital=capital, **kw)
    rr.walk(hist, days, [book], after_close=lambda day: book.take(given.get(day, [])))
    return book


# ---------------------------------------------------------------------------
# Nothing later than the day is read
# ---------------------------------------------------------------------------
def test_a_read_past_the_clock_raises(tmp_path):
    days = weekdays(6)
    hist = history(write_store(tmp_path / "eod", days, {"AAA": [bar(100 + i) for i in range(6)]}),
                   [split_row("AAA", days[4])],
                   {f"{days[0]}:{days[5]}": {"deals": [], "kinds": {"bulk": {"whole": True}}}})
    with pytest.raises(rr.LookAhead):
        hist.day(days[0])                              # the clock has not started
    hist.to_close(days[2])
    assert hist.day(days[2])["close"].iloc[0] == 102
    with pytest.raises(rr.LookAhead):
        hist.day(days[3])
    with pytest.raises(rr.LookAhead):
        hist.deals(days[0], days[3])
    with pytest.raises(rr.LookAhead):
        hist.to_close(days[1])                         # the clock never moves back
    assert hist.frame(10)["date"].max() == days[2]
    assert hist.actions(days[0]).rows == ()            # the split of days[4] is not known yet
    hist.to_close(days[4])
    assert len(hist.actions(days[0]).rows) == 1


def test_at_the_open_only_the_open_is_known(tmp_path):
    days = weekdays(3)
    hist = history(write_store(tmp_path / "eod", days, {
        "AAA": [bar(100), bar(100), bar(130, open_=105, high=140, low=90)]}))
    hist.to_close(days[1])
    hist.to_open(days[2])
    row = hist.frame(3).iloc[-1]
    assert (row["date"], row["open"], row["high"], row["low"], row["close"]) == (
        days[2], 105, 105, 105, 105)
    assert pd.isna(row["volume"])
    with pytest.raises(rr.LookAhead):
        hist.day(days[2])
    hist.to_close(days[2])
    assert hist.day(days[2])["close"].iloc[0] == 130
    with pytest.raises(rr.LookAhead):
        hist.to_open(days[2])


def holiday_file(folder, day, like):
    """What NSE's archive gives for a holiday: the session before it, under the day asked for."""
    pd.read_parquet(folder / f"{like}.parquet").assign(date=day).to_parquet(
        folder / f"{day}.parquet", index=False)


def test_a_holiday_s_file_is_no_session(tmp_path):
    """Two holidays in a row, and one whose session before it lies in the other folder. A day on
    which one stock of two stood still is a session."""
    days = weekdays(9)
    bars = {"AAA": [bar(100)] * 9, "BBB": [bar(50)] * 9}
    older = write_store(tmp_path / "older", days[:5], {s: b[:5] for s, b in bars.items()})
    for day in days[3:5]:
        holiday_file(older, day, days[2])
    newer = write_store(tmp_path / "newer", days[5:], {s: b[5:] for s, b in bars.items()})
    pd.read_parquet(older / f"{days[2]}.parquet").assign(date=days[5]).iloc[::-1].to_parquet(
        newer / f"{days[5]}.parquet", index=False)                    # in another order
    still = pd.read_parquet(newer / f"{days[7]}.parquet")
    still.loc[still["symbol"] == "AAA", "volume"] = pd.read_parquet(
        newer / f"{days[6]}.parquet").set_index("symbol").loc["AAA", "volume"]
    still.to_parquet(newer / f"{days[7]}.parquet", index=False)
    hist = rr.History([newer, older], action_list())
    assert hist.holidays == days[3:6]
    assert hist.sessions == [*days[:3], *days[6:]]
    assert hist.sessions_after(days[2], days[6]) == 1
    with pytest.raises(ValueError):
        hist.to_close(days[4])
    hist.to_close(days[6])
    assert sorted(set(hist.frame(2)["date"])) == [days[2], days[6]]


def _wavy(n, k):
    return [100 + k * 3 + ((i * (k + 3)) % 11) * 0.6 + i * 0.05 * (k - 2) for i in range(n)]


def test_prices_after_a_day_change_no_decision_up_to_it(tmp_path):
    """The same market to day 263 and another after it: every decision to day 263 is the same.
    Screens on days 251, 256 and 261 come before the cut, and one on day 266 after it."""
    days, cut = weekdays(269), 263
    same = {f"S{k}": [bar(c, volume=900_000 + 1000 * k) for c in _wavy(269, k)] for k in range(8)}
    same["NIFTYBEES"] = [bar(200 + i * 0.1) for i in range(269)]
    other = {s: [b if i <= cut else bar(b["close"] * (0.5 + 0.04 * (i % 7)))
                 for i, b in enumerate(each)] for s, each in same.items()}
    logs = []
    for name, bars in (("a", same), ("b", other)):
        hist = history(write_store(tmp_path / name, days, bars))
        run = rr.replay(hist, [rr.RuleSet("live")], rr.Market())
        logs.append([t for t in run.books[0].decisions if t["day"] <= days[cut]])
        assert len(run.weeks) == 4
    assert logs[0] == logs[1]
    assert any(d["act"] == "BUY" for d in logs[0])     # there was something to compare


# ---------------------------------------------------------------------------
# The live rules are called, not copied
# ---------------------------------------------------------------------------
def test_the_blend_is_the_live_screen_s(tmp_path, monkeypatch):
    from core.discovery import screen
    days = weekdays(260)
    bars = {f"S{k:02d}": [bar(c, volume=900_000 + 7000 * ((i * k) % 13), delivery=40 + (i * k) % 9)
                          for i, c in enumerate(_wavy(260, k))] for k in range(12)}
    bars["FUND1"] = [bar(1000 + i * 0.01) for i in range(260)]
    bars["GONE"] = [bar(300 + i % 5) for i in range(200)] + [None] * 60
    eod = write_store(tmp_path / "data" / "eod", days, bars)
    split = split_row("S05", days[250])
    deals = [{"symbol": "S03", "side": "BUY", "qty": 50_000, "kind": "bulk", "date": days[255]}]
    listing = {**{s: {"series": "EQ", "isin": "INE000"} for s in bars},
               "FUND1": {"series": "EQ", "isin": "INF000"}}
    monkeypatch.setattr(settings, "DISCOVERY_BHAVCOPY_DIR", str(eod))
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path / "out"))
    monkeypatch.setattr(screen, "load_listing", lambda: listing)
    monkeypatch.setattr(screen, "load_action_list", lambda: action_list([split]))
    monkeypatch.setattr(screen, "load_bulk_block", dict)
    monkeypatch.setattr(screen, "usable_bulk_block", lambda cache, on: ({"deals": deals}, []))
    monkeypatch.setattr(screen, "usable_insider_trades", lambda on: (None, "insider_buying: none"))
    monkeypatch.setattr(screen, "apply_guards", lambda short, window: (list(short), {}, []))
    live = screen.run_screen(date.fromisoformat(days[-1]))

    first = days[0][:8] + "01"
    hist = history(eod, [split], {f"{first}:{days[-1]}": {
        "deals": deals, "kinds": {"bulk": {"whole": True}}}})
    hist.to_close(days[-1])
    week = rr.rank_week(hist, rr.Market(listing=listing))
    mine = rr.composite(week, rr.RuleSet("live"))
    assert {c.symbol: c.composite for c in live.candidates} == {
        s: round(float(v), 4) for s, v in mine.items()}
    assert live.universe_size == len(week.universe) == 12
    assert set(live.dark_signals) == set(week.dark) == {"insider_buying"}


def test_unknown_companies_are_kept_and_funds_left_out(tmp_path):
    days = weekdays(255)
    bars = {s: [bar(c) for c in _wavy(255, k)] for k, s in enumerate(("OLD", "NEW", "FUND1", "WAS"))}
    hist = history(write_store(tmp_path / "eod", days, bars))
    hist.to_close(days[-1])
    market = rr.Market(listing=rr.known_kinds(
        {"NEW": {"series": "EQ", "isin": "INE1"}},
        {"2020-01-01": {"FUND1": {"series": "EQ", "isin": "INE9"}},
         "2021-01-01": {"FUND1": {"series": "EQ", "isin": "INF1"},
                        "WAS": {"series": "EQ", "isin": "INE2"}}}))
    week = rr.rank_week(hist, market)
    assert sorted(week.universe) == ["NEW", "OLD", "WAS"]
    assert week.unknown == ["OLD"]


def test_the_cut_walks_past_stocks_outside_the_floors_and_shares_a_tie(tmp_path):
    days = weekdays(255)
    bars = {f"S{k}": [bar(c) for c in _wavy(255, k)] for k in range(6)}
    bars["S5"] = [bar(c, volume=10) for c in _wavy(255, 5)]          # no liquidity
    hist = history(write_store(tmp_path / "eod", days, bars))
    hist.to_close(days[-1])
    week = rr.rank_week(hist, rr.Market())
    score = pd.Series({"S5": 0.9, "S4": 0.8, "S3": 0.7, "S2": 0.6, "S1": 0.6, "S0": 0.1})
    assert rr.best(week, score, 2) == ["S4", "S3"]
    assert rr.best(week, score, 3) == ["S4", "S3"]            # two share ranks 3 and 4: 3.5
    assert sorted(rr.best(week, score, 4)) == ["S1", "S2", "S3", "S4"]


# ---------------------------------------------------------------------------
# The book, worked by hand
# ---------------------------------------------------------------------------
def test_a_buy_and_a_stop_to_the_paisa(tmp_path, no_parking):
    """Rs 10,00,000. 3.2% is Rs 32,000: 320 shares at the close of 100, filled at the next
    open of 101 = 32,320 and 38.05 of charges. The stop is 12% (ATR 2% x 3, lifted to the mid
    bucket's floor): 88 is 12.9% under 101. Sold at the next open of 87: 27,840 less 44.38."""
    days = weekdays(30)
    flat = [bar(100)] * 25
    hist = history(write_store(tmp_path / "eod", days, {"AAA": [
        *flat, bar(102, open_=101), bar(95), bar(88), bar(86, open_=87), bar(86)]}))
    book = run_book(hist, days, {days[23]: [idea(day=days[23])]})
    buy, sale = book.trades
    assert (buy["day"], buy["side"], buy["qty"], buy["price"], buy["costs"]) == (
        days[25], "BUY", 320, 101, 38.05)
    assert (sale["day"], sale["side"], sale["price"], sale["costs"], sale["why"]) == (
        days[28], "SELL", 87, 44.38, "stop_breach")
    assert book.equity[days[25]] == pytest.approx(1_000_000 - 32_320 - 38.05 + 320 * 102)
    assert book.equity[days[-1]] == pytest.approx(995_437.57)
    assert book.portfolio.holdings == []


def test_a_trailing_stop_sells_what_has_fallen_from_its_peak(tmp_path, no_parking):
    """100 to 140 by 2 a day, then 5 a day down: 120 is 14.3% under the peak (125 is 10.7%)."""
    days = weekdays(52)
    up = [bar(100 + 2 * i) for i in range(1, 21)]
    down = [bar(135), bar(130), bar(125), bar(120), bar(118, open_=119), bar(118)]
    hist = history(write_store(tmp_path / "eod", days, {"AAA": [bar(100)] * 26 + up + down}))
    book = run_book(hist, days, {days[23]: [idea(day=days[23])]})
    sale = book.trades[-1]
    assert (sale["day"], sale["price"], sale["why"]) == (days[50], 119, "trailing_stop_breach")


def test_the_invalidation_price_waits_ten_sessions(tmp_path, no_parking):
    days = weekdays(45)
    hist = history(write_store(tmp_path / "eod", days, {
        "AAA": [bar(100)] * 27 + [bar(94)] * 18}))
    book = run_book(hist, days, {days[23]: [idea(day=days[23], level=95.0)]})
    assert book.trades[0]["day"] == days[25]
    # held since days[25]: the tenth session after it is days[35]; sold at the open after
    assert (book.trades[1]["day"], book.trades[1]["why"]) == (days[36], "case_broken")


def test_an_invalidation_price_inside_the_noise_is_not_kept(tmp_path, no_parking):
    """Live keeps the idea's price only between the stop and 1.5 ATR under the buy
    (`cases.purchase_window`): bought at 100 with an ATR of 2%, that is 88 to 97. So 98 never
    sells at 97.5, and 96.9 does at 96.5."""
    days = weekdays(45)
    eod = write_store(tmp_path / "eod", days, {"AAA": [bar(100)] * 27 + [bar(97.5)] * 9
                                               + [bar(96.5)] * 9})
    book = run_book(history(eod), days, {days[23]: [idea(day=days[23], level=98.0)]})
    assert [t["side"] for t in book.trades] == ["BUY"] and book.level["AAA"] == 0
    book = run_book(history(eod), days, {days[23]: [idea(day=days[23], level=96.9)]})
    assert (book.trades[1]["day"], book.trades[1]["why"]) == (days[37], "case_broken")


def test_an_idea_from_before_the_sale_does_not_buy_the_stock_back(tmp_path, no_parking):
    """Live waits for an analysis made after the sale (`shelf.resale_wait`)."""
    days = weekdays(45)
    prices = [bar(100)] * 26 + [bar(87)] * 3 + [bar(100)] * 16
    eod = write_store(tmp_path / "eod", days, {"AAA": prices})
    first, again, after = (idea(day=days[i]) for i in (23, 25, 30))
    book = run_book(history(eod), days, {days[23]: [first], days[25]: [again]})
    assert [t["side"] for t in book.trades] == ["BUY", "SELL"]
    book = run_book(history(eod), days, {days[23]: [first], days[30]: [after]})
    assert [(t["side"], t["day"]) for t in book.trades] == [
        ("BUY", days[25]), ("SELL", days[27]), ("BUY", days[32])]


def test_a_split_on_a_held_stock_changes_no_value_and_fires_no_stop(tmp_path, no_parking):
    days = weekdays(40)
    hist = history(write_store(tmp_path / "eod", days, {
        "AAA": [bar(500, high=505, low=495)] * 32 + [bar(100, high=101, low=99)] * 8}),
        [split_row("AAA", days[32])])
    book = run_book(hist, days, {days[23]: [idea(close=500, level=460.0, day=days[23])]})
    assert [t["side"] for t in book.trades] == ["BUY"]
    held = book.portfolio.holdings[0]
    assert (held.adj_qty, held.adj_avg_price) == (64 * 5, 100)
    assert book.equity[days[31]] == book.equity[days[32]] == book.equity[days[-1]]
    assert book.peak["AAA"] == 100 and book.level["AAA"] == 92


def test_a_split_between_the_order_and_its_fill_buys_the_same_money(tmp_path, no_parking):
    days = weekdays(30)
    hist = history(write_store(tmp_path / "eod", days, {
        "AAA": [bar(500, high=505, low=495)] * 25 + [bar(100, high=101, low=99)] * 5}),
        [split_row("AAA", days[25])])
    book = run_book(hist, days, {days[23]: [idea(close=500, level=400.0, day=days[23])]})
    assert (book.trades[0]["qty"], book.trades[0]["price"]) == (64 * 5, 100)


def test_a_break_no_ratio_converts_keeps_the_holding_s_value(tmp_path, no_parking):
    days = weekdays(40)
    row = {"symbol": "AAA", "series": "EQ", "subject": "Demerger",
           "exDate": date.fromisoformat(days[32]).strftime("%d-%b-%Y")}
    hist = history(write_store(tmp_path / "eod", days, {
        "AAA": [bar(500, high=505, low=495)] * 32 + [bar(300, high=303, low=297)] * 8}), [row])
    book = run_book(hist, days, {days[23]: [idea(close=500, level=400.0, day=days[23])]})
    assert [t["side"] for t in book.trades] == ["BUY"]
    assert book.equity[days[32]] == pytest.approx(book.equity[days[31]])
    assert book.counts["basis breaks held through"] == 1


def test_a_stock_that_leaves_the_market_is_sold_at_its_last_close(tmp_path, no_parking):
    days = weekdays(60)
    bars = {"AAA": [bar(100)] * 30 + [None] * 30, "BBB": [bar(50)] * 60}
    hist = history(write_store(tmp_path / "eod", days, bars))
    book = run_book(hist, days, {days[23]: [idea(day=days[23])]})
    sale = book.trades[-1]
    assert (sale["day"], sale["price"], sale["why"]) == (days[49], 100, "no longer traded")
    assert book.counts["sold: no longer traded"] == 1


def test_idle_cash_is_parked_and_pays_for_a_buy(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", True)    # conftest: off
    days = weekdays(30)
    hist = history(write_store(tmp_path / "eod", days, {
        "AAA": [bar(100)] * 30, "NIFTYBEES": [bar(200)] * 30}))
    book = run_book(hist, days, {days[23]: [idea(day=days[23])]})
    spent = sum(t["costs"] for t in book.trades)
    assert book.equity[days[-1]] == pytest.approx(1_000_000 - spent, abs=0.02)
    assert book.portfolio.parked.adj_qty * 200 > 940_000
    assert 10_000 <= book.portfolio.cash_deployable < 35_000
    assert [t["side"] for t in book.trades if t["symbol"] == "AAA"] == ["BUY"]


def test_no_more_than_the_day_s_limit_and_the_sector_s_cap(tmp_path, no_parking):
    days = weekdays(32)
    bars = {f"S{k}": [bar(100)] * 32 for k in range(6)}
    given = {days[23]: [idea(f"S{k}", day=days[23], conviction=0.9 - k / 100) for k in range(6)]}
    hist = history(write_store(tmp_path / "eod", days, bars))
    book = run_book(hist, days, given, rules=rr.RuleSet("x", max_new_per_day=2))
    first = [t["symbol"] for t in book.trades if t["day"] == days[25]]
    assert first == ["S0", "S1"]
    assert len(book.trades) == 6
    hist = history(tmp_path / "eod")
    book = run_book(hist, days, given, rules=rr.RuleSet("x", max_sector_pct=7.0))
    worth = sum(t["qty"] * t["price"] for t in book.trades)
    assert worth <= 70_000 and len(book.trades) == 3


def test_a_stock_turned_down_that_day_is_bought_when_it_is_let_through(tmp_path, no_parking):
    days = weekdays(30)
    hist = history(write_store(tmp_path / "eod", days, {"AAA": [bar(100)] * 30,
                                                        "BBB": [bar(100)] * 30}))
    book = run_book(hist, days, {days[22]: [idea(s, day=days[22]) for s in ("AAA", "BBB")]},
                    barred={days[23]: {"AAA"}, days[24]: {"AAA"}})
    assert {t["symbol"]: t["day"] for t in book.trades} == {"BBB": days[24], "AAA": days[26]}


def test_earlier_rules_hold_until_their_last_day(tmp_path, no_parking):
    """One new position a day, each a twelfth of 80%, until day 25; then the live five a day,
    each a twenty-fifth. 66,666 rupees and 32,000 a position at 100 rupees a share."""
    days = weekdays(30)
    syms = [f"S{k}" for k in range(6)]
    hist = history(write_store(tmp_path / "eod", days, {s: [bar(100)] * 30 for s in syms}))
    before = rr.RuleSet("before", max_new_per_day=1, target_holdings=12, max_holdings=15)
    book = run_book(hist, days, {days[22]: [idea(s, day=days[22], sector=s) for s in syms]},
                    earlier=((days[25], before),))
    bought = [(t["day"], round(t["value"], -3)) for t in book.trades]
    assert bought[:2] == [(days[24], 67_000), (days[25], 67_000)]
    assert [d for d, _ in bought[2:]] == [days[26]] * 4
    assert all(v == 32_000 for _, v in bought[2:])
    held = run_book(history(tmp_path / "eod"), days, {days[22]: [idea(s, day=days[22], sector=s) for s in syms]},
                    rules=rr.RuleSet("two at most", max_holdings=2))
    assert len(held.trades) == 2


def test_an_old_idea_is_not_bought(tmp_path, no_parking):
    days = weekdays(60)
    prices = [bar(100)] * 24 + [bar(110)] * 25 + [bar(100)] * 11     # back in its band too late
    hist = history(write_store(tmp_path / "eod", days, {"AAA": prices}))
    book = run_book(hist, days, {days[23]: [idea(day=days[23])]})
    assert book.trades == [] and book.ideas == {}            # nor followed any longer


def test_the_peak_is_the_live_advisor_s(tmp_path, no_parking):
    days = weekdays(45)
    closes = [100] * 26 + [103, 108, 106, 111, 109, 107] + [21, 22, 21.5] + [22.5] * 10
    hist = history(write_store(tmp_path / "eod", days, {
        "AAA": [bar(c, high=c * 1.01, low=c * 0.99) for c in closes]}),
        [split_row("AAA", days[32])])
    book = run_book(hist, days, {days[23]: [idea(day=days[23])]})
    held = book.portfolio.holdings[0]
    frame = pd.DataFrame({"Close": closes}, index=pd.to_datetime(days))
    start = advisor.trail_window_start(held, None, date.fromisoformat(days[-1]))
    assert start.isoformat() == days[32]
    assert book.peak["AAA"] == advisor.peak_close_since(frame, start) == 22.5


# ---------------------------------------------------------------------------
# The rule set
# ---------------------------------------------------------------------------
def test_the_settings_are_put_back_after_an_error():
    names = ("DISCOVERY_SIGNAL_WEIGHTS", "ADVISOR_STOP_ATR_MULT", "ADVISOR_MAX_SECTOR_PCT",
             "AUTOPILOT_DEPLOY_MAX_NEW_PER_DAY")
    before = {n: getattr(settings, n) for n in names}
    rules = rr.RuleSet("x", weights={"momentum": 1.0}, stop_atr_mult=9.0, max_sector_pct=5.0,
                       max_new_per_day=1)
    with pytest.raises(ZeroDivisionError):
        with rr.in_force(rules):
            assert settings.ADVISOR_STOP_ATR_MULT == 9.0
            assert settings.DISCOVERY_SIGNAL_WEIGHTS == {"momentum": 1.0}
            assert settings.ADVISOR_MAX_SECTOR_PCT == 5.0
            assert settings.AUTOPILOT_DEPLOY_MAX_NEW_PER_DAY == 1
            1 / 0
    assert {n: getattr(settings, n) for n in names} == before


@pytest.mark.parametrize("bad", [
    {"name": "x", "bandwidth": 5}, {"weights": {"momentum": 1}}, {"name": "x", "weights": {"moon": 1}},
    {"name": "x", "weights": {"momentum": -1}}, {"name": "x", "weights": {"momentum": 0}},
    {"name": "x", "stop_atr_mult": "3"}, {"name": "x", "stop_atr_mult": True},
    {"name": "x", "ideas_per_week": 2.5}, {"name": "x", "band_above_pct": -1}, ["name"]])
def test_a_rule_it_does_not_know_is_refused(tmp_path, bad):
    path = tmp_path / "rules.json"
    path.write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        rr.read_rules(path)


def test_a_rule_file_is_read(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text(json.dumps({"name": "wide", "band_above_pct": 5, "ideas_per_week": 3}))
    rules = rr.read_rules(path)
    assert (rules.name, rules.band_above_pct, rules.ideas_per_week) == ("wide", 5, 3)
    win = pd.DataFrame({"date": weekdays(25), "high": 101.0, "low": 99.0, "close": 100.0})
    from core.discovery.deep_dive import entry_levels
    assert rr.levels(rr.RuleSet("live"), 100.0, win) == entry_levels(100.0, win)
    low, high, level = rr.levels(rules, 100.0, win)
    assert (low, high, level) == (97.0, 105.0, entry_levels(100.0, win)[2])


# ---------------------------------------------------------------------------
# The measure and the verdict
# ---------------------------------------------------------------------------
def test_a_week_s_return_runs_from_the_next_open_to_the_close(tmp_path):
    """Screen on day 2: bought at day 3's open, read at the close of the 3rd session after it."""
    days = weekdays(8)
    bars = {"UP": [bar(100)] * 3 + [bar(104, open_=102), bar(105), bar(112.2), bar(1), bar(1)],
            "GONE": [bar(50)] * 3 + [bar(50), bar(45), None, None, None],
            "LATE": [bar(10)] * 3 + [None, bar(10), bar(10), bar(10), bar(10)],
            "SPLIT": [bar(500)] * 4 + [bar(100), bar(110), bar(1), bar(1)],
            "BREAK": [bar(500)] * 4 + [bar(90), bar(90), bar(90), bar(90)]}
    hist = history(write_store(tmp_path / "eod", days, bars), [split_row("SPLIT", days[4])])
    got = rr.forward_returns(hist, {days[2]: sorted(bars)}, (3,))[days[2]][3]
    assert got.returns == pytest.approx({"UP": 10.0, "GONE": -10.0, "SPLIT": 10.0})
    assert got.ended_early == ["GONE"]
    assert got.left_out == {"LATE": "no open to buy at", "BREAK": "its price basis changed"}
    hist = history(tmp_path / "eod")
    assert rr.forward_returns(hist, {days[6]: ["UP"]}, (3,))[days[6]] == {}     # not matured


def test_newey_west_by_hand():
    """1, 2, 3, 4 with one lag: mean 2.5, g0 1.25, g1 0.3125, so the variance of the mean is
    (1.25 + 2 x 0.5 x 0.3125) / 4 = 0.390625 and t = 2.5 / 0.625 = 4."""
    assert rr.newey_west_t([1, 2, 3, 4], 1) == pytest.approx(4.0)
    assert rr.newey_west_t([1.0], 6) is None
    assert rr.newey_west_t([2.0, 2.0, 2.0], 1) is None     # no spread, no t


def leads(n=160, lead30=1.0, lead10=0.5, noise=0.5, years=(2021, 2022, 2023, 2024)):
    out = []
    for i in range(n):
        y = years[i * len(years) // n]
        out.append(rr.Lead(f"{y}-01-01", {10: lead10, 30: lead30 + (noise if i % 2 else -noise)}))
    return out


def book(ret, fall):
    return {"return_pct": ret, "worst_fall_pct": fall}


@pytest.mark.parametrize("change, expected", [
    ({}, rr.PASSES), ({"lead30": 0.5}, rr.PASSES), ({"lead30": 0.49}, rr.NO_GAIN),
    ({"n": 150}, rr.PASSES), ({"n": 149}, rr.TOO_FEW), ({"lead10": 0.0}, rr.NO_GAIN),
    ({"noise": 400.0}, rr.NO_GAIN), ({"lead30": -1.0}, rr.WORSE),
    ({"lead30": -1.0, "n": 149}, rr.TOO_FEW), ({"lead30": 0.0}, rr.NO_GAIN)])
def test_the_rule_written_before_the_run(change, expected):
    assert rr.verdict(leads(**change), book(10, -20), book(11, -25))[0] == expected


def test_the_rule_reads_the_years_and_the_book():
    good = leads()
    assert rr.verdict(good, book(10, -20), book(10, -20))[0] == rr.NO_GAIN        # not above A
    assert rr.verdict(good, book(10, -20), book(11, -25.1))[0] == rr.NO_GAIN      # 5.1 deeper
    down = [rr.Lead("2025-01-01", {10: 0.5, 30: -0.1})]
    assert rr.verdict(good + down * 2, book(10, -20), book(11, -20))[0] == rr.PASSES   # 4 of 5
    three = [x for x in good if x.day < "2023"] + [
        rr.Lead(f"{y}-01-01", {10: 0.5, 30: 1.0 if y < 2025 else -0.1})
        for y in (2024, 2025, 2026) for _ in range(30)]
    assert rr.verdict(three, book(10, -20), book(11, -20))[0] == rr.NO_GAIN             # 3 of 5


def test_the_question_is_the_one_registered():
    a, b = rr.QUESTION
    assert a.weights == {"momentum": .30, "delivery_surge": .15, "volume_breakout": .15,
                         "bulk_block": .15, "high_52wk_rs": .10, "insider_buying": .10}
    assert b.weights == {"momentum": .60, "delivery_surge": .05, "volume_breakout": .05,
                         "bulk_block": .05, "high_52wk_rs": .10, "insider_buying": .10}
    assert rr.CLEAN_BEFORE == "2026-07-10"


# ---------------------------------------------------------------------------
# The command
# ---------------------------------------------------------------------------
def test_the_report_runs_writes_nothing_and_says_what_it_is(tmp_path, capsys):
    days = weekdays(270, date(2025, 1, 1))             # two screens with a 10-session result
    bars = {f"S{k}": [bar(c, volume=900_000 + 1000 * k) for c in _wavy(270, k)] for k in range(8)}
    bars["NIFTYBEES"] = [bar(200 + i * 0.1) for i in range(270)]
    holiday_file(write_store(tmp_path / "data" / "market_cache" / "bhavcopy", days, bars),
                 days[260], days[259])
    before = sorted((p, p.stat().st_mtime_ns) for p in tmp_path.rglob("*"))
    assert rr.main(["--root", str(tmp_path)]) == 0
    text = capsys.readouterr().out
    assert "rules only; the analysis is not replayed" in text
    assert rr.TOO_FEW in text and days[-1] in text
    assert "1 holiday file left out" in text
    assert rr.main(["--root", str(tmp_path), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["label"] == "rules only; the analysis is not replayed"
    assert report["verdict"] == rr.TOO_FEW and len(report["versions"]) == 2
    assert report["holiday_files"] == 1
    assert report["screens"] == 4 and report["later_weeks"]["weeks"] == 2
    assert sorted((p, p.stat().st_mtime_ns) for p in tmp_path.rglob("*")) == before
