"""FIX-077: shares merged into a holding keep their own bonus, split and dividend history.

A bonus or a split gives new shares for the ones bought before its ex-date, and a dividend is paid
on them. A holding bought on several days is one row, so it has to know which of its shares were
bought when. Every figure is worked by hand in the test, or by `_Shares`, an oracle that keeps each
purchase apart and reads nothing of the product.
"""
from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from backend.shared.schemas.portfolio import AppliedCorpAction, Holding, Portfolio
from core.config import settings
from core.portfolio import autopilot as ap
from core.portfolio import corp_actions as ca
from core.portfolio import costs, parking
from core.portfolio import identity_reconcile as ir
from core.portfolio.reconcile import reconcile
from core.portfolio.store import PortfolioStore, import_csv
from tests.unit.test_corp_actions_unread_fix075 import _answers, _Dated, _stored
from tests.unit.test_portfolio_api import client  # noqa: F401 - a fixture

TODAY = date(2026, 9, 10)
BONUS = {"subject": "Bonus 1:1", "exDate": "01-Aug-2026"}
SPLIT = {"subject": "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share",
         "exDate": "01-Aug-2026"}
DIVIDEND = {"subject": "Dividend - Rs 8 Per Share", "exDate": "01-Aug-2026"}


def _lot(bought: str, qty: float, price: float, symbol: str = "ACME") -> Holding:
    return Holding(symbol=symbol, sector="automobile", qty=qty, avg_buy_price=price,
                   adj_avg_price=price, adj_qty=qty, buy_date=bought)


@pytest.fixture
def store(tmp_path):
    return PortfolioStore(user_id="u", base_dir=str(tmp_path))


def _sync(store, *rows, on: date = TODAY) -> dict:
    return ca.sync_corp_actions(store, on, fetch=lambda _symbol: [dict(r) for r in rows])


def _held(store) -> Holding:
    [holding] = store.load().holdings
    return holding


def _is(holding: Holding, *, shares: float, cost: float) -> None:
    assert holding.adj_qty == pytest.approx(shares)
    assert holding.adj_qty * holding.adj_avg_price == pytest.approx(cost)


# == The card's cases ============================================================================

def test_an_older_lot_gets_the_bonus_that_went_ex_before_the_holding(store):
    """10 held since 1 Sep at 600; 10 bought on 1 Jun at 1,000 are added; the 1:1 bonus went ex on
    1 Aug. 10 + 20 = 30 shares that cost 16,000. At 600 they are worth 18,000: +12.5%, not the
    -25% of 20 shares."""
    store.add_holding(_lot("2026-09-01", 10, 600.0))
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    assert _sync(store, BONUS)["applied"] == 1
    _is(_held(store), shares=30, cost=16_000.0)
    assert _held(store).unrealised_pnl_pct(600.0) == pytest.approx(12.5)
    assert _sync(store, BONUS)["applied"] == 0          # once
    _is(_held(store), shares=30, cost=16_000.0)


def test_a_lot_older_than_a_bonus_already_applied_is_doubled_at_the_merge(store):
    """10 bought on 1 Jun at 1,000 became 20. 10 bought on 1 Jul at 1,040 are added in September:
    also 20 by then, so 40 shares that cost 20,400, 510 each. The raw figures stay as bought."""
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    _sync(store, BONUS)
    store.add_holding(_lot("2026-07-01", 10, 1040.0))
    held = _held(store)
    _is(held, shares=40, cost=20_400.0)
    assert (held.qty, held.avg_buy_price) == (20, pytest.approx(1020.0))
    assert _sync(store, BONUS)["applied"] == 0
    _is(_held(store), shares=40, cost=20_400.0)


