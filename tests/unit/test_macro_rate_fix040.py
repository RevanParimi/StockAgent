"""FIX-040: the analyst is told a repo rate and a rubber figure only from a
source that states them.

Before: the repo rate was the first "repo rate ... N%" in three search
snippets (no recency limit), its stance guessed from words such as "cut", and
the constant 5.25% "neutral" of 7 Feb 2026 when nothing matched; the section
read `ok` either way. "Rubber (MCX, news proxy)" was the first percentage in
any of three snippets. Production told four different rates in one month.

These tests are written from the card and RBI's calendar, not from the code:
the expected lines and dates are spelled out by hand.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from unittest.mock import patch

import pytest

from backend.shared.pipeline import decision_gate as dg
from services.data.context import bundle_builder as bb
from services.data.context import fetch_result as fr
from services.data.fetchers import macro

TODAY = date.today()

# Search snippets of the three kinds the card names: an old rate, an
# unrelated percentage, and a dated current rate.
OLD_RATE = {"title": "RBI cuts repo rate to 6.00%",
            "snippet": "The RBI's repo rate was cut to 6.00% in a dovish move.",
            "date": "Feb 7, 2025"}
UNRELATED = {"title": "Natural rubber price India MCX",
             "snippet": "Rubber traders saw volumes rise 12.5% while inflation held at 4.1%.",
             "date": "Nov 2, 2026"}
DATED_CURRENT = {"title": "RBI raises repo rate to 5.50 per cent",
                 "snippet": "On 7 Oct 2026 the MPC raised the repo rate to 5.50% and moved "
                            "its stance to calibrated tightening.",
                 "date": "Oct 7, 2026"}
SNIPPETS = [OLD_RATE, UNRELATED, DATED_CURRENT]

# Figures that appear only in the snippets above.
SNIPPET_FIGURES = ("6.00", "6%", "12.5", "4.1")

# What get_rbi_repo_rate says about the reviewed figure (spelled out, so this
# file also runs against the code before FIX-040).
CURRENT, OLD, UNREADABLE = "current", "old", "unreadable"


def _flat(_ticker):
    return {"current": 80.0, "change_3m_pct": 1.25}


@pytest.fixture
def searches():
    """Every search returns the three snippets, and is counted."""
    calls = []

    def serper(query, *args, **kwargs):
        calls.append(query)
        return [dict(s) for s in SNIPPETS]

    with patch("services.data.fetchers.news.search_serper", side_effect=serper), \
         patch.object(macro, "_fetch_latest", side_effect=_flat), \
         patch.dict(macro._COMMODITY_CACHE, {}, clear=True):
        yield calls


def _reviewed(rate="5.50", stance="calibrated tightening", as_of="2026-10-07",
              decisions=("2026-08-05", "2026-10-07", "2026-12-04", "2027-02-05"),
              max_age=70):
    """Pin the reviewed setting the code reads."""
    s = macro.settings
    return [patch.object(s, "RBI_REPO_RATE_PCT", rate),
            patch.object(s, "RBI_REPO_RATE_STANCE", stance),
            patch.object(s, "RBI_REPO_RATE_DATE", as_of),
            patch.object(s, "RBI_MPC_DECISION_DATES", tuple(decisions), create=True),
            patch.object(s, "RBI_REPO_RATE_MAX_AGE_DAYS", max_age, create=True)]


class _Pinned:
    def __init__(self, *patches):
        self.patches = [p for group in patches for p in group]

    def __enter__(self):
        for p in self.patches:
            p.start()

    def __exit__(self, *exc):
        for p in reversed(self.patches):
            p.stop()


def _rbi_line(text: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.startswith("RBI Repo Rate:")]
    assert len(lines) == 1, text
    return lines[0]


# ---------------------------------------------------------------------------
# The card's acceptance: only the dated current figure, or "unavailable"
# ---------------------------------------------------------------------------

class TestOnlyTheReviewedFigureReachesThePrompt:

    @pytest.mark.parametrize("rate,stance", [("5.50", "calibrated tightening"),
                                             ("5.25", "neutral")])
    def test_current_figure_is_told_with_its_date(self, searches, rate, stance):
        as_of = (TODAY - timedelta(days=20)).isoformat()
        with _Pinned(_reviewed(rate=rate, stance=stance, as_of=as_of,
                               decisions=[as_of, (TODAY + timedelta(days=40)).isoformat()])):
            res = macro.get_macro_result()
        assert _rbi_line(res.text) == (
            f"RBI Repo Rate: {rate}% | Stance: {stance} | as of the MPC decision of {as_of}")
        for figure in SNIPPET_FIGURES:
            assert figure not in res.text, figure
        if rate != "5.50":   # the dated snippet's 5.50% is not what the analyst reads
            assert "5.50" not in res.text
        assert searches == [], "no figure in the section comes from a search"
        assert res.status == fr.STATUS_OK and res.reason is None

    def test_out_of_date_figure_reads_unavailable_and_no_number(self, searches):
        as_of = (TODAY - timedelta(days=60)).isoformat()
        decided = (TODAY - timedelta(days=1)).isoformat()
        with _Pinned(_reviewed(rate="5.25", stance="neutral", as_of=as_of,
                               decisions=[as_of, decided])):
            res = macro.get_macro_result()
        line = _rbi_line(res.text)
        assert line == "RBI Repo Rate: unavailable (no current reviewed figure)"
        for figure in SNIPPET_FIGURES + ("5.25", "5.50", "neutral"):
            assert figure not in res.text, figure
        assert searches == []
        assert res.status == fr.STATUS_STALE
        assert res.reason.startswith("RBI repo rate unavailable:")
        assert decided in res.reason and as_of in res.reason
        assert "INR/USD: 80.0" in res.text, "the other figures stay"

    def test_no_snippet_percentage_is_told_as_rubber(self, searches):
        as_of = (TODAY - timedelta(days=5)).isoformat()
        with _Pinned(_reviewed(as_of=as_of, decisions=[(TODAY + timedelta(days=9)).isoformat()])):
            res = macro.get_macro_result()
            prices = macro.get_commodity_prices()
        assert "rubber" not in res.text.lower()
        assert not any("rubber" in k for k in prices)
        assert set(prices) == {"crude_oil_usd", "inr_usd", "steel_etf", "aluminium_stock"}
        assert searches == []


# ---------------------------------------------------------------------------
# When the reviewed figure may be told: RBI's calendar decides
# ---------------------------------------------------------------------------

CAL = ("2026-08-05", "2026-10-07", "2026-12-04", "2027-02-05")


@pytest.mark.parametrize("today,expected,named", [
    ("2026-10-07", CURRENT, None),       # its own decision day
    ("2026-12-03", CURRENT, None),       # the day before the next decision
    ("2026-12-04", OLD, "2026-12-04"),   # the next decision is announced that morning
    ("2027-01-10", OLD, "2026-12-04"),
    ("2027-03-01", OLD, "2027-02-05"),   # the latest decision passed is named
    ("2026-10-06", UNREADABLE, "2026-10-07"),   # a figure dated ahead of today
])
def test_calendar_decides(today, expected, named):
    with _Pinned(_reviewed(as_of="2026-10-07", decisions=CAL)):
        got = macro.get_rbi_repo_rate(today=date.fromisoformat(today))
    assert got["status"] == expected
    if expected == CURRENT:
        assert got["repo_rate_pct"] == "5.50" and got["as_of"] == "2026-10-07"
        assert got["stance"] == "calibrated tightening"
    else:
        assert "repo_rate_pct" not in got and "stance" not in got
        assert named in got["reason"]


@pytest.mark.parametrize("days_after,expected", [(70, CURRENT), (71, OLD)])
def test_calendar_that_ends_leaves_a_bounded_age(days_after, expected):
    """The last listed decision is the figure's own: no later date is known,
    so it stands for at most 70 days."""
    with _Pinned(_reviewed(as_of="2027-02-05", decisions=CAL, max_age=70)):
        got = macro.get_rbi_repo_rate(today=date(2027, 2, 5) + timedelta(days=days_after))
    assert got["status"] == expected


def test_an_off_calendar_decision_stands_until_the_next_scheduled_one():
    with _Pinned(_reviewed(as_of="2026-11-15", decisions=CAL)):
        assert macro.get_rbi_repo_rate(today=date(2026, 12, 3))["status"] == CURRENT
        assert macro.get_rbi_repo_rate(today=date(2026, 12, 4))["status"] == OLD


@pytest.mark.parametrize("field,value", [
    ("RBI_REPO_RATE_DATE", "07/10/2026"),
    ("RBI_REPO_RATE_PCT", ""),
    ("RBI_REPO_RATE_PCT", "nan"),
    ("RBI_REPO_RATE_PCT", "-1"),
    ("RBI_REPO_RATE_STANCE", "  "),
    ("RBI_MPC_DECISION_DATES", ("2026-13-01",)),
    ("RBI_MPC_DECISION_DATES", None),
    ("RBI_REPO_RATE_MAX_AGE_DAYS", "seventy"),
])
def test_a_setting_that_cannot_be_used_is_not_told(field, value):
    with _Pinned(_reviewed(as_of="2026-10-07", decisions=CAL)), \
         patch.object(macro.settings, field, value):
        got = macro.get_rbi_repo_rate(today=date(2026, 11, 1))
    assert got["status"] == UNREADABLE
    assert "repo_rate_pct" not in got


def test_a_missing_setting_is_not_told():
    with _Pinned(_reviewed(as_of="2026-10-07", decisions=CAL)):
        saved = macro.settings.RBI_MPC_DECISION_DATES
        del macro.settings.RBI_MPC_DECISION_DATES
        try:
            got = macro.get_rbi_repo_rate(today=date(2026, 11, 1))
        finally:
            macro.settings.RBI_MPC_DECISION_DATES = saved
    assert got["status"] == UNREADABLE


def test_shipped_setting_is_consistent():
    """The figure in the code is a scheduled decision's, its stance is RBI's
    word, and the calendar is RBI's 2026-27 schedule in order."""
    s = macro.settings
    decisions = [date.fromisoformat(d) for d in s.RBI_MPC_DECISION_DATES]
    assert decisions == sorted(decisions)
    assert s.RBI_REPO_RATE_DATE in s.RBI_MPC_DECISION_DATES
    assert s.RBI_REPO_RATE_SOURCE.strip()
    on_its_day = macro.get_rbi_repo_rate(today=date.fromisoformat(s.RBI_REPO_RATE_DATE))
    assert on_its_day["status"] == CURRENT
    assert _source_misses(s.RBI_REPO_RATE_PCT, s.RBI_REPO_RATE_STANCE, s.RBI_REPO_RATE_DATE,
                          s.RBI_REPO_RATE_SOURCE) == []


