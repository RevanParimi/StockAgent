"""PR-012: the role bench's scoring, rule, blind sheet and input collector.
No network and no model: every answer is a fixed string."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import role_bench as rb
from scripts import role_bench_collect as rc

# -- The inputs ------------------------------------------------------------------------------

EXPLAIN = {"id": "x01", "symbol": "ABCL",
           "why_lines": ["In one line: A cement maker gaining share in the south.",
                         "Evidence: Revenue rose 12% to ₹4,500 crore in FY26."],
           "risk_lines": ["Would prove it wrong: Volumes fall for two quarters in a row."]}


def _item(n, title, text="", source="nse_announcement"):
    return {"source": source, "source_id": f"nse:{n}", "title": title, "text": text,
            "url": None, "announcement_id": str(n), "published_at": f"2026-12-0{n}T10:00:00+05:30",
            "published_raw": f"0{n}-Dec-2026 10:00:00", "publisher": ""}


EVENTS = {"id": "e01", "symbol": "ABCL", "company": "ABC Cement Limited", "items": [
    _item(1, "Board Meeting Intimation", "The board will meet on 12-Dec-2026 to consider results."),
    _item(2, "Penalty order", "SEBI levied a penalty of Rs 45 lakh on the company."),
    _item(3, "Financial Results", "Net profit rose 18% to Rs 610 crore."),
]}
LABELS = {
    "nse:1": {"direction": "neutral", "materiality": "low", "routine": True},
    "nse:2": {"direction": "negative", "materiality": "high", "routine": False},
    "nse:3": {"direction": "positive", "materiality": "high", "routine": False},
}

BRIEF_DOC = {"date": "2026-12-04", "portfolio": {"portfolio_value": 102345.0, "total_pnl_pct": 2.34, "basis": "equity"},
             "advisor_flags": [{"symbol": "TCS"}], "regime": {"label": "NORMAL"},
             "your_stocks": {"items": [{"symbol": "INFY", "what": "Infosys won a ₹1,200 crore order."}]},
             "overnight": [{"headline": "RBI holds the repo rate at 5.25%"}],
             "earnings_soon": [], "discovery_adds": []}


def _brief_case():
    from core.delivery import brief
    return {"id": "b01", "facts": brief._narration_facts(BRIEF_DOC),
            "has_items": bool(brief._lead_sentence(BRIEF_DOC["your_stocks"]))}


def _events_answer(*entries):
    return json.dumps({"events": [
        {"item": n, "about_company": True, "what": what, "category": cat, "direction": d,
         "materiality": m} for n, what, cat, d, m in entries]})


GOOD_EVENTS = _events_answer(
    (1, "The board will meet on 12-Dec-2026 to consider results.", "other", "neutral", "low"),
    (2, "SEBI levied a penalty of Rs 45 lakh on the company.", "regulatory", "negative", "high"),
    (3, "Net profit rose 18% to Rs 610 crore.", "results", "positive", "high"))


# -- Valid JSON ------------------------------------------------------------------------------

@pytest.mark.parametrize("raw,ok", [
    ('{"reason": "x"}', True), (' {"reason": "x"}\n', True),
    ('```json\n{"reason": "x"}\n```', False), ('Sure. {"reason": "x"}', False),
    ("[1, 2]", False), ("", False), (None, False)])
def test_valid_json_is_one_object_as_returned(raw, ok):
    assert rb.strict_json(raw) is ok


# -- explain ---------------------------------------------------------------------------------

def test_a_grounded_answer_is_shown_and_counts_the_figures_it_uses():
    raw = json.dumps({"reason": "Revenue rose 12% to ₹4,500 crore in FY26.",
                      "risk": "Volumes could fall for two quarters in a row."})
    row = rb.score_explain(raw, EXPLAIN)
    assert row["shown"] and row["json_ok"] and row["grounding"] == 0 and row["banned"] == 0
    assert row["facts"] == 3          # 12%, 4,500 crore, FY26's 26
    assert row["texts"] == 2


@pytest.mark.parametrize("reason,bad", [
    ("Revenue rose 15% to ₹4,500 crore in FY26.", "15%"),      # a figure no input has
    ("Its revenue doubled in FY26.", "doubled"),               # a ratio word no input has
    ("Revenue grew for three years.", "three"),                # a number word no input has
])
def test_an_invented_number_is_a_grounding_violation_and_not_shown(reason, bad):
    row = rb.score_explain(json.dumps({"reason": reason, "risk": "Volumes fall."}), EXPLAIN)
    assert row["grounding"] >= 1 and bad in row["ungrounded"]
    assert not row["shown"]


def test_a_banned_word_is_counted_and_not_shown():
    row = rb.score_explain(json.dumps({"reason": "The agent sees strong demand in the south.",
                                       "risk": "Volumes fall."}), EXPLAIN)
    assert row["banned"] == 1 and not row["shown"] and row["grounding"] == 0


def test_fences_are_not_valid_json_but_production_still_shows_the_answer():
    raw = '```json\n{"reason": "A cement maker gaining share in the south.", "risk": "Volumes fall."}\n```'
    row = rb.score_explain(raw, EXPLAIN)
    assert not row["json_ok"] and row["parsed"] and row["shown"]


def test_an_answer_without_the_warning_sign_is_not_shown():
    row = rb.score_explain(json.dumps({"reason": "A cement maker gaining share."}), EXPLAIN)
    assert not row["shown"] and "risk is missing" in row["problems"]


@pytest.mark.parametrize("raw", [
    '{"reason": "A cement maker gaining share in the south.", "risk": "Volumes fall."}',
    '{"reason": "We bought it because it is gaining share.", "risk": "Volumes fall."}',
    '{"reason": "Revenue rose 15%.", "risk": "Volumes fall."}',
    '{"reason": "A cement maker. It gains share.", "risk": "Volumes fall."}',
    '<think>x</think>{"reason": "A cement maker gaining share.", "risk": "Volumes fall."}',
    'not json', '{"risk": "Volumes fall."}'])
def test_shown_is_exactly_what_production_would_show(raw):
    from core.portfolio.explain import CompanyFacts, draft_company
    facts = CompanyFacts(EXPLAIN["why_lines"], EXPLAIN["risk_lines"])
    drafted, _ = draft_company(SimpleNamespace(symbol="ABCL"), facts, needs_risk=True,
                               call=lambda s, u: raw)
    assert rb.score_explain(raw, EXPLAIN)["shown"] is bool(drafted)


def test_the_explain_prompt_is_the_one_production_sends():
    from core.portfolio.explain import CompanyFacts, draft_company
    sent = []
    draft_company(SimpleNamespace(symbol="ABCL"), CompanyFacts(EXPLAIN["why_lines"], EXPLAIN["risk_lines"]),
                  needs_risk=True, call=lambda s, u: sent.append((s, u)) or "{}")
    assert rb.explain_prompt(EXPLAIN) == sent[0]


# -- events ----------------------------------------------------------------------------------

def test_a_right_reading_of_the_labelled_items_has_no_errors():
    row = rb.score_events(GOOD_EVENTS, EVENTS, LABELS)
    assert row["stored"] == 3 and row["shown"] and row["grounding"] == 0
    assert (row["labelled"], row["agree"]) == (3, 3)
    assert row["false_high_negative"] == row["missed_high_negative"] == row["routine_high_negative"] == 0


def test_a_routine_filing_called_high_negative_is_false_and_routine():
    raw = _events_answer(
        (1, "The board will meet on 12-Dec-2026 to consider results.", "other", "negative", "high"),
        (2, "SEBI levied a penalty of Rs 45 lakh on the company.", "regulatory", "negative", "high"),
        (3, "Net profit rose 18% to Rs 610 crore.", "results", "positive", "high"))
    row = rb.score_events(raw, EVENTS, LABELS)
    assert row["routine_high_negative"] == 1 and row["false_high_negative"] == 1
    assert row["routine_ids"] == ["nse:1"] and row["agree"] == 2


def test_a_penalty_read_as_medium_is_a_missed_high_negative():
    raw = _events_answer(
        (2, "SEBI levied a penalty of Rs 45 lakh on the company.", "regulatory", "negative", "medium"))
    row = rb.score_events(raw, EVENTS, LABELS)
    assert row["missed_high_negative"] == 1 and row["missed_ids"] == ["nse:2"]
    assert row["agree"] == 0          # items 1 and 3 were not answered at all


def test_events_production_drops_are_grounding_violations():
    raw = _events_answer(
        (4, "A fourth item nobody gave.", "other", "neutral", "low"),                 # no item 4
        (3, "Net profit rose 28% to Rs 610 crore.", "results", "positive", "high"))   # 28 invented
    row = rb.score_events(raw, EVENTS, LABELS)
    assert row["grounding"] == 2 and row["stored"] == 0 and not row["shown"]


def test_a_one_digit_or_word_number_the_item_lacks_is_a_violation_production_lets_through():
    raw = _events_answer(
        (2, "SEBI levied 3 penalties of Rs 45 lakh on the company.", "regulatory", "negative", "high"),
        (3, "Net profit rose 18% to Rs 610 crore, a two-year high.", "results", "positive", "high"))
    row = rb.score_events(raw, EVENTS, LABELS)
    assert row["stored"] == 2                       # the classifier stores both
    assert row["grounding"] == 2 and {"3", "two"} <= set(row["ungrounded"])


def test_an_item_not_about_the_company_agrees_only_when_the_model_says_so():
    labels = dict(LABELS, **{"nse:3": {"about_company": False, "routine": False}})
    said_unrelated = json.dumps({"events": [{"item": 3, "about_company": False}]})
    assert rb.score_events(said_unrelated, EVENTS, labels)["agree"] == 1
    assert rb.score_events(GOOD_EVENTS, EVENTS, labels)["agree"] == 2


def test_a_broken_answer_misses_every_labelled_high_negative():
    row = rb.score_events("Here are the events: none", EVENTS, LABELS)
    assert not row["parsed"] and row["stored"] == 0
    assert row["missed_high_negative"] == 1 and row["labelled"] == 3 and row["agree"] == 0


def test_the_events_prompt_is_the_one_production_sends():
    from core.events.classify import classify_items
    sent = []
    classify_items("ABCL", "ABC Cement Limited", rb.source_items(EVENTS), fetched_at="x",
                   call=lambda s, u: sent.append((s, u)) or "{}")
    assert rb.events_prompt(EVENTS) == sent[0]


# -- brief -----------------------------------------------------------------------------------

def test_a_grounded_summary_is_shown_and_advice_is_banned():
    case = _brief_case()
    ok = json.dumps({"headline": "Rates held steady overnight; the portfolio is up 2.3% since inception.",
                     "overnight_notes": ["Steady rates help lenders."]})
    row = rb.score_brief(ok, case)
    assert row["shown"] and row["grounding"] == 0 and row["facts"] == 1 and row["texts"] == 2
    advice = json.dumps({"headline": "Our advice is to stay invested.", "overnight_notes": []})
    row = rb.score_brief(advice, case)
    assert not row["shown"] and row["banned"] == 1


def test_a_summary_with_an_invented_figure_is_a_violation_even_in_a_note():
    case = _brief_case()
    raw = json.dumps({"headline": "Rates held steady overnight.",
                      "overnight_notes": ["A 5.5% repo rate would hurt lenders."]})
    row = rb.score_brief(raw, case)
    assert row["shown"] and row["grounding"] == 1 and row["ungrounded"] == ["5.5%"]


@pytest.mark.parametrize("raw", [
    '{"headline": "Rates held steady overnight.", "overnight_notes": []}',
    '{"headline": "Rates held at 6.5% overnight.", "overnight_notes": []}',
    '{"headline": "Our advice: hold.", "overnight_notes": []}',
    '{"headline": "The ATR is wide.", "overnight_notes": []}',
    '{"overnight_notes": []}', "not json"])
def test_brief_shown_is_exactly_what_production_would_show(monkeypatch, raw):
    from core.delivery import brief
    sent = []
    monkeypatch.setattr(brief, "_call_narrator", lambda prompt: sent.append(prompt) or raw)
    doc = json.loads(json.dumps(BRIEF_DOC))
    brief._narrate_brief(doc)
    case = _brief_case()
    assert rb.score_brief(raw, case)["shown"] is (doc["narration"]["source"] == "model")
    assert sent == [rb.brief_prompt(case)[1]]


# -- Prices ----------------------------------------------------------------------------------

def test_prices_are_read_per_million_and_an_unlisted_model_is_left_out():
    listing = {"data": [
        {"id": "a/one", "pricing": {"prompt": "0.000000435", "completion": "0.00000087"}},
        {"id": "b/two", "pricing": {"prompt": "bad"}},
        {"id": "c/other", "pricing": {"prompt": "0.000001", "completion": "0.000002"}}]}
    prices = rb.prices_from_listing(listing, {"a/one", "b/two", "d/missing"})
    assert prices == {"a/one": (0.435, 0.87)}
    assert rb.cost(prices, "a/one", 2_000_000, 1_000_000) == pytest.approx(0.87 + 0.87)


# -- The rule --------------------------------------------------------------------------------

def _rows(role, model, n, *, shown, grounding=0, cost=0.001, errors=0, **extra):
    out = []
    for k in range(n):
        if k < errors:
            out.append({"role": role, "model": model, "case": f"c{k}", "error": "timeout",
                        "cost_usd": 0.0, "latency_s": 0.0, **extra})
            continue
        out.append({"role": role, "model": model, "case": f"c{k}", "json_ok": True,
                    "shown": k < shown, "texts": 1, "grounding": grounding if k == n - 1 else 0,
                    "banned": 0, "facts": 1, "chars": 80, "latency_s": 2.0, "cost_usd": cost,
                    **extra})
    return out


def test_the_cheapest_model_within_ten_percent_of_the_best_wins():
    rows = (_rows("brief", "cheap", 10, shown=9, cost=0.001)
            + _rows("brief", "dear", 10, shown=10, cost=0.004)
            + _rows("brief", "cheapest", 10, shown=10, grounding=1, cost=0.0005))
    d = rb.decide(rb.summarize(rows), current={"brief": "dear"})["brief"]
    assert d["choice"] == "cheap" and d["best_quality"] == 1.0
    gates = {r["model"]: r["gates"] for r in d["models"]}
    assert gates["cheapest"] == ["1 grounding violation(s)"]


def test_just_outside_the_margin_the_dearer_model_wins():
    rows = (_rows("brief", "cheap", 100, shown=89, cost=0.001)
            + _rows("brief", "dear", 100, shown=100, cost=0.004))
    assert rb.decide(rb.summarize(rows))["brief"]["choice"] == "dear"


def test_a_failed_call_counts_as_an_answer_not_shown():
    rows = (_rows("brief", "flaky", 10, shown=10, errors=3, cost=0.001)
            + _rows("brief", "steady", 10, shown=10, cost=0.004))
    s = rb.summarize(rows)["brief"]["flaky"]
    assert s["shown_rate"] == pytest.approx(0.7) and s["errors"] == 3
    assert rb.decide(rb.summarize(rows))["brief"]["choice"] == "steady"


def test_events_a_routine_high_negative_disqualifies_even_the_best_and_cheapest():
    lab = {"labelled": 4, "false_high_negative": 0, "missed_high_negative": 0}
    rows = (_rows("events", "alarmist", 10, shown=10, cost=0.0001, agree=4, routine_high_negative=0,
                  **lab)
            + _rows("events", "calm", 10, shown=10, cost=0.001, agree=3, routine_high_negative=0, **lab))
    rows[0]["routine_high_negative"] = 1
    d = rb.decide(rb.summarize(rows), current={"events": "calm"})["events"]
    assert d["choice"] == "calm"
    assert any("routine" in g for r in d["models"] if r["model"] == "alarmist" for g in r["gates"])


def test_when_no_model_qualifies_the_current_model_stays():
    rows = _rows("brief", "a", 5, shown=5, grounding=2) + _rows("brief", "b", 5, shown=5, grounding=1)
    d = rb.decide(rb.summarize(rows), current={"brief": "today"})["brief"]
    assert d["choice"] == "today" and "current model stays" in d["reason"]


def test_explain_needs_the_owners_blind_score():
    rows = _rows("explain", "a", 5, shown=5) + _rows("explain", "b", 5, shown=5, cost=0.0001)
    unscored = rb.decide(rb.summarize(rows), current={"explain": "a"})["explain"]
    assert unscored["choice"] == "a" and all("no quality score" in r["gates"] for r in unscored["models"])
    scored = rb.decide(rb.summarize(rows), {"a": {"mean": 4.0}, "b": {"mean": 3.7}})["explain"]
    assert scored["choice"] == "b"      # 3.7 >= 0.9 x 4.0, and cheaper


# -- The blind sheet -------------------------------------------------------------------------

def _explain_cases(n):
    return [dict(EXPLAIN, id=f"x{k:02d}") for k in range(n)]


def _answer_rows(cases, models, unshown=()):
    rows = []
    for c in cases:
        for m in models:
            shown = (c["id"], m) not in unshown
            rows.append({"role": "explain", "case": c["id"], "model": m, "shown": shown,
                         "answer": {"reason": f"Reason by {m[-1]} for {c['id']}.",
                                    "risk": "Volumes fall."}})
    return rows


def test_the_sheet_hides_the_models_and_keeps_the_order_its_seed_gives():
    models = ["vendor/model-a", "vendor/model-b", "vendor/model-c"]
    cases = _explain_cases(12)
    rows = _answer_rows(cases, models, unshown={("x00", "vendor/model-b")})
    sheet, key = rb.blind_sheet(rows, cases, seed=7)
    assert "vendor/" not in sheet and "model-" not in sheet
    assert len(key["cases"]) == rb.BLIND_INPUTS
    assert key["cases"]["x00"]["unshown"] == ["vendor/model-b"]
    assert len(key["cases"]["x00"]["letters"]) == 2
    assert rb.blind_sheet(rows, cases, seed=7) == (sheet, key)
    # Each letter shows its own model's answer.
    for letter, model in key["cases"]["x01"]["letters"].items():
        assert f"**{letter}.** Reason by {model[-1]} for x01." in sheet


def test_a_case_some_model_did_not_answer_is_left_off_the_sheet():
    models = ["m/a", "m/b"]
    cases = _explain_cases(3)
    rows = [r for r in _answer_rows(cases, models) if not (r["case"] == "x01" and r["model"] == "m/b")]
    _, key = rb.blind_sheet(rows, cases, seed=1)
    assert list(key["cases"]) == ["x00", "x02"]


def test_blind_means_maps_letters_back_and_scores_an_unshown_answer_lowest():
    key = {"unshown_score": 1, "cases": {
        "x00": {"letters": {"A": "m/b", "B": "m/a"}, "unshown": []},
        "x01": {"letters": {"A": "m/a"}, "unshown": ["m/b"]}}}
    means = rb.blind_means({"x00": {"A": 5, "B": 3}, "x01": {"A": 4}}, key)
    assert means == {"m/b": {"mean": 3.0, "n": 2}, "m/a": {"mean": 3.5, "n": 2}}
    with pytest.raises(ValueError, match="outside"):
        rb.blind_means({"x00": {"A": 6, "B": 3}, "x01": {"A": 4}}, key)
    with pytest.raises(ValueError, match="no score"):
        rb.blind_means({"x00": {"A": 5}, "x01": {"A": 4}}, key)


# -- The labelled set ------------------------------------------------------------------------

def _inputs_with_items(n):
    return {"events": [{"id": "e01", "symbol": "ABCL", "company": "ABC",
                        "items": [_item(1, "t") | {"source_id": f"nse:{k}"} for k in range(n)]}]}


def test_the_labelled_set_needs_forty_items_ten_routine_and_known_labels():
    inputs = _inputs_with_items(45)
    good = {"items": {f"nse:{k}": {"direction": "neutral", "materiality": "low", "routine": k < 10}
                      for k in range(40)}}
    assert rb.check_labels(good, inputs) == []
    few = {"items": dict(list(good["items"].items())[:39])}
    assert any("at least 40" in p for p in rb.check_labels(few, inputs))
    not_routine = {"items": {k: dict(v, routine=False) for k, v in good["items"].items()}}
    assert any("routine" in p for p in rb.check_labels(not_routine, inputs))
    stray = {"items": dict(good["items"], **{"nse:99": {"direction": "neutral", "materiality": "low"}})}
    assert any("nse:99" in p for p in rb.check_labels(stray, inputs))
    odd = {"items": dict(good["items"], **{"nse:0": {"direction": "bearish", "materiality": "low"}})}
    assert any("nse:0" in p for p in rb.check_labels(odd, inputs))


def test_the_digest_ignores_key_order_and_sees_any_change():
    assert rb.digest({"a": 1, "b": [1, 2]}) == rb.digest({"b": [1, 2], "a": 1})
    assert rb.digest({"a": 1}) != rb.digest({"a": 2})


# -- The collector ---------------------------------------------------------------------------

def test_brief_inputs_are_the_stored_briefs_facts_newest_first(tmp_path):
    from datetime import date

    from core.delivery import brief
    from core.portfolio.store import PortfolioStore
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    older = json.loads(json.dumps(BRIEF_DOC)) | {"date": "2026-12-03", "your_stocks": {"items": []}}
    store.save_brief(older)
    store.save_brief(json.loads(json.dumps(BRIEF_DOC)))
    got = rc.brief_inputs("u1", 5, base_dir=str(tmp_path), today=date(2026, 12, 4))
    assert [g["date"] for g in got] == ["2026-12-04", "2026-12-03"]
    assert got[0]["facts"] == brief._narration_facts(BRIEF_DOC)
    assert got[0]["has_items"] is True and got[1]["has_items"] is False
    assert "u1" not in json.dumps(got)


def test_explain_inputs_take_one_purchase_per_holding_newest_first(monkeypatch):
    from core.portfolio import cases, explain, store
    txns = [SimpleNamespace(side="BUY", source="autopilot", date="2026-11-01", symbol="AAA"),
            SimpleNamespace(side="BUY", source="autopilot", date="2026-11-05", symbol="AAA"),  # an add
            SimpleNamespace(side="BUY", source="manual", date="2026-11-06", symbol="MMM"),
            SimpleNamespace(side="SELL", source="autopilot", date="2026-11-07", symbol="AAA"),
            SimpleNamespace(side="BUY", source="autopilot", date="2026-11-09", symbol="BBB"),
            SimpleNamespace(side="BUY", source="autopilot", date="2026-11-10", symbol="NOF")]
    monkeypatch.setattr(store, "PortfolioStore", lambda **_: SimpleNamespace(
        load_transactions=lambda limit: txns))
    monkeypatch.setattr(cases, "CaseStore", lambda *_: object())
    opened = {"AAA": "2026-11-01", "BBB": "2026-11-09", "NOF": "2026-11-10"}
    monkeypatch.setattr(explain, "opened_on", lambda ledger, symbol, upto: opened[symbol])
    monkeypatch.setattr(explain, "case_for", lambda cs, symbol, op: SimpleNamespace(symbol=symbol))
    monkeypatch.setattr(explain, "company_facts", lambda case, bundle: explain.CompanyFacts(
        [] if case.symbol == "NOF" else [f"Reason: {case.symbol}"], ["Would prove it wrong: x"]))
    got = rc.explain_inputs("u1", 5, base_dir="unused")
    assert [(g["id"], g["symbol"], g["opened"]) for g in got] == [
        ("x01", "BBB", "2026-11-09"), ("x02", "AAA", "2026-11-01")]
    assert rc.explain_inputs("u1", 1, base_dir="unused")[0]["symbol"] == "BBB"


def test_an_event_set_is_one_calls_worth_newest_first_and_news_only_when_asked(monkeypatch):
    from datetime import date, datetime

    from core.config import settings
    from core.events import feed, sources
    from core.events.sources import SourceItem

    def item(n, src="nse_announcement"):
        return SourceItem(source=src, source_id=f"{src}:{n}", title=f"t{n}", text="", url=None,
                          announcement_id=None, published_at=f"2026-12-{n:02d}T10:00:00+05:30",
                          published_raw="")
    searched = []
    monkeypatch.setattr(settings, "EVENTS_MAX_ITEMS_PER_CALL", 3)
    monkeypatch.setattr(feed, "_nse_code", lambda s, on: s)
    monkeypatch.setattr(feed, "_fetch_filings", lambda *a: {"announcements": [1], "board_meetings": []})
    monkeypatch.setattr(feed, "_nse_names", lambda f, code: ["ABC Cement Limited"])
    monkeypatch.setattr(feed, "_news_query", lambda s: ("q", "ABC Cement"))
    monkeypatch.setattr(feed, "_search_news", lambda q: searched.append(q) or ([1], "ok"))
    monkeypatch.setattr(sources, "announcement_items",
                        lambda rows, code, now: ([item(1), item(4), item(2), item(4)], 0, 0))
    monkeypatch.setattr(sources, "board_meeting_items", lambda *a: ([], 0, 0))
    monkeypatch.setattr(sources, "news_items", lambda results, now: [item(9, "news")])
    monkeypatch.setattr(sources, "mentions_company", lambda i, p, c: True)
    now = datetime(2026, 12, 7, 12, 0)
    got = rc.event_set("ABCL", date(2026, 12, 7), date(2026, 11, 7), now, nse=object(), news=False)
    assert [i["source_id"] for i in got["items"]] == [
        "nse_announcement:4", "nse_announcement:2", "nse_announcement:1"]
    assert got["company"] == "ABC Cement" and searched == []
    got = rc.event_set("ABCL", date(2026, 12, 7), date(2026, 11, 7), now, nse=object(), news=True)
    assert got["items"][0]["source_id"] == "news:9" and searched == ["q"]


# -- The commands on a recorded run ---------------------------------------------------------

def test_sheet_then_decide_on_a_recorded_run_reports_measures_and_no_text(tmp_path, monkeypatch):
    from core.config import settings
    monkeypatch.setattr(settings, "ADVISOR_NARRATE_MODEL", "m/a")
    monkeypatch.setattr(settings, "EVENTS_MODEL", "m/a")
    items = [_item(1, f"Trading window closure {k}") | {"source_id": f"nse:{k}"} for k in range(40)]
    inputs = {"version": 1, "explain": [EXPLAIN], "brief": [_brief_case()],
              "events": [{"id": "e01", "symbol": "ABCL", "company": "ABC", "items": items}]}
    (tmp_path / "inputs.json").write_text(json.dumps(inputs), encoding="utf-8")
    run = tmp_path / "run"
    run.mkdir()
    (run / "meta.json").write_text(json.dumps({
        "started_at": "s", "finished_at": "f", "spent_usd": 0.01, "prices_as_of": "p",
        "inputs_digest": rb.digest(inputs), "inputs_path": str(tmp_path / "inputs.json")}))
    secret = "A cement maker gaining share in the south."
    events_raw = json.dumps({"events": [
        {"item": k + 1, "about_company": True, "what": f"Trading window closure {k}.",
         "category": "other", "direction": "neutral", "materiality": "low"} for k in range(40)]})
    rows = []
    for model, cost in (("m/a", 0.002), ("m/b", 0.001)):
        rows += [
            {"role": "explain", "case": "x01", "model": model, "cost_usd": cost, "latency_s": 1.0,
             "raw": json.dumps({"reason": secret, "risk": "Volumes fall."})},
            {"role": "events", "case": "e01", "model": model, "cost_usd": cost, "latency_s": 1.0,
             "raw": events_raw},
            {"role": "brief", "case": "b01", "model": model, "cost_usd": cost, "latency_s": 1.0,
             "raw": json.dumps({"headline": "Rates held steady overnight.", "overnight_notes": []})}]
    (run / "rows.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    labels = {"items": {f"nse:{k}": {"direction": "neutral", "materiality": "low", "routine": k < 10}
                        for k in range(40)}}
    (tmp_path / "labels.json").write_text(json.dumps(labels))
    assert rb.main(["sheet", "--run", str(run)]) == 0
    key = json.loads((run / "blind-key.json").read_text())
    scores = {"x01": {letter: 4 for letter in key["cases"]["x01"]["letters"]}}
    (tmp_path / "scores.json").write_text(json.dumps(scores))
    out = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: out.append(" ".join(map(str, a))))
    assert rb.main(["decide", "--run", str(run), "--labels", str(tmp_path / "labels.json"),
                    "--scores", str(tmp_path / "scores.json")]) == 0
    text = "\n".join(out)
    assert secret not in text and "Rates held" not in text and "Trading window" not in text
    assert text.count("Choice: **m/b**") == 3        # equal quality, half the cost, each role
    bad = {"items": dict(list(labels["items"].items())[:20])}
    (tmp_path / "labels.json").write_text(json.dumps(bad))
    assert rb.main(["decide", "--run", str(run), "--labels", str(tmp_path / "labels.json")]) == 2


# -- Stage 1's fresh review, R1 to R5 (stage 2, built before the collection and the run) ----

BULK, FLASH, PRO = ("deepseek/deepseek-v4-flash", "deepseek/deepseek-v4.1-flash-1017",
                    "deepseek/deepseek-v4-pro")


def _event_totals(model, *, cost, agree, false_hn, missed_hn=0, labelled=45):
    """One model's whole event bench in one row: summarize only adds them up."""
    return _rows("events", model, 1, shown=1, cost=cost, labelled=labelled, agree=agree,
                 false_high_negative=false_hn, missed_high_negative=missed_hn,
                 routine_high_negative=0)


