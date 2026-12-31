"""
Compass Phase A — Portfolio Core schemas (spec §4.1).

Virtual-first: holdings are mock-money positions at real NSE prices.
adj_avg_price / adj_qty are corp-action-adjusted — ALL P&L and stop math
uses them, never the raw avg_buy_price (a 1:1 bonus would otherwise look
like a −50% crash and fire a false EXIT).
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Verdict = Literal["HOLD", "ADD", "TRIM", "EXIT", "SWITCH"]


class AppliedCorpAction(BaseModel):
    """One corporate action already applied to a holding (idempotency record)."""
    key: str                       # dedupe key: "{symbol}|{ex_date}|{desc[:40]}"
    ex_date: str                   # ISO date
    # SA-008: rename/demerger/relisting are applied only by the operator's
    # identity reconciliation (core/portfolio/identity_reconcile.py), never
    # by the daily sync; ex_date is then the day the new price basis starts.
    kind: Literal["split", "bonus", "dividend", "rename", "demerger", "relisting"]
    desc: str
    ratio: float = 1.0             # qty multiplier (2.0 for 1:1 bonus, 5.0 for 10→2 split)
    dividend_per_share: float = 0.0
    applied_on: str                # ISO date the sync read it
    # FIX-090: when it was applied to the holding (ISO time, UTC), to be set against a
    # ledger row's `ts`: a purchase recorded later was merged with it already. "" = before
    # this was kept.
    applied_at: str = ""


def _iso_day(day: str) -> str:
    """`day` as YYYY-MM-DD, so that two days compare as text. ValueError when unreadable."""
    return date.fromisoformat(str(day).strip()[:10]).isoformat()


class Lot(BaseModel):
    """FIX-077: shares of a holding that were bought on another day than its
    `buy_date`: what is left of them, counted as the holding counts now."""
    buy_date: str                  # ISO date
    adj_qty: float


class Holding(BaseModel):
    symbol: str
    sector: str
    qty: float                     # as entered by the user — never mutated
    avg_buy_price: float           # as entered — never mutated
    adj_avg_price: float           # corp-action-adjusted; ALL P&L/stop math uses this
    adj_qty: float                 # corp-action-adjusted quantity
    buy_date: str                  # ISO date
    virtual: bool = True           # mock-money position (launch default)
    broker: str = ""
    notes: str = ""
    target_pct: float | None = None
    max_loss_pct: float | None = None
    dividends_received: float = 0.0     # total ₹ credited (adj_qty × dps at each ex-date)
    applied_actions: list[AppliedCorpAction] = Field(default_factory=list)
    # FIX-073: the review day the autopilot last sold part of this position on
    # a TRIM, kept until a review finds the TRIM rule has no reason to fire;
    # while it is set no further TRIM sells. "" = the next TRIM may.
    trimmed_on: str = ""
    # FIX-077: the purchases merged in on other days. `adj_qty` counts them too; the
    # rest of it was bought on `buy_date`.
    lots: list[Lot] = Field(default_factory=list)

    @property
    def first_bought(self) -> str:
        """The earliest day any purchase in this holding was made. ValueError when
        `buy_date` is not a plain ISO day: the sync then names the holding."""
        return min([date.fromisoformat(self.buy_date).isoformat(),
                    *(lot.buy_date for lot in self.lots)])

    def shares_before(self, ex_date: str) -> float:
        """How many of the shares were bought before `ex_date`, so take part in an
        action that goes ex that day."""
        if _iso_day(self.buy_date) >= ex_date:
            return sum(lot.adj_qty for lot in self.lots if lot.buy_date < ex_date)
        return self.adj_qty - sum(lot.adj_qty for lot in self.lots if lot.buy_date >= ex_date)

    def multiply(self, ratio: float, ex_date: str) -> None:
        """A bonus or a split: `ratio` shares for each one bought before `ex_date`.
        The total cost does not change. Example: 10 bought at 1,000 before a 1:1
        bonus and 10 at 520 on its ex-date are 30 shares at 506.67."""
        held, old = self.adj_qty, self.shares_before(ex_date)
        self.adj_qty = held - old + old * ratio
        self.adj_avg_price /= self.adj_qty / held if held > 0 else ratio
        for lot in self.lots:
            if lot.buy_date < ex_date:
                lot.adj_qty *= ratio

    def add_lot(self, bought: "Holding") -> None:
        """FIX-077: merge another purchase of the stock, at the weighted average cost,
        raw and adjusted. `bought` is as bought on its own day: each bonus and split
        this holding has applied that went ex after that day is applied to it first
        (it is changed in place). One found later reaches it by its day, kept in
        `lots`. ValueError when a day cannot be read."""
        day, first = _iso_day(bought.buy_date), _iso_day(self.buy_date)
        for a in self.applied_actions:
            if a.kind in ("bonus", "split") and a.ratio > 0:
                bought.multiply(a.ratio, a.ex_date)
        total, raw = self.adj_qty + bought.adj_qty, self.qty + bought.qty
        if total <= 0:
            raise ValueError(f"adjusted quantity must be positive after merge: {self.symbol}")
        self.adj_avg_price = (self.adj_avg_price * self.adj_qty
                              + bought.adj_avg_price * bought.adj_qty) / total
        # The raw fields track the money put in (entry history).
        self.avg_buy_price = (self.avg_buy_price * self.qty
                              + bought.avg_buy_price * bought.qty) / raw
        self.adj_qty, self.qty = total, raw
        if day == first:
            return
        same = next((lot for lot in self.lots if lot.buy_date == day), None)
        if same is not None:
            same.adj_qty += bought.adj_qty
        else:
            self.lots.append(Lot(buy_date=day, adj_qty=bought.adj_qty))

    def _take_from_lots(self, qty: float) -> None:
        """`qty` shares are sold: the oldest purchase first, as the tax estimate
        counts a sale (core/portfolio/costs.py). Call it before `adj_qty` changes."""
        if not self.lots:
            return
        rest = max(0.0, self.adj_qty - sum(lot.adj_qty for lot in self.lots))
        first = Lot(buy_date=_iso_day(self.buy_date), adj_qty=rest)
        left = []
        for lot in sorted([first, *self.lots], key=lambda x: x.buy_date):
            gone = min(lot.adj_qty, qty)
            qty -= gone
            kept = round(lot.adj_qty - gone, 6)
            if lot is not first and kept > 0:
                left.append(Lot(buy_date=lot.buy_date, adj_qty=kept))
        self.lots = left

    def unrealised_pnl_pct(self, close: float) -> float:
        """P&L % vs adjusted cost, dividend-inclusive so HOLD/TRIM scoring
        isn't biased against payers (spec §4.1)."""
        cost = self.adj_avg_price * self.adj_qty
        if cost <= 0:
            return 0.0
        gain = (close - self.adj_avg_price) * self.adj_qty + self.dividends_received
        return gain / cost * 100.0

    def age_days(self, on: date) -> int:
        return (on - date.fromisoformat(self.buy_date)).days

    def sell(self, sell_qty: float, price: float) -> float:
        """Reduce the live (adj_*) position by sell_qty shares at price.
        Returns realized P&L incl. pro-rata dividends; moves that dividend
        slice out of dividends_received so remaining unrealised P&L doesn't
        double-count it. Raw qty/avg_buy_price stay as entered (entry
        history); adj_* is the live position (Autopilot spec §3/§4)."""
        if sell_qty <= 0 or self.adj_qty <= 0 or sell_qty > self.adj_qty + 1e-9:
            raise ValueError(
                f"invalid sell qty {sell_qty} for {self.symbol} (adj_qty={self.adj_qty})"
            )
        fraction = min(1.0, sell_qty / self.adj_qty)
        realized = (price - self.adj_avg_price) * sell_qty \
            + self.dividends_received * fraction
        self.dividends_received = round(self.dividends_received * (1 - fraction), 2)
        self._take_from_lots(sell_qty)
        self.adj_qty = round(self.adj_qty - sell_qty, 6)
        return round(realized, 2)


