"""Inspect the generated plugin via the census reader without installing anything."""

import struct
import tempfile
import unittest
from pathlib import Path

from unittest.mock import patch
import zipfile

from counter_plugin import OUT, PLUGIN, _publish, check_stock, package, plugin_bytes, verify_plugin
from integration.build_counter import OUTPUT, validate_pex
from records import fields, HEADER, iter_records


class PluginTests(unittest.TestCase):
    def test_stock_check_detects_changed_gold_conflicts_and_existing_deployment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "Data"
            data.mkdir()
            master = data / "Skyrim.esm"
            plugin = root / PLUGIN
            plugin.write_bytes(plugin_bytes())
            header = HEADER.pack(b"TES4", 0, 1, 0)
            gold = HEADER.pack(b"MISC", 14, 0, 15) + b"EDID\x08\0Gold001\0"
            conflict = HEADER.pack(b"QUST", 16, 0, 17) + b"EDID\x0a\0SICounter\0"
            with patch("counter_plugin.profile", return_value=[master]):
                for rows in (b"", gold.replace(b"Gold001", b"Gold002"), gold + conflict):
                    master.write_bytes(header + rows)
                    with self.assertRaises(ValueError):
                        check_stock(data, plugin)
                master.write_bytes(header + gold)
                self.assertEqual(check_stock(data, plugin), 1)
                (data / PLUGIN).touch()
                with self.assertRaises(ValueError):
                    check_stock(data, plugin)

    def test_failure_before_atomic_replacement_preserves_good_build(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / PLUGIN
            path.write_bytes(b"prior")
            with patch.object(Path, "replace", side_effect=OSError), self.assertRaises(OSError):
                _publish(path, b"next")
            self.assertEqual(path.read_bytes(), b"prior")
            self.assertEqual(list(path.parent.iterdir()), [path])

    @unittest.skipUnless((OUT / "SICounter-test.zip").is_file(), "optional test package required")
    def test_local_archive_matches_actual_checked_build(self):
        with zipfile.ZipFile(OUT / "SICounter-test.zip") as archive:
            self.assertEqual(archive.namelist(), [PLUGIN, "Scripts/SICounterScript.pex"])
            verify_plugin(archive.read(PLUGIN))
            code = archive.read("Scripts/SICounterScript.pex")
            self.assertEqual(code, OUTPUT.read_bytes())
            validate_pex(code)

    def test_three_new_forms_and_no_overrides(self):
        data = plugin_bytes()
        self.assertEqual(data, plugin_bytes())
        verify_plugin(data)
        header = fields(data[24:24 + HEADER.unpack_from(data)[1]])
        self.assertEqual(header[b"MAST"], [b"Skyrim.esm\0"])
        _, count, next_id = struct.unpack("<fII", header[b"HEDR"][0])
        self.assertEqual((count, next_id), (6, 0x803))
        with tempfile.TemporaryDirectory() as folder:
            master = Path(folder) / "Skyrim.esm"
            master.write_bytes(HEADER.pack(b"TES4", 0, 1, 0))
            path = Path(folder) / PLUGIN
            path.write_bytes(data)
            rows = list(iter_records([master, path], {b"QUST", b"CONT", b"MESG", b"CELL", b"REFR"}))
        self.assertEqual([(r.kind, r.edid, r.key) for r in rows], [
            (b"CONT", "SICounterVault", "SICounter.esp:00000801"),
            (b"QUST", "SICounter", "SICounter.esp:00000800"),
            (b"MESG", "SICounterMenu", "SICounter.esp:00000802")])
        vault, quest, menu = [r.fields for r in rows]
        self.assertEqual(vault[b"DATA"], [bytes(5)])
        self.assertNotIn(b"CNTO", vault)
        self.assertEqual(quest[b"VMAD"], [
            struct.pack("<4H", 5, 2, 1, 15) + b"SICounterScript\0\0\0"])
        self.assertEqual(quest[b"NEXT"], [b""])
        self.assertEqual(struct.unpack_from("<H", quest[b"DNAM"][0])[0], 256)
        self.assertEqual(menu[b"ITXT"], [b"Deposit 100\0", b"Withdraw 100\0", b"Cancel\0"])
        self.assertEqual(menu[b"DESC"][0].count(b"%.0f"), 3)
        self.assertEqual(menu[b"DESC"][0].count(b"%.3f"), 1)
        self.assertEqual(menu[b"DNAM"], [struct.pack("<I", 1)])

    def test_reject_modified_records_and_truncated_packages(self):
        data = plugin_bytes()
        for changed in (b"", data[:-1], data + b"x", data.replace(b"Deposit", b"Prepaid"),
                        data.replace(b"SICounterScript", b"SICounterBroken"),
                        data.replace(b"Skyrim.esm", b"Sample.esm"),
                        data.replace(struct.pack("<I", 0x1000800), struct.pack("<I", 0x800))):
            with self.assertRaises(ValueError):
                verify_plugin(changed)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            scripts = root / "Data" / "Scripts"
            scripts.mkdir(parents=True)
            (root / "Data" / PLUGIN).write_bytes(data)
            (scripts / "SICounterScript.pex").write_bytes(b"not compiled")
            with self.assertRaises(ValueError):
                package(root)
            self.assertEqual(list(root.glob("*.zip")), [])