def test_shipped_figure_stands_until_the_next_scheduled_decision():
    """FIX-050's acceptance in general form: the shipped figure is told from
    its own decision day to the eve of the next scheduled one and not on it
    (with no later day listed, for RBI_REPO_RATE_MAX_AGE_DAYS). For the 4 Dec
    2026 figure: told 4 Dec 2026 to 4 Feb 2027, old on 5 Feb 2027."""
    s = macro.settings
    as_of = date.fromisoformat(s.RBI_REPO_RATE_DATE)
    later = sorted(d for d in map(date.fromisoformat, s.RBI_MPC_DECISION_DATES) if d > as_of)
    last = (later[0] - timedelta(days=1) if later
            else as_of + timedelta(days=int(s.RBI_REPO_RATE_MAX_AGE_DAYS)))
    for day, expected in ((as_of, CURRENT), (last, CURRENT), (last + timedelta(days=1), OLD)):
        got = macro.get_rbi_repo_rate(today=day)
        assert got["status"] == expected, day
        if expected == CURRENT:
            assert float(got["repo_rate_pct"]) == float(s.RBI_REPO_RATE_PCT)
            assert (got["stance"], got["as_of"]) == (s.RBI_REPO_RATE_STANCE, s.RBI_REPO_RATE_DATE)