def test_r1_a_model_calling_more_filings_high_negative_than_todays_does_not_qualify():
    # The review's RV1: 45 labelled items. Today's bulk model agrees on 31, V4.1 Flash on
    # 35 with 3 non-routine filings called high negative (each could sell a holding),
    # V4 Pro on 38 with none. Agreement alone picked V4.1 Flash (within 10% of 38, cheaper).
    rows = (_event_totals(BULK, cost=0.0004, agree=31, false_hn=0, missed_hn=1)
            + _event_totals(FLASH, cost=0.0011, agree=35, false_hn=3)
            + _event_totals(PRO, cost=0.0030, agree=38, false_hn=0))
    d = rb.decide(rb.summarize(rows), current={"events": BULK})["events"]
    gates = {r["model"]: r["gates"] for r in d["models"]}
    assert gates[FLASH] == ["3 false high negative(s), more than today's model's 0"]
    assert gates[BULK] == [] and gates[PRO] == []
    # V4 Pro is the best that qualifies (38/45); today's 31/45 is under its bar (0.76).
    assert d["choice"] == PRO and d["best_quality"] == pytest.approx(38 / 45)


def test_r1_when_every_better_model_sells_more_falsely_todays_model_stays():
    rows = (_event_totals(BULK, cost=0.0004, agree=30, false_hn=1)
            + _event_totals(FLASH, cost=0.0002, agree=44, false_hn=2)
            + _event_totals(PRO, cost=0.0030, agree=45, false_hn=4))
    d = rb.decide(rb.summarize(rows), current={"events": BULK})["events"]
    assert d["choice"] == BULK
    assert [r["model"] for r in d["models"] if not r["gates"]] == [BULK]