@pytest.mark.parametrize("bought", ["2026-08-01", "2026-08-03"])
def test_a_lot_bought_from_the_ex_date_on_is_not_multiplied(store, bought):
    """10 bought on 1 Jun at 1,000; the bonus goes ex on 1 Aug and is not read yet; 10 more are
    bought at the new price, 520. 20 + 10 = 30 shares that cost 15,200, not 40."""
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    store.add_holding(_lot(bought, 10, 520.0))
    _sync(store, BONUS)
    _is(_held(store), shares=30, cost=15_200.0)


def test_a_lot_bought_from_the_ex_date_on_is_not_multiplied_after_the_sync_either(store):
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    _sync(store, BONUS)
    store.add_holding(_lot("2026-08-01", 10, 520.0))
    _sync(store, BONUS)
    _is(_held(store), shares=30, cost=15_200.0)


def test_only_the_actions_after_the_lots_own_day_are_applied_at_the_merge(store):
    """The holding took a 1-to-5 split ex 1 Jul and a bonus ex 1 Aug: 10 became 100. A lot bought
    between the two gets the bonus alone: 10 become 20."""
    rows = [dict(SPLIT, exDate="01-Jul-2026"), BONUS]
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    _sync(store, *rows)
    store.add_holding(_lot("2026-07-15", 10, 210.0))
    _is(_held(store), shares=120, cost=12_100.0)
    _sync(store, *rows)
    _is(_held(store), shares=120, cost=12_100.0)


def test_a_bonus_an_older_lot_brought_reaches_the_next_older_lot_and_no_newer_one(store):
    store.add_holding(_lot("2026-09-01", 10, 600.0))
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    _sync(store, BONUS)                                                      # 10 + 20
    store.add_holding(_lot("2026-07-01", 5, 1040.0))                         # + 10
    store.add_holding(_lot("2026-08-20", 5, 590.0))                          # + 5
    _is(_held(store), shares=45, cost=16_000.0 + 5_200.0 + 2_950.0)
    _sync(store, BONUS)
    _is(_held(store), shares=45, cost=24_150.0)


# == Dividends ===================================================================================

def test_a_dividend_is_paid_on_the_shares_bought_before_its_ex_date(store):
    """10 bought before and 10 on the ex-date, 8 rupees a share: 80 to cash, not 160."""
    p = store.load()
    p.cash_deployable = 1_000.0
    store.save(p)
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    store.add_holding(_lot("2026-08-01", 10, 990.0))
    _sync(store, DIVIDEND)
    assert _held(store).dividends_received == pytest.approx(80.0)
    assert store.load().cash_deployable == pytest.approx(1_080.0)
    assert [(t.side, t.value) for t in store.load_transactions()] == [("DIV", 80.0)]


def test_an_older_lot_is_paid_its_dividend_on_the_shares_it_had_that_day(store):
    """The holding of 1 Sep took a bonus ex 5 Sep. 10 shares bought on 1 Jun are then added (20 by
    now); the dividend of 1 Aug was paid on 10 of them: 80, and nothing on the September shares."""
    bonus = dict(BONUS, exDate="05-Sep-2026")
    store.add_holding(_lot("2026-09-01", 10, 1000.0))
    _sync(store, bonus)
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    _sync(store, bonus, DIVIDEND)
    _is(_held(store), shares=40, cost=20_000.0)
    assert _held(store).dividends_received == pytest.approx(80.0)


def test_a_dividend_of_the_bonuss_own_day_is_paid_as_before_this_fix(store):
    """Both ex on 1 Aug: the bonus is applied first and the 8 rupees go to all 20 shares, as the sync
    did before FIX-077. Which count NSE's row means is not settled (BACKLOG B-365)."""
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    _sync(store, DIVIDEND, BONUS)
    _is(_held(store), shares=20, cost=10_000.0)
    assert _held(store).dividends_received == pytest.approx(160.0)


# == The autopilot's own merges ==================================================================

