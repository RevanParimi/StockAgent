"""PR-021: what was known of a company's figures on a day, Yahoo's rows and the
block's text.

The one rule that matters: an answer "as known on D" is built from rows
published at or before D and from nothing else. It is tested by changing the
future (removing, altering and adding later rows), not by repeating the code's
own filter. Real rows come from the filings under tests/fixtures/financials."""
from __future__ import annotations

import copy
import itertools
import json
import random
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

from core.events.sources import IST
from services.data.financials import store as st
from services.data.financials import yahoo
from services.data.financials.block import cash_over_profit, render
from services.data.financials.filings import FIELDS, listings, parse_filing

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "financials"
LISTED = json.loads((FIXTURES / "nse_list_rows.json").read_text(encoding="utf-8"))
YAHOO = json.loads((FIXTURES / "yahoo_statements.json").read_text(encoding="utf-8"))
POLYCAB_SEP26 = "INTEGRATED_FILING_INDAS_1738868_15102026035523_WEB.xml"


def filed_rows() -> dict[str, list[dict]]:
    """{symbol: every row its fixture filings give}."""
    out: dict[str, list[dict]] = {}
    for name, rows in LISTED.items():
        if name == "revision":
            continue
        symbol = rows[0]["symbol"]
        (listing,), _ = listings(rows, symbol)
        text = (FIXTURES / name).read_text(encoding="utf-8")
        out.setdefault(symbol, []).extend(parse_filing(text, listing).rows)
    return out


def yahoo_rows(symbol: str, **kw) -> list[dict]:
    statements = YAHOO[symbol]
    return yahoo.rows(*(pd.DataFrame(statements[k]) for k in
                        ("quarterly_income_stmt", "income_stmt", "cashflow")), **kw)


def filing(end: str, published: str, *, kind="quarter", basis="consolidated", fmt="INDAS",
           document=None, **figures) -> dict:
    last = date.fromisoformat(end)
    start = (pd.Timestamp(last) + timedelta(days=1) - pd.DateOffset(months=3 if kind == "quarter" else 12))
    if "T" not in published:
        published += "T18:00:00+05:30"
    return {"source": "nse", "basis": basis, "kind": kind, "start": start.date().isoformat(), "end": end,
            "published_at": published, "document": document or f"{basis}-{kind}-{end}-{published}.xml",
            "format": fmt, "figures": figures,
            "missing": {n: "the filing has no such line" for n in FIELDS if n not in figures}}


def only(answer: dict, kind: str = "quarters") -> dict:
    (period,) = answer[kind]
    return period


# ---------------------------------------------------------------------------
# The invariant: nothing published after D is in the answer for D
# ---------------------------------------------------------------------------

def made_up_history(rng: random.Random) -> list[dict]:
    """Quarters and years with corrections, both bases and Yahoo readings, at
    random times: every rule of the reader meets every other."""
    rows = []
    for year in range(2019, 2026):
        for end in (f"{year}-03-31", f"{year}-06-30", f"{year}-09-30", f"{year}-12-31"):
            for basis in ("consolidated", "standalone"):
                for _ in range(rng.choice((0, 1, 1, 2, 3))):
                    seen = datetime.fromisoformat(f"{end}T10:00:00+05:30") + timedelta(
                        minutes=rng.randrange(60 * 24 * 400))
                    given = {n: rng.randrange(1, 9) * 10 ** 7 for n in FIELDS if rng.random() < 0.8}
                    kind = "year" if end.endswith("03-31") and rng.random() < 0.5 else "quarter"
                    rows.append(filing(end, seen.isoformat(), kind=kind, basis=basis,
                                       document=f"{len(rows)}.xml", **given))
            if rng.random() < 0.5:
                read = datetime.fromisoformat(f"{end}T10:00:00+05:30") + timedelta(days=rng.randrange(500))
                rows.append({**filing(end, read.isoformat(), sales=rng.randrange(1, 99)), "source": "yahoo",
                             "basis": yahoo.UNSTATED, "format": yahoo.STATEMENT, "document": None})
    rng.shuffle(rows)
    return rows


def every_time_in(value) -> list[datetime]:
    """Every publication time an answer mentions, wherever it stands."""
    if isinstance(value, dict):
        return [t for v in value.values() for t in every_time_in(v)]
    if isinstance(value, list):
        return [t for v in value for t in every_time_in(v)]
    if isinstance(value, str) and len(value) > 10 and value[4:5] == "-" and value[10:11] == "T":
        return [datetime.fromisoformat(value)]
    return []


