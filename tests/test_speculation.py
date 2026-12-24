"""One synthetic uncontracted load on different sale dates."""

import json
import unittest

from speculation import Speculation, speculation_report


class SpeculationTests(unittest.TestCase):
    def test_holding_can_help_or_backfire(self):
        cases = speculation_report()
        self.assertEqual(json.loads(json.dumps(cases)), speculation_report())
        for case, stock, bid, profit in (("arrival", 20, 15, -5), ("hold", 0, 20, 45),
                                         ("first_close", 10, 20, 45), ("outcompeted", 20, 15, -5)):
            row = cases[case]
            self.assertEqual((row["quote"]["stock"], row["quote"]["bid"], row["player_profit"]),
                             (stock, bid, profit))
            self.assertEqual((row["physical_coin"], row["physical_iron"]), (11200, 400))

    def test_purchase_cannot_anticipate_a_competing_delivery(self):
        clear = Speculation()
        contested = Speculation(replacement_day=2)
        for run in (clear, contested):
            run.advance_to(35)
            self.assertEqual(run.ledger.inventory("spot_stall"), {"iron": 10})
            self.assertEqual(run.ledger.balance("player"), 245)
            self.assertIsNone(run.report()["quote"])
            self.assertEqual(run.report()["escrow"], 0)
        self.assertEqual(clear.ledger.to_json(), contested.ledger.to_json())
        contested.advance_to(42)
        self.assertEqual(contested.ledger.inventory("courier"), {"coin": 400})
        self.assertEqual(contested.ledger.balance("return_cart"), 150)
        self.assertEqual(contested.ledger.balance("player"), 245)

    def test_full_forge_declines_and_low_cash_caps_sale(self):
        full = Speculation(theft=0, sale_hour=14)
        full.advance_to(24)
        self.assertEqual((full.report()["unsold"], full.report()["imports"]), (10, 0))
        self.assertNotIn("spot-return", full.ledger.shipments)
        poor = Speculation(sale_hour=14)
        poor.ledger.post("expense", "expense", [("forge", "crew", "coin", 356)])
        poor.advance_to(14)
        self.assertEqual((poor.report()["unsold"], poor.report()["imports"]), (8, 2))
        self.assertEqual((poor.ledger.balance("forge"), poor.ledger.balance("return_cart")), (14, 30))

    def test_replay_loss_in_transit_while_holding_and_on_return(self):
        run = Speculation()
        run.advance_to(12)
        early = run.to_json()
        run.raid("spot", "pass", 2)
        run.advance_to(24)
        held = run.to_json()
        run.advance_to(42)
        self.assertEqual(run.report()["imports"], 8)
        run.raid("spot-return", "bridge", 10)
        run = Speculation.from_json(run.to_json())
        run.advance_to(48)
        self.assertFalse(run.raid("spot-return", "bridge", 10))
        self.assertEqual(run.report()["player_profit"], -5)
        self.assertEqual(run.report()["raiders"], {"iron": 2, "coin": 10})
        branch = Speculation.from_json(held)
        branch.advance_to(42)
        branch.raid("spot-return", "bridge", 10)
        branch.advance_to(48)
        branch.advance_to(48)
        self.assertEqual(run.to_json(), branch.to_json())
        safe = Speculation.from_json(early)
        safe.advance_to(48)
        self.assertEqual(safe.report()["player_profit"], 45)

    def test_no_early_sales_or_unfunded_purchases(self):
        for options in (dict(sale_hour=13), dict(sale_hour=True), dict(sale_hour=715),
                        dict(mode="wagon"), dict(mine_stock=9), dict(purse=154)):
            with self.subTest(options=options), self.assertRaises(ValueError):
                Speculation(**options)
