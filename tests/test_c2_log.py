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
    def test_sale_tracks_one_weapon_or_one_unit_from_an_ore_stack(self):
        for item, count in (("00013790", 1), ("00071CF3", 6)):
            before = sample("sale", "before", item=item, merchant_ref="00013487",
                            player_items=count, player_coins=10)
            after = sample("sale", "after", item=item,
                           player_items=count - 1, player_coins=11)
            result = report(before, after)
            self.assertEqual(result["coverage"]["sale"], 2)
            self.assertEqual(result["deltas"][0]["item"], item.lower())
            self.assertEqual(result["deltas"][0]["player_coins_for_one_item"], 1)
            with self.assertRaises(ValueError):
                report(before, {**after, "item": "00012EB7"})
            if count > 1:
                with self.assertRaises(ValueError):
                    report(before, {**after, "player_items": count - 2})

    def test_legacy_and_generic_sale_share_one_trial(self):
        stream = io.StringIO()
        write_template(stream)
        stream.seek(0)
        runs = [row["run"] for row in csv.DictReader(stream)]
        self.assertEqual(runs.count("sale"), 8)
        self.assertNotIn("gem_sale", runs)
        first = sample("gem_sale", "before", player_items=1)
        self.assertEqual(report(first), report({**first, "run": "sale"}))
        with self.assertRaises(ValueError):
            report(first, {**first, "run": "sale"})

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
        self.assertEqual([row["difference"] for row in result["display_checks"]], [0, 0])
        changes = result["deltas"][0]["changes"]
        self.assertEqual(changes["displayed_buying_power"], -13)
        self.assertEqual(changes["player_coins"], 13)
        self.assertEqual(changes["net_coins"], 0)
        self.assertEqual(changes["net_items"], 0)

    def test_one_complete_reading_can_check_display_without_inferring_a_transfer(self):
        before = sample("sale", "before", displayed_buying_power=93, player_coins=10)
        after = sample("sale", "after", displayed_buying_power=80, player_coins=23,
                       purse_coins=0, chest_coins=82)
        result = report(before, after)
        self.assertEqual(result["display_checks"], [
            {"run": "sale", "phase": "after", "hours": 0, "purse_plus_chest": 82,
             "displayed_buying_power": 80, "difference": -2}])
        self.assertIsNone(result["deltas"][0]["changes"]["net_coins"])
        for field in ("purse_coins", "chest_coins", "displayed_buying_power"):
            self.assertEqual(report(before, {**after, field: ""})["display_checks"], [])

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

    def test_disjoint_readings_do_not_create_empty_comparisons(self):
        before = sample("gem_sale", "before", player_coins=0)
        after = sample("gem_sale", "after", displayed_buying_power=10)
        result = report(before, after)
        self.assertEqual(result["observed_rows"], 2)
        self.assertEqual(result["deltas"], [])
        daily = [sample("control", "daily", h, chest_coins=0) for h in (0, 24)]
        daily += [sample("trading", "daily", h, player_coins=0) for h in (0, 24)]
        result = report(*daily)
        self.assertEqual(len(result["deltas"]), 2)
        self.assertEqual(result["trading_minus_control_since_day_zero"], [])

    def test_one_item_signals_keep_trade_ids_and_leave_payer_unknown(self):
        sale = sample("gem_sale", "before", player_coins=0, player_items=1,
                      merchant_ref="0xBA21", item="0000bcde")
        buy = sample("purchase", "before", player_coins=12, player_items=0,
                     merchant_ref="0000BA21", item="ABCD")
        result = report(sale, sample("gem_sale", "after", player_coins=9, player_items=0),
                        buy, sample("purchase", "after", player_coins=0, player_items=1))
        self.assertEqual([(d["item"], d["player_coins_for_one_item"]) for d in result["deltas"]],
                         [("0000bcde", 9), ("0000abcd", 12)])
        for delta in result["deltas"]:
            self.assertIsNone(delta["changes"]["net_coins"])
            self.assertIsNone(delta["changes"]["purse_coins"])

    def test_incomplete_or_bulk_readings_do_not_imply_a_price(self):
        before = sample("purchase", "before", player_coins=10, player_items=0,
                        merchant_ref="TestVendor", item="TestRing")
        after = sample("purchase", "after", player_coins=0, player_items=1)
        for change in ({"player_coins": ""}, {"player_items": ""}, {"player_items": 2}):
            with self.subTest(change=change):
                delta = report(before, {**after, **change})["deltas"][0]
                self.assertIsNone(delta["player_coins_for_one_item"])
        for key in ("item", "merchant_ref"):
            later = sample("purchase", "before_open", 24, "purchase", "p24",
                           item="TestRing", merchant_ref="TestVendor", chest_coins=21)
            delta = report({**before, key: ""}, after, later)["deltas"][0]
            self.assertIsNone(delta["player_coins_for_one_item"])

    def test_a_completed_trade_cannot_have_unchanged_player_counts(self):
        for run in ("gem_sale", "purchase"):
            for field in ("player_coins", "player_items"):
                with self.subTest(run=run, field=field), self.assertRaises(ValueError):
                    report(sample(run, "before", **{field: 0}), sample(run, "after", **{field: 0}))

    def test_reference_aliases_cannot_double_count_holdings(self):
        for merchant, chest in (("0000AB21", "0xab21"), ("14", "abc"), ("ab1", "player"),
                                ("0", "ab2")):
            with self.subTest(merchant=merchant, chest=chest), self.assertRaises(ValueError):
                report(sample("untouched", "before", merchant_ref=merchant, chest_ref=chest))

    def test_revisits_compare_to_action_and_separate_opening_effect(self):
        after = sample("untouched", "after", chest_coins=10)
        first = sample("untouched", "before_open", 24, "untouched", "u24", chest_coins=11)
        opened = sample("untouched", "after_open", 24, "untouched", "u24", chest_coins=15)
        later = sample("untouched", "after_open", 48, "untouched", "u48", chest_coins=12)
        deltas = report(after, first, opened, later)["deltas"]
        self.assertEqual([d["changes"]["chest_coins"] for d in deltas], [1, 5, 4, 2])
        self.assertEqual(deltas[2]["from"], "before_open")

    def test_shop_offer_stays_separate_from_inventory_and_legacy_logs(self):
        base = sample("purchase", "after", player_coins=20, displayed_buying_power=50,
                      purse_items=1, chest_items=0)
        visit = sample("purchase", "after_open", 24, "purchase", "p24",
                       displayed_buying_power=50, displayed_items=1)
        result = report(base, visit)
        self.assertEqual(result["readings"]["displayed_items"], 1)
        delta = result["deltas"][0]["changes"]
        self.assertEqual(delta["displayed_buying_power"], 0)
        self.assertIsNone(delta["displayed_items"])
        self.assertIsNone(delta["net_items"])
        base.update(player_items=1, displayed_items=0)
        visit.update(player_items=1, purse_items=1, chest_items=0)
        delta = report(base, visit)["deltas"][0]["changes"]
        self.assertEqual((delta["displayed_items"], delta["net_items"]), (1, 0))
        stream = io.StringIO()
        writer = csv.DictWriter(stream, [k for k in HEADER if k != "displayed_items"])
        writer.writeheader()
        del base["displayed_items"]
        writer.writerow(base)
        stream.seek(0)
        self.assertEqual(check(stream), report(base))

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
