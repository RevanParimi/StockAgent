"""SHADOW-1 — two shadow shelves beside the live one: the dive as a veto, and
size-balanced. Nothing is bought from them; switching needs the owner's word.

Every expected figure and pick is worked by hand in the test's docstring from
the fixture's own numbers, never asked of the code under test. The rules are
the ones fixed in docs/planning/PI-2026-09/evidence/SHADOW-1-implementation.md
before any shadow row existed:

- the veto shelf: the cut's top N by screen rank (N = the live shelf's
  additions that run), skipping a stock the dive rated below the conviction
  floor or that abstained; companies only;
- the size-balanced shelf: the same walk with at most N // 3 micro companies;
- the rule: at least 8 screens read at 30 sessions, the lead over the live
  shelf and over the NIFTY 50 each with mean and median above +1.00 point and
  ahead in at least 60% of the screens.

The card's acceptance: tests on made-up markets; the shadow rows written
weekly; a monthly read in the scorecard. Independent invariants: a brute-force
oracle over random cuts for the two shelves; the live run identical with the
shadow on and off.
"""
from __future__ import annotations

import itertools
import json
import random
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

import core.discovery as disc
import tests.unit.test_idea_supply_pr004 as pr004
from backend.shared.schemas.audit import AuditOutcome
from backend.shared.schemas.discovery import DiscoveryCandidate, ScreenResult
from core.config import settings
from core.discovery import shadow_shelves as S
from core.intelligence.rl.nse_calendar import next_trading_day, trading_days_after
from core.portfolio import results as R

FLOOR = 0.55
CONFIG = Path(__file__).resolve().parents[2] / "config.yaml"


@pytest.fixture(autouse=True)
def _shadow_on(monkeypatch):
    monkeypatch.setattr(settings, "DISCOVERY_SHADOW_SHELVES", True)
    monkeypatch.setattr(settings, "DISCOVERY_MIN_CONVICTION", FLOOR)
    monkeypatch.setattr(settings, "DISCOVERY_REDIVE_AFTER_DAYS", 30)


def _companies(*symbols):
    return {s: {"series": "EQ", "isin": f"INE{i:06d}01X"} for i, s in enumerate(symbols)}


def _dive(day: str, conviction, *, verdict="BUY", gate="actionable"):
    return {"dive_date": day, "conviction": conviction, "verdict": verdict, "data_gate": gate}


def _form(cut, n, answers, *, buckets=None, companies=None):
    companies = set(cut) if companies is None else set(companies)
    bucket = (lambda s: buckets.get(s, "micro")) if buckets is not None else None
    return S.form(cut, n, answers=answers, floor=FLOOR, is_company=lambda s: s in companies,
                  bucket=bucket)


# ---------------------------------------------------------------------------
# The two shelves of one run
# ---------------------------------------------------------------------------

def test_the_veto_shelf_takes_the_top_ranks_the_dive_does_not_refuse():
    """Cut A..H, N = 3. A was dived at 0.50 (under the 0.55 floor): vetoed.
    B abstained (data gate `abstain`, conviction 0.90): vetoed. C was never
    dived: not vetoed. D was dived at exactly 0.55: at the floor, it passes.
    E's verdict is NEUTRAL at 0.70: the veto reads the conviction, not the
    verdict, so it passes. The shelf is C, D, E; F to H are not walked."""
    answers = {"A": _dive("2026-12-05", 0.50), "B": _dive("2026-12-05", 0.90, gate="abstain"),
               "D": _dive("2026-12-05", 0.55), "E": _dive("2026-12-05", 0.70, verdict="NEUTRAL"),
               "F": _dive("2026-12-05", 0.99)}
    out = _form(list("ABCDEFGH"), 3, answers)
    assert out["veto"] == ["C", "D", "E"]
    assert [(c["symbol"], c["rank"], c["answer"]) for c in out["considered"]] == [
        ("A", 1, "below_floor"), ("B", 2, "abstained"), ("C", 3, "not_dived"),
        ("D", 4, "passes"), ("E", 5, "passes")]
    assert out["considered"][0]["conviction"] == 0.50
    assert "conviction" not in out["considered"][2]


@pytest.mark.parametrize("dive, answer", [
    (None, "not_dived"),
    (_dive("2026-12-05", 0.80, verdict="INSUFFICIENT DATA"), "abstained"),
    (_dive("2026-12-05", 0.80, verdict="insufficient  data"), "abstained"),
    (_dive("2026-12-05", 0.80, gate="ABSTAIN"), "abstained"),
    (_dive("2026-12-05", None), "abstained"),              # no number: no judgement
    (_dive("2026-12-05", "n/a"), "abstained"),
    (_dive("2026-12-05", float("nan")), "abstained"),
    (_dive("2026-12-05", 0.5499), "below_floor"),
    (_dive("2026-12-05", 0.55), "passes"),
    (_dive("2026-12-05", 0.80, gate=""), "passes"),        # a seeded dive: no gate recorded
    (_dive("2026-12-05", 0.80, gate="degraded"), "passes"),
    (_dive("2026-12-05", 0.80, verdict="SELL"), "passes"),
])
def test_the_dives_answer(dive, answer):
    assert S.dive_answer(dive, FLOOR) == answer


