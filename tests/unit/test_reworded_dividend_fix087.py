"""
tests/unit/test_reworded_dividend_fix087.py
===========================================
FIX-087: a dividend whose row NSE rewords is credited once.

The rule, checked apart from the code that applies it: what a holding receives on one ex-date is
what NSE lists for that day. Two rows are two dividends, also when their amounts are the same (a
final and a special of Rs 5). One row under new words is the dividend already credited. So each
case below is a run of NSE's lists, one a sync, and the rupees a share that the company paid,
worked by hand from the lists.

NSE does reword its rows. Its lists for our stocks hold 101 rupee dividends marked as revised
("Interim Dividend - Rs 2.50 Per Share (Purpose Revised)"), 2008 to 2018, each the only dividend
of its day; two real days with two dividends have the same word and two amounts (PATANJALI) or two
words and two amounts (NESTLEIND).

The holding is 1,000 shares bought at Rs 1,000 on 25 Sep 2026; the dividends go ex on Friday
23 Oct 2026 and the first sync is that evening.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from core.portfolio import corp_actions as ca
from core.portfolio.identity_reconcile import _successor_holding
from tests.unit.test_corp_actions_unread_fix075 import OTHER
from tests.unit.test_ex_date_count_fix079 import (CASH, DIVIDEND, FRIDAY, THURSDAY,  # noqa: F401
                                                  _held, _row, world)

SHARES = 1000.0

PLAIN = "Dividend - Rs 5 Per Share"
INTERIM = "Interim Dividend - Rs 5 Per Share"
FINAL, SPECIAL = "Final Dividend - Rs 5 Per Share", "Special Dividend - Rs 5 Per Share"
REVISED = " (Purpose Revised)"


def _credited(world, lists):
    """Sync once for each list, a day apart. The cash, the holding and the ledger must tell the
    same story; returns it in rupees a share, and the number of DIV rows."""
    world.book(_held(qty=SHARES))
    for i, subjects in enumerate(lists):
        world.listed([*(_row(s) for s in subjects), OTHER])
        world.sync(FRIDAY + timedelta(days=i))
    book, ledger = world.store.load(), world.store.load_transactions()
    received = book.cash_deployable - CASH
    assert book.holdings[0].dividends_received == pytest.approx(received)
    assert sum(t.value for t in ledger) == pytest.approx(received)
    assert {t.side for t in ledger} <= {"DIV"}
    assert (book.holdings[0].adj_qty, book.holdings[0].adj_avg_price) == (SHARES, 1000.0)
    return received / SHARES, len(ledger)


# -- One dividend, new words ---------------------------------------------------------------

@pytest.mark.parametrize("first, then, paid", [
    (PLAIN, INTERIM, 5.0),
    ("Interim Dividend - Rs 2.50 Per Share",
     "Interim Dividend - Rs 2.50 Per Share (Purpose Revised)", 2.5),
    ("Dividend- Rs 1.50 Per Share", "Dividend- Rs 1.50 Per Share (Date Revised)", 1.5),
    ("Interim Dividend - Rs  27 Per Share", "Interim Dividend - Rs 27 Per Share", 27.0),
    ("Dividend - Rs5 Per Sh", "Dividend - Rs 5.00 Per Share", 5.0),
    ("Dividend - Re 1 Per Share", "Annual General Meeting/Dividend - Re 1/- Per Share", 1.0),
], ids=["the card's", "purpose revised", "date revised", "a space", "short words", "a meeting"])
def test_a_reworded_dividend_is_credited_once(world, first, then, paid):
    assert _credited(world, [[first], [then], [then]]) == (paid, 1)


@pytest.mark.parametrize("lists", [
    [[PLAIN], [INTERIM], [PLAIN]],
    [[PLAIN], [INTERIM], [INTERIM + REVISED]],
    [[PLAIN], [], [INTERIM]],
], ids=["and back", "twice", "missing for a day"])
def test_it_stays_one_however_often_nse_rewords_it(world, lists):
    assert _credited(world, lists) == (5.0, 1)


def test_the_same_row_listed_twice_is_one_dividend(world):
    """As before: the market's list may hold a row once for each series."""
    assert _credited(world, [[PLAIN, PLAIN], [INTERIM, INTERIM]]) == (5.0, 1)


# -- Two dividends on one ex-date ----------------------------------------------------------

@pytest.mark.parametrize("lists", [
    [[FINAL, SPECIAL]],
    [[FINAL], [FINAL, SPECIAL]],
    [[FINAL], [SPECIAL, FINAL + REVISED]],
    [[FINAL, SPECIAL], [FINAL + REVISED, SPECIAL + REVISED]],
    [[FINAL, SPECIAL], [FINAL + REVISED]],
    [[FINAL], [FINAL + REVISED], [FINAL + REVISED, SPECIAL]],
], ids=["together", "one after the other", "the first reworded meanwhile", "both reworded",
        "one left", "the first reworded before"])
