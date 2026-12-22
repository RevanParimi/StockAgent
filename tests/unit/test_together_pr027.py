"""PR-027: holdings that fall together, measured and recorded only. The
fixtures' own series give the expected figures; none is asked of the code under
test."""
import random
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from core.config import settings
from core.portfolio import autopilot as ap
from core.portfolio import results as R
from core.portfolio import together as T
from services.data.stores.eod_store import COLUMNS, EodStore
from tests.unit.test_deploy_idle_cash_sa049 import (  # noqa: F401  (_pinned: autouse)
    D, _h, _idea, _pinned, _pipeline_world, _store)

_NIFTY_RETURNS = T.nifty_returns          # the real one: conftest stubs the read per test
DAY = date(2026, 7, 10)
SESSIONS = [d.strftime("%Y-%m-%d") for d in pd.bdate_range(end="2026-07-10", periods=61)]


def _rets(seed, sigma=0.02):
    rng = random.Random(seed)
    return [rng.gauss(0.0, sigma) for _ in SESSIONS[1:]]


def _frame(columns: dict[str, list[float]]) -> pd.DataFrame:
    return pd.DataFrame({s: [float("nan"), *r] for s, r in columns.items()}, index=SESSIONS)


def _independent(n=12):
    return _frame({f"S{i:02d}": _rets(i) for i in range(n)})


# -- The measure ----------------------------------------------------------------------

def test_twelve_identical_series_read_as_one_bet():
    same = _rets(1)
    rets = _frame({f"S{i:02d}": same for i in range(12)})
    book = T.measure({s: 100.0 for s in rets}, 2400.0, rets, DAY)
    assert book["bets"] == pytest.approx(1.0, abs=0.01)
    assert book["largest"] == {"symbols": sorted(rets.columns), "share_pct": 50.0}
    assert book["avg_correlation"] == pytest.approx(1.0)


def test_twelve_unrelated_series_read_as_about_twelve():
    rets = _independent()
    book = T.measure({s: 100.0 for s in rets}, 1200.0, rets, DAY)
    assert 9.0 <= book["bets"] <= 12.0
    assert book["groups"] == [] and book["largest"] is None


def test_two_sectors_that_move_together_are_two_groups_not_one():
    a, b = _rets(1), _rets(2)
    rets = _frame({"A1": a, "A2": a, "A3": a, "B1": b, "B2": b, "C": _rets(3)})
    values = {"A1": 100.0, "A2": 100.0, "A3": 100.0, "B1": 200.0, "B2": 200.0, "C": 100.0}
    book = T.measure(values, 1000.0, rets, DAY)
    assert [(g["symbols"], g["share_pct"]) for g in book["groups"]] == \
        [(["B1", "B2"], 40.0), (["A1", "A2", "A3"], 30.0)]


def _corr(pairs: dict[tuple[str, str], float]) -> pd.DataFrame:
    names = sorted({n for pair in pairs for n in pair})
    out = pd.DataFrame(0.0, index=names, columns=names)
    for name in names:
        out.loc[name, name] = 1.0
    for (a, b), value in pairs.items():
        out.loc[a, b] = out.loc[b, a] = value
    return out


def test_a_group_is_formed_on_the_average_not_one_pair_nor_every_pair():
    # A-B first, then C at the average of its two pairs: (0.6 + 0.0) / 2 = 0.3, out.
    assert T.groups(_corr({("A", "B"): 0.8, ("B", "C"): 0.6, ("A", "C"): 0.0})) == [["A", "B"]]
    # (0.7 + 0.4) / 2 = 0.55, in, though A and C alone are under the line.
    assert T.groups(_corr({("A", "B"): 0.9, ("B", "C"): 0.7, ("A", "C"): 0.4})) == \
        [["A", "B", "C"]]


def test_the_line_for_moving_together_is_one_half():
    assert T.groups(_corr({("A", "B"): 0.49})) == []
    assert T.groups(_corr({("A", "B"): 0.5})) == [["A", "B"]]


