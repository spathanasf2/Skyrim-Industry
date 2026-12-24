"""Synthetic month with recovered cash at risk on the road to the branch."""

import unittest

from logistics import dispatch, intercept
from payday import Payday


def month(arrival, lost, replacement, *, stops=(), reloads=()):
    run = Payday(theft=800, replacement_day=replacement, extra_holders=("wagon", "raiders"))
    dispatch(run.ledger, "relief", "thief", "wagon", "vault", "coin", 200, 200, arrival)
    for hour in sorted({30, 720, *stops, *reloads}):
        run.advance_to(hour)
        if hour == 30 and lost:
            intercept(run.ledger, "relief", "raid", "raiders", lost)
        if hour in reloads:
            run = Payday.from_json(run.to_json())
    return run


class MonthTests(unittest.TestCase):
    def test_wait_daily_play_and_irregular_reloads_have_identical_journals(self):
        # Save before and after the loss, at arrival, and during the recovery.
        decisions = (56, 1, 20)
        waited = month(*decisions)
        daily = month(*decisions, stops=range(24, 721, 24))
        resumed = month(*decisions, stops=(3, 26, 32, 55, 57, 80, 267, 482, 719),
                        reloads=(29, 30, 56, 468))
        for run in (daily, resumed):
            self.assertEqual(run.to_json(), waited.to_json())
            self.assertEqual(run.report(), waited.report())
        arrival = resumed.ledger.event("shipment:arrival:relief")
        self.assertEqual(arrival["hour"], 56)
        self.assertEqual(arrival["transfers"], [["wagon", "vault", "coin", 199]])

    def test_cash_deadline_and_iron_delivery_have_distinct_effects(self):
        # Day three payroll is at hour 56. Earlier iron can save the order
        # even when the crew misses that shift, leaving a smaller buffer.
        for due, lost, iron_day, first, sales, stock, cash in (
            (56,   0,   20, 3, 150, 20, 1200),
            (57,   0,   20, 4, 145, 20, 1000),
            (56,   1,   20, 4, 145, 20,  999),
            (56,   1,    3, 4, 150, 10, 1399),
            (56, 200, None, 4, 145,  0, 1200),
        ):
            with self.subTest(due=due, lost=lost, replacement=iron_day):
                run = month(due, lost, iron_day)
                book, report = run.ledger, run.report()
                self.assertEqual((report["first_paid_shift"], report["cash"]), (first, cash))
                self.assertEqual(book.inventory("wagon"), {})
                self.assertEqual((book.balance("raiders"), book.equity), (lost, 400 - lost))
                self.assertEqual(book.total(), 10400)
                self.assertEqual(book.total("iron") + 2 * book.total("sword"), 360)
                self.assertEqual(book.inventory("buyer"), {"coin": 8000 - 50 * sales, "sword": sales})
                self.assertEqual((report["backlog"], book.balance("forge", "iron")), (150 - sales, stock))
                bids = [day["bid"] for day in report["daily"]]
                self.assertEqual(bids, [20] * 19 + [15] * 11 if stock == 20 else [20] * 30)
