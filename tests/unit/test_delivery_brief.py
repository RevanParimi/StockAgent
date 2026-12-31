"""Compass Phase C — morning brief: assembly, rendering, run gating (spec §7)."""
from datetime import date
from unittest.mock import patch

import pytest

import core.delivery.brief as br
from core.portfolio.store import PortfolioStore


@pytest.fixture(autouse=True)
def _isolated_ipo_ledger(tmp_path, monkeypatch):
    """Every test in this module gets its own throwaway IPO signal ledger,
    never the repo's real data/ipo/. IpoSignalStore.__init__ mkdirs its
    base_dir on construction, and a test that (even accidentally) appends to
    the default path can write a plausible, real-timestamped, but fabricated
    row into the same directory as data/ipo/ipo_history.jsonl — the P1
    historical spine, gitignored and expensive to rebuild. This is the ONLY
    place in this test module that may construct an IpoSignalStore pointed
    at the default path (it isn't — it points at tmp_path), so any new test
    that reaches _ipo_watch()/_ipo_ledger_snapshots() is isolated by default
    without having to remember to do it itself.
    """
    from core.ipo.signals import IpoSignalStore
    store = IpoSignalStore(base_dir=str(tmp_path / "ipo_ledger"))
    monkeypatch.setattr(br, "_ipo_signal_store", lambda: store)
    return store


@pytest.fixture(autouse=True)
def _no_market_fetch(monkeypatch):
    """PR-003: the brief's "Before the open" figures come from Yahoo. No test
    here may reach it; the market line has its own fixture-frame tests."""
    monkeypatch.setattr(br, "_before_the_open", lambda on: [])


def _digest():
    return {"date": "2026-07-08", "user_id": "u1", "portfolio_value": 110000.0,
            "cost_basis": 100000.0, "total_pnl_pct": 10.0,
            "holdings": [
                {"symbol": "OLDCO", "verdict": "EXIT", "close": 80.0,
                 "pnl_pct": -15.0, "reason": "stop breached", "notes": []},
                {"symbol": "GOODCO", "verdict": "HOLD", "close": 210.0,
                 "pnl_pct": 22.0, "reason": "thesis intact", "notes": []},
            ],
            "escalations": ["OLDCO"]}


def _mk_store(tmp_path, with_digest=True):
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    if with_digest:
        store.save_digest(_digest())
    return store


def test_a_top_up_nse_refused_says_so_beside_add_more(tmp_path, monkeypatch):
    """FIX-025: the digest's row keeps its ADD verdict, and the brief must not
    read as if shares were bought."""
    why = "top-up skipped: under LT-ASM in NSE's surveillance report of 2026-11-03"
    store = _mk_store(tmp_path, with_digest=False)
    store.save_digest({**_digest(), "holdings": [
        {"symbol": "RAILCO", "verdict": "ADD", "close": 800.0, "pnl_pct": 100.0,
         "reason": "envelope up", "notes": [], "top_up_skipped": why},
        {"symbol": "PLAIN", "verdict": "ADD", "close": 100.0, "pnl_pct": 1.0,
         "reason": "envelope up", "notes": []}]})
    monkeypatch.setattr(br, "_narrate_brief", lambda b: "h")
    monkeypatch.setattr(br, "_read_regime", lambda: {})
    monkeypatch.setattr(br, "_overnight_items", lambda on, recent: ([], {}))
    monkeypatch.setattr(br, "_shelf_events_since", lambda since: [])
    monkeypatch.setattr(br, "_earnings_soon", lambda symbols, on: [])
    monkeypatch.setattr(br, "_ipo_watch", lambda on=None: [])
    monkeypatch.setattr(br, "upcoming_lockin_alerts", lambda on, symbols=None: [])
    brief = br.build_morning_brief("u1", date(2026, 7, 9), store=store)
    assert [f["reason"] for f in brief["advisor_flags"]] == [f"envelope up ({why})", "envelope up"]
    assert f"RAILCO  Add more — envelope up ({why})" in br.render_brief_text(brief)


def test_build_brief_assembles_sections(tmp_path, monkeypatch):
    store = _mk_store(tmp_path)
    monkeypatch.setattr(br, "_narrate_brief", lambda b: "Deterministic headline.")
    monkeypatch.setattr(br, "_read_regime", lambda: {"label": "RISK_OFF"})
    monkeypatch.setattr(br, "_overnight_items", lambda on, recent: (
        [{"headline": "Fed shock", "severity": "HIGH"}], {}))
    monkeypatch.setattr(br, "_shelf_events_since", lambda since: [
        {"event": "added", "symbol": "NEWCO", "detail": "conviction=0.72"}])
    monkeypatch.setattr(br, "_earnings_soon", lambda symbols, on: [
        {"symbol": "GOODCO", "date": "2026-07-10"}])
    monkeypatch.setattr(br, "_ipo_watch", lambda on=None: [
        {"symbol": "SOON", "company": "Soon Ltd", "status": "upcoming"}])
    monkeypatch.setattr(br, "upcoming_lockin_alerts", lambda on, symbols=None: [])

    brief = br.build_morning_brief("u1", date(2026, 7, 9), store=store)
    assert brief["kind"] == "morning_brief" and brief["date"] == "2026-07-09"
    assert brief["portfolio"]["total_pnl_pct"] == 10.0
    assert brief["advisor_flags"] == [
        {"symbol": "OLDCO", "verdict": "EXIT", "reason": "stop breached",
         "notes": [], "switch_candidate": ""}]
    assert brief["regime"]["label"] == "RISK_OFF"
    assert brief["overnight"][0]["headline"] == "Fed shock"
    assert brief["discovery_adds"][0]["symbol"] == "NEWCO"
    assert brief["earnings_soon"][0]["symbol"] == "GOODCO"
    assert brief["headline"] == "Deterministic headline."

    text = br.render_brief_text(brief)
    for token in ("Deterministic headline.", "OLDCO", "Consider exiting", "Cautious", "NEWCO"):
        assert token in text


def test_build_brief_survives_missing_everything(tmp_path, monkeypatch):
    store = _mk_store(tmp_path, with_digest=False)
    monkeypatch.setattr(br, "_narrate_brief", lambda b: "h")
    # Settings-backed collectors: point at empty tmp subdirs so the
    # "missing file" branches genuinely run, hermetically (no real repo data).
    monkeypatch.setattr(br.settings, "PREDICTION_DATA_DIR", str(tmp_path / "predictions"))
    monkeypatch.setattr(br.settings, "DISCOVERY_DATA_DIR", str(tmp_path / "discovery"))
    # Collectors backed by hardcoded module-level cache paths (no settings
    # attribute to redirect) must be stubbed directly to avoid touching real
    # repo data (data/macro_news, data/market_cache/*).
    monkeypatch.setattr(br, "_overnight_items", lambda *a, **k: ([], {}))
    monkeypatch.setattr(br, "_earnings_soon", lambda *a, **k: [])
    monkeypatch.setattr(br, "_ipo_watch", lambda *a, **k: [])
    monkeypatch.setattr(br, "upcoming_lockin_alerts", lambda on, symbols=None: [])
    brief = br.build_morning_brief("u1", date(2026, 7, 9), store=store)
    assert brief["portfolio"] is None and brief["advisor_flags"] == []
    assert isinstance(br.render_brief_text(brief), str)


