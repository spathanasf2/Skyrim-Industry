"""In-memory, invented saves. No game files or save directory needed."""

import io
import tempfile
import unittest
import zlib
from pathlib import Path
from struct import pack
from unittest.mock import patch

from c2_save import (adjustment_net, check_pair, checkpoint, compare_entries, compare_placement, distances,
                     elapsed_hours, inspect_save, loose_item, player_estimate, saved_differences)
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


def save(stages=(10, 900), compressed=False, player_ref=0x400014, *,
         player_flags=0, player_tail=b"", extra=(), indexed_form=0x3372B, cell=0x3C,
         globals_table=None):
    header = (pack("<II", 12, 47) + text("PrivateHero") + pack("<I", 13)
              + text("HiddenHut") + text("012.03.04") + text("TestRace")
              + pack("<HffQIIH", 0, 2.0, 90.0, 0, 1, 1, 0))
    plugins = (pack("<B", len(FULL)) + b"".join(map(text, FULL))
               + pack("<H", len(LIGHT)) + b"".join(map(text, LIGHT)))
    prefix = (b"TESV_SAVEGAME" + pack("<I", len(header)) + header + bytes(4)
              + pack("<BI", 78, len(plugins)) + plugins)

    position = (0x400000 | cell).to_bytes(3, "big") + pack("<6f", -7.5, 12.0, 0.25, 0, 0, 0)
    changes = change(player_ref, 2 | player_flags, 1, position + player_tail, compressed)
    changes += b"".join(extra)
    if stages is not None:
        count = len(stages) << 2
        quest = pack("<H", 5) + (pack("<B", count) if count < 256 else pack("<H", count | 1))
        quest += b"".join(pack("<HB", stage, stage != 0) for stage in stages)
        changes += change(1, 0x80000002, 8, quest, compressed)

    table1 = len(prefix) + 100
    blocks = b""
    if globals_table is not None:
        blocks = pack("<II", 0, 2) + bytes(2) + pack("<II", 3, len(globals_table)) + globals_table
    start = table1 + len(blocks)
    end = start + len(changes)
    forms = pack("<III", 1, indexed_form, 0)  # One indexed form, no visited worlds.
    table = pack("<10I60x", end, end + len(forms), table1, start, start, end,
                 2 if blocks else 0, 0, 0, 1 + len(extra) + (stages is not None))
    return prefix + table + blocks + changes + forms + pack("<I", 0)


def sequence(*parts):
    """Length-prefixed sequence using a single-byte VSVal for these small lists."""
    return bytes([len(parts) << 2]) + b"".join(parts)


def entry(item, delta, *metadata):
    return (0x400000 | item).to_bytes(3, "big") + pack("<i", delta) + sequence(*metadata)