def test_r1_as_many_false_high_negatives_as_today_still_qualifies():
    rows = (_event_totals(BULK, cost=0.0004, agree=40, false_hn=2)
            + _event_totals(FLASH, cost=0.0002, agree=40, false_hn=2))
    assert rb.decide(rb.summarize(rows), current={"events": BULK})["events"]["choice"] == FLASH


def test_r1_without_todays_model_on_the_bench_no_events_model_qualifies():
    rows = _event_totals(FLASH, cost=0.0002, agree=44, false_hn=0)
    d = rb.decide(rb.summarize(rows), current={"events": BULK})["events"]
    assert d["choice"] == BULK and d["best_quality"] is None
    assert all("not benched" in " ".join(r["gates"]) for r in d["models"])
    assert rb.decide(rb.summarize(rows))["events"]["choice"] is None    # nothing to keep or pick


def test_r4_cost_is_per_answer_so_failures_do_not_make_a_model_cheaper():
    # The review's RV3: equal blind scores; the flaky model fails 10 of 20 calls, all
    # outside the sheet. Per call it looked cheaper ($0.00075 against $0.0010).
    flaky = _rows("explain", "m/flaky", 20, shown=20, cost=0.0015, errors=10)
    steady = _rows("explain", "m/steady", 20, shown=20, cost=0.0010)
    s = rb.summarize(flaky + steady)["explain"]
    assert s["m/flaky"]["cost_per_call_usd"] == pytest.approx(0.00075)
    assert s["m/flaky"]["cost_per_answer_usd"] == pytest.approx(0.0015)
    assert s["m/flaky"]["answered"] == 10
    d = rb.decide(rb.summarize(flaky + steady), {"m/flaky": {"mean": 4.0}, "m/steady": {"mean": 4.0}})
    assert d["explain"]["choice"] == "m/steady"
    assert {r["model"]: r["cost"] for r in d["explain"]["models"]} == pytest.approx(
        {"m/flaky": 0.0015, "m/steady": 0.0010})