def test_separate_bets_weigh_both_value_and_volatility():
    n = len(SESSIONS) - 1                                 # 60: the two are uncorrelated
    calm = [0.01 if i % 2 == 0 else -0.01 for i in range(n)]
    wild = [0.06 if i % 4 < 2 else -0.06 for i in range(n)]
    rets = _frame({"BIG": calm, "SMALL": wild})
    # risk: 0.75 x 0.01 and 0.25 x 0.06, so (1 + 2) ** 2 / (1 + 4) = 1.8.
    assert T.measure({"BIG": 300.0, "SMALL": 100.0}, 400.0, rets, DAY)["bets"] == 1.8


def test_a_holding_is_read_under_its_nse_code(monkeypatch):
    shipped = Path(__file__).parents[2] / "config" / "instruments.yaml"
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(shipped))   # conftest's is empty
    rets = _frame({"TVSMOTOR": _rets(1)})                 # the registry lists TVSMOTORS
    book = T.measure({"TVSMOTORS": 100.0}, 100.0, rets, DAY)
    assert (book["measured"], book["left_out"]) == (1, [])


def test_a_holding_with_under_thirty_sessions_is_left_out_and_named():
    rets = _independent(3)
    rets.loc[rets.index[:32], "S02"] = float("nan")      # 29 returns left
    assert rets["S02"].count() == 29
    book = T.measure({s: 100.0 for s in rets}, 300.0, rets, DAY)
    assert (book["holdings"], book["measured"], book["left_out"]) == (3, 2, ["S02"])
    rets.loc[rets.index[31], "S02"] = 0.01               # the 30th
    assert T.measure({s: 100.0 for s in rets}, 300.0, rets, DAY)["left_out"] == []


def test_the_nifty_pull_counts_the_index_units_at_one_and_cash_at_nothing():
    nifty = pd.Series([float("nan"), *_rets(9, 0.01)], index=SESSIONS)
    rets = _frame({"HI": [2 * x for x in nifty.iloc[1:]]})
    # 500 in a stock that moves 2x, 300 in the index, 200 cash: (1000 + 300) / 1000.
    assert T.nifty_move({"HI": 500.0}, 1000.0, 300.0, rets, nifty, DAY) == pytest.approx(1.3)
    assert T.nifty_move({"HI": 500.0}, 1000.0, 300.0, rets, None, DAY) is None
    # A holding with no history leaves the equity it is measured against.
    assert T.nifty_move({"HI": 500.0, "NEW": 200.0}, 1200.0, 300.0, rets, nifty, DAY) == \
        pytest.approx(1.3)


def _c(symbol, add, bought=False, kind="idea"):
    return {"symbol": symbol, "kind": kind, "bought": bought, "add_inr": add}


def test_a_candidate_is_flagged_when_the_group_it_moves_with_passes_the_line():
    a = _rets(1)
    rets = _frame({"H1": a, "H2": a, "LIKE": a, "OTHER": _rets(2)})
    base = {"H1": 150.0, "H2": 150.0}                     # 30% of 1,000

    def one(symbol, add, book=base):
        (row,) = T.flags(book, 1000.0, [_c(symbol, add)], rets, DAY)
        return row

    over = one("LIKE", 110.0)
    assert (over["flagged"], over["group_pct"], over["before_pct"]) == (True, 41.0, 30.0)
    assert one("LIKE", 100.0)["flagged"] is False         # exactly 40%
    lone = one("OTHER", 500.0)                            # moves with nothing
    assert (lone["flagged"], lone["group_pct"]) == (False, None)
    assert one("NOPRICE", 500.0)["flagged"] is None
    # A group already above the line that the candidate does not move with is not its doing.
    assert one("OTHER", 100.0, {"H1": 300.0, "H2": 300.0})["flagged"] is False


