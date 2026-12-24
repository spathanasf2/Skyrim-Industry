"""Invented merchant visits and observer readings. No local logs or game required."""

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

import c2_log
from c2_report import render, report
from tests.test_c2_log import sample


def log(*rows, header=c2_log.HEADER):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, header)
    writer.writeheader()
    writer.writerows(rows)
    stream.seek(0)
    return stream


class ReportTests(unittest.TestCase):
    def test_blank_schedule_and_notes(self):
        stream = io.StringIO()
        c2_log.write_template(stream)
        stream.seek(0)
        blank = report(stream)
        self.assertEqual(blank, report(log(sample("sale", "before", notes="only a note"))))
        self.assertIn("0/86 rows", render(blank))
        self.assertIsNone(blank["trials"]["purchase"]["visits"][-1]["through_open"])

    def test_comparisons_keep_distinct_intervals_and_holdings(self):
        rows = [
            sample("untouched", "after", displayed_buying_power=91),
            sample("purchase", "after", displayed_buying_power=80, purse_items=1),
            sample("purchase", "after_open", 24, "purchase", "a", displayed_buying_power=85),
            sample("purchase", "before_open", 48, "purchase", "b", displayed_buying_power=79,
                   player_items=1, purse_items=1, chest_items=0, displayed_items=1),
            sample("purchase", "after_open", 48, "purchase", "b", displayed_buying_power=76,
                   player_items=1, purse_items=1, chest_items=0, displayed_items=0),
        ]
        result = report(log(*rows))
        self.assertEqual(result, report(log(*reversed(rows))))
        early, later, missing = result["trials"]["purchase"]["visits"]
        self.assertEqual(early["through_open"]["displayed_buying_power"], 5)
        self.assertIsNone(early["across_open"])
        self.assertEqual([later[k]["displayed_buying_power"]
                          for k in ("to_entry", "through_open", "across_open")], [-1, -4, -3])
        self.assertIsNone(later["through_open"]["displayed_items"])
        self.assertIsNone(later["through_open"]["net_items"])
        self.assertEqual(later["across_open"]["displayed_items"], -1)
        self.assertEqual(later["across_open"]["net_items"], 0)
        self.assertIsNone(missing["after_open"])

    def test_legacy_input_and_private_labels(self):
        before = sample("gem_sale", "before", player_coins=9, item="PrivateItem",
                        merchant_ref="PrivateActor", notes="PrivateName")
        after = sample("gem_sale", "after", player_coins=10)
        result = report(log(before, after, header=c2_log.LEGACY_HEADER))
        self.assertIsNone(result["trials"]["sale"]["after"]["displayed_items"])
        self.assertNotIn("private", (json.dumps(result) + render(result)).lower())
        with self.assertRaises(ValueError):
            report(log(after, dict(before, player_coins=11)))

    def test_entry_does_not_fill_a_missing_live_endpoint(self):
        base = sample("purchase", "after", branch="Save5", displayed_buying_power=105,
                      merchant_ref="00013487", chest_ref="00078C0B", item="0001397E")
        post = sample("purchase", "after_open", 48, "Save5", "visit", displayed_buying_power=97)
        changes = {name: {"0000000F": 0, "0001397E": 0} for name in ("player", "purse", "chest")}
        row = dict(slot="Autosave1", elapsed_game_hours=48.25, adjustment_differences=changes)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "entry.jsonl"

            def check(*records, baseline="Save5"):
                lines = [dict(mode="watch", baseline=baseline), *records]
                path.write_text("\n".join(map(json.dumps, lines)), encoding="utf-16")
                return report(log(base, post), ("purchase", 48, path))

            result = check(row)
            self.assertEqual(result["observed_rows"], 2)
            self.assertIsNone(result["trials"]["purchase"]["visits"][1]["across_open"])
            entry = result["entry"]
            self.assertEqual(entry["budget_change_minus_merchant_change"], -8)
            self.assertIsNone(entry["saved_changes_across_open"])
            self.assertNotIn("Autosave1", json.dumps(result))
            self.assertIn("Different endpoints", render(result))
            for key in ("item", "merchant_ref", "chest_ref"):
                with self.assertRaises(ValueError):
                    report(log(dict(base, **{key: ""}), post), ("purchase", 48, path))
            with self.assertRaises(ValueError):
                report(log(dict(base, branch_id="Save4"), dict(post, source_save="Save4")),
                       ("purchase", 48, path))
            for hours in (24.25, 72, float("nan"), True):
                with self.subTest(hours=hours), self.assertRaises(ValueError):
                    check(dict(row, elapsed_game_hours=hours))
            with self.assertRaises(ValueError):
                check(row, row)
            with self.assertRaises(ValueError):
                check(row, baseline="Save4")
            with self.assertRaises(ValueError):
                check(dict(row, status="unverified"))
            changes["purse"] = None
            self.assertIsNone(check(row)["entry"]["budget_change_minus_merchant_change"])