def test_run_skips_non_trading_day(monkeypatch):
    monkeypatch.setattr(br, "is_trading_day", lambda d: False)
    out = br.run_morning_brief(on=date(2026, 7, 12))
    assert out == {"status": "not_trading_day"}


def test_run_builds_saves_delivers(tmp_path, monkeypatch):
    monkeypatch.setattr(br, "is_trading_day", lambda d: True)
    monkeypatch.setattr(br, "active_user_ids", lambda: ["u1"])
    monkeypatch.setattr(br.settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(br.settings, "PREDICTION_DATA_DIR", str(tmp_path / "predictions"))
    monkeypatch.setattr(br.settings, "DISCOVERY_DATA_DIR", str(tmp_path / "discovery"))
    _mk_store(tmp_path)
    monkeypatch.setattr(br, "_narrate_brief", lambda b: "h")
    monkeypatch.setattr(br, "_overnight_items", lambda *a, **k: ([], {}))
    monkeypatch.setattr(br, "_earnings_soon", lambda *a, **k: [])
    monkeypatch.setattr(br, "_ipo_watch", lambda *a, **k: [])
    monkeypatch.setattr(br, "upcoming_lockin_alerts",
                        lambda on, symbols=None: [])
    with patch.object(br, "deliver", return_value={"delivered": True}) as m:
        out = br.run_morning_brief(on=date(2026, 7, 9))
    assert out["status"] == "completed" and out["users"] == 1
    assert m.call_count == 1
    saved = PortfolioStore(user_id="u1", base_dir=str(tmp_path)).load_latest_brief()
    assert saved and saved["date"] == "2026-07-09"


def test_overnight_items_read_cache_title_field(monkeypatch):
    # Cache entries carry "title" (macro_news_cache schema); the 2026-07-17
    # brief rendered three blank "Overnight:" lines because the collector
    # read a nonexistent "headline" key. Empty/missing titles are dropped.
    class _FakeCache:
        def entries_fetched(self, start, end, severities):
            return [
                {"title": "Fed shock", "severity": "HIGH", "published_date": "2026-07-17"},
                {"title": "", "severity": "HIGH", "published_date": "2026-07-17"},
                {"severity": "HIGH", "published_date": "2026-07-17"},
                {"title": "RBI policy surprise", "severity": "HIGH",
                 "published_date": "2026-07-17"},
            ]

    import services.background.macro_news_cache as mnc
    monkeypatch.setattr(mnc, "MacroNewsCache", _FakeCache)
    items, _ = br._overnight_items(date(2026, 7, 17), [])
    assert [(i["headline"], i["severity"]) for i in items] == [
        ("Fed shock", "HIGH"), ("RBI policy surprise", "HIGH")]


def test_run_brief_delivers_inbox_deeplink(tmp_path, monkeypatch):
    from core.config import settings
    captured = {}
    monkeypatch.setattr(br, "is_trading_day", lambda on: True)
    monkeypatch.setattr(br, "active_user_ids", lambda: ["u1"])
    monkeypatch.setattr(br, "build_morning_brief",
                        lambda uid, on, store=None, markets=None: {"date": on.isoformat(),
                                                     "kind": "morning_brief",
                                                     "lockin_flags": []})
    monkeypatch.setattr(br, "render_brief_text", lambda b: "text")
    monkeypatch.setattr(br, "deliver",
                        lambda *a, **k: captured.update(k) or {"delivered": True})
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    br.run_morning_brief(date(2026, 7, 22))
    assert captured["url"] == "/#/inbox/brief"


# --------------------------------------------------------------------------
# Redesign 2026-07-27: sectioned layout, plain-English, dedup, %-confidence
# --------------------------------------------------------------------------

def test_brief_settings_have_defaults():
    from core.config import settings
    assert settings.DELIVERY_BRIEF_MAX_OVERNIGHT == 3
    assert settings.DELIVERY_BRIEF_OVERNIGHT_DEDUP_THRESHOLD == 0.6
    assert settings.DELIVERY_BRIEF_OVERNIGHT_MAXLEN == 240
    assert settings.DELIVERY_BRIEF_MAX_IDEAS == 5
    assert settings.DELIVERY_BRIEF_IDEA_REASON_MAXLEN == 180
    assert settings.DELIVERY_BRIEF_MAX_IPOS == 3


def test_pct_formats_conviction():
    assert br._pct(0.654) == "65%"
    assert br._pct(0.62) == "62%"
    assert br._pct(None) == "" and br._pct("x") == ""


def test_first_sentence_ignores_decimals():
    thesis = "Acme has 65% EBITDA margin and INR 547.86cr revenue. The next line."
    assert br._first_sentence(thesis, 180) == "Acme has 65% EBITDA margin and INR 547.86cr revenue."


def test_first_sentence_caps_length():
    assert br._first_sentence("word " * 60, 40).endswith("…")
    assert br._first_sentence("", 40) == ""


def test_clean_headline_trims_overlong_at_word_boundary():
    out = br._clean_headline("a " * 200, 20)
    assert len(out) <= 21 and out.endswith("…") and not out.endswith(" …")


def test_regime_and_verdict_maps():
    assert br._REGIME_PLAIN["RISK_OFF"][0] == "Cautious"
    assert {"MACRO_CRISIS", "RISK_OFF", "MOMENTUM_EXTENDED", "RISK_ON",
            "OVERSOLD", "NORMAL"} <= set(br._REGIME_PLAIN)
    assert br._VERDICT_PLAIN["EXIT"] == "Consider exiting"


def test_overnight_prefers_summary_over_truncated_title(monkeypatch):
    class _Fake:
        def entries_fetched(self, start, end, severities):
            return [{"title": "Rupee rallies amid Middle East con",
                     "summary": "The rupee rallied after the RBI eased rules for foreign investors.",
                     "severity": "HIGH", "published_date": "2026-07-20"}]
    import services.background.macro_news_cache as mnc
    monkeypatch.setattr(mnc, "MacroNewsCache", _Fake)
    items, _ = br._overnight_items(date(2026, 7, 20), [])
    assert items[0]["headline"] == "The rupee rallied after the RBI eased rules for foreign investors."


def test_overnight_dedups_same_story(monkeypatch):
    class _Fake:
        def entries_fetched(self, start, end, severities):
            return [
                {"summary": "RBI raised equity investment limits for NRIs and OCIs.",
                 "severity": "HIGH", "published_date": "2026-07-20"},
                {"summary": "RBI raised equity investment limits for NRIs and OCIs, boosting inflows.",
                 "severity": "HIGH", "published_date": "2026-07-20"},
                {"summary": "SEBI to launch corporate bond index derivatives.",
                 "severity": "HIGH", "published_date": "2026-07-20"},
            ]
    import services.background.macro_news_cache as mnc
    monkeypatch.setattr(mnc, "MacroNewsCache", _Fake)
    items, _ = br._overnight_items(date(2026, 7, 20), [])
    heads = [i["headline"] for i in items]
    assert len(heads) == 2
    assert "RBI raised equity investment limits for NRIs and OCIs, boosting inflows." in heads
    assert any("SEBI" in h for h in heads)


def test_ipo_dedups_by_symbol(monkeypatch):
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {
        "current": [{"symbol": "LSR", "company": "Laser", "status": "current", "total_x": 8.2}],
        "upcoming": [{"symbol": "LSR", "company": "Laser", "status": "upcoming"},
                     {"symbol": "KUS", "company": "Kusum", "status": "upcoming"}]})
    rows = br._ipo_watch()
    assert [r["symbol"] for r in rows] == ["LSR", "KUS"]
    assert rows[0]["total_x"] == 8.2


