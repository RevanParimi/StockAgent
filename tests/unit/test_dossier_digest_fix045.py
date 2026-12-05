"""FIX-045: the analyst gets the dossier's open guidance and newest observations.

Before FIX-045 the digest added whole sections in a fixed order and stopped at
the first one that did not fit: the top-8 signature section (median 1,749
characters in production on 5 Dec) ended most 1,500-character digests after
the business summary and the thesis. And the bundle cut all ten sections at
18,000 characters with the dossier last, so full earlier sections could cut it.

These tests read the final text: the digest as `to_digest` returns it, and the
prompt text the analyst is given (`build_sector_bundle(...).to_prompt_text()`,
through the real `_fetch_dossier` and a dossier saved by the real store). The
dossiers are shaped like production's (5 Dec): business about 450 characters,
thesis 350, eight signature lines of about 240, five guidance items, six
catalysts, four questions, five observations.
"""
from __future__ import annotations

import random
from unittest.mock import patch

import pytest

from backend.shared.schemas.dossier import (
    DossierObservation, GuidanceItem, OpenQuestion, RecurringCatalyst,
    ResponseSignature, TickerDossier,
)
from core.config import settings
from core.schemas.pipeline import StockQuery
from services.data.context import bundle_builder as bb

AS_OF = "2026-12-01"
NEWEST_GUIDANCE = "NEWEST-GUIDANCE FY27 EBITDA margin 18-20% held"
NEWEST_OBSERVATION = "NEWEST-OBSERVATION block deal of 1.2% equity at a 3% discount"
PRINT_ORDER = ["## Business", "## Thesis", "## Response signatures", "## Open guidance",
               "## Recurring catalysts", "## Institutional flows", "## Open questions",
               "## Recent observations"]


def _text(stem: str, n: int) -> str:
    """`stem` padded with words to exactly n characters."""
    out = stem
    while len(out) < n:
        out += " word"
    return out[:n]


def _long_dossier(*, guidance: int = 5, observations: int = 5) -> TickerDossier:
    sigs = [ResponseSignature(
        signature_id=f"RS{i:03d}", trigger_tags=["earnings_beat", "volume_spike"],
        response=_text(f"SIG{i} closes +2% to +4% within 3 sessions of a results beat", 190),
        occurrences=4, confidence=0.9 - i * 0.05) for i in range(1, 9)]
    # Stored order is the order learned, the latest last; the newest is last.
    g_rows = [GuidanceItem(date=f"2026-11-{10 + i:02d}", source="Q2 FY27 results call",
                           guidance=_text(f"GUIDANCE{i} capacity utilisation above 80%", 90))
              for i in range(1, guidance)]
    if guidance:
        g_rows.append(GuidanceItem(date="2026-11-28", source="Q2 FY27 results filing",
                                   guidance=NEWEST_GUIDANCE))
    # Observations are stored out of date order on purpose: the newest is by date.
    o_rows = [DossierObservation(date=f"2026-11-{10 + i:02d}",
                                 observation=_text(f"OBS{i} dealer inventory down 3 days", 140))
              for i in range(1, observations)]
    if observations:
        o_rows.insert(0, DossierObservation(date="2026-11-30", observation=NEWEST_OBSERVATION))
    return TickerDossier(
        ticker="ACME", sector="automobile", created_at="2026-06-01", last_updated="2026-11-30",
        business_summary=_text("BUSINESS India's second-largest maker of two-wheelers", 450),
        current_thesis=_text("THESIS rural recovery and stable input costs", 350),
        thesis_since="2026-10-01",
        response_signatures=sigs,
        guidance=g_rows,
        recurring_catalysts=[RecurringCatalyst(
            name=f"CAT{i} monthly dispatch data", typical_timing="~1st monthly",
            expected_effect=_text("1% same-day move on a beat", 90)) for i in range(1, 7)],
        flow_notes=_text("FLOWS FII net buyers three weeks running", 150),
        open_questions=[OpenQuestion(question=_text(f"Q{i} will EV capex dent margins?", 110),
                                     raised_on="2026-11-01") for i in range(1, 5)],
        observations=o_rows,
    )


