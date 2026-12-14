"""PR-019 — what each refusal rule cost: invariant tests.

Every expected figure is worked out by hand in the comments, never read back
from the implementation. The NSE calendar is pinned (no holidays), so the
sessions are the weekdays: Fri 6 Mar 2026, Mon 9 Mar, Tue 10 Mar, ...

Independent invariants:
- an idea refused on five days is one dive, counted once, under the rule that
  refused it first, from that day; refused then bought it counts as bought;
- a held stock and an idea with no deep dive are no refusals;
- the excess runs from the day of the refusal, not from the dive (the band
  refuses an idea that has risen: the rise is not a gain anyone could take);
- under 30 graded ideas a rule reads "too few to judge"; the flag needs 30 on
  both sides and 2 points or more;
- the digest of a real pipeline run names the shelf ideas the candidate list
  left off, with the kind of rule that did it;
- the scorecard carries the block on the month's first Sunday only, and a
  failure in it never stops the scorecard.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta

import pytest

import core.intelligence.rl.nse_calendar as cal
import core.portfolio.pipeline as pipeline
import core.portfolio.results as R
import tests.unit.test_deploy_idle_cash_sa049 as story
from core.audit import idea_lanes as L
from core.config import settings
from core.portfolio import autopilot as ap
from core.portfolio import deployment
from core.portfolio import refusal_cost as RC
from core.portfolio.corp_actions import ActionRecord
from core.portfolio.executable import PanelBar
from tests.unit.test_deploy_idle_cash_sa049 import _pinned  # noqa: F401  (autouse)

FRI, SAT, MON, TUE, WED = (date(2026, 3, 6), date(2026, 3, 7), date(2026, 3, 9),
                           date(2026, 3, 10), date(2026, 3, 11))
THU = date(2026, 3, 12)
FAR = date(2027, 6, 30)


def weekdays(start: date, count: int) -> list[date]:
    out, d = [], start
    while len(out) < count:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def dive(symbol: str, day: date) -> dict:
    return {"row": "dive", "ref": f"dive:{day.isoformat()}|{symbol}", "symbol": symbol,
            "dive_date": day.isoformat()}


def digest(day: date, ideas=(), not_offered=None, holdings=(), generated_at=None) -> dict:
    record = {"ideas": [{"symbol": s, "outcome": o} for s, o in ideas]}
    if not_offered is not None:
        record["not_offered"] = [{"symbol": s, "kind": k, "why": "x"} for s, k in not_offered]
    out = {"date": day.isoformat(), "deployment": record,
           "holdings": [{"symbol": s} for s in holdings]}
    if generated_at:
        out["generated_at"] = generated_at
    return out


# ---------------------------------------------------------------------------
# Which outcome of which dive is counted
# ---------------------------------------------------------------------------

def test_an_idea_refused_on_five_days_counts_once_under_its_first_reason():
    """AAA refused for the band on Mon, Tue and Wed, then "waiting" on Thu:
    one dive, one event, the band, from Monday."""
    days = [MON, TUE, WED, THU]
    reasons = ["band", "band", "band", "waiting"]
    found, counts = RC.events(
        [digest(d, [("AAA", r)]) for d, r in zip(days, reasons)], [dive("AAA", SAT)])
    assert found == [RC.Event("dive:2026-03-07|AAA", "AAA", MON, "band")]
    assert counts == {"no_dive": 0, "unreadable": 0}


def test_refused_then_bought_counts_as_bought_from_the_day_it_was_bought():
    found, _ = RC.events(
        [digest(MON, [("BBB", "band")]), digest(TUE, [("BBB", "band")]),
         digest(WED, [("BBB", "bought")])], [dive("BBB", SAT)])
    assert found == [RC.Event("dive:2026-03-07|BBB", "BBB", WED, "bought")]


def test_a_held_stock_and_an_idea_with_no_dive_are_no_refusals():
    """CCC is in the book (a stale deep dive does not refuse a holding); DDD
    was never deep-dived; "held" and "ledger" outcomes are no refusal."""
    found, counts = RC.events(
        [digest(MON, [("DDD", "band"), ("EEE", "held"), ("EEE", "ledger")],
                not_offered=[("CCC", "stale")], holdings=["CCC", "EEE"])],
        [dive("CCC", SAT), dive("EEE", SAT)])
    assert found == []
    assert counts["no_dive"] == 1               # DDD only


def test_the_dive_is_the_latest_one_made_by_the_run():
    """FFF dived 1 Feb and 7 Mar. Refused on 20 Feb: the 1 Feb dive. Refused
    on Mon 9 Mar: the 7 Mar one. A dive of 14 Mar is later than either run."""
    dives = [dive("FFF", date(2026, 2, 1)), dive("FFF", SAT), dive("FFF", date(2026, 3, 14))]
    found, _ = RC.events([digest(date(2026, 2, 20), [("FFF", "band")])], dives)
    assert [e.ref for e in found] == ["dive:2026-02-01|FFF"]
    found, _ = RC.events([digest(MON, [("FFF", "band")])], dives)
    assert [e.ref for e in found] == ["dive:2026-03-07|FFF"]


def test_a_run_written_after_the_dive_counts_the_dive_though_it_reviews_an_earlier_session():
    """The run of Mon 9 Mar reviews Fri 6 Mar; the dive was made Sat 7 Mar
    (the "close from before the dive" case). Dated by the review day alone it
    would find no dive; the digest's own write time is Mon 9 Mar."""
    row = digest(FRI, not_offered=[("GGG", "before_dive")],
                 generated_at="2026-03-09T11:05:00+00:00")
    found, counts = RC.events([row], [dive("GGG", SAT)])
    assert found == [RC.Event("dive:2026-03-07|GGG", "GGG", FRI, "before_dive")]
    assert counts["no_dive"] == 0
    found, counts = RC.events([digest(FRI, not_offered=[("GGG", "before_dive")])],
                              [dive("GGG", SAT)])
    assert found == [] and counts["no_dive"] == 1