def test_ipo_demand_string():
    assert br._ipo_demand({"total_x": 8.2, "qib_x": 12.0, "retail_x": 3.0}) == "8.2× overall (QIB 12×, retail 3×)"
    assert br._ipo_demand({}) == "demand data pending"


def test_ipo_demand_qualifies_nse_only_total():
    """A total_x that only ever came from the raw feed (noOfTime) is the
    NSE-only figure — under-reporting vs the all-exchange number the market
    quotes, by 52% on the branch's own MOLBIO fixture. It must render
    qualified, not as a bare (and silently wrong) number (Finding 3)."""
    assert br._ipo_demand({"total_x": 2.05, "total_x_nse_only": True}) == "2.05× overall (NSE only)"
    assert br._ipo_demand({"total_x": 2.05, "total_x_nse_only": False}) == "2.05× overall"
    assert br._ipo_demand({"total_x": 2.05}) == "2.05× overall"


def test_ipo_demand_renders_the_cutoff_share():
    """Fetched, cached and threaded into every brief row since P0 — and never
    once rendered (§9b). It is an official froth measure (spec §3)."""
    line = br._ipo_demand({"total_x": 12.4, "qib_x": 28.0, "retail_x": 6.0,
                           "cutoff_share": 0.4633})
    assert line == "12.4× overall (QIB 28×, retail 6×) · 46% at cut-off"


def test_ipo_demand_renders_the_demand_delta():
    line = br._ipo_demand({"total_x": 12.4, "demand_delta": 3.1})
    assert line == "12.4× overall · +3.1× since last update"


def test_ipo_demand_renders_a_negative_delta_with_one_sign():
    """`:+g` must not produce '--0.4'. Demand can fall between passes when NSE
    revises a category."""
    line = br._ipo_demand({"total_x": 12.4, "demand_delta": -0.4})
    assert line == "12.4× overall · -0.4× since last update"


def test_ipo_demand_omits_every_absent_clause():
    """Dark-signal: absent means omitted, never zero."""
    assert br._ipo_demand({"total_x": 12.4}) == "12.4× overall"
    assert br._ipo_demand({"total_x": 12.4, "cutoff_share": None,
                           "demand_delta": None}) == "12.4× overall"


def test_ipo_demand_still_reports_pending_with_nothing_at_all():
    assert br._ipo_demand({}) == "demand data pending"


def test_ipo_demand_keeps_the_nse_only_qualifier():
    """P0 behaviour that must not regress: an NSE-only total is a WRONG
    number if shown unqualified, not merely an incomplete one."""
    assert br._ipo_demand({"total_x": 2.05, "total_x_nse_only": True}) == \
        "2.05× overall (NSE only)"


def test_ipo_watch_pulls_institutional_split_from_bid_ladder(monkeypatch):
    """_ipo_watch's row-building wiring (dom_fi_x/fii_x/mutual_fund_x out of
    bid_ladder["combined"]) had no direct test — every prior test exercised
    _ipo_demand with hand-built dicts, never the code that produces them."""
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {
        "current": [{"symbol": "LADCO", "company": "Ladder Co", "status": "current",
                     "total_x": 5.0,
                     "bid_ladder": {"combined": {"dom_fi": 1.1, "fii": 2.2,
                                                  "mutual_fund": 3.3}}}],
        "upcoming": []})
    row = br._ipo_watch()[0]
    assert row["dom_fi_x"] == 1.1
    assert row["fii_x"] == 2.2
    assert row["mutual_fund_x"] == 3.3


def test_ipo_watch_computes_demand_delta_from_two_captures(_isolated_ipo_ledger, monkeypatch):
    """End-to-end through the real ledger (pointed at tmp_path by the autouse
    fixture): two stored snapshots for the same symbol must produce a real,
    non-None demand_delta on the row _ipo_watch returns.

    The row must be genuinely OPEN on `on` (I4 suppresses the delta on every
    other state), so issue_start/issue_end bracket the fixed `on` date passed
    below rather than relying on the real date.today()."""
    from core.ipo.signals import IpoSignalSnapshot
    _isolated_ipo_ledger.append(IpoSignalSnapshot(
        symbol="DELCO", captured_at="2026-08-10T09:00:00Z", combined={"total": 3.0}))
    _isolated_ipo_ledger.append(IpoSignalSnapshot(
        symbol="DELCO", captured_at="2026-08-10T17:00:00Z", combined={"total": 5.5}))
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {
        "current": [{"symbol": "DELCO", "company": "Delco", "status": "current",
                     "issue_start": "2026-08-10", "issue_end": "2026-08-13",
                     "total_x": 5.5}],
        "upcoming": []})
    row = br._ipo_watch(on=date(2026, 8, 12))[0]
    assert row["state"] == "open"
    assert row["demand_delta"] == 2.5


def test_ipo_watch_suppresses_demand_delta_on_a_closed_issue(_isolated_ipo_ledger, monkeypatch):
    """I4: carry-forward keeps a closed issue's ladder frozen at its last live
    reading, and content-dedup correctly stops the ledger from growing new
    rows for it — so a naive demand_delta would freeze at the last two live
    readings and print e.g. '+2.5x since last update' every morning next to
    'bidding closed — awaiting listing', forever. Must render as None."""
    from core.ipo.signals import IpoSignalSnapshot
    _isolated_ipo_ledger.append(IpoSignalSnapshot(
        symbol="DELCO", captured_at="2026-08-10T09:00:00Z", combined={"total": 3.0}))
    _isolated_ipo_ledger.append(IpoSignalSnapshot(
        symbol="DELCO", captured_at="2026-08-10T17:00:00Z", combined={"total": 5.5}))
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {
        "current": [{"symbol": "DELCO", "company": "Delco", "status": "current",
                     "issue_start": "2026-08-08", "issue_end": "2026-08-10",
                     "total_x": 5.5}],
        "upcoming": []})
    # `on` is AFTER issue_end, so the issue is closed, not open.
    row = br._ipo_watch(on=date(2026, 8, 12))[0]
    assert row["state"] == "closed"
    assert row["demand_delta"] is None