def test_a_smaller_group_passing_the_line_is_flagged():
    a, b = _rets(1), _rets(2)
    rets = _frame({"A1": a, "A2": a, "B1": b, "B2": b, "B3": b})
    base = {"A1": 240.0, "A2": 240.0, "B1": 190.0, "B2": 190.0}   # A 48%, B 38%
    (row,) = T.flags(base, 1000.0, [_c("B3", 60.0)], rets, DAY)
    assert (row["flagged"], row["group_pct"], row["before_pct"]) == (True, 44.0, 38.0)


def test_the_days_buys_are_added_one_after_another():
    a = _rets(1)
    rets = _frame({s: a for s in ("B1", "B2", "B3", "I")})
    got = T.flags({}, 1000.0, [_c("B1", 160.0, True, "new"), _c("B2", 160.0, True, "new"),
                               _c("B3", 160.0, True, "new"), _c("I", 10.0)], rets, DAY)
    assert [(r["group_pct"], r["flagged"]) for r in got] == \
        [(None, False), (32.0, False), (48.0, True), (49.0, True)]


# -- Prices ---------------------------------------------------------------------------

def _eod(tmp_path, closes: dict[str, list[float]], days=SESSIONS):
    store = EodStore(base_dir=str(tmp_path / "eod"))
    for i, day in enumerate(days):
        rows = [{**{c: 0.0 for c in COLUMNS}, "symbol": s, "series": "EQ", "date": day,
                 "close": c[i]} for s, c in closes.items()]
        store.save_day(date.fromisoformat(day), pd.DataFrame(rows))
    return store


def test_prices_after_the_review_session_are_never_read(tmp_path):
    days = SESSIONS + ["2026-07-13"]
    store = _eod(tmp_path, {"AAA": [100.0 + i for i in range(61)] + [1.0]}, days)
    rets, _ = T.load_returns(DAY, eod=store, actions=None)
    assert rets.index[-1] == DAY.isoformat() and len(rets) == 61
    assert rets["AAA"].min() > 0                          # the 13th's crash is not there


def test_a_split_is_no_fall(tmp_path):
    from services.data.fetchers.corporate_action_list import ActionList
    ex = SESSIONS[30]
    closes = [500.0 if d < ex else 100.0 for d in SESSIONS]
    actions = ActionList(
        fetched_on=DAY.isoformat(), covers_from=SESSIONS[0], covers_to=DAY.isoformat(),
        rows=[{"symbol": "AAA", "exDate": pd.Timestamp(ex).strftime("%d-%b-%Y"),
               "subject": "Face Value Split (Sub-Division) - From Rs 10/- Per Share To "
                          "Rs 2/- Per Share", "series": "EQ"}])
    rets, _ = T.load_returns(DAY, eod=_eod(tmp_path, {"AAA": closes}), actions=actions)
    assert rets["AAA"].abs().max() == pytest.approx(0.0)


# -- The day's row, the pipeline and the scorecard ------------------------------------

def _reader(rets):
    return T.Reader(D, returns=lambda: (rets, []), nifty=lambda days: pd.Series(
        [float("nan"), *_rets(9, 0.01)], index=days))


def _ledger(store, symbol, qty, price, *, day=D, source="autopilot", verdict="DEPLOY",
            side="BUY"):
    from backend.shared.schemas.portfolio import TransactionRecord
    store.append_transaction(TransactionRecord(
        txn_id=f"{symbol}-{day}-{side}-{verdict}", date=day.isoformat(),
        ts="2026-07-10T11:00:00+00:00", user_id=store.user_id, symbol=symbol, side=side,
        qty=qty, price=price, value=qty * price, cash_before=0.0, cash_after=0.0,
        holding_qty_after=qty, realized_pnl=0.0, source=source, verdict=verdict,
        advice_ref="x", triggers=[], note=""))