class WatchlistItem(BaseModel):
    symbol: str
    sector: str = ""
    added: str                     # ISO date
    reason: str = ""
    source: Literal["user", "discovery", "autopilot"] = "user"


class Portfolio(BaseModel):
    user_id: str
    holdings: list[Holding] = Field(default_factory=list)
    watchlist: list[WatchlistItem] = Field(default_factory=list)
    cash_deployable: float | None = None      # optional — enables ADD sizing later
    capital_in: float = 0.0                   # total mock money ever put in
    autopilot: bool = False                   # advisor-executed trading opt-in
    last_autopilot_run: str = ""              # ISO date of last executed run
    risk_profile: Literal["conservative", "balanced", "aggressive"] = "balanced"
    updated_at: str = ""
    # FLOOR-1: idle cash parked in a NIFTY 50 ETF (core/portfolio/parking.py).
    # Never one of `holdings`: no review, stop, case or limit applies to it; it
    # counts in total equity and the value history's market value.
    parked: Holding | None = None


class AdviceRecord(BaseModel):
    """One advice-ledger line (append-only JSONL).

    DEPRECATED FIELDS: outcome_10td / outcome_30td / outcome_60td were added
    for a "Phase D review machinery" that was never built — nothing has ever
    written them, so every row in every ledger carries NULL. They are kept for
    ledger-parsing compatibility and MUST NOT be used as a data source.

    Graded outcomes live in data/portfolio/<user>/advice_outcomes.jsonl, keyed
    by "<date>|<symbol>|<rationale_hash>" — see core/audit/ and
    docs/superpowers/specs/2026-08-07-verification-layer-design.md. The ledger
    is deliberately never rewritten: grading is derived data and derived data
    must not be able to corrupt the record of what the user was told.
    """
    date: str
    user_id: str
    symbol: str
    verdict: Verdict
    close: float
    unrealised_pnl_pct: float
    stop_pct: float
    triggers: list[str] = Field(default_factory=list)   # machine-readable rule codes
    notes: list[str] = Field(default_factory=list)      # WAIT_FOR_LTCG, EARNINGS_GAP_PROTECTION, ...
    confidence: float = 0.5
    narrative: str = ""            # LLM narration (research tone, never "advice")
    switch_candidate: str = ""     # SWITCH only: the stronger shelf idea's symbol
    rationale_hash: str = ""
    # SA-003: set when the data gate blocked (enforce) or would have blocked
    # (record) a risk-increasing action, or when a risk-reducing action rests
    # on unverified data. {mode, enforced, blocked, reasons, source_run_ids,
    # price_bar_date}. None when the gate had nothing to say.
    data_gate: dict | None = None
    # SA-008: the instrument `close` priced (ticker, provider symbol, price
    # basis, identity status) on the advice date. {} = written before SA-008.
    instrument: dict = Field(default_factory=dict)
    # FIX-024: "market regime unavailable for 2026-10-30: India VIX did not
    # answer" when the review day's regime was not established (an ADD it
    # would allow is held, note REGIME_UNAVAILABLE); "" when it was.
    regime_unavailable: str = ""
    # FIX-027: set when an ADD only a re-forecast made after the review
    # session's close would allow was held; says which re-forecast and when.
    envelope_after_close: str = ""
    # FIX-078: why the forecast's path was not read (note FORECAST_BASIS): no
    # ratio puts its prices into the review day's shares. "" = it was read.
    forecast_basis_gap: str = ""
    # FIX-055: why an ADD the forecast path allowed was held (note
    # ADD_NEEDS_BUY): the latest analysis does not rate the stock a BUY by
    # band and by model, or none could be read; "" otherwise.
    top_up_wait: str = ""
    # FIX-033: "bought on DEEPAKNTR's analysis, not DEEPA's" when the holding
    # was bought on another symbol's analysis (trigger
    # bought_on_other_analysis); "" otherwise.
    bought_on_other: str = ""
    # FIX-075: why the holding was left alone (note ACTIONS_UNREAD): no list of
    # NSE's said whether a bonus or a split went ex since the buy, so the loss
    # in `unrealised_pnl_pct` may be false; "" otherwise.
    actions_unread: str = ""
    # FIX-037: where `close` came from (pricing.session_close's source):
    # "agree" (NSE's, Yahoo within 1% of it; Yahoo's own figure before FIX-080),
    # "nse" (NSE's, Yahoo missing or further apart, or read from NSE's daily
    # file), "yfinance" (Yahoo alone: NSE gave no close, so nothing checked it).
    # "" = written before FIX-037. A record only: nothing reads it into a
    # decision.
    close_source: str = ""
    # FIX-041: the market-cap bucket `stop_pct` is clamped to ("large", "mid"
    # or "small") and why, e.g. "free-float ₹200,000 crore: large (8-12%)" or
    # "market cap unread (Yahoo gave no price): mid (12-18%)". "" = written
    # before FIX-041, when every stop was mid. A record only.
    stop_bucket: str = ""
    stop_bucket_basis: str = ""
    # FIX-073: what the TRIM rule found at this review: "fired" (its reason is
    # there, whether or not anything is sold), "clear" (it is not: a later TRIM
    # may sell again) or "" (not judged: a whole sale was due, the price is not
    # this holding's, or a 25% profit with no forecast read; or written before
    # FIX-073).
    trim_rule: Literal["", "fired", "clear"] = ""
    # FIX-073: the day of the TRIM this review's own waits behind (note
    # ALREADY_TRIMMED); "" otherwise.
    trimmed_on: str = ""
    # DATA-4: this row's own id ("<date>|<symbol>|<rationale_hash>" stands for
    # more than one row on some days); the analysis runs it read, the forecast's
    # first; what was running when it was made (backend/shared/pipeline/versions.py);
    # and when, with its zone. Empty = not known, or written before DATA-4. A
    # record only: nothing reads them into a decision.
    advice_id: str = ""
    source_run_ids: list[str] = Field(default_factory=list)
    versions: dict = Field(default_factory=dict)
    made_at: str = ""
    # DEPRECATED — never written by anything. See the class docstring.
    outcome_10td: float | None = None
    outcome_30td: float | None = None
    outcome_60td: float | None = None