def test_a_top_up_on_an_ex_date_nobody_had_read_is_not_doubled_the_next_day(store):
    """The sync of 1 Aug missed the bonus; the autopilot tops up at that day's close, 500."""
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    p = store.load()
    assert ap._buy_into_holding(p, "ACME", "automobile", 4, 500.0, "2026-08-01") == 14
    store.save(p)
    _sync(store, BONUS)
    _is(_held(store), shares=24, cost=12_000.0)


def test_index_units_bought_on_a_splits_ex_date_are_not_multiplied(store):
    """FLOOR-1's units merge the same way: 10 at 250, then 5 at 50 on the day of a 1-to-5 split."""
    p = Portfolio(user_id="u", cash_deployable=100_000.0)
    for day, qty, price in (("2026-06-01", 10, 250.0), ("2026-08-01", 5, 50.0)):
        parking._buy(p, parking.Quote(parking.PARK_SYMBOL, price, "", ""), qty, day=day, ref=day,
                     note="", why="")
    store.save(p)
    _sync(store, SPLIT)
    _is(store.load().parked, shares=55, cost=2_750.0)


# == Sales =======================================================================================

def test_a_sale_takes_the_oldest_shares_first(store):
    """10 of 1 Jun and 10 of the ex-date; 4 are sold before the bonus is read. The 6 old ones left
    become 12: 22 shares. When all 10 old ones are sold, none is left to multiply."""
    for sold, left in ((4, 22), (10, 10), (13, 7)):
        store.save(Portfolio(user_id="u"))
        store.add_holding(_lot("2026-06-01", 10, 1000.0))
        store.add_holding(_lot("2026-08-01", 10, 520.0))
        p = store.load()
        p.holdings[0].sell(sold, 530.0)
        store.save(p)
        cost = (20 - sold) * 760.0                       # the average cost stays the sale's basis
        _sync(store, BONUS)
        _is(_held(store), shares=left, cost=cost)
        # The price levels kept with the buy day still need the ratio (cases.level_after_buy).
        assert [a.kind for a in _held(store).applied_actions] == ["bonus"]


def test_an_older_lot_is_the_first_to_be_sold(store):
    """10 of 1 Sep, then 10 of 1 Jun merged in: a sale of 10 takes the June ones, and the bonus of
    1 Aug finds nothing to multiply."""
    store.add_holding(_lot("2026-09-01", 10, 600.0))
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    p = store.load()
    p.holdings[0].sell(10, 600.0)
    store.save(p)
    assert _sync(store, BONUS)["applied"] == 0
    _is(_held(store), shares=10, cost=8_000.0)


# == The ledger rows of a merged lot =============================================================

def _with_cash(tmp_path) -> PortfolioStore:
    store = PortfolioStore(user_id="primary", base_dir=str(tmp_path))
    p = store.load()
    p.cash_deployable = 0.0
    store.save(p)
    return store


def _rows_of(store) -> list[tuple]:
    return [(t.qty, t.price, t.value, t.holding_qty_after) for t in store.load_transactions()]


def test_the_buy_row_of_a_late_lot_counts_the_shares_it_became(client, tmp_path):  # noqa: F811
    """Its rupees do not change; its shares are the holding's own, after the bonus, as every reader
    of `holding_qty_after` takes them. 40 held after, 20 of them this lot's, at 520 each."""
    store = _with_cash(tmp_path)

    def add(bought, price):
        answer = client.post("/portfolio/holdings", json={
            "symbol": "ACME", "sector": "automobile", "qty": 10, "buy_date": bought, "price": price})
        assert answer.status_code == 200, answer.text
        return answer.json()

    add("2026-06-01", 1000.0)
    _sync(store, BONUS)
    said = add("2026-07-01", 1040.0)
    assert _rows_of(store) == [(10, 1000.0, 10_000.0, 10), (20, 520.0, 10_400.0, 40)]
    assert "10 at ₹1040" in store.load_transactions()[1].note
    assert said["transaction"]["qty"] == 20
    assert store.load().capital_in == pytest.approx(
        20_400.0 + sum(t.costs.total for t in store.load_transactions()))
    again = add("2026-07-01", 1040.0)                      # a resubmit is still known by what was typed
    assert again["duplicate"] is True
    _is(_held(store), shares=40, cost=20_400.0)
    assert reconcile(store)["status"] == "clean"


