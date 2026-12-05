"""
TickerDossier — per-ticker living knowledge document (RL knowledge layer).

Persisted as data/predictions/{sector}/{TICKER}/{TICKER}_dossier.json (PERMANENT).
Updated daily by DossierCurator (Step 8.5 of daily review), consolidated weekly
by distill_dossier(). Consumed as a markdown digest by the forecast agents and
the chat `get_ticker_dossier` tool. See spec 2026-06-11.
"""
from __future__ import annotations

from datetime import date as _date
from typing import NamedTuple

from pydantic import BaseModel, Field


class DossierObservation(BaseModel):
    """One day's factual observation — the episodic buffer entry."""
    date: str
    observation: str
    tags: list[str] = Field(default_factory=list)
    materiality: float = Field(ge=0.0, le=1.0, default=0.5)
    outcome_link: str = ""            # "hit" | "miss" | ""
    # F3 provenance: the dated headline this observation came from, as
    # "YYYY-MM-DD — headline". Mirrors GuidanceItem's date+source pair. Empty on
    # pre-F3 observations and whenever the search returned nothing dated — an
    # unsourced observation is honest, an invented source is not.
    source: str = ""


class ResponseSignature(BaseModel):
    """Quantified behavioral pattern: trigger → typical price response."""
    signature_id: str
    trigger_tags: list[str] = Field(default_factory=list)
    response: str
    occurrences: int = 1
    contradictions: int = 0
    first_seen: str = ""
    last_seen: str = ""
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    evidence_dates: list[str] = Field(default_factory=list)   # cap 10 at merge time

    @property
    def is_alive(self) -> bool:
        return self.contradictions < self.occurrences


class GuidanceItem(BaseModel):
    date: str
    source: str
    guidance: str
    status: str = "open"              # open | met | missed | withdrawn


class RecurringCatalyst(BaseModel):
    name: str
    typical_timing: str
    expected_effect: str
    hit_rate: str = ""


class OpenQuestion(BaseModel):
    question: str
    raised_on: str
    resolved_on: str = ""
    answer: str = ""
    attempts: int = 0        # research attempts that found no/partial signal (RL Phase 4)
    last_attempt: str = ""   # ISO date of the most recent research attempt (RL Phase 4)


