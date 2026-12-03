"""FIX-041 — each holding's stop uses its own market-cap bucket.

The stop is clamp(3 x ATR%, the bucket's floor, its cap): large 8-12%, mid
12-18%, small 15-22%, by the free-float market cap (large from ₹65,000 crore,
mid from ₹20,000 crore; config.yaml `advisor`). Before FIX-041 no caller passed
a market cap, so every holding was mid.

The card's examples, worked by hand:

  a large company  ₹2,00,000 crore, ATR 2%: clamp(6, 8, 12) = 8%  (was 12%).
                   Bought at ₹100, closing at ₹89 (-11%): sold by the 8% stop;
                   with the cap unread (mid, 12%) it is held.
  a small company  ₹3,000 crore, ATR 7%: clamp(21, 15, 22) = 21% (was capped
                   at 18%). An ordinary 19% fall: held; at mid it was sold.
  no cap read      the mid bucket, and the record and a WARNING say why.

Every expected number below is from these figures, not from the code.
"""
from __future__ import annotations

import logging
from datetime import date

import pandas as pd
import pytest

import tests.unit.test_deploy_idle_cash_sa049 as story
from backend.shared.schemas.portfolio import AdviceRecord, Holding, Portfolio
from core.config import settings
from core.portfolio import advisor, cases, narrator
from services.data.fetchers import surveillance as surv
from tests.unit.test_deploy_idle_cash_sa049 import _pinned  # noqa: F401  (autouse)

REVIEW = date(2026, 7, 10)
LARGE_CR, SMALL_CR = 200_000.0, 3_000.0


@pytest.fixture(autouse=True)
def _shipped_buckets(monkeypatch):
    """The shipped buckets and thresholds, pinned from the card and spec §5.2."""
    monkeypatch.setattr(settings, "ADVISOR_STOP_BUCKETS",
                        {"large": (8.0, 12.0), "mid": (12.0, 18.0), "small": (15.0, 22.0)})
    monkeypatch.setattr(settings, "ADVISOR_LARGE_CAP_FLOOR_CR", 65_000.0)
    monkeypatch.setattr(settings, "ADVISOR_MID_CAP_FLOOR_CR", 20_000.0)
    monkeypatch.setattr(settings, "ADVISOR_STOP_ATR_MULT", 3.0)
    monkeypatch.setattr(settings, "ADVISOR_ATR_PERIOD", 20)


def _frame(close: float, true_range: float, end: date = REVIEW, days: int = 30):
    """Constant closes with a constant high-low range: every true range is
    `true_range`, so ATR(20) is `true_range` and ATR% is true_range / close."""
    idx = pd.bdate_range(end=pd.Timestamp(end), periods=days)
    return pd.DataFrame({"Open": close, "High": close + true_range / 2,
                         "Low": close - true_range / 2, "Close": close, "Volume": 1_000},
                        index=idx)


class _NoArtifacts:
    def cycle_id_for(self, d):
        return "X_2026-07"

    def load_envelope(self, cid):
        return None

    def load_feedback_log(self, cid):
        return None


def _signals(close, true_range, cap_cr, gap="", profile="balanced", cost=100.0):
    holding = Holding(symbol="ACME", sector="it_sector", qty=10, avg_buy_price=cost,
                      adj_avg_price=cost, adj_qty=10, buy_date="2026-06-01")
    portfolio = Portfolio(user_id="u", holdings=[holding], risk_profile=profile)
    sig = advisor.build_signals(holding, portfolio, REVIEW, _NoArtifacts(), {"events": {}},
                                close, ohlcv_df=_frame(close, true_range),
                                float_mcap_cr=cap_cr, mcap_gap=gap)
    return holding, sig


# ---------------------------------------------------------------------------
# The card's three tests (step 3)
# ---------------------------------------------------------------------------

def test_a_2_lakh_crore_company_with_atr_2_pct_gets_an_8_pct_stop():
    _, sig = _signals(close=100.0, true_range=2.0, cap_cr=LARGE_CR)
    assert sig.atr_stop_pct == 8.0                  # clamp(3 x 2 = 6, 8, 12)
    assert sig.stop_bucket == "large"
    assert sig.stop_bucket_basis == "free-float ₹200,000 crore: large (8-12%)"


def test_a_3000_crore_company_with_atr_7_pct_gets_a_21_pct_stop():
    _, sig = _signals(close=100.0, true_range=7.0, cap_cr=SMALL_CR)
    assert sig.atr_stop_pct == 21.0                 # clamp(3 x 7 = 21, 15, 22)
    assert sig.stop_bucket == "small"
    assert sig.stop_bucket_basis == "free-float ₹3,000 crore: small (15-22%)"


def test_no_cap_read_is_mid_and_says_why(caplog):
    with caplog.at_level(logging.WARNING, logger="core.portfolio.advisor"):
        _, sig = _signals(close=100.0, true_range=2.0, cap_cr=None,
                          gap="Yahoo gave no free-float share count")
    assert sig.atr_stop_pct == 12.0                 # clamp(6, 12, 18)
    assert sig.stop_bucket == "mid"
    assert sig.stop_bucket_basis == ("market cap unread (Yahoo gave no free-float share "
                                      "count): mid (12-18%)")
    warned = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("ACME" in m and "Yahoo gave no free-float share count" in m
               and "mid" in m for m in warned), warned


