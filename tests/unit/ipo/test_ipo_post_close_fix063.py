"""FIX-063 (B-168): every closed IPO gets its post-close verdict row, and only
a final book may back one. Fully offline.

Two faults, both read in production on 10 Dec 2026:

  1. The evening sweep looked only at cache rows that carry a close date, and
     NSE's `past` list carries none. 17 of the 39 issues closed since 24 Sep
     left `current` before 19:00 the next day and never got their row.
  2. The refresh failed on 3 and 4 Dec, so MATANGI (closed 3 Dec) was judged
     on the book of 2 Dec: `mixed`, where its final book says `strong`.

The capture ledger knows both the window and the last reading. NSE still
serves a closed issue's final book per symbol, stamped 19:00 on the close day.
"""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from core.ipo.deep_dive import candidates, run_deep_dive_sweep
from core.ipo.hype import HypeReading
from core.ipo.signals import IpoSignalSnapshot, IpoSignalStore
from core.ipo.verdict import IpoVerdict, ShortView
from core.ipo.verdicts import IpoVerdictStore

START, CLOSE = "2026-12-02", "2026-12-04"                 # MONOMARK's own window
NEXT_EVENING = date(2026, 12, 5)

# MONOMARK's real books, rounded: the ledger's last reading (2 Dec 17:45, two
# days before the close) and NSE's final one (4 Dec 19:00, read on 10 Dec).
EARLY = {"qib": 0.77, "nii": 13.05, "retail": 10.07, "total": 8.06}
FINAL = {"qib": 133.27, "nii": 270.71, "retail": 87.35, "total": 139.82}


def _utc(day: str, hhmm: str) -> str:
    """An IST wall-clock moment as the ledger stores it: ISO, UTC."""
    ist = datetime.fromisoformat(f"{day}T{hhmm}:00+05:30")
    return ist.astimezone(timezone.utc).isoformat()


def _snap(symbol="MONOMARK", day=CLOSE, hhmm="17:45", book=None, start=START, end=CLOSE, **kw):
    return IpoSignalSnapshot(symbol=symbol, captured_at=_utc(day, hhmm), state="open",
                             issue_start=start, issue_end=end,
                             combined=dict(book or FINAL), cutoff_share=0.3, **kw)


def _past(symbol="MONOMARK", **extra):
    """The row as NSE's past list gives it: no window, a listing date once listed."""
    return {"symbol": symbol, "company": f"{symbol} Limited", "listing_date": "",
            "issue_start": "", "issue_end": "", "issue_price": 100.0, **extra}


class Nse:
    """The per-symbol book NSE answers after the close, and how often it was asked."""

    def __init__(self, **books):
        self.books, self.calls = books, []

    def __call__(self, symbol, issue_price=None):
        self.calls.append(symbol)
        book = self.books.get(symbol)
        if book is None:
            return None
        return {"symbol": symbol, "updated_at": "Updated as on 04-Dec-2026 19:00:00",
                "combined": dict(FINAL), "nse_only": {}, "cutoff_share": 0.2,
                "issue_size_cr": None, **book}


def _nothing_searched(query, max_results=3):
    return []


@pytest.fixture(autouse=True)
def _no_model(monkeypatch):
    """The note falls to its template: no test here is about prose."""
    from core.config import settings
    monkeypatch.setattr(settings, "IPO_NARRATE_ENABLED", False, raising=True)


@pytest.fixture
def box(tmp_path):
    """One sweep's world: the three stores and the cache file, all in tmp_path."""
    class Box:
        dirs = {"research_dir": str(tmp_path / "research"),
                "signals_dir": str(tmp_path / "ipo"), "verdicts_dir": str(tmp_path / "ipo")}
        cache = tmp_path / "ipo.json"

        def ledger(self, *snaps):
            store = IpoSignalStore(base_dir=self.dirs["signals_dir"])
            for s in snaps:
                assert store.append(s)
            return store

        @property
        def verdicts(self):
            return IpoVerdictStore(base_dir=self.dirs["verdicts_dir"])

        def write_cache(self, **buckets):
            self.cache.write_text(json.dumps(
                {"fetched_at": "", "degraded": False, "current": [], "upcoming": [],
                 "past": [], **buckets}), encoding="utf-8")

        def sweep(self, on=NEXT_EVENING, **kw):
            return run_deep_dive_sweep(on, cache_path=str(self.cache), client=object(),
                                       **{"search": _nothing_searched, **self.dirs, **kw})
    return Box()


