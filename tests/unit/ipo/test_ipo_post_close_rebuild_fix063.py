"""FIX-063: the one-off rebuild of the post-close rows the sweep missed
(scripts/ipo_post_close.py) and the gate's count. Fully offline.
"""
import json
from datetime import date, datetime, timezone

import pytest

import scripts.ipo_post_close as script
from backend.shared.schemas.audit import AuditOutcome
from core.audit.store import AuditOutcomeStore
from core.ipo.extract import IpoSubstance
from core.ipo.hype import HypeReading
from core.ipo.research import ResearchDoc, ResearchDossier, _cache_path
from core.ipo.signals import IpoSignalSnapshot, IpoSignalStore
from core.ipo.verdict import IpoVerdict, ShortView
from core.ipo.verdicts import IpoVerdictStore

ON = date(2026, 12, 12)
EARLY = {"qib": 0.77, "nii": 13.05, "retail": 10.07, "total": 8.06}
FINAL = {"qib": 133.27, "nii": 270.71, "retail": 87.35, "total": 139.82}


def _utc(day, hhmm):
    return datetime.fromisoformat(f"{day}T{hhmm}:00+05:30").astimezone(timezone.utc).isoformat()


def _past(symbol, listing=""):
    return {"symbol": symbol, "company": f"{symbol} Limited", "listing_date": listing,
            "issue_start": "", "issue_end": "", "issue_price": 100.0}


class Prod:
    """Production's files, in a temporary folder."""
    stamp = "Updated as on 04-Dec-2026 19:00:00"

    def __init__(self, tmp_path):
        self.dir, self.cache, self.asked = tmp_path / "ipo", tmp_path / "cache.json", []

    def issue(self, symbol, close, *, read=None, book=FINAL, start="2026-12-02", lean="weak"):
        """One issue as the sweep left it: its last reading and its T-1 verdict."""
        read = read or close
        assert IpoSignalStore(str(self.dir)).append(IpoSignalSnapshot(
            symbol=symbol, captured_at=_utc(read, "17:45"), state="open", issue_start=start,
            issue_end=close, combined=dict(book), cutoff_share=0.3))
        self.verdict(symbol, close, state="open", as_of=_utc(read, "08:00"), lean=lean, size=640.0)

    def verdict(self, symbol, close, *, state, as_of, lean="strong", written=None, size=None):
        assert self.verdicts.append(
            IpoVerdict(symbol=symbol, close_date=close, state=state, demand=50.0, as_of=as_of,
                       short=ShortView(lean=lean, evidenced=state != "open")),
            HypeReading(symbol=symbol, features={"issue_size_cr": size}),
            written_at=written or as_of)

    @property
    def verdicts(self):
        return IpoVerdictStore(str(self.dir))

    def lists(self, *past, degraded=False):
        self.cache.write_text(json.dumps({"fetched_at": "", "degraded": degraded, "current": [],
                                          "upcoming": [], "past": list(past)}), encoding="utf-8")

    def nse(self, symbol, price=None):
        self.asked.append(symbol)
        return {"symbol": symbol, "updated_at": self.stamp, "combined": dict(FINAL),
                "nse_only": {}, "cutoff_share": 0.2, "issue_size_cr": None}

    def run(self, *, nse=None, **kw):
        return script.rebuild(ON, ledgers_dir=str(self.dir), cache_path=str(self.cache),
                              fetch_ladder=nse or self.nse, **kw)

    def files(self):
        return {p.name: p.read_bytes() for p in sorted(self.dir.glob("*.jsonl"))}


@pytest.fixture
def prod(tmp_path, monkeypatch):
    """Any search, extraction or note the rebuild asks for is recorded, and
    fails the test at the end (`analyse` would swallow a raise)."""
    import core.ipo.deep_dive as dd
    spent = []
    for name in ("research_issue", "extract_substance", "narrate"):
        monkeypatch.setattr(dd, name, lambda *a, _name=name, **k: spent.append(_name))
    yield Prod(tmp_path)
    assert spent == []