def test_ipo_watch_suppresses_demand_delta_for_an_nse_only_total(_isolated_ipo_ledger, monkeypatch):
    """I5: demand_delta is always computed from the all-exchange `combined`
    ledger rows, but total_x can be the NSE-only figure when the all-exchange
    total was nulled by _reject_placeholder_total (observed live on IGIL).
    Showing both together mixes two different scales in one clause — must
    suppress the delta rather than print a wrong-scale number."""
    from core.ipo.signals import IpoSignalSnapshot
    _isolated_ipo_ledger.append(IpoSignalSnapshot(
        symbol="IGIL", captured_at="2026-08-10T09:00:00Z", combined={"total": 3.0}))
    _isolated_ipo_ledger.append(IpoSignalSnapshot(
        symbol="IGIL", captured_at="2026-08-10T17:00:00Z", combined={"total": 5.5}))
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {
        "current": [{"symbol": "IGIL", "company": "IGIL", "status": "current",
                     "issue_start": "2026-08-10", "issue_end": "2026-08-13",
                     "total_x": 31.5, "total_x_nse_only": True}],
        "upcoming": []})
    row = br._ipo_watch(on=date(2026, 8, 12))[0]
    assert row["state"] == "open"
    assert row["total_x_nse_only"] is True
    assert row["demand_delta"] is None


def test_ipo_watch_survives_a_ledger_that_raises_on_read(monkeypatch):
    """Never-raise guarantee, proven rather than assumed: an IpoSignalStore
    that blows up on load_all() must degrade demand_delta to None on every
    row WITHOUT dropping the row or the IPO section.

    BOOMCO must be genuinely OPEN (issue_start/issue_end bracketing `on`,
    passed explicitly): with no window fields the row's state is 'unknown',
    and the I4 gate (state == 'open') would then force demand_delta to None
    on state alone — passing this test even if the ledger-raise degradation
    in _ipo_ledger_snapshots's try/except broke outright. An open state keeps
    that gate open, so the assertion still depends on the thing it claims to
    test.
    """
    def _boom():
        raise OSError("ledger unreadable")
    monkeypatch.setattr(br, "_ipo_signal_store", _boom)
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {
        "current": [{"symbol": "BOOMCO", "company": "Boom Co", "status": "current",
                     "issue_start": "2026-08-10", "issue_end": "2026-08-13",
                     "total_x": 4.0}],
        "upcoming": []})
    rows = br._ipo_watch(on=date(2026, 8, 12))
    assert rows[0]["symbol"] == "BOOMCO"
    assert rows[0]["state"] == "open"
    assert rows[0]["demand_delta"] is None


def test_ipo_ledger_loaded_once_per_ipo_watch_call(monkeypatch):
    """Performance regression guard: _ipo_watch must build the ledger ONCE
    and index it, not re-read the file once per row (the pre-fix shape,
    which turned an O(rows) render into O(rows * ledger size))."""
    calls = {"n": 0}
    real = br._ipo_ledger_snapshots

    def _counting():
        calls["n"] += 1
        return real()
    monkeypatch.setattr(br, "_ipo_ledger_snapshots", _counting)
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {
        "current": [{"symbol": "A1", "status": "current"}, {"symbol": "A2", "status": "current"}],
        "upcoming": [{"symbol": "A3", "status": "upcoming"}]})
    br._ipo_watch()
    assert calls["n"] == 1


def test_enrich_discovery_adds_joins_shelf(monkeypatch):
    class _Idea:
        symbol, verdict, conviction = "NEWCO", "BUY", 0.62
        thesis = "Newco is a fast grower with 40% margins. More detail here."

    class _Shelf:
        def load(self):
            return type("S", (), {"ideas": [_Idea()]})()
    import core.discovery.shelf as sh
    monkeypatch.setattr(sh, "ShelfStore", _Shelf)
    out = br._enrich_discovery_adds([{"event": "added", "symbol": "NEWCO", "detail": ""},
                                     {"event": "added", "symbol": "GHOST", "detail": ""}])
    assert out[0]["verdict"] == "BUY" and out[0]["conviction"] == 0.62
    assert out[0]["reason"] == "Newco is a fast grower with 40% margins."
    assert "verdict" not in out[1]


def _full_brief():
    return {
        "date": "2026-07-27", "headline": "A cautious day.",
        "portfolio": {"portfolio_value": 620904.0, "total_pnl_pct": -5.9, "basis": "equity"},
        "advisor_flags": [{"symbol": "OLDCO", "verdict": "EXIT", "reason": "stop breached"}],
        "regime": {"label": "RISK_OFF"},
        "overnight": [{"headline": "RBI eased foreign-investor rules.", "severity": "HIGH"}],
        "earnings_soon": [{"symbol": "SUZLON", "date": "2026-07-28"}],
        "discovery_adds": [{"symbol": "ACMESOLAR", "verdict": "BUY", "conviction": 0.65,
                            "reason": "One of the most efficient renewable operators."}],
        "ipo_watch": [{"symbol": "XTRANET", "company": "Xtranet", "status": "current",
                       "total_x": 8.2, "qib_x": 12.0, "retail_x": 3.0}],
        "lockin_flags": [],
    }


def test_render_full_brief_has_sections_and_glosses():
    t = br.render_brief_text(_full_brief())
    # PR-008: results due sit under YOUR STOCKS; the macro items are MARKET NEWS.
    heads = ("MORNING BRIEF · 27 Jul 2026", "SUMMARY", "YOUR PORTFOLIO", "YOUR STOCKS",
             "Results due:", "NEEDS ATTENTION", "MARKET NEWS — HIGH-IMPACT",
             "MARKET CONDITIONS", "IDEAS THE TOOL IS RESEARCHING", "IPO WATCH")
    for h in heads:
        assert h in t
    assert [t.index(h) for h in heads] == sorted(t.index(h) for h in heads)
    assert "OVERNIGHT" not in t and "EARNINGS THIS WEEK" not in t
    assert "Cautious" in t and "RISK_OFF" not in t      # FIX-097
    assert "down 5.9% since inception" in t
    assert "OLDCO  Consider exiting — stop breached" in t
    assert "ACMESOLAR   BUY · 65%" in t
    assert "One of the most efficient renewable operators." in t
    assert "8.2× overall (QIB 12×, retail 3×)" in t
    assert "never personal advice" in t


