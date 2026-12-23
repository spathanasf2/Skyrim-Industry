"""In-memory, invented saves. No game files or save directory needed."""

import io
import tempfile
import unittest
import zlib
from pathlib import Path
from struct import pack
from unittest.mock import patch

from c2_save import checkpoint, exit_distance, inspect_save
from records import Record


FULL = ("Skyrim.esm", "Toy.esm", "Coins.esp")
LIGHT = ("Alpha.esl", "Beta.esl")
ORDER = [Path(name) for name in (*FULL, *LIGHT)]


def text(value):
    raw = value.encode("utf-8")
    return pack("<H", len(raw)) + raw


def change(ref, flags, kind, body, compressed=False):
    size = len(body) if compressed else 0
    payload = zlib.compress(body) if compressed else body
    return ref.to_bytes(3, "big") + pack("<IBBBB", flags, kind, 78, len(payload), size) + payload


def save(stages=(10, 900), compressed=False, player_ref=0x400014):
    header = (pack("<II", 12, 47) + text("PrivateHero") + pack("<I", 13)
              + text("HiddenHut") + text("012.03.04") + text("TestRace")
              + pack("<HffQIIH", 0, 2.0, 90.0, 0, 1, 1, 0))
    plugins = (pack("<B", len(FULL)) + b"".join(map(text, FULL))
               + pack("<H", len(LIGHT)) + b"".join(map(text, LIGHT)))
    prefix = (b"TESV_SAVEGAME" + pack("<I", len(header)) + header + bytes(4)
              + pack("<BI", 78, len(plugins)) + plugins)

    position = b"\x40\x00\x3c" + pack("<6f", -7.5, 12.0, 0.25, 0, 0, 0)
    changes = change(player_ref, 2, 1, position, compressed)
    if stages is not None:
        count = len(stages) << 2
        quest = pack("<H", 5) + (pack("<B", count) if count < 256 else pack("<H", count | 1))
        quest += b"".join(pack("<HB", stage, stage != 0) for stage in stages)
        changes += change(1, 0x80000002, 8, quest, compressed)

    start = len(prefix) + 100
    end = start + len(changes)
    forms = pack("<III", 1, 0x3372B, 0)  # RefID 1 resolves to MQ101, no visited worlds.
    table = pack("<10I60x", end, end + len(forms), start, start, start, end,
                 0, 0, 0, 1 if stages is None else 2)
    return prefix + table + changes + forms + pack("<I", 0)


class SaveTests(unittest.TestCase):
    def test_summary_and_privacy(self):
        raw = save()
        stream = io.BytesIO(raw)
        result = inspect_save(stream, ORDER)
        self.assertEqual(stream.getvalue(), raw)
        self.assertEqual((result["number"], result["level"]), (47, 13))
        self.assertEqual((result["full"], result["light"]), (3, 2))
        self.assertTrue(result["same_plugins"])
        self.assertTrue(result["same_order"])
        self.assertEqual(result["world"], 0x3C)
        self.assertEqual(result["xyz"], [-7.5, 12.0, 0.25])
        self.assertEqual(result["quests"], {
            "MQ101": {"flags": 5, "stages": {10: 1, 900: 1}},
            "MQ102": None, "MQ102A": None, "MQ102B": None,
        })
        for private in ("PrivateHero", "HiddenHut", "TestRace", "012.03.04"):
            self.assertNotIn(private, repr(result))

    def test_compressed_changes_match_plain(self):
        self.assertEqual(inspect_save(io.BytesIO(save(compressed=True)), ORDER),
                         inspect_save(io.BytesIO(save()), ORDER))

    def test_missing_quest_and_cleanup_without_stage_900(self):
        missing = inspect_save(io.BytesIO(save(None)), ORDER)
        self.assertIsNone(missing["quests"]["MQ101"])
        cleanup = inspect_save(io.BytesIO(save((10, 1000))), ORDER)
        self.assertEqual(cleanup["quests"]["MQ101"]["stages"], {10: 1, 1000: 1})

    def test_membership_and_order_are_distinct(self):
        for indices in ((0, 2, 1, 3, 4), (0, 1, 2, 4, 3), (0, 1, 2, 3)):
            with self.subTest(indices=indices):
                result = inspect_save(io.BytesIO(save()), [ORDER[i] for i in indices])
                self.assertEqual(result["same_plugins"], len(indices) == len(ORDER))
                self.assertFalse(result["same_order"])

    def test_long_stage_list_preserves_unset_values(self):
        result = inspect_save(io.BytesIO(save(range(70))), ORDER)
        stages = result["quests"]["MQ101"]["stages"]
        self.assertEqual((len(stages), stages[0], stages[69]), (70, 0, 1))
        with self.assertRaises(ValueError):
            inspect_save(io.BytesIO(save((10, 10))), ORDER)

    def test_interleaving_cannot_be_inferred(self):
        order = [ORDER[i] for i in (0, 3, 1, 4, 2)]
        self.assertTrue(inspect_save(io.BytesIO(save()), order)["same_order"])

    def test_exit_distance_uses_outdoor_target_only(self):
        result = inspect_save(io.BytesIO(save()), ORDER)
        link = pack("<I3f", 0x5EB06, -4.5, 16.0, 0.25)
        door = Record("Skyrim.esm:00091608", b"REFR", "Skyrim.esm", (), {b"XTEL": [link]})
        with patch("c2_save.iter_records", return_value=[door]):
            self.assertEqual(exit_distance(result, ORDER), 5.0)
            self.assertIsNone(exit_distance(dict(result, world=123), ORDER))
            self.assertIsNone(exit_distance(dict(result, same_order=False), ORDER))
            door.flags = 0x20
            self.assertIsNone(exit_distance(result, ORDER))

    def test_only_one_unambiguous_isolated_slot(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            isolated = root / "SI_C2"
            isolated.mkdir()
            selected = isolated / "Save1_test.ess"
            selected.touch()
            (isolated / "Save10_test.ess").touch()
            (isolated / "Autosave1_test.ess").touch()
            self.assertEqual(checkpoint(isolated, "Save1"), selected)
            for folder, slot in ((root, "Save1"), (isolated, "Save2"), (isolated, "../Save1")):
                with self.assertRaises(ValueError):
                    checkpoint(folder, slot)
            (isolated / "Save1_second.ess").touch()
            with self.assertRaises(ValueError):
                checkpoint(isolated, "Save1")

    def test_truncation_and_bad_player_ref(self):
        raw = save()
        oversized = raw.replace(pack("<IIH", 1, 1, 0), pack("<IIH", 2**32-1, 2**32-1, 0), 1)
        for broken in (raw[:12], raw[:50], raw[:-25], oversized, save(player_ref=2)):
            with self.subTest(size=len(broken)), self.assertRaises(ValueError):
                inspect_save(io.BytesIO(broken), ORDER)
