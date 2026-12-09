"""SERP-1's research script (scripts/research/serp1.py): the weekly windows, the
plan it builds, and its budget rules (cap, floor, hard stops, resume). Nothing
here reaches the network: the HTTP call is replaced, and the expected values
are worked by hand from the card's rules, not taken from the code."""
from __future__ import annotations

import json
from datetime import date

from scripts.research import serp1 as S


def test_week_windows_monday_to_sunday_last_cut_at_end():
    # 1 Jun 2026 is a Monday; 10 Jun is a Wednesday.
    assert S.week_windows(date(2026, 6, 1), date(2026, 6, 10)) == [
        (date(2026, 6, 1), date(2026, 6, 7)),
        (date(2026, 6, 8), date(2026, 6, 10)),
    ]


def test_week_windows_start_mid_week_begins_at_start():
    # 3 Jun is a Wednesday: the first window is cut at the start, not backdated.
    assert S.week_windows(date(2026, 6, 3), date(2026, 6, 9)) == [
        (date(2026, 6, 3), date(2026, 6, 7)),
        (date(2026, 6, 8), date(2026, 6, 9)),
    ]


def test_tbs_is_google_month_day_year():
    assert S.tbs_range(date(2026, 6, 1), date(2026, 6, 7)) == "cdr:1,cd_min:6/1/2026,cd_max:6/7/2026"


def test_plan_counts_and_unique_keys():
    stocks = {"AAA": "Aaa Ltd", "BBB": "Bbb Ltd"}
    ipos = [{"sym": "NEWCO", "start": "2026-06-03", "end": "2026-06-05"}]
    plan = S.build_plan(stocks, ipos, date(2026, 6, 10))
    # news: 2 stocks x 2 weeks x 2 variants = 8; ipo: 1 issue x 2 = 2
    assert sum(p["kind"] == "news" for p in plan) == 8
    assert sum(p["kind"] == "ipo" for p in plan) == 2
    assert len({p["key"] for p in plan}) == len(plan) == 10
    ipo = [p for p in plan if p["kind"] == "ipo"]
    # window: 7 days before the open (27 May) to 7 days after the close,
    # cut at today (10 Jun)
    assert {p["tbs"] for p in ipo} == {"cdr:1,cd_min:5/27/2026,cd_max:6/10/2026"}
    assert all(p["url"] == S.URL_SEARCH for p in ipo)
    assert all(p["url"] == S.URL_NEWS for p in plan if p["kind"] == "news")


def test_load_stocks_ledger_since_cutoff_plus_managed_without_index(tmp_path):
    (tmp_path / "portfolio" / "primary").mkdir(parents=True)
    (tmp_path / "managed_tickers.json").write_text(json.dumps(
        [{"sym": "MGD", "name": "Managed Ltd"}]))
    (tmp_path / "company_names.json").write_text(json.dumps({"OLD": "Old Co", "NEW": "New Co"}))
    rows = [
        {"side": "BUY", "symbol": "OLD", "date": "2026-08-31"},      # before the cutoff
        {"side": "BUY", "symbol": "NEW", "date": "2026-09-01"},      # on the cutoff
        {"side": "SELL", "symbol": "NIFTYBEES", "date": "2026-10-01"},  # an index fund
        {"side": "DIV", "symbol": "DIVONLY", "date": "2026-10-01"},  # not a trade
        {"side": "DEPOSIT", "symbol": None, "date": "2026-10-01"},
    ]
    (tmp_path / "portfolio" / "primary" / "transactions.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n")
    assert S.load_stocks(str(tmp_path)) == {"MGD": "Managed Ltd", "NEW": "New Co"}


def test_load_ipos_one_per_symbol_earliest_dates(tmp_path):
    (tmp_path / "ipo").mkdir()
    lines = [
        {"symbol": "X", "issue_start": "2026-09-10", "issue_end": "2026-09-14"},
        {"symbol": "X", "issue_start": "2026-09-10", "issue_end": "2026-09-14"},
        {"symbol": "Y", "issue_start": "2026-08-01", "issue_end": "2026-08-05"},
        {"symbol": "NODATES", "issue_start": None, "issue_end": None},
    ]
    (tmp_path / "ipo" / "ipo_signals.jsonl").write_text(
        "\n".join(json.dumps(r) for r in lines) + "\n")
    got = S.load_ipos(str(tmp_path))
    assert [g["sym"] for g in got] == ["Y", "X"]


def _runner(tmp_path, monkeypatch, statuses, cap=100, floor=6000, balance=26000):
    monkeypatch.setattr(S, "read_balance", lambda key, timeout=15.0: balance)
    r = S.Runner("k", str(tmp_path), cap, floor, workers=1)
    calls = []
    answers = iter(statuses)

    def fake_post(item):
        calls.append(item["key"])
        st = next(answers, 200)
        return {"status": st, "body": {"news": [{"title": "t"}], "credits": 1} if st == 200 else None}

    r._post = fake_post
    return r, calls


def _plan(n):
    return [{"key": f"news|S|{i}|a", "kind": "news", "sym": "S", "q": "q", "tbs": "t",
             "url": S.URL_NEWS, "week_start": "2026-06-01", "week_end": "2026-06-07"}
            for i in range(n)]


def test_cap_limits_searches_sent(tmp_path, monkeypatch):
    r, calls = _runner(tmp_path, monkeypatch, [], cap=3)
    r.run(_plan(10))
    assert len(calls) == 3 and r.stop_reason is None