def _t_minus_1(store, symbol="MONOMARK", close=CLOSE, size=640.0, ofs=0.25):
    """The interim row the T-1 sweep leaves behind."""
    store.append(IpoVerdict(symbol=symbol, close_date=close, state="open", demand=5.0,
                            as_of=_utc("2026-12-03", "17:45"), short=ShortView(lean="weak")),
                 HypeReading(symbol=symbol, demand=5.0,
                             features={"issue_size_cr": size, "ofs_share": ofs}),
                 written_at=_utc("2026-12-03", "19:00"))


def _stored(store, symbol, close, *, as_of, state="closed", lean="strong"):
    store.append(IpoVerdict(symbol=symbol, close_date=close, state=state, demand=90.0, as_of=as_of,
                            short=ShortView(lean=lean, evidenced=True)), HypeReading(symbol=symbol))


# ───────────────────── 1. a closed issue is still swept ─────────────────────

@pytest.mark.parametrize("buckets", [
    pytest.param({}, id="dropped-from-every-list"),
    pytest.param({"past": [_past()]}, id="on-past-with-no-dates"),
])
def test_an_issue_that_left_current_the_night_it_closed_still_gets_its_row(box, buckets):
    box.ledger(_snap())
    _t_minus_1(box.verdicts)
    box.write_cache(**buckets)

    result = box.sweep()

    assert (result["candidates"], result["written"], result["errors"]) == (1, 1, 0)
    newest = box.verdicts.latest("MONOMARK", CLOSE)
    assert newest.verdict.state == "closed" and newest.verdict.short.evidenced is True
    assert newest.verdict.short.lean == "strong"
    assert newest.hype.features["qib_x"] == FINAL["qib"]


def test_the_rebuilt_row_keeps_the_size_and_ofs_share_the_feed_row_had(box):
    """The feed's enriched row is gone with `current`; the newest verdict holds
    both figures, and losing them would read as a different issue."""
    box.ledger(_snap())
    _t_minus_1(box.verdicts, size=640.0, ofs=0.25)
    box.write_cache(past=[_past()])
    box.sweep()
    newest = box.verdicts.latest("MONOMARK", CLOSE)
    assert newest.verdict.state == "closed"              # not the T-1 row, which has them anyway
    feats = newest.hype.features
    assert (feats["issue_size_cr"], feats["ofs_share"]) == (640.0, 0.25)


def test_moving_from_current_to_past_between_evenings_writes_no_second_row(box):
    """First evening on `current` (dated, enriched), the next on `past`
    (undated): one book, one reading, one row."""
    box.ledger(_snap())
    box.write_cache(current=[_past(issue_start=START, issue_end=CLOSE, issue_size_cr=640.0)])
    assert box.sweep()["written"] == 1
    box.write_cache(past=[_past()])
    second = box.sweep(date(2026, 12, 6))
    assert (second["candidates"], second["written"], second["deduped"]) == (1, 0, 1)
    assert len(box.verdicts.load_key("MONOMARK", CLOSE)) == 1


@pytest.mark.parametrize("on,listing", [
    (NEXT_EVENING, "2026-12-05"),
    (date(2026, 12, 9), "2026-12-09"),
])
def test_a_listed_issue_is_not_swept_from_the_ledger(box, on, listing):
    box.ledger(_snap())
    box.write_cache(past=[_past(listing_date=listing)])
    result = box.sweep(on)
    assert result["candidates"] == 0 and result["skipped"] == {"listed": 1}


@pytest.mark.parametrize("days,taken", [(1, 1), (14, 1), (15, 0)])
def test_an_issue_that_never_lists_stops_after_14_days(box, days, taken):
    """MOMSBELIEF and NSE were withdrawn: no listing date will ever come, and
    without an end they would hold a slot of the cap for ever."""
    box.ledger(_snap())
    box.write_cache(past=[_past()])
    result = box.sweep(date.fromisoformat(CLOSE) + timedelta(days=days))
    assert result["candidates"] == taken
    assert result["skipped"] == ({} if taken else {"not_listed_in_14_days": 1})


