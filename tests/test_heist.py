"""Synthetic player decisions on the same clock and balance sheet as payroll."""

import unittest

from heist import setup_heist, start_heist, take_load
from logistics import intercept
from payday import Payday


class HeistTests(unittest.TestCase):
    def test_guard_change_and_the_last_possible_departure(self):
        run = start_heist()
        for hour in (0, 5, 25):
            run.advance_to(hour)
            before = run.to_json()
            with self.assertRaisesRegex(ValueError, "guard"):
                take_load(run, "late", 800, wagon=True)
            self.assertEqual(run.to_json(), before)
        run = start_heist()
        run.advance_to(4)
        trip = take_load(run, "late", 400)
        self.assertEqual(trip.ledger.balance("pack"), 400)
        trip.advance_to(6)
        self.assertEqual(trip.ledger.balance("stash"), 400)

    def test_finite_capacity_busy_carrier_and_repeated_departure(self):
        run = start_heist()
        run.advance_to(1)
        for coins, wagon in [(401, False), (801, True), (10, True), (True, False)]:
            with self.subTest(coins=coins), self.assertRaises(ValueError):
                take_load(run, "bad", coins, wagon=wagon)
        first = take_load(run, "first", 400)
        self.assertEqual(run.ledger.balance("vault"), 1200)
        with self.assertRaisesRegex(ValueError, "travelling"):
            take_load(first, "second", 400, wagon=True)
        first.advance_to(3)
        second = take_load(first, "second", 400)
        second.advance_to(5)
        self.assertEqual(second.ledger.balance("stash"), 800)
        self.assertEqual(take_load(second, "first", 400).to_json(), second.to_json())
        with self.assertRaises(ValueError):
            take_load(second, "first", 399)

    def test_blocked_departure_cannot_collect_a_fee_or_empty_the_vault(self):
        run = start_heist()
        run.advance_to(1)
        run.ledger.post("occupied", "transfer", [("courier", "wagon", "iron", 1)])
        before = run.to_json()
        with self.assertRaises(ValueError):
            take_load(run, "haul", 800, wagon=True)
        self.assertEqual(run.to_json(), before)

    def test_reloading_before_and_after_interception_preserves_fee_and_cargo(self):
        run = setup_heist(wagon=True)
        early = run.to_json()
        self.assertEqual(take_load(run, "haul", 800, wagon=True).to_json(), early)
        run.advance_to(4)
        self.assertTrue(intercept(run.ledger, "haul", "raid", "bandit", 200))
        run = Payday.from_json(run.to_json())
        book = run.ledger
        self.assertEqual([book.balance(k) for k in ("vault", "bay", "driver", "wagon", "bandit")],
                         [400, 0, 10, 590, 200])
        run.advance_to(7)
        self.assertFalse(intercept(book, "haul", "raid", "bandit", 200))
        self.assertEqual((book.balance("wagon"), book.balance("stash")), (0, 590))
        alternate = Payday.from_json(early)
        alternate.advance_to(7)
        self.assertEqual(alternate.ledger.balance("stash"), 790)
        self.assertEqual(alternate.ledger.total(), book.total())

    def test_payroll_depends_on_vault_cash_for_both_transport_modes(self):
        for loads, cash, shift, backlog in [(1, 800, 1, 0), (2, 400, 4, 5)]:
            foot = setup_heist(loads)
            wagon = setup_heist(loads, wagon=True)
            departures = [e["hour"] for e in foot.ledger.events if e["kind"] == "shipment_load"]
            self.assertEqual(departures, [1, 3][:loads])
            for run in (foot, wagon):
                self.assertLess(run.ledger.hour, 8)
                self.assertEqual((run.ledger.balance("vault"), run.ledger.claim("mine")), (cash, 2000))
                run.advance_to(96)
                result = run.report()
                self.assertEqual((result["first_paid_shift"], result["backlog"]), (shift, backlog))
                self.assertEqual(result["physical_coin"], start_heist().ledger.total())
            self.assertEqual(foot.report(), wagon.report())
            self.assertEqual(foot.ledger.balance("stash") - wagon.ledger.balance("stash"), 10)

    def test_bad_plans(self):
        for loads, wagon in [(0, False), (3, True), (1.5, False), (True, True), (1, 1)]:
            with self.subTest(loads=loads, wagon=wagon), self.assertRaises(ValueError):
                setup_heist(loads, wagon=wagon)