def test_the_rebuild_writes_each_missing_row_once_and_says_from_what(prod):
    prod.issue("MONOMARK", "2026-12-04", read="2026-12-02", book=EARLY)      # no row, early book
    prod.issue("ENCUBE", "2026-12-07")                                       # no row, final book
    prod.lists(_past("MONOMARK", "2026-12-09"), _past("ENCUBE"))

    out = prod.run(write=True)

    assert (out["wrote"], out["due"], out["written"]) == (True, 2, 2)
    got = {r["symbol"]: r for r in out["rows"]}
    assert (got["MONOMARK"]["book"], got["ENCUBE"]["book"]) == ("read again from NSE",
                                                                "the capture ledger")
    assert got["MONOMARK"]["was"] == {"state": "open", "lean": "weak", "evidenced": False,
                                      "as_of": _utc("2026-12-02", "08:00")}
    assert prod.asked == ["MONOMARK"]
    # `listed` marks a row written once the outcome could be known.
    for symbol, close, state in (("MONOMARK", "2026-12-04", "listed"),
                                 ("ENCUBE", "2026-12-07", "closed")):
        newest = prod.verdicts.latest(symbol, close)
        assert (newest.verdict.state, newest.verdict.short.lean) == (state, "strong")
        assert newest.verdict.short.evidenced is True and newest.narration.text == ""
        assert newest.hype.features["issue_size_cr"] == 640.0

    before = prod.files()
    again = prod.run(write=True)
    assert (again["due"], again["left_alone"]) == (0, {"already_on_a_final_book": 2})
    assert prod.files() == before and prod.asked == ["MONOMARK"]


def test_the_dry_run_prints_the_same_rows_and_writes_nothing(prod):
    prod.issue("MONOMARK", "2026-12-04", read="2026-12-02", book=EARLY)
    prod.issue("ENCUBE", "2026-12-07")
    prod.lists(_past("MONOMARK", "2026-12-09"), _past("ENCUBE"))
    before = prod.files()

    dry = prod.run()
    assert (dry["wrote"], dry["written"]) == (False, 2) and prod.files() == before

    def but_the_moment(rows):                    # `as_of` is when NSE was asked
        return [{k: v for k, v in r.items() if k != "as_of"} for r in rows]
    assert but_the_moment(dry["rows"]) == but_the_moment(prod.run(write=True)["rows"])


def test_a_post_close_row_judged_on_an_early_book_is_judged_again(prod):
    """MATANGI: `evidenced`, mixed, on the book of the day before the close."""
    prod.stamp = "Updated as on 03-Dec-2026 18:57:00"
    prod.issue("MATANGI", "2026-12-03", read="2026-12-02", book=EARLY)
    prod.verdict("MATANGI", "2026-12-03", state="closed", as_of=_utc("2026-12-02", "17:45"),
                 lean="mixed", written=_utc("2026-12-04", "19:00"))
    prod.lists(_past("MATANGI", "2026-12-08"))
    row, = prod.run(write=True)["rows"]
    assert (row["was"]["evidenced"], row["was"]["lean"], row["lean"]) == (True, "mixed", "strong")
    assert prod.verdicts.latest("MATANGI", "2026-12-03").verdict.short.lean == "strong"


def test_what_the_rebuild_leaves_alone(prod):
    prod.issue("OLD", "2026-09-23", start="2026-09-21")
    prod.issue("FIRSTDAY", "2026-09-24", start="2026-09-22")
    prod.issue("OPEN", "2026-12-12", read="2026-12-11")
    prod.issue("DONE", "2026-12-07")
    prod.verdict("DONE", "2026-12-07", state="closed", as_of=_utc("2026-12-07", "17:45"))
    prod.lists(*(_past(s) for s in ("OLD", "FIRSTDAY", "OPEN", "DONE")))
    out = prod.run(write=True)
    assert [r["symbol"] for r in out["rows"]] == ["FIRSTDAY"]
    assert out["left_alone"] == {"before_24_sep": 1, "still_open": 1, "already_on_a_final_book": 1}