def test_the_size_balanced_shelf_keeps_micro_companies_to_one_in_three():
    """Cut M1 (micro), M2 (micro), X (vetoed micro), S1 (small), M3 (micro),
    L1 (large), D1 (mid). N = 3: at most 3 // 3 = 1 micro company. The veto
    shelf: M1, M2, S1 (X is vetoed). The size-balanced shelf: M1 (the one
    micro), M2 skipped by the cap, X vetoed (it does not use the cap), S1,
    M3 skipped, L1: M1, S1, L1. N = 2: no micro company (2 // 3 = 0): S1, L1."""
    cut = ["M1", "M2", "X", "S1", "M3", "L1", "D1"]
    buckets = {"M1": "micro", "M2": "micro", "X": "micro", "S1": "small", "M3": "micro",
               "L1": "large", "D1": "mid"}
    answers = {"X": _dive("2026-12-05", 0.40)}
    three = _form(cut, 3, answers, buckets=buckets)
    assert (three["veto"], three["size"], three["micro_cap"]) == (
        ["M1", "M2", "S1"], ["M1", "S1", "L1"], 1)
    skipped = [c["symbol"] for c in three["considered"] if c.get("size_skipped") == "micro_cap"]
    assert skipped == ["M2", "M3"]
    assert [c["taken"] for c in three["considered"] if c["symbol"] in ("M1", "M2", "S1")] == [
        ["veto", "size"], ["veto"], ["veto", "size"]]
    two = _form(cut, 2, answers, buckets=buckets)
    assert (two["veto"], two["size"], two["micro_cap"]) == (["M1", "M2"], ["S1", "L1"], 0)
    six = _form(cut, 6, answers, buckets=buckets)
    # 6 // 3 = 2 micro: M1, M2, then S1, L1, D1 (M3 is the third micro): five
    # picks, the cut runs out. The veto shelf takes all six companies not vetoed.
    assert six["size"] == ["M1", "M2", "S1", "L1", "D1"]
    assert six["veto"] == ["M1", "M2", "S1", "M3", "L1", "D1"]
    assert [S.micro_cap(n) for n in (0, 1, 2, 3, 5, 6, 9)] == [0, 0, 0, 1, 1, 2, 3]


def test_companies_only_and_no_size_lists():
    """A fund (LIQUIDBEES) and a symbol the listing does not know (GHOST) at
    the top of the cut are never picked. Without the size lists the
    size-balanced shelf is None; the veto shelf is unchanged."""
    cut = ["LIQUIDBEES", "GHOST", "A", "B"]
    out = _form(cut, 2, {}, companies=["A", "B"])
    assert (out["veto"], out["size"]) == (["A", "B"], None)
    assert [c["answer"] for c in out["considered"]] == [
        "not_company", "not_company", "not_dived", "not_dived"]


def test_n_zero_picks_nothing_and_walks_nothing():
    out = _form(["A", "B"], 0, {}, buckets={})
    assert (out["veto"], out["size"], out["considered"]) == ([], [], [])


def test_the_latest_dive_within_the_redive_age():
    """Run day Sat 5 Dec. A: dived 1 Nov (34 days: too old, ignored) and
    10 Nov (25 days): the 10 Nov dive. B: dived 5 Nov (30 days: at the edge,
    kept). C: dived 6 Dec (after the run day): ignored. D: dived on the run
    day. F: 25 Nov listed before 1 Dec; G: 1 Dec listed before 25 Nov: the
    later dive, 1 Dec, whatever the order. With an age of 0 only the run day's
    own dives count."""
    rows = [{"symbol": "A", "dive_date": "2026-11-01", "conviction": 0.9},
            {"symbol": "A", "dive_date": "2026-11-10", "conviction": 0.4},
            {"symbol": "B", "dive_date": "2026-11-05", "conviction": 0.6},
            {"symbol": "C", "dive_date": "2026-12-06", "conviction": 0.6},
            {"symbol": "D", "dive_date": "2026-12-05", "conviction": 0.7},
            {"symbol": "E", "dive_date": "bad"}, "not a row",
            {"symbol": "F", "dive_date": "2026-11-25", "conviction": 0.4},
            {"symbol": "F", "dive_date": "2026-12-01", "conviction": 0.7},
            {"symbol": "G", "dive_date": "2026-12-01", "conviction": 0.7},
            {"symbol": "G", "dive_date": "2026-11-25", "conviction": 0.4}]
    got = S.latest_dives(rows, date(2026, 12, 5), 30)
    assert {s: r["dive_date"] for s, r in got.items()} == {
        "A": "2026-11-10", "B": "2026-11-05", "D": "2026-12-05", "F": "2026-12-01",
        "G": "2026-12-01"}
    assert set(S.latest_dives(rows, date(2026, 12, 5), 0)) == {"D"}