def other_futures(rows: list[dict], moment: datetime):
    """The same past with another future: none, every later row altered, and
    later rows added for every period."""
    past = [r for r in rows if datetime.fromisoformat(r["published_at"]) <= moment]
    later = [r for r in rows if datetime.fromisoformat(r["published_at"]) > moment]
    yield past
    changed = copy.deepcopy(later)
    for row in changed:
        row["figures"] = {n: 123 for n in FIELDS}
        row["missing"] = {}
        row["basis"] = "standalone" if row["basis"] == "consolidated" else "consolidated"
    yield past + changed
    new = (moment + timedelta(seconds=1)).isoformat()
    yield rows + [{**r, "published_at": new, "document": "new.xml", "figures": {n: 7 for n in FIELDS},
                   "missing": {}} for r in past]
    yield rows + [filing("2030-03-31", new, basis=b, sales=1) for b in ("consolidated", "standalone")]


def test_an_answer_holds_nothing_published_after_its_day():
    rng = random.Random(21)
    read_on = datetime(2026, 12, 29, 12, tzinfo=IST)
    companies = filed_rows()
    for symbol in YAHOO:
        companies[symbol] = companies.get(symbol, []) + [
            {**r, "source": "yahoo", "published_at": read_on.isoformat()} for r in yahoo_rows(symbol)]
    histories = [*filter(None, companies.values()), *(made_up_history(rng) for _ in range(12))]
    held = 0
    for rows in histories:
        times = sorted(datetime.fromisoformat(r["published_at"]) for r in rows)
        moments = [times[0] - timedelta(seconds=1), *times, times[-1] + timedelta(days=9)]
        moments += [times[0] + rng.random() * (times[-1] - times[0]) for _ in range(12)]
        for moment in rng.sample(moments, min(len(moments), 25)):
            answer = st.as_known_on(rows, moment)
            assert all(t <= moment for t in every_time_in(answer))
            for other in other_futures(rows, moment):
                assert st.as_known_on(other, moment) == answer
            held += len(answer["quarters"]) + len(answer["years"])
    assert held > 1000                      # the answers were not empty


def test_every_figure_is_the_newest_known_one():
    """Against a slow reading of the rule, row by row in time."""
    rng = random.Random(5)
    for _ in range(12):
        rows = made_up_history(rng)
        moment = datetime(rng.randrange(2020, 2027), rng.randrange(1, 13), 15, tzinfo=IST)
        answer = st.as_known_on(rows, moment)
        in_time = sorted(rows, key=lambda r: datetime.fromisoformat(r["published_at"]))
        want: dict = {}
        for source, basis in (("yahoo", yahoo.UNSTATED), ("nse", answer["basis"])):
            periods: dict = {}
            for row in in_time:
                if (row["source"], row["basis"]) == (source, basis) and \
                        datetime.fromisoformat(row["published_at"]) <= moment:
                    periods.setdefault((row["kind"], row["end"]), {}).update(row["figures"])
            want.update(periods)            # a period NSE gives replaces Yahoo's whole
        got = {(p["kind"], p["end"]): p["figures"] for p in answer["quarters"] + answer["years"]}
        assert got == want and got


# ---------------------------------------------------------------------------
# A day, a time and its zone
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("moment, known", [
    (date(2026, 10, 14), False), (date(2026, 10, 15), True),
    (datetime(2026, 10, 15, 15, 55, 22, tzinfo=IST), False),
    (datetime(2026, 10, 15, 15, 55, 23, tzinfo=IST), True),
    (datetime(2026, 10, 15, 10, 25, 22, tzinfo=timezone.utc), False),
    (datetime(2026, 10, 15, 10, 25, 23, tzinfo=timezone.utc), True),
])
def test_a_filing_is_known_from_its_second_and_a_day_ends_in_india(moment, known):
    """POLYCAB's September 2026 results, out at 15:55:23 on 15 October."""
    rows = [r for r in filed_rows()["POLYCAB"] if r["document"] == POLYCAB_SEP26]
    assert bool(st.as_known_on(rows, moment)["quarters"]) is known


