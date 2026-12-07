"""PR-012: the role bench's scoring, rule, blind sheet and input collector.
No network and no model: every answer is a fixed string."""
from __future__ import annotations

import json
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

BRIEF_DOC = {"date": "2026-12-04", "portfolio": {"portfolio_value": 102345.0, "total_pnl_pct": 2.34},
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
    d = rb.decide(rb.summarize(rows))["events"]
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
    monkeypatch.setattr(settings, "LLM_MODEL_BULK", "m/a")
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
