"""LEARN-1: the written reasons of a sale or a BUY dive are judged against what
happened after, never against the price (core/audit/reasons.py)."""
from __future__ import annotations

import json
from datetime import date

import pytest

import core.audit.reasons as reasons
import services.scheduler.python.scheduler as sch
from backend.shared.schemas.audit import AuditOutcome
from backend.shared.schemas.cases import InvestmentCase, Pillar
from backend.shared.schemas.events import CompanyEvent
from backend.shared.schemas.portfolio import TransactionRecord
from core.audit import size_yard
from core.audit.store import AuditOutcomeStore, SizeGradeStore
from core.discovery.dive_record import DiveRecord
from core.portfolio.cases import CaseStore
from core.portfolio.store import PortfolioStore

USER = "primary"
BUY_DAY, SALE_DAY = "2026-09-01", "2026-10-06"
TONIGHT = date(2026, 10, 20)


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setattr(reasons, "enabled", lambda: True)
    monkeypatch.setattr(size_yard, "members",
                        lambda on, **kw: {"lists": {}, "fetched_on": on.isoformat()})
    monkeypatch.setattr(size_yard, "closes", lambda needed, **kw: {
        name: {d.isoformat(): 100.0 + (10.0 if d.month == 10 else 0.0) for d in days}
        for name, days in needed.items()})


class Bench:
    def close_on(self, day):
        return 200.0 if day.month == 9 else 210.0       # NIFTY +5%


def _txn(side, day, qty, price, after, **kw):
    return TransactionRecord(
        txn_id=f"{side}-{day}", date=day, ts=f"{day}T10:00:00+00:00", user_id=USER,
        symbol="ABC", side=side, qty=qty, price=price, value=qty * price, cash_before=0,
        cash_after=0, holding_qty_after=after, **kw)


def _event(id_, day, what, materiality="high"):
    return CompanyEvent(
        id=id_, symbol="ABC", what=what, category="order", direction="negative",
        materiality=materiality, source="news", published_at=f"{day}T11:00:00+05:30",
        fetched_at=f"{day}T12:00:00+05:30")


EVENTS = [
    _event("before", "2026-08-20", "ABC won an order last month."),
    _event("after", "2026-09-15", "ABC said the large order was cancelled."),
    _event("price", "2026-09-20", "ABC shares fell sharply after the news."),
    _event("small", "2026-09-21", "ABC changed its registrar.", "low"),
    _event("late", "2026-10-09", "ABC announced a new order after the sale."),
]
RESULTS: list[dict] = []


def _read(symbol):
    return [], EVENTS, RESULTS


def _setup(tmp_path, *, pillars=("The order book will grow", "Margins will hold"),
           cost=500.0, price=437.5):
    store = PortfolioStore(USER, base_dir=str(tmp_path))
    store.append_transaction(_txn("BUY", BUY_DAY, 10, cost, 10))
    store.append_transaction(_txn("SELL", SALE_DAY, 10, price, 0, cost_basis=cost,
                                  pnl_pct=round((price / cost - 1) * 100, 2),
                                  advice_id="adv-1"))
    if pillars:
        case = InvestmentCase(
            symbol="ABC", user_id=USER, opened_on=BUY_DAY, entry_price=cost,
            pillars=[Pillar(claim=c) for c in pillars], written="at_purchase",
            author="model", buy_path="deploy", created_at=f"{BUY_DAY}T16:00:00+05:30",
            as_of=f"{BUY_DAY}T15:30:00+05:30")
        assert CaseStore(USER, base_dir=str(tmp_path)).append(case)
    return store


class Judge:
    def __init__(self, answer=None):
        self.prompts = []
        self.answer = answer if answer is not None else {"reasons": [
            {"n": 1, "status": "failed", "fact": "F1", "why": "the order was cancelled",
             "kind": "order_book"},
            {"n": 2, "status": "held", "fact": "F9", "why": "no such fact", "kind": "results"}]}

    def __call__(self, system, user):
        self.prompts.append(user)
        return self.answer if isinstance(self.answer, str) else json.dumps(self.answer)


def _run(tmp_path, judge, **kw):
    return reasons.judge_due(kw.pop("on", TONIGHT), USER, base_dir=str(tmp_path),
                             discovery_dir=str(tmp_path / "discovery"), call=judge,
                             read=kw.pop("read", _read), bench=Bench(), **kw)


def _rows(tmp_path):
    return reasons.load(tmp_path / USER)


def test_a_sale_with_a_case_gives_one_row(tmp_path):
    _setup(tmp_path)
    judge = Judge()
    assert _run(tmp_path, judge)["judged"] == 1
    [row] = _rows(tmp_path)
    assert (row["key"], row["symbol"], row["start_on"], row["end_on"]) == (
        f"sale:SELL-{SALE_DAY}", "ABC", BUY_DAY, SALE_DAY)
    assert row["written_in"] == "case" and row["advice_id"] == "adv-1"
    # -12.5% = NIFTY +5, the size index +5 beyond it (its +10), the stock -22.5
    assert (row["return_pct"], row["market_pct"], row["size_pct"], row["stock_pct"]) == (
        -12.5, 5.0, 5.0, -22.5)
    first, second = row["reasons"]
    assert (first["status"], first["fact"], first["fact_date"], first["kind"]) == (
        "failed", "F1", "2026-09-15", "order_book")
    assert (row["verdict"], row["box"], row["gained"]) == ("wrong", "wrong_lost", False)
    assert row["versions"]["model"] and row["judged_at"]