def test_a_day_ends_at_midnight_in_india_not_in_london():
    rows = [filing("2026-09-30", "2026-10-16T00:30:00+05:30", sales=1)]     # still 15 October in UTC
    assert not st.as_known_on(rows, date(2026, 10, 15))["quarters"]
    assert st.as_known_on(rows, date(2026, 10, 16))["quarters"]


def test_a_time_without_a_zone_is_refused():
    with pytest.raises(ValueError, match="zone"):
        st.as_known_on([], datetime(2026, 10, 15, 12))


# ---------------------------------------------------------------------------
# Corrections, and lines a later filing leaves out
# ---------------------------------------------------------------------------

def test_a_corrected_figure_is_read_from_its_own_day_and_the_old_one_before():
    rows = [filing("2026-03-31", "2026-05-10", sales=100, net_profit=10),
            filing("2026-03-31", "2026-08-01", sales=90, net_profit=10)]
    before = only(st.as_known_on(rows, date(2026, 7, 31)))
    after = only(st.as_known_on(rows, date(2026, 8, 1)))
    assert (before["figures"]["sales"], before["restated"]) == (100, {})
    assert after["figures"]["sales"] == 90
    assert after["restated"] == {"sales": {"was": 100, "since": "2026-08-01T18:00:00+05:30"}}
    assert after["published_at"].startswith("2026-05-10")         # the period was known since May


def test_a_later_filing_that_leaves_a_line_out_does_not_take_it_back():
    rows = [filing("2026-03-31", "2026-05-10", sales=100, debt=40),
            filing("2026-03-31", "2026-08-01", sales=101)]
    period = only(st.as_known_on(rows, date(2026, 9, 1)))
    assert period["figures"] == {"sales": 101, "debt": 40}
    assert period["dated"]["debt"].startswith("2026-05-10")
    assert "debt" not in period["missing"] and period["missing"]["net_profit"]


def test_the_order_of_reading_changes_no_answer():
    """100, corrected to 90, corrected back to 100: whichever document is read
    last, the answer after each filing is the same."""
    documents = [filing("2026-03-31", f"2026-0{month}-10", document=f"{month}.xml", sales=sales)
                 for month, sales in ((5, 100), (6, 90), (7, 100))]
    for order in itertools.permutations(documents):
        company = {"rows": [], "documents": {}, "failed": {}}
        for row in order:
            st.add_document(company, row["document"], [row], datetime(2026, 12, 1, tzinfo=IST))
        assert [only(st.as_known_on(company["rows"], date(2026, m, 20)))["figures"]["sales"]
                for m in (5, 6, 7)] == [100, 90, 100]


# ---------------------------------------------------------------------------
# One basis per answer
# ---------------------------------------------------------------------------

def test_consolidated_is_read_while_the_company_files_it_and_never_mixed():
    both = [filing(end, seen, basis=basis, sales=sales)
            for end, seen in (("2025-12-31", "2026-02-01"), ("2026-03-31", "2026-05-01"))
            for basis, sales in (("consolidated", 200), ("standalone", 100))]
    answer = st.as_known_on(both, date(2026, 6, 1))
    assert answer["basis"] == "consolidated"
    assert [q["figures"]["sales"] for q in answer["quarters"]] == [200, 200]
    # It stops: two quarters late it is still read, after that the standalone figures are.
    alone = [filing(end, seen, basis="standalone", sales=100)
             for end, seen in (("2026-06-30", "2026-08-01"), ("2026-09-30", "2026-11-01"),
                               ("2026-12-31", "2027-02-01"))]
    assert st.as_known_on(both + alone, date(2026, 11, 2))["basis"] == "consolidated"    # 183 days
    later = st.as_known_on(both + alone, date(2027, 2, 2))                                # 275 days
    assert later["basis"] == "standalone" and len(later["quarters"]) == 5
    assert {q["figures"]["sales"] for q in later["quarters"]} == {100}


def test_the_basis_is_the_one_known_that_day():
    rows = [filing("2026-03-31", "2026-05-01", basis="standalone", sales=100),
            filing("2026-03-31", "2026-05-20", basis="consolidated", sales=200)]
    assert st.as_known_on(rows, date(2026, 5, 10))["basis"] == "standalone"
    assert only(st.as_known_on(rows, date(2026, 5, 20)))["figures"]["sales"] == 200
    assert st.as_known_on([], date(2026, 5, 10)) == {"basis": None, "quarters": [], "years": []}


# ---------------------------------------------------------------------------
# Yahoo: periods NSE lacks, from the moment they were first read
# ---------------------------------------------------------------------------