def _oracle(cut, n, vetoed, micro, companies):
    """Brute force, written from the rule's words: of the eligible stocks
    (companies not vetoed), the veto shelf is the min(N, eligible) best
    ranked; the size-balanced shelf is, among the subsets of that size with at
    most N // 3 micro companies, the largest possible, and of those the one
    whose ranks, sorted, come first."""
    eligible = [s for s in cut if s in companies and s not in vetoed]
    veto = eligible[:n]
    cap = n // 3
    best = None
    for k in range(min(n, len(eligible)), -1, -1):
        for combo in itertools.combinations(eligible, k):
            if sum(s in micro for s in combo) <= cap:
                ranks = sorted(cut.index(s) for s in combo)
                if best is None or ranks < best:
                    best = ranks
        if best is not None:
            break
    return veto, [cut[i] for i in best]


def test_property_both_shelves_match_a_brute_force_oracle():
    """400 random cuts of up to 9 stocks, random N, answers and sizes."""
    rng = random.Random(1201)
    for _ in range(400):
        cut = [f"S{i}" for i in range(rng.randint(0, 9))]
        n = rng.randint(0, 7)
        companies = {s for s in cut if rng.random() < 0.85}
        answers = {}
        for s in cut:
            roll = rng.random()
            if roll < 0.25:
                answers[s] = _dive("2026-12-05", rng.choice([0.3, 0.5, 0.5499]))
            elif roll < 0.35:
                answers[s] = _dive("2026-12-05", 0.9, gate="abstain")
            elif roll < 0.7:
                answers[s] = _dive("2026-12-05", rng.choice([0.55, 0.6, 0.9]))
        vetoed = {s for s, a in answers.items()
                  if a["data_gate"] == "abstain" or a["conviction"] < FLOOR}
        micro = {s for s in cut if rng.random() < 0.6}
        buckets = {s: ("micro" if s in micro else rng.choice(["large", "mid", "small"]))
                   for s in cut}
        out = _form(cut, n, answers, buckets=buckets, companies=companies)
        assert (out["veto"], out["size"]) == _oracle(cut, n, vetoed, micro, companies)


# ---------------------------------------------------------------------------
# The weekly row: written by the discovery run, once a day
# ---------------------------------------------------------------------------

def _screen(symbols, day="2026-12-04"):
    return ScreenResult(screen_date=day, universe_size=1000, shortlist_size=120,
                        candidates=[DiscoveryCandidate(symbol=s, close=100.0, composite=0.5)
                                    for s in symbols])


def _deep(symbol, conviction, day="2026-12-05", gate="actionable", verdict="BUY"):
    return SimpleNamespace(symbol=symbol, conviction=conviction, dive_date=day,
                           data_gate=gate, verdict=verdict)


LISTS = {"fetched_on": "2026-12-01",
         "lists": {"NIFTY 100": ["L1"], "NIFTY MIDCAP 150": [], "NIFTY SMALLCAP 250": ["S1"]}}


def test_record_run_writes_one_row_a_day(tmp_path):
    """Sat 5 Dec: cut M1, M2, S1, L1; the live shelf added NEWCO and M2 (N = 2).
    The run dived M1 at 0.50 (vetoed) and M2 at 0.60; the record holds an
    earlier dive of S1 at 0.58 (12 Nov). Veto shelf: M2, S1. Size-balanced
    (no micro at N = 2): S1, L1. A second run that day writes nothing."""
    folder = str(tmp_path)
    record = [{"symbol": "S1", "dive_date": "2026-11-12", "conviction": 0.58,
               "verdict": "BUY", "data_gate": "actionable"}]
    listing = _companies("M1", "M2", "S1", "L1", "NEWCO")
    kw = dict(on=date(2026, 12, 5), screen=_screen(["M1", "M2", "S1", "L1"]),
              dives=[_deep("M1", 0.50), _deep("M2", 0.60), _deep("NEWCO", 0.80)],
              added=["NEWCO", "M2"], listing=listing, base_dir=folder,
              dive_rows=lambda: record, size_lists=lambda on: LISTS)
    summary = S.record_run(**kw)
    assert summary == {"n": 2, "live": ["NEWCO", "M2"], "veto": ["M2", "S1"], "size": ["S1", "L1"]}
    rows = S.load(folder)
    assert len(rows) == 1
    row = rows[0]
    assert (row["run_date"], row["screen_date"], row["floor"], row["redive_after_days"],
            row["cut"], row["n"], row["micro_cap"], row["members_as_of"]) == (
        "2026-12-05", "2026-12-04", 0.55, 30, 4, 2, 0, "2026-12-01")
    assert [(c["symbol"], c["answer"], c.get("bucket"), c["taken"]) for c in row["considered"]] == [
        ("M1", "below_floor", "micro", []), ("M2", "passes", "micro", ["veto"]),
        ("S1", "passes", "small", ["veto", "size"]), ("L1", "not_dived", "large", ["size"])]
    assert row["considered"][2]["dive_date"] == "2026-11-12"
    assert S.record_run(**kw) == {"skipped": "already recorded today"}
    assert len(S.load(folder)) == 1