def test_a_final_and_a_special_of_the_same_amount_are_two(world, lists):
    assert _credited(world, lists) == (10.0, 2)


@pytest.mark.parametrize("one, two", [(2.25, 2.40), (5, 5.25), (0.884, 0.88)])
def test_two_amounts_close_together_are_two_dividends(world, one, two):
    """Not the same dividend, however little lies between: the first is reworded as the second
    is listed. NSE lists amounts of three decimals (GAIL, Rs 0.885)."""
    first = f"Interim Dividend - Rs {one} Per Share"
    second = f"Special Dividend - Rs {two} Per Share"
    per_share, rows = _credited(world, [[first], [first + REVISED, second]])
    assert (round(per_share, 6), rows) == (round(one + two, 6), 2)


@pytest.mark.parametrize("lists, paid", [
    ([[PLAIN, "Special Dividend - Rs 2 Per Share"]], 7.0),                          # NESTLEIND
    ([[PLAIN], [PLAIN, "Special Dividend - Rs 2 Per Share"]], 7.0),
    ([[PLAIN, "Special Dividend - Rs 2 Per Share"],
      [PLAIN + REVISED, "Special Dividend - Rs 2 Per Share" + REVISED]], 7.0),
    ([["Interim Dividend - Re 0.80 Per Share", "Interim Dividend - Rs 1.50 Per Share"]],
     2.3),                                                                          # PATANJALI
    ([["Dividend - Rs 5 Per Share/Special Dividend - Rs 2 Per Share"],
      [PLAIN, "Special Dividend - Rs 2 Per Share"]], 7.0),
], ids=["together", "one after the other", "both reworded", "the same word", "one row, then two"])
def test_two_amounts_are_two_dividends(world, lists, paid):
    per_share, rows = _credited(world, lists)
    assert (round(per_share, 6), rows) == (paid, 2)


def test_a_reworded_row_that_was_passed_over_is_not_counted_as_a_credit(world):
    """The new words come on a day when another dividend is booked, so the holding is saved then.
    The special of Rs 5 listed the day after is still due: 5, 2 and 5."""
    other = "Special Dividend - Rs 2 Per Share"
    assert _credited(world, [[FINAL], [FINAL + REVISED, other],
                             [FINAL + REVISED, other, SPECIAL]]) == (12.0, 3)


def test_the_same_words_on_two_ex_dates_are_two_dividends(world):
    """A company that pays Rs 5 each quarter; the first is reworded before the second goes ex."""
    world.book(_held(qty=SHARES))
    world.listed([_row(INTERIM, ex="05-Oct-2026"), OTHER])
    world.sync(date(2026, 10, 5))
    world.listed([_row(INTERIM + REVISED, ex="05-Oct-2026"), _row(INTERIM), OTHER])
    world.sync()
    assert world.store.load().cash_deployable == CASH + 10_000.0
    assert [t.date for t in world.store.load_transactions()] == ["2026-10-05", "2026-10-23"]


# -- A bonus, a second purchase, a dividend still to come ----------------------------------

def _paid(world):
    """The rupees of each DIV row; the cash rose by their sum."""
    rows = [t.value for t in world.store.load_transactions()]
    assert world.store.load().cash_deployable == CASH + sum(rows)
    return rows


def test_new_words_after_a_bonus_are_still_the_same_dividend(world):
    """Rs 5 ex 21 Oct on 1,000 shares, then a 1:1 bonus: the 2,000 shares get nothing more."""
    bonus, ex = _row("Bonus 1:1", ex="22-Oct-2026"), "21-Oct-2026"
    world.book(_held(qty=SHARES))
    for day, rows in ((21, [_row(PLAIN, ex=ex)]), (22, [_row(INTERIM, ex=ex), bonus]),
                      (23, [_row(PLAIN + REVISED, ex=ex), bonus])):
        world.listed([*rows, OTHER])
        world.sync(date(2026, 10, day))
    assert _paid(world) == [5_000.0]
    assert world.store.load().holdings[0].adj_qty == 2_000.0