def test_yahoo_agrees_with_the_filing_line_by_line():
    """POLYCAB's September 2026 quarter, read from both."""
    (theirs,) = [r for r in yahoo_rows("POLYCAB") if (r["kind"], r["end"]) == ("quarter", "2026-09-30")]
    (own,) = [r for r in filed_rows()["POLYCAB"] if r["end"] == "2026-09-30"]
    assert theirs["start"] == own["start"] == "2026-07-01"
    assert set(theirs["figures"]) == {"sales", "operating_profit", "net_profit", "other_income"}
    assert all(own["figures"][n] == v for n, v in theirs["figures"].items())


def test_yahoo_fills_only_what_nse_lacks_and_only_since_it_was_read():
    company = {"rows": [filing("2026-06-30", "2026-08-01", sales=60)], "yahoo_asked": None}
    given = [{**filing(end, "2020-01-01", sales=sales), "basis": yahoo.UNSTATED, "format": yahoo.STATEMENT}
             for end, sales in (("2026-06-30", 61), ("2026-03-31", 55))]
    read_at = datetime(2026, 9, 1, 10, tzinfo=IST)
    assert st.add_yahoo(company, given, read_at) == 2

    def sales(moment):
        return {q["end"]: (q["source"], q["figures"]["sales"])
                for q in st.as_known_on(company["rows"], moment)["quarters"]}
    assert sales(read_at - timedelta(seconds=1)) == {"2026-06-30": ("nse", 60)}
    assert sales(read_at) == {"2026-06-30": ("nse", 60), "2026-03-31": ("yahoo", 55)}
    company["rows"].append(filing("2026-03-31", "2026-09-05", sales=54))
    assert sales(date(2026, 9, 4))["2026-03-31"] == ("yahoo", 55)
    assert sales(date(2026, 9, 5))["2026-03-31"] == ("nse", 54)


def test_an_equal_yahoo_reading_adds_nothing_and_a_changed_one_is_a_new_row():
    company = {"rows": [], "yahoo_asked": None}
    first, again, third = (datetime(2026, 9, d, tzinfo=IST) for d in (1, 8, 15))
    assert st.add_yahoo(company, yahoo_rows("POLYCAB"), first) == 8
    assert st.add_yahoo(company, yahoo_rows("POLYCAB"), again) == 0
    changed = yahoo_rows("POLYCAB")
    changed[0]["figures"]["sales"] += 1
    assert st.add_yahoo(company, changed, third) == 1
    assert company["yahoo_asked"] == third.isoformat() and len(company["rows"]) == 9
    old, new = (st.as_known_on(company["rows"], m)["quarters"][0]["figures"]["sales"] for m in (again, third))
    assert new == old + 1


def test_yahoo_lines_that_did_not_agree_are_named_not_given():
    for symbol, lender in (("POLYCAB", False), ("KOTAKBANK", True), ("ICICIGI", True)):
        rows = yahoo_rows(symbol, lender=lender)
        assert {r["kind"] for r in rows} == {"quarter", "year"}
        for row in rows:
            assert set(row["figures"]) | set(row["missing"]) == set(FIELDS)
            assert not set(row["figures"]) & set(row["missing"]) and all(row["missing"].values())
            assert not {"receivables", "debt", "share_count"} & set(row["figures"])
            assert ("sales" in row["figures"]) is not lender
            if row["kind"] == "year":
                assert not {"operating_profit", "other_income"} & set(row["figures"])
    # A bank's statement has no operating line: its sales are not taken even when no filing said it is one.
    assert all("sales" not in r["figures"] for r in yahoo_rows("KOTAKBANK"))


def test_a_yahoo_period_without_figures_or_a_month_end_gives_no_row():
    income = pd.DataFrame({"2026-09-30": {"Total Revenue": float("nan"), "Operating Income": 5.0},
                           "2026-06-29": {"Total Revenue": 10.0, "Operating Income": 5.0},
                           "2024-02-29": {"Total Revenue": 10.0, "Operating Income": 5.0}})
    (row,) = yahoo.rows(income, None, None)
    assert (row["start"], row["end"], row["figures"]) == ("2023-12-01", "2024-02-29", {"sales": 10})
    assert yahoo.rows(None, None, None) == []


# ---------------------------------------------------------------------------
# Coverage
# ---------------------------------------------------------------------------