def test_record_run_without_additions_a_listing_or_the_size_lists(tmp_path, monkeypatch):
    """No additions: a row with N = 0 and no picks. No listing: no picks, and
    why. Size lists unreadable: the veto shelf alone. Switched off: no row."""
    base = dict(screen=_screen(["A", "B"]), dives=[], listing=_companies("A", "B"),
                dive_rows=lambda: [], size_lists=lambda on: LISTS)
    S.record_run(on=date(2026, 12, 5), added=[], base_dir=str(tmp_path / "a"), **base)
    row = S.load(str(tmp_path / "a"))[0]
    assert (row["n"], row["veto"], row["size"], row["why"]["veto"]) == (
        0, None, None, "the live shelf added nothing")
    S.record_run(on=date(2026, 12, 5), added=["A"], base_dir=str(tmp_path / "b"),
                 **{**base, "listing": None})
    row = S.load(str(tmp_path / "b"))[0]
    assert (row["n"], row["veto"], row["size"]) == (1, None, None)
    assert row["why"]["veto"] == "no NSE listing to tell companies from funds"

    def broken(on):
        raise OSError("NSE down")
    S.record_run(on=date(2026, 12, 5), added=["A"], base_dir=str(tmp_path / "c"),
                 **{**base, "size_lists": broken})
    row = S.load(str(tmp_path / "c"))[0]
    assert (row["veto"], row["size"], row["why"]) == (
        ["A"], None, {"size": "NSE's size lists could not be read"})
    monkeypatch.setattr(settings, "DISCOVERY_SHADOW_SHELVES", False)
    assert S.record_run(on=date(2026, 12, 5), added=["A"], base_dir=str(tmp_path / "d"),
                        **base) == {"skipped": "off"}
    assert not (tmp_path / "d" / S.FILE).exists()


def test_the_shipped_config_turns_it_on():
    assert yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["discovery"]["shadow_shelves"] is True


# -- two Saturdays through the real discovery run ---------------------------------

SCREEN = [f"R{k:02d}" for k in range(10)]
CONVICTION = {"R00": 0.50, "R01": 0.62, "R02": 0.40, "R03": 0.80, "R04": 0.70, "R05": 0.58,
              "R06": 0.52, "R07": 0.90, "R08": 0.66, "R09": 0.75}
SIZES = {"fetched_on": "2026-07-01",
         "lists": {"NIFTY 100": ["R05"], "NIFTY MIDCAP 150": [], "NIFTY SMALLCAP 250": ["R04"]}}
SAT1, SAT2 = date(2026, 7, 4), date(2026, 7, 11)


def _two_saturdays(tmp_path, monkeypatch, *, shadow: bool):
    monkeypatch.setattr(settings, "DISCOVERY_SHADOW_SHELVES", shadow)
    screen = [DiscoveryCandidate(symbol=s, close=100.0, composite=1 - k / 100)
              for k, s in enumerate(SCREEN)]
    env = pr004._cycle_env(tmp_path, monkeypatch, screen=screen, conviction=CONVICTION)
    monkeypatch.setattr(settings, "DISCOVERY_DEEP_DIVE_COUNT", 4)
    monkeypatch.setattr(settings, "DISCOVERY_SHELF_SIZE", 45)
    monkeypatch.setattr(settings, "DISCOVERY_MAX_IDEAS_PER_SECTOR", 0)
    monkeypatch.setattr(disc, "autopilot_sales", lambda: {})
    monkeypatch.setattr(disc, "no_longer_held", lambda s: set())
    monkeypatch.setattr(S, "_size_lists", lambda on: SIZES)
    first = disc.run_discovery_cycle(on=SAT1)
    second = disc.run_discovery_cycle(on=SAT2)
    folder = Path(settings.DISCOVERY_DATA_DIR)
    shelf = json.loads((folder / "shelf.json").read_text(encoding="utf-8"))
    events = [(e["event"], e["symbol"], e.get("detail", "")) for e in
              (json.loads(x) for x in (folder / "shelf_events.jsonl").read_text(
                  encoding="utf-8").splitlines())]
    live = {"calls": list(env["analyst"].calls), "events": events,
            "ideas": [(i["symbol"], i["status"], i["conviction"], i["added"])
                      for i in shelf["ideas"]],
            "added": [first["shelf"]["added"], second["shelf"]["added"]]}
    return first, second, live, S.load(str(folder))