def test_the_row_takes_the_days_buys_from_the_ledger(tmp_path):
    a = _rets(1)
    rets = _frame({s: a for s in ("H1", "H2", "NEW", "IDEA", "OLD")})
    store = _store(tmp_path, [_h("H1", 1500, 100.0, "it_sector"), _h("H2", 1500, 100.0, "fmcg"),
                              _h("NEW", 800, 100.0, "pharma")], cash=620_000.0)
    _ledger(store, "H1", 500, 100.0, verdict="ADD")       # a top-up, in two lots
    _ledger(store, "H1", 100, 100.0, verdict="SWITCH")
    _ledger(store, "NEW", 800, 100.0)
    _ledger(store, "NIFTYBEES", 10, 250.0, verdict="PARK")   # index units: no candidate
    _ledger(store, "OLD", 5, 100.0, day=date(2026, 7, 9))     # another day's
    _ledger(store, "H2", 5, 100.0, source="manual", verdict="MANUAL")
    _ledger(store, "GONE", 10, 100.0, verdict="EXIT", side="SELL")   # sold today
    marks = {"H1": 100.0, "H2": 100.0, "NEW": 100.0}
    row = T.write_day(store, store.load(), marks, D, reader=_reader(rets),
                      ideas=[_idea("IDEA", 100.0), _idea("H1", 100.0), _idea("GONE", 100.0)])
    got = {c["symbol"]: c for c in row["candidates"]}
    assert list(got) == ["H1", "NEW", "IDEA"]             # ledger order, then the ideas
    # equity 1,000,000: before the buys H1 90,000 and H2 150,000.
    assert (got["H1"]["kind"], got["H1"]["add_inr"], got["H1"]["group_pct"]) == \
        ("top_up", 60_000.0, 30.0)
    assert (got["NEW"]["kind"], got["NEW"]["group_pct"], got["NEW"]["before_pct"]) == \
        ("new", 38.0, 30.0)
    assert got["IDEA"]["group_pct"] == pytest.approx(38 + 80 / 12, abs=0.01)
    assert (got["NEW"]["flagged"], got["IDEA"]["flagged"]) == (False, True)
    assert row["book"]["largest"]["share_pct"] == 38.0
    assert (row["sessions"], row["closes_to"]) == (60, DAY.isoformat())
    # Written once a day.
    assert T.write_day(store, store.load(), {}, D, reader=_reader(rets)) is None
    assert len(store.load_together()) == 1


@pytest.mark.parametrize("off", ["portfolio", "switch", "cash_accounting"])
def test_a_book_the_autopilot_cannot_buy_for_has_no_idea_candidates(tmp_path, monkeypatch, off):
    rets = _independent(3)
    store = _store(tmp_path, [_h("S00", 1, 100.0, "it_sector")], cash=1000.0)
    p = store.load()
    if off == "portfolio":
        p.autopilot = False
    elif off == "switch":
        monkeypatch.setattr(settings, "AUTOPILOT_ENABLED", False)
    else:
        p.cash_deployable = None
    row = T.write_day(store, p, {}, D, reader=_reader(rets), ideas=[_idea("S01", 100.0)])
    assert row["candidates"] == []


@pytest.mark.parametrize("later", ["row", "value_point", "autopilot_run"])
def test_a_late_run_of_a_past_day_writes_nothing(tmp_path, later):
    store = _store(tmp_path, [_h("S00", 1, 100.0, "it_sector")], cash=1000.0)
    after = date(2026, 7, 14).isoformat()             # the day after D
    p = store.load()
    if later == "row":
        store.append_together_once({"date": after})
    elif later == "value_point":
        store.append_value_point({"date": after, "total_equity": 1.0})
    else:
        p.last_autopilot_run = after
    assert T.write_day(store, p, {}, D, reader=_reader(_independent(3))) is None
    assert [r["date"] for r in store.load_together()] == ([after] if later == "row" else [])