def test_symbols_meet_whatever_suffix_either_side_writes():
    found, _ = RC.events([digest(MON, [("HHH", "band")])], [dive("HHH.NS", SAT)])
    assert found == [RC.Event("dive:2026-03-07|HHH.NS", "HHH.NS", MON, "band")]


def test_the_candidate_lists_own_refusals_count_and_an_unknown_kind_does_not():
    found, _ = RC.events(
        [digest(MON, not_offered=[("III", "verdict"), ("JJJ", "stale"), ("KKK", "mystery"),
                                  ("LLL", "not_an_idea")])],
        [dive(s, SAT) for s in ("III", "JJJ", "KKK", "LLL")])
    assert sorted((e.symbol, e.reason) for e in found) == [("III", "verdict"), ("JJJ", "stale")]


def test_a_digest_with_no_day_is_counted_not_guessed():
    _, counts = RC.events([{"deployment": {"ideas": []}}], [])
    assert counts["unreadable"] == 1


def test_the_record_is_complete_from_the_first_digest_that_names_what_was_left_off():
    assert RC.complete_from([digest(MON), digest(TUE, not_offered=[]),
                             digest(WED, not_offered=[("A", "stale")])]) == "2026-03-10"
    assert RC.complete_from([digest(MON)]) == ""


# ---------------------------------------------------------------------------
# Graded from the refusal day, not from the dive
# ---------------------------------------------------------------------------

@pytest.fixture
def pinned_calendar(monkeypatch):
    monkeypatch.setattr(cal, "_NSE_HOLIDAYS", frozenset())


class Panel:
    def __init__(self, bars: dict, days):
        self.bars, self.days = bars, set(days)

    def __call__(self, symbol, day):
        if day not in self.days:
            return PanelBar(None, None, False)
        hit = self.bars.get((symbol, day))
        return PanelBar(*hit, True) if hit else PanelBar(None, None, True)


class Bench:
    def __init__(self, closes=None, default=1000.0):
        self.closes, self.default = closes or {}, default

    def close_on(self, d):
        return self.closes.get(d, self.default)


def no_actions(symbol):
    return ActionRecord(covers_from="2020-01-01", rows=1)


def risen_panel():
    """AAA is Rs 100 until Wed 11 Mar, opens Rs 118 and closes Rs 120 that
    day (the rise the entry band refused), then trades at Rs 120."""
    days = weekdays(FRI, 220)
    bars = {}
    for d in days:
        bars[("AAA", d)] = (100.0, 100.0) if d < WED else (118.0, 120.0) if d == WED \
            else (120.0, 120.0)
    return Panel(bars, days)