class InventoryTests(unittest.TestCase):
    def test_promoted_vendor_and_leveled_shop_stacks(self):
        refs = bytes([140]) + sequence(bytes(3), bytes(3))
        actor_data = sequence(refs, bytes([136]) + sequence(bytes(7)),
                              bytes([176]) + bytes(8), bytes([146]) + bytes(3))
        roll = sequence(bytes([46]) + bytes(5), bytes([36]) + pack("<h", 12))
        purse = change(0x413487, 0x9A000023, 1,
                       bytes(34 + 8 + 6) + actor_data + sequence(entry(15, 12, roll)), True)
        chest = change(0x478C0B, 0x18000020, 0,
                       sequence(entry(15, 101, roll), entry(0x1397E, 1)), True)
        raw = save(extra=(purse, chest))
        result = inspect_save(io.BytesIO(raw), ORDER, inventory=True)["inventory_changes"]
        self.assertEqual(result["purse"]["entries"], [
            {"id": "0000000F", "delta": 12, "worn": False, "leveled": True}])
        self.assertEqual(result["chest"]["entries"], [
            {"id": "0000000F", "delta": 101, "worn": False, "leveled": True},
            {"id": "0001397E", "delta": 1, "worn": False}])

    def test_levelling_change_leaves_only_the_affected_comparison_unknown(self):
        def snapshot(coins, count, *tags):
            stock = sequence(entry(15, coins, *tags), entry(0x1397E, count))
            raw = save(extra=(change(0x478C0B, 0x20, 0, stock),))
            return inspect_save(io.BytesIO(raw), ORDER, inventory=True)

        roll = sequence(bytes([46]) + bytes(5))
        before = snapshot(50, 0, roll)
        same = saved_differences(before, snapshot(43, 1, roll), "0001397E")
        changed = saved_differences(before, snapshot(43, 1), "0001397E")
        self.assertEqual(same["chest"], {"0000000F": -7, "0001397E": 1})
        self.assertEqual(changed["chest"], {"0000000F": None, "0001397E": 1})

    def test_truncated_promoted_reference_is_not_an_empty_purse(self):
        purse = change(0x413487, 0x02000020, 1, bytes(34 + 8) + sequence(bytes([140, 4, 0])))
        result = inspect_save(io.BytesIO(save(extra=(purse,))), ORDER, inventory=True)
        self.assertEqual(result["inventory_changes"]["purse"], {"status": "unsupported", "entries": None})

    def test_expansion_item_and_base_item_with_same_local_id_stay_separate(self):
        player = "Skyrim.esm:00000007"
        fields = {b"COCT": [pack("<I", 1)], b"CNTO": [pack("<Ii", 15, 12)]}
        records = {player: Record(player, b"NPC_", "Skyrim.esm", (), fields)}
        for name in ("Skyrim.esm", "HearthFires.esm"):
            key = name + ":0000000F"
            records[key] = Record(key, b"MISC", name, (), {})
        indexed = bytes([0, 0, 1]) + pack("<i", 3) + sequence()
        for master in ("HearthFires.esm", "Unknown.esm"):
            full = ("Skyrim.esm", "Update.esm", "Dawnguard.esm", master)
            with patch(__name__ + ".FULL", full):
                raw = save(None, player_flags=0x20, player_tail=bytes(8) + sequence(indexed),
                           indexed_form=0x0300000F)
            order = [Path(name) for name in (*full, *LIGHT)]
            report = inspect_save(io.BytesIO(raw), order, inventory=True)
            key = "Skyrim.esm:0001397E"
            records[key] = Record(key, b"WEAP", "Skyrim.esm", (), {})
            estimate = player_estimate(report, records, "0001397E")
            if master == "Unknown.esm":
                self.assertIsNone(estimate)
            else:
                self.assertEqual(estimate["0000000F"]["estimate"], 12)
                self.assertEqual(estimate["0300000F"]["estimate"], 3)

    def test_hotkeys_and_improved_gear_do_not_shift_later_stacks(self):
        hotkey = bytes([73, 2])
        health = bytes([37]) + pack("<f", 1.1)
        display = bytes([153]) + bytes(6) + pack("<i", -2)
        for label in (display + text("Private label"), bytes([153]) + bytes(10),
                      bytes([153, 64]) + bytes(5) + pack("<i", -2)):
            axe = entry(0x13790, 0, sequence(hotkey, bytes([22]), health, label))
            daggers = entry(0x1397E, 1, sequence(hotkey, bytes([36]) + pack("<h", 2)))
            raw = save(player_flags=0x20, player_tail=bytes(8) + sequence(axe, daggers, entry(15, 7)))
            result = inspect_save(io.BytesIO(raw), ORDER, inventory=True)
            self.assertNotIn("Private label", repr(result))
            rows = result["inventory_changes"]["player"]["entries"]
            self.assertEqual([(row["id"], row["delta"], row["worn"]) for row in rows],
                             [("00013790", 0, True), ("0001397E", 1, False), ("0000000F", 7, False)])

    def test_truncated_item_label_leaves_whole_holding_unknown(self):
        label = bytes([153]) + bytes(6) + pack("<iH", -2, 100) + b"short"
        items = sequence(entry(15, 7), entry(0x13790, 0, sequence(label)))
        raw = save(player_flags=0x20, player_tail=bytes(8) + items)
        result = inspect_save(io.BytesIO(raw), ORDER, inventory=True)
        self.assertEqual(result["inventory_changes"]["player"], {"status": "unsupported", "entries": None})

    def test_compare_decoded_rows_by_id_without_counting_units(self):
        def snapshot(*items):
            raw = save(extra=(change(0x478C0B, 0x20, 0, sequence(*items)),))
            return inspect_save(io.BytesIO(raw), ORDER, inventory=True)

        before = snapshot(entry(15, 105), entry(17, 9), entry(18, 4))
        after = snapshot(entry(18, 4), entry(15, 100), entry(19, 2), entry(20, 3))
        result = compare_entries(before, after)
        self.assertEqual(result["chest"], dict(before=3, after=4, only_before=1, only_after=2,
                                               changed=1, unchanged=1))
        self.assertIsNone(result["purse"])
        self.assertEqual(compare_entries(before, before)["chest"]["unchanged"], 3)
        duplicate = snapshot(entry(15, 98), entry(15, 2))
        self.assertIsNone(compare_entries(before, duplicate)["chest"])
        with self.assertRaises(ValueError):
            compare_entries(before, dict(after, same_order=False))

    def test_compare_adjustments_without_inventing_a_payer(self):
        def snapshot(items, stock):
            chest = change(0x478C0B, 0x20, 0, stock)
            raw = save(player_flags=0x20, player_tail=bytes(8) + items, extra=(chest,))
            return inspect_save(io.BytesIO(raw), ORDER, inventory=True)

        before = snapshot(sequence(entry(0x63B42, 1)), sequence(entry(15, 750)))
        after = snapshot(sequence(entry(15, 30)), sequence(entry(15, 720), entry(0x63B42, 1)))
        expected = {"player": {"0000000F": 30, "00063B42": -1}, "purse": None,
                    "chest": {"0000000F": -30, "00063B42": 1}}
        for _ in range(2):
            self.assertEqual(saved_differences(before, after, "00063B42"), expected)
        self.assertEqual(adjustment_net(expected, "00063B42"),
                         {"0000000F": None, "00063B42": None})
        for bad in ("00000000", "0000000F", "FF123456", "ruby"):
            with self.assertRaises(ValueError):
                saved_differences(before, after, bad)
        with self.assertRaises(ValueError):
            saved_differences(before, dict(after, same_order=False), "00063B42")

    def test_net_reports_balance_and_unmatched_changes_separately(self):
        gold, item = "0000000F", "0001397E"
        changes = {"player": {gold: 11, item: -1}, "purse": {gold: -2, item: 0},
                   "chest": {gold: -9, item: 1}}
        self.assertEqual(adjustment_net(changes, item), {gold: 0, item: 0})
        changes["purse"][gold] = 0
        changes["chest"][item] = 0
        self.assertEqual(adjustment_net(changes, item), {gold: 2, item: -1})

    def test_unknown_stack_only_blocks_its_own_net(self):
        gold, item = "0000000F", "0001397E"
        changes = {"player": {gold: -7, item: 1}, "purse": {gold: 0, item: 0},
                   "chest": {gold: None, item: -1}}
        self.assertEqual(adjustment_net(changes, item), {gold: None, item: 0})

    def test_same_slot_or_unmatched_character_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            first, second, other = [Path(temp) / name for name in (
                "Save1_1234abcd_test.ess", "Save2_1234abcd_test.ess", "Save3_5678abcd_test.ess")]
            for path in (first, second, other):
                path.touch()
            check_pair(first, second)
            for invalid in (first, other):
                with self.assertRaises(ValueError):
                    check_pair(first, invalid)

    def test_player_estimate_sums_direct_items_and_signed_changes_once(self):
        player = "Skyrim.esm:00000007"
        fields = {b"COCT": [pack("<I", 3)], b"CNTO": [
            pack("<Ii", 15, 75), pack("<Ii", 15, 25), pack("<Ii", 123, 1)]}
        records = {player: Record(player, b"NPC_", "Skyrim.esm", (), fields)}
        for form in (15, 123, 0x63B42, 0x71CF3):
            key = f"Skyrim.esm:{form:08X}"
            records[key] = Record(key, b"MISC", "Skyrim.esm", (), {})

        def estimate(*items, order=ORDER, tracked="00063B42"):
            raw = save(player_flags=0x20, player_tail=bytes(8) + sequence(*items))
            report = inspect_save(io.BytesIO(raw), order, inventory=True)
            return player_estimate(report, records, tracked)

        result = estimate(entry(15, -10), entry(123, 0, sequence(bytes([22]))))
        self.assertEqual(result["0000000F"]["estimate"], 90)
        rolled = estimate(entry(15, 8, sequence(bytes([46]) + bytes(5))))
        self.assertEqual(rolled["0000000F"]["estimate"], 8)
        self.assertTrue(rolled["0000000F"]["leveled"])
        self.assertEqual(result["0000007B"]["estimate"], 1)
        self.assertEqual(result["00063B42"]["estimate"], 0)
        self.assertIsNone(result["00063B42"]["adjustment"])
        ore = estimate(tracked="00071cf3")
        self.assertEqual(ore["00071CF3"]["estimate"], 0)
        self.assertNotIn("00063B42", ore)
        self.assertIsNone(estimate(entry(15, -101)))
        self.assertIsNone(estimate(entry(15, -10), entry(15, 10)))
        self.assertIsNone(estimate(entry(15, 1), order=ORDER[:-1]))
        self.assertIsNone(estimate(entry(321, 1)))
        records["Skyrim.esm:0000007B"].kind = b"LVLI"
        self.assertIsNone(estimate(entry(15, 1)))

    def test_signed_deltas_and_zero_worn_with_actor_metadata(self):
        actor_data = sequence(bytes([136]) + sequence(bytes(7), bytes(7)), bytes([112]) + bytes(3))
        outfit = sequence(bytes([142]) + bytes(3), bytes([149]) + bytes(7))
        worn = sequence(bytes([22]))
        items = sequence(entry(15, -17), entry(0xABCD, 0, outfit, worn))
        purse = change(0x413487, 0x20, 1, bytes(8) + sequence(entry(15, 3)), compressed=True)
        chest = change(0x478C0B, 0x20, 0, sequence(entry(15, 8)), compressed=True)
        raw = save(compressed=True, player_flags=0x80000020,
                   player_tail=bytes(8) + actor_data + items, extra=(purse, chest))
        self.assertNotIn("inventory_changes", inspect_save(io.BytesIO(raw), ORDER))
        result = inspect_save(io.BytesIO(raw), ORDER, inventory=True)
        self.assertEqual(result["xyz"], [-7.5, 12.0, 0.25])
        self.assertEqual(result["inventory_changes"], {
            "player": {"status": "decoded", "entries": [
                {"id": "0000000F", "delta": -17, "worn": False},
                {"id": "0000ABCD", "delta": 0, "worn": True},
            ]},
            "purse": {"status": "decoded", "entries": [{"id": "0000000F", "delta": 3, "worn": False}]},
            "chest": {"status": "decoded", "entries": [{"id": "0000000F", "delta": 8, "worn": False}]},
        })

    def test_missing_record_no_inventory_and_empty_list_are_distinct(self):
        unrelated = change(0x410001, 0x20, 1, bytes(8) + sequence(entry(15, 999)))
        chest = change(0x478C0B, 0x20, 0, sequence())
        raw = save(player_tail=bytes(8), extra=(unrelated, chest))
        result = inspect_save(io.BytesIO(raw), ORDER, inventory=True)
        self.assertEqual(result["inventory_changes"], {
            "player": {"status": "no_inventory", "entries": None},
            "purse": None,
            "chest": {"status": "decoded", "entries": []},
        })

    def test_unknown_late_tag_discards_only_affected_holding(self):
        bad = sequence(entry(15, 18), entry(0xAC, -1, sequence(bytes([22]), bytes([255]))))
        purse = change(0x413487, 0x20, 1, bytes(8) + bad)
        chest = change(0x478C0B, 0x20, 0, sequence(entry(15, -2)))
        raw = save(player_tail=bytes(8), extra=(purse, chest))
        result = inspect_save(io.BytesIO(raw), ORDER, inventory=True)
        changes = result["inventory_changes"]
        self.assertEqual(changes["purse"], {"status": "unsupported", "entries": None})
        self.assertEqual(changes["chest"]["entries"], [{"id": "0000000F", "delta": -2, "worn": False}])
        self.assertEqual(result["quests"]["MQ101"]["stages"], {10: 1, 900: 1})


