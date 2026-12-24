"""Independent failure controls for the synthetic joined-month checks."""

import unittest

from town import Town
from town_sweep import inspect_month, scenarios


class TownSweepTests(unittest.TestCase):
    def test_both_routes_include_total_loss_and_exact_arrival(self):
        for bank, load in (("citadel", 195), ("bridge", 198)):
            options = next(o for o in scenarios() if o["action"] == bank and o["loss"] == load)
            run = Town(**options)
            run.advance_to(720)
            result = run.report()
            inspect_month(run.ledger, result, options)
            self.assertEqual(result["bandit"], load)
            self.assertEqual(result["remittances"]["relief"]["credited"], 0)
            result["remittances"]["relief"]["credited"] += 1
            with self.assertRaisesRegex(ValueError, "relief claim"):
                inspect_month(run.ledger, result, options)

    def test_rejects_corrupt_balances_and_orders(self):
        options = dict(logs=8, action="recall", hour=57, advance=True)
        run = Town(**options)
        run.advance_to(720)
        inspect_month(run.ledger, run.report(), options)
        for field in ("physical_coin", "physical_iron", "board_equivalents", "mine_claim",
                      "repaid", "mine_wages", "backlog", "imports"):
            row = run.report()
            row[field] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                inspect_month(run.ledger, row, options)
        row = run.report()
        row["banks"]["cave"]["accounts"]["mine"] += 1
        with self.assertRaisesRegex(ValueError, "cave"):
            inspect_month(run.ledger, row, options)

    def test_end_totals_do_not_mask_early_repayment_or_lost_orders(self):
        options = dict(logs=8, action="recall", hour=57, advance=True, halt_days=[5])
        run = Town(**options)
        run.advance_to(720)
        row = run.report()
        self.assertEqual((row["daily"][4]["advance_due"], row["advance_due"]), (200, 0))
        inspect_month(run.ledger, row, options)
        for field in ("advance_due", "backlog"):
            row = run.report()
            row["daily"][4][field] -= 1
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "day 5"):
                inspect_month(run.ledger, row, options)
