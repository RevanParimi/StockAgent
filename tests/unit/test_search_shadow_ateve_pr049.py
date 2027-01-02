"""
PR-049: Ateve as one more engine in the search shadow (PR-043), recorded and
not read.

It is not reached through OpenRouter: one direct call with its own key. The
call's request and answer, its failures, the row beside Exa's entry, its own
weekly budget, a missing key, the request's count, and what ships. No network:
every answer is a fixture.
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests
import yaml

from services.data.fetchers import search_shadow as ss
from services.data.stores import log_store
from tests.unit.test_search_shadow_pr043 import (
    COMPANY_SEARCH, KEY, NOW, _cite, _openrouter,
)

ATEVE_KEY = "atv-TESTKEY-never-written"
URL = "https://api.ateve.ai/v1/search"
PARAMS = {"engine": "ateve", "date_range": "month"}
CONFIG = Path(__file__).resolve().parents[2] / "config.yaml"


def _result(url, *, title="Coforge wins an order", snippet="the order's size", published=None):
    return {"id": "results.#0", "title": title, "url": url, "display_url": url,
            "published_at": published, "snippet": snippet, "images": [], "is_safe": True}


def _answer(results, status=200):
    resp = MagicMock(status_code=status)
    resp.json.return_value = {"id": "req_1", "created": 1, "latency_ms": 900,
                              "query": {"original": "q"}, "results": results}
    return resp


def _search(post, **kw):
    kw.setdefault("api_key", ATEVE_KEY)
    return ss.search_ateve("Coforge COFORGE news", engine=PARAMS, n=kw.pop("n", 10), post=post, **kw)


class TestSearchAteve:
    def test_the_request_and_the_results(self):
        post = MagicMock(return_value=_answer([
            _result("https://a.example/1", snippet="x" * 5000),
            _result("https://a.example/2", published="2026-11-09T04:00:00Z"),
            _result("https://a.example/1"), "not a result", _result("")]))
        out = _search(post, api_key=ATEVE_KEY + "\n")

        assert post.call_args.args == (URL,)
        sent = post.call_args.kwargs
        assert sent["json"] == {"query": "Coforge COFORGE news", "max_results": 10,
                                "date_range": "month"}
        assert sent["headers"] == {"Authorization": f"Bearer {ATEVE_KEY}"}
        assert (out["engine"], out["params"], out["status"], out["reason"], out["http_status"]) == (
            "ateve", PARAMS, "ok", None, 200)
        assert [r["url"] for r in out["results"]] == ["https://a.example/1", "https://a.example/2"]
        first, second = out["results"]
        assert len(first["excerpt"]) == ss.EXCERPT_MAX_CHARS and "published_at" not in first
        # The engine's own date is kept beside, under its own name.
        assert second["published_at"] == "2026-11-09T04:00:00Z" and "date" not in second

    def test_results_are_capped_at_n(self):
        post = MagicMock(return_value=_answer([_result(f"https://a.example/{i}") for i in range(12)]))
        assert len(_search(post, n=10)["results"]) == 10

    def test_an_http_error_is_its_code_and_message(self):
        resp = MagicMock(status_code=402)
        resp.json.return_value = {"id": "req_2", "error": {
            "code": "insufficient_credit", "message": "allowance is spent", "type": "x"}}
        out = _search(MagicMock(return_value=resp))
        assert (out["status"], out["reason"], out["results"]) == (
            "failed", "HTTP 402 allowance is spent", [])

    @pytest.mark.parametrize("body", [{"id": "r"}, {"results": "many"}, ["a", "list"], None])
    def test_a_200_with_no_result_list_is_a_failure_not_an_empty_answer(self, body):
        resp = MagicMock(status_code=200)
        resp.json.return_value = body
        out = _search(MagicMock(return_value=resp))
        assert out["status"] == "failed" and out["reason"].startswith("HTTP 200, no answer")

    def test_no_results_is_empty(self):
        out = _search(MagicMock(return_value=_answer([])))
        assert (out["status"], out["reason"]) == ("empty", "no results came back")

    def test_a_time_out_is_a_reason_not_a_raise(self):
        out = _search(MagicMock(side_effect=requests.Timeout("slow")))
        assert (out["status"], out["reason"]) == ("failed", "timeout")

    def test_an_error_that_quotes_the_header_does_not_record_the_key(self, caplog):
        post = MagicMock(side_effect=ValueError(f"Invalid header value 'Bearer {ATEVE_KEY}'"))
        out = _search(post)
        assert out["status"] == "failed" and out["reason"].startswith("ValueError")
        assert ATEVE_KEY not in json.dumps(out) and ATEVE_KEY not in caplog.text

    def test_the_request_is_counted_as_a_search_of_this_engine(self):
        with patch.object(log_store, "log_request_attempt") as counted:
            _search(MagicMock(return_value=_answer([])))
        kw = counted.call_args.kwargs
        assert (kw["kind"], kw["provider"], kw["served_by"], kw["outcome"], kw["status_code"]) == (
            "search", "api.ateve.ai", "ateve", "ok", 200)


@pytest.fixture
def shadow(monkeypatch):
    monkeypatch.setattr(ss.settings, "OPENROUTER_API_KEY", KEY)
    monkeypatch.setattr(ss.settings, "ATEVE_API_KEY", ATEVE_KEY)
    monkeypatch.setattr(ss.settings, "SEARCH_SHADOW_ENGINES", [{"engine": "exa"}, dict(PARAMS)])
    monkeypatch.setattr(ss.settings, "SEARCH_SHADOW_WEEKLY_BUDGET", 200)
    monkeypatch.setattr(ss.settings, "SEARCH_SHADOW_MAX_RESULTS", 10)


def _record(tmp_path, page_date=None):
    """One row with the real engine calls; (row, the post mock)."""
    def post(url, **kw):
        if url == URL:
            return _answer([_result("https://www.example.com/news/2026/11/18/order",
                                    published="2025-01-01T00:00:00Z")])
        return _openrouter([_cite("https://www.example.com/a", "A", "excerpt")])

    mock = MagicMock(side_effect=post)
    with patch.object(ss.requests, "post", mock):
        row = ss.record_shadow(
            run_id="ab12cd34", ticker="COFORGE", sector="it_sector", company_search=COMPANY_SEARCH,
            section_status="ok", now=NOW,
            page_date=page_date or (lambda url: {**ss.date_for(url), "fetch": "html"}),
            log_path=tmp_path / "rows.jsonl", budget_path=tmp_path / "budget.json")
    return row, mock


class TestRow:
    def test_ateve_is_asked_directly_beside_exa_and_dated_from_its_page(self, tmp_path, shadow):
        row, post = _record(tmp_path)
        exa, ateve = row["engines"]
        assert [(e["engine"], e["status"]) for e in row["engines"]] == [("exa", "ok"), ("ateve", "ok")]
        calls = {c.args[0]: c.kwargs for c in post.call_args_list}
        assert len(calls) == 2 and calls[URL]["json"]["query"] == COMPANY_SEARCH["query"]
        # Each key goes only to its own service.
        assert calls[URL]["headers"]["Authorization"] == f"Bearer {ATEVE_KEY}"
        other, = [kw for url, kw in calls.items() if url != URL]
        assert other["headers"]["Authorization"] == f"Bearer {KEY}"
        item, = ateve["results"]
        # The date is the page's (here the one in its address), never the engine's claim.
        assert (item["date"], item["date_source"], item["published_at"]) == (
            "2026-11-18", "date in URL", "2025-01-01T00:00:00Z")
        assert ateve["budget"] == exa["budget"] == {"week_start": "2026-11-21", "used": 1, "limit": 200}
        assert json.loads((tmp_path / "budget.json").read_text())["calls"] == {"exa": 1, "ateve": 1}
        text = (tmp_path / "rows.jsonl").read_text()
        assert ATEVE_KEY not in text and KEY not in text

    def test_without_its_key_ateve_says_so_and_spends_no_budget(self, tmp_path, shadow, monkeypatch):
        monkeypatch.setattr(ss.settings, "ATEVE_API_KEY", "")
        row, post = _record(tmp_path)
        exa, ateve = row["engines"]
        assert exa["status"] == "ok" and all(c.args[0] != URL for c in post.call_args_list)
        assert ateve == {"engine": "ateve", "params": PARAMS, "status": "failed",
                         "reason": "ATEVE_API_KEY is not set", "results": []}
        assert json.loads((tmp_path / "budget.json").read_text())["calls"] == {"exa": 1}


def test_ateve_ships_in_the_shadow_and_no_dive_reads_it():
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    assert config["search_shadow"]["engines"] == [{"engine": "exa"}, PARAMS]
    assert config["discovery"]["second_search"]["engine"] == {"engine": "exa"}


# ---------------------------------------------------------------------------
# Found by the review of this story's diff
# ---------------------------------------------------------------------------

def test_a_502_page_is_its_status_alone():
    resp = MagicMock(status_code=502)
    resp.json.side_effect = ValueError("<html>")
    out = _search(MagicMock(return_value=resp))
    assert (out["status"], out["reason"]) == ("failed", "HTTP 502")


def test_an_error_answer_that_quotes_the_key_does_not_record_it():
    resp = MagicMock(status_code=401)
    resp.json.return_value = {"error": {"message": f"Invalid API key: {ATEVE_KEY}"}}
    out = _search(MagicMock(return_value=resp))
    assert out["reason"] == "HTTP 401 Invalid API key: ***"


def _given_exa(url, **dates):
    return {"engine": "exa", "params": {"engine": "exa"}, "status": "ok", "reason": None,
            "read": True, "results": [{"url": url, "title": "t", "excerpt": "e",
                                       "excerpt_date": None, **dates}]}


def test_ateve_returning_the_page_a_dive_read_leaves_the_dives_record_alone(tmp_path, shadow):
    """The dive's entry comes with its dates; Ateve's same address is read for
    Ateve's item only, and that second answer is not written over Exa's."""
    url = "https://www.example.com/p"
    read_by_the_dive = {"date": "2026-11-18", "date_source": "page metadata",
                        "date_strength": "strong", "fetch": "html"}
    search = {**COMPANY_SEARCH, "engines": [_given_exa(url, **read_by_the_dive)]}
    with patch.object(ss.requests, "post", MagicMock(return_value=_answer([_result(url)]))):
        row = ss.record_shadow(
            run_id="r", ticker="COFORGE", sector="it_sector", company_search=search, now=NOW,
            page_date=lambda u: {"date": None, "date_source": None, "date_strength": None,
                                 "fetch": "http 403"},
            log_path=tmp_path / "rows.jsonl", budget_path=tmp_path / "budget.json")
    exa, ateve = row["engines"]
    assert exa["results"][0] == {"url": url, "title": "t", "excerpt": "e", "excerpt_date": None,
                                 **read_by_the_dive}
    assert (ateve["results"][0]["date"], ateve["results"][0]["fetch"]) == (None, "http 403")


def test_ateves_failure_leaves_exas_entry_and_half_a_character_keeps_the_row(tmp_path, shadow):
    def post(url, **kw):
        if url == URL:
            raise requests.ConnectionError("down")
        return _openrouter([_cite("https://www.example.com/a", "A", "half \ud83d")])

    with patch.object(ss.requests, "post", MagicMock(side_effect=post)):
        row = ss.record_shadow(
            run_id="r", ticker="COFORGE", sector="it_sector", company_search=COMPANY_SEARCH, now=NOW,
            page_date=lambda u: {}, log_path=tmp_path / "rows.jsonl",
            budget_path=tmp_path / "budget.json")
    exa, ateve = row["engines"]
    assert (ateve["status"], exa["status"]) == ("failed", "ok")
    written = json.loads((tmp_path / "rows.jsonl").read_text(encoding="utf-8"))
    assert written["engines"][0]["results"][0]["excerpt"] == "half \ud83d"