def test_shares_bought_after_the_dividend_do_not_open_it_again(world):
    """400 more bought on 26 Oct: the new words pay nothing, and a special of Rs 5 for the 23rd
    is paid on the 1,000 shares held that day."""
    world.book(_held(qty=SHARES))
    world.listed([_row(PLAIN), OTHER])
    world.sync()
    world.store.add_holding(_held(qty=400.0, price=900.0, bought="2026-10-26"))
    world.listed([_row(INTERIM), OTHER])
    world.sync(date(2026, 10, 26))
    assert _paid(world) == [5_000.0]
    world.listed([_row(INTERIM), _row(SPECIAL), OTHER])
    world.sync(date(2026, 10, 27))
    assert _paid(world) == [5_000.0, 5_000.0]


def test_a_dividend_from_before_the_buy_is_no_credit_for_an_older_purchase(world):
    """200 bought on the ex-date, 5 Oct, get no dividend; that sync books a bonus, so the holding
    is saved. Then 1,000 of 25 Sep are added: theirs is paid once, whatever the words."""
    bonus, ex = _row("Bonus 1:1"), "05-Oct-2026"
    world.book(_held(qty=200.0, bought="2026-10-05"))
    world.listed([_row(PLAIN, ex=ex), bonus, OTHER])
    world.sync()
    assert _paid(world) == [] and world.store.load().holdings[0].adj_qty == 400.0
    world.store.add_holding(_held(qty=SHARES))
    for day, words in ((26, INTERIM), (27, PLAIN), (28, INTERIM + REVISED)):
        world.listed([_row(words, ex=ex), bonus, OTHER])
        world.sync(date(2026, 10, day))
    assert _paid(world) == [5_000.0]


def test_a_dividend_still_to_come_is_no_credit(world):
    """On 5 Oct one dividend is booked and the next is already listed; NSE rewords that one before
    its ex-date. It is paid on its day, once."""
    world.book(_held(qty=SHARES))
    earlier = _row("Dividend - Rs 2 Per Share", ex="05-Oct-2026")
    world.listed([earlier, _row(PLAIN), OTHER])
    world.sync(date(2026, 10, 5))
    assert _paid(world) == [2_000.0]
    world.listed([earlier, _row(INTERIM), OTHER])
    world.sync(THURSDAY)
    assert _paid(world) == [2_000.0]
    world.sync()
    world.sync(date(2026, 10, 26))
    assert _paid(world) == [2_000.0, 5_000.0]


# -- The same holding under a new ticker ---------------------------------------------------

def test_a_renamed_holding_is_not_credited_its_old_dividends_again(world):
    """NSE lists the whole history under the new ticker (TATAMOTORS's rows are TMPV's too), and
    the holding keeps its buy date and what it was credited."""
    world.listed([_row(PLAIN), OTHER])
    world.book(_held(qty=SHARES))
    world.sync()
    book = world.store.load()
    book.holdings = [_successor_holding(
        book.holdings[0], {"kind": "rename", "effective": "2026-10-26"},
        {"ticker": "NEW", "ratio": 1.0, "cost_fraction": 1.0, "adj_qty": SHARES,
         "adj_avg_price": 1000.0, "dividends_received": 5_000.0}, "2026-10-26")]
    world.store.save(book)
    world.listed([_row(PLAIN, symbol="NEW"), OTHER])
    world.sync(date(2026, 10, 27))
    book = world.store.load()
    assert (book.cash_deployable, book.holdings[0].dividends_received) == (CASH + 5_000.0, 5_000.0)
    assert len(world.store.load_transactions()) == 1


# -- The screen, a hand sale and the log ---------------------------------------------------

def test_the_screen_and_a_hand_sale_count_a_reworded_dividend_once(world):
    """FIX-079's example: Rs 20 on 100 shares, close Rs 990, so 1,000 down and 2,000 received."""
    world.listed([DIVIDEND, OTHER])
    world.book()
    world.sync()
    world.listed([_row("Interim Dividend - Rs 20 Per Share"), OTHER])
    world.closes["EEE"] = (990.0, FRIDAY)
    assert world.shown() == (100.0, 1000.0, 990.0, 1.0)
    assert world.sell().json()["transaction"]["realized_pnl"] == 1_000.0
    assert world.rows() == [("DIV", "EEE", 0.0, 2_000.0), ("SELL", "EEE", 100.0, 99_000.0)]


def test_the_sync_says_that_a_row_was_reworded_and_a_screen_does_not(world, caplog):
    world.listed([_row(PLAIN), OTHER])
    world.book()
    world.sync()
    world.listed([_row(INTERIM), OTHER])
    with caplog.at_level("INFO"):
        ca.counted_at(world.store.load(), {"EEE": FRIDAY})
        assert "already credited" not in caplog.text
        world.sync()
    said = [r.getMessage() for r in caplog.records if "already credited" in r.getMessage()]
    assert len(said) == 1
    assert "EEE" in said[0] and "2026-10-23" in said[0] and INTERIM in said[0]