def test_excess_runs_from_the_day_of_the_refusal_not_from_the_dive(pinned_calendar):
    """Dived Sat 7 Mar, refused for the band on Wed 11 Mar after a rise from
    100 to 120. The entry is the open of Thu 12 Mar: Rs 120. At 10 sessions
    (Wed 25 Mar) it closes at Rs 120: 0.0%, and the Nifty (1,000 throughout)
    0.0%, so the excess is 0.0. Graded from the dive (entry Mon 9 Mar at Rs
    100, the 10th session after the dive Fri 20 Mar at Rs 120) it would read
    +20.0, a gain nobody could have taken."""
    prices = L.Prices(panel=risen_panel(), corp_actions=no_actions, bench=Bench(), cap=10)
    event = RC.Event("dive:2026-03-07|AAA", "AAA", WED, "band")
    grades, _ = RC.grade([event], FAR, prices=prices)
    assert grades[("dive:2026-03-07|AAA", 10)] == 0.0
    assert grades[("dive:2026-03-07|AAA", 30)] == 0.0
    assert 20.0 not in grades.values()


def test_an_idea_bought_is_graded_from_the_day_it_was_bought(pinned_calendar):
    """Bought Wed 11 Mar: the same entry, Thu 12 Mar's open of Rs 120. The
    Nifty rises from 1,000 to 1,010 (+1.0%) by Wed 25 Mar; the stock is flat
    (0.0%): excess -1.0. Its entry session's previous close (Wed 11) is the
    Nifty's base, 1,000."""
    bench = Bench({date(2026, 3, 25): 1010.0})
    prices = L.Prices(panel=risen_panel(), corp_actions=no_actions, bench=bench, cap=10)
    grades, _ = RC.grade([RC.Event("dive:2026-03-07|AAA", "AAA", WED, "bought")], FAR,
                         prices=prices)
    assert grades[("dive:2026-03-07|AAA", 10)] == -1.0


def test_a_horizon_not_yet_matured_is_not_graded(pinned_calendar):
    """Refused Wed 11 Mar; asked on Fri 20 Mar, only 6 sessions later."""
    prices = L.Prices(panel=risen_panel(), corp_actions=no_actions, bench=Bench(), cap=10)
    grades, _ = RC.grade([RC.Event("dive:2026-03-07|AAA", "AAA", WED, "band")],
                         date(2026, 3, 20), prices=prices)
    assert grades == {}


# ---------------------------------------------------------------------------
# The block: n, too few to judge, the flag
# ---------------------------------------------------------------------------

def many(reason: str, n: int, excess: float, horizon: int = 30, tag: str = ""):
    found = [RC.Event(f"dive:2026-03-07|{reason}{tag}{k}", f"{reason}{tag}{k}", MON, reason)
             for k in range(n)]
    return found, {(e.ref, horizon): excess for e in found}


def two(refused_n, refused_excess, bought_n, bought_excess):
    a, ga = many("band", refused_n, refused_excess)
    b, gb = many("bought", bought_n, bought_excess)
    return a + b, {**ga, **gb}


def test_a_rule_with_30_ideas_each_side_and_a_two_point_gap_is_costing_money():
    """30 refused at +3.0 against 30 bought at +1.0: a gap of exactly 2.0."""
    found, grades = two(30, 3.0, 30, 1.0)
    blk = RC.block(found, grades, on=FAR)
    flag = blk["costing_money"]
    assert [f["reason"] for f in flag] == ["band"]
    assert (flag[0]["n"], flag[0]["bought_n"]) == (30, 30)
    assert "Entry band: 30 ideas refused, then beat the Nifty by 3.0 points at 30 sessions" \
        in flag[0]["example"]
    assert "the 30 bought beat the Nifty by 1.0 points" in flag[0]["example"]
    assert "A decision for you; nothing has changed." in flag[0]["example"]
    assert blk["horizons"]["30"]["reasons"]["band"]["costing_money"] is True


@pytest.mark.parametrize("refused_n, refused, bought_n, bought", [
    (29, 3.0, 30, 1.0),       # one idea short on the refused side
    (30, 3.0, 29, 1.0),       # one idea short on the bought side
    (30, 2.99, 30, 1.0),      # a gap of 1.99
    (30, -1.0, 30, 1.0),      # the refusal saved money
])
def test_no_flag_short_of_30_each_or_2_points(refused_n, refused, bought_n, bought):
    found, grades = two(refused_n, refused, bought_n, bought)
    blk = RC.block(found, grades, on=FAR)
    assert blk["costing_money"] == []
    assert blk["horizons"]["30"]["reasons"]["band"]["costing_money"] is False