# ---------------------------------------------------------------------------
# What it costs: the sale the card describes, through decide
# ---------------------------------------------------------------------------

def test_a_large_company_down_11_pct_is_sold_at_8_and_was_held_at_12():
    holding, large = _signals(close=89.0, true_range=1.78, cap_cr=LARGE_CR)
    rec = advisor.decide(large, holding, "balanced")
    assert large.unrealised_pnl_pct == pytest.approx(-11.0)
    assert (rec.verdict, rec.triggers, rec.stop_pct) == ("EXIT", ["stop_breach"], 8.0)
    assert (rec.stop_bucket, rec.stop_bucket_basis) == (
        "large", "free-float ₹200,000 crore: large (8-12%)")

    _, unread = _signals(close=89.0, true_range=1.78, cap_cr=None, gap="x")
    held = advisor.decide(unread, holding, "balanced")
    assert (held.verdict, held.stop_pct, held.stop_bucket) == ("HOLD", 12.0, "mid")


def test_a_small_company_down_19_pct_is_held_at_21_and_was_sold_at_18():
    holding, small = _signals(close=81.0, true_range=5.67, cap_cr=SMALL_CR)
    rec = advisor.decide(small, holding, "balanced")
    assert small.atr_stop_pct == 21.0               # ATR 5.67 / 81 = 7%; 3 x 7 = 21
    assert (rec.verdict, rec.stop_bucket) == ("HOLD", "small")

    _, unread = _signals(close=81.0, true_range=5.67, cap_cr=None, gap="x")
    sold = advisor.decide(unread, holding, "balanced")
    assert (sold.verdict, sold.triggers, sold.stop_pct) == ("EXIT", ["stop_breach"], 18.0)


def test_the_held_record_under_an_identity_hold_still_names_its_bucket():
    holding, sig = _signals(close=89.0, true_range=1.78, cap_cr=LARGE_CR)
    rec = advisor.decide(sig, holding, "balanced", identity_hold="demerged")
    assert (rec.verdict, rec.stop_pct, rec.stop_bucket) == ("HOLD", 8.0, "large")


# ---------------------------------------------------------------------------
# The thresholds and the conservative notch
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("cap_cr, bucket", [
    (65_000.0, "large"), (64_999.99, "mid"), (20_000.0, "mid"), (19_999.99, "small"),
    (0.0, "mid"), (-5.0, "mid"), (float("nan"), "mid"), (None, "mid")])
def test_the_bucket_at_each_threshold(cap_cr, bucket):
    assert advisor.resolve_cap_bucket(cap_cr) == bucket


def test_a_conservative_profile_tightens_one_notch_and_says_so():
    # small (15-22) -> mid (12-18): 3 x 7 = 21, capped at 18
    _, sig = _signals(close=100.0, true_range=7.0, cap_cr=SMALL_CR, profile="conservative")
    assert sig.atr_stop_pct == 18.0
    assert sig.stop_bucket == "mid"
    assert sig.stop_bucket_basis == ("free-float ₹3,000 crore: mid (12-18%), one notch "
                                     "tighter than small for a conservative profile")
    # large has no tighter notch: 8-12 again
    _, big = _signals(close=100.0, true_range=2.0, cap_cr=LARGE_CR, profile="conservative")
    assert (big.atr_stop_pct, big.stop_bucket) == (8.0, "large")
    assert big.stop_bucket_basis == "free-float ₹200,000 crore: large (8-12%)"


# ---------------------------------------------------------------------------
# The record and its words
# ---------------------------------------------------------------------------

def test_the_narrative_names_the_stops_bucket(monkeypatch):
    monkeypatch.setattr(settings, "ADVISOR_NARRATE", False)
    holding, sig = _signals(close=89.0, true_range=1.78, cap_cr=LARGE_CR)
    rec = advisor.decide(sig, holding, "balanced")
    assert narrator.narrate(rec, sig).endswith(
        " Your position: -11.0% vs a 8.0% stop (large-cap bucket).")


def test_a_record_from_before_fix041_reads_without_a_bucket():
    old = AdviceRecord.model_validate({
        "date": "2026-11-30", "user_id": "u", "symbol": "ACME", "verdict": "HOLD",
        "close": 100.0, "unrealised_pnl_pct": -3.0, "stop_pct": 12.0})
    assert (old.stop_bucket, old.stop_bucket_basis) == ("", "")
    assert narrator._user_suffix(old) == " Your position: -3.0% vs a 12.0% stop."


