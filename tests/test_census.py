import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

from census import count_census


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "tests" / "fixtures" / "census.json"
EXPECTED = INPUT.with_name("census.expected.json")


class CensusTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(INPUT.read_bytes())

    def test_fixture_summary_and_holding_evidence(self):
        expected = json.loads(EXPECTED.read_bytes())
        result = count_census(self.data)
        self.assertEqual({key: result[key] for key in expected}, expected)
        records = result["records"]
        self.assertEqual([r["holding"] for r in records], ["A", "B", "C", "D"])
        cases = [
            (["assistant", "smith"], "direct_till", "direct coins"),
            (["apothecary"], "listed_till", "list standard_apothecary"),
            (["merchant"], "direct_till", "direct coins"),
            (["traveler"], "unresolved_till", "list missing_list"),
        ]
        for row, (merchants, template, source) in zip(records, cases):
            holding = row["holding"]
            with self.subTest(holding=holding):
                self.assertEqual(row["merchants"], merchants)
                self.assertEqual(row["record_source"], template)
                self.assertEqual(row["cash_source"], source)
                self.assertEqual(row["configured_coins"], expected["resolved_coins"].get(holding))
                self.assertEqual(row["unresolved_reason"], "missing_list" if holding == "D" else None)
                self.assertEqual(row["evidence_type"], "synthetic")
                self.assertIsNone(row["live_coins"])
                self.assertIsNone(row["displayed_buying_power"])

    def test_input_order_does_not_change_report_or_mutate_input(self):
        original = count_census(self.data)
        self.data["merchants"].reverse()
        self.data["holdings"].reverse()
        before = deepcopy(self.data)
        self.assertEqual(count_census(self.data), original)
        self.assertEqual(self.data, before)

    def test_resolved_zero_and_reused_template(self):
        self.data["templates"]["direct_till"]["coins"] = 17
        self.data["lists"]["standard_apothecary"]["coins"] = 23
        self.data["lists"]["missing_list"] = {"coins": 0}
        self.data["holdings"].append({"id": "unused", "template": "direct_till"})
        result = count_census(self.data)
        self.assertEqual(result["resolved_coins"], {"A": 17, "B": 23, "C": 17, "D": 0})
        self.assertEqual(result["unresolved"], [])
        self.assertEqual(result["known_subtotal"], 57)
        self.assertEqual(result["complete_total"], 57)

    def test_missing_references_preserve_unknowns_and_known_subtotal(self):
        self.data["holdings"].pop(0)
        del self.data["templates"]["listed_till"]
        result = count_census(self.data)
        self.assertEqual(result["unresolved"], [
            {"holding": "A", "reason": "missing_holding"},
            {"holding": "B", "reason": "missing_template"},
            {"holding": "D", "reason": "missing_list"},
        ])
        self.assertEqual(result["known_subtotal"], 750)
        self.assertIsNone(result["complete_total"])

    def test_invalid_coin_amounts(self):
        for group, name in (("templates", "direct_till"), ("lists", "standard_apothecary")):
            for amount in (-1, 1.5, True, False, "42", None):
                data = deepcopy(self.data)
                data[group][name]["coins"] = amount
                with self.subTest(group=group, amount=amount), self.assertRaises(ValueError):
                    count_census(data)

    def test_duplicate_ids(self):
        for group in ("merchants", "holdings"):
            data = deepcopy(self.data)
            data[group].append(data[group][0].copy())
            with self.subTest(group=group), self.assertRaises(ValueError):
                count_census(data)

    def test_rejects_ambiguous_or_unsupported_sources(self):
        for source in ({"coins": 10, "list": "other"}, {"chance": 10}, {}):
            self.data["templates"]["direct_till"] = source
            with self.subTest(source=source), self.assertRaises(ValueError):
                count_census(self.data)

    def test_refuses_to_label_synthetic_input_as_live(self):
        self.data["data_kind"] = "live"
        with self.assertRaises(ValueError):
            count_census(self.data)

    def test_cli_is_repeatable_and_read_only(self):
        before = INPUT.read_bytes()
        for flags in ([], ["--json"]):
            with self.subTest(flags=flags):
                command = [sys.executable, "-B", "census.py", str(INPUT), *flags]
                first = subprocess.check_output(command, cwd=ROOT)
                self.assertEqual(subprocess.check_output(command, cwd=ROOT), first)
                self.assertEqual(INPUT.read_bytes(), before)
                if flags:
                    self.assertEqual(json.loads(first), count_census(self.data))
                else:
                    self.assertIn(b"Known subtotal", first)
                    self.assertIn(b"2000", first.replace(b",", b""))
                    self.assertIn(b"missing_list", first)