def test_an_old_issue_on_no_list_is_history_not_a_skip(box):
    """The ledger holds every issue ever captured: counting them all each
    evening would bury the reasons that matter."""
    box.ledger(_snap())
    box.write_cache(past=[_past("OTHER")])
    result = box.sweep(date(2026, 12, 25))
    assert (result["candidates"], result["skipped"]) == (0, {"no_close_date": 1})


def test_an_issue_still_open_in_the_ledger_is_not_judged_closed(box):
    box.ledger(_snap(day="2026-12-03"))
    box.write_cache(past=[_past()])
    for on in (date(2026, 12, 3), date(2026, 12, 4)):
        assert box.sweep(on)["candidates"] == 0


def test_a_dated_cache_row_wins_over_the_ledgers_window(box):
    """An extension: the ledger still says 4 Dec, NSE's list says 8 Dec."""
    box.ledger(_snap())
    box.write_cache(current=[_past(issue_start=START, issue_end="2026-12-08")])
    result = box.sweep(NEXT_EVENING)
    assert result["candidates"] == 0 and result["skipped"] == {"open": 1}


def test_an_extension_only_the_verdict_saw_moves_the_close_day(box):
    """The ledger drops a reading whose book did not move, so its window can be
    the old one; the T-1 row was written under the new close date."""
    box.ledger(_snap(day="2026-12-03", hhmm="17:45"))
    _t_minus_1(box.verdicts, close="2026-12-08")
    box.write_cache(past=[_past()])
    assert box.sweep(NEXT_EVENING)["candidates"] == 0
    picked, _ = candidates({"past": [_past()]}, date(2026, 12, 9),
                           snapshots=IpoSignalStore(base_dir=box.dirs["signals_dir"]).load_all(),
                           verdicts=box.verdicts.load_all())
    assert [(c.symbol, c.close_date) for c in picked] == [("MONOMARK", "2026-12-08")]


def test_an_extension_only_the_ledger_saw_moves_the_close_day(box):
    """The other way round: the last T-1 row is under the old close date, and
    only the ledger's newest reading carries the new one (its older readings
    still say the old day)."""
    box.ledger(_snap(day="2026-12-03", book=EARLY),
               _snap(day="2026-12-05", book={**EARLY, "total": 9.0}, end="2026-12-08"))
    _t_minus_1(box.verdicts)                                        # under 4 Dec
    box.write_cache(past=[_past()])
    assert box.sweep(NEXT_EVENING)["candidates"] == 0               # still taking bids
    nse = Nse(MONOMARK={"updated_at": "Updated as on 08-Dec-2026 19:00:00"})
    assert box.sweep(date(2026, 12, 9), fetch_ladder=nse)["written"] == 1
    assert box.verdicts.latest("MONOMARK", "2026-12-08").verdict.short.lean == "strong"


# ───────────────────── 2. the order under the cap ───────────────────────────

def test_the_cap_serves_t_minus_1_then_the_missing_rows_then_the_re_reads(box):
    """Today the largest issues are read again every evening and would starve
    the ones that still lack their row."""
    box.ledger(_snap("STORED"), _snap("MISSING"), _snap("EARLYBOOK", day="2026-12-03"),
               _snap("TMINUS", day="2026-12-05", end="2026-12-06", start="2026-12-04"))
    _stored(box.verdicts, "STORED", CLOSE, as_of=_utc(CLOSE, "17:45"))
    _stored(box.verdicts, "EARLYBOOK", CLOSE, as_of=_utc("2026-12-03", "17:45"))
    closed = dict(issue_start=START, issue_end=CLOSE)
    box.write_cache(current=[
        _past("STORED", issue_size_cr=9000.0, **closed),
        _past("EARLYBOOK", issue_size_cr=300.0, **closed),
        _past("TMINUS", issue_size_cr=10.0, issue_start="2026-12-04", issue_end="2026-12-06"),
    ], past=[_past("MISSING")])
    nse = Nse(EARLYBOOK={})

    result = box.sweep(max_issues=3, fetch_ladder=nse)

    assert [i["symbol"] for i in result["issues"]] == ["TMINUS", "EARLYBOOK", "MISSING"]
    assert result["over_cap"] == ["STORED"]