class TradeCosts(BaseModel):
    """What one virtual BUY or SELL paid on top of its price, in rupees
    (SA-048, core/portfolio/costs.py). Written on the trade's own ledger row,
    so a later rate change never alters it."""
    brokerage: float = 0.0
    stt: float = 0.0               # securities transaction tax, to the rupee
    exchange_fee: float = 0.0      # the exchange's transaction charge
    sebi_fee: float = 0.0
    stamp_duty: float = 0.0        # BUY only
    gst: float = 0.0               # on brokerage + exchange fee + SEBI fee
    dp_charge: float = 0.0         # SELL only, per scrip, GST included
    total: float = 0.0
    rates_as_of: str = ""          # the config's portfolio.costs.as_of
    # True: worked out when read, for a trade made before costs were charged.
    # Such costs were never taken from cash.
    estimated: bool = False


class TransactionRecord(BaseModel):
    """One executed virtual trade (append-only transactions.jsonl —
    Autopilot spec §3.2). The ledger is the audit authority; portfolio.json
    is derived state."""
    txn_id: str                    # sha256(user|date|symbol|side|ref)[:16]
    date: str                      # trade/review date (ISO)
    ts: str                        # UTC timestamp (ISO)
    user_id: str
    symbol: str
    # DIV = dividend cash credit (qty 0). DEPOSIT = paper capital added by the
    # owner (SA-049): symbol "CASH", qty 0, value the amount; cash and
    # capital_in both rise by it.
    side: Literal["BUY", "SELL", "DIV", "DEPOSIT"]
    qty: float                     # whole shares (0 for DIV and DEPOSIT)
    price: float
    value: float                   # qty × price; a DEPOSIT's amount
    cash_before: float
    cash_after: float
    holding_qty_after: float
    realized_pnl: float = 0.0      # SELL only; before costs
    source: Literal["autopilot", "seed", "manual"] = "autopilot"
    verdict: str = ""              # originating advisor verdict, "" for seed/manual
    advice_ref: str = ""           # "<date>|<symbol>|<rationale_hash>"
    triggers: list[str] = Field(default_factory=list)
    note: str = ""
    # Piece A transparency (spec 2026-07-27) — all optional so historical
    # ledger rows keep parsing; the ledger itself is never rewritten.
    cost_basis: float | None = None   # SELL: holding adj_avg_price at sale
    pnl_pct: float | None = None      # SELL: realized P&L % vs cost_basis
    reason: str = ""                  # advice narrative at execution time
    # SA-048: the trade's charges, taken from cash with it. None on a row
    # written before costs were charged (core/portfolio/costs.py estimates
    # those when read), on a DIV and on a DEPOSIT.
    costs: TradeCosts | None = None
    # FIX-033: a BUY that opens or adds from an idea: the symbol that idea's
    # analysis was of. The advisor EXITs a holding bought on another
    # symbol's analysis. "" = written before FIX-033, not recorded, or not a
    # buy from an idea (a top-up, a hand trade).
    analysed_symbol: str = ""
    # DATA-4: what the trade rests on. `basis`: "advice" (the advice row
    # `advice_id`), "idea" (idle cash bought an idea, no advice), "parking" (idle
    # cash in the index), "corporate_action" (a dividend), or "": a hand trade, a
    # seed or a deposit (`source` and `side` say so), or a row from before.
    # `source_run_id`: the analysis of the idea a BUY opened from. "" = not known.
    basis: Literal["", "advice", "idea", "parking", "corporate_action"] = ""
    advice_id: str = ""
    source_run_id: str = ""