def test_one_run_reads_its_prices_once(tmp_path):
    reads = []

    def read():
        reads.append(1)
        return _independent(3), []
    reader = T.Reader(D, returns=read, nifty=lambda days: None)
    for name in ("a", "b"):
        store = _store(tmp_path, [_h("S00", 1, 100.0, "it_sector")], cash=1.0, name=name)
        assert T.write_day(store, store.load(), {}, D, reader=reader)
    assert reads == [1]


def test_the_pipeline_reads_prices_once_for_every_portfolio(tmp_path, monkeypatch):
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    store, _ = _pipeline_world(tmp_path, monkeypatch, [_h("AAA", 1000, 100.0, "it_sector")],
                               900_000.0, [], {"AAA": 100.0})
    other = _store(tmp_path, [_h("AAA", 10, 100.0, "it_sector")], cash=1.0, name="v")
    reads = []

    def read(day):
        reads.append(day)
        return _frame({"AAA": _rets(1)}), []
    monkeypatch.setattr(T, "load_returns", read)
    monkeypatch.setattr(T, "nifty_returns", lambda days: None)
    pipeline.run_post_review_pipeline(D)
    assert store.load_together() and other.load_together()
    assert reads == [D]


def test_the_nifty_returns_are_of_the_sessions_asked(monkeypatch):
    import core.audit.benchmark as bm
    closes = {date(2026, 7, 8): 100.0, date(2026, 7, 9): 102.0, date(2026, 7, 10): 96.9}

    class Fake:
        def preload(self, start, end):
            assert (start, end) == (date(2026, 7, 8), date(2026, 7, 10))

        def close_on(self, d):
            return closes[d]
    monkeypatch.setattr(bm, "BenchmarkSeries", Fake)
    got = _NIFTY_RETURNS(["2026-07-08", "2026-07-09", "2026-07-10"])
    assert list(got.iloc[1:]) == pytest.approx([0.02, -0.05])


def test_the_row_stores_the_nifty_move_read_by_default(tmp_path, monkeypatch):
    nifty = _rets(9, 0.01)
    monkeypatch.setattr(T, "nifty_returns",
                        lambda days: pd.Series([float("nan"), *nifty], index=days))
    rets = _frame({"HI": [2 * x for x in nifty]})
    store = _store(tmp_path, [_h("HI", 5, 100.0, "it_sector")], cash=500.0)
    row = T.write_day(store, store.load(), {"HI": 100.0}, D,
                      reader=T.Reader(D, returns=lambda: (rets, [])))
    # 500 of 1,000 in a stock that moves 2x the index, the rest cash.
    assert row["nifty_move"] == 1.0


def test_an_unread_index_still_writes_the_row(tmp_path, caplog):
    def boom(days):
        raise LookupError("no ^NSEI close")
    store = _store(tmp_path, [_h("S00", 1, 100.0, "it_sector")], cash=1.0)
    row = T.write_day(store, store.load(), {}, D,
                      reader=T.Reader(D, returns=lambda: (_independent(3), []), nifty=boom))
    assert row["nifty_move"] is None and row["book"]["measured"] == 1
    assert "NIFTY closes unread" in caplog.text


def test_no_row_without_holdings_or_prices(tmp_path):
    empty = _store(tmp_path, [], cash=10.0, name="e")
    assert T.write_day(empty, empty.load(), {}, D, reader=_reader(_independent())) is None
    held = _store(tmp_path, [_h("AAA", 1, 100.0, "it_sector")], cash=10.0, name="h")
    assert T.write_day(held, held.load(), {}, D, reader=_reader(pd.DataFrame())) is None
    assert held.load_together() == []


