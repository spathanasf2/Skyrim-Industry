"""Invented Skyrim SE records in a temporary SI_M0 directory. Never use a real save."""

import json
from pathlib import Path
from struct import pack, pack_into
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from c2_save import inspect_save
from counter_saves import compare
from tests.test_c2_save import entry, save, sequence


FULL = ("Skyrim.esm", "ToyMaster.esm", "SICounter.esp")
LIGHT = ("Tiny.esl", "Other.esl")
SLOTS = ("Save7", "Save9", "Save10")
CLI = Path(__file__).resolve().parents[1] / "counter_saves.py"
DEPS = CLI.parent / ".local/C2/deps"


def sample(number, days, coins, *, items=None, full=FULL, light=LIGHT):
    clock = None
    if days is not None:
        clock = sequence(b"\x40\x00\x38" + pack("<f", days * 24 % 24),
                         b"\x40\x00\x39" + pack("<f", days))
    if items is None:
        items = sequence(entry(15, coins), entry(0x1397E, 42157))
    with patch("tests.test_c2_save.FULL", full), patch("tests.test_c2_save.LIGHT", light):
        raw = bytearray(save(globals_table=clock, player_flags=0x20, compressed=True,
                             player_tail=bytes(8) + items))
    pack_into("<I", raw, 21, number)
    return bytes(raw)


class CounterSaveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "SI_M0"
        self.root.mkdir()
        self.a, self.b, self.c = [self.root / f"{slot}_1234abcd_PrivateHero.ess" for slot in SLOTS]
        self.a.write_bytes(sample(7, 1.875, 51))
        self.b.write_bytes(sample(9, 2.125, -49))
        self.c.write_bytes(sample(10, 5.125, 51))

    def cli(self, code, *extra):
        run = subprocess.run([sys.executable, "-B", str(CLI), str(self.root), *SLOTS, *extra],
                             cwd=self.root, capture_output=True, text=True)
        self.assertEqual(run.returncode, code, run.stderr)
        for private in ("1234abcd", "PrivateHero", "HiddenHut", "ToyMaster", "Tiny.esl",
                        "plugin_groups", "xyz", "-7.5", "42157", "0001397E", str(self.root)):
            self.assertNotIn(private, run.stdout + run.stderr)
        return json.loads(run.stdout) if run.stdout else None

    def test_cli_signed_changes_cross_midnight_no_writes_or_private_data(self):
        def snapshot():
            return {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.root.iterdir()}

        before = snapshot()
        report = self.cli(0, "--wait-hours", "72")
        self.assertEqual(report, self.cli(0, "--wait-hours", "72"))
        self.assertEqual(before, snapshot())
        self.assertEqual(report["status"], "match")
        self.assertEqual(report["player_gold_adjustment_changes"],
                         {"A_to_B": -100, "B_to_C": 100, "A_to_C": 0})
        self.assertEqual(report["elapsed_game_hours"], {"A_to_B": 6, "B_to_C": 72, "A_to_C": 78})
        self.assertTrue(report["minimum_wait_met"])
        self.assertIsNone(report["vault_gold"])
        self.assertIsNone(report["claim"])
        with self.a.open("rb") as stream:
            row = inspect_save(stream, None, inventory=True)
        self.assertIsNone(row["same_plugins"])
        self.assertIsNone(row["same_order"])

    def test_zero_net_alone_is_insufficient_and_wait_is_optional(self):
        self.assertIsNone(compare(self.root, *SLOTS)["minimum_wait_met"])
        self.assertFalse(self.cli(1, "--wait-hours", "73")["minimum_wait_met"])
        self.b.write_bytes(sample(9, 2.125, -48))
        report = self.cli(1)
        self.assertEqual(report["status"], "mismatch")
        self.assertEqual(report["player_gold_adjustment_changes"],
                         {"A_to_B": -99, "B_to_C": 99, "A_to_C": 0})
        self.c.write_bytes(sample(10, 5.125, 50))
        self.assertEqual(compare(self.root, *SLOTS)["player_gold_adjustment_changes"]["A_to_C"], -1)

    @unittest.skipUnless((DEPS / "lz4").is_dir(), "optional local LZ4 dependency")
    def test_lz4_body_matches_uncompressed_synthetic_save(self):
        with patch.object(sys, "path", [str(DEPS), *sys.path]):
            try:
                from lz4.block import compress
            except ImportError:
                self.skipTest("local LZ4 dependency unavailable for this interpreter")
        expected = self.cli(0)
        raw = bytearray(self.c.read_bytes())
        header_end = 17 + int.from_bytes(raw[13:17], "little")
        pack_into("<H", raw, header_end - 2, 2)
        start = header_end + 4  # One synthetic RGBA pixel
        body = bytes(raw[start:])
        block = compress(body, store_size=False)
        self.c.write_bytes(raw[:start] + pack("<II", len(body), len(block)) + block)
        self.assertEqual(self.cli(0), expected)

    def test_unsupported_missing_and_ambiguous_gold_remain_unknown(self):
        for items in (sequence(), sequence(entry(15, -49), entry(15, 0)),
                      sequence(entry(15, -49, sequence(bytes([22])))),
                      sequence(entry(15, -49, sequence(bytes([46]) + bytes(5)))),
                      sequence(entry(15, -49), entry(12, 1, sequence(bytes([255]))))):
            with self.subTest(items=items):
                self.b.write_bytes(sample(9, 2.125, -49, items=items))
                report = compare(self.root, *SLOTS)
                self.assertEqual(report["status"], "incomplete")
                self.assertEqual(report["player_gold_adjustment_changes"],
                                 {"A_to_B": None, "B_to_C": None, "A_to_C": 0})
        self.assertEqual(self.cli(1)["status"], "incomplete")

    def test_reject_wrong_plugin_slot_or_group_changes_even_when_counts_match(self):
        for options in (dict(full=FULL[:-1]), dict(full=FULL[:-1], light=(*LIGHT, FULL[-1])),
                        dict(full=(FULL[0], FULL[2], FULL[1])), dict(light=LIGHT[::-1]),
                        dict(light=("OtherName.esl", LIGHT[1])), dict(full=(*FULL, FULL[-1]))):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.b.write_bytes(sample(9, 2.125, -49, **options))
                compare(self.root, *SLOTS)
        for invalid in (FULL[:-1], FULL[::-1]):
            for i, path in enumerate((self.a, self.b, self.c)):
                path.write_bytes(sample(7 + i, i + 1, 0, full=invalid))
            with self.assertRaises(ValueError):
                compare(self.root, *SLOTS)

    def test_clock_and_header_order_and_unavailable_clock(self):
        for number, day in ((7, 2.125), (11, 2.125), (9, 1.875), (9, 5.25)):
            self.b.write_bytes(sample(number, day, -49))
            with self.assertRaises(ValueError):
                compare(self.root, *SLOTS)
        self.b.write_bytes(sample(9, None, -49))
        report = compare(self.root, *SLOTS, wait_hours=72)
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(report["elapsed_game_hours"], {"A_to_B": None, "B_to_C": None, "A_to_C": 78})
        self.assertIsNone(report["minimum_wait_met"])
        self.assertEqual(report["player_gold_adjustment_changes"]["A_to_B"], -100)
        self.c.write_bytes(sample(10, 1.0, 51))
        with self.assertRaises(ValueError):
            compare(self.root, *SLOTS)

    def test_only_three_distinct_isolated_manual_slots_for_one_character(self):
        for invalid in ("../Save7", "Autosave7", "Quicksave", "Save9", "Save11"):
            with self.assertRaises(ValueError):
                compare(self.root, invalid, *SLOTS[1:])
        with self.assertRaises(ValueError):
            compare(self.root.parent, *SLOTS)
        other = self.root / "Save9_5678abcd_OtherHero.ess"
        other.write_bytes(self.b.read_bytes())
        with self.assertRaises(ValueError):
            compare(self.root, *SLOTS)
        self.b.unlink()
        with self.assertRaisesRegex(ValueError, "character"):
            compare(self.root, *SLOTS)

    def test_truncation_and_changes_during_read_are_rejected(self):
        self.c.write_bytes(self.c.read_bytes()[:60])
        self.assertIsNone(self.cli(2))
        self.c.write_bytes(sample(10, 5.125, 51))

        def rotating(*args, **kwargs):
            result = inspect_save(*args, **kwargs)
            if result["number"] == 10:
                self.a.write_bytes(b"rotated")
            return result

        with patch("counter_saves.inspect_save", side_effect=rotating):
            with self.assertRaisesRegex(ValueError, "changed"):
                compare(self.root, *SLOTS)