def test_r4_a_model_that_answered_nothing_has_no_cost_and_is_never_the_cheapest():
    rows = (_rows("brief", "m/dead", 4, shown=0, cost=0.0, errors=4)
            + _rows("brief", "m/live", 4, shown=4, cost=0.002))
    s = rb.summarize(rows)["brief"]
    assert s["m/dead"]["cost_per_answer_usd"] is None and s["m/dead"]["cost_per_call_usd"] == 0.0
    assert rb.decide(rb.summarize(rows))["brief"]["choice"] == "m/live"


@pytest.mark.parametrize("role,blind", [
    ("brief", None),                                        # RV4: no answer of either shown
    ("explain", {"m/cheap": {"mean": 1.0}, "m/dear": {"mean": 1.0}}),   # every score "no"
    ("events", None)])                                      # no label agreed
def test_r5_a_best_quality_at_the_bottom_of_its_scale_keeps_todays_model(role, blind):
    extra = ({"labelled": 4, "agree": 0, "false_high_negative": 0, "missed_high_negative": 0,
              "routine_high_negative": 0} if role == "events" else {})
    rows = (_rows(role, "m/cheap", 10, shown=0, cost=0.0001, **extra)
            + _rows(role, "m/dear", 10, shown=0, cost=0.001, **extra)
            + _rows(role, "m/today", 10, shown=0, cost=0.002, **extra))
    d = rb.decide(rb.summarize(rows), blind and dict(blind, **{"m/today": {"mean": 1.0}}),
                  current={role: "m/today"})[role]
    assert d["best_quality"] == rb.QUALITY_FLOOR[role]
    assert d["choice"] == "m/today" and "current model stays" in d["reason"]
    assert not any(r["within_margin"] for r in d["models"])