def test_two_saturdays_through_the_discovery_run(tmp_path, monkeypatch):
    """Budget 4 calls a run, re-dive age 30 days, floor 0.55; R04 small,
    R05 large, every other stock micro.

    Sat 4 Jul: the run dives R00-R03 (0.50, 0.62, 0.40, 0.80); the shelf adds
    R03 and R01 (N = 2). Veto: R00 vetoed (0.50), R01, R02 vetoed (0.40), R03:
    R01, R03. Size-balanced, no micro at N = 2: R00 vetoed, R01 and R03 micro,
    R02 vetoed, R04 (not dived; small), R05 (not dived; large): R04, R05.

    Sat 11 Jul: R00-R03 were dived within the month, so the run dives R04-R07
    (0.70, 0.58, 0.52, 0.90); the shelf adds R07, R04, R05 (N = 3). Veto: R00
    vetoed by its 4 Jul dive, R01 (4 Jul, 0.62), R02 vetoed, R03, R04: R01,
    R03, R04. Size-balanced, one micro at N = 3: R01 (the micro), R03 skipped,
    R04, R05: R01, R04, R05."""
    first, second, _live, rows = _two_saturdays(tmp_path, monkeypatch, shadow=True)
    assert first["shelf"]["added"] == ["R03", "R01"]
    assert second["shelf"]["added"] == ["R07", "R04", "R05"]
    assert [(r["run_date"], r["n"], r["live"], r["veto"], r["size"]) for r in rows] == [
        ("2026-07-04", 2, ["R03", "R01"], ["R01", "R03"], ["R04", "R05"]),
        ("2026-07-11", 3, ["R07", "R04", "R05"], ["R01", "R03", "R04"], ["R01", "R04", "R05"])]
    assert first["shadow_shelves"] == {"n": 2, "live": ["R03", "R01"], "veto": ["R01", "R03"],
                                       "size": ["R04", "R05"]}
    r00 = rows[1]["considered"][0]
    assert (r00["symbol"], r00["answer"], r00["dive_date"]) == ("R00", "below_floor", "2026-07-04")


def test_the_live_run_is_the_same_with_the_shadow_on_or_off(tmp_path, monkeypatch):
    """Nothing is bought from the shadow shelves and nothing live reads them:
    the analyst's calls, the shelf, its events and the additions are the same
    with the shadow on and off; off writes no row."""
    *_, on_live, on_rows = _two_saturdays(tmp_path / "on", monkeypatch, shadow=True)
    *_, off_live, off_rows = _two_saturdays(tmp_path / "off", monkeypatch, shadow=False)
    assert on_live == off_live
    assert (len(on_rows), off_rows) == (2, [])


def test_a_failed_shadow_never_stops_the_run(tmp_path, monkeypatch):
    def broken(**kw):
        raise RuntimeError("disk full")
    monkeypatch.setattr(disc, "record_shadow_shelves", broken)
    screen = [DiscoveryCandidate(symbol=s, close=100.0, composite=0.5) for s in SCREEN[:3]]
    pr004._cycle_env(tmp_path, monkeypatch, screen=screen, conviction=CONVICTION)
    result = disc.run_discovery_cycle(on=SAT1)
    assert result["shadow_shelves"] == {"error": "disk full"}
    assert result["shelf"]["added"] == ["R01"]


def test_no_row_when_the_shelf_update_failed(tmp_path, monkeypatch):
    """The live additions are unknown when the shelf failed: no row, so a
    later run that day can still record the week's."""
    screen = [DiscoveryCandidate(symbol=s, close=100.0, composite=0.5) for s in SCREEN[:3]]
    pr004._cycle_env(tmp_path, monkeypatch, screen=screen, conviction=CONVICTION)

    def broken(self, dives, on):
        raise OSError("shelf unwritable")
    monkeypatch.setattr(disc.ShelfStore, "apply_deep_dives", broken)
    result = disc.run_discovery_cycle(on=SAT1)
    assert result["shadow_shelves"] == {"skipped": "the shelf update failed"}
    assert S.load() == []


# ---------------------------------------------------------------------------
# The monthly read
# ---------------------------------------------------------------------------

SATURDAYS = [date(2027, 1, 2) + timedelta(days=7 * k) for k in range(12)]
LATE = date(2028, 6, 30)                      # every screen above matured long before