def test_an_extended_issue_gets_one_row_under_its_last_close_day(prod):
    prod.issue("EXT", "2026-12-04", read="2026-12-03")
    prod.verdict("EXT", "2026-12-08", state="open", as_of=_utc("2026-12-07", "08:00"), lean="weak")
    prod.stamp = "Updated as on 08-Dec-2026 19:00:00"
    prod.lists(_past("EXT"))
    out = prod.run(write=True)
    assert [(r["symbol"], r["close_date"]) for r in out["rows"]] == [("EXT", "2026-12-08")]
    assert prod.verdicts.load_key("EXT", "2026-12-04")[-1].verdict.state == "open"


def test_with_no_final_book_the_issue_is_named_and_nothing_is_written(prod):
    prod.issue("MONOMARK", "2026-12-04", read="2026-12-02", book=EARLY)
    prod.lists(_past("MONOMARK"))
    before = prod.files()
    out = prod.run(write=True, nse=lambda *a: None)
    assert out["written"] == 0 and out["rows"][0]["result"] == "no_final_book"
    assert prod.files() == before


def test_the_cached_extraction_counts_and_a_missing_one_reads_dark(prod):
    from core.ipo.deep_dive import _store_substance, _substance_cache_path
    from core.ipo.extract import Sourced
    fetched, research = "2026-12-06T13:30:00+00:00", prod.dir / "research"
    for symbol in ("WITH", "WITHOUT"):
        prod.issue(symbol, "2026-12-07")
        path = _cache_path(research, symbol, "2026-12-07")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(ResearchDossier(
            symbol=symbol, company="X", close_date="2026-12-07", fetched_at=fetched,
            docs=[ResearchDoc(kind="rhp", url="https://x.test/1", content="c")],
        ).model_dump_json(), encoding="utf-8")

    def pat(year, crore):
        return Sourced(value=crore, as_of=year, source_url="https://x.test/1",
                       status="corroborated", sources=["https://x.test/1", "https://y.test/2"])
    _store_substance(_substance_cache_path(research, "WITH", "2026-12-07"), fetched,
                     IpoSubstance(symbol="WITH", company="X", docs_extracted=3,
                                  pat_cr=[pat("FY2025", 100.0), pat("FY2026", 150.0)]))
    prod.lists(_past("WITH"), _past("WITHOUT"))
    assert [r["result"] for r in prod.run(write=True)["rows"]] == ["written", "written"]
    growth = {s: prod.verdicts.latest(s, "2026-12-07").substance.features["pat_growth"]
              for s in ("WITH", "WITHOUT")}
    assert growth["WITH"] == pytest.approx(1.5) and growth["WITHOUT"] is None      # a yearly multiple


@pytest.mark.parametrize("degraded,rows", [(False, []), (True, [_past("MONOMARK")])])
def test_without_fresh_lists_nothing_is_rebuilt(prod, degraded, rows):
    prod.issue("MONOMARK", "2026-12-04")
    prod.lists(*rows, degraded=degraded)
    before = prod.files()
    with pytest.raises(SystemExit, match="nothing rebuilt"):
        prod.run(write=True)
    assert prod.files() == before


# ─────────────────────────── the gate's count ────────────────────────────

@pytest.fixture
def audit(tmp_path):
    return AuditOutcomeStore(user_id="owner", base_dir=str(tmp_path / "portfolio"))


def _graded(audit, symbol, close, listed, ret, horizon=1):
    audit.append(AuditOutcome(
        ref=f"ipo:{close}|{symbol}", lane="ipo", user_id="owner", symbol=symbol, verdict="strong",
        issued_on=close, horizon_td=horizon, graded_on=listed, entry_close=100.0,
        exit_close=100.0 + ret, return_pct=ret, bench_entry=25000.0, bench_exit=25000.0,
        bench_pct=0.0, excess_pct=-5.0, correct=None,
        graded_at=f"{listed}T14:00:00+00:00"))