def test_under_30_reads_too_few_to_judge_and_keeps_its_figures_with_their_n():
    found, grades = two(14, 3.1, 22, 1.2)
    at = RC.block(found, grades, on=FAR)["horizons"]["30"]
    band = at["reasons"]["band"]
    assert (band["n"], band["mean_excess_pct"], band["judge"]) == (14, 3.1, "too few to judge")
    assert (at["bought"]["n"], at["bought"]["mean_excess_pct"]) == (22, 1.2)
    assert band["refused"] == 14
    assert RC.block(*two(30, 3.0, 30, 1.0), on=FAR)["horizons"]["30"]["reasons"]["band"][
        "judge"] == ""


def test_the_flag_reads_30_sessions_only_and_refused_ungraded_are_counted():
    """At 10 sessions the same gap is no flag; 5 refused, 3 graded: n 3,
    refused 5."""
    found, grades = two(30, 3.0, 30, 1.0)
    ten = {(ref, 10): v for (ref, _h), v in grades.items()}
    blk = RC.block(found, ten, on=FAR)
    assert blk["costing_money"] == []
    assert blk["horizons"]["10"]["reasons"]["band"]["costing_money"] is False
    some, g = many("price", 5, 1.0)
    row = RC.block(some, {k: v for k, v in g.items() if k[0].endswith(("0", "1", "2"))},
                   on=FAR)["horizons"]["30"]["reasons"]["price"]
    assert (row["n"], row["refused"]) == (3, 5)


def test_the_line_names_each_rule_with_its_n_and_what_it_cannot_judge():
    found, grades = two(14, 3.1, 22, 1.2)
    text = RC.line_text(RC.block(found, grades, on=FAR))
    assert "bought: +1.2 points (n 22) (too few to judge)" in text
    assert "entry band: +3.1 points (n 14) (too few to judge)" in text
    assert "Costing money" not in text
    flagged = RC.line_text(RC.block(*two(30, 3.0, 30, 1.0), on=FAR))
    assert "Costing money: Entry band: 30 ideas refused" in flagged


# ---------------------------------------------------------------------------
# The whole path: digests and dives in, a block out
# ---------------------------------------------------------------------------

def test_scorecard_block_end_to_end_on_prices(pinned_calendar):
    """AAA (dived Sat 7 Mar) is refused for the band on Wed 11 Mar; no other
    idea. The block holds one refused dive, graded at 0.0 at both horizons
    (see above); nothing was bought, so the bought group is empty."""
    blk = RC.scorecard_block([digest(WED, [("AAA", "band")])], [dive("AAA", SAT)], on=FAR,
                             panel=risen_panel(), corp_actions=no_actions,
                             close_on=Bench().close_on)
    assert blk["dives"] == {"bought": 0, "refused": 1}
    band = blk["horizons"]["10"]["reasons"]["band"]
    assert (band["n"], band["mean_excess_pct"], band["refused"]) == (1, 0.0, 1)
    assert blk["horizons"]["10"]["bought"]["n"] == 0
    assert blk["complete_from"] == ""


def test_no_idea_in_any_digest_is_no_block():
    assert RC.scorecard_block([digest(MON)], [], on=FAR, panel=None, corp_actions=None,
                              close_on=None) is None


# ---------------------------------------------------------------------------
# The record: the pipeline's digest names what the candidate list left off
# ---------------------------------------------------------------------------

def test_with_not_offered_adds_only_ideas_with_a_kind_that_the_record_does_not_name():
    record = {"ideas": [{"symbol": "AAA", "outcome": "band"}], "bought": []}
    out = deployment.with_not_offered(
        record, {"AAA": "stale", "BBB": "verdict", "NIFTYBEES": "not_an_idea"},
        {"AAA": "old", "BBB": "not a BUY", "NIFTYBEES": "fund"})
    assert out["not_offered"] == [{"symbol": "BBB", "kind": "verdict", "why": "not a BUY"}]
    assert "not_offered" not in record                       # the input is not changed
    assert deployment.with_not_offered(None, {"BBB": "verdict"}, {}) is None
    assert deployment.with_not_offered(record, {}, {}) == {**record, "not_offered": []}