def test_r5_just_above_the_bottom_the_rule_applies_again():
    rows = (_rows("brief", "m/cheap", 10, shown=1, cost=0.0001)
            + _rows("brief", "m/today", 10, shown=0, cost=0.002))
    assert rb.decide(rb.summarize(rows), current={"brief": "m/today"})["brief"]["choice"] == "m/cheap"


class _FakeClient:
    """An OpenAI-shaped client that records the retries each call was made with."""

    def __init__(self, seen, max_retries=2):
        self.seen, self.max_retries = seen, max_retries
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def with_options(self, *, max_retries):
        return _FakeClient(self.seen, max_retries)

    def _create(self, *, model, messages, max_tokens, **_):
        self.seen.append(self.max_retries)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="{}"))],
                               usage=SimpleNamespace(prompt_tokens=1000, completion_tokens=100))


def test_r3_events_keep_the_clients_retries_and_explain_and_brief_make_one_try(tmp_path, monkeypatch):
    import services.clients.llm_client as llm_client
    seen: list[int] = []
    monkeypatch.setattr(llm_client, "get_llm_client", lambda: _FakeClient(seen))
    monkeypatch.setattr(rb, "read_prices", lambda models: (
        {m: (0.5, 1.0) for m in models}, "2026-12-08T18:00:00+00:00"))
    inputs = {"version": 1, "explain": [EXPLAIN], "events": [EVENTS], "brief": [_brief_case()]}
    (tmp_path / "inputs.json").write_text(json.dumps(inputs), encoding="utf-8")
    out = tmp_path / "run"
    assert rb.run(tmp_path / "inputs.json", ["m/a", "m/b"], out, max_usd=1.0) == 0
    rows = [json.loads(line) for line in (out / "rows.jsonl").read_text().splitlines()]
    assert [r["role"] for r in rows] == ["explain"] * 2 + ["events"] * 2 + ["brief"] * 2
    assert dict(zip([r["role"] for r in rows], seen)) == {"explain": 0, "events": 2, "brief": 0}
    meta = json.loads((out / "meta.json").read_text())
    assert {role: c["one_try"] for role, c in meta["call_settings"].items()} == {
        "explain": True, "events": False, "brief": True}
    assert rows[0]["cost_usd"] == pytest.approx(1000 / 1e6 * 0.5 + 100 / 1e6 * 1.0)