def test_the_pipeline_records_the_day_and_trades_the_same(tmp_path, monkeypatch):
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    rets = _frame({"AAA": _rets(1), "BBB": _rets(1), "NEWX": _rets(1)})
    real = T.write_day
    outcomes = {}
    for mode in ("on", "off"):
        store, _ = _pipeline_world(
            tmp_path / mode, monkeypatch, [_h("AAA", 1000, 100.0, "it_sector"),
                                           _h("BBB", 1000, 100.0, "fmcg")],
            900_000.0, [_idea("NEWX", 100.0), _idea("IDLE", 100.0, gate="blocked")],
            {"AAA": 100.0, "BBB": 100.0, "NEWX": 100.0})
        monkeypatch.setattr(T, "load_returns", lambda day: (rets, []))
        monkeypatch.setattr(T, "nifty_returns", lambda days: None)
        monkeypatch.setattr(T, "write_day", real if mode == "on" else lambda *a, **k: None)
        assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
        outcomes[mode] = ([(t.side, t.symbol, t.qty, t.price, t.verdict)
                           for t in store.load_transactions()], store.load_together())
    assert outcomes["on"][0] == outcomes["off"][0]
    assert ("BUY", "NEWX") in [t[:2] for t in outcomes["on"][0]]
    (row,) = outcomes["on"][1]
    assert [(c["symbol"], c["bought"]) for c in row["candidates"]] == \
        [("NEWX", True), ("IDLE", False)]                 # the shelf reaches the record
    assert outcomes["off"][1] == []


def test_a_rerun_after_a_lost_record_still_names_the_days_buy(tmp_path, monkeypatch):
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    rets = _frame({"AAA": _rets(1), "NEWX": _rets(1)})
    store, _ = _pipeline_world(tmp_path, monkeypatch, [_h("AAA", 1000, 100.0, "it_sector")],
                               900_000.0, [_idea("NEWX", 100.0)],
                               {"AAA": 100.0, "NEWX": 100.0})
    monkeypatch.setattr(T, "nifty_returns", lambda days: None)
    monkeypatch.setattr(T, "load_returns", lambda day: (pd.DataFrame(), []))
    pipeline.run_post_review_pipeline(D)
    assert store.load_together() == []
    monkeypatch.setattr(T, "load_returns", lambda day: (rets, []))
    pipeline.run_post_review_pipeline(D)                  # no second trade
    assert len([t for t in store.load_transactions() if t.symbol == "NEWX"]) == 1
    (row,) = store.load_together()
    assert [(c["symbol"], c["bought"]) for c in row["candidates"]] == [("NEWX", True)]


def test_a_failure_never_stops_the_run(tmp_path, monkeypatch, caplog):
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    store, _ = _pipeline_world(tmp_path, monkeypatch, [_h("AAA", 1000, 100.0, "it_sector")],
                               900_000.0, [_idea("NEWX", 100.0)],
                               {"AAA": 100.0, "NEWX": 100.0})

    def boom(*a, **k):
        raise RuntimeError("no panel")
    monkeypatch.setattr(T, "load_returns", boom)
    assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
    assert "holdings-together record failed" in caplog.text
    assert [t for t in store.load_transactions() if t.side == "BUY"]
    assert store.load_value_history()


def test_the_store_keeps_the_first_row_of_a_day(tmp_path):
    store = _store(tmp_path, [], cash=1.0)
    assert store.append_together_once({"date": "2026-07-09", "n": 1}) is True
    assert store.append_together_once({"date": "2026-07-09", "n": 2}) is False
    store._together_path().open("a").write("not json\n")
    assert [r["n"] for r in store.load_together()] == [1]


def _row(day, candidates, bets=4.6, largest=38.2, move=0.85, left=()):
    return {"date": day, "closes_to": day, "nifty_move": move, "candidates": candidates,
            "book": {"holdings": 12, "measured": 12 - len(left), "left_out": list(left),
                     "bets": bets, "largest": {"symbols": ["AA", "BB"],
                                               "share_pct": largest}}}