def test_the_judge_is_never_told_the_price_or_the_result(tmp_path):
    _setup(tmp_path)
    judge = Judge()
    _run(tmp_path, judge)
    [prompt] = judge.prompts
    for figure in ("500", "437.5", "437", "12.5", "profit", "loss", "sold", "shares fell"):
        assert figure not in prompt
    # only what was published after the buy and up to the sale
    assert "order was cancelled" in prompt
    for absent in ("last month", "registrar", "after the sale"):
        assert absent not in prompt


def test_a_reason_without_a_dated_fact_reads_cannot_tell(tmp_path):
    _setup(tmp_path)
    _run(tmp_path, Judge())
    second = _rows(tmp_path)[0]["reasons"][1]      # "held" on a fact it was not given
    assert (second["status"], second["fact"], second["why"]) == ("cannot_tell", "", "")


def test_with_no_fact_since_the_buy_no_model_is_asked(tmp_path):
    _setup(tmp_path)
    judge = Judge()
    _run(tmp_path, judge, read=lambda s: ([], [], []))
    assert judge.prompts == []
    row = _rows(tmp_path)[0]
    assert {r["status"] for r in row["reasons"]} == {"cannot_tell"} and row["box"] == ""


def test_the_same_sale_is_judged_once_and_nothing_else_changes(tmp_path):
    _setup(tmp_path)
    ledger = tmp_path / USER / "transactions.jsonl"
    cases = tmp_path / USER / "cases" / "ABC.jsonl"
    before = ledger.read_bytes(), cases.read_bytes()
    judge = Judge()
    _run(tmp_path, judge)
    assert _run(tmp_path, judge)["judged"] == 0
    assert len(judge.prompts) == 1 and len(_rows(tmp_path)) == 1
    assert (ledger.read_bytes(), cases.read_bytes()) == before


def test_an_unreadable_answer_writes_nothing_and_is_tried_again(tmp_path):
    _setup(tmp_path)
    assert _run(tmp_path, Judge("sorry, I cannot"))["failed"] == 1
    assert _rows(tmp_path) == []
    assert _run(tmp_path, Judge())["judged"] == 1


def test_a_hand_added_holding_uses_its_case_day(tmp_path):
    store = PortfolioStore(USER, base_dir=str(tmp_path))
    store.append_transaction(_txn("SELL", SALE_DAY, 10, 550, 0, cost_basis=500.0, pnl_pct=10.0))
    case = InvestmentCase(
        symbol="ABC", user_id=USER, opened_on=BUY_DAY, entry_price=500,
        pillars=[Pillar(claim="Margins will hold")], written="after_purchase",
        author="model", buy_path="manual", created_at=f"{BUY_DAY}T16:00:00+05:30",
        as_of=f"{BUY_DAY}T15:30:00+05:30")
    CaseStore(USER, base_dir=str(tmp_path)).append(case)
    _run(tmp_path, Judge({"reasons": [
        {"n": 1, "status": "held", "fact": "F1", "kind": "results", "why": "x"}]}))
    row = _rows(tmp_path)[0]
    assert (row["start_on"], row["box"]) == (BUY_DAY, "right_gained")
    # written after the buy: not the reason the money went in for, and says so
    assert row["written_in"] == "case_after_buy"


def test_without_a_case_the_reasons_are_the_drivers_of_the_analysis(tmp_path):
    _setup(tmp_path, pillars=())
    record = {"ticker": "ABC", "run_at": "2026-08-31T09:00:00",
              "conviction_drivers": json.dumps(["A new plant opens this year"]),
              "report_json": json.dumps({"decision_gate": {"status": "actionable"}})}
    judge = Judge()
    _run(tmp_path, judge, read=lambda s: ([record], EVENTS, RESULTS))
    assert "1. A new plant opens this year" in judge.prompts[0]
    assert _rows(tmp_path)[0]["written_in"] == "analysis"


def test_the_parked_index_fund_is_no_stock_sale():
    from core.portfolio.parking import PARK_SYMBOL
    sale = _txn("SELL", SALE_DAY, 1, 10, 0).model_copy(update={"symbol": PARK_SYMBOL})
    assert reasons.sales([sale]) == []


def _outcome(symbol, verdict, conviction, horizon=30, **kw):
    return AuditOutcome(
        ref=f"dive:{BUY_DAY}|{symbol}", lane="dive", user_id=USER, symbol=symbol,
        verdict=verdict, conviction=conviction, issued_on=BUY_DAY, horizon_td=horizon,
        graded_on=SALE_DAY, entry_close=100, exit_close=108, return_pct=8.0, bench_pct=5.0,
        excess_pct=3.0, correct=True, bench_entry=200, bench_exit=210,
        graded_at=f"{SALE_DAY}T20:00:00", **kw)