def test_render_hides_empty_sections():
    b = _full_brief()
    b.update({"overnight": [], "earnings_soon": [], "discovery_adds": [],
              "ipo_watch": [], "advisor_flags": []})
    t = br.render_brief_text(b)
    for absent in ("MARKET NEWS", "YOUR STOCKS", "Results due", "IDEAS THE TOOL", "IPO WATCH",
                   "NEEDS ATTENTION"):
        assert absent not in t
    assert "YOUR PORTFOLIO" in t and "Nothing needs your attention today." in t


# ---- Enhancements 2026-07-28: earnings-why, IPO lean, overnight notes ------

def test_ipo_lean_classifies_by_demand():
    assert br._ipo_lean({"total_x": 24.0, "qib_x": 41.0})[0] == "STRONG DEMAND"
    assert br._ipo_lean({"qib_x": 18.0})[0] == "STRONG DEMAND"
    assert br._ipo_lean({"total_x": 1.5})[0] == "SOFT DEMAND"
    assert br._ipo_lean({"total_x": 5.0})[0] == "MODERATE DEMAND"
    lbl, reason = br._ipo_lean({})
    assert lbl == "data pending" and "not yet" in reason


def test_ipo_lean_does_not_read_absent_legs_as_zero():
    """total_x/qib_x absent with only retail_x present used to default the
    missing legs to 0.0, which is below the soft threshold, so absence was
    misreported as SOFT DEMAND — the lean contradicted the number printed
    beside it (Finding 2). Only legs that are actually present may decide."""
    label, _reason = br._ipo_lean({"total_x": None, "qib_x": None, "retail_x": 25.0})
    assert label != "SOFT DEMAND"
    assert label == "data pending"
    # Genuinely low values on a PRESENT leg must still read SOFT DEMAND.
    assert br._ipo_lean({"total_x": 1.5, "qib_x": None})[0] == "SOFT DEMAND"


# ---- IPO-0b: size-tiered demand thresholds --------------------------------

_LIVE_NSE_MULTIPLES = {"state": "open", "total_x": 1.1602, "qib_x": 1.52996, "retail_x": 0.722428}


def test_ipo_lean_mega_issue_not_soft_at_low_multiple():
    """The live 2026-09-21 case: NSE at 1.16x overall / QIB 1.53x read
    "SOFT DEMAND" under the scale-free rule, though a mega-issue clearing
    its book is an enormous absolute rupee demand. In the mega band
    (soft 1.0x) both legs sit above soft."""
    label, _ = br._ipo_lean({**_LIVE_NSE_MULTIPLES, "issue_size_cr": 12_000.0})
    assert label != "SOFT DEMAND"
    assert label == "MODERATE DEMAND"


def test_ipo_lean_small_issue_still_soft_at_same_multiple():
    """Same multiples on a 300cr issue are genuinely light demand."""
    label, _ = br._ipo_lean({**_LIVE_NSE_MULTIPLES, "issue_size_cr": 300.0})
    assert label == "SOFT DEMAND"


def test_ipo_lean_unknown_size_uses_fallback_band():
    """No size => today's scalar thresholds, unchanged. An unread size must
    not be promoted to the largest tier, or every issue whose size failed
    to parse would silently stop reading SOFT."""
    assert br._ipo_lean({**_LIVE_NSE_MULTIPLES, "issue_size_cr": None})[0] == "SOFT DEMAND"
    assert br._ipo_lean(_LIVE_NSE_MULTIPLES)[0] == "SOFT DEMAND"
    assert br._ipo_demand_band(None) == (
        br.settings.DELIVERY_BRIEF_IPO_SOFT_DEMAND_X,
        br.settings.DELIVERY_BRIEF_IPO_STRONG_DEMAND_X,
        br.settings.DELIVERY_BRIEF_IPO_STRONG_QIB_X)


def test_ipo_demand_band_picks_largest_matching_tier(monkeypatch):
    """Tiers are matched largest-first regardless of the order they are
    configured in, and the strong thresholds scale down with size too."""
    monkeypatch.setattr(br.settings, "DELIVERY_BRIEF_IPO_SIZE_TIERS", [
        {"min_cr": 0, "soft_x": 3.0, "strong_total_x": 20.0, "strong_qib_x": 30.0},
        {"min_cr": 10000, "soft_x": 1.0, "strong_total_x": 3.0, "strong_qib_x": 5.0},
    ])
    assert br._ipo_demand_band(12_000) == (1.0, 3.0, 5.0)
    assert br._ipo_demand_band(9_999) == (3.0, 20.0, 30.0)
    # A 12,000cr issue at 3.8x is STRONG in the mega band, MODERATE in the small one.
    assert br._ipo_lean({"total_x": 3.8, "issue_size_cr": 12_000})[0] == "STRONG DEMAND"
    assert br._ipo_lean({"total_x": 3.8, "issue_size_cr": 900})[0] == "MODERATE DEMAND"


def test_ipo_demand_band_malformed_tiers_fall_back(monkeypatch):
    """A broken config entry degrades to the scalar band, never raises into
    the brief."""
    monkeypatch.setattr(br.settings, "DELIVERY_BRIEF_IPO_SIZE_TIERS",
                        [{"min_cr": "lots", "soft_x": 1.0}])
    assert br._ipo_demand_band(12_000) == br._ipo_demand_band(None)


def test_ipo_watch_carries_issue_size_to_the_row(monkeypatch):
    monkeypatch.setattr(br, "load_ipo_cache", lambda *a, **k: {
        "current": [{"symbol": "BIGCO", "issue_start": "2026-09-17", "issue_end": "2026-09-21",
                     "total_x": 1.16, "qib_x": 1.53, "issue_size_cr": 12_000.0}],
        "upcoming": []})
    monkeypatch.setattr(br, "_ipo_ledger_snapshots", lambda: {})
    rows = br._ipo_watch(on=date(2026, 9, 19))
    assert rows[0]["issue_size_cr"] == 12_000.0
    assert br._ipo_lean(rows[0])[0] == "MODERATE DEMAND"


def test_earnings_watch_returns_open_guidance(monkeypatch):
    from backend.shared.schemas.dossier import GuidanceItem, TickerDossier
    dossier = TickerDossier(
        ticker="ACMESOLAR", sector="renewable_energy", created_at="2026-07-01",
        last_updated="2026-07-20",
        guidance=[GuidanceItem(date="2026-07-10", source="s", guidance="old thing",
                               status="met"),
                  GuidanceItem(date="2026-07-15", source="s",
                               guidance="FY27 capex guidance of INR 42,000 crore")])

    monkeypatch.setattr(br, "_resolve_sector", lambda t: "renewable_energy")
    monkeypatch.setattr(br, "_load_ticker_dossier", lambda t, s: dossier)
    assert (br._earnings_watch("ACMESOLAR", date(2026, 7, 28))
            == "FY27 capex guidance of INR 42,000 crore")