class TickerDossier(BaseModel):
    ticker: str
    sector: str
    created_at: str
    last_updated: str
    version: int = 1
    next_signature_id: int = 1
    business_summary: str = ""
    current_thesis: str = ""
    thesis_since: str = ""
    response_signatures: list[ResponseSignature] = Field(default_factory=list)
    guidance: list[GuidanceItem] = Field(default_factory=list)
    recurring_catalysts: list[RecurringCatalyst] = Field(default_factory=list)
    flow_notes: str = ""
    open_questions: list[OpenQuestion] = Field(default_factory=list)
    observations: list[DossierObservation] = Field(default_factory=list)
    # Event-ingestion watermark — keys of NSE announcements already digested (cap 40 at merge site).
    ingested_event_keys: list[str] = Field(default_factory=list)

    def open_guidance(self, as_of: str | None = None) -> list[GuidanceItem]:
        """Open guidance dated on or before `as_of` (ISO date; default: the
        current date), in stored order, the latest learned last. The digest and
        the morning brief's earnings watch both choose from this list (FIX-004),
        so neither shows a pre-FIX-004 row stamped with a future meeting date.
        """
        as_of = as_of or _date.today().isoformat()
        return [g for g in self.guidance if g.status == "open" and g.date[:10] <= as_of]

    def _digest_sections(self, as_of: str) -> list[_DigestSection]:
        """The digest's sections that have something, in the order they print.

        Each keeps its lines in print order and, in `offer`, the order a
        digest over its budget offers them (FIX-045): the newest guidance and
        observations first, the most confident signatures first, the rest as
        they print.
        """
        sections: list[_DigestSection] = []

        def add(key: str, title: str, lines: list[str], newest_first: bool = False) -> None:
            if lines:
                offer = list(range(len(lines)))
                sections.append(_DigestSection(
                    key, title, lines, offer[::-1] if newest_first else offer))

        if self.business_summary:
            add("business", "## Business", [self.business_summary])
        if self.current_thesis:
            since = self.thesis_since or self.created_at
            add("thesis", f"## Thesis (since {since})", [self.current_thesis])
        live = sorted((s for s in self.response_signatures if s.is_alive),
                      key=lambda s: s.confidence, reverse=True)[:8]
        add("signatures", "## Response signatures",
            [f"- [{', '.join(s.trigger_tags)}] {s.response}"
             f" (seen {s.occurrences}x, conf {s.confidence:.2f})" for s in live])
        open_g = self.open_guidance(as_of)[-5:]       # filter first, then the newest 5
        add("guidance", "## Open guidance",
            [f"- {g.date} ({g.source}): {g.guidance}" for g in open_g], newest_first=True)
        add("catalysts", "## Recurring catalysts",
            [f"- {c.name} ({c.typical_timing}): {c.expected_effect}"
             + (f" [hit rate {c.hit_rate}]" if c.hit_rate else "")
             for c in self.recurring_catalysts[:6]])
        if self.flow_notes:
            add("flows", "## Institutional flows", [self.flow_notes])
        open_q = [q for q in self.open_questions if not q.resolved_on][:4]
        add("questions", "## Open questions",
            [f"- {q.question} (since {q.raised_on})" for q in open_q])
        recent = sorted((o for o in self.observations if o.date[:10] <= as_of),
                        key=lambda o: o.date)[-5:]
        add("observations", "## Recent observations",
            [f"- {o.date}" + (f" ({o.source})" if o.source else "")
             + f": {o.observation}" for o in recent], newest_first=True)
        return sections

    def to_digest(self, max_chars: int = 2500, as_of: str | None = None) -> str:
        """Markdown digest for prompt injection, at most `max_chars` long.

        A dossier that fits prints whole: the header, then business, thesis,
        the 8 most confident live signatures, the newest 5 open guidance items,
        up to 6 catalysts, flows, up to 4 open questions and the newest 5
        observations.

        One that does not fit shares the budget (FIX-045): lines are offered in
        `_SHARED_FILL`'s order and a line that does not fit is left out while
        the ones after it are still offered, so one long section cannot remove
        the sections after it. The newest open guidance item and the newest
        observation are offered first, so a realistic budget always holds
        them; the business summary and the thesis come next. The sections print
        in the usual order, each with the lines it was given, in the usual
        order. Lines are whole: none is cut.

        Observations and open guidance dated after `as_of` (ISO date; default:
        the current date) are left out (FIX-004). Event ingestion before FIX-004
        stamped rows with a future board-meeting date; listing them would
        present a meeting that has not happened as the most recent observation.
        Stored rows are not rewritten; such a row is listed once its date passes.
        """
        as_of = as_of or _date.today().isoformat()
        sections = self._digest_sections(as_of)
        header = f"# {self.ticker} dossier (updated {self.last_updated}, v{self.version})"

        def render(given: dict[str, set[int]]) -> str:
            out = header
            for sec in sections:
                if given.get(sec.key):
                    out += "\n\n" + sec.title + "\n" + "\n".join(
                        line for i, line in enumerate(sec.lines) if i in given[sec.key])
            return out

        whole = render({sec.key: set(range(len(sec.lines))) for sec in sections})
        if len(whole) <= max_chars:
            return whole
        if len(header) >= max_chars:          # no budget a caller passes; never over it
            return header[:max(0, max_chars)]

        room = max_chars - len(header)
        by_key = {sec.key: sec for sec in sections}
        given: dict[str, set[int]] = {sec.key: set() for sec in sections}
        offered: dict[str, int] = {sec.key: 0 for sec in sections}
        for key, up_to in _SHARED_FILL:
            sec = by_key.get(key)
            if sec is None:
                continue
            while len(given[key]) < up_to and offered[key] < len(sec.offer):
                i = sec.offer[offered[key]]
                offered[key] += 1
                # The first line given brings the blank line and the title.
                cost = len(sec.lines[i]) + (1 if given[key] else 2 + len(sec.title) + 1)
                if cost <= room:
                    given[key].add(i)
                    room -= cost
        return render(given)


class _DigestSection(NamedTuple):
    key: str
    title: str
    lines: list[str]      # print order
    offer: list[int]      # indexes into `lines`, in the order a shared budget offers them


# FIX-045: how a digest over its budget is filled. Each step names a section
# and how many of its lines it may hold after the step, taken in its `offer`
# order. A line that does not fit is passed over and the next is offered. The
# newest guidance and observation come first (the analyst's input most likely
# to be new), then the business summary and the thesis (what every digest held
# before FIX-045), then more guidance and observations, then the rest in print
# order. Each section's last step allows all its lines, as the whole digest
# prints them.
_SHARED_FILL: tuple[tuple[str, int], ...] = (
    ("guidance", 1), ("observations", 1),
    ("business", 1), ("thesis", 1),
    ("guidance", 2), ("observations", 2),
    ("signatures", 1),
    ("guidance", 3), ("observations", 3),
    ("signatures", 8), ("guidance", 5), ("catalysts", 6), ("flows", 1),
    ("questions", 4), ("observations", 5),
)