def test_the_tax_estimate_prices_each_lot_at_its_own_cost(client, tmp_path):  # noqa: F811
    """The 20 June shares cost 500 each, the 20 July ones 520. Sold in two halves at 600, the first
    half gains 20 x 100 and the second 20 x 80, less charges."""
    store = _with_cash(tmp_path)
    for bought, price in (("2026-06-01", 1000.0), ("2026-07-01", 1040.0)):
        assert client.post("/portfolio/holdings", json={
            "symbol": "ACME", "sector": "automobile", "qty": 10, "buy_date": bought,
            "price": price}).status_code == 200
        _sync(store, BONUS)
    rows = store.load_transactions()
    held = _held(store)
    half = rows[0].model_copy(update={
        "txn_id": "s1", "side": "SELL", "date": "2026-09-21", "ts": "2026-09-21T11:00:00+00:00",
        "qty": 20.0, "price": 600.0, "value": 12_000.0, "holding_qty_after": 20.0,
        "source": "autopilot", "cost_basis": round(held.adj_avg_price, 4), "realized_pnl": 0.0})
    [year] = costs.tax_estimate([*rows, half])["years"]
    assert year["sales_at_average_cost"] == 0
    charges = sum(t.costs.total - t.costs.stt for t in (rows[0], half))
    assert year["short_term"]["gains"] == pytest.approx(12_000.0 - 10_000.0 - charges, abs=0.02)


def test_two_csv_rows_of_one_stock_keep_their_own_days(tmp_path):
    """One file: 10 of 1 Sep at 600, then 10 of 1 Jun at 1,000. The bonus of 1 Aug is the June
    lot's. A later file's July lot is doubled as it comes in, and its ledger row says so."""
    store = _with_cash(tmp_path)
    head = "symbol,sector,qty,avg_buy_price,buy_date\n"
    done = import_csv(head + "ACME,automobile,10,600,2026-09-01\nACME,automobile,10,1000,2026-06-01\n",
                      user_id="primary", base_dir=str(tmp_path))
    assert done == {"imported": 2, "errors": []}
    _sync(store, BONUS)
    _is(_held(store), shares=30, cost=16_000.0)
    import_csv(head + "ACME,automobile,10,1040,2026-07-01\n", user_id="primary",
               base_dir=str(tmp_path))
    _is(_held(store), shares=50, cost=26_400.0)
    assert _rows_of(store)[-1] == (20, 520.0, 10_400.0, 50)


# == Around it ===================================================================================

def test_a_lot_with_no_readable_day_is_refused(store):
    """Its share count could not be kept right, so the row is an error and nothing is merged."""
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    with pytest.raises(ValueError):
        store.add_holding(_lot("01/07/2026", 10, 1040.0))
    _is(_held(store), shares=10, cost=10_000.0)


@pytest.mark.parametrize("first, second", [("2026-09-01", "2026-06-01"),
                                           ("2026-06-01", "2026-09-01")])
def test_a_row_the_sync_cannot_read_is_named_for_the_oldest_shares(store, first, second):
    """Whether they are the holding's own or a lot merged in later."""
    store.add_holding(_lot(first, 10, 600.0))
    store.add_holding(_lot(second, 10, 1000.0))
    gaps = _sync(store, {"subject": "Bonus Preference Shares 21:1", "exDate": "01-Aug-2026"})["gaps"]
    assert "2026-08-01" in gaps["ACME"][0]
    _is(_held(store), shares=20, cost=16_000.0)


# == NSE does not answer for the stock (FIX-075) ==================================================