def _grade(symbol, run_day, excess, *, lane="screen", size=None, entry=None, screen_day=None,
           horizon=30):
    """A 30-session idea grade as the auditor writes it."""
    screen_day = screen_day or (run_day - timedelta(days=1))
    ref = (f"screen:{run_day.isoformat()}|{symbol}" if lane == "screen"
           else f"dive:{run_day.isoformat()}|{symbol}")
    row = AuditOutcome(
        ref=ref, lane=lane, user_id="default", symbol=symbol, verdict="",
        triggers=["dived", f"screen:{screen_day.isoformat()}"] if lane == "screen" else [],
        issued_on=run_day.isoformat(), horizon_td=horizon,
        graded_on=trading_days_after(run_day, horizon).isoformat(), entry_close=100.0,
        exit_close=100.0 + excess, return_pct=excess, bench_entry=100.0, bench_exit=100.0,
        bench_pct=0.0, excess_pct=excess, correct=None, graded_at="2028-01-01T00:00:00+00:00",
        entry_on=(entry or next_trading_day(run_day)).isoformat())
    row.size_excess_pct = size
    return row


def _market(leads_live, leads_nifty=None, days=SATURDAYS):
    """One screen a Saturday, one pick a group: the live pick at
    `shadow - lead`, each shadow pick at its excess over the NIFTY 50
    (`leads_nifty`, by default the same as the lead over the live shelf, the
    live pick then at 0)."""
    leads_nifty = leads_nifty if leads_nifty is not None else leads_live
    rows, grades = [], []
    for k, (lead, own) in enumerate(zip(leads_live, leads_nifty)):
        day = days[k]
        rows.append({"run_date": day.isoformat(), "screen_date": (day - timedelta(days=1)).isoformat(),
                     "n": 1, "live": [f"L{k}"], "veto": [f"V{k}"], "size": [f"Z{k}"]})
        grades += [_grade(f"L{k}", day, round(own - lead, 4)), _grade(f"V{k}", day, own),
                   _grade(f"Z{k}", day, own)]
    return rows, grades


def _veto(leads_live, leads_nifty=None):
    rows, grades = _market(leads_live, leads_nifty)
    return S.read(rows, grades, as_of=LATE)["veto"]


def test_eight_screens_ahead_of_both_meet_the_rule_seven_do_not():
    """Each screen: the shadow pick +3.00 over the NIFTY 50, the live pick at
    0: leads +3.00 over both, 8 of 8 ahead: met. With seven screens: not."""
    met = _veto([3.0] * 8)
    assert (met["screens"], met["vs_live"], met["vs_nifty"], met["met"]) == (
        8, {"n": 8, "mean": 3.0, "median": 3.0, "ahead": 8},
        {"n": 8, "mean": 3.0, "median": 3.0, "ahead": 8}, True)
    seven = _veto([3.0] * 7)
    assert (seven["met"], seven["why"]) == (False, "7 screens read, fewer than 8")


def test_against_both_the_live_shelf_and_the_nifty_50():
    """The shadow at -1.00 over the NIFTY 50 and the live shelf at -5.00:
    +4.00 over the live shelf, but behind the NIFTY 50: not met. The shadow at
    +4.00 with the live shelf at +5.00: ahead of the NIFTY 50, behind the live
    shelf: not met."""
    behind_nifty = _veto([4.0] * 8, [-1.0] * 8)
    assert behind_nifty["vs_live"]["mean"] == 4.0 and behind_nifty["vs_nifty"]["mean"] == -1.0
    assert (behind_nifty["met"], behind_nifty["why"]) == (
        False, "not ahead of the NIFTY 50 by the rule")
    behind_live = _veto([-1.0] * 8, [4.0] * 8)
    assert (behind_live["met"], behind_live["why"]) == (
        False, "not ahead of the live shelf by the rule")


@pytest.mark.parametrize("leads, met", [
    ([1.0] * 8, False),                      # mean and median +1.00: not above +1.00
    ([1.004] * 8, False),                    # shown +1.00: judged as shown
    ([1.006] * 8, True),                     # shown +1.01
    ([10, 10, 10, .5, .5, .5, .5, .5], False),   # mean +4.06, median +0.50
    ([5, 5, 5, 5, 5, -.5, -.5, -.5], True),     # 5 of 8 ahead (62.5%), median +5.00
    ([5, 5, 5, 5, -.5, -.5, -.5, -.5], False),  # 4 of 8 (50%), mean and median +2.25
    ([5] * 6 + [-.5] * 4, True),                 # 6 of 10: 60% exactly
    ([5] * 5 + [-.5] * 5, False),                # 5 of 10: 50%
    ([5] * 5 + [.004] * 3, True),                # +0.004 is shown +0.00: 5 of 8 ahead
    ([5] * 4 + [.004] * 4, False),               # 4 of 8 ahead
])
def test_the_mean_the_median_and_sixty_percent(leads, met):
    assert _veto(leads)["met"] is met