def test_a_buy_dive_is_judged_at_30_sessions_and_only_then(tmp_path):
    store = AuditOutcomeStore(user_id=USER, base_dir=str(tmp_path))
    for row in (_outcome("ABC", "BUY", 0.9),
                _outcome("ABC", "BUY", 0.9, horizon=10),
                _outcome("XYZ", "HOLD", 0.9)):
        store.append(row)
    SizeGradeStore(store.path.parent).append(
        {"ref": f"dive:{BUY_DAY}|ABC", "horizon_td": 30, "index": "NIFTY SMALLCAP 250",
         "lane": "dive", "index_pct": 7.0, "size_excess_pct": 1.0})
    dive = DiveRecord(str(tmp_path / "discovery"))
    dive.path.parent.mkdir(parents=True)
    dive.path.write_text(json.dumps({"row": "dive", "ref": f"dive:{BUY_DAY}|ABC",
                                     "symbol": "ABC", "source_run_id": "run-7"}) + "\n")
    record = {"ticker": "ABC", "run_at": "2026-09-01T09:00:00",
              "conviction_drivers": json.dumps(["The order book will grow"]),
              "report_json": json.dumps({"decision_gate": {"status": "actionable",
                                                           "run_id": "run-7"}})}
    newer = {**record, "run_at": "2026-09-01T20:00:00",
             "conviction_drivers": json.dumps(["Another analysis"]),
             "report_json": json.dumps({"decision_gate": {"status": "actionable",
                                                          "run_id": "run-8"}})}
    judge = Judge()
    summary = _run(tmp_path, judge, read=lambda s: ([newer, record], EVENTS, RESULTS))
    assert summary["judged"] == 1 and len(judge.prompts) == 1
    assert "order book will grow" in judge.prompts[0] and "Another" not in judge.prompts[0]
    [row] = _rows(tmp_path)
    assert (row["key"], row["kind"], row["source_run_id"]) == (
        f"dive:dive:{BUY_DAY}|ABC", "dive", "run-7")
    assert (row["market_pct"], row["size_pct"], row["stock_pct"], row["box"]) == (
        5.0, 2.0, 1.0, "wrong_gained")


def test_the_night_takes_at_most_the_cap(tmp_path, monkeypatch):
    store = _setup(tmp_path)
    store.append_transaction(_txn("BUY", "2026-10-07", 10, 400, 10))
    store.append_transaction(_txn("SELL", "2026-10-08", 10, 420, 0, cost_basis=400.0,
                                  pnl_pct=5.0))
    monkeypatch.setattr(reasons, "cfg", lambda key, fallback=None:
                        1 if key == "audit.reasons_max_per_night" else fallback)
    summary = _run(tmp_path, Judge())
    assert (summary["judged"], summary["left"]) == (1, 1)
    assert _rows(tmp_path)[0]["end_on"] == SALE_DAY          # the oldest first


def test_a_subject_that_fails_takes_none_of_the_nights_places(tmp_path, monkeypatch):
    """The oldest sale's answer is unreadable every night: with two places, the
    two newer sales are both judged."""
    store = _setup(tmp_path)
    for buy, sell in (("2026-10-07", "2026-10-08"), ("2026-10-12", "2026-10-13")):
        store.append_transaction(_txn("BUY", buy, 10, 400, 10))
        store.append_transaction(_txn("SELL", sell, 10, 420, 0, cost_basis=400.0, pnl_pct=5.0))
    monkeypatch.setattr(reasons, "cfg", lambda key, fallback=None:
                        2 if key == "audit.reasons_max_per_night" else fallback)
    events = [_event("after", "2026-09-15", "ABC said the large order was cancelled.")]
    summary = _run(tmp_path, Judge("sorry"), read=lambda s: ([], events, []))
    assert (summary["failed"], summary["judged"], summary["left"]) == (1, 2, 0)
    assert [r["end_on"] for r in _rows(tmp_path)] == ["2026-10-08", "2026-10-13"]


def test_a_night_with_the_model_down_stops_at_the_cap(tmp_path, monkeypatch):
    store = _setup(tmp_path, pillars=())
    for buy, sell in (("2026-10-07", "2026-10-08"), ("2026-10-12", "2026-10-13")):
        store.append_transaction(_txn("BUY", buy, 10, 400, 10))
        store.append_transaction(_txn("SELL", sell, 10, 420, 0, cost_basis=400.0, pnl_pct=5.0))
    monkeypatch.setattr(reasons, "cfg", lambda key, fallback=None:
                        2 if key == "audit.reasons_max_per_night" else fallback)
    record = {"ticker": "ABC", "run_at": "2026-08-31T09:00:00",
              "conviction_drivers": json.dumps(["The order book will grow"]),
              "report_json": json.dumps({"decision_gate": {"status": "actionable"}})}
    events = [_event(f"e{d}", d, "ABC said the order was cancelled.")
              for d in ("2026-09-15", "2026-10-08", "2026-10-13")]
    asked = []

    def down(system, user):
        asked.append(user)
        raise RuntimeError("model down")

    summary = _run(tmp_path, down, read=lambda s: ([record], events, []))
    assert (summary["failed"], summary["judged"], summary["left"], len(asked)) == (2, 0, 1, 2)


def _judged(kind, held, failed):
    return {"kind": "sale", "box": "wrong_lost", "symbol": kind, "start_on": BUY_DAY,
            "written_in": "case", "reasons":
            [{"kind": kind, "status": "held", "claim": f"h{i}"} for i in range(held)] +
            [{"kind": kind, "status": "failed", "claim": f"f{i}"} for i in range(failed)]}


