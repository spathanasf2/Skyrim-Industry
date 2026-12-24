"""Trace the same physical money from a bank decision to mine and forge."""

import json
import unittest

from banking import Banking
from ledger import Ledger
from town import Town, town_report


class JoinedTownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = town_report()

    def test_existing_opening_balance_and_no_duplicate_holders(self):
        run = Town()
        self.assertIs(run.ledger, run.bank.ledger)
        self.assertEqual((run.ledger.total(), run.ledger.total("log")), (10840, 8))
        self.assertEqual(run.report()["physical_iron"], 432)
        run.advance_to(6)
        r = run.report()
        self.assertEqual((r["cash"], r["mine_claim"], r["loans"], r["equity"]), (210,400,300,110))
        self.assertEqual(run.ledger.balance("mill"), 360)
        self.assertEqual(run.ledger.balance("forge"), 400)
        self.assertEqual(run.ledger.balance("player"), 400)
        self.assertEqual(run.ledger.total_claims, 0)  # Only the commercial books own the claims.
        self.assertEqual(run.ledger.balance("mine"), 0)
        with self.assertRaises(ValueError):
            run.ledger.balance("vault")

    def test_payroll_boundary_and_no_automatic_repayment(self):
        lower, upper = self.cases["cautious"], self.cases["overextended"]
        self.assertEqual((lower["first_paid_shift"], upper["first_paid_shift"]), (1, None))
        self.assertEqual((lower["buyer_swords"], upper["buyer_swords"]), (150, 10))
        self.assertEqual([r["stock"] for r in upper["daily"][:4]], [10, 0, 0, 0])
        self.assertEqual(upper["daily"][0]["shift_cash"], 399)
        self.assertEqual(upper["daily"][0]["shift_equity"], 110)
        self.assertEqual(upper["mine_claim"], 400)
        self.assertIn("lacks 1 in cash", upper["daily"][0]["notice"])
        self.assertEqual(upper["mine_wages"], 0)
        self.assertEqual(lower["mine_wages"], 3200)
        self.assertIsNone(lower["staff_due"])
        self.assertGreater(lower["daily"][4]["mine_cash"], 0)

    def test_owner_reserves_staff_cost_between_response_and_shift(self):
        for hour, shift, player in ((8, 8, 210), (9, 32, 200), (24, 32, 200), (32, 32, 200)):
            with self.subTest(hour=hour):
                run = Town(action="capital", hour=hour)
                run.advance_to(shift - 1)
                self.assertEqual(run.report()["crew_paid_days"], 0)
                run = Town.from_json(run.to_json())
                run.advance_to(shift)
                result = run.report()
                self.assertEqual(result["response"], "covered")
                self.assertEqual(result["player_cash"], player)
                self.assertEqual((result["mine_wages"], result["crew_paid_days"]), (400, 1))
                run.advance_to(shift + 10)
                self.assertEqual(run.report()["crew_paid_days"], 1)

    def test_illiquidity_from_theft_or_lending_has_same_production(self):
        debt, theft = Town(), Town(loan=0, theft=300)
        for run in (debt, theft):
            run.advance_to(96)
        a, b = debt.report(), theft.report()
        self.assertEqual(a["cash_before_payroll"], b["cash_before_payroll"])
        self.assertEqual(a["equity"] - b["equity"], 300)
        self.assertEqual(b["bandit"], 300)
        for key in ("paid", "stock", "made", "delivered", "bid", "backlog"):
            self.assertEqual([d[key] for d in a["daily"]], [d[key] for d in b["daily"]])

    def test_courier_speed_and_a_single_coin_at_payroll(self):
        slow, fast = self.cases["bridge"], self.cases["citadel"]
        self.assertEqual((slow["first_paid_shift"], fast["first_paid_shift"]), (3,2))
        self.assertEqual((slow["remittances"]["relief"]["due"], fast["remittances"]["relief"]["due"]),
                         (34,28))
        before, after = self.cases["last_coin"], self.cases["loss"]
        self.assertEqual((before["daily"][1]["shift_cash"], after["daily"][1]["shift_cash"]),
                         (400,399))
        self.assertEqual((before["buyer_swords"], after["buyer_swords"]), (150,10))
        self.assertEqual(before["banks"]["cave"]["accounts"]["caravan"], 180)
        self.assertEqual(after["banks"]["cave"]["accounts"]["caravan"], 179)
        self.assertEqual(after["bandit"], 16)
        self.assertEqual(before["remittances"]["relief"]["fee"], 5)

    def test_full_loss_respects_caravan_discount(self):
        for house, load in (("citadel", 195), ("bridge", 198)):
            with self.subTest(house=house):
                run = Town(action=house, loss=load)
                run.advance_to(24)
                report = run.report()
                self.assertEqual(report["bandit"], load)
                self.assertEqual(report["remittances"]["relief"]["credited"], 0)
                self.assertEqual(report["banks"]["cave"]["accounts"], {"mine": 400})
                self.assertEqual(Town.from_json(run.to_json()).report(), report)
                with self.assertRaises(ValueError):
                    Town(action=house, loss=load + 1)

    def test_late_recall_exposes_the_next_shortfall_and_a_repayable_advance(self):
        day_three = Town(action="recall", hour=56)
        day_three.advance_to(720)
        late, backed = self.cases["late_recall"], self.cases["backed"]
        self.assertEqual((day_three.report()["buyer_swords"], late["buyer_swords"]), (150,15))
        self.assertEqual(late["first_paid_shift"], 4)
        self.assertIn("needs 200 more", late["daily"][4]["notice"])
        self.assertEqual((backed["advanced"], backed["repaid"], backed["advance_due"]), (200,200,0))
        self.assertEqual((backed["buyer_swords"], backed["backlog"]), (145,5))
        run = Town(action="recall", hour=57, advance=True)
        run.advance_to(104)
        self.assertEqual(run.report()["advance_due"], 200)
        self.assertEqual(run.ledger.balance("player"), 200)
        run = Town.from_json(run.to_json())
        run.advance_to(108)
        self.assertEqual(run.ledger.balance("player"), 400)
        self.assertEqual(run.report()["advance_due"], 0)
        run.advance_to(720)
        self.assertEqual(run.report(), backed)
        self.assertEqual(self.cases["no_action"]["advanced"], 0)

    def test_no_advance_repayment_without_sales(self):
        run = Town(action="recall", hour=57, advance=True, halt_days=range(5,31))
        run.advance_to(720)
        result = run.report()
        self.assertEqual((result["advanced"], result["repaid"], result["advance_due"]), (200,0,200))
        self.assertEqual(result["player_cash"], 200)
        self.assertEqual(result["physical_coin"], 10840)
        self.assertEqual(result["crew_paid_days"], 5)
        self.assertEqual(result["buyer_swords"], 15)

    def test_branch_costs_and_fees_are_paid_from_real_receipts(self):
        before, after = self.cases["recall"], self.cases["service"]
        self.assertEqual((before["buyer_swords"], after["buyer_swords"]), (150,150))
        self.assertEqual((before["equity"], after["equity"]), (-160,120))
        self.assertEqual((before["claims"] - after["claims"], after["banks"]["cave"]["fees"]),
                         (280,280))
        self.assertEqual(before["cash"], after["cash"])
        book = Banking()
        before = book.to_json()
        with self.assertRaises(ValueError):
            book.decide("fee", "service", "bridge", "mine", 0)
        self.assertEqual(book.to_json(), before)
        self.assertEqual(book.decide("f", "service", "bridge", "mine", 401), "customer_short")
        self.assertEqual(book.decide("c", "service", "bridge", "mine", 40, cancel=True), "cancelled")
        for _ in range(2):
            self.assertEqual(book.decide("s", "service", "bridge", "mine", 40), "fee_paid")
            book = Banking.from_json(book.to_json())
            self.assertEqual(book.ledger.balance("mine"), 360)
            self.assertEqual(book.report()["banks"]["bridge"]["fees"], 40)

    def test_combined_freight_remittance_and_reload(self):
        run = Town(action="citadel", loan=280, hour=22, loss=1, route="owned",
                   cover=True, escort=True, war=True, expand=True, service=40)
        run.advance_to(24)
        self.assertEqual(run.report()["remittances"]["relief"]["in_transit"], 194)
        self.assertEqual(run.ledger.balance("iron_cart", "iron"), 10)
        earlier = run.to_json()
        with self.assertRaises(ValueError):
            run.raid("relief", "bad", 1)
        self.assertTrue(run.raid("iron:1", "attack", 10))
        resumed = Town.from_json(run.to_json())
        run.advance_to(720)
        for hour in [24, 28, 31, 32, 36, 105, 301, 720]:
            resumed.advance_to(hour)
            self.assertFalse(resumed.raid("iron:1", "attack", 10))
            resumed = Town.from_json(resumed.to_json())
        self.assertEqual(run.to_json(), resumed.to_json())
        self.assertEqual(run.report(), resumed.report())
        self.assertEqual(list(run.report()["remittances"]), ["relief"])
        self.assertEqual(run.report()["remittances"]["relief"]["credited"], 194)
        self.assertEqual(run.report()["raiders"]["iron"], 5)
        self.assertEqual(run.report()["bandit"], 1)
        branch = Town.from_json(earlier)
        branch.advance_to(720)
        self.assertEqual(branch.report()["raiders"], {})
        self.assertEqual(run.ledger.total(), branch.ledger.total())
        self.assertEqual(Ledger.from_json(run.ledger.to_json()).total(), 10840)

    def test_refusals_replay_and_plan_corruption(self):
        for invalid in (dict(action="not-valid"), dict(route="bogus"), dict(loan=511),
                        dict(action="citadel", loss=196), dict(loss=1), dict(cover=True),
                        dict(hour=5), dict(service=-1), dict(advance=1), dict(theft=True)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                Town(**invalid)
        run = Town(action="recall")
        run.advance_to(720)
        snapshot = json.loads(run.to_json())
        snapshot["plan"]["loan"] = 100
        with self.assertRaises(ValueError):
            Town.from_json(json.dumps(snapshot))
        fake = json.loads(run.to_json())
        fake["ledger"]["events"].pop()
        with self.assertRaises(ValueError):
            Town.from_json(json.dumps(fake))