# ---------------------------------------------------------------------------
# The free-float read
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("info, expected", [
    ({"floatShares": 250_000_000, "currentPrice": 1_000.0}, (25_000.0, "")),
    ({"floatShares": 250_000_000, "previousClose": 1_000.0}, (25_000.0, "")),
    ({}, (None, "Yahoo's company details could not be read")),
    ({"currentPrice": 1_000.0}, (None, "Yahoo gave no free-float share count")),
    ({"floatShares": 0, "currentPrice": 1_000.0}, (None, "Yahoo gave no free-float share count")),
    ({"floatShares": float("nan"), "currentPrice": 1_000.0},
     (None, "Yahoo gave no free-float share count")),
    ({"floatShares": 250_000_000}, (None, "Yahoo gave no price")),
    ({"floatShares": 250_000_000, "currentPrice": float("inf")}, (None, "Yahoo gave no price")),
    ({"floatShares": "n/a", "currentPrice": 1_000.0},
     (None, "Yahoo's free-float shares or price is not a number")),
])
def test_the_free_float_read_and_why_it_fails(monkeypatch, info, expected):
    monkeypatch.setattr(surv, "_yf_info", lambda t: info)
    cap, why = surv.float_mcap_read("ACME")
    assert why == expected[1]
    if expected[0] is None:
        assert cap is None
    else:
        assert cap == pytest.approx(expected[0])
    assert surv.float_mcap_cr("ACME") == cap


# ---------------------------------------------------------------------------
# The purchase stop (the case's window) uses the same bucket
# ---------------------------------------------------------------------------

BUY = date(2026, 7, 10)


def test_the_purchase_stop_uses_the_holdings_bucket():
    history = lambda s: _frame(212.0, 4.24, end=BUY)        # noqa: E731  ATR 2%
    assert cases.purchase_stop("ACME", BUY, "balanced", history,
                               lambda s: (LARGE_CR, "")) == (2.0, 8.0)
    assert cases.purchase_stop("ACME", BUY, "balanced", history,
                               lambda s: (SMALL_CR, "")) == (2.0, 15.0)
    assert cases.purchase_stop("ACME", BUY, "balanced", history,
                               lambda s: (None, "x")) == (2.0, 12.0)


def test_the_purchase_stop_reads_no_cap_when_the_atr_is_unknown():
    asked = []
    out = cases.purchase_stop("ACME", BUY, "balanced", lambda s: pd.DataFrame(),
                              lambda s: asked.append(s) or (LARGE_CR, ""))
    assert (out, asked) == ((0.0, 0.0), [])


def test_the_purchase_stops_default_reader_is_the_free_float_read(monkeypatch):
    monkeypatch.setattr(cases, "_float_mcap", lambda s: (LARGE_CR, ""))
    history = lambda s: _frame(212.0, 4.24, end=BUY)        # noqa: E731
    assert cases.purchase_stop("ACME", BUY, "balanced", history) == (2.0, 8.0)


# ---------------------------------------------------------------------------
# The portfolio run: each holding's own read, once a run, into its stop
# ---------------------------------------------------------------------------

def test_the_run_sells_the_large_company_holds_the_unread_one_and_reads_each_once(
        tmp_path, monkeypatch):
    """Two users hold BIGCO and MIDCO (cost ₹100, close ₹89, ATR 2% of ₹89).
    BIGCO reads ₹2,00,000 crore: its stop is 8% and the -11% close sells it.
    MIDCO's cap is unread: 12%, held. Each symbol is read once in the run."""
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", False)
    holdings = [story._h("BIGCO", 10, 100.0, "it_sector"), story._h("MIDCO", 10, 100.0, "fmcg")]
    store, _ = story._pipeline_world(tmp_path, monkeypatch, holdings, 1_000_000.0, [],
                                     {"BIGCO": 89.0, "MIDCO": 89.0})
    other = story._store(tmp_path, [story._h("BIGCO", 5, 100.0, "it_sector"),
                                    story._h("MIDCO", 5, 100.0, "fmcg")],
                         cash=1_000_000.0, name="v")
    monkeypatch.setattr(pipeline, "active_user_ids", lambda: ["u", "v"])
    monkeypatch.setattr(pipeline, "get_price_history",
                        lambda t, years=1: _frame(89.0, 1.78, end=story.D))
    asked: list[str] = []
    caps = {"BIGCO": (LARGE_CR, ""), "MIDCO": (None, "Yahoo gave no price")}
    monkeypatch.setattr(pipeline, "float_mcap_read",
                        lambda s: asked.append(s) or caps[s])

    pipeline.run_post_review_pipeline(story.D)

    for s in (store, other):
        advice = {a.symbol: a for a in s.load_advice()}
        assert (advice["BIGCO"].verdict, advice["BIGCO"].stop_pct,
                advice["BIGCO"].stop_bucket) == ("EXIT", 8.0, "large")
        assert advice["BIGCO"].triggers == ["stop_breach"]
        assert (advice["MIDCO"].verdict, advice["MIDCO"].stop_pct,
                advice["MIDCO"].stop_bucket) == ("HOLD", 12.0, "mid")
        assert advice["MIDCO"].stop_bucket_basis == \
            "market cap unread (Yahoo gave no price): mid (12-18%)"
        assert [h.symbol for h in s.load().holdings] == ["MIDCO"]
    assert sorted(asked) == ["BIGCO", "MIDCO"]