def test_earnings_watch_empty_when_no_dossier(monkeypatch):
    monkeypatch.setattr(br, "_resolve_sector", lambda t: "x")
    monkeypatch.setattr(br, "_load_ticker_dossier", lambda t, s: None)
    assert br._earnings_watch("FOO", date(2026, 7, 28)) == ""


def test_render_earnings_generic_and_watch():
    b = _full_brief()
    b["earnings_soon"] = [
        {"symbol": "SUZLON", "date": "2026-07-28"},
        {"symbol": "ACMESOLAR", "date": "2026-07-29", "watch": "FY27 capex guidance"},
    ]
    t = br.render_brief_text(b)
    assert "You hold this — results & guidance are the next catalyst." in t
    assert "You hold this — watch: FY27 capex guidance" in t


def test_render_ipo_shows_lean():
    b = _full_brief()
    b["ipo_watch"] = [{"symbol": "XTRANET", "company": "Xtranet", "status": "current",
                       "total_x": 24.0, "qib_x": 41.0}]
    t = br.render_brief_text(b)
    assert "the tool's research view — not advice" in t
    assert "Lean: STRONG DEMAND" in t


def test_render_overnight_note():
    b = _full_brief()
    b["overnight"] = [{"headline": "SEBI tightens bond-derivative oversight",
                       "severity": "HIGH",
                       "note": "signals a firmer regulatory hand on debt markets."}]
    t = br.render_brief_text(b)
    assert "Why it matters: signals a firmer regulatory hand on debt markets." in t


def test_build_attaches_overnight_notes(tmp_path, monkeypatch):
    store = _mk_store(tmp_path)
    monkeypatch.setattr(br, "_narrate_brief", lambda b: ("Head.", ["note-A"]))
    monkeypatch.setattr(br, "_read_regime", lambda: {"label": "RISK_OFF"})
    monkeypatch.setattr(br, "_overnight_items",
                        lambda on, recent: ([{"headline": "X", "severity": "HIGH"}], {}))
    monkeypatch.setattr(br, "_shelf_events_since", lambda since: [])
    monkeypatch.setattr(br, "_earnings_soon", lambda symbols, on: [])
    monkeypatch.setattr(br, "_ipo_watch", lambda on=None: [])
    monkeypatch.setattr(br, "upcoming_lockin_alerts", lambda on, symbols=None: [])
    brief = br.build_morning_brief("u1", date(2026, 7, 9), store=store)
    assert brief["headline"] == "Head."
    assert brief["overnight"][0]["note"] == "note-A"


# -- Task 1: overnight de-dup — salient-entity clustering (redesign 2026-07-30) --

def test_dedup_overnight_merges_salient_entities():
    # The two NRI/OCI items are one story worded differently; the rupee item is separate.
    items = [
        {"headline": "RBI measures boost rupee amid Middle East conflict.", "severity": "HIGH"},
        {"headline": "Govt raises equity limits for NRIs, OCIs to boost foreign investment.", "severity": "HIGH"},
        {"headline": "RBI increases NRI/OCI investment limits without SEBI registration.", "severity": "HIGH"},
    ]
    stop = frozenset(br.settings.DELIVERY_BRIEF_OVERNIGHT_STOPWORDS)
    out = br._dedup_overnight(items, 0.6, 5, min_shared=2, stopwords=stop)
    heads = [o["headline"] for o in out]
    assert len(out) == 2                                   # 3 -> 2
    assert any("rupee" in h.lower() for h in heads)        # rupee survives
    assert sum("nri" in h.lower() or "oci" in h.lower() for h in heads) == 1  # one NRI row


def test_dedup_overnight_min_shared_zero_is_legacy():
    # min_shared=0 disables the entity path — unrelated items are NOT merged.
    items = [
        {"headline": "Govt raises equity limits for NRIs, OCIs.", "severity": "HIGH"},
        {"headline": "RBI increases NRI/OCI investment limits without SEBI.", "severity": "HIGH"},
    ]
    out = br._dedup_overnight(items, 0.6, 5)               # legacy call, no entity merge
    assert len(out) == 2


# -- Task 2: richer portfolio line — best/worst/count/last-exit (2026-07-30) --

def test_portfolio_extras_best_worst_and_last_exit():
    digest = {
        "holdings": [
            {"symbol": "SUZLON", "pnl_pct": -10.9},
            {"symbol": "PAYTM", "pnl_pct": -2.3},
            {"symbol": "TATAELXSI", "pnl_pct": -2.9},
        ],
        "trades": [
            {"symbol": "IDFCFIRSTB", "side": "SELL", "pnl_pct": 6.1},
        ],
    }
    x = br._portfolio_extras(digest)
    assert x["holdings_count"] == 3
    assert x["best"] == {"symbol": "PAYTM", "pnl_pct": -2.3}
    assert x["worst"] == {"symbol": "SUZLON", "pnl_pct": -10.9}
    assert x["all_below_cost"] is True
    assert x["last_exit"] == {"symbol": "IDFCFIRSTB", "pnl_pct": 6.1}


def test_portfolio_extras_empty_digest_is_blank():
    assert br._portfolio_extras({}) == {}
    assert br._portfolio_extras({"holdings": []}) == {}


# -- Task 3: distinct why-it-matters notes (2026-07-30) --

def test_dedupe_notes_blanks_near_duplicate():
    notes = [
        "Higher NRI/OCI limits could boost equity inflows.",
        "Eased NRI/OCI limits boost equity inflows.",     # near-dup of #0
        "Rupee support curbs imported inflation.",
    ]
    out = br._dedupe_notes(notes)
    assert out[0] == notes[0]
    assert out[1] == ""                                    # duplicate blanked
    assert out[2] == notes[2]
    assert len(out) == len(notes)                          # order/length preserved


# -- Task 4: render_brief_html — clean-fintech email-safe renderer (2026-07-30) --