class PlacedItemTests(unittest.TestCase):
    placement = {"ref": "00001234", "item": "00005678", "owner": "Skyrim.esm:0005A665"}
    position = (0x4133C9).to_bytes(3, "big") + bytes(24)

    def snapshot(self, *extra, count=0, cell=0x133C9):
        purse = change(0x413487, 0x20, 1, bytes(8) + sequence())
        chest = change(0x478C0B, 0x20, 0, sequence())
        raw = save(cell=cell, player_flags=0x20, extra=(purse, chest, *extra),
                   player_tail=bytes(8) + sequence(entry(0x5678, count)))
        return inspect_save(io.BytesIO(raw), ORDER, inventory=True, placement=self.placement)

    def test_placed_purchase_preserves_three_inventory_result(self):
        first = change(0x401234, 4, 0, self.position + sequence(b"x"))
        last = change(0x401234, 5, 0, self.position + sequence() + pack("<IH", 0x23, 0), True)
        before, after = self.snapshot(first), self.snapshot(last, count=1)
        item = self.placement["item"]
        delta = saved_differences(before, after, item)
        after["adjustment_net"] = adjustment_net(delta, item)
        result = compare_placement(before, after)
        self.assertFalse(result["previous_state"]["deleted"])
        self.assertTrue(after["placed_item"]["state"]["deleted"])
        self.assertEqual(after["adjustment_net"][item], 1)
        self.assertEqual(result["nondeleted_change"], -1)
        self.assertEqual(result["item_net_including_placement"], 0)
        self.assertEqual(compare_placement(after, after)["nondeleted_change"], 0)
        after["adjustment_net"][item] = None
        self.assertIsNone(compare_placement(before, after)["item_net_including_placement"])

    def test_incomplete_or_unrelated_placement_is_unknown(self):
        normal = change(0x401234, 4, 0, self.position + sequence())
        before = self.snapshot(normal)
        for after in (self.snapshot(), self.snapshot(normal, cell=0x3C),
                      self.snapshot(change(0x401234, 5, 0, self.position + sequence() + bytes(5))),
                      self.snapshot(change(0x401234, 4, 0, self.position + sequence() + b"x")),
                      self.snapshot(change(0x401234, 0x84, 0, self.position + sequence()))):
            after["adjustment_net"] = {"00005678": 1}
            result = compare_placement(before, after)
            self.assertIsNone(result["nondeleted_change"])
            self.assertIsNone(result["item_net_including_placement"])
        with self.assertRaises(ValueError):
            self.snapshot(normal, normal)
        with self.assertRaises(ValueError):
            inspect_save(io.BytesIO(save()), ORDER[:-1], placement=self.placement)

    def test_check_winning_placement_before_counting_one_unit(self):
        fields = {b"NAME": [pack("<I", 0x5678)], b"XOWN": [pack("<I", 0x5A665)],
                  b"DATA": [bytes(24)]}

        def placed(data, flags=0):
            return Record("Skyrim.esm:00001234", b"REFR", "Skyrim.esm", (), data, flags, b"CELL")

        with patch("c2_save.iter_records", return_value=[placed(fields)]) as records:
            self.assertEqual(loose_item(ORDER, "00001234", "00005678"), self.placement)
            for override in (placed(fields, 0x20), placed({**fields, b"XCNT": [pack("<I", 2)]}),
                             placed({**fields, b"NAME": [pack("<I", 1)]}),
                             placed({**fields, b"XOWN": [pack("<I", 1)]})):
                records.return_value = [placed(fields), override]
                with self.assertRaises(ValueError):
                    loose_item(ORDER, "00001234", "00005678")