def test_under_30_judged_is_too_few_and_proposes_nothing():
    text = reasons.section([_judged("valuation", 5, 24)])
    assert "valuation   too few to judge (29 judged)" in text
    assert "Proposed tests" not in text


def test_a_kind_that_mostly_fails_proposes_a_test_not_a_rule():
    rows = [_judged(kind, 10, 25) for kind in ("results", "valuation", "policy", "chart")]
    rows.append(_judged("order_book", 25, 10))
    out = reasons.report(rows)
    assert len(out["proposals"]) == 3
    assert all(p.startswith("test (PR-026 or a shadow)") for p in out["proposals"])
    assert not any("order_book" in p for p in out["proposals"])


def test_the_mail_holds_the_report_only_once_trusted(tmp_path, monkeypatch):
    _setup(tmp_path)
    _run(tmp_path, Judge())
    assert reasons.mail_section(USER, base_dir=str(tmp_path)) == ""
    monkeypatch.setattr(reasons, "mail_enabled", lambda: True)
    assert "1 judged (1 sales" in reasons.mail_section(USER, base_dir=str(tmp_path))


def test_the_nightly_job_judges_after_grading_and_survives_it(monkeypatch, tmp_path):
    seen = []

    def judge(on):
        seen.append(on)
        raise RuntimeError("model down")

    monkeypatch.setattr(sch, "grade_due", lambda d: {"graded": 0, "skipped_unpriceable": 0})
    monkeypatch.setattr(sch, "judge_due", judge)
    monkeypatch.setattr(sch, "_AUDIT_SUMMARY_PATH", tmp_path / "audit.json")
    monkeypatch.setattr(sch, "build_audit_report", lambda: {"verdict": "OK"})
    monkeypatch.setattr(sch, "evaluate_breaches", lambda r: [])
    monkeypatch.setattr(sch, "emit_breaches", lambda *a: None)
    monkeypatch.setattr(sch, "readings", lambda r: {})
    result = sch.AutomobileScheduler.__new__(sch.AutomobileScheduler)._audit_nightly_job()
    assert seen == [date.today()] and result["status"] == "ok"


def test_the_monthly_audit_mail_carries_the_section(monkeypatch):
    import core.delivery.channels as channels
    sent = {}
    monkeypatch.setattr(sch, "build_audit_report", lambda: {"verdict": "OK"})
    monkeypatch.setattr(sch, "render_audit_section", lambda r: "AUDIT\n")
    monkeypatch.setattr(sch, "reasons_mail_section", lambda: "REASONS\n")
    monkeypatch.setattr(channels, "send_email",
                        lambda **kw: sent.update(kw) or True)
    sch.AutomobileScheduler.__new__(sch.AutomobileScheduler)._monthly_audit_mail()
    assert sent["body"] == "AUDIT\nREASONS\n"


def test_the_settings_ship_on_for_the_record_and_off_for_the_mail():
    from backend.shared.config.settings.loader import cfg
    assert cfg("audit.reasons_enabled") is True and cfg("audit.reasons_mail") is False


# ---------------------------------------------------------------------------
# The Opus check's findings (1-2 Jan 2027)
# ---------------------------------------------------------------------------

def _row_of(end, filed, source="nse", sales=100.0):
    return {"basis": "consolidated", "kind": "quarter", "start": end[:5] + "01-01", "end": end,
            "source": source, "format": "INDAS", "document": f"{source}-{end}",
            "figures": {"sales": sales}, "missing": {}, "published_at": f"{filed}T18:00:00+05:30"}


def test_a_filing_after_the_buy_is_a_fact_and_an_old_quarter_read_late_is_not():
    rows = [_row_of("2025-06-30", "2025-08-01", sales=80.0),
            _row_of("2026-06-30", "2026-09-10", sales=90.0),
            _row_of("2026-03-31", "2026-09-10", source="yahoo", sales=70.0)]
    [fact] = reasons.facts_between("ABC", BUY_DAY, SALE_DAY, events=[], rows=rows)
    assert fact["date"] == "2026-09-10"
    assert "quarter ended 2026-06-30" in fact["text"] and "sales 90" in fact["text"]
    assert "a year earlier: sales 80" in fact["text"]


def test_a_case_written_later_is_judged_only_on_facts_after_it_was_written(tmp_path):
    _setup(tmp_path, pillars=())
    case = InvestmentCase(
        symbol="ABC", user_id=USER, opened_on=BUY_DAY, entry_price=500,
        pillars=[Pillar(claim="Margins will hold")], written="after_purchase",
        author="model", buy_path="backfill", created_at="2026-09-18T16:00:00+05:30",
        as_of="2026-09-18T16:00:00+05:30")
    assert CaseStore(USER, base_dir=str(tmp_path)).append(case)
    events = EVENTS + [_event("new", "2026-09-25", "ABC opened the new plant.")]
    judge = Judge({"reasons": [{"n": 1, "status": "held", "fact": "F1", "kind": "results"}]})
    _run(tmp_path, judge, read=lambda s: ([], events, []))
    [prompt] = judge.prompts
    assert "new plant" in prompt and "cancelled" not in prompt
    assert "Reasons written on 2026-09-18" in prompt