@pytest.mark.parametrize("first_symbol_stored,level", [(True, "INFO"), (False, "WARNING")])
def test_the_cap_warns_only_when_a_cut_issue_still_lacks_its_row(box, caplog, first_symbol_stored, level):
    box.ledger(_snap("AAA"), _snap("BBB"))
    _stored(box.verdicts, "BBB", CLOSE, as_of=_utc(CLOSE, "17:45"))
    if first_symbol_stored:
        _stored(box.verdicts, "AAA", CLOSE, as_of=_utc(CLOSE, "17:45"))
    box.write_cache(past=[_past("AAA"), _past("BBB")])
    with caplog.at_level("INFO", logger="core.ipo.deep_dive"):
        cap = 1 if first_symbol_stored else 0
        box.sweep(max_issues=cap)
    cut = [r for r in caplog.records if "over the per-sweep cap" in r.message]
    assert [r.levelname for r in cut] == [level]


# ───────────────────── 3. only a final book counts ──────────────────────────

def test_a_book_read_before_the_close_is_read_again_and_the_final_one_judged(box):
    """MONOMARK: the 2 Dec book says weak, the final book says strong."""
    ledger = box.ledger(_snap(day="2026-12-02", book=EARLY))
    box.write_cache(past=[_past()])
    nse = Nse(MONOMARK={})

    result = box.sweep(fetch_ladder=nse)

    assert nse.calls == ["MONOMARK"] and result["written"] == 1
    newest = box.verdicts.latest("MONOMARK", CLOSE)
    assert newest.verdict.short.lean == "strong" and newest.hype.features["qib_x"] == FINAL["qib"]
    last = ledger.load_symbol("MONOMARK")[-1]
    assert (last.state, last.combined["total"], last.issue_end) == ("closed", FINAL["total"], CLOSE)

    # The next evening the ledger holds the final book: nothing is asked again.
    again = box.sweep(date(2026, 12, 6), fetch_ladder=nse)
    assert nse.calls == ["MONOMARK"] and again["deduped"] == 1


def test_the_cache_path_gets_the_same_rule(box):
    """MATANGI's case: still on `current` with its dates, its last book early."""
    box.ledger(_snap(day="2026-12-02", book=EARLY))
    box.write_cache(current=[_past(issue_start=START, issue_end=CLOSE)])
    nse = Nse(MONOMARK={})
    box.sweep(fetch_ladder=nse)
    assert nse.calls == ["MONOMARK"]
    assert box.verdicts.latest("MONOMARK", CLOSE).verdict.short.lean == "strong"


@pytest.mark.parametrize("nse", [
    pytest.param(Nse(), id="no-answer"),
    pytest.param(Nse(MONOMARK={"combined": {"qib": None, "retail": None, "total": None}}),
                 id="an-empty-book"),
    pytest.param(Nse(MONOMARK={"updated_at": "Updated as on 02-Dec-2026 17:00:00"}),
                 id="a-book-from-before-the-close"),
    pytest.param(Nse(MONOMARK={"updated_at": ""}), id="a-book-with-no-date"),
])
def test_with_no_final_book_nothing_is_stored_and_the_next_evening_asks_again(box, nse):
    ledger = box.ledger(_snap(day="2026-12-02", book=EARLY))
    box.write_cache(past=[_past()])
    nse.calls.clear()

    searched = []
    result = box.sweep(fetch_ladder=nse, search=lambda q, max_results=3: searched.append(q) or [])

    assert (result["written"], result["deduped"], result["errors"]) == (0, 0, 0)
    assert result["no_final_book"] == 1 and searched == []      # asked before any search is spent
    assert box.verdicts.load_all() == [] and len(ledger.load_all()) == 1
    box.sweep(date(2026, 12, 6), fetch_ladder=nse)
    assert nse.calls == ["MONOMARK", "MONOMARK"]


