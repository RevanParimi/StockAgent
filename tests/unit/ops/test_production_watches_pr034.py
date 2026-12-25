"""PR-034: a Sunday report on every open production watch, and no deployed story
without one.

The coded watches are tested against files the app's own writers made (the
score store, the portfolio store, the managed list, the index watch), so a
changed file shape fails here and not in production. What is checked, stated
from the outside:

- the shape: any violation fails; data that is missing or unreadable is never
  a pass; otherwise enough occasions pass and too few wait;
- the Sunday message names every open watch once; a passed one is named in one
  delivered report and then no more; a watch past its deadline asks for a
  decision; neither the message nor the file holds an account id, an email
  address or a line from a data file;
- a violation alerts at the next 06:30 run; nothing else about a watch does;
- the CI guard fails on a done story with no watch and passes on the
  repository.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

from core.config import settings
from core.ops.watchdog import report as report_mod
from core.ops.watchdog import runner as R
from core.ops.watchdog import watches as W
from core.ops.watchdog.checks import CheckResult
from core.ops.watchdog.engine import evaluate_watches
from core.ops.watchdog.registry import RegistryError, Watch, load_watches
from scripts.ci import check_watches

REPO = Path(__file__).resolve().parents[3]
IST = ZoneInfo("Asia/Kolkata")
SINCE = datetime(2026, 11, 1, 9, 0, tzinfo=IST)
SUNDAY = datetime(2026, 11, 29, 20, 0, tzinfo=IST)
PLANTED_ID = "u_planted9c1e44"            # an account id no report may hold
PLANTED_TEXT = "planted-line@example.invalid"


def _watch(wid="W-1", check="manual_confirmation", **kw) -> Watch:
    base = dict(id=wid, story=wid.rsplit("-", 1)[0], title="A probe watch", check=check,
                since=SINCE, deadline=date(2027, 1, 31))
    if check == "manual_confirmation":
        base.update(needs="read", action="probe")
    else:
        base.update(needed=1)
    base.update(kw)
    return Watch(**base)


# ---------------------------------------------------------------------------
# the shape
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("occasions, violations, needed, unreadable, state", [
    (0, 0, 1, (), "pending"),
    (4, 0, 5, (), "pending"),
    (5, 0, 5, (), "satisfied"),
    (9, 0, 5, (), "satisfied"),
    (7, 1, 5, (), "failed"),
    (0, 1, 1, (), "failed"),            # a violation needs no minimum
    (9, 0, 5, ("a ledger line",), "unknown"),    # never a pass on unreadable data
    (0, 0, 1, ("a ledger line",), "unknown"),
    (9, 2, 5, ("a ledger line",), "failed"),     # and unreadable data hides no violation
])
def test_the_shape(occasions, violations, needed, unreadable, state):
    tally = W.Tally(occasions, violations, "sales", "left", unreadable=unreadable)
    result = W.judge(tally, needed)
    assert result.state == state
    assert result.evidence["occasions"] == occasions
    assert result.evidence["violations"] == violations


@pytest.mark.parametrize("state, today, expected", [
    ("pending", date(2027, 1, 31), ("waiting", False)),   # on the deadline: not past it
    ("pending", date(2027, 2, 1), ("waiting", True)),
    ("unknown", date(2027, 2, 1), ("unreadable", True)),
    ("satisfied", date(2027, 2, 1), ("passed", False)),   # a pass asks for no decision
    ("failed", date(2027, 2, 1), ("failed", False)),
])
def test_past_deadline(state, today, expected):
    w = _watch(check="renamed_identity")
    ev = {"occasions": 0, "violations": 0, "needed": 1, "what": "x", "wrong": "y"}
    assert report_mod.classify(w, CheckResult(state, "d", ev), today) == expected


def test_a_past_deadline_line_asks_for_a_decision():
    w = _watch("FIX-001-W1", deadline=date(2026, 12, 4), due=date(2026, 11, 20))
    out = report_mod.build_report([w], {w.id: CheckResult("pending", "")},
                                  date(2026, 12, 6), {})
    line = out["watches"][0]["line"]
    assert "past its deadline 4 Dec" in line and "extend with a reason, or close" in line
    assert "1 past their deadline need a decision" in out["headline"]


def test_eyes_waits_until_its_due_day():
    w = _watch(needs="eyes", due=date(2026, 12, 5))
    pending = CheckResult("pending", "")
    assert report_mod.classify(w, pending, date(2026, 12, 4)) == ("waiting", False)
    assert report_mod.classify(w, pending, date(2026, 12, 5)) == ("eyes", False)


# ---------------------------------------------------------------------------
# the coded watches, over files the app's own writers made
# ---------------------------------------------------------------------------

@pytest.fixture()
def box(tmp_path, monkeypatch):
    """An empty production-shaped data folder of this test's own."""
    from services.api import log_buffer
    for name, value in {
            "SCORE_DB_PATH": str(tmp_path / "scores.db"),
            "PORTFOLIO_DATA_DIR": str(tmp_path / "portfolio"),
            # conftest redirects every test's sent-log to tmp_path/alerts_sent.jsonl
            "DELIVERY_DATA_DIR": str(tmp_path),
            "DISCOVERY_DATA_DIR": str(tmp_path / "discovery")}.items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(log_buffer, "_MANAGED_TICKERS_PATH",
                        tmp_path / "managed_tickers.json")
    return tmp_path


