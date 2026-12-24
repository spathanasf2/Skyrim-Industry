"""Invented installed records. No game or released mod is needed for these checks."""

from copy import deepcopy
from pathlib import Path
from struct import pack
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from records import CORE, iter_records
import riverwood_plugin as trial
from tests.test_compare_merchants import field
from tests.test_map_sources import group, plugin, record


def example_chest(investor=1):
    items = [(0xAC961, investor), (0x72AE7, 1)] + [(i, i - 50) for i in range(51, 75)]
    body = (field(b"EDID", b"MerchantRiverwoodTraderChest\0")
            + field(b"OBND", pack("<6h", -2, -2, -1, 2, 2, 1))
            + field(b"FULL", pack("<I", 12345))
            + field(b"MODL", b"Example.nif\0") + field(b"MODT", b"example")
            + field(b"COCT", pack("<I", len(items)))
            + b"".join(field(b"CNTO", pack("<Ii", *item)) for item in items)
            + field(b"DATA", b"\2" + bytes(4)))
    return group(b"CONT", record(b"CONT", 0x78C0C, body, flags=0x08000000))


def master(*, count=750, days=2, extra_ref=False, both_links=True):
    links = [0x5A665, 0xAB87A] if both_links else [0x5A665]
    refs = [0x78C0B, 0x789] if extra_ref else [0x78C0B]
    return plugin(
        group(b"GMST", record(b"GMST", 0x123C00E, field(b"EDID", b"iDaysToRespawnVendor\0")
                              + field(b"DATA", pack("<i", days)))),
        group(b"MISC", record(b"MISC", 15, field(b"EDID", b"Gold001\0"))),
        group(b"LVLI", record(b"LVLI", 0x72AE7, field(b"EDID", b"VendorGoldMisc\0")
                              + field(b"LVLF", b"\3") + field(b"LVLD", b"\0")
                              + field(b"LLCT", b"\1") + field(b"LVLO", pack("<h2xIh2x", 1, 15, count)))),
        group(b"FACT", b"".join(record(b"FACT", n, field(b"VENC", pack("<I", 0x78C0B)))
                               for n in links)),
        group(b"CELL", b"".join(record(b"REFR", n, field(b"NAME", pack("<I", 0x78C0C)),
                                       flags=0x400) for n in refs)),
        example_chest(investor=20))


class RiverwoodPluginTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        base = Path(directory.name)
        self.data = base / "Data"
        self.data.mkdir()
        self.output = base / "build"
        context = patch.object(trial, "OUT", self.output)
        context.start()
        self.addCleanup(context.stop)
        (base / "Skyrim.ccc").write_text("", encoding="ascii")
        self.paths = [self.data / name for name in CORE]
        self.paths[0].write_bytes(master())
        self.paths[1].write_bytes(plugin(example_chest(), masters=["Skyrim.esm"]))
        for path in self.paths[2:]:
            path.write_bytes(plugin(masters=["Skyrim.esm"]))
        self.chest = trial.stock(self.paths)

    def test_build_round_trip_and_one_bit_change(self):
        stock = {p.name: p.read_bytes() for p in self.paths}
        original = deepcopy(self.chest.fields)
        self.assertEqual(trial.prepare(self.data), 5)
        targets = sorted(self.output.glob("*.zip"))
        self.assertEqual(len(targets), 2)
        saved = [file.read_bytes() for file in targets]
        blobs = {}
        for mode, name in trial.PLUGINS.items():
            with zipfile.ZipFile(self.output / Path(name).with_suffix(".zip")) as archive:
                self.assertEqual(archive.namelist(), [name])
                blobs[mode] = archive.read(name)
            loose = self.output / name
            loose.write_bytes(blobs[mode])
            *_, winner = iter_records([*self.paths, loose], {b"CONT"})
            self.assertEqual(winner.key, trial.CHEST)
            self.assertEqual(winner.masters, CORE[:2])
            self.assertEqual(winner.source, name)
            self.assertEqual(winner.fields[b"FULL"], [b"Riverwood Trader stock\0"])
            self.assertEqual(winner.fields[b"DATA"][0][0], 2 if mode == "control" else 0)
            self.assertEqual(winner.fields[b"CNTO"], original[b"CNTO"])
            self.assertEqual(winner.fields[b"CNTO"][0], pack("<Ii", 0xAC961, 1))
        a, b = blobs["control"], blobs["hold"]
        self.assertEqual(len(a), len(b))
        self.assertEqual([(x, y) for x, y in zip(a, b) if x != y], [(2, 0)])
        trial.prepare(self.data, verify_only=True)
        trial.prepare(self.data)
        self.assertEqual(saved, [file.read_bytes() for file in targets])
        self.assertEqual(original, self.chest.fields)
        self.assertEqual(stock, {p.name: p.read_bytes() for p in self.data.iterdir()})

    def test_refuse_changed_scope_gold_or_timer_before_writing(self):
        for change in (dict(days=4), dict(count=751), dict(extra_ref=True), dict(both_links=False)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.paths[0].write_bytes(master(**change))
                trial.prepare(self.data)
            self.assertFalse(self.output.exists())
        self.paths[0].write_bytes(master())
        self.paths[-1].write_bytes(plugin(example_chest(), masters=["Skyrim.esm"]))
        with self.assertRaisesRegex(ValueError, "source"):
            trial.prepare(self.data)

    def test_refuse_unexpected_schema_and_older_investor_quantity(self):
        for key, bad in ((b"VMAD", [b"script"]), (b"FULL", [b"Name\0"]),
                         (b"COCT", [pack("<I", 25)]), (b"DATA", [bytes(5)])):
            changed = deepcopy(self.chest)
            changed.fields[key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                trial.plugin_bytes(changed, "hold")
        for item in (pack("<Ii", 0xAC961, 20), pack("<Ii", 0x01000005, 1), b"short"):
            changed = deepcopy(self.chest)
            changed.fields[b"CNTO"][0] = item
            with self.assertRaises(ValueError):
                trial.plugin_bytes(changed, "control")

    def test_corruption_wrong_arm_and_extra_file_are_rejected(self):
        files = {key: trial.plugin_bytes(self.chest, key) for key in trial.PLUGINS}
        hold = files["hold"]
        for blob in (files["control"], hold[:-1], hold + b"extra", hold.replace(b"example", b"changed"),
                     hold.replace(b"CONT", b"GMST"), hold.replace(b"Update.esm", b"OtherX.esm")):
            with self.assertRaises(ValueError):
                trial.verify_pair(self.chest, dict(files, hold=blob))
        trial.prepare(self.data)
        target = self.output / "SIRiverwoodHold.zip"
        with zipfile.ZipFile(target, "a") as archive:
            archive.writestr("unexpected.esp", b"")
        damaged = target.read_bytes()
        with self.assertRaises(ValueError):
            trial.prepare(self.data, verify_only=True)
        self.assertEqual(target.read_bytes(), damaged)

    def test_do_not_build_against_an_installed_test_arm(self):
        (self.data / trial.PLUGINS["control"]).write_bytes(b"existing")
        with self.assertRaisesRegex(ValueError, "base game"):
            trial.prepare(self.data)
        self.assertFalse(self.output.exists())
