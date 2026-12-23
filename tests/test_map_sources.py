"""Exercise the whole profile reader with invented files in a temporary checkout subdirectory."""

import json
import subprocess
import sys
import unittest
import zlib
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from map_sources import scan
from records import COMPRESSED, CORE, DELETED, fields, profile, winning_records
from tests.test_compare_merchants import field


ROOT = Path(__file__).resolve().parents[1]


def record(kind, form, body=b"", flags=0):
    if flags & COMPRESSED:
        body = pack("<I", len(body)) + zlib.compress(body)
    return pack("<4sIII8x", kind, len(body), flags, form) + body


def group(label, body, group_type=0):
    return pack("<4sI4sI8x", b"GRUP", 24 + len(body), label, group_type) + body


def plugin(*groups, masters=()):
    header = b"".join(field(b"MAST", name.encode() + b"\0") for name in masters)
    return record(b"TES4", 0, header) + b"".join(groups)


def chest(quantity):
    body = (field(b"EDID", b"TreasRuinsUrnExample\0") + field(b"COCT", pack("<I", 1))
            + field(b"CNTO", pack("<Ii", 15, quantity)))
    return group(b"CONT", record(b"CONT", 21, body, COMPRESSED))


class ProfileTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(dir=ROOT)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.data = self.root / "Data"
        self.data.mkdir()
        self.order = self.root / "order.txt"
        self.order.write_text("Skyrim.esm\nPatch.esp\n", encoding="utf-8")
        currency = field(b"EDID", b"Gold001\0") + field(b"DATA", pack("<if", 1, 0))
        self.gold = group(b"MISC", record(b"MISC", 15, currency))
        ref = record(b"REFR", 30, field(b"NAME", pack("<I", 21)))
        nested = group(b"WRLD", group(bytes(4), ref, 1))
        self.master = self.data / "Skyrim.esm"
        self.master.write_bytes(plugin(self.gold, chest(4), nested))
        self.patch = self.data / "Patch.esp"
        self.patch.write_bytes(plugin(chest(7), masters=["skyrim.esm"]))

    def test_complete_cli_follows_explicit_order_without_writing(self):
        (self.data / "Omitted.esp").write_bytes(b"ignored")
        before = {p: p.read_bytes() for p in self.data.iterdir()}
        cmd = [sys.executable, "-B", "map_sources.py", str(self.data), "--order", str(self.order), "--json"]
        first = subprocess.check_output(cmd, cwd=ROOT)
        self.assertEqual(first, subprocess.check_output(cmd, cwd=ROOT))
        self.assertEqual(before, {p: p.read_bytes() for p in self.data.iterdir()})
        report = json.loads(first)
        self.assertEqual(report["profile"]["order"], ["Skyrim.esm", "Patch.esp"])
        self.assertEqual(report["profile"]["installed"], 3)
        self.assertFalse(report["profile"]["runtime_order_verified"])
        item, = report["loot"]["jar_urn_examples"]
        self.assertEqual((item["source"], item["fixed_coins"]), ("Patch.esp", 7))
        urns = report["urn_placements"]["ruins"]
        self.assertEqual((urns["placements"], urns["worldspace_group"], urns["fixed_entry"]), (1, 1, 1))
        self.assertIsNone(report["merchants"]["summary"]["placement_total"])

    def test_stock_order_uses_core_then_manifest_only(self):
        for name in CORE[1:]:
            (self.data / name).write_bytes(plugin())
        (self.data / "Omitted.esp").write_bytes(plugin())
        (self.root / "Skyrim.ccc").write_text("# example\nPATCH.esp\n", encoding="utf-8-sig")
        self.assertEqual([p.name for p in profile(self.data)], [*CORE, "Patch.esp"])

    def test_bad_order_or_missing_master_is_rejected(self):
        for order in ("", "Patch.esp", "Skyrim.esm\nskyrim.esm", "Skyrim.esm\nMissing.esm"):
            self.order.write_text(order, encoding="utf-8")
            with self.subTest(order=order), self.assertRaises(ValueError):
                profile(self.data, self.order)
        with self.assertRaisesRegex(ValueError, "out-of-order master"):
            winning_records([self.patch, self.master], {b"CONT"})

    def test_later_deletion_removes_earlier_placement(self):
        deleted = group(b"CELL", record(b"REFR", 30, flags=DELETED))
        self.patch.write_bytes(plugin(deleted, masters=["Skyrim.esm"]))
        report = scan(self.data, self.order)
        self.assertEqual(report["urn_placements"]["references"], [])

    def test_setting_overrides_match_editor_id(self):
        def setting(form, name):
            return group(b"GMST", record(b"GMST", form, field(b"EDID", name)))

        self.master.write_bytes(plugin(setting(0x01000001, b"iExample\0")))
        self.patch.write_bytes(plugin(setting(0x01000002, b"IEXAMPLE\0"), masters=["Skyrim.esm"]))
        value, = winning_records([self.master, self.patch], {b"GMST"}).values()
        self.assertEqual(value.key, "Patch.esp:00000002")

    def test_corrupt_group_and_compressed_record_are_rejected(self):
        bad = group(b"CONT", pack("<4sIII8x", b"CONT", 5, COMPRESSED, 21) + bytes(5))
        for data in (bad, chest(2)[:-1], group(b"CONT", b"short")):
            self.patch.write_bytes(plugin(data, masters=["Skyrim.esm"]))
            with self.assertRaises(ValueError):
                winning_records([self.master, self.patch], {b"CONT"})

    def test_extended_field_size_is_honored(self):
        payload = field(b"XXXX", pack("<I", 3)) + field(b"DATA", b"") + b"abc"
        self.assertEqual(fields(payload), {b"DATA": [b"abc"]})
        with self.assertRaises(ValueError):
            fields(payload[:-1])