def test_the_scorecard_says_it_in_two_lines():
    def c(symbol, flagged, bought=False):
        return {"symbol": symbol, "flagged": flagged, "bought": bought}
    rows = [_row("2026-07-06", [c("X", True, True), c("Y", False)]),
            _row("2026-07-10", [c("X", True), c("Z", True), c("Q", None)]),
            _row("2026-07-14", [c("LATER", True)])]
    block = T.scorecard_block(rows, date(2026, 7, 6), date(2026, 7, 12))
    assert (block["date"], block["candidates"], block["unmeasured"], block["flagged"],
            block["flagged_bought"]) == ("2026-07-10", 3, 1, ["X", "Z"], ["X"])
    assert T.together_text(block) == (
        "Your 12 holdings behave like about 5 separate bets (prices to 10 Jul). The largest "
        "group that moves together is 38% of your whole portfolio (AA, BB).")
    assert T.nifty_text(block) == (
        "For each 1% the Nifty moved over the last 60 sessions, what you hold now (cash "
        "included) would have moved about 0.85%. Recorded only, no rule acts: for 2 of 3 buy "
        "candidates measured in the reviews this report covers, the group it moves with "
        "would be above 40% with it (X, Z; bought: X). 1 candidate had too few prices to "
        "measure.")
    quiet = T.scorecard_block([_row("2026-07-10", [], move=None, left=["ZZ"])],
                              date(2026, 7, 6), date(2026, 7, 12))
    assert T.nifty_text(quiet) == "How far your holdings move with the Nifty could not be read."
    assert "The 11 of your 12 holdings measured" in T.together_text(quiet)
    assert T.scorecard_block(rows, date(2026, 6, 1), date(2026, 6, 7)) is None


def test_a_weeks_last_session_is_counted_by_the_next_report(tmp_path, monkeypatch):
    """Friday 10 Jul is reviewed on Monday 13 Jul, after week 28's report."""
    def flag(symbol):
        return [{"symbol": symbol, "flagged": True, "bought": True}]
    monkeypatch.setattr("core.portfolio.executable.refresh", lambda *a, **k: [])
    store = _store(tmp_path, [], cash=1.0)
    store.append_together_once(_row("2026-07-09", flag("THU")))

    def report(day):
        return R.weekly_scorecard("u", day, store=store, close_on=lambda d: 1.0, today=day)

    assert report(date(2026, 7, 12))["together"]["flagged"] == ["THU"]
    store.append_together_once(_row("2026-07-10", flag("FRI")))
    store.append_together_once(_row("2026-07-13", flag("MON")))
    assert report(date(2026, 7, 19))["together"]["flagged"] == ["FRI", "MON"]


def test_the_weekly_row_carries_the_lines(tmp_path):
    week = R.week_of(DAY)
    args = dict(week=week, txns=[], points=[], audit_rows=[], close_on=lambda d: 100.0,
                holdings=12)
    built = R.build_row(**args, together_rows=[_row("2026-07-09", [])])
    labels = [line.get("label") for line in built["lines"]]
    assert labels[labels.index("Breadth") + 1:labels.index("Breadth") + 3] == \
        ["Moving together", "Moves with the Nifty"]
    assert "together" not in R.build_row(**args, together_rows=[])
    assert "together" not in R.build_row(**args)


def test_the_weekly_scorecard_reads_the_stored_rows(tmp_path, monkeypatch):
    seen = {}

    def fake_build_row(**kw):
        seen.update(kw)
        return {"week": kw["week"].key, "lines": []}
    monkeypatch.setattr(R, "build_row", fake_build_row)
    monkeypatch.setattr("core.portfolio.executable.refresh", lambda *a, **k: [])
    store = _store(tmp_path, [], cash=1.0)
    store.append_together_once(_row("2026-07-09", []))
    R.weekly_scorecard("u", DAY, store=store, close_on=lambda d: 1.0, today=date(2026, 7, 11))
    assert [r["date"] for r in seen["together_rows"]] == ["2026-07-09"]