def test_each_screen_weighs_the_same_and_the_size_matched_figure_is_shown():
    """Two screens. Screen 1: live picks at 0, 0 and +6 (mean +2.00), the veto
    pick at +5 (lead +3.00); its size-matched figures -1 (veto) and +1, +1,
    +1 (live). Screen 2: one live pick at +1, the veto pick at 0 (lead -1.00);
    no size figures. Per screen, not per pick: the lead's mean +1.00, median
    +1.00, 1 of 2 ahead; over the NIFTY 50 the veto shelf's mean +2.50 (+5.00
    and 0.00: 1 of 2 ahead, 0.00 is not ahead);
    against its size -1.00 over the one screen that has it; the live shelf's
    mean +1.50 (screens +2.00, +1.00)."""
    d1, d2 = SATURDAYS[0], SATURDAYS[1]
    rows = [{"run_date": d1.isoformat(), "screen_date": (d1 - timedelta(days=1)).isoformat(),
             "n": 3, "live": ["A", "B", "C"], "veto": ["V"], "size": None},
            {"run_date": d2.isoformat(), "screen_date": (d2 - timedelta(days=1)).isoformat(),
             "n": 1, "live": ["D"], "veto": ["W"], "size": None}]
    grades = [_grade("A", d1, 0.0, size=1.0), _grade("B", d1, 0.0, size=1.0),
              _grade("C", d1, 6.0, size=1.0), _grade("V", d1, 5.0, size=-1.0),
              _grade("D", d2, 1.0), _grade("W", d2, 0.0)]
    block = S.read(rows, grades, as_of=LATE)
    assert block["veto"]["vs_live"] == {"n": 2, "mean": 1.0, "median": 1.0, "ahead": 1}
    assert block["veto"]["vs_nifty"] == {"n": 2, "mean": 2.5, "median": 2.5, "ahead": 1}
    assert block["veto"]["vs_size"] == {"n": 1, "mean": -1.0, "median": -1.0, "ahead": 0}
    assert block["live"]["vs_nifty"]["mean"] == 1.5 and block["live"]["vs_size"]["mean"] == 1.0
    assert block["size"]["screens"] == 0              # no size-balanced shelf those weeks


def test_which_grade_a_pick_reads():
    """Screen of Sat 2 Jan 2027 (screen date Fri 1 Jan). Live: IPO (outside
    the cut: its dive-lane row of the run day, +2), A (screen-lane row of that
    screen, +4; a screen-lane row of another screen date, +50, is not read).
    Veto: A, B (B's row entered on another session: not used), C (no grade).
    A's 10-session grade (+70, listed first) is not its 30-session one.
    Live mean +3.00; veto mean +4.00 over A alone; 2 picks ungraded."""
    d = SATURDAYS[0]
    rows = [{"run_date": d.isoformat(), "screen_date": "2027-01-01", "n": 2,
             "live": ["IPO", "A"], "veto": ["A", "B", "C"], "size": None}]
    grades = [_grade("A", d, 70.0, horizon=10),            # A's 10-session grade, first
              _grade("IPO", d, 2.0, lane="dive"),
              _grade("A", d, 50.0, screen_day=date(2026, 12, 25)),
              _grade("A", d, 4.0),
              _grade("B", d, 9.0, entry=date(2027, 1, 5))]
    block = S.read(rows, grades, as_of=LATE)
    assert block["live"]["vs_nifty"]["mean"] == 3.0
    assert block["veto"]["vs_nifty"]["mean"] == 4.0
    assert block["veto"]["vs_live"]["mean"] == 1.0
    assert block["ungraded"] == 2


def test_a_screen_is_read_ten_sessions_after_its_thirtieth():
    """A screen is read once its 30th session after the run is 10 sessions
    behind the read day; before that it is waiting. Rows after the read day,
    and a second row of a run day, are not read."""
    d = SATURDAYS[0]
    rows, grades = _market([3.0])
    ready_on = trading_days_after(d, 40)
    rows.append({**rows[0], "veto": ["NOPE"]})                       # the same run day again
    rows.append({"run_date": "2029-01-06", "screen_date": "2029-01-05", "n": 1, "live": ["X"],
                 "veto": ["Y"], "size": ["Y"]})
    before = S.read(rows, grades, as_of=ready_on - timedelta(days=1))
    assert (before["recorded"], before["ready"], before["waiting"]) == (1, 0, 1)
    on = S.read(rows, grades, as_of=ready_on)
    assert (on["ready"], on["veto"]["vs_live"]["mean"]) == (1, 3.0)


def test_screens_without_additions_are_recorded_not_read():
    rows, grades = _market([3.0] * 8)
    rows.append({"run_date": SATURDAYS[9].isoformat(), "screen_date": "2027-03-05", "n": 0,
                 "live": [], "veto": None, "size": None})
    block = S.read(rows, grades, as_of=LATE)
    assert (block["recorded"], block["with_picks"], block["ready"]) == (9, 8, 8)