def test_the_tally_counts_returns_and_keeps_rebuilt_rows_apart(prod, audit):
    close, listed = "2026-12-04", "2026-12-09"

    def row(symbol, ret, *, written, lean="strong", as_of=_utc(close, "17:45"), state="closed"):
        prod.verdict(symbol, close, state=state, as_of=as_of, lean=lean, written=written)
        if ret is not None:
            _graded(audit, symbol, close, listed, ret)
    row("FWDUP", 12.0, written=_utc("2026-12-05", "19:00"))
    row("FWDDOWN", -3.0, written=_utc("2026-12-08", "19:00"))
    row("REBUILT", 4.0, written=_utc("2026-12-12", "11:00"), state="listed")
    row("LISTINGDAY", 4.0, written=_utc(listed, "00:10"))                # in UTC it is still 8 Dec
    row("WEAKFLAT", 0.0, written=_utc("2026-12-05", "19:00"), lean="weak")
    row("EARLYBOOK", 9.0, written=_utc("2026-12-05", "19:00"), as_of=_utc(close, "08:00"))
    row("TMINUS1", 9.0, written=_utc("2026-12-03", "19:00"), state="open")
    row("UNLISTED", None, written=_utc("2026-12-05", "19:00"))
    _graded(audit, "UNLISTED", close, listed, 50.0, horizon=5)           # not the listing day
    before = (prod.files(), audit.path.read_bytes())

    out = script.tally(ledgers_dir=str(prod.dir), audit_store=audit)

    assert out["leans"]["strong"]["forward"] == {"n": 2, "positive": 1}
    assert out["leans"]["strong"]["rebuilt"] == {"n": 2, "positive": 2}
    assert out["leans"]["weak"]["forward"] == {"n": 1, "positive": 0}        # flat is not a gain
    assert out["leans"]["strong"]["history"]["positive"] == 0.92
    assert out["left_out"] == {"not_on_a_final_book": ["EARLYBOOK", "TMINUS1"],
                               "no_day_1_return": ["UNLISTED"], "no_lean": []}
    assert (prod.files(), audit.path.read_bytes()) == before


def test_the_tally_reads_the_newest_row_of_the_last_close_day(prod, audit):
    def row(close, state, as_of, lean, written):
        prod.verdict("EXT", close, state=state, as_of=as_of, lean=lean, written=written)
    row("2026-12-04", "closed", _utc("2026-12-04", "17:45"), "weak", _utc("2026-12-05", "19:00"))
    row("2026-12-08", "open", _utc("2026-12-07", "17:45"), "mixed", _utc("2026-12-07", "19:00"))
    row("2026-12-08", "closed", _utc("2026-12-08", "17:45"), "strong", _utc("2026-12-09", "19:00"))
    for close in ("2026-12-04", "2026-12-08"):
        _graded(audit, "EXT", close, "2026-12-11", 20.0)
    leans = script.tally(ledgers_dir=str(prod.dir), audit_store=audit)["leans"]
    assert {k: v["forward"]["n"] for k, v in leans.items()} == {"strong": 1, "mixed": 0, "weak": 0}


@pytest.mark.parametrize("argv,called", [([], ("rebuild", False)), (["--write"], ("rebuild", True)),
                                         (["--tally"], ("tally", None))])
def test_the_command_writes_only_when_told_to(monkeypatch, capsys, argv, called):
    calls = []
    monkeypatch.setattr(script, "configure_logging", lambda **k: None)
    monkeypatch.setattr(script, "rebuild", lambda on, write: calls.append(("rebuild", write)) or {})
    monkeypatch.setattr(script, "tally", lambda: calls.append(("tally", None)) or {})
    script.main(argv)
    assert calls == [called] and json.loads(capsys.readouterr().out) == {}