def test_reasons_written_after_the_buy_are_kept_out_of_the_counts():
    later = {**_judged("results", 0, 40), "written_in": "case_after_buy"}
    out = reasons.report([later])
    assert out["kinds"]["results"]["failed"] == 0 and out["proposals"] == []
    assert out["after_buy"] == 1 and out["boxes"]["wrong_lost"] == 0
    assert "1 more judged on reasons written after the buy" in reasons.section([later])


def test_a_trim_and_the_exit_count_a_holding_once():
    one = _judged("policy", 2, 1)
    out = reasons.report([one, {**one}])
    assert out["kinds"]["policy"] == {"held": 2, "failed": 1, "cannot_tell": 0}


@pytest.mark.parametrize("text", [
    "ABC rallied 12% after the order win.",
    "ABC shares closed at Rs. 437.5, down 12%.",
    "ABC shares tumbled on the news.",
    "ABC fell as much as 6% intraday.",
    "A brokerage cut its target price to Rs 400 from Rs 620.",
    "A fund sold 12 lakh shares in a block deal at Rs 437 apiece.",
    "ABC's market capitalisation crossed a new mark.",
])
def test_price_talk_never_reaches_the_judge(text):
    assert reasons.facts_between(
        "ABC", BUY_DAY, SALE_DAY, events=[_event("p", "2026-09-15", text)], rows=[]) == []


@pytest.mark.parametrize("text", [
    "ABC's market share rose to 23%.",
    "ABC net profit rose 23% in the quarter.",
    "ABC revenue fell 8% on weak demand.",
    "ABC will issue shares to raise Rs 500 crore.",
])
def test_a_business_fact_with_a_figure_is_kept(text):
    assert len(reasons.facts_between(
        "ABC", BUY_DAY, SALE_DAY, events=[_event("b", "2026-09-15", text)], rows=[])) == 1


def test_an_insiders_deal_is_a_fact_without_its_rupee_value():
    insider = _event("i", "2026-09-15",
                     "A director bought 5,00,000 shares worth \u20b921.9 crore in the market.")
    pledge = _event("g", "2026-09-16", "ABC's encumbered shares are now 14.20%, up from 9%.")
    insider = insider.model_copy(update={"source": "nse_insider"})
    pledge = pledge.model_copy(update={"source": "nse_pledge"})
    facts = reasons.facts_between("ABC", BUY_DAY, SALE_DAY, events=[insider, pledge], rows=[])
    assert len(facts) == 2
    assert "21.9" not in facts[0]["text"] and "5,00,000 shares" in facts[0]["text"]


def test_a_transfer_inside_the_promoters_is_no_sale():
    deals = []
    for who, action in (("A", "sale"), ("B", "buy")):
        deals.append(_event(who, "2026-09-15", f"Promoter {who} filed a deal.").model_copy(
            update={"source": "nse_sast", "occurred_from": "2026-09-12",
                    "occurred_to": "2026-09-12",
                    "facts": {"promoter": True, "action": action, "shares": 1000,
                              "acquirer": who, "mode": "off market"}}))
    sale, buy = reasons.facts_between("ABC", BUY_DAY, SALE_DAY, events=deals, rows=[])
    assert "not read as promoter selling" in sale["text"]
    assert "not read as promoter buying" in buy["text"]


def test_a_price_in_a_reason_is_hidden_from_the_judge():
    text = reasons.prompt("ABC", BUY_DAY, [
        "Cheap at \u20b9500 against an order book of Rs 4,000 crore"], [])
    assert "500" not in text and "[a price]" in text and "Rs 4,000 crore" in text


def test_a_sale_waits_for_the_facts_still_arriving(tmp_path):
    _setup(tmp_path)
    judge = Judge()
    assert _run(tmp_path, judge, on=date(2026, 10, 8))["waiting"] == 1
    assert judge.prompts == [] and _rows(tmp_path) == []
    assert _run(tmp_path, judge, on=date(2026, 10, 12))["judged"] == 1


class _NoBench:
    def close_on(self, day):
        raise RuntimeError("provider down")


@pytest.mark.parametrize("broken", ["nifty", "lists", "index"])
def test_a_close_that_cannot_be_read_makes_the_sale_wait(tmp_path, monkeypatch, broken):
    _setup(tmp_path)
    if broken == "lists":
        monkeypatch.setattr(size_yard, "members", lambda on, **kw: None)
    if broken == "index":
        monkeypatch.setattr(size_yard, "closes",
                            lambda needed, **kw: {name: {} for name in needed})
    judge = Judge()
    bench = _NoBench() if broken == "nifty" else Bench()
    summary = reasons.judge_due(TONIGHT, USER, base_dir=str(tmp_path),
                                discovery_dir=str(tmp_path / "discovery"), call=judge,
                                read=_read, bench=bench)
    assert (summary["waiting"], summary["judged"]) == (1, 0)
    assert judge.prompts == [] and _rows(tmp_path) == []


def _three_sales(tmp_path):
    store = _setup(tmp_path)
    for buy, sell in (("2026-09-07", "2026-10-07"), ("2026-09-08", "2026-10-08"),
                      ("2026-09-09", "2026-10-09")):
        store.append_transaction(_txn("BUY", buy, 10, 400, 10))
        store.append_transaction(_txn("SELL", sell, 10, 420, 0, cost_basis=400.0, pnl_pct=5.0))