class SaveTests(unittest.TestCase):
    def test_saved_clock_includes_fractional_days_across_midnight(self):
        def snapshot(days, hour):
            clock = sequence(b"\x40\x00\x38" + pack("<f", hour),
                             b"\x40\x00\x39" + pack("<f", days))
            return inspect_save(io.BytesIO(save(globals_table=clock)), ORDER)

        before, after = snapshot(1.875, 21), snapshot(4.125, 3)
        self.assertEqual(elapsed_hours(before, after), 54)
        self.assertEqual(elapsed_hours(after, after), 0)
        self.assertIsNone(elapsed_hours(after, before))
        for bad in (snapshot(1, 6), snapshot(0, 24), snapshot(float("nan"), 0),
                    snapshot(-1, 0), snapshot(1, float("inf"))):
            self.assertIsNone(elapsed_hours(before, bad))

    def test_clock_missing_duplicate_or_malformed_leaves_inventory_usable(self):
        hour = b"\x40\x00\x38" + pack("<f", 12)
        days = b"\x40\x00\x39" + pack("<f", 0.5)
        for block in (None, sequence(hour), sequence(days, hour, days), sequence(hour, days)[:-1]):
            raw = save(globals_table=block, player_flags=0x20, player_tail=bytes(8) + sequence())
            report = inspect_save(io.BytesIO(raw), ORDER, inventory=True)
            self.assertIsNone(report["game_days"])
            self.assertEqual(report["inventory_changes"]["player"]["status"], "decoded")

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

    def test_outdoor_distances_use_teleport_and_trader_door(self):
        result = inspect_save(io.BytesIO(save()), ORDER)
        link = pack("<I3f", 0x5EB06, -4.5, 16.0, 0.25)
        door = Record("Skyrim.esm:00091608", b"REFR", "Skyrim.esm", (), {b"XTEL": [link]})
        trader = Record("Skyrim.esm:0001341F", b"REFR", "Skyrim.esm", (),
                        {b"DATA": [pack("<3f", -7.5, 14.0, 0.25)]})
        with patch("c2_save.iter_records", return_value=[door, trader]):
            self.assertEqual(distances(result, ORDER), (5.0, 2.0))
            self.assertEqual(distances(dict(result, world=123), ORDER), (None, None))
            self.assertEqual(distances(dict(result, same_order=False), ORDER), (None, None))
            door.flags = 0x20
            self.assertEqual(distances(result, ORDER), (None, 2.0))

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
            for slot in ("Quicksave", "Quicksave0"):
                quick = isolated / (slot + "_test.ess")
                quick.touch()
                self.assertEqual(checkpoint(isolated, slot), quick)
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