def test_render_brief_html_full_and_safe():
    brief = {
        "date": "2026-07-30",
        "headline": "Calm NORMAL market; policy-heavy overnight tape.",
        "portfolio": {"portfolio_value": 556826.57, "total_pnl_pct": -6.81,
                      "holdings_count": 8, "all_below_cost": True,
                      "best": {"symbol": "PAYTM", "pnl_pct": -2.3},
                      "worst": {"symbol": "SUZLON", "pnl_pct": -10.9},
                      "last_exit": {"symbol": "IDFCFIRSTB", "pnl_pct": 6.1}},
        "advisor_flags": [],
        "regime": {"label": "NORMAL"},
        "overnight": [{"headline": "RBI steadies the rupee.", "severity": "HIGH",
                       "note": "Curbs imported-inflation risk."}],
        "earnings_soon": [{"symbol": "WAAREEENER", "date": "2026-07-30", "watch": ""}],
        "discovery_adds": [],
        "ipo_watch": [{"symbol": "XTRANET", "company": "Xtranet Technologies",
                       "status": "current", "issue_price": 127.0,
                       "qib_x": None, "retail_x": None, "total_x": None}],
        "lockin_flags": [{"symbol": "KISSHT", "kind": "anchor_remaining", "expiry": "2026-08-06"}],
    }
    html = br.render_brief_html(brief)
    assert html.lstrip().lower().startswith("<!doctype html>")
    assert "<script" not in html.lower()                       # no scripts
    assert "http://" not in html and 'src="https://' not in html  # no external images
    assert 'style="' in html                                    # inline styles present
    for token in ("Morning Brief", "5,56,827", "PAYTM", "SUZLON", "IDFCFIRSTB",
                  "RBI steadies the rupee.", "Curbs imported-inflation risk.",
                  "WAAREEENER", "XTRANET", "KISSHT",
                  "never personal advice"):
        assert token in html


def test_render_brief_html_never_raises_on_empty():
    assert isinstance(br.render_brief_html({}), str)
    assert isinstance(br.render_brief_html({"date": "2026-07-30", "portfolio": None}), str)


# -- Task 6: run_morning_brief renders HTML when enabled; kill-switch => None --

def test_run_brief_renders_html_when_enabled(tmp_path, monkeypatch):
    monkeypatch.setattr(br, "is_trading_day", lambda d: True)
    monkeypatch.setattr(br, "active_user_ids", lambda: ["u1"])
    monkeypatch.setattr(br.settings, "PORTFOLIO_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(br.settings, "PREDICTION_DATA_DIR", str(tmp_path / "predictions"))
    monkeypatch.setattr(br.settings, "DISCOVERY_DATA_DIR", str(tmp_path / "discovery"))
    monkeypatch.setattr(br.settings, "DELIVERY_BRIEF_HTML_ENABLED", True)
    _mk_store(tmp_path)
    monkeypatch.setattr(br, "_narrate_brief", lambda b: ("h", []))
    monkeypatch.setattr(br, "_overnight_items", lambda *a, **k: ([], {}))
    monkeypatch.setattr(br, "_earnings_soon", lambda *a, **k: [])
    monkeypatch.setattr(br, "_ipo_watch", lambda *a, **k: [])
    monkeypatch.setattr(br, "upcoming_lockin_alerts", lambda on, symbols=None: [])
    captured = {}
    monkeypatch.setattr(br, "deliver", lambda title, body, **k: captured.update(k) or {"delivered": True})
    br.run_morning_brief(on=date(2026, 7, 9))
    assert captured.get("html_body", "").lstrip().lower().startswith("<!doctype html>")

    captured.clear()
    monkeypatch.setattr(br.settings, "DELIVERY_BRIEF_HTML_ENABLED", False)
    br.run_morning_brief(on=date(2026, 7, 9))
    assert captured.get("html_body") is None            # kill-switch => text only


from datetime import date as _date


def test_build_morning_brief_computes_ipo_state_from_the_brief_date(tmp_path, monkeypatch):
    """build_morning_brief must pass its own `on` into _ipo_watch — otherwise
    `state` is computed from date.today() while the rendered window line
    (_ipo_window, called with the brief's own `on`) uses a different clock
    (Finding 4). Build a brief for a PAST date with an issue that opened and
    closed entirely within that past window; if `_ipo_watch` used today's
    real date instead, this issue would read 'closed', not 'open'."""
    store = _mk_store(tmp_path)
    monkeypatch.setattr(br, "_narrate_brief", lambda b: "h")
    monkeypatch.setattr(br, "_read_regime", lambda: None)
    monkeypatch.setattr(br, "_overnight_items", lambda *a, **k: ([], {}))
    monkeypatch.setattr(br, "_shelf_events_since", lambda since: [])
    monkeypatch.setattr(br, "_earnings_soon", lambda symbols, on: [])
    monkeypatch.setattr(br, "upcoming_lockin_alerts", lambda on, symbols=None: [])
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {
        "current": [{"symbol": "PASTCO", "company": "Past Co", "status": "current",
                     "issue_start": "2020-01-06", "issue_end": "2020-01-08"}],
        "upcoming": []})

    past_on = date(2020, 1, 7)         # inside PASTCO's window, long before "today"
    brief = br.build_morning_brief("u1", past_on, store=store)
    rows = {r["symbol"]: r for r in brief["ipo_watch"]}
    assert rows["PASTCO"]["state"] == "open"


def test_ipo_watch_tags_state_and_drops_listed(monkeypatch):
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {
        "current": [{"symbol": "OPENCO", "company": "Open Co", "status": "current",
                     "issue_start": "2026-08-11", "issue_end": "2026-08-13",
                     "total_x": 4.2}],
        "upcoming": [{"symbol": "SOONCO", "company": "Soon Co", "status": "upcoming",
                      "issue_start": "2026-08-18", "issue_end": "2026-08-20"},
                     {"symbol": "DONECO", "company": "Done Co", "status": "upcoming",
                      "issue_start": "2026-07-01", "issue_end": "2026-07-03",
                      "listing_date": "2026-07-08"}]})
    rows = br._ipo_watch(on=_date(2026, 8, 12))
    by_sym = {r["symbol"]: r for r in rows}
    assert by_sym["OPENCO"]["state"] == "open"
    assert by_sym["SOONCO"]["state"] == "upcoming"
    assert "DONECO" not in by_sym          # already listed — not an IPO to watch


def test_ipo_lean_distinguishes_not_open_from_broken():
    """An issue that has not opened has no bids BY DEFINITION. Reporting that
    as 'data pending' reads as a fault in the tool."""
    label, reason = br._ipo_lean({"state": "upcoming"})
    assert label == "not open yet"
    assert "bidding" in reason.lower()
    # A genuinely absent feed for an OPEN issue still reports data pending.
    assert br._ipo_lean({"state": "open"})[0] == "data pending"


def test_ipo_window_survives_a_none_date_field():
    """date.fromisoformat(None) raises TypeError, not ValueError. A bare
    `except ValueError` would let that escape _ipo_window, then
    render_brief_text, then render_brief_html's own except-fallback (which
    calls render_brief_text) — a missing issue_end/issue_start field would
    break the 'never raises' contract of both renderers (Finding 6)."""
    assert br._ipo_window({"state": "open", "issue_end": None}, _date(2026, 8, 12)) == "open now"
    assert br._ipo_window({"state": "upcoming", "issue_start": None}, _date(2026, 8, 12)) == "opens soon"


