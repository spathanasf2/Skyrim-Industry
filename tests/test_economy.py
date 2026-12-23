"""Invented winning records, using selected game setting names for lookup only."""

import unittest
from struct import pack

from economy import analyze
from records import Record


def make(number, kind, name, **fields):
    data = {tag.encode(): [value] for tag, value in fields.items()}
    data[b"EDID"] = [name.encode() + b"\0"]
    return Record(f"Test.esm:{number:08X}", kind, "Test.esm", (), data)


def inventory(*rows):
    return analyze({r.key: r for r in rows})


class EconomyTests(unittest.TestCase):
    def setUp(self):
        self.ore = make(1, b"MISC", "Ore", DATA=pack("<If", 0, 0.25))
        self.tool = make(2, b"WEAP", "Tool", DATA=pack("<IfH", 53, 3.5, 11))
        self.recipe = make(3, b"COBJ", "ForgeTool", COCT=pack("<I", 1), CNTO=pack("<Ii", 1, 7),
                           CNAM=pack("<I", 2), NAM1=pack("<H", 2))

    def test_goods_and_recipe(self):
        report = inventory(self.tool, self.recipe, self.ore)
        self.assertEqual(report, inventory(self.ore, self.tool, self.recipe))
        self.assertEqual([(r["base_value"], r["weight"]) for r in report["goods"]], [(0, 0.25), (53, 3.5)])
        row, = report["recipes"]
        self.assertEqual(row["source"], "Test.esm")
        self.assertEqual(row["status"], "verified")
        self.assertEqual(row["inputs"], [{"key": self.ore.key, "count": 7}])
        self.assertEqual(row["output"], {"key": self.tool.key, "count": 2})

    def test_missing_reference_condition_and_invalid_inputs(self):
        self.recipe.fields[b"CTDA"] = [bytes(32)]
        self.assertEqual(inventory(self.recipe)["recipes"][0]["status"], "unresolved")
        records = (self.ore, self.tool, self.recipe)
        self.assertEqual(inventory(*records)["coverage"]["COBJ"]["conditional"], 1)
        for malformed in ([], [b"x"], [pack("<Ii", 1, -1)], [bytes(8)] * 2):
            with self.subTest(entries=malformed):
                self.recipe.fields[b"CNTO"] = malformed
                self.assertEqual(inventory(*records)["recipes"][0]["status"], "unresolved")

    def test_bad_values_are_unresolved(self):
        broken = make(1, b"ARMO", "Armor", DATA=pack("<If", 7, float("nan")))
        short = make(2, b"WEAP", "Blade", DATA=bytes(8))
        partial = make(3, b"GLOB", "JobsWoodValue", FNAM=b"f", FLTV=pack("<f", 3.5))
        negative = make(4, b"MISC", "Ore", DATA=pack("<if", -3, 1.0))
        result = inventory(broken, short, partial, negative)
        for row in result["goods"] + result["settings"]:
            self.assertEqual(row["status"], "unresolved")
            self.assertTrue(row["reason"])
        self.assertIsNone(result["settings"][0]["configured_value"])

    def test_winning_setting_keeps_override_source(self):
        setting = make(8, b"GMST", "idaysToRespawnVendor", DATA=pack("<i", 11))
        setting.source = "Patch.esp"
        result = inventory(setting)
        row, = result["settings"]
        self.assertEqual((row["key"], row["source"]), (setting.key, "Patch.esp"))
        self.assertEqual(row["configured_value"], 11)
        self.assertNotIn("iDaysToRespawnVendor", result["missing_settings"])

    def test_settings_are_candidates_with_distinct_units(self):
        records = [
            make(1, b"GLOB", "JobsWoodValue", FNAM=b"s", FLTV=pack("<f", 18)),
            make(2, b"GLOB", "QuestReward01Small", FNAM=b"l", FLTV=pack("<f", 77)),
            make(3, b"GLOB", "RoomCost", FNAM=b"s", FLTV=pack("<f", 12)),
            make(4, b"GMST", "iCrimeGoldStealHorse", DATA=pack("<i", 95)),
            make(5, b"GMST", "iDaysToRespawnVendor", DATA=pack("<i", 4)),
            make(6, b"GMST", "iHoursToRespawnCell", DATA=pack("<i", 72)),
            make(7, b"GMST", "iXPRewardExample", DATA=pack("<i", 20)),
        ]
        report = inventory(*records)
        self.assertEqual(report["coverage"]["GMST"]["out_of_scope"], 1)
        self.assertIn("JobsOreIronValue", report["missing_settings"])
        self.assertEqual([(r["candidate"], r["unit"], r["configured_value"]) for r in report["settings"]], [
            ("wage", "coins", 18), ("reward", "coins", 77), ("payment", "coins", 12),
            ("possible_removal", "coins", 95), ("reset", "days", 4), ("reset", "hours", 72),
        ])