def test_the_real_pipelines_digest_names_each_idea_the_candidate_list_left_off(
        tmp_path, monkeypatch):
    """Through the real daily pipeline (Mon 13 Jul 2026): I00 is offered and
    bought; NEU's deep dive rates it NEUTRAL (not a BUY); OLD was dived on 1
    May, 73 days before (over the 30 a deep dive may be). The digest's idle-cash
    record names NEU as "verdict" and OLD as "stale", and I00 as bought."""
    monkeypatch.setattr(ap, "_today_ist", lambda: story.D)
    ideas = story._ideas_at_1000(1) + [
        story._idea("NEU", 1000.0, sector="steel", verdict="NEUTRAL", model_verdict="NEUTRAL"),
        story._idea("OLD", 1000.0, sector="auto", dived="2026-05-01")]
    store, _ = story._pipeline_world(tmp_path, monkeypatch, [], 5_000_000.0, ideas,
                                     {i.symbol: 1000.0 for i in ideas})
    pipeline.run_post_review_pipeline(story.D)
    record = store.load_latest_digest()["deployment"]
    assert record["bought"] == ["I00"]
    assert sorted((o["symbol"], o["kind"]) for o in record["not_offered"]) == [
        ("NEU", "verdict"), ("OLD", "stale")]
    assert all(o["why"] for o in record["not_offered"])
    # And the report reads it back: both are refusals of their dives.
    found, _ = RC.events(
        [store.load_latest_digest()],
        [dive("NEU", date(2026, 7, 11)), dive("OLD", date(2026, 5, 1)),
         dive("I00", date(2026, 7, 11))])
    assert sorted((e.symbol, e.reason) for e in found) == [
        ("I00", "bought"), ("NEU", "verdict"), ("OLD", "stale")]


def test_the_store_reads_every_digest_oldest_first_and_skips_a_broken_one(tmp_path, caplog):
    from core.portfolio.store import PortfolioStore
    store = PortfolioStore(user_id="u", base_dir=str(tmp_path))
    store.save_digest({"date": "2026-03-10"})
    store.save_digest({"date": "2026-03-09"})
    (store._dir / "digests" / "2026-03-11.json").write_text("{not json", encoding="utf-8")
    with caplog.at_level(logging.ERROR):
        assert [d["date"] for d in store.load_digests()] == ["2026-03-09", "2026-03-10"]
    assert "failed to read digest" in caplog.text


# ---------------------------------------------------------------------------
# The scorecard: monthly, never fatal
# ---------------------------------------------------------------------------

def _build(day: date, fn):
    return R.build_row(week=R.week_of(day), txns=[], points=[], audit_rows=[],
                       close_on=lambda d: 100.0, holdings=None, refusal_cost=fn)


def test_the_scorecard_carries_the_block_on_the_months_first_sunday_only():
    """Sun 3 Jan 2027 is the month's first Sunday; Sun 10 Jan is not."""
    asked = []

    def fn(on):
        asked.append(on)
        return {"as_of": on.isoformat(), "min_n": 30, "complete_from": "2026-12-01",
                "horizons": {"30": {"bought": {"n": 2, "mean_excess_pct": 1.0},
                                    "reasons": {}}}, "costing_money": []}
    first = _build(date(2027, 1, 3), fn)
    assert asked == [date(2027, 1, 3)]
    assert first["refusal_cost"]["as_of"] == "2027-01-03"
    line = next(x for x in first["lines"] if x.get("label") == "What the refusals cost")
    assert line["text"].startswith("At 30 sessions, against the Nifty, from the day of the refusal")
    later = _build(date(2027, 1, 10), fn)
    assert asked == [date(2027, 1, 3)]
    assert "refusal_cost" not in later
    assert not any(x.get("label") == "What the refusals cost" for x in later["lines"])


def test_a_failure_in_the_block_leaves_the_scorecard_whole_and_is_logged(caplog):
    def broken(on):
        raise OSError("panel unreadable")
    with caplog.at_level(logging.WARNING):
        row = _build(date(2027, 1, 3), broken)
    assert "refusal_cost" not in row and row["week"]
    assert "refusal cost not worked out" in caplog.text and "panel unreadable" in caplog.text
    assert "refusal_cost" not in _build(date(2027, 1, 3), lambda on: None)