LAST_YEAR = dict(BONUS, symbol="ACME", exDate="01-Aug-2025")
# The whole market's list has a row in any two months, and names ACME by its yearly meeting.
MARKET = [{"symbol": "ZZZ", "subject": "Dividend - Rs 2 Per Share", "exDate": "15-May-2026"},
          {"symbol": "ACME", "subject": "Annual General Meeting", "exDate": "12-Aug-2026"}]


def _merged_with_a_lot_of_last_year(store) -> None:
    """10 bought on 1 Sep 2026 at 600, then 10 of 1 Jun 2025 at 1,000: before last year's bonus."""
    store.add_holding(_lot("2026-09-01", 10, 600.0))
    store.add_holding(_lot("2025-06-01", 10, 1000.0))


def test_the_whole_markets_list_is_asked_from_the_oldest_lots_day(store, monkeypatch):
    """The bonus went ex 13 months ago: more than the year that is always asked for, and before the
    holding's own buy date, but after the older lot's. 10 + 20 = 30 shares, as when NSE answers."""
    _merged_with_a_lot_of_last_year(store)
    _answers(monkeypatch, kind=_Dated, market=[*MARKET, LAST_YEAR])
    out = ca.sync_corp_actions(store, TODAY)
    assert (out["applied"], out["unread"]) == (1, {})
    _is(_held(store), shares=30, cost=16_000.0)


@pytest.mark.parametrize("starts, unread", [("2025-06-02", True), ("2025-06-01", False)])
def test_a_stored_list_answers_only_if_it_starts_by_the_oldest_lots_day(
        store, monkeypatch, tmp_path, starts, unread):
    """No list can be read now. The stored one names ACME and shows no bonus, but one that starts
    after the older lot was bought cannot say that none went ex: the holding waits."""
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path))
    _merged_with_a_lot_of_last_year(store)
    _answers(monkeypatch)
    _stored(MARKET, first=starts, to=TODAY.isoformat(), read=TODAY.isoformat())
    assert list(ca.sync_corp_actions(store, TODAY)["unread"]) == (["ACME"] if unread else [])
    _is(_held(store), shares=20, cost=16_000.0)


def test_a_buy_date_that_is_no_plain_day_holds_that_holding_alone(store):
    """A buy date with a time beside it, as a CSV row can bring one, is not read as a day anywhere
    in the review. The sync names that holding and goes on: the other one gets its bonus."""
    store.add_holding(_lot("2026-06-01T09:15:00", 10, 1000.0, symbol="ODD"))
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    out = _sync(store, BONUS)
    assert list(out["unread"]) == ["ODD"] and "buy date" in out["unread"]["ODD"]
    assert {h.symbol: h.adj_qty for h in store.load().holdings} == {"ODD": 10, "ACME": 20}


# == Older files and successors ==================================================================

def test_a_holding_saved_before_lots_were_kept_reads_as_bought_on_one_day():
    old = _lot("2026-06-01", 10, 1000.0).model_dump()
    old.pop("lots", None)
    holding = Holding(**old)
    [bonus] = ca.action_record([dict(BONUS)], "ACME").actions
    assert ca.apply_actions_to_holding(holding, [bonus], TODAY)[0] == 1
    _is(holding, shares=20, cost=10_000.0)


def test_a_successor_keeps_the_days_its_shares_were_bought(store):
    """OLD becomes NEW, 2 for 1: 10 of 1 Jun and 10 of 1 Aug are 20 and 20. A bonus ex 1 Aug found
    afterwards is the June shares' alone: 60."""
    store.add_holding(_lot("2026-06-01", 10, 1000.0))
    store.add_holding(_lot("2026-08-01", 10, 520.0))
    new = ir._successor_holding(
        _held(store), {"effective": "2026-08-20", "kind": "relisting"},
        {"ticker": "NEW", "ratio": 2.0, "cost_fraction": 1.0, "adj_qty": 40.0,
         "adj_avg_price": 380.0, "dividends_received": 0.0}, "2026-08-21")
    [bonus] = ca.action_record([dict(BONUS)], "NEW").actions
    ca.apply_actions_to_holding(new, [bonus], TODAY)
    _is(new, shares=60, cost=15_200.0)


