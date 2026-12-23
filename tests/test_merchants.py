"""Synthetic winning records and placement versions. No installed files required."""

import unittest
from struct import pack
from unittest.mock import patch

from merchants import GOLD, MISC, analyze
from records import Record, placements


SHOP = "Skyrim.esm:00000100"
CART = "Skyrim.esm:00000200"
SAMPLE = {SHOP: ("Shop", MISC, 30), CART: ("Cart", GOLD, 50)}


def record(key, kind, name="", **fields):
    data = {k.encode(): v for k, v in fields.items()}
    if name:
        data[b"EDID"] = [name.encode() + b"\0"]
    return Record(key, kind, "Skyrim.esm", (), data)


def placed(key, base):
    return record(key, b"REFR", NAME=[pack("<I", base)])


def faction(key, link):
    return record(key, b"FACT", VENC=[pack("<I", link)])


@patch("merchants.SAMPLE", SAMPLE)
class MerchantTests(unittest.TestCase):
    def setUp(self):
        # The winning list refers back to Gold001 via its second master.
        listing = record(MISC, b"LVLI", "VendorGoldMisc", LVLF=[b"\3"], LLCT=[b"\1"],
                         LVLD=[b"\0"], LVLO=[pack("<h2xIh2x", 1, 0x0100000F, 34)])
        listing.source = "Prices.esp"
        listing.masters = ("Other.esm", "Skyrim.esm")
        fixtures = [
            listing, record(GOLD, b"MISC", "Gold001"),
            record("Skyrim.esm:00000009", b"LVLI", "PerkInvestorExample"),
            record(SHOP, b"CONT", "Shop", COCT=[pack("<I", 2)],
                   CNTO=[pack("<Ii", 9, 20), pack("<Ii", 0x72AE7, 1)]),
            record(CART, b"CONT", "Cart", COCT=[pack("<I", 1)], CNTO=[pack("<Ii", 15, 52)]),
            faction("A", 1), faction("B", 1), faction("C", 2), faction("D", 3),
        ]
        self.records = {r.key: r for r in fixtures}
        self.refs = [placed("Skyrim.esm:00000001", 0x100), placed("Skyrim.esm:00000002", 0x200)]

    def report(self):
        return analyze(self.records, placements(self.refs, SAMPLE))

    def test_shared_inventory_and_distinct_copy(self):
        self.refs.append(placed("Skyrim.esm:00000003", 0x200))
        report = self.report()
        summary = report["summary"]
        self.assertEqual(summary["template_total"], 86)
        self.assertEqual(summary["placement_total"], 138)
        self.assertEqual(summary["faction_links"], 4)
        shop, cart = report["templates"]
        self.assertEqual(cart["placed_keys"], [r.key for r in self.refs[1:]])
        self.assertEqual(shop["cash_path"][0]["source"], "Prices.esp")
        self.assertEqual(shop["conditional_candidates"][0]["count"], 20)
        self.assertEqual(shop["configured_coins"], 34)
        self.assertEqual(shop["public_coins"], 30)
        self.assertIsNone(report["placements"][0]["live_coins"])
        self.assertIsNone(report["placements"][0]["displayed_buying_power"])

    def test_variable_list_is_not_fixed_gold(self):
        self.records[MISC].fields[b"LVLD"] = [b"\x32"]
        report = self.report()
        self.assertEqual(report["templates"][0]["status"], "variable")
        self.assertEqual(report["summary"]["template_known_subtotal"], 52)
        self.assertIsNone(report["summary"]["template_total"])
        self.assertIsNone(report["summary"]["placement_total"])

    def test_missing_currency(self):
        del self.records[GOLD]
        self.assertEqual(self.report()["summary"]["unresolved"], 2)

    def test_multiple_or_malformed_entries_are_unknown(self):
        fields = self.records[SHOP].fields
        for extra in (b"?", pack("<Ii", 15, 8), pack("<Ii", 0x72AE7, 1)):
            with self.subTest(extra=extra):
                fields[b"CNTO"][0] = extra
                report = self.report()
                self.assertEqual(report["summary"]["unresolved"], 1)
                self.assertIsNone(report["templates"][0]["configured_coins"])
                self.assertIsNone(report["summary"]["template_total"])

    def test_replacement_then_deletion_removes_old_assignment(self):
        replacement = placed(self.refs[0].key, 0x200)
        self.refs.append(replacement)
        report = self.report()
        self.assertEqual(report["templates"][0]["placed_keys"], [])
        self.assertEqual(report["summary"]["placement_known_subtotal"], 104)
        self.assertIsNone(report["summary"]["placement_total"])
        self.refs.append(Record(replacement.key, b"REFR", "Removal.esp", (), {}, 0x20))
        self.assertEqual(self.report()["summary"]["placement_known_subtotal"], 52)

    def test_unlinked_and_initially_disabled_placements(self):
        self.refs[0].flags = 0x800
        del self.records["C"]
        report = self.report()
        self.assertEqual([p["status"] for p in report["placements"]], ["variable", "unresolved"])
        self.assertIsNone(report["summary"]["placement_total"])
        self.assertEqual(report["summary"]["template_total"], 86)