# ---------------------------------------------------------------------------
# FIX-050 (FIX-040's review, N1): the source quotes what is told, so an
# update that moves one line and forgets another fails the test above
# ---------------------------------------------------------------------------

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def _source_misses(rate, stance, as_of, source) -> list[str]:
    """What RBI_REPO_RATE_SOURCE does not quote of the figure told: the rate
    as "N.NN per cent" or "N.NN%", the stance in RBI's words, and the
    decision day as "4 Dec 2026" (or "4 December 2026")."""
    text = " ".join(str(source).split()).lower()
    pct = f"{float(rate):.2f}"
    day = date.fromisoformat(str(as_of))
    misses = []
    if not re.search(rf"(?<![\d.]){re.escape(pct)}(?: per cent|%)", text):
        misses.append("rate")
    if " ".join(str(stance).split()).lower() not in text:
        misses.append("stance")
    if not re.search(rf"(?<!\d){day.day} {_MONTHS[day.month - 1]}\w* {day.year}\b", text):
        misses.append("day")
    return misses


# RBI's own words, copied by hand from the two press releases.
OCT_7_SOURCE = ("RBI, Minutes of the MPC meeting of 5 to 7 Oct 2026 (press release 2026-2027/1361, "
                "21 Oct 2026): repo rate raised by 25 bps to 5.50 per cent, stance changed to "
                "calibrated tightening")
