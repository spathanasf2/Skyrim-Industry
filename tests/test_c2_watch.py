"""Exercise observer summaries with invented, in-memory C2 checkpoints."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from struct import pack
from unittest.mock import patch

from c2_save import inspect_save
from c2_watch import _active, new_slots, summary
from tests.test_c2_save import ORDER, change, entry, save, sequence


def snapshot(days, *, cell=0x133C9, chest=100, purse=True, deleted=True):
    clock = sequence(b"\x40\x00\x38" + pack("<f", days * 24 % 24),
                     b"\x40\x00\x39" + pack("<f", days))
    position = b"\x41\x33\xc9" + bytes(24)
    extra = [
        change(0x478C0B, 0x20, 0, sequence(entry(15, chest))),
        change(0x45ABE7, 3, 0, position + pack("<IH", 0x20 if deleted else 0, 0)),
    ]
    if purse:
        extra.append(change(0x413487, 0x20, 1, bytes(8) + sequence(entry(15, 12))))
    inventory = sequence(entry(0x1397E, 2), entry(0xABCDF, 12345))
    raw = save(cell=cell, globals_table=clock, extra=extra, player_flags=0x20,
               player_tail=bytes(8) + inventory)
    placement = dict(ref="0005ABE7", item="0001397E", owner="Skyrim.esm:0005A665")
    return inspect_save(io.BytesIO(raw), ORDER, inventory=True, placement=placement)


class WatchTests(unittest.TestCase):
    def test_only_new_stable_slots_in_same_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            marker = folder / "SkyrimCustom.ini"
            self.assertIsNone(_active(marker))
            marker.write_bytes(b"[General]\r\nSLocalSavePath=Saves\\\r\n")
            self.assertIsNone(_active(marker))
            session = (b"; Skyrim Industry C2 session 12345678-1234-1234-1234-123456789abc\r\n"
                       b"[General]\r\nSLocalSavePath=SI_C2\\\r\n")
            marker.write_bytes(session)
            self.assertEqual(_active(marker), session)
            slot = folder / "Autosave1_test.ess"
            slot.write_bytes(b"old")
            steps = iter((b"partial", b"complete", None, None, b"rotated", None))

            def tick(_):
                data = next(steps, False)
                if data is False:
                    marker.write_bytes(session.replace(b"89abc", b"89abd"))
                elif data:
                    slot.write_bytes(data)

            with patch("c2_watch.time.sleep", side_effect=tick):
                rows = list(new_slots(folder, marker, session))
            self.assertEqual([(name, stamp[1]) for name, stamp in rows],
                             [("Autosave1", 8), ("Autosave1", 7)])

    def test_independent_visits_measure_time_and_placement_from_same_root(self):
        root = snapshot(1.875)
        for hours in (48, 72):
            with self.subTest(hours=hours):
                current = snapshot(1.875 + hours / 24 + 0.015625, chest=93, deleted=False)
                report = summary(root, current)
                self.assertEqual(report["elapsed_game_hours"], hours + 0.375)
                self.assertEqual(report["adjustment_differences"]["chest"]["0000000F"], -7)
                self.assertEqual(report["adjustment_net"], {"0000000F": -7, "0001397E": 0})
                self.assertFalse(report["placed_item"]["state"]["deleted"])
                self.assertEqual(report["placed_item"]["nondeleted_change"], 1)

    def test_omits_coordinates_untracked_items_and_raw_payload(self):
        report = summary(snapshot(1), snapshot(3))
        encoded = json.dumps(report).lower()
        for private in ("xyz", "-7.5", "000abcdf", "12345", "inventory_changes", "privatehero",
                        "tesv_savegame", "quests"):
            self.assertNotIn(private, encoded)

    def test_missing_purse_leaves_net_unknown(self):
        report = summary(snapshot(1), snapshot(3, purse=False))
        self.assertIsNone(report["adjustment_differences"]["purse"])
        self.assertEqual(report["adjustment_net"], {"0000000F": None, "0001397E": None})
        self.assertIsNone(report["placed_item"]["item_net_including_placement"])

    def test_ignores_outdoor_saves(self):
        self.assertIsNone(summary(snapshot(1), snapshot(3, cell=0x3C)))

    def test_rejects_mismatched_profile_or_unusable_clock(self):
        for override in ({"same_order": False}, {"game_days": None}, {"game_days": 0.5}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                summary(snapshot(1), dict(snapshot(3), **override))