def test_an_answer_equal_to_the_last_reading_makes_that_reading_final(box):
    """Nobody bid after the last reading: the ledger keeps no second copy, and
    the sweep writes one row, not one an evening."""
    ledger = box.ledger(_snap(day="2026-12-03", book=FINAL))
    box.write_cache(past=[_past()])
    nse = Nse(MONOMARK={"cutoff_share": 0.3})
    assert box.sweep(fetch_ladder=nse)["written"] == 1
    assert box.sweep(date(2026, 12, 6), fetch_ladder=nse)["deduped"] == 1
    assert len(ledger.load_all()) == 1 and len(box.verdicts.load_all()) == 1


@pytest.mark.parametrize("hhmm,asked", [("16:59", 1), ("17:00", 0), ("17:45", 0)])
def test_a_reading_counts_as_final_from_17_00_on_the_close_day(box, hhmm, asked):
    box.ledger(_snap(hhmm=hhmm))
    box.write_cache(past=[_past()])
    nse = Nse()
    box.sweep(fetch_ladder=nse)
    assert len(nse.calls) == asked


@pytest.mark.parametrize("switch", ["IPO_BID_LADDER_ENABLED", "IPO_SIGNALS_ENABLED"])
def test_the_ladder_and_ledger_switches_stop_the_re_read(box, monkeypatch, switch):
    from core.config import settings
    monkeypatch.setattr(settings, switch, False, raising=True)
    box.ledger(_snap(day="2026-12-02", book=EARLY))
    box.write_cache(past=[_past()])
    nse = Nse(MONOMARK={})
    assert box.sweep(fetch_ladder=nse)["no_final_book"] == 1
    assert nse.calls == [] and box.verdicts.load_all() == []


def test_a_final_book_the_ledger_refuses_is_not_judged(box):
    """The ledger keeps one reading an hour. With one of this hour already
    there, NSE's answer cannot be stored, and the early book must not pass."""
    now = datetime.now(timezone.utc).isoformat()
    ledger = box.ledger(_snap(day="2026-12-02", book=EARLY),
                        IpoSignalSnapshot(symbol="MONOMARK", captured_at=now, state="closed",
                                          issue_start=START, issue_end=CLOSE))   # no total: not a book
    box.write_cache(past=[_past()])
    result = box.sweep(fetch_ladder=Nse(MONOMARK={}))
    assert (result["no_final_book"], result["written"]) == (1, 0)
    assert len(ledger.load_all()) == 2 and box.verdicts.load_all() == []


def test_the_interim_slot_never_asks_for_a_final_book(box):
    box.ledger(_snap(day="2026-12-03", book=EARLY))
    box.write_cache(current=[_past(issue_start=START, issue_end=CLOSE)])
    nse = Nse(MONOMARK={})
    result = box.sweep(date(2026, 12, 3), fetch_ladder=nse)
    assert result["issues"][0]["slot"] == "t_minus_1" and nse.calls == []
    assert box.verdicts.latest("MONOMARK", CLOSE).verdict.short.evidenced is False


def test_the_next_mornings_refresh_never_puts_the_early_book_back(box, monkeypatch):
    """The cache row of a closed issue keeps the last ladder the refresh read,
    and the refresh used to append it to the ledger again whenever the ledger's
    newest row differed. After a re-read it always differs, so at 08:00 the
    early book would return, stamped after the close, and be judged final."""
    import services.data.fetchers.ipo as ipo_mod

    class Feed:
        def listPastIPO(self, *_): return []
        def listUpcomingIPO(self): return []
        def listCurrentIPO(self):
            return [{"symbol": "MONOMARK", "companyName": "MONOMARK Limited", "series": "EQ",
                     "issueStartDate": "02-Dec-2026", "issueEndDate": "04-Dec-2026",
                     "issuePrice": "Rs.100"}]
        def exit(self): pass

    ledger = box.ledger(_snap(day="2026-12-02", book=EARLY))
    box.write_cache(current=[_past(issue_start=START, issue_end=CLOSE, cutoff_share=0.3,
                                   bid_ladder={"combined": dict(EARLY), "nse_only": {}})])
    nse = Nse(MONOMARK={})
    assert box.sweep(fetch_ladder=nse)["written"] == 1

    monkeypatch.setattr(ipo_mod, "_make_nse_client", Feed)
    monkeypatch.setattr(ipo_mod, "fetch_bid_ladder",
                        lambda *a: pytest.fail("a closed issue is not read by the refresh"))
    ipo_mod.refresh_ipo_cache(cache_path=str(box.cache), on=date(2026, 12, 6),
                              signals_dir=box.dirs["signals_dir"])

    assert [r.combined["total"] for r in ledger.load_symbol("MONOMARK")] == [8.06, FINAL["total"]]
    again = box.sweep(date(2026, 12, 6), fetch_ladder=nse)
    assert again["deduped"] == 1 and nse.calls == ["MONOMARK"]
    assert box.verdicts.latest("MONOMARK", CLOSE).verdict.short.lean == "strong"