def test_the_index_closes_of_the_night_are_read_once(tmp_path, monkeypatch):
    _three_sales(tmp_path)
    asked = []
    stub = size_yard.closes
    monkeypatch.setattr(size_yard, "closes",
                        lambda needed, **kw: asked.append(needed) or stub(needed, **kw))
    _run(tmp_path, Judge())
    assert len(asked) == 1 and len(_rows(tmp_path)) == 4


def test_three_calls_failing_in_a_row_end_the_night(tmp_path):
    _three_sales(tmp_path)
    record = {"ticker": "ABC", "run_at": "2026-08-31T09:00:00",
              "conviction_drivers": json.dumps(["The order book will grow"]),
              "report_json": json.dumps({"decision_gate": {"status": "actionable"}})}
    events = [_event(f"e{d}", d, "ABC said the order was cancelled.")
              for d in ("2026-09-15", "2026-09-16")]
    asked = []

    def down(system, user):
        asked.append(user)
        raise TimeoutError("no answer")

    summary = _run(tmp_path, down, read=lambda s: ([record], events, []))
    assert (len(asked), summary["failed"], summary["judged"], summary["left"]) == (3, 3, 0, 1)


def test_the_night_has_a_time_limit(tmp_path, monkeypatch):
    _setup(tmp_path)
    monkeypatch.setattr(reasons, "NIGHT_BUDGET_S", 0)
    summary = _run(tmp_path, Judge())
    assert (summary["judged"], summary["left"]) == (0, 1)


def test_one_call_is_not_retried_by_the_client(monkeypatch):
    import services.clients.llm_client as llm
    seen = {}

    class Client:
        def with_options(self, **kw):
            seen.update(kw)
            raise LookupError("stop here")

    monkeypatch.setattr(llm, "get_llm_client", lambda: Client())
    monkeypatch.setattr(llm, "record_llm_call", lambda *a, **kw: None)
    with pytest.raises(LookupError):
        reasons._call_model("system", "user")
    assert seen == {"max_retries": 0, "timeout": 60}


def test_a_call_is_recorded_as_about_its_stock(tmp_path):
    from services.data.stores import log_store
    _setup(tmp_path)
    about = []

    def judge(system, user):
        about.append(log_store._about_ticker.get())
        return Judge()(system, user)

    _run(tmp_path, judge)
    assert about == ["ABC"]


def test_a_differently_written_answer_is_still_read():
    facts = [{"id": "F1", "date": "2026-09-15", "text": "x"}]
    raw = json.dumps({"reasons": [{"n": "1", "status": "Held", "fact": "[F1], F3",
                                   "kind": "Results"}]})
    [row] = reasons.check_answer(raw, ["claim"], facts)
    assert (row["status"], row["fact"], row["kind"]) == ("held", "F1", "results")


@pytest.mark.parametrize("answer", ['{"reasons": []}', '{"reasons": [{"n": 7, "status": "held"}]}'])
def test_an_answer_about_none_of_the_reasons_is_a_failed_call(answer):
    assert reasons.check_answer(answer, ["claim"], []) is None


def test_results_are_read_under_the_nse_code(monkeypatch):
    from backend.shared.data.fetchers import symbol_resolver
    from core.events.store import EventStore
    from services.data.financials.store import FinancialStore
    from services.data.stores.score_store import ScoreStore
    asked = []
    monkeypatch.setattr(symbol_resolver, "nse_symbol", lambda s, on=None: "NSE" + s)
    monkeypatch.setattr(ScoreStore, "get_records", lambda self, s, limit=90: [])
    monkeypatch.setattr(EventStore, "load", lambda self, s: [])
    monkeypatch.setattr(FinancialStore, "load",
                        lambda self, s: asked.append(s) or {"rows": []})
    reasons._read("ABC")
    assert asked == ["NSEABC"]


def test_another_analysis_never_stands_in_for_the_buys_own():
    record = {"ticker": "ABC", "run_at": "2026-08-31T09:00:00",
              "conviction_drivers": json.dumps(["Something else"]),
              "report_json": json.dumps({"decision_gate": {"status": "actionable",
                                                           "run_id": "run-1"}})}
    subject = {"symbol": "ABC", "kind": "dive", "start_on": BUY_DAY, "source_run_id": "gone"}
    assert reasons.reasons_of(subject, case_store=None, records=[record])[:2] == ([], "")


def test_a_holding_removed_without_a_sale_does_not_lend_its_buy_day():
    rows = [_txn("BUY", "2026-07-01", 10, 500, 10), _txn("BUY", BUY_DAY, 5, 400, 5),
            _txn("SELL", SALE_DAY, 5, 450, 0, cost_basis=400.0, pnl_pct=12.5)]
    assert reasons.sales(rows)[0]["start_on"] == BUY_DAY


def test_a_torn_row_file_never_costs_the_audit_mail(tmp_path, monkeypatch):
    monkeypatch.setattr(reasons, "mail_enabled", lambda: True)
    folder = tmp_path / USER
    folder.mkdir()
    (folder / reasons.FILE).write_bytes(b'{"key": "a", "reasons": []}\n{"key": "\xe2\x82')
    assert "1 judged" in reasons.mail_section(USER, base_dir=str(tmp_path))
    monkeypatch.setattr(reasons, "section", lambda rows: 1 / 0)
    assert reasons.mail_section(USER, base_dir=str(tmp_path)) == ""