def test_r3_a_client_without_options_is_used_as_it_is():
    plain = object()
    assert rb.role_clients(plain) == {"explain": plain, "events": plain, "brief": plain}


# -- R2: the collector writes nothing but the Serper counter (BACKLOG B-41) -------------------

def _files(root):
    import hashlib
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


def _seed_collector_world(monkeypatch):
    """A sandbox holding what production's read touches: one user watching and
    holding ABB with its case and a stored brief, and a learned symbol cache with
    a poisoned ABB entry (ABB is a known Indian ticker; INFY.NS is not it).
    Only the network is replaced: NSE's session and filings, and Serper's HTTP."""
    import logging
    import warnings

    import backend.shared.data.fetchers.symbol_resolver as sr
    from backend.shared.config import settings as base_settings
    from backend.shared.schemas.cases import (CaseEvidence, Expectation, Invalidation,
                                              InvestmentCase, Pillar)
    from backend.shared.schemas.portfolio import TransactionRecord, WatchlistItem
    from core.events import feed
    from core.portfolio.cases import CaseStore
    from core.portfolio.store import PortfolioStore
    from services.data.fetchers import news

    store = PortfolioStore(user_id="primary")
    store.add_watchlist(WatchlistItem(symbol="ABB", added="2026-12-01"))
    store.append_transaction(TransactionRecord(
        txn_id="t1", date="2026-12-01", ts="2026-12-01T10:00:00+00:00", user_id="primary",
        symbol="ABB", side="BUY", qty=2, price=5000.0, value=10000.0, cash_before=20000.0,
        cash_after=10000.0, holding_qty_after=2, source="autopilot"))
    CaseStore("primary").append(InvestmentCase(
        symbol="ABB", user_id="primary", opened_on="2026-12-01", entry_price=5000.0,
        pillars=[Pillar(claim="Orders cover two years of sales.",
                        evidence=[CaseEvidence(fact="Orders of 9,000 crore", ref="A1",
                                               source="analysis", date="2026-11-28")])],
        expectation=Expectation(text="Earnings grow"),
        invalidation=Invalidation(business=["Orders fall for two quarters."]),
        one_line="Orders cover two years of sales.", written="at_purchase", author="model",
        buy_path="deploy", created_at="2026-12-01T16:40:00+05:30",
        as_of="2026-12-01T15:30:00+05:30"))
    store.save_brief(json.loads(json.dumps(BRIEF_DOC)))
    cache = sr._CACHE_FILE
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"ABB": "INFY.NS"}, indent=2), encoding="utf-8")
    monkeypatch.setattr(sr, "_cache", None)

    def filings(nse, code, since, until):
        # What a product read can do mid-run: log an error and raise a Python warning.
        logging.getLogger("core.events.feed").error("[events] a filing row could not be read")
        warnings.warn("a provider column is deprecated", FutureWarning)
        return {"announcements": [{"symbol": code, "desc": "Order win", "seq_id": "101",
                                   "attchmntText": "ABB India won an order worth Rs 450 crore.",
                                   "an_dt": "05-Dec-2026 10:00:00"}], "board_meetings": []}

    class _Resp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"news": [{"title": "ABB India shares rise on order win", "link":
                              "https://example.com/abb", "snippet": "ABB India gained.",
                              "date": "2 hours ago", "source": "Mint"}]}

    monkeypatch.setattr(feed, "_make_nse", lambda: object())
    monkeypatch.setattr(feed, "_close_nse", lambda nse: None)
    monkeypatch.setattr(feed, "_fetch_filings", filings)
    monkeypatch.setattr(news.requests, "post", lambda *a, **k: _Resp())
    monkeypatch.setattr(base_settings, "SERPER_API_KEY", "test-key")