def test_a_failed_ladder_read_on_the_close_day_is_not_stored_as_a_reading(tmp_path, monkeypatch):
    """The same copy on the close day itself: the 17:45 read fails, the row
    inherits the morning's ladder, and a ledger that never held that ladder (a
    second run inside one hour) must not take it stamped 17:45."""
    import services.data.fetchers.ipo as ipo_mod

    class Feed:
        def listPastIPO(self, *_): return []
        def listUpcomingIPO(self): return []
        def listCurrentIPO(self):
            return [{"symbol": "MONOMARK", "companyName": "MONOMARK Limited", "series": "EQ",
                     "issueStartDate": "02-Dec-2026", "issueEndDate": "04-Dec-2026",
                     "issuePrice": "Rs.100"}]
        def exit(self): pass

    cache = tmp_path / "ipo.json"
    cache.write_text(json.dumps({"current": [_past(
        issue_start=START, issue_end=CLOSE, cutoff_share=0.3,
        bid_ladder={"combined": dict(EARLY), "nse_only": {}})], "upcoming": [], "past": []}))
    monkeypatch.setattr(ipo_mod, "_make_nse_client", Feed)
    monkeypatch.setattr(ipo_mod, "fetch_bid_ladder", lambda *a: None)
    out = ipo_mod.refresh_ipo_cache(cache_path=str(cache), on=date(2026, 12, 4),
                                    signals_dir=str(tmp_path / "ipo"))
    assert out["current"][0]["bid_ladder"]["combined"]["total"] == EARLY["total"]   # the brief's copy
    assert IpoSignalStore(base_dir=str(tmp_path / "ipo")).load_all() == []


def test_with_no_issue_list_at_all_the_ledger_alone_picks_nothing(box):
    """A missing or unreadable cache cannot say which issues have listed."""
    box.ledger(_snap())
    assert not box.cache.exists()
    assert box.sweep()["candidates"] == 0


# ───────────────────── the job's word for it ────────────────────────────────

def _job(monkeypatch, **result):
    from services.scheduler.python import scheduler as sched_mod
    base = {"on": "2026-12-05", "enabled": True, "candidates": 0, "analysed": 0, "written": 0,
            "deduped": 0, "unread": 0, "no_final_book": 0, "errors": 0, "over_cap": [],
            "skipped": {}, "pruned": 0, "issues": []}
    monkeypatch.setattr("core.ipo.deep_dive.run_deep_dive_sweep", lambda: {**base, **result})
    return sched_mod.AutomobileScheduler()._ipo_deep_dive_job()


@pytest.mark.parametrize("result,status", [
    ({"candidates": 2, "written": 1, "no_final_book": 1}, "partial"),
    ({"candidates": 1, "no_final_book": 1}, "partial"),           # NSE was silent, nothing broke
    ({"candidates": 2, "no_final_book": 1, "errors": 1}, "failed"),
    ({"candidates": 2, "written": 2}, "ok"),
])
def test_the_job_says_partial_when_a_final_book_is_missing(monkeypatch, result, status):
    got = _job(monkeypatch, **result)
    assert got["status"] == status
    if status == "partial":
        assert "1 without a final book" in got["note"]