def test_coverage_counts_companies_by_periods_and_names_the_empty_ones():
    ends = [d.date().isoformat() for d in pd.date_range("2023-12-31", periods=12, freq="QE")]
    march = [f"{y}-03-31" for y in range(2022, 2027)]
    twelve = [filing(e, "2026-11-01", sales=1) for e in ends]
    five = [filing(e, "2026-11-01", kind="year", sales=1, debt=2) for e in march]
    from_yahoo = [{**twelve[0], "source": "yahoo", "basis": yahoo.UNSTATED, "format": yahoo.STATEMENT}]
    companies = {"FULL": twelve + five, "MIXED": twelve[1:] + five[1:] + from_yahoo, "NEW": twelve[-1:],
                 "NONE": [], "LATER": [filing("2026-09-30", "2026-12-01", sales=1)]}
    assert st.coverage(companies, date(2026, 11, 30)) == {
        "companies": 5, "with_figures": 3, "without_figures": ["LATER", "NONE"],
        "many_quarters": 2, "many_quarters_nse": 1, "many_years": 1, "many_years_nse": 1,
        "never_given": {n: 0 if n == "sales" else 1 if n == "debt" else 3 for n in FIELDS}}


# ---------------------------------------------------------------------------
# The files
# ---------------------------------------------------------------------------

def test_a_document_is_kept_once_and_a_file_comes_back_as_written(tmp_path):
    store = st.FinancialStore(tmp_path)
    rows, read_at = filed_rows()["ADVANIHOTR"], datetime(2026, 12, 29, tzinfo=IST)
    for _ in range(2):
        store.update("M&M", lambda company: st.add_document(company, "a.xml", rows, read_at, "one column blank"))
    company = store.load("M&M")
    assert company["rows"] == rows
    assert company["documents"] == {"a.xml": {"read_at": read_at.isoformat(), "rows": len(rows),
                                              "why": "one column blank"}}
    assert store.symbols() == ["M&M"]


def test_a_file_that_cannot_be_read_is_not_written_over(tmp_path):
    store = st.FinancialStore(tmp_path)
    store.path("TCS").write_text('{"rows": [', encoding="utf-8")
    with pytest.raises(ValueError):
        store.update("TCS", lambda company: company["rows"].append({}))
    assert store.path("TCS").read_text(encoding="utf-8") == '{"rows": ['


def test_a_change_that_fails_leaves_the_file_as_it_was(tmp_path):
    store = st.FinancialStore(tmp_path)
    store.update("TCS", lambda company: company["rows"].append({"a": 1}))

    def half(company):
        company["rows"].clear()
        raise RuntimeError("stopped")
    with pytest.raises(RuntimeError):
        store.update("TCS", half)
    assert store.load("TCS")["rows"] == [{"a": 1}]


def test_two_writers_lose_nothing(tmp_path):
    def write(name):
        store = st.FinancialStore(tmp_path)
        for n in range(15):
            store.update("TCS", lambda company: company["rows"].append(f"{name}{n}"))
    threads = [threading.Thread(target=write, args=(name,)) for name in "abc"]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert sorted(st.FinancialStore(tmp_path).load("TCS")["rows"]) == sorted(
        f"{name}{n}" for name in "abc" for n in range(15))


@pytest.mark.parametrize("symbol", ["../up", "a/b", "", None, ".lock"])
def test_a_name_that_is_no_symbol_names_no_file(tmp_path, symbol):
    with pytest.raises(ValueError):
        st.FinancialStore(tmp_path).path(symbol)


# ---------------------------------------------------------------------------
# The block
# ---------------------------------------------------------------------------

def years(*pairs, last=2026, fmt="INDAS") -> list[dict]:
    """Years ending in March, newest first, from (cash, profit) pairs."""
    rows = [filing(f"{last - n}-03-31", f"{last - n}-05-10", kind="year", fmt=fmt,
                   **{k: v for k, v in (("cash_from_operations", cash), ("net_profit", profit)) if v is not None})
            for n, (cash, profit) in enumerate(pairs)]
    return st.as_known_on(rows, date(2027, 1, 1))["years"]


def test_cash_over_profit_adds_both_up_over_the_years():
    five = years((50, 100), (60, 100), (40, 100), (10, 100), (90, 100))
    assert cash_over_profit(five, 3) == pytest.approx(0.5)
    assert cash_over_profit(five, 5) == pytest.approx(0.5)
    assert cash_over_profit(years((50, 100), (-80, 100), (40, 50)), 3) == pytest.approx(0.04)