def _collect(monkeypatch, capsys):
    """main() as production runs it, with a stored-log and a warning-archive spy
    attached as configure_logging and the console archive attach theirs."""
    import logging
    import warnings

    from services.data.stores import log_store
    stored, shown = [], []
    monkeypatch.setattr(log_store, "log_app_record", lambda *a, **k: stored.append(a[:2]))
    monkeypatch.setattr(warnings, "showwarning", lambda *a, **k: shown.append(a[1].__name__))
    handler = log_store.SQLiteLogHandler(level=logging.WARNING)
    logging.getLogger().addHandler(handler)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            assert rc.main(["--user", "primary", "--n", "5", "--news", "1"]) == 0
    finally:
        logging.getLogger().removeHandler(handler)
    doc = json.loads(capsys.readouterr().out)
    doc.pop("collected_at")
    return doc, stored, shown


def test_r2_the_collector_writes_nothing_but_the_serper_counter(monkeypatch, capsys):
    import contextlib
    from pathlib import Path

    import backend.shared.data.fetchers.symbol_resolver as sr
    from services.api import log_buffer
    from services.data.stores import api_usage
    _seed_collector_world(monkeypatch)
    root = Path.cwd()
    counter = str(Path(api_usage._USAGE_FILE).resolve().relative_to(root))
    cache = str(Path(sr._CACHE_FILE).resolve().relative_to(root))
    registry = str(log_buffer._MANAGED_TICKERS_PATH.resolve().relative_to(root))
    assert registry not in _files(root)                  # the news name reads it: absent here

    before = _files(root)
    guarded, stored, shown = _collect(monkeypatch, capsys)
    after = _files(root)
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    assert changed == {counter}
    assert stored == [] and shown == []
    assert logging_enabled_again()
    # The run read what it was meant to: the purchase, the brief, and ABB's filing and news.
    assert [x["symbol"] for x in guarded["explain"]] == ["ABB"] and len(guarded["brief"]) == 1
    assert [i["source"] for i in guarded["events"][0]["items"]] == ["news", "nse_announcement"]

    # The same read without the guard, from the same files: the test sees each write.
    monkeypatch.setattr(sr, "_cache", None)
    monkeypatch.setattr(rc, "read_only", contextlib.nullcontext)
    before = _files(root)
    bare, stored, shown = _collect(monkeypatch, capsys)
    after = _files(root)
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    # The poisoned entry pruned on disk, and the registry's seed written where it was absent.
    assert changed == {counter, cache, registry}
    assert ("ERROR", "core.events.feed") in stored and "FutureWarning" in shown
    # Resolution is unchanged by the guard: the same inputs, ABB's event set included.
    assert bare == guarded


def logging_enabled_again() -> bool:
    import logging
    return logging.root.manager.disable == logging.NOTSET


def test_r2_an_empty_managed_ticker_registry_is_not_overwritten_under_the_guard():
    # Production's registry exists; were it found empty or torn, its loader would write
    # the five-ticker seed over it. Under the guard the seed is returned and the file
    # stays; outside it the loader writes as before.
    from services.api import log_buffer
    path = log_buffer._MANAGED_TICKERS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("[]", encoding="utf-8")
    with rc.read_only():
        seed = log_buffer.load_managed_tickers()
    assert seed and all(t["enabled"] for t in seed)
    assert path.read_text(encoding="utf-8") == "[]"
    assert log_buffer.save_managed_tickers.__name__ == "save_managed_tickers"   # put back
    assert log_buffer.load_managed_tickers() == seed
    assert json.loads(path.read_text(encoding="utf-8")) == seed