DEC_4_SOURCE = ("RBI, Monetary Policy Statement, 2026-27: Resolution of the MPC, 2 to 4 Dec 2026 "
                "(press release 2026-2027/1638, 4 Dec 2026): the policy repo rate increased by "
                "50 bps to 6.00 per cent; the MPC decided to retain the stance of calibrated "
                "tightening")


@pytest.mark.parametrize("rate,stance,as_of,source,misses", [
    ("5.50", "calibrated tightening", "2026-10-07", OCT_7_SOURCE, []),        # FIX-040's, whole
    ("6.00", "calibrated tightening", "2026-12-04", DEC_4_SOURCE, []),        # FIX-050's, whole
    ("5.50", "calibrated tightening", "2026-12-04", OCT_7_SOURCE, ["day"]),   # only the day moved
    ("5.50", "calibrated tightening", "2026-12-04", DEC_4_SOURCE, ["rate"]),  # rate not copied
    ("6.00", "neutral", "2026-12-04", DEC_4_SOURCE, ["stance"]),              # stance not copied
    ("6.00", "calibrated tightening", "2026-10-07", DEC_4_SOURCE, ["day"]),   # day not moved
    ("6.0", "Calibrated  Tightening", "2026-12-04",
     "repo rate 6.00%, stance of calibrated tightening, 4 December 2026", []),   # other spellings
    ("6.00", "calibrated tightening", "2026-12-04",
     "repo rate 16.00 per cent on 14 Dec 2026; stance of calibrated tightening",
     ["rate", "day"]),                                                     # inside larger numbers
])
def test_the_source_check_catches_a_half_done_update(rate, stance, as_of, source, misses):
    assert _source_misses(rate, stance, as_of, source) == misses


# ---------------------------------------------------------------------------
# The section's status and the health row say so; buying is not stopped
# ---------------------------------------------------------------------------

class TestSectionAndHealth:

    def test_bundle_keeps_the_text_and_takes_the_stale_status(self, searches):
        as_of = (TODAY - timedelta(days=60)).isoformat()
        with _Pinned(_reviewed(as_of=as_of, decisions=[as_of, TODAY.isoformat()])), \
             patch("services.data.fetchers.news.fetch_news_result",
                   return_value=fr.FetchResult("macro news text", fr.STATUS_OK, "serper",
                                               as_of=TODAY.isoformat())) as news:
            res = bb._fetch_macro_context("banking_bfsi", "fixture-key")
        assert news.called
        assert res.status == fr.STATUS_STALE
        assert "INR/USD: 80.0" in res.text and res.text.endswith("macro news text")
        assert "RBI Repo Rate: unavailable" in res.text
        assert "RBI repo rate unavailable" in res.reason

    def test_bundle_with_current_rate_is_ok(self, searches):
        as_of = (TODAY - timedelta(days=3)).isoformat()
        with _Pinned(_reviewed(as_of=as_of, decisions=[(TODAY + timedelta(days=3)).isoformat()])), \
             patch("services.data.fetchers.news.fetch_news_result",
                   return_value=fr.FetchResult("macro news text", fr.STATUS_OK, "serper")):
            res = bb._fetch_macro_context("automobile", "fixture-key")
        assert res.status == fr.STATUS_OK and res.reason is None
        assert f"as of the MPC decision of {as_of}" in res.text

    def test_a_missing_core_indicator_still_drops_the_section(self, searches):
        with patch.object(macro, "_fetch_latest",
                          return_value={"current": None, "change_3m_pct": None}):
            res = bb._fetch_macro_context("automobile", "fixture-key")
        assert res.text == bb.UNAVAILABLE and res.status == fr.STATUS_EMPTY

    @pytest.mark.parametrize("macro_status", [fr.STATUS_STALE, fr.STATUS_FALLBACK])
    def test_health_names_it_and_the_gate_still_acts(self, macro_status):
        sections = {name: fr.STATUS_OK for name in bb.SECTION_ORDER}
        sections["macro_context"] = macro_status
        dims = ["a", "b", "c"]
        gate = dg.assess_analysis(run_id="r1", section_status=sections,
                                  dimensions_expected=dims, dimensions_missing=[])
        assert gate.status == dg.DEGRADED
        assert dg.is_actionable(gate.status), "an old repo rate never stops a buy"
        assert f"section macro_context={macro_status}" in gate.reasons