def _short_dossier() -> TickerDossier:
    return TickerDossier(
        ticker="MARUTI", sector="automobile", created_at="2026-06-01",
        last_updated="2026-06-11",
        business_summary="India's largest passenger-car maker.",
        current_thesis="BUY - rural recovery + stable crude.", thesis_since="2026-06-01",
        response_signatures=[ResponseSignature(
            signature_id="RS001", trigger_tags=["crude_price"],
            response="closes -1.5% to -2.5% within 2 sessions of crude > $90",
            occurrences=4, confidence=0.7)],
        guidance=[GuidanceItem(date="2026-05-21", source="Q4 earnings call",
                               guidance="FY27 dispatch growth 8-10%")],
        recurring_catalysts=[RecurringCatalyst(
            name="FADA dispatch data", typical_timing="~10th monthly",
            expected_effect="1% same-day move", hit_rate="3/4")],
        flow_notes="FII net buyers 3 weeks running.",
        open_questions=[OpenQuestion(question="Will EV capex dent margins?",
                                     raised_on="2026-06-02")],
        observations=[DossierObservation(date="2026-06-10", source="2026-06-10 - FADA data",
                                         observation="Dealer inventory down 3 days MoM.")],
    )


# The whole digest of `_short_dossier()`, written out by hand: the format
# every caller has read since FIX-004, unchanged by FIX-045.
SHORT_WHOLE = (
    "# MARUTI dossier (updated 2026-06-11, v1)\n\n"
    "## Business\nIndia's largest passenger-car maker.\n\n"
    "## Thesis (since 2026-06-01)\nBUY - rural recovery + stable crude.\n\n"
    "## Response signatures\n"
    "- [crude_price] closes -1.5% to -2.5% within 2 sessions of crude > $90 (seen 4x, conf 0.70)\n\n"
    "## Open guidance\n- 2026-05-21 (Q4 earnings call): FY27 dispatch growth 8-10%\n\n"
    "## Recurring catalysts\n- FADA dispatch data (~10th monthly): 1% same-day move [hit rate 3/4]\n\n"
    "## Institutional flows\nFII net buyers 3 weeks running.\n\n"
    "## Open questions\n- Will EV capex dent margins? (since 2026-06-02)\n\n"
    "## Recent observations\n"
    "- 2026-06-10 (2026-06-10 - FADA data): Dealer inventory down 3 days MoM."
)


def _titles(digest: str) -> list[str]:
    return [line.split(" (since")[0] for line in digest.split("\n") if line.startswith("## ")]


def _section(digest: str, title: str) -> list[str]:
    """The lines under one `## title`, without the title."""
    out, inside = [], False
    for line in digest.split("\n"):
        if line.startswith("## "):
            inside = line.startswith(title)
        elif inside and line:
            out.append(line)
    return out


# ---------------------------------------------------------------------------
# The digest
# ---------------------------------------------------------------------------