# The second Opus check (2 Jan): sentences it replayed from production's events.

@pytest.mark.parametrize("text", [
    "Saregama India spurted 15% to Rs 540 on the BSE.",
    "Shares dip for third day.",
    "TVS Motor Company Limited's stock is near its one-year peak again.",
    "Happiest Minds Technologies is at an all-time low streak.",
    "Paytm shares reclaimed their November 2021 listing price.",
    "Coforge Ltd breaks consolidation and reaches a new high.",
    "ABC shares down for a third day.",
    "After a large order win, ABC rallied 12%.",
    "ABC closed at Rs 437.50, its lowest since March.",
    "ABC shares are up 5% since the order.",
    "Stake sale: ABC shares 5% lower.",
    "GAIL and Petronet LNG share prices fell up to 7% intraday.",
    "ABC hits all-time high on strong Q2 profit.",
    "ABC hits all-time high after large order win.",
    "ABC Asset Management Company fell 2.18% in Wednesday's session.",
    "ABC: buy now at Rs 180, accumulate at Rs 170, stop-loss Rs 160.",
    "Goldman Sachs, Citi and Kotak targets suggest up to 50% downside; Kotak target Rs 900.",
    "Shares of ABC hit an all-time high on record order book.",
    "Coforge touched Rs 2108.2, achieving the Rs 2100 bull-case target.",
    # The fourth check (2 Jan): names and wordings that had slipped through.
    "Tata Motors Passenger Vehicles fell 2.18% in Wednesday's session.",
    "Tata Motors Passenger Vehicles hits all-time low.",
    "Central Depository Services fell 2.18% in Wednesday's session.",
    "HAL breaks out of three-month consolidation range.",
    "Coforge stock breaks out of a symmetrical triangle.",
    "ABC posted Q2 profit of Rs 45 crore, but fell 5% on the BSE.",
    "After a large order win, ABC hits all-time high.",
    "ABC bags Rs 500 crore order, hits record high.",
    "Motilal Oswal sets a target of Rs 900 citing a strong order book.",
    "Kotak target Rs 900, sees revenue growth ahead.",
])
def test_a_real_price_sentence_never_reaches_the_judge(text):
    assert reasons.facts_between(
        "ABC", BUY_DAY, SALE_DAY, events=[_event("p", "2026-09-15", text)], rows=[]) == []


@pytest.mark.parametrize("text", [
    "Promoters to sell up to 2.87% stake in ABC.",
    "RBI lets SBI Mutual Fund acquire up to 9.99% of ABC.",
    "ABC told the stock exchange that its Q2 profit rose 23%.",
    "ABC's net profit at Rs. 45 crore, up 23%.",
    "ABC's Q2 provisions rose 40%.",
    "ABC's order book is at an all-time high.",
    "ABC posts record high quarterly revenue.",
    "SVF II sold 4.5 crore ABC shares on 24 August, reducing its stake from 9.86% to 7.27%.",
    "ABC net profit rose 23% year on year, but fell 4% from the previous quarter.",
    "ABC Q2 profit was Rs 45 crore, a rise of 23%.",
    "Fire breaks out at ABC's Dahej plant, halting production.",
    "ABC large deal wins hit a record high.",
    "ABC set itself a target of Rs 5,000 crore for FY28.",
    "ABC carried a record high number of passengers.",
    "Bharti Airtel moves closer to its ARPU target of Rs 300.",
    "Ambuja Cements targets Rs 1,500 EBITDA per tonne by FY28.",
    "ABC targets Rs 4,000-4,500 crore revenue in FY28.",
    "Paytm's buy now, pay later loans rose 40% in Q2.",
    "Net profit rose 23% year on year, but was down 4% from the previous quarter.",
    "ABC Q2 profit at Rs 45 crore, a record high.",
    "ABC hits record high revenue in Q2.",
    "Federal Bank's gross NPA ratio was 1.8%, its lowest since FY12.",
    "ABC reported an operating margin of 18%, the highest since FY19.",
])
def test_a_real_business_sentence_is_kept_whole(text):
    [fact] = reasons.facts_between(
        "ABC", BUY_DAY, SALE_DAY, events=[_event("b", "2026-09-15", text)], rows=[])
    assert fact["text"].endswith(text)


@pytest.mark.parametrize("text, kept, gone", [
    ("ABC shares surge 11%; profit rises 21% to Rs 422 crore", "profit rises 21%", "surge"),
    ("ABC completed an FDA inspection with no observations; shares rose 0.68%.",
     "no observations", "0.68"),
])
def test_only_the_price_clause_of_a_sentence_is_dropped(text, kept, gone):
    [fact] = reasons.facts_between(
        "ABC", BUY_DAY, SALE_DAY, events=[_event("b", "2026-09-15", text)], rows=[])
    assert kept in fact["text"] and gone not in fact["text"]