class CorporateEvent(BaseModel):
    """Forward-looking calendar entry (board meetings / results dates).
    Feeds the advisor's earnings-gap rule (spec §5.2)."""
    symbol: str
    date: str                      # ISO date of the event
    kind: Literal["results", "meeting", "action", "other"] = "other"
    desc: str = ""


class SwitchEvaluation(BaseModel):
    """One (holding, shelf-candidate) pair the advisor considered on one day.

    Written for EVERY holding on every advisor run, not only when a SWITCH
    fires — the rule acts on ~4% of its calls, so grading only the taken pairs
    never accumulates a sample. `decision` records what the rule did and
    `reason` why it declined; a rejected pair that would have won is exactly as
    informative as a taken pair that lost.

    Append-only, and never rewritten: like the advice ledger, this is a record
    of what the rule actually concluded, and grading is derived data.
    """
    date: str                      # ISO date the evaluation was made
    user_id: str
    origin: str                    # the held symbol
    origin_close: float
    origin_sector: str = ""
    origin_confidence: float = 0.5
    # FIX-074: what the candidate's conviction was compared with
    # (advisor.switch_base): the held stock's own analysis score, or 0.5 when it
    # had no forecast. None = no usable score (no candidate could be taken), or
    # written before FIX-074, when it was compared with origin_confidence.
    origin_score: float | None = None
    origin_verdict: str = ""       # the advisor's verdict for the origin that day
    candidate: str                 # the shelf idea considered
    candidate_close: float
    candidate_sector: str = ""
    candidate_conviction: float = 0.0
    decision: Literal["taken", "rejected"]
    reason: str = ""               # "" when taken; else the declining branch
    rationale_hash: str = ""       # joins back to the origin's AdviceRecord