class TestTheDigest:
    def test_long_signatures_no_longer_remove_guidance_and_observations(self):
        digest = _long_dossier().to_digest(1500, as_of=AS_OF)
        assert len(digest) <= 1500
        assert NEWEST_GUIDANCE in digest
        assert NEWEST_OBSERVATION in digest

    def test_business_and_thesis_still_reach_the_analyst(self):
        digest = _long_dossier().to_digest(1500, as_of=AS_OF)
        assert "BUSINESS India's second-largest" in digest
        assert "THESIS rural recovery" in digest

    def test_more_than_one_guidance_item_and_observation_at_the_analysts_budget(self):
        digest = _long_dossier().to_digest(1500, as_of=AS_OF)
        assert len(_section(digest, "## Open guidance")) >= 2
        assert len(_section(digest, "## Recent observations")) >= 2

    def test_the_newest_observation_is_newest_by_date_not_stored_last(self):
        d = _long_dossier()
        assert d.observations[0].observation == NEWEST_OBSERVATION   # stored first
        assert NEWEST_OBSERVATION in d.to_digest(1500, as_of=AS_OF)

    def test_newest_guidance_and_observation_fit_even_at_their_longest(self):
        # Writers cap an observation at 300 characters and its source at 120,
        # guidance at 200 (dossier_curator.py); a source of 120 is assumed.
        d = _long_dossier()
        d.guidance[-1].guidance = "NEWEST-G " + "g" * 191
        d.guidance[-1].source = "s" * 120
        d.observations[0].observation = "NEWEST-O " + "o" * 291
        d.observations[0].source = "s" * 120
        digest = d.to_digest(1500, as_of=AS_OF)
        assert len(digest) <= 1500
        assert d.guidance[-1].guidance in digest
        assert d.observations[0].observation in digest

    def test_one_long_section_does_not_remove_the_ones_after_it(self):
        # At the curator's 2,500 every section that printed after the
        # signatures before FIX-045 is reached by something.
        digest = _long_dossier().to_digest(2500, as_of=AS_OF)
        assert len(digest) <= 2500
        for title in ("## Response signatures", "## Open guidance", "## Recent observations"):
            assert _section(digest, title), title

    def test_a_line_too_long_to_fit_is_passed_over_and_shorter_ones_still_go_in(self):
        d = _long_dossier()
        d.guidance[-1].guidance = "NEWEST-G " + "g" * 1600       # alone over the budget
        digest = d.to_digest(1500, as_of=AS_OF)
        assert "NEWEST-G" not in digest
        assert "GUIDANCE4" in digest                              # the next newest
        assert NEWEST_OBSERVATION in digest

    def test_sections_and_lines_print_in_the_usual_order(self):
        digest = _long_dossier().to_digest(1500, as_of=AS_OF)
        titles = _titles(digest)
        assert titles == [t for t in PRINT_ORDER if t in titles]
        guidance = _section(digest, "## Open guidance")
        assert guidance[-1].endswith(NEWEST_GUIDANCE)             # latest learned, last
        obs_dates = [line[2:12] for line in _section(digest, "## Recent observations")]
        assert obs_dates == sorted(obs_dates) and obs_dates[-1] == "2026-11-30"

    def test_every_line_is_whole(self):
        d = _long_dossier()
        whole_lines = set(d.to_digest(100_000, as_of=AS_OF).split("\n"))
        for budget in (300, 700, 1500, 2500):
            for line in d.to_digest(budget, as_of=AS_OF).split("\n"):
                assert line in whole_lines, (budget, line)

    def test_a_short_dossier_is_unchanged(self):
        d = _short_dossier()
        assert d.to_digest(1500, as_of="2026-06-11") == SHORT_WHOLE
        assert d.to_digest(2500, as_of="2026-06-11") == SHORT_WHOLE
        assert d.to_digest(len(SHORT_WHOLE), as_of="2026-06-11") == SHORT_WHOLE

    def test_a_dossier_that_fits_prints_every_section_whole(self):
        digest = _long_dossier().to_digest(100_000, as_of=AS_OF)
        assert len(_section(digest, "## Response signatures")) == 8
        assert len(_section(digest, "## Open guidance")) == 5
        assert len(_section(digest, "## Recurring catalysts")) == 6
        assert len(_section(digest, "## Open questions")) == 4
        assert len(_section(digest, "## Recent observations")) == 5

    def test_future_dated_rows_stay_out_of_a_shared_digest(self):
        # FIX-004's rule holds when the budget is shared.
        d = _long_dossier()
        d.observations.append(DossierObservation(date="2026-12-20",
                                                 observation="FUTURE board meeting"))
        d.guidance.append(GuidanceItem(date="2026-12-20", source="board meeting",
                                       guidance="FUTURE results"))
        digest = d.to_digest(1500, as_of=AS_OF)
        assert "FUTURE" not in digest
        assert NEWEST_GUIDANCE in digest and NEWEST_OBSERVATION in digest

    def test_no_digest_is_over_its_budget(self):
        rng = random.Random(45)
        for _ in range(300):
            d = _long_dossier(guidance=rng.randint(0, 5), observations=rng.randint(0, 5))
            if rng.random() < 0.3:
                d.business_summary = ""
            if rng.random() < 0.3:
                d.current_thesis = ""
            d.response_signatures = d.response_signatures[: rng.randint(0, 8)]
            for s in d.response_signatures:
                s.response = s.response[: rng.randint(10, 200)]
            budget = rng.choice([1, 30, 120, 400, 900, 1500, 2000, 2500, 6000])
            assert len(d.to_digest(budget, as_of=AS_OF)) <= budget