def _save_analysis(ticker, priced_symbol, run_at: datetime, backfill=False):
    """One score_history row by the app's own writer, then dated."""
    from backend.shared.schemas.pipeline import DecisionGate, FinalReport
    from services.data.stores.score_store import ScoreStore
    gate = DecisionGate(status="actionable",
                        identity={"ticker": ticker, "symbol": priced_symbol,
                                  "basis": "x", "status": "resolved", "source": "x"}
                        ) if priced_symbol is not None else None
    report = FinalReport(ticker=ticker, company_name=ticker, final_score=0.5,
                         verdict="NEUTRAL", weighted_agent_scores={},
                         **({"decision_gate": gate} if gate else {}))
    row = ScoreStore(db_path=settings.SCORE_DB_PATH).save(report)
    stamp = run_at.astimezone(timezone.utc).replace(tzinfo=None).isoformat()
    with sqlite3.connect(settings.SCORE_DB_PATH) as conn:
        conn.execute("UPDATE score_history SET run_at = ? WHERE id = ?", (stamp, row))
        if backfill:
            conn.execute("UPDATE score_history SET report_json = ? WHERE id = ?",
                         (json.dumps({"backfill": "run_summaries", "run_id": "r"}), row))


def test_renamed_identity_counts_only_its_window(box):
    _save_analysis("LTIM", "LTIM.NS", SINCE - timedelta(minutes=1))   # before the deploy
    _save_analysis("TCS", "WRONG.NS", SINCE + timedelta(days=1))      # not a renamed one
    _save_analysis("LTIM", None, SINCE + timedelta(days=1), backfill=True)
    w = _watch(check="renamed_identity")
    assert W.run_watch(w).state == "pending"                          # no occasion yet

    _save_analysis("LTIM", "LTM.NS", SINCE + timedelta(minutes=1))
    result = W.run_watch(w)
    assert (result.state, result.evidence["occasions"]) == ("satisfied", 1)

    _save_analysis("ZOMATO", "ZOMATO.NS", SINCE + timedelta(days=2))
    result = W.run_watch(w)
    assert result.state == "failed" and result.evidence["symbols"] == ["ZOMATO"]
    assert (result.evidence["occasions"], result.evidence["violations"]) == (2, 1)


def _gated_analysis(monkeypatch, price_symbol, gate=None, run_at=SINCE + timedelta(days=1)):
    """An analysis of LTIM stored as the orchestrator stores it: today's
    identity from the shipped registry, applied by SA-008's own rule."""
    from backend.shared.data.fetchers.symbol_resolver import resolve_identity
    from backend.shared.pipeline import decision_gate as dg
    from backend.shared.schemas.pipeline import DecisionGate, FinalReport
    from services.data.stores.score_store import ScoreStore
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(REPO / "config" / "instruments.yaml"))
    gate = gate or DecisionGate(status="actionable")
    dg.apply_identity(gate, resolve_identity("LTIM", date(2026, 11, 2)), price_symbol)
    report = FinalReport(ticker="LTIM", company_name="LTM", final_score=0.5,
                         verdict="NEUTRAL", weighted_agent_scores={})
    dg.apply_gate(report, gate)
    row = ScoreStore(db_path=settings.SCORE_DB_PATH).save(report)
    stamp = run_at.astimezone(timezone.utc).replace(tzinfo=None).isoformat()
    with sqlite3.connect(settings.SCORE_DB_PATH) as conn:
        conn.execute("UPDATE score_history SET run_at = ? WHERE id = ?", (stamp, row))


def test_a_price_history_from_the_old_code_fails_the_watch(box, monkeypatch):
    """FIX-019's own bug coming back: the registry still says LTM.NS, but the
    price history came from LTIM.NS."""
    _gated_analysis(monkeypatch, "LTM.NS")
    assert W.run_watch(_watch(check="renamed_identity")).state == "satisfied"
    _gated_analysis(monkeypatch, "LTIM.NS")
    result = W.run_watch(_watch(check="renamed_identity"))
    assert result.state == "failed" and result.evidence["symbols"] == ["LTIM"]
    assert result.evidence["occasions"] == 2


def test_a_run_whose_inputs_nobody_checked_is_not_a_pass(box, monkeypatch):
    from backend.shared.pipeline import decision_gate as dg
    _gated_analysis(monkeypatch, None, gate=dg.no_provenance_gate(
        "r", "no structured provenance: this run's data bundle was not described, so "
             "its inputs cannot be checked"))
    assert W.run_watch(_watch(check="renamed_identity")).state == "unknown"


def test_a_run_with_no_price_history_is_no_occasion(box, monkeypatch):
    from backend.shared.schemas.pipeline import DecisionGate
    _gated_analysis(monkeypatch, None, gate=DecisionGate(
        status="abstain", reasons=["essential technicals=failed:AttributeError"],
        essential_unusable={"technicals": "failed:AttributeError"}))
    result = W.run_watch(_watch(check="renamed_identity"))
    assert (result.state, result.evidence["occasions"]) == ("pending", 0)


def test_an_analysis_stored_at_the_deploy_instant_counts(box):
    _save_analysis("LTIM", "LTM.NS", SINCE)
    assert W.run_watch(_watch(check="renamed_identity")).evidence["occasions"] == 1


def test_renamed_identity_without_an_identity_record_is_not_a_pass(box):
    _save_analysis("LTIM", "LTM.NS", SINCE + timedelta(days=1))
    _save_analysis("ZOMATO", None, SINCE + timedelta(days=1))
    result = W.run_watch(_watch(check="renamed_identity"))
    assert result.state == "unknown" and "1 analysis record(s)" in result.detail