# == Any order gives the same holding ============================================================

class _Shares:
    """The oracle: each purchase apart, [day, shares, cost]; a share-count action multiplies the
    ones bought before its ex-date, whenever it is read, and a sale takes the oldest first."""

    def __init__(self):
        self.lots: list[list] = []
        self.read: list[AppliedCorpAction] = []

    def buy(self, day: str, qty: float, price: float) -> None:
        for a in self.read:
            if day < a.ex_date:
                qty, price = qty * a.ratio, price / a.ratio
        self.lots.append([day, qty, qty * price])

    def learn(self, action) -> None:
        self.read.append(action)
        for lot in self.lots:
            if lot[0] < action.ex_date:
                lot[1] *= action.ratio

    def sell(self, qty: float) -> None:
        """The cost leaves at the average, as the ledger books it."""
        shares, cost = self.total()
        for lot in self.lots:
            lot[2] = 0.0
        for lot in sorted(self.lots, key=lambda x: x[0]):
            gone = min(lot[1], qty)
            lot[1] -= gone
            qty -= gone
        self.lots[0][2] = cost * (sum(x[1] for x in self.lots) / shares)

    def total(self) -> tuple[float, float]:
        return sum(x[1] for x in self.lots), sum(x[2] for x in self.lots)


def test_property_any_order_of_buys_sales_and_reads_gives_each_share_its_own_history():
    """300 books: 2 to 6 purchases merged in any order of their days, up to 3 bonuses and splits
    each read at some point (late, or before an older lot comes in), sales in between."""
    start, differ = date(2026, 1, 1), 0
    for seed in range(300):
        rng = random.Random(seed)

        def day(rng=rng):
            return (start + timedelta(days=rng.randint(0, 60))).isoformat()

        exes = rng.sample(range(61), rng.randint(1, 3))
        steps = [("read", AppliedCorpAction(
            key=f"k{i}", ex_date=(start + timedelta(days=ex)).isoformat(),
            kind=rng.choice(["bonus", "split"]), desc="x", ratio=rng.choice([1.1, 1.5, 2.0, 5.0]),
            applied_on="2026-09-10")) for i, ex in enumerate(exes)]
        steps += [("buy", (day(), rng.randint(1, 90), rng.uniform(50, 900)))
                  for _ in range(rng.randint(1, 5))]
        steps += [("sell", rng.uniform(0.05, 0.6)) for _ in range(rng.randint(0, 2))]
        rng.shuffle(steps)
        bought, qty, price = day(), rng.randint(1, 90), rng.uniform(50, 900)
        book = Portfolio(user_id="u", holdings=[_lot(bought, qty, price)])
        oracle = _Shares()
        oracle.buy(bought, qty, price)
        [held] = book.holdings
        seen = []
        for what, x in steps:
            if what == "buy":
                ap._buy_into_holding(book, "ACME", "automobile", x[1], x[2], x[0])
                oracle.buy(*x)
                # Tomorrow's sync, before any rule reads the holding: an action that went ex
                # before anything held was bought is the older lot's from then on.
                ca.apply_actions_to_holding(held, list(seen), TODAY)
            elif what == "sell":
                sold = round(held.adj_qty * x, 4)
                held.sell(sold, 100.0)
                oracle.sell(sold)
            else:
                seen.append(x)                  # NSE's list holds the earlier ones too
                ca.apply_actions_to_holding(held, list(seen), TODAY)
                oracle.learn(x)
            shares, cost = oracle.total()
            assert held.adj_qty == pytest.approx(shares, abs=1e-3), (seed, what)
            assert held.adj_qty * held.adj_avg_price == pytest.approx(cost, rel=1e-4), (seed, what)
        differ += len({x[0] for x in oracle.lots}) > 1
    assert differ > 250