def test_an_amount_before_a_comma_or_a_stop_is_hidden_and_a_large_one_is_not():
    facts = [{"id": "F1", "date": "2026-09-15", "text":
              "ABC touched \u20b92108.2, then Rs 437.50, and Rs 2,100. It won a "
              "\u20b94,000-crore order, a Rs 500 lakh one and a \u20b9300 mn one."}]
    sent = reasons.prompt("ABC", BUY_DAY, ["claim"], facts)
    for price in ("2108", "437", "2,100"):
        assert price not in sent
    for kept in ("\u20b94,000-crore order", "Rs 500 lakh", "\u20b9300 mn"):
        assert kept in sent


def test_many_events_never_push_out_the_results_or_the_weighty_ones():
    events = [_event("big", "2026-09-03", "ABC lost its largest customer.", "high")]
    events += [_event(f"m{d}", f"2026-09-{d:02d}", f"ABC launched product {d}.", "medium")
               for d in range(5, 35 - 5)]
    rows = [_row_of("2026-06-30", "2026-09-04", sales=90.0)]
    facts = reasons.facts_between("ABC", BUY_DAY, SALE_DAY, events=events, rows=rows)
    assert len(facts) == reasons.MAX_FACTS < len(events)
    text = " ".join(f["text"] for f in facts)
    assert "quarter ended 2026-06-30" in text and "largest customer" in text
    assert "product 29." in text and "product 5." not in text        # then the newest
    assert [f["date"] for f in facts] == sorted(f["date"] for f in facts)


def test_subjects_that_raise_are_tried_again_and_judged_once_the_model_answers(tmp_path):
    _three_sales(tmp_path)
    record = {"ticker": "ABC", "run_at": "2026-08-31T09:00:00",
              "conviction_drivers": json.dumps(["The order book will grow"]),
              "report_json": json.dumps({"decision_gate": {"status": "actionable"}})}
    events = [_event(f"e{d}", d, "ABC said the order was cancelled.")
              for d in ("2026-09-15", "2026-09-16")]

    def refused(system, user):
        raise RuntimeError("400 bad request")

    read = lambda s: ([record], events, [])
    assert _run(tmp_path, refused, read=read)["failed"] == 3      # the fourth not reached
    assert _run(tmp_path, refused, read=read)["failed"] == 3
    _run(tmp_path, Judge(), read=read)
    assert len(_rows(tmp_path)) == 4                             # all once it answers


def test_a_subject_not_yet_tried_goes_before_one_that_failed(tmp_path):
    _three_sales(tmp_path)
    events = [_event("e", "2026-09-15", "ABC said the order was cancelled.")]
    record = {"ticker": "ABC", "run_at": "2026-08-31T09:00:00",
              "conviction_drivers": json.dumps(["The order book will grow"]),
              "report_json": json.dumps({"decision_gate": {"status": "actionable"}})}
    asked = []

    def refused(system, user):
        asked.append(user)
        raise RuntimeError("400 bad request")

    read = lambda s: ([record], events, [])
    _run(tmp_path, refused, read=read)
    del asked[:]
    _run(tmp_path, refused, read=read)
    assert "Reasons written on 2026-09-09" in asked[0]           # the fourth, first


def test_an_unreadable_answer_is_labelled_as_such(tmp_path, monkeypatch):
    import services.clients.llm_failures as failures
    seen = []
    monkeypatch.setattr(failures, "note_invalid_output", lambda *a: seen.append(a))
    _setup(tmp_path)
    _run(tmp_path, Judge("sorry"))
    assert [a[0] for a in seen] == [reasons.CALLER]
    assert reasons._tries(tmp_path / USER)[f"sale:SELL-{SALE_DAY}"] == 1


def test_an_analysis_moved_to_the_archive_is_still_the_buys_reason(tmp_path, monkeypatch):
    from core.config import settings
    from core.events.store import EventStore
    from services.data.financials.store import FinancialStore
    from services.data.stores.score_store import ScoreStore
    monkeypatch.setattr(settings, "SCORE_DB_PATH", str(tmp_path / "scores.db"))
    monkeypatch.setattr(settings, "SCORE_HISTORY_MAX_ROWS", 1)
    store = ScoreStore()
    with store._conn() as conn:
        for run_at in ("2026-08-31T09:00:00", "2026-12-01T09:00:00"):
            conn.execute(
                "INSERT INTO score_history (ticker, company_name, run_at, final_score, verdict,"
                " agent_scores, investment_thesis, conviction_drivers, top_risks, report_json)"
                " VALUES ('ABC','ABC',?,0.5,'BUY','{}','','[]','[]','{}')", (run_at,))
    assert store.prune_old_records("ABC") == 1
    monkeypatch.setattr(EventStore, "load", lambda self, s: [])
    monkeypatch.setattr(FinancialStore, "load", lambda self, s: {"rows": []})
    records = reasons._read("ABC")[0]
    assert [r["run_at"] for r in records] == ["2026-12-01T09:00:00", "2026-08-31T09:00:00"]


def test_rows_with_nothing_to_judge_are_said_and_make_no_kind():
    empty = {**_judged("other", 0, 0), "facts": [], "verdict": "cannot_tell", "box": ""}
    empty["reasons"] = reasons._unjudged(["a claim"])
    out = reasons.report([empty])
    assert out["kinds"]["other"]["cannot_tell"] == 0 and out["untold"] == 1
    assert "1 of them could not be told" in reasons.section([empty])