# ---------------------------------------------------------------------------
# The final prompt text
# ---------------------------------------------------------------------------

FULL = "x" * (settings.UNIFIED_SECTION_MAX_CHARS * 5)       # each cut to 2,500
NINE = ["company_news", "sector_policy_news", "macro_context", "policy_deep_dive",
        "fundamentals", "technicals", "commodities", "flows_sentiment", "peers_valuation"]


@pytest.fixture
def stored(tmp_path, monkeypatch):
    """A dossier saved by the real store where `_fetch_dossier` reads it."""
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "RL_DOSSIER_ENABLED", True)

    def save(dossier: TickerDossier) -> None:
        PredictionStore(ticker=dossier.ticker, sector="automobile").save_dossier(dossier)
    return save


def _prompt_text(nine_text: str) -> tuple[str, bb.SectorDataBundle]:
    query = StockQuery(ticker="ACME", company_name="Acme Ltd", nse_data={})
    patches = [patch.object(bb, f"_fetch_{name}", return_value=nine_text) for name in NINE]
    for p in patches:
        p.start()
    try:
        bundle = bb.build_sector_bundle(query, "automobile")
    finally:
        for p in patches:
            p.stop()
    return bundle.to_prompt_text(), bundle


class TestTheFinalPromptText:
    def test_the_dossier_is_the_last_section(self):
        assert bb.SECTION_ORDER[-1] == "dossier"

    def test_long_signatures_and_nine_full_sections(self, stored):
        stored(_long_dossier())
        text, bundle = _prompt_text(FULL)
        assert bundle.section_status["dossier"] == bb.STATUS_OK
        assert NEWEST_GUIDANCE in text
        assert NEWEST_OBSERVATION in text

    def test_the_nine_full_sections_are_cut_as_before(self, stored):
        stored(_long_dossier())
        text, bundle = _prompt_text(FULL)
        head, sep, dossier = text.rpartition("\n\n## DOSSIER\n")
        assert sep and len(head) == settings.UNIFIED_BUNDLE_MAX_CHARS
        assert dossier == bundle.sections["dossier"]
        assert len(dossier) <= settings.DOSSIER_AGENT_DIGEST_CHARS

    def test_long_signatures_with_short_earlier_sections(self, stored):
        stored(_long_dossier())
        text, _ = _prompt_text("short section text")
        assert NEWEST_GUIDANCE in text and NEWEST_OBSERVATION in text

    def test_under_the_cap_the_prompt_text_is_as_before(self, stored):
        # Ten sections under 18,000 together: one join, nothing moved or cut.
        stored(_short_dossier())
        text, bundle = _prompt_text("short section text")
        assert text == "\n\n".join(
            f"## {name.upper()}\n{bundle.sections[name]}" for name in bb.SECTION_ORDER)
        assert text.endswith(bundle.sections["dossier"])


def test_the_shared_fill_can_give_every_line_a_whole_digest_prints():
    # Each section's last step in `_SHARED_FILL` must allow as many lines as
    # the digest can print for it, or a digest one character over its budget
    # would leave lines out that it has room for.
    from backend.shared.schemas import dossier as dossier_mod
    d = _long_dossier()
    d.response_signatures = d.response_signatures * 3
    d.guidance = d.guidance * 4
    d.recurring_catalysts = d.recurring_catalysts * 2
    d.open_questions = d.open_questions * 3
    d.observations = d.observations * 4
    allowed: dict[str, int] = {}
    for key, up_to in dossier_mod._SHARED_FILL:
        allowed[key] = max(allowed.get(key, 0), up_to)
    sections = d._digest_sections(AS_OF)
    assert {s.key for s in sections} == set(allowed)
    for sec in sections:
        assert allowed[sec.key] >= len(sec.lines), sec.key


def test_a_digest_just_over_its_budget_leaves_out_little():
    d = _long_dossier()
    whole = d.to_digest(100_000, as_of=AS_OF)
    digest = d.to_digest(len(whole) - 1, as_of=AS_OF)
    assert len(digest) <= len(whole) - 1
    # One line at most is left out, the rest print as in the whole digest.
    missing = [line for line in whole.split("\n") if line not in digest.split("\n")]
    assert len(missing) == 1, missing