def test_the_monthly_sentence():
    """The line, word for word, for a block the rule does not yet meet."""
    rows, grades = _market([2.0, -1.0, 3.0])
    rows[2]["size"] = None
    rows.append({"run_date": SATURDAYS[3].isoformat(), "screen_date": "2027-01-22", "n": 1,
                 "live": ["Q"], "veto": ["Q"], "size": ["Q"]})
    grades[1].size_excess_pct = -0.5                                # the veto pick of screen 1
    block = S.read(rows, grades, as_of=trading_days_after(SATURDAYS[2], 40))
    assert S.line_text(block) == (
        "In shadow, nothing bought: 4 screens recorded, 3 read at 30 sessions, 1 still "
        "maturing. Either shelf may replace the live choice, at your word, only after 8 screens "
        "ahead of both the live shelf and the NIFTY 50 by more than 1 point on the mean and the "
        "median, in 60% of them. The dive as a veto, 3 screens: +1.33 points a screen against "
        "the live shelf (median +2.00; ahead in 2 of 3), +1.33 points a screen against the NIFTY "
        "50 (median +2.00; ahead in 2 of 3), -0.50 against companies its size; not met (3 "
        "screens read, fewer than 8). "
        "Size-balanced, 2 screens: +0.50 points a screen against the live shelf (median +0.50; "
        "ahead in 1 of 2), +0.50 points a screen against the NIFTY 50 (median +0.50; ahead in 1 "
        "of 2); not met (2 screens read, fewer than 8).")
    empty = S.read([rows[3]], [], as_of=trading_days_after(SATURDAYS[3], 5))
    assert S.line_text(empty) == (
        "In shadow, nothing bought: 1 screen recorded, 0 read at 30 sessions, 1 still maturing. "
        "Either shelf may replace the live choice, at your word, only after 8 screens ahead of "
        "both the live shelf and the NIFTY 50 by more than 1 point on the mean and the median, "
        "in 60% of them. The dive as a veto: no screen read yet. Size-balanced: no screen read "
        "yet.")


# ---------------------------------------------------------------------------
# The scorecard: monthly, the default user's
# ---------------------------------------------------------------------------

def test_the_scorecard_reads_it_on_the_months_first_sunday():
    """The week ending Sun 3 Jan 2027 (the month's first Sunday) carries the
    read and the line "Shadow shelves"; the week ending Sun 10 Jan does not;
    nor does a first Sunday with no row recorded by then."""
    rows, grades = _market([3.0])
    rows[0]["run_date"] = "2027-01-02"
    first = R.build_row(week=R.week_of(date(2027, 1, 3)), txns=[], points=[], audit_rows=grades,
                        close_on=lambda d: 100.0, holdings=None, shadow_shelf_rows=rows)
    block = first["shadow_shelves"]
    assert (block["as_of"], block["recorded"], block["ready"], block["waiting"]) == (
        "2027-01-03", 1, 0, 1)
    line = next(x["text"] for x in first["lines"] if x.get("label") == "Shadow shelves")
    assert line.startswith("In shadow, nothing bought: 1 screen recorded, 0 read at 30 sessions")
    later = R.build_row(week=R.week_of(date(2027, 1, 10)), txns=[], points=[], audit_rows=grades,
                        close_on=lambda d: 100.0, holdings=None, shadow_shelf_rows=rows)
    assert "shadow_shelves" not in later
    assert not any(x.get("label") == "Shadow shelves" for x in later["lines"])
    none_yet = R.build_row(week=R.week_of(date(2026, 12, 6)), txns=[], points=[],
                           audit_rows=grades, close_on=lambda d: 100.0, holdings=None,
                           shadow_shelf_rows=rows)
    assert "shadow_shelves" not in none_yet


def test_only_the_default_users_scorecard_reads_the_rows(tmp_path, monkeypatch):
    from core.portfolio.store import PortfolioStore
    seen = {}

    def fake_build_row(**kw):
        seen[kw["week"].key] = kw.get("shadow_shelf_rows")
        return {"week": kw["week"].key, "lines": []}
    monkeypatch.setattr(R, "build_row", fake_build_row)
    monkeypatch.setattr("core.portfolio.executable.refresh", lambda *a, **k: [])
    monkeypatch.setattr(R, "_shadow_shelf_rows", lambda: [{"run_date": "2027-01-02"}])
    for user, day in ((settings.PORTFOLIO_DEFAULT_USER_ID, date(2027, 1, 3)),
                      ("someone", date(2027, 1, 10))):
        store = PortfolioStore(user_id=user, base_dir=str(tmp_path / user))
        R.weekly_scorecard(user, day, store=store, close_on=lambda d: 100.0, today=day,
                           stock_close_on=lambda *a: 100.0, stock_quote_on=lambda *a: None,
                           corp_actions=lambda s: None, stock_series_on=lambda *a: None,
                           panel_on=lambda *a: None)
    assert list(seen.values()) == [[{"run_date": "2027-01-02"}], None]