def test_the_weekly_scorecard_hands_the_blocks_reader_this_portfolios_digests(
        tmp_path, monkeypatch):
    """Through `weekly_scorecard` on Sun 3 Jan 2027: the reader receives the
    portfolio's own digests and the dives on file, and its answer is stored."""
    from core.portfolio.store import PortfolioStore
    seen = {}
    store = PortfolioStore(user_id="someone", base_dir=str(tmp_path / "u"))
    store.save_digest({"date": "2026-12-30", "marker": "own"})
    monkeypatch.setattr("core.portfolio.executable.refresh", lambda *a, **k: [])

    def fake_block(digests, dive_rows, **kw):
        seen["digests"], seen["on"] = list(digests), kw["on"]
        return {"as_of": kw["on"].isoformat(), "min_n": 30, "complete_from": "",
                "horizons": {}, "costing_money": []}
    monkeypatch.setattr(RC, "scorecard_block", fake_block)
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path / "disc"))
    row = R.weekly_scorecard("someone", date(2027, 1, 3), store=store,
                             close_on=lambda d: 100.0, today=date(2027, 1, 3),
                             stock_close_on=lambda *a: 100.0, stock_quote_on=lambda *a: None,
                             corp_actions=lambda s: None, stock_series_on=lambda *a: None,
                             panel_on=lambda *a: None)
    assert [d.get("marker") for d in seen["digests"]] == ["own"]
    assert seen["on"] == date(2027, 1, 3)
    assert row["refusal_cost"]["as_of"] == "2027-01-03"


# ---------------------------------------------------------------------------
# The Opus check's findings (14 Dec): each test fails without its fix
# ---------------------------------------------------------------------------

def test_a_stock_held_going_into_the_run_is_given_no_refusal_kind():
    """Finding 1. HELD is in the book at the start of the run (the shelf idea's
    deep dive is 73 days old, so the rule would refuse a new buy); NEW is not.
    Only NEW gets a kind: if HELD is sold today it must not read as a refusal
    afterwards, when the digest's holdings no longer name it."""
    from types import SimpleNamespace
    from core.discovery.candidates import buy_candidates
    held = story._idea("HELD", 100.0, dived="2026-05-01")
    new = story._idea("NEWB", 100.0, dived="2026-05-01")
    portfolio = SimpleNamespace(holdings=[SimpleNamespace(symbol="HELD")], watchlist=[])
    kinds: dict = {}
    _out, excluded = buy_candidates(portfolio, story.D, [held, new], managed={}, kinds=kinds)
    assert kinds == {"NEWB": "stale"}


def test_kinds_never_change_what_the_candidate_list_returns():
    """The report only watches: with and without `kinds` the same ideas are
    offered and the same reasons given."""
    from types import SimpleNamespace
    from core.discovery.candidates import buy_candidates
    ideas = [story._idea("OLDA", 100.0, dived="2026-05-01"),
             story._idea("NEUA", 100.0, verdict="NEUTRAL", model_verdict="NEUTRAL"),
             story._idea("GOOD", 100.0)]
    portfolio = SimpleNamespace(holdings=[], watchlist=[])
    plain = buy_candidates(portfolio, story.D, ideas, managed={})
    kinds: dict = {}
    seen = buy_candidates(portfolio, story.D, ideas, managed={}, kinds=kinds)
    assert [i.symbol for i in plain[0]] == [i.symbol for i in seen[0]] == ["GOOD"]
    assert plain[1] == seen[1]
    assert kinds == {"OLDA": "stale", "NEUA": "verdict"}


def switch_buy(symbol: str, day: date) -> dict:
    return {"symbol": symbol, "side": "BUY", "verdict": "SWITCH", "date": day.isoformat()}


def test_a_switch_buy_in_the_digests_trades_counts_as_bought():
    """Finding 2. SWITCH buys are in the digest's trades, not in the idle-cash
    record: refused on Mon, bought by a switch on Tue, it is a bought idea."""
    tue = digest(TUE)
    tue["trades"] = [switch_buy("SWI", TUE),
                     {"symbol": "SWI", "side": "SELL", "verdict": "SWITCH"}]
    found, _ = RC.events([digest(MON, [("SWI", "band")]), tue], [dive("SWI", SAT)])
    assert found == [RC.Event("dive:2026-03-07|SWI", "SWI", TUE, "bought")]


def test_a_sell_or_a_non_idea_buy_in_trades_is_not_a_bought_idea():
    """A SELL, or a BUY that is not a SWITCH or a DEPLOY (a top-up ADD of a
    holding), must not turn a refusal into a purchase."""
    tue = digest(TUE)
    tue["trades"] = [{"symbol": "SWI", "side": "SELL", "verdict": "SWITCH"},
                     {"symbol": "SWI", "side": "BUY", "verdict": "ADD"}]
    found, _ = RC.events([digest(MON, [("SWI", "band")]), tue], [dive("SWI", SAT)])
    assert [(e.symbol, e.reason) for e in found] == [("SWI", "band")]


