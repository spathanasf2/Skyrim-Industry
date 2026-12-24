"""Small controls for the separate, more expensive scenario sweep."""

import unittest

from banking import owner_run
from stress import check_months, inspect_books


class StressControls(unittest.TestCase):
    def test_books_detect_invented_money_or_missing_debt(self):
        for key in ("coin", "loan", "account", "profit"):
            row = owner_run(recovery="none")
            bank = row["banks"]["cave"]
            if key == "coin":
                row["physical_coin"] += 1
            elif key == "loan":
                bank["loans"].clear()
            elif key == "account":
                bank["accounts"].clear()
            else:
                bank["profit"] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                inspect_books(row, "corrupt fixture")

    def test_same_months_reproduce_with_fixed_seed(self):
        report = check_months(count=8)
        self.assertEqual(report["months"], 8)
        self.assertEqual(check_months(count=8), report)