def test_hard_stop_on_credit_error_sends_nothing_more(tmp_path, monkeypatch):
    r, calls = _runner(tmp_path, monkeypatch, [200, 402])
    r.run(_plan(10))
    assert len(calls) == 2 and "402" in r.stop_reason


def test_ten_failures_in_a_row_stop(tmp_path, monkeypatch):
    r, calls = _runner(tmp_path, monkeypatch, [0] * 20)
    r.run(_plan(30))
    assert len(calls) == 10 and r.stop_reason == "10 failures in a row"


def test_balance_below_floor_sends_nothing(tmp_path, monkeypatch):
    r, calls = _runner(tmp_path, monkeypatch, [], balance=5999)
    r.run(_plan(5))
    assert calls == [] and "floor" in r.stop_reason


def test_resume_skips_done_and_retries_failed(tmp_path, monkeypatch):
    r, calls = _runner(tmp_path, monkeypatch, [200, 500])
    r.run(_plan(2))                       # first ok, second failed (500)
    r2, calls2 = _runner(tmp_path, monkeypatch, [])
    r2.run(_plan(2))
    assert calls == ["news|S|0|a", "news|S|1|a"]
    assert calls2 == ["news|S|1|a"]       # only the failed one is sent again
    lines = [json.loads(x) for x in (tmp_path / "results.jsonl").read_text().splitlines()]
    assert [x["status"] for x in lines] == [200, 500, 200]
    assert lines[0]["n"] == 1 and "url" not in lines[0]


# --- added after the Opus check: behaviours a broken script would have passed ---

def test_every_news_search_is_limited_to_its_own_week():
    plan = S.build_plan({"AAA": "Aaa Ltd"}, [], date(2026, 6, 10))
    wk = {(p["week_start"], p["week_end"]): p["tbs"] for p in plan}
    assert wk == {
        ("2026-06-01", "2026-06-07"): "cdr:1,cd_min:6/1/2026,cd_max:6/7/2026",
        ("2026-06-08", "2026-06-10"): "cdr:1,cd_min:6/8/2026,cd_max:6/10/2026",
    }
    assert {p["key"] for p in plan} == {
        "news|AAA|2026-06-01|a", "news|AAA|2026-06-01|b",
        "news|AAA|2026-06-08|a", "news|AAA|2026-06-08|b"}


def test_ipo_window_pads_seven_days_after_close_when_today_is_later():
    ipos = [{"sym": "N", "start": "2026-06-03", "end": "2026-06-05"}]
    plan = S.build_plan({}, ipos, date(2026, 6, 30))
    assert {p["tbs"] for p in plan} == {"cdr:1,cd_min:5/27/2026,cd_max:6/12/2026"}


def test_load_ipos_keeps_earliest_dates_of_a_symbol(tmp_path):
    (tmp_path / "ipo").mkdir()
    lines = [
        {"symbol": "X", "issue_start": "2026-09-12", "issue_end": "2026-09-16"},
        {"symbol": "X", "issue_start": "2026-09-10", "issue_end": "2026-09-14"},
    ]
    (tmp_path / "ipo" / "ipo_signals.jsonl").write_text(
        "\n".join(json.dumps(r) for r in lines) + "\n")
    assert S.load_ipos(str(tmp_path)) == [{"sym": "X", "start": "2026-09-10", "end": "2026-09-14"}]


def test_auth_and_rate_limit_statuses_stop_the_run(tmp_path, monkeypatch):
    for status in (403, 429):
        r, calls = _runner(tmp_path / str(status), monkeypatch, [200, status])
        r.run(_plan(10))
        assert len(calls) == 2 and str(status) in r.stop_reason


def test_failures_must_be_in_a_row_and_any_non_200_counts(tmp_path, monkeypatch):
    r, calls = _runner(tmp_path / "a", monkeypatch, [500] * 9 + [200] + [500] * 9)
    r.run(_plan(19))
    assert len(calls) == 19 and r.stop_reason is None       # a success resets the streak
    r2, calls2 = _runner(tmp_path / "b", monkeypatch, [500] * 10)
    r2.run(_plan(30))
    assert len(calls2) == 10 and r2.stop_reason == "10 failures in a row"


def test_balance_is_read_every_hundred_searches(tmp_path, monkeypatch):
    reads = []
    monkeypatch.setattr(S, "read_balance", lambda key, timeout=15.0: reads.append(1) or 26000)
    r = S.Runner("k", str(tmp_path), 250, 6000, workers=1)
    r._post = lambda item: {"status": 200, "body": {"news": [], "credits": 1}}
    r.run(_plan(250))
    assert len(reads) == 3                                   # before search 1, 101 and 201


def test_main_refuses_without_key_or_below_floor_and_sends_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(S, "load_stocks", lambda: {"AAA": "Aaa"})
    monkeypatch.setattr(S, "load_ipos", lambda: [])
    sent = []
    monkeypatch.setattr(S.Runner, "_post", lambda self, item: sent.append(item) or
                        {"status": 200, "body": {}})
    monkeypatch.delenv("SERPER_API_KEY", raising=False)
    assert S.main(["--out", str(tmp_path)]) == 2
    monkeypatch.setenv("SERPER_API_KEY", "k")
    monkeypatch.setattr(S, "read_balance", lambda key, timeout=15.0: 5999)
    assert S.main(["--out", str(tmp_path)]) == 3
    assert sent == []
    capsys.readouterr()
    assert S.main(["--plan"]) == 0 and sent == []