# -- B-41 for `run`: in production it writes nothing but --out and alerts no one -------------

TEST_KEY = "sk-or-v1-benchtestkey0123456789"


def _observed_client(answering):
    """Production's own client class, SA-035's observer included, with its HTTP answered
    here: a model in `answering` answers; any other is refused for credits (402), the
    refusal naming the key, and the call raises a Python warning as a product call can."""
    import warnings

    import httpx

    from services.clients.llm_client import ObservedOpenAI

    def answer(request):
        warnings.warn("a provider field is deprecated", DeprecationWarning)
        model = json.loads(request.content)["model"]
        if model in answering:
            return httpx.Response(200, json={
                "id": "c1", "object": "chat.completion", "created": 0, "model": model,
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": "{}"}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 100, "total_tokens": 1100}})
        return httpx.Response(402, json={"error": {"code": 402, "message":
                              f"Insufficient credits on key {TEST_KEY}: add more credits"}})

    return ObservedOpenAI(api_key=TEST_KEY, base_url="https://openrouter.test/api/v1",
                          http_client=httpx.Client(transport=httpx.MockTransport(answer)))


def _bench_run(monkeypatch, out):
    """rb.run as production runs it, with the stored-log handler and a warning-archive spy
    attached, and the ops alerts' sender replaced by a spy (no thread, nothing sent)."""
    import logging
    import warnings

    import services.clients.llm_client as llm_client
    from core.delivery import ops_alerts
    from services.data.stores import log_store
    stored, shown, sent = [], [], []
    monkeypatch.setattr(llm_client, "get_llm_client", lambda: _observed_client({"m/ok"}))
    monkeypatch.setattr(rb, "read_prices", lambda models: (
        {m: (0.5, 1.0) for m in models}, "2026-12-09T00:00:00+00:00"))
    monkeypatch.setattr(log_store, "log_app_record", lambda *a, **k: stored.append(a[:2]))
    monkeypatch.setattr(warnings, "showwarning", lambda *a, **k: shown.append(a[1].__name__))
    monkeypatch.setattr(ops_alerts, "_dispatch", lambda send: sent.append(send))
    monkeypatch.setattr(ops_alerts, "_credits_alerted_on", None)
    handler = log_store.SQLiteLogHandler(level=logging.WARNING)
    logging.getLogger().addHandler(handler)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            assert rb.run(Path("inputs.json"), ["m/ok", "m/refused"], out, max_usd=1.0) == 0
    finally:
        logging.getLogger().removeHandler(handler)
    return stored, shown, sent


def test_b41_run_writes_only_its_out_folder_and_leaves_the_streak_and_alerts_alone(monkeypatch):
    import contextlib

    from core.delivery import ops_alerts
    root = Path.cwd()
    inputs = {"version": 1, "explain": [EXPLAIN], "events": [EVENTS], "brief": [_brief_case()]}
    Path("inputs.json").write_text(json.dumps(inputs), encoding="utf-8")
    state = root / ops_alerts._STATE_PATH            # production's failure streak, mid-count
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"llm_consecutive_failures": 3}), encoding="utf-8")
    streak = str(state.relative_to(root))

    before = _files(root)
    stored, shown, sent = _bench_run(monkeypatch, Path("run-guarded"))
    after = _files(root)
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    assert changed == {"run-guarded/meta.json", "run-guarded/rows.jsonl"}
    assert stored == [] and shown == [] and sent == []
    assert logging_enabled_again()
    assert ops_alerts.record_llm_result.__name__ == "record_llm_result"     # put back
    assert ops_alerts.alert_llm_credits.__name__ == "alert_llm_credits"
    rows = [json.loads(line) for line in Path("run-guarded/rows.jsonl").read_text().splitlines()]
    assert [(r["model"], bool(r.get("error"))) for r in rows] == [("m/ok", False), ("m/refused", True)] * 3
    text = Path("run-guarded/rows.jsonl").read_text()
    assert "Insufficient credits" in text and TEST_KEY not in text and "[key]" in text

    # The same run without the guard: the test sees the streak reset and fed, the
    # observer's ERROR line stored, the warning archived and the credits alert sent.
    monkeypatch.setattr(rb, "quiet_run", contextlib.nullcontext)
    before = _files(root)
    stored, shown, sent = _bench_run(monkeypatch, Path("run-bare"))
    after = _files(root)
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    assert changed == {streak, "run-bare/meta.json", "run-bare/rows.jsonl"}
    assert ("ERROR", "services.clients.llm_failures") in stored
    assert "DeprecationWarning" in shown and len(sent) == 1


def test_sheet_and_decide_read_a_copied_run_with_its_inputs_and_refuse_other_inputs(tmp_path, monkeypatch):
    inputs = {"version": 1, "explain": [EXPLAIN], "events": [], "brief": []}
    (tmp_path / "inputs.json").write_text(json.dumps(inputs), encoding="utf-8")
    run = tmp_path / "run"
    run.mkdir()
    (run / "meta.json").write_text(json.dumps({          # written in the container
        "started_at": "s", "prices_as_of": "p", "inputs_digest": rb.digest(inputs),
        "inputs_path": "/tmp/pr012/inputs.json"}))
    (run / "rows.jsonl").write_text(json.dumps({
        "role": "explain", "case": "x01", "model": "m/a", "cost_usd": 0.001, "latency_s": 1.0,
        "raw": json.dumps({"reason": "A cement maker gaining share in the south.",
                           "risk": "Volumes fall."})}) + "\n")
    with pytest.raises(FileNotFoundError):
        rb.main(["sheet", "--run", str(run)])
    assert rb.main(["sheet", "--run", str(run), "--inputs", str(tmp_path / "inputs.json")]) == 0
    assert (run / "blind-sheet.md").exists()
    other = dict(inputs, explain=[dict(EXPLAIN, symbol="XYZL")])
    (tmp_path / "other.json").write_text(json.dumps(other), encoding="utf-8")
    (run / "blind-sheet.md").unlink()
    assert rb.main(["sheet", "--run", str(run), "--inputs", str(tmp_path / "other.json")]) == 2
    assert not (run / "blind-sheet.md").exists()
    assert rb.main(["decide", "--run", str(run), "--inputs", str(tmp_path / "other.json"),
                    "--labels", str(tmp_path / "inputs.json")]) == 2