def test_the_blocks_counts_reconcile_with_the_digests_counts():
    """Finding 3 (the card's test). Three days of digests: the idle-cash record
    names 4 distinct dives refused and 1 bought; the block must say exactly
    that, each dive once, whatever the number of days it was refused."""
    days = [digest(MON, [("AAA", "band"), ("BBB", "gate"), ("CCC", "band")]),
            digest(TUE, [("AAA", "band"), ("BBB", "gate"), ("CCC", "bought"),
                         ("DDD", "size")]),
            digest(WED, [("AAA", "band"), ("EEE", "waiting")])]
    dives = [dive(s, SAT) for s in "AAA BBB CCC DDD EEE".split()]
    found, counts = RC.events(days, dives)
    blk = RC.block(found, {}, on=FAR, no_dive=counts["no_dive"])
    named = {s for d in days for s, _o in [(i["symbol"], i["outcome"])
                                           for i in d["deployment"]["ideas"]]}
    assert len(named) == 5
    assert blk["dives"] == {"bought": 1, "refused": 4}
    assert blk["dives"]["bought"] + blk["dives"]["refused"] == len(named)
    reasons = blk["horizons"]["30"]["reasons"]
    assert {k: v["refused"] for k, v in reasons.items()} == {
        "band": 1, "gate": 1, "size": 1, "waiting": 1}


def test_a_digest_dated_after_the_scorecards_week_is_not_read(pinned_calendar):
    """Finding 4: "facts after the week are ignored". The 3 Jan 2027 row must
    not count a refusal made in the run of 4 Jan."""
    sunday = date(2027, 1, 3)
    blk = RC.scorecard_block([digest(date(2027, 1, 4), [("AAA", "band")])],
                             [dive("AAA", date(2026, 12, 28))], on=sunday,
                             panel=risen_panel(), corp_actions=no_actions,
                             close_on=Bench().close_on)
    assert blk is None
    blk = RC.scorecard_block([digest(date(2027, 1, 4), [("AAA", "band")]),
                              digest(date(2027, 1, 1), [("BBB", "band")])],
                             [dive("AAA", date(2026, 12, 28)), dive("BBB", date(2026, 12, 28))],
                             on=sunday, panel=risen_panel(), corp_actions=no_actions,
                             close_on=Bench().close_on)
    assert blk["dives"] == {"bought": 0, "refused": 1}


def test_a_gap_of_exactly_two_points_is_a_flag_whatever_the_float_says():
    """Finding 6: 3.3 - 1.3 is 1.9999999999999998 in floating point."""
    found, grades = two(30, 3.3, 30, 1.3)
    blk = RC.block(found, grades, on=FAR)
    assert [f["reason"] for f in blk["costing_money"]] == ["band"]


def test_a_watchlist_idea_does_not_borrow_an_old_dive_of_the_same_stock():
    """Finding 7: the watchlist's idea has no deep dive of its own; an old dive
    of the same stock must not be graded for it. Counted as no_dive."""
    row = digest(MON, [])
    row["deployment"]["ideas"] = [{"symbol": "WLX", "outcome": "band", "source": "watchlist"}]
    found, counts = RC.events([row], [dive("WLX", date(2026, 1, 5))])
    assert found == [] and counts["no_dive"] == 1


def test_a_record_that_left_nothing_off_still_says_so():
    """Finding 9: `not_offered: []` marks the day complete; leaving the key out
    would make `complete_from` read as late as the first day something was
    refused."""
    record = {"ideas": [], "bought": []}
    assert deployment.with_not_offered(record, {}, {})["not_offered"] == []
    assert RC.complete_from([{"date": "2026-03-09", "deployment": {"ideas": [],
                                                                     "not_offered": []}}]) \
        == "2026-03-09"


# ---------------------------------------------------------------------------
# The second Opus check (14 Dec)
# ---------------------------------------------------------------------------

def test_switch_buys_of_days_with_no_idle_cash_record_are_not_in_the_bought_group():
    """Purchases are read only from digests that carry a deployment record, so
    the bought group covers the same weeks as the refusals: a SWITCH buy of
    5 Oct (no record then) must not sit beside refusals of 15 Dec."""
    old = {"date": "2026-10-05", "holdings": [], "trades": [switch_buy("OLDSW", MON)]}
    new = digest(date(2026, 12, 15), [("NEWX", "band")])
    found, counts = RC.events([old, new], [dive("OLDSW", date(2026, 10, 1)),
                                           dive("NEWX", date(2026, 12, 1))])
    assert [(e.symbol, e.reason) for e in found] == [("NEWX", "band")]
    assert counts["no_dive"] == 0


