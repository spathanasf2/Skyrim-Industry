"""One synthetic uncontracted load on different sale dates."""

import json
import unittest

from logistics import dispatch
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
        self.assertEqual(poor.report()["spot_status"], "partial sale")
        self.assertEqual((poor.ledger.balance("forge"), poor.ledger.balance("return_cart")), (14, 30))

    def test_unsold_iron_and_total_loss_stay_distinct_to_month_end(self):
        for lost, status, held in ((0, "forge full", 10), (4, "forge full", 6),
                                   (10, "cargo lost", 0)):
            with self.subTest(lost=lost):
                run = Speculation(theft=0, sale_hour=14)
                run.advance_to(13)
                self.assertEqual(run.report()["spot_status"], "in transit")
                if lost:
                    run.raid("spot", "pass", lost)
                run.advance_to(14)
                run = Speculation.from_json(run.to_json())
                run.advance_to(720)
                r = run.report()
                self.assertEqual((r["spot_status"], r["unsold"]), (status, held))
                self.assertEqual(r["market_holdings"]["spot_stall"].get("iron", 0), held)
                self.assertEqual(r["raiders"].get("iron", 0) + held, 10)
                self.assertEqual((r["physical_coin"], r["physical_iron"]), (11200, 400))
                self.assertEqual((r["imports"], r["player_profit"]), (0, -155))
                self.assertNotIn("spot-return", run.ledger.shipments)

    def test_last_sale_cash_returns_at_exact_cutoff_or_remains_with_raiders(self):
        run = Speculation(sale_hour=714)
        run.advance_to(713)
        self.assertEqual(run.report()["spot_status"], "awaiting offer")
        run.advance_to(719)
        self.assertEqual(run.report()["returning_coin"], 200)
        saved = run.to_json()
        for loss in (0, 1, 199, 200):
            with self.subTest(loss=loss):
                branch = Speculation.from_json(saved)
                if loss:
                    branch.raid("spot-return", "last_hour", loss)
                branch = Speculation.from_json(branch.to_json())
                branch.advance_to(720)
                r = branch.report()
                self.assertEqual((r["spot_status"], r["returning_coin"]), ("sold", 0))
                self.assertEqual(r["player_profit"] + r["raiders"].get("coin", 0), 45)
                self.assertEqual((r["physical_coin"], r["physical_iron"]), (11200, 400))
                final = branch.to_json()
                with self.assertRaises(ValueError):
                    branch.raid("spot-return", "late", 1)
                branch.advance_to(720)
                self.assertEqual(branch.to_json(), final)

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

    def test_no_day_passes_after_a_sale_that_failed(self):
        """Otherwise the month goes on with the cargo sold and its coin stranded at the stall."""
        run = Speculation()
        run.advance_to(24)
        dispatch(run.ledger, "spot-return", "buyer", "return_cart", "mine", "coin", 1, 200, 1)  # The name is taken
        with self.assertRaises(ValueError):
            run.advance_to(48)
        for hour in (42, 48, 720):
            with self.assertRaisesRegex(ValueError, "work due at hour 42 failed"):
                run.advance_to(hour)

    def test_no_early_sales_or_unfunded_purchases(self):
        for options in (dict(sale_hour=13), dict(sale_hour=True), dict(sale_hour=715),
                        dict(mode="wagon"), dict(mine_stock=9), dict(purse=154)):
            with self.subTest(options=options), self.assertRaises(ValueError):
                Speculation(**options)