def _portfolio(user="primary", holdings=(), watch=(), autopilot_watch=()):
    from backend.shared.schemas.portfolio import Holding, Portfolio, WatchlistItem
    from core.portfolio.store import PortfolioStore
    store = PortfolioStore(user_id=user)
    store.save(Portfolio(
        user_id=user,
        holdings=[Holding(symbol=s, sector="auto", qty=1, avg_buy_price=1, adj_avg_price=1,
                          adj_qty=1, buy_date="2026-10-01") for s in holdings],
        watchlist=[WatchlistItem(symbol=s, added="2026-10-01") for s in watch]
        + [WatchlistItem(symbol=s, added="2026-10-01", source="autopilot")
           for s in autopilot_watch]))
    return store


def _sale(store, symbol, when: datetime, left=0.0, source="autopilot", side="SELL"):
    from backend.shared.schemas.portfolio import TransactionRecord
    store.append_transaction(TransactionRecord(
        txn_id=f"{symbol}{when.isoformat()}", date=when.date().isoformat(),
        ts=when.astimezone(timezone.utc).isoformat(), user_id=store.user_id, symbol=symbol,
        side=side, qty=1, price=1, value=1, cash_before=0, cash_after=1,
        holding_qty_after=left, source=source))


def _managed(*rows):
    from services.api.log_buffer import save_managed_tickers
    save_managed_tickers([{"sym": s, "sector": "auto", "enabled": on, "origin": origin}
                          for s, origin, on in rows])


def _sold_watch(needed=1):
    return _watch(check="sold_out_leaves_managed", needed=needed)


def test_a_sold_stock_left_on_the_managed_list_fails(box):
    store = _portfolio()
    _sale(store, "AAA", SINCE + timedelta(days=1))
    _managed(("AAA", "held", True))
    result = W.run_watch(_sold_watch())
    assert result.state == "failed" and result.evidence["symbols"] == ["AAA"]


def test_the_autopilots_exit_note_is_not_a_users_watch(box):
    """release_unheld ignores it (FIX-028), so an entry it left on fails."""
    store = _portfolio(autopilot_watch=["AAA"])
    _sale(store, "AAA", SINCE + timedelta(days=1))
    _managed(("AAA", "watchlist", True))
    assert W.run_watch(_sold_watch()).state == "failed"


def test_the_apps_own_release_passes_the_watch(box):
    """The real release after a real full exit leaves nothing for the watch."""
    from core.portfolio.promotion import release_unheld
    store = _portfolio(autopilot_watch=["AAA"])        # the autopilot's own exit note
    _sale(store, "AAA", SINCE + timedelta(days=1))
    _managed(("AAA", "held", True))
    release_unheld(store.load())
    result = W.run_watch(_sold_watch())
    assert (result.state, result.evidence["occasions"]) == ("satisfied", 1)


def test_what_may_stay_managed_is_not_a_violation(box):
    primary = _portfolio(holdings=["REBOUGHT"], watch=["WATCHED"])
    _portfolio("other", holdings=["OTHERHOLDS"])
    for sym in ("REBOUGHT", "WATCHED", "OTHERHOLDS", "RELEASED", "ORIGINAL"):
        _sale(primary, sym, SINCE + timedelta(days=1))
    _sale(primary, "BEFORE", SINCE - timedelta(days=1))           # sold before the deploy
    _sale(primary, "TRIMMED", SINCE + timedelta(days=1), left=3)  # not emptied
    _sale(primary, "BYHAND", SINCE + timedelta(days=1), source="manual")
    _managed(("REBOUGHT", "held", True), ("WATCHED", "watchlist", True),
             ("OTHERHOLDS", "held", True), ("RELEASED", "held", False),
             ("ORIGINAL", "manual", True), ("BEFORE", "held", True),
             ("TRIMMED", "held", True), ("BYHAND", "held", True))
    result = W.run_watch(_sold_watch(needed=5))
    # Four sales gave the release a chance (ORIGINAL's entry never follows the
    # holdings), and each outcome is allowed.
    assert (result.state, result.evidence["occasions"]) == ("pending", 4)
    assert result.evidence["violations"] == 0


def _as_guest(user):
    from core.portfolio import books
    books.marker_path(user).parent.mkdir(parents=True, exist_ok=True)
    books.marker_path(user).write_text("{}", encoding="utf-8")


def test_a_guest_books_holding_does_not_excuse_an_entry_left_on(box):
    """FRESH-1: the managed list is not a guest's, so its holding keeps no
    entry there, and a sold stock left on fails the watch all the same."""
    _sale(_portfolio(), "AAA", SINCE + timedelta(days=1))
    _portfolio("u_guest", holdings=["AAA"], watch=["AAA"])
    _managed(("AAA", "held", True))
    assert W.run_watch(_sold_watch()).state == "satisfied"         # a member's holding does excuse it
    _as_guest("u_guest")
    result = W.run_watch(_sold_watch())
    assert result.state == "failed" and result.evidence["symbols"] == ["AAA"]


def test_a_guest_books_sale_is_no_chance_for_the_release(box):
    """FRESH-1: it never releases a managed entry, so it is neither counted
    nor blamed; and its broken file leaves the main book's reading whole."""
    _portfolio()
    _sale(_portfolio("u_guest"), "AAA", SINCE + timedelta(days=1))
    _as_guest("u_guest")
    _managed(("AAA", "held", True))
    result = W.run_watch(_sold_watch())
    assert (result.state, result.evidence["occasions"]) == ("pending", 0)
    (Path(settings.PORTFOLIO_DATA_DIR) / "u_guest" / "portfolio.json").write_text("{", encoding="utf-8")
    assert W.run_watch(_sold_watch()).state == "pending"