def test_a_holding_sold_in_the_run_is_no_refusal_whatever_the_deployment_check_says():
    """The deployment check runs after the sell and may record ("HELD", "sold")
    for a stock that was in the book when the run began. A SELL of it in the
    same digest's trades means it was held: no refusal."""
    row = digest(MON, [("HELD", "sold"), ("OTHR", "sold")])
    row["trades"] = [{"symbol": "HELD", "side": "SELL", "verdict": "EXIT"}]
    found, _ = RC.events([row], [dive("HELD", SAT), dive("OTHR", SAT)])
    assert [(e.symbol, e.reason) for e in found] == [("OTHR", "sold")]


def test_with_not_offered_survives_a_record_whose_ideas_is_null():
    assert deployment.with_not_offered({"ideas": None}, {"BBB": "verdict"}, {})[
        "not_offered"][0]["symbol"] == "BBB"


def test_every_kind_and_every_deployment_outcome_word_has_a_reason():
    from core.discovery.candidates import REFUSAL_KINDS
    for word in deployment.OUTCOME_WORDS:
        assert word in RC.REASONS or word in ("held", "ledger"), word
    for kind in REFUSAL_KINDS:
        assert kind in RC.REASONS or kind == "not_an_idea", kind


def test_each_refusal_kind_is_written_for_the_rule_that_refused_the_idea():
    """One idea per rule, each refused by exactly one of them: the kind names
    that rule (the sold and not-a-BUY ones take the sales ledger and verdict
    readers; the others the idea's own fields)."""
    from types import SimpleNamespace
    from core.discovery.candidates import buy_candidates
    ideas = [story._idea("OLDK", 100.0, dived="2026-05-01"),
             story._idea("NEUK", 100.0, verdict="NEUTRAL", model_verdict="NEUTRAL"),
             story._idea("GENK", 100.0, sector="generic"),
             story._idea("LATE", 100.0, dived=story.D.isoformat()),
             story._idea("OKAY", 100.0)]
    portfolio = SimpleNamespace(holdings=[], watchlist=[])
    kinds: dict = {}
    out, excluded = buy_candidates(portfolio, story.D, ideas, managed={}, kinds=kinds)
    assert kinds == {"OLDK": "stale", "NEUK": "verdict", "GENK": "sector_unnamed",
                     "LATE": "before_dive"}
    assert [i.symbol for i in out] == ["OKAY"] and set(excluded) == set(kinds)


def test_the_held_set_is_one_digests_own_not_carried_to_the_next_day():
    """X is sold in the run of Mon (the check says "sold"): no refusal. On Tue
    the candidate list refuses its buy-back as "sold": a real refusal, from Tue."""
    mon = digest(MON, [("XXX", "sold")])
    mon["trades"] = [{"symbol": "XXX", "side": "SELL", "verdict": "EXIT"}]
    tue = digest(TUE, not_offered=[("XXX", "sold")])
    found, _ = RC.events([mon, tue], [dive("XXX", SAT)])
    assert [(e.symbol, e.reason, e.day) for e in found] == [("XXX", "sold", TUE)]


def test_sold_and_other_company_kinds_are_written_for_those_rules():
    """The two kinds the ideas above cannot reach: a stock sold since its idea
    was decided, and an analysis filed under another company's name."""
    from types import SimpleNamespace
    from core.discovery import candidates as C
    from core.discovery.candidates import buy_candidates
    ideas = [story._idea("SOLD", 100.0), story._idea("WRNG", 100.0), story._idea("OKAY", 100.0)]
    sales = SimpleNamespace(wait=lambda i: "sold on 2026-07-01" if i.symbol == "SOLD" else "")
    wrong = lambda i: "analysis is of another company" if i.symbol == "WRNG" else ""  # noqa: E731
    orig = C.analysis_of_other
    C.analysis_of_other = wrong
    try:
        kinds: dict = {}
        out, _ = buy_candidates(SimpleNamespace(holdings=[], watchlist=[]), story.D, ideas,
                                managed={}, sales=sales, kinds=kinds)
    finally:
        C.analysis_of_other = orig
    assert kinds == {"SOLD": "sold", "WRNG": "other_company"}
    assert [i.symbol for i in out] == ["OKAY"]