@pytest.mark.parametrize("why, given", [
    ("too few years", lambda: years((1, 1), (1, 1))),
    ("a year between them is absent", lambda: [y for y in years((1, 1), (1, 1), (1, 1), (1, 1))
                                               if y["end"] != "2025-03-31"]),
    ("a year without cash", lambda: years((1, 1), (None, 1), (1, 1))),
    ("a year without profit", lambda: years((1, 1), (1, None), (1, 1))),
    ("losses add up to more", lambda: years((1, 1), (1, -5), (1, 1))),
    ("a profit of nothing", lambda: years((1, 5), (1, -5), (1, 0))),
    ("a bank", lambda: years((1, 1), (1, 1), (1, 1), fmt="BANKING")),
    ("a lender", lambda: years((1, 1), (1, 1), (1, 1), fmt="NBFC_INDAS")),
    ("a lender by Yahoo's statement", lambda: years((1, 1), (1, 1), (1, 1), fmt=yahoo.LENDER_STATEMENT)),
])
def test_no_cash_ratio_where_it_would_mislead(why, given):
    assert cash_over_profit(given(), 3) is None


def test_the_block_shows_crores_filing_days_reasons_and_corrections():
    rows = [*filed_rows()["ADVANIHOTR"],
            filing("2024-03-31", "2024-08-01", kind="year", basis="standalone", net_profit=255_000_000)]
    text = render("ADVANIHOTR", st.as_known_on(rows, date(2024, 12, 31)))
    assert text.splitlines() == [
        "=== Reported financials: ADVANIHOTR (standalone, ₹ crore, '-' is not given) ===",
        "Year to | filed | sales | operating profit | net profit | cash from operations | receivables | debt"
        " | other income | shares (crore)",
        "2024-03-31 | 2024-05-23 | 105.4 | 33.9 | 25.5 | 29.2 | 0.7 | 0.8 | 3.0 | 9.24",
        "Quarter to | filed | sales | operating profit | net profit | receivables | debt | other income"
        " | shares (crore)",
        "2024-03-31 | 2024-05-23 | 32.6 | 14.3 | 10.6 | 0.7 | 0.8 | 1.0 | 9.24",
        "2018-03-31 | 2018-06-19 | 19.7 | 7.1 | 4.3 | - | - | 0.2 | 4.62",
        "2017-03-31 | 2018-06-19 | 18.0 | 6.7 | 4.1 | - | - | 0.5 | 4.62",
        "Not given:",
        "- quarters: receivables (the filing has no TradeReceivablesCurrent)",
        "- quarters: debt (the filing has no BorrowingsCurrent or BorrowingsNoncurrent)",
        "Restated:",
        "- net profit of the year to 2024-03-31: 25.0 until 2024-08-01, then 25.5"]


def test_the_block_names_yahoo_and_each_reason_once():
    company = {"rows": filed_rows()["KOTAKBANK"], "yahoo_asked": None}
    st.add_yahoo(company, yahoo_rows("KOTAKBANK", lender=True), datetime(2026, 11, 1, tzinfo=IST))
    text = render("KOTAKBANK", st.as_known_on(company["rows"], date(2026, 12, 1)))
    assert "2026-09-30 | 2026-11-01 (Yahoo, first read) | - | - | 5,645 | " in text
    assert "2021-09-30 | 2021-10-26 | 6,596 | 3,120 | 2,032 | " in text
    reasons = text.split("Not given:\n")[1].splitlines()
    assert "- years: sales; quarters: sales (Yahoo's sales of a lender or an insurer are another figure)" in reasons
    assert "Cash from operations over net profit" not in text
    held = [line.rsplit(" (", 1)[1] for line in reasons]
    assert len(held) == len(set(held))


def test_the_block_holds_eight_periods_and_nothing_known_gives_no_text():
    ends = [d.date().isoformat() for d in pd.date_range("2023-12-31", periods=12, freq="QE")]
    text = render("X", st.as_known_on([filing(e, "2026-11-01", sales=10 ** 7) for e in ends], date(2026, 12, 1)))
    assert [line[:10] for line in text.splitlines() if line[:2] == "20"] == ends[::-1][:8]
    assert render("X", st.as_known_on([], date(2026, 12, 1))) == ""