def test_an_unreadable_portfolio_claims_neither_a_pass_nor_a_violation(box):
    store = _portfolio()
    _sale(store, "AAA", SINCE + timedelta(days=1))
    _managed(("AAA", "held", True))
    broken = Path(settings.PORTFOLIO_DATA_DIR) / PLANTED_ID
    broken.mkdir(parents=True)
    (broken / "portfolio.json").write_text("{" + PLANTED_TEXT, encoding="utf-8")
    result = W.run_watch(_sold_watch())
    assert result.state == "unknown"                  # AAA may be held by that account
    assert PLANTED_ID not in json.dumps([result.detail, result.evidence])
    assert PLANTED_TEXT not in json.dumps([result.detail, result.evidence])


def _index_watch_run(box, monkeypatch, accounts: dict, shelf: set, before, after):
    """The real weekly index watch, with NSE faked: it records its own notices."""
    import core.delivery.index_watch as iw

    class NSE:
        def listEquityStocksByIndex(self, index="NIFTY 50"):
            return {"data": [{"symbol": s} for s in after]}

        def exit(self):
            pass

    cache = box / "idx.json"
    cache.write_text(json.dumps({"NIFTY 50": {"symbols": sorted(before)}}), encoding="utf-8")
    monkeypatch.setattr(settings, "DELIVERY_INDEX_WATCH", ["NIFTY 50"])
    monkeypatch.setattr(iw, "_make_nse_client", lambda: NSE())
    monkeypatch.setattr(iw, "_shelf_symbols", lambda: set(shelf))
    monkeypatch.setattr(iw, "_account_symbols", lambda: accounts)
    iw.run_index_watch(on=date(2026, 11, 8), cache_path=str(cache))


def _shelf_file(box, **ideas):
    folder = box / "discovery"
    folder.mkdir(exist_ok=True)
    (folder / "shelf.json").write_text(json.dumps(
        {"ideas": [{"symbol": s, "status": status} for s, status in ideas.items()]}),
        encoding="utf-8")


def _index_watch_for(box, monkeypatch):
    return _watch(check="index_notice_own_accounts")


def test_the_real_index_watch_passes(box, monkeypatch):
    _portfolio("primary", holdings=["HELD"])
    _shelf_file(box, SHELVED="active")
    _index_watch_run(box, monkeypatch, {"primary": {"HELD"}}, {"SHELVED"},
                     before={"OLD"}, after={"OLD", "HELD", "SHELVED"})
    result = W.run_watch(_index_watch_for(box, monkeypatch))
    assert result.state == "satisfied", result.detail
    assert result.evidence["occasions"] >= 2


def test_a_notice_to_an_account_with_no_stake_fails(box, monkeypatch):
    _portfolio("primary", holdings=["HELD"])
    _portfolio(PLANTED_ID)
    _shelf_file(box)
    _index_watch_run(box, monkeypatch, {PLANTED_ID: {"HELD"}}, set(),   # a wrong audience
                     before={"OLD"}, after={"OLD", "HELD"})
    result = W.run_watch(_index_watch_for(box, monkeypatch))
    assert result.state == "failed" and result.evidence["symbols"] == ["HELD"]
    assert PLANTED_ID not in json.dumps([result.detail, result.evidence])


