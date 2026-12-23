"""Synthetic manual readings only. No game or save needed."""

import csv
import io
import unittest

from c2_log import HEADER, check, write_template


def sample(run, phase, hours=0, source="clean", branch=None, **values):
    return dict(run=run, phase=phase, hours=hours, source_save=source,
                branch_id=branch or run, **values)


def report(*rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, HEADER)
    writer.writeheader()
    writer.writerows(rows)
    stream.seek(0)
    return check(stream)


class LogTests(unittest.TestCase):
    def test_blank_template_and_notes_are_not_observations(self):
        stream = io.StringIO()
        write_template(stream)
        stream.seek(0)
        result = check(stream)
        self.assertEqual(result["planned_rows"], 3 * 8 + 2 * 31)
        self.assertEqual(result["observed_rows"], 0)
        self.assertEqual(result["deltas"], [])
        self.assertEqual(result["trading_minus_control_since_day_zero"], [])
        note = sample("untouched", "before", level=10, notes="test, only")
        self.assertEqual(report(note)["observed_rows"], 0)

    def test_sale_balances_without_double_counting_display(self):
        before = sample("gem_sale", "before", player_coins=7, purse_coins=4, chest_coins=90,
                        displayed_buying_power=94, player_items=1, purse_items=0, chest_items=2)
        after = sample("gem_sale", "after", player_coins=20, purse_coins=4, chest_coins=77,
                       displayed_buying_power=81, player_items=0, purse_items=0, chest_items=3)
        result = report(before, after)
        self.assertEqual(result, report(after, before))
        changes = result["deltas"][0]["changes"]
        self.assertEqual(changes["displayed_buying_power"], -13)
        self.assertEqual(changes["player_coins"], 13)
        self.assertEqual(changes["net_coins"], 0)
        self.assertEqual(changes["net_items"], 0)

    def test_zero_unknown_and_unmatched_changes_are_distinct(self):
        before = sample("purchase", "before", player_coins=10, chest_coins=0, purse_coins=0)
        after = sample("purchase", "after", player_coins=0, chest_coins=8, purse_coins=0,
                       chest_items=0)
        result = report(before, after)
        self.assertEqual(result["readings"]["chest_items"], 1)
        changes = result["deltas"][0]["changes"]
        self.assertEqual(changes["net_coins"], -2)
        self.assertEqual(changes["purse_coins"], 0)
        self.assertIsNone(changes["chest_items"])
        self.assertIsNone(changes["net_items"])

    def test_revisits_compare_to_action_and_separate_opening_effect(self):
        after = sample("untouched", "after", chest_coins=10)
        first = sample("untouched", "before_open", 24, "untouched", "u24", chest_coins=11)
        opened = sample("untouched", "after_open", 24, "untouched", "u24", chest_coins=15)
        later = sample("untouched", "after_open", 48, "untouched", "u48", chest_coins=12)
        deltas = report(after, first, opened, later)["deltas"]
        self.assertEqual([d["changes"]["chest_coins"] for d in deltas], [1, 5, 4, 2])
        self.assertEqual(deltas[2]["from"], "before_open")

    def test_chained_or_repeated_first_visit_is_invalid(self):
        first = sample("gem_sale", "after_open", 24, "post", "s24", player_items=0)
        for hours, source, branch in ((48, "s24", "s48"), (72, "post", "s24"),
                                      (25, "post", "s25"), (24, "post", "s24")):
            with self.subTest(hours=hours), self.assertRaises(ValueError):
                report(first, sample("gem_sale", "after_open", hours, source, branch, player_items=0))

    def test_bad_trade_direction_and_counts(self):
        for run, after in (("gem_sale", 4), ("purchase", 6), ("gem_sale", "-2"),
                           ("purchase", "3.4"), ("gem_sale", "unknown")):
            with self.subTest(run=run, after=after), self.assertRaises(ValueError):
                report(sample(run, "before", player_coins=5), sample(run, "after", player_coins=after))

    def test_setup_and_branch_identity_checks(self):
        first = sample("untouched", "before", merchant_ref="A", item="stone", chest_coins=10)
        for change in ({"branch_id": ""}, {"source_save": "other"}, {"merchant_ref": "B"},
                       {"chest_ref": "A"}, {"item": "ring"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                report(first, {**first, "phase": "after", **change})

    def test_day_thirty_compares_changes_from_each_day_zero(self):
        control = [sample("control", "daily", h, chest_coins=n) for h, n in [(0, 10), (720, 12)]]
        trade = [sample("trading", "daily", h, chest_coins=n) for h, n in [(0, 20), (720, 27)]]
        key = "trading_minus_control_since_day_zero"
        self.assertEqual(report(*control, trade[1])[key], [])
        comparison = report(*control, *trade)[key]
        self.assertEqual(len(comparison), 1)
        self.assertEqual(comparison[0]["day"], 30)
        self.assertEqual(comparison[0]["changes"]["chest_coins"], 5)
        self.assertIsNone(comparison[0]["changes"]["player_coins"])
