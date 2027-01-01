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
    judge = Judge()
    summary = _run(tmp_path, judge, read=lambda s: ([record], EVENTS, RESULTS))
    assert summary["judged"] == 1 and len(judge.prompts) == 1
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
    return {"kind": "sale", "box": "wrong_lost", "reasons":
            [{"kind": kind, "status": "held"}] * held +
            [{"kind": kind, "status": "failed"}] * failed}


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