def _sent(box, *records):
    (box / "alerts_sent.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


def _notice(symbol, day="2026-11-08", user="primary"):
    return {"kind": "index_inclusion", "date": day, "symbol": symbol, "user_id": user}


def test_notices_from_before_the_watch_are_not_judged(box):
    _portfolio("primary")
    _shelf_file(box)
    _sent(box, _notice("OLDNEWS", day="2026-10-04"))
    result = W.run_watch(_watch(check="index_notice_own_accounts"))
    assert (result.state, result.evidence["occasions"]) == ("pending", 0)


def test_any_watchlist_item_is_a_stake_in_a_notice(box):
    """The index watch itself counts the autopilot's watch items."""
    _portfolio("primary", autopilot_watch=["EXITED"])
    _shelf_file(box)
    _sent(box, _notice("EXITED"))
    assert W.run_watch(_watch(check="index_notice_own_accounts")).state == "satisfied"


def test_a_record_without_a_user_is_the_default_accounts(box):
    _portfolio(settings.PORTFOLIO_DEFAULT_USER_ID, holdings=["MINE"])
    _shelf_file(box)
    _sent(box, _notice("MINE", user=""))
    assert W.run_watch(_watch(check="index_notice_own_accounts")).state == "satisfied"


def test_a_sold_stake_is_still_a_stake(box, monkeypatch):
    """Sold after the notice: the ledger still shows the account's interest."""
    store = _portfolio("primary")
    _sale(store, "SOLD", SINCE + timedelta(days=9))
    _shelf_file(box)
    _index_watch_run(box, monkeypatch, {"primary": {"SOLD"}}, set(),
                     before={"OLD", "SOLD"}, after={"OLD"})
    assert W.run_watch(_index_watch_for(box, monkeypatch)).state == "satisfied"


def test_without_the_shelf_no_violation_is_claimed(box, monkeypatch):
    _portfolio("primary")
    _index_watch_run(box, monkeypatch, {"primary": {"HELD"}}, set(),
                     before={"OLD"}, after={"OLD", "HELD"})
    result = W.run_watch(_index_watch_for(box, monkeypatch))
    assert result.state == "unknown"


@pytest.mark.parametrize("check", sorted(W.WATCH_CHECKS))
def test_missing_data_is_unknown_never_a_pass(box, check):
    result = W.run_watch(_watch(check=check))
    assert result.state == "unknown", result.detail


def test_the_committed_watch_list_agrees_with_state():
    """A closed watch leaves the registry with its STATE row (FIX-069-W1 did, on 25 Dec 2026), and a
    new one enters both: the Sunday report names watches from the registry alone."""
    state = json.loads(check_watches.STATE.read_text(encoding="utf-8"))
    found = check_watches.problems(state, load_watches(check_watches.REGISTRY), set(W.WATCH_CHECKS))
    assert found == []


def test_a_broken_file_is_unknown(box):
    (box / "alerts_sent.jsonl").write_text("not json\n", encoding="utf-8")
    assert W.run_watch(_watch(check="index_notice_own_accounts")).state == "unknown"
    (box / "scores.db").write_bytes(b"not a database" * 100)
    assert W.run_watch(_watch(check="renamed_identity")).state == "unknown"


def test_a_crashing_check_reports_only_the_error_type(monkeypatch):
    def boom(_watch):
        raise KeyError(f"/app/data/portfolio/{PLANTED_ID}/portfolio.json")
    monkeypatch.setitem(W.WATCH_CHECKS, "boom", boom)
    result = W.run_watch(_watch(check="boom"))
    assert result.state == "unknown" and "KeyError" in result.detail
    assert PLANTED_ID not in result.detail


# ---------------------------------------------------------------------------
# the Sunday report
# ---------------------------------------------------------------------------

def _registry(tmp_path, *watches: dict) -> Path:
    path = tmp_path / "milestones.yaml"
    path.write_text(yaml.safe_dump({"watches": list(watches)}), encoding="utf-8")
    return path


def _coded(wid, check, needed=1, deadline=date(2027, 1, 31)):
    return {"id": wid, "story": wid.rsplit("-", 1)[0], "title": "t", "check": check,
            "since": date(2026, 11, 1), "needed": needed, "deadline": deadline}


def _manual(wid, needs="read", **kw):
    row = {"id": wid, "story": wid.rsplit("-", 1)[0], "title": f"title of {wid}",
           "check": "manual_confirmation", "needs": needs, "action": "do it",
           "since": date(2026, 11, 1), "deadline": date(2026, 12, 31)}
    row.update(kw)
    return row


class Outbox:
    def __init__(self, delivered=True):
        self.delivered, self.batches = delivered, []

    def __call__(self, events, title):
        self.batches.append(events)
        return {"users": {"primary": {"emitted": len(events), "delivered": self.delivered}}}


@pytest.fixture()
def sunday(tmp_path, monkeypatch):
    results: dict[str, CheckResult] = {}
    monkeypatch.setattr(report_mod, "_REPORT_PATH", tmp_path / "watch_report.json")
    monkeypatch.setattr(report_mod, "_STATE_PATH", tmp_path / "watch_report_state.json")
    monkeypatch.setattr(report_mod, "run_watch",
                        lambda w: results.get(w.id) or CheckResult("pending", ""))
    outbox = Outbox()
    monkeypatch.setattr(report_mod, "_send", outbox)

    def use(*watches):
        monkeypatch.setattr(report_mod, "_REGISTRY_PATH", _registry(tmp_path, *watches))
    return use, results, outbox, tmp_path


def _result(state, occasions=0, violations=0, symbols=()):
    return CheckResult(state, "d", {"occasions": occasions, "needed": 5,
                                    "violations": violations, "what": "sales",
                                    "wrong": "left on the list", "symbols": list(symbols),
                                    "unreadable": []})


def test_one_message_names_every_open_watch_once(sunday):
    use, results, outbox, tmp = sunday
    use(_coded("A-1-W1", "c", 5), _coded("B-1-W1", "c", 5), _coded("C-1-W1", "c", 5),
        _manual("D-1-W1"), _manual("E-1-E1", needs="eyes"))
    results.update({"A-1-W1": _result("satisfied", 63, 0),
                    "B-1-W1": _result("failed", 6, 1, ["XYZ"]),
                    "C-1-W1": _result("pending", 2, 0)})
    out = report_mod.run_watch_report(now=SUNDAY)
    assert out["delivered"] and out["listed"] == 5
    [batch] = outbox.batches
    [event] = batch                                         # one message
    head = ("Production watches: 1 passed, 2 waiting, 1 need your eyes, 1 failed")
    assert event.headline == head and event.message.startswith(head + "\n")
    lines = event.message.splitlines()[1:]
    assert [ln.split(":")[0] for ln in lines] == [
        "B-1-W1", "A-1-W1", "E-1-E1", "D-1-W1", "C-1-W1"]  # failures first
    assert lines[0] == "B-1-W1: 6 sales, 1 left on the list (XYZ), FAILED"
    assert lines[1] == "A-1-W1: 63 sales, 0 left on the list, passed"
    assert lines[4] == "C-1-W1: 2 of 5 sales, 0 left on the list, waiting"
    saved = json.loads((tmp / "watch_report.json").read_text())
    assert saved["headline"] == head and saved["delivered"] is True
    assert [r["line"] for r in saved["watches"]] == lines


def test_a_passed_watch_is_named_once_then_silent(sunday):
    use, results, outbox, _ = sunday
    use(_coded("A-1-W1", "c"), _manual("D-1-W1"))
    results["A-1-W1"] = _result("satisfied", 5, 0)
    report_mod.run_watch_report(now=SUNDAY)
    report_mod.run_watch_report(now=SUNDAY + timedelta(days=7))
    assert "A-1-W1" in outbox.batches[0][0].message
    assert "A-1-W1" not in outbox.batches[1][0].message
    assert "D-1-W1" in outbox.batches[1][0].message
    # A later violation is news again, and so is a pass after it.
    results["A-1-W1"] = _result("failed", 6, 1)
    report_mod.run_watch_report(now=SUNDAY + timedelta(days=14))
    assert "A-1-W1" in outbox.batches[2][0].message
    results["A-1-W1"] = _result("satisfied", 6, 0)
    report_mod.run_watch_report(now=SUNDAY + timedelta(days=21))
    assert "A-1-W1" in outbox.batches[3][0].message


def test_a_pass_nobody_recorded_stays_counted_and_in_the_file(sunday):
    use, results, outbox, tmp = sunday
    use(_coded("A-1-W1", "c"))
    results["A-1-W1"] = _result("satisfied", 5, 0)
    report_mod.run_watch_report(now=SUNDAY)
    report_mod.run_watch_report(now=SUNDAY + timedelta(days=7))
    later = outbox.batches[1][0]
    assert "A-1-W1" not in later.message                        # named once only
    assert "1 passed earlier and not yet recorded" in later.headline
    saved = json.loads((tmp / "watch_report.json").read_text())
    [kept] = saved["passed_earlier"]
    assert kept["id"] == "A-1-W1" and kept["reported_on"] == "2026-11-29"
    # An unreadable week does not make the pass news again.
    results["A-1-W1"] = CheckResult("unknown", "the score history database is missing")
    report_mod.run_watch_report(now=SUNDAY + timedelta(days=14))
    results["A-1-W1"] = _result("satisfied", 6, 0)
    report_mod.run_watch_report(now=SUNDAY + timedelta(days=21))
    assert "A-1-W1" not in outbox.batches[3][0].message


def test_an_undelivered_pass_is_named_again(sunday):
    use, results, outbox, _ = sunday
    use(_coded("A-1-W1", "c"))
    results["A-1-W1"] = _result("satisfied", 5, 0)
    outbox.delivered = False
    assert report_mod.run_watch_report(now=SUNDAY)["delivered"] is False
    outbox.delivered = True
    report_mod.run_watch_report(now=SUNDAY + timedelta(days=7))
    assert "A-1-W1" in outbox.batches[1][0].message


def test_nothing_open_sends_nothing(sunday):
    use, _, outbox, tmp = sunday
    use()
    assert report_mod.run_watch_report(now=SUNDAY)["listed"] == 0
    assert outbox.batches == []
    assert json.loads((tmp / "watch_report.json").read_text())["watches"] == []


def test_a_broken_watch_list_is_said_not_skipped(sunday, monkeypatch):
    _, _, outbox, tmp = sunday
    bad = tmp / "bad.yaml"
    bad.write_text("watches: [{id: X}]", encoding="utf-8")
    monkeypatch.setattr(report_mod, "_REGISTRY_PATH", bad)
    report_mod.run_watch_report(now=SUNDAY)
    [[event]] = outbox.batches
    assert event.severity == "critical" and "no report this week" in event.message


def test_the_report_holds_no_account_id_email_or_raw_line(box, tmp_path, monkeypatch):
    """The real checks over planted data: an account id in a folder name, an
    email address in a broken line, and an exception that carries a path."""
    store = _portfolio()
    _sale(store, "AAA", SINCE + timedelta(days=1))
    _managed(("AAA", "held", True))
    broken = Path(settings.PORTFOLIO_DATA_DIR) / PLANTED_ID
    broken.mkdir(parents=True)
    (broken / "portfolio.json").write_text("{" + PLANTED_TEXT, encoding="utf-8")
    (box / "alerts_sent.jsonl").write_text(
        json.dumps({"kind": "index_inclusion", "date": "2026-11-09", "symbol": "ZZZ",
                    "user_id": PLANTED_ID, "message": PLANTED_TEXT}) + "\n" + PLANTED_TEXT
        + "\n", encoding="utf-8")

    def boom(_watch):
        raise RuntimeError(f"{PLANTED_ID} {PLANTED_TEXT}")
    monkeypatch.setitem(W.WATCH_CHECKS, "boom", boom)
    monkeypatch.setattr(report_mod, "_REGISTRY_PATH", _registry(
        tmp_path, _coded("A-1-W1", "sold_out_leaves_managed"),
        _coded("B-1-W1", "index_notice_own_accounts"), _coded("C-1-W1", "boom"),
        _coded("D-1-W1", "renamed_identity")))
    monkeypatch.setattr(report_mod, "_REPORT_PATH", tmp_path / "watch_report.json")
    monkeypatch.setattr(report_mod, "_STATE_PATH", tmp_path / "state.json")
    outbox = Outbox()
    monkeypatch.setattr(report_mod, "_send", outbox)
    report_mod.run_watch_report(now=SUNDAY)
    [[event]] = outbox.batches
    everything = event.model_dump_json() + (tmp_path / "watch_report.json").read_text()
    assert PLANTED_ID not in everything and PLANTED_TEXT not in everything
    assert "could not be read" in everything


# ---------------------------------------------------------------------------
# the daily run: a violation alerts at once, and nothing else about a watch does
# ---------------------------------------------------------------------------

def test_only_a_violation_alerts_daily_and_then_weekly():
    manual = _watch("M-1-W1", deadline=date(2026, 11, 2))          # long past it
    coded = _watch("C-1-W1", check="renamed_identity")
    state: dict = {}
    sent = []
    day0 = datetime(2026, 12, 1, 6, 30, tzinfo=IST)
    states = ["pending", "unknown", "failed"] + ["failed"] * 13
    for offset, s in enumerate(states):
        notes, records = evaluate_watches(
            [manual, coded], {manual.id: CheckResult("pending", ""),
                              coded.id: CheckResult(s, "1 of 1 x, 1 wrong")},
            day0 + timedelta(days=offset), state)
        state = {"watches": records}
        sent += [(offset, n.milestone_id, n.severity) for n in notes]
    assert sent == [(2, "C-1-W1", "critical"), (9, "C-1-W1", "critical")]


def test_more_violations_or_another_stock_alert_the_next_morning():
    w = _watch("C-1-W1", check="sold_out_leaves_managed")
    day0 = datetime(2026, 12, 1, 6, 30, tzinfo=IST)
    seen = [(1, ["AAA"]), (1, ["AAA"]), (2, ["AAA", "BBB"]), (2, ["AAA", "BBB"]),
            (2, ["AAA", "CCC"]), (1, ["AAA"])]
    state, sent = {}, []
    for offset, (count, symbols) in enumerate(seen):
        result = CheckResult("failed", "d", {"violations": count, "symbols": symbols})
        notes, records = evaluate_watches([w], {w.id: result},
                                          day0 + timedelta(days=offset), state)
        state = {"watches": records}
        sent += [offset for _ in notes]
    assert sent == [0, 2, 4]


def test_a_bad_watch_state_does_not_silence_the_watchdog(tmp_path, monkeypatch):
    path = tmp_path / "milestones.yaml"
    path.write_text("invariants:\n  - {id: x, kind: invariant, title: t, "
                    "check: manual_confirmation}\n" + yaml.safe_dump(
                        {"watches": [_coded("A-1-W1", "boom")]}), encoding="utf-8")
    state_path = tmp_path / "watchdog_state.json"
    state_path.write_text(json.dumps({"watches": None}), encoding="utf-8")
    monkeypatch.setattr(R, "_REGISTRY_PATH", path)
    monkeypatch.setattr(R, "_STATE_PATH", state_path)
    monkeypatch.setitem(W.WATCH_CHECKS, "boom", lambda w: W.Tally(1, 1, "sales", "left"))
    sent = []
    monkeypatch.setattr(R, "_broadcast", lambda events, title: sent.extend(events))
    R.run_watchdog(now=datetime(2026, 12, 2, 6, 30, tzinfo=IST))
    assert any(e.kind.startswith("watchdog_x_") for e in sent)
    assert json.loads(state_path.read_text())["watches"] == {}


def test_the_daily_watchdog_sends_a_watchs_violation(tmp_path, monkeypatch):
    reg = _registry(tmp_path, _coded("A-1-W1", "boom"), _manual("D-1-W1"))
    monkeypatch.setattr(R, "_REGISTRY_PATH", reg)
    monkeypatch.setattr(R, "_STATE_PATH", tmp_path / "watchdog_state.json")
    monkeypatch.setitem(W.WATCH_CHECKS, "boom",
                        lambda w: W.Tally(1, 1, "sales", "left", ("XYZ",)))
    sent = []
    monkeypatch.setattr(R, "_broadcast", lambda events, title: sent.extend(events))
    wednesday = datetime(2026, 12, 2, 6, 30, tzinfo=IST)
    assert R.run_watchdog(now=wednesday)["notified"] == 1
    [event] = sent
    assert event.severity == "critical" and "A-1-W1" in event.message and "XYZ" in event.message
    assert R.run_watchdog(now=wednesday + timedelta(days=1))["notified"] == 0


def test_a_violation_that_could_not_be_sent_is_sent_next_run(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "_REGISTRY_PATH", _registry(tmp_path, _coded("A-1-W1", "boom")))
    monkeypatch.setattr(R, "_STATE_PATH", tmp_path / "watchdog_state.json")
    monkeypatch.setitem(W.WATCH_CHECKS, "boom", lambda w: W.Tally(1, 1, "sales", "left"))

    def down(events, title):
        raise RuntimeError("down")
    monkeypatch.setattr(R, "_broadcast", down)
    wednesday = datetime(2026, 12, 2, 6, 30, tzinfo=IST)
    R.run_watchdog(now=wednesday)
    sent = []
    monkeypatch.setattr(R, "_broadcast", lambda events, title: sent.extend(events))
    assert R.run_watchdog(now=wednesday + timedelta(days=1))["notified"] == 1


def test_a_broken_watch_list_leaves_the_other_entries_running(tmp_path, monkeypatch):
    path = tmp_path / "milestones.yaml"
    path.write_text("invariants:\n  - {id: x, kind: invariant, title: t, "
                    "check: manual_confirmation}\nwatches:\n  - {id: bad}\n",
                    encoding="utf-8")
    monkeypatch.setattr(R, "_REGISTRY_PATH", path)
    monkeypatch.setattr(R, "_STATE_PATH", tmp_path / "watchdog_state.json")
    sent = []
    monkeypatch.setattr(R, "_broadcast", lambda events, title: sent.extend(events))
    out = R.run_watchdog(now=datetime(2026, 12, 2, 6, 30, tzinfo=IST))
    kinds = [e.kind for e in sent]
    assert out["evaluated"] == 1 and "watchdog_watches_broken" in kinds
    assert any(k.startswith("watchdog_x_") for k in kinds)


# ---------------------------------------------------------------------------
# the registry and the scheduler
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("change, words", [
    ({"since": "2026-11-01T09:00:00"}, "since"),                   # text, no offset
    ({"since": datetime(2026, 11, 1, 9, 0)}, "UTC offset"),
    ({"needs": None}, "needs"),
    ({"needed": 3}, "takes no 'needed'"),
    ({"action": ""}, "action"),
    ({"deadline": date(2026, 10, 1)}, "before since"),
    ({"surprise": 1}, "unknown field"),
])
def test_a_malformed_watch_is_refused(tmp_path, change, words):
    row = _manual("A-1-W1")
    row.update(change)
    with pytest.raises(RegistryError, match=words):
        load_watches(_registry(tmp_path, {k: v for k, v in row.items() if v is not None}))


@pytest.mark.parametrize("needed", [None, 0, True, "5"])
def test_a_coded_watch_needs_a_whole_number(tmp_path, needed):
    row = _coded("A-1-W1", "renamed_identity")
    row["needed"] = needed
    if needed is None:
        del row["needed"]
    with pytest.raises(RegistryError, match="needed"):
        load_watches(_registry(tmp_path, row))


def test_two_watches_cannot_share_an_id(tmp_path):
    with pytest.raises(RegistryError, match="duplicate"):
        load_watches(_registry(tmp_path, _manual("A-1-W1"), _manual("A-1-W1")))


def test_the_repositorys_watches_load_and_name_real_checks():
    found = load_watches(REPO / "config" / "milestones.yaml")
    assert found
    for w in found:
        assert w.manual or w.check in W.WATCH_CHECKS, w.id
        if w.needs == "eyes" and w.id != "FIX-032-W1":    # a probe, not a screen
            assert "Guide " in w.action, f"{w.id}: an eyes watch names its guide case"


def test_the_report_job_is_sunday_20_00_ist():
    from services.scheduler.python.scheduler import AutomobileScheduler
    job = AutomobileScheduler()._scheduler.get_job("watch_report")
    fields = {f.name: str(f) for f in job.trigger.fields}
    assert (fields["day_of_week"], fields["hour"], fields["minute"]) == ("sun", "20", "0")
    assert str(job.trigger.timezone) == "Asia/Kolkata"


def test_the_report_job_never_raises(monkeypatch):
    from services.scheduler.python.scheduler import AutomobileScheduler

    def boom():
        raise RuntimeError("boom")
    monkeypatch.setattr(report_mod, "run_watch_report", boom)
    AutomobileScheduler()._watch_report_job()


# ---------------------------------------------------------------------------
# the guard
# ---------------------------------------------------------------------------

def _state(status="done", verification="pending_observation", evidence="", rows=()):
    return {"tasks": [{"id": "PR-900", "status": status,
                       "production_verification": {"status": verification,
                                                   "evidence": evidence}}],
            "pending_production_checks": list(rows)}


ROW = {"id": "PR-900-W1", "story": "PR-900", "status": "pending", "due_ist": "Tue 1 Dec"}
KNOWN = set(W.WATCH_CHECKS)


def test_the_guard_fails_a_done_story_with_no_watch():
    found = check_watches.problems(_state(), [], KNOWN)
    assert len(found) == 1 and found[0].startswith("PR-900:")


@pytest.mark.parametrize("verification", ["verified", "not_applicable", "passed", "closed"])
def test_a_final_status_needs_no_watch(verification):
    assert check_watches.problems(_state(verification=verification), [], KNOWN) == []


def test_a_story_not_done_needs_no_watch():
    assert check_watches.problems(_state(status="todo"), [], KNOWN) == []


def test_a_done_story_without_any_verification_field_needs_a_watch():
    state = {"tasks": [{"id": "PR-900", "status": "done"}]}
    assert len(check_watches.problems(state, [], KNOWN)) == 1


def test_a_failed_watch_needs_its_follow_up_named():
    bare = _state(verification="failed", evidence="it broke (evidence/PR-900.md)")
    assert len(check_watches.problems(bare, [], KNOWN)) == 1
    for named in ("Low: BACKLOG B-68", "fixed by card FIX-040"):
        assert check_watches.problems(
            _state(verification="failed", evidence=named), [], KNOWN) == []


def test_a_row_and_its_watch_satisfy_the_guard():
    watch = _watch("PR-900-W1")
    watch = Watch(**{**watch.__dict__, "story": "PR-900"})
    assert check_watches.problems(_state(rows=[ROW]), [watch], KNOWN) == []


def test_an_undated_row_does_not_cover_a_done_story():
    undated = dict(ROW, due_ist="")
    found = check_watches.problems(_state(rows=[undated]), [], KNOWN)
    assert any(p.startswith("PR-900: done with production status") for p in found)


def test_a_row_with_another_open_status_stays_open():
    watch = Watch(**{**_watch("PR-900-W1").__dict__, "story": "PR-900"})
    blocked = dict(ROW, status="blocked")
    assert check_watches.problems(_state(rows=[blocked]), [watch], KNOWN) == []
    settled = dict(ROW, status="passed")
    assert any("no open row" in p for p in
               check_watches.problems(_state(rows=[settled]), [watch], KNOWN))


def test_the_guard_keeps_rows_and_watches_the_same():
    watch = Watch(**{**_watch("PR-900-W1").__dict__, "story": "PR-900"})
    no_entry = check_watches.problems(_state(rows=[ROW]), [], KNOWN)
    assert any("Sunday report would not name it" in p for p in no_entry)
    no_row = check_watches.problems(_state(), [watch], KNOWN)
    assert any("no open row" in p for p in no_row)
    other = Watch(**{**watch.__dict__, "story": "PR-901"})
    assert any("names PR-901" in p for p in
               check_watches.problems(_state(rows=[ROW]), [other], KNOWN))
    unknown = Watch(**{**watch.__dict__, "check": "no_such_check", "needed": 1, "needs": ""})
    assert any("unknown check" in p for p in
               check_watches.problems(_state(rows=[ROW]), [unknown], KNOWN))


def test_the_repository_passes_the_guard():
    assert check_watches.main() == 0


def test_ci_runs_the_guard():
    workflow = yaml.safe_load((REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    runs = [step.get("run", "") for step in workflow["jobs"]["guards"]["steps"]]
    assert "python scripts/ci/check_watches.py" in runs