class ExitShadowRow(BaseModel):
    """One holding on one review day under both exit rules (PR-009).

    `legacy_*` is the price-path rule (`thesis_break`), `evidence_*` the
    evidence rule (`case_broken`); `mode` says which one acted. One row per
    (date, symbol), written once (core/portfolio/exit_shadow.py). The weekly
    scorecard grades a holding's first disagreeing row only, 10 and 30
    sessions after `date`, from `close`, against the row's `benchmark`.
    """
    date: str                      # the review day (ISO)
    user_id: str
    symbol: str
    buy_date: str                  # with `symbol`, names the holding: one decision per holding
    mode: Literal["shadow", "evidence"]   # shadow: legacy acted; evidence: evidence acted
    close: float                   # the review session's close both rules used
    price_bar_date: str = ""       # the session that close came from; earlier = carried forward
    legacy_verdict: str
    legacy_triggers: list[str] = Field(default_factory=list)
    evidence_verdict: str
    evidence_triggers: list[str] = Field(default_factory=list)
    # Exactly one of the two sells the whole position (EXIT or SWITCH).
    disagree: bool
    # Where a disagreement's sale put the money, fixed on this day: "cash" for
    # a plain EXIT whose proceeds wait in cash, "nifty" for a SWITCH or once
    # the portfolio deploys its cash; "" when the rules agree. Never re-derived.
    benchmark: Literal["", "cash", "nifty"] = ""
    # Why the reason to own it broke, whether or not case_broken fired (it
    # waits out advisor.min_hold_sessions); [] when nothing broke.
    case_broken_reasons: list[str] = Field(default_factory=list)
    sessions_held: int | None = None
    # The inputs read: event ids, the research verdict and its run time, the
    # invalidation level and its source, and any source that could not be read.
    evidence: dict = Field(default_factory=dict)