def test_ipo_window_line_is_human_readable():
    assert br._ipo_window({"state": "open", "issue_end": "2026-08-13"},
                          _date(2026, 8, 13)) == "closes today"
    assert br._ipo_window({"state": "open", "issue_end": "2026-08-13"},
                          _date(2026, 8, 12)) == "closes tomorrow"
    assert br._ipo_window({"state": "upcoming", "issue_start": "2026-08-18"},
                          _date(2026, 8, 12)) == "opens 18 Aug"


def test_malformed_date_does_not_raise_from_renderers():
    """Both renderers document 'never raises', and render_brief_html's
    except-fallback calls render_brief_text — an unguarded parse in either
    breaks both."""
    brief = {
        "date": "not-a-date",
        "headline": "Test brief",
        "ipo_watch": [{"symbol": "TEST", "company": "Test Co", "status": "current"}],
    }
    # Should not raise — guarded parse should fall back to date.today()
    text_result = br.render_brief_text(brief)
    assert isinstance(text_result, str)
    html_result = br.render_brief_html(brief)
    assert isinstance(html_result, str)


# ---------------------------------------------------------------------------
# The cap must choose by deadline, then demand — not by NSE feed order.
# Found by the P0 live-window check on 2026-08-18: four issues were open, the
# cap is 3, and the brief dropped LALITHAA (3.07x, closing the next day) while
# keeping SHANKESH (0.36x, two days out) purely because NSE listed it later.
# ---------------------------------------------------------------------------

_LIVE_FEED_2026_08_18 = [
    # Verbatim symbol/end/total from the prod cache, in the order NSE served
    # them — the order is the whole point of the test.
    {"symbol": "SUNSHINE", "company": "Sunshine Pictures", "status": "current",
     "issue_start": "2026-08-18", "issue_end": "2026-08-20", "total_x": 4.332014047991898},
    {"symbol": "SHANKESH", "company": "Shankesh Jewellers", "status": "current",
     "issue_start": "2026-08-18", "issue_end": "2026-08-20", "total_x": 0.3572839702721674},
    {"symbol": "HORIZONIND", "company": "Horizon Industrial Parks", "status": "current",
     "issue_start": "2026-08-17", "issue_end": "2026-08-19", "total_x": 0.23647211700978715},
    {"symbol": "LALITHAA", "company": "Lalithaa Jewellery Mart", "status": "current",
     "issue_start": "2026-08-17", "issue_end": "2026-08-19", "total_x": 3.0682383566218236},
]


def test_ipo_cap_keeps_the_issues_closing_soonest(_isolated_ipo_ledger, monkeypatch):
    """Both issues closing tomorrow must survive a cap of 3; the issue cut is
    the weakest-demand one of those with more time left."""
    monkeypatch.setattr(br, "load_ipo_cache",
                        lambda: {"current": list(_LIVE_FEED_2026_08_18), "upcoming": []})
    rows = br._ipo_watch(max_items=3, on=date(2026, 8, 18))
    assert [r["symbol"] for r in rows] == ["LALITHAA", "HORIZONIND", "SUNSHINE"]


def test_ipo_order_breaks_deadline_ties_by_demand(_isolated_ipo_ledger, monkeypatch):
    """Within one closing date the stronger book leads: LALITHAA (3.07x) ahead
    of HORIZONIND (0.24x), SUNSHINE (4.33x) ahead of SHANKESH (0.36x)."""
    monkeypatch.setattr(br, "load_ipo_cache",
                        lambda: {"current": list(_LIVE_FEED_2026_08_18), "upcoming": []})
    rows = br._ipo_watch(max_items=10, on=date(2026, 8, 18))
    assert [r["symbol"] for r in rows] == [
        "LALITHAA", "HORIZONIND", "SUNSHINE", "SHANKESH"]


def test_ipo_order_keeps_open_ahead_of_closed_and_upcoming(_isolated_ipo_ledger, monkeypatch):
    """The state ranking still dominates the deadline sort — an open issue
    outranks a closed one even though the closed one's end date is earlier."""
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {"current": [
        {"symbol": "CLOSED1", "status": "current", "issue_start": "2026-08-10",
         "issue_end": "2026-08-12", "total_x": 99.0},
        {"symbol": "OPEN1", "status": "current", "issue_start": "2026-08-17",
         "issue_end": "2026-08-19", "total_x": 1.0},
        {"symbol": "SOON", "status": "upcoming", "issue_start": "2026-08-25",
         "issue_end": "2026-08-27", "total_x": None},
    ], "upcoming": []})
    rows = br._ipo_watch(max_items=10, on=date(2026, 8, 18))
    assert [r["symbol"] for r in rows] == ["OPEN1", "CLOSED1", "SOON"]


def test_ipo_order_puts_rows_with_no_end_date_or_no_total_last(_isolated_ipo_ledger, monkeypatch):
    """A missing issue_end must not sort as "closes first" (empty string sorts
    before every real date), and a missing total_x must not sort as demand 0
    ahead of a real 0.0 — absent is not early and not zero."""
    monkeypatch.setattr(br, "load_ipo_cache", lambda: {"current": [
        {"symbol": "NOEND", "status": "current", "issue_start": "2026-08-17",
         "issue_end": "", "total_x": 5.0},
        {"symbol": "DATED", "status": "current", "issue_start": "2026-08-17",
         "issue_end": "2026-08-19", "total_x": 1.0},
        {"symbol": "NOTOTAL", "status": "current", "issue_start": "2026-08-17",
         "issue_end": "2026-08-19", "total_x": None},
        {"symbol": "ZERO", "status": "current", "issue_start": "2026-08-17",
         "issue_end": "2026-08-19", "total_x": 0.0},
    ], "upcoming": []})
    syms = [r["symbol"] for r in br._ipo_watch(max_items=10, on=date(2026, 8, 18))]
    assert syms.index("DATED") < syms.index("ZERO") < syms.index("NOTOTAL")
    assert syms[-1] == "NOEND"


# -- a SWITCH in the brief must name where to switch to (2026-08-20) --------

def _switch_brief():
    return {
        "date": "2026-08-18", "headline": "h", "portfolio": None,
        "advisor_flags": [{"symbol": "TATAMOTORS", "verdict": "SWITCH",
                           "reason": "The JLR demand warning broke the thesis.",
                           "switch_candidate": "BAJAJ-AUTO", "notes": []}],
        "regime": {"label": "NORMAL"}, "overnight": [], "earnings_soon": [],
        "discovery_adds": [], "ipo_watch": [], "lockin_soon": [],
    }


def test_brief_text_names_the_switch_destination():
    t = br.render_brief_text(_switch_brief())
    assert "TATAMOTORS" in t and "BAJAJ-AUTO" in t


def test_brief_html_names_the_switch_destination():
    html = br.render_brief_html(_switch_brief())
    assert "BAJAJ-AUTO" in html
