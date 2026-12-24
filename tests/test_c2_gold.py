"""Invented inventories across two small synthetic C2 checkpoints."""

import io
import json
from struct import pack
import unittest
from unittest.mock import patch

from c2_gold import compare
from c2_save import inspect_save
from tests.test_c2_save import FULL, LIGHT, ORDER, change, entry, save, sequence


def snapshot(days, *records, cell=0x133C9):
    clock = sequence(b"\x40\x00\x38" + pack("<f", days * 24 % 24),
                     b"\x40\x00\x39" + pack("<f", days))
    return io.BytesIO(save(cell=cell, globals_table=clock, extra=records,
                           player_flags=0x20, player_tail=bytes(8) + sequence()))


def holding(ref, *items, actor=False):
    data = (bytes(8) if actor else b"") + sequence(*items)
    return change(ref, 0x20, int(actor), data, compressed=True)


class GoldTests(unittest.TestCase):
    def test_actor_metadata_keeps_following_inventory_aligned(self):
        ref = b"\x40\x00\x12"
        rank = ref + b"\xff"
        creature = bytes([45]) + ref * 2 + pack("<I", 0)
        for factions in (sequence(), sequence(rank, rank)):
            extras = sequence(bytes([29]), creature, bytes([91]) + factions + rank)
            actor = change(0x413487, 0x60, 1, bytes(8) + extras + sequence(entry(15, 23)))
            result = compare(snapshot(1, holding(0x413487, actor=True)), snapshot(2, actor), ORDER)
            self.assertEqual(result["tracked_changes"]["purse"], 23)

    def test_actor_metadata_rejects_unknown_flags_invalid_references_and_truncation(self):
        stock = sequence(entry(15, 31))
        for data in (sequence(bytes([45]) + bytes(6) + pack("<I", 1)) + stock,
                     sequence(bytes([45]) + bytes(6) + pack("<I", 0x80000000)) + stock,
                     sequence(bytes([45, 0xC0]) + bytes(9)) + stock,
                     sequence(bytes([45]) + bytes(9)),
                     sequence(bytes([91]) + sequence(bytes(4)) + bytes(3)),
                     sequence(bytes([91]) + sequence() + bytes([0xC0, 0, 0, 0])) + stock,
                     sequence(bytes([91, 3])), sequence(bytes([108])) + stock):
            actor = change(0x413487, 0x60, 1, bytes(8) + data)
            self.assertEqual(compare(snapshot(1), snapshot(2, actor), ORDER)["after"]["unsupported"], 1)

    def test_actor_only_tags_remain_unsupported_on_items_and_objects(self):
        for extra in (bytes([29]), bytes([45]) + bytes(10), bytes([91]) + bytes(5)):
            item = entry(15, 31, sequence(extra))
            actor = holding(0x413487, item, actor=True)
            obj = change(0x478C0B, 0x60, 0, sequence(extra) + sequence(entry(15, 31)))
            result = compare(snapshot(1), snapshot(2, actor, obj), ORDER)
            self.assertEqual(result["after"]["unsupported"], 2)

    def test_matching_increase_is_counted_once_without_exporting_identity(self):
        def visit(day, chest, actor):
            return snapshot(day, holding(0x478C0B, entry(15, chest)),
                            holding(0x412345, entry(15, actor), actor=True),
                            holding(0x412346, entry(16, 31)))

        result = compare(visit(1, 50, -8), visit(1.25, 19, 23), ORDER)
        self.assertEqual(result["sought_increase"], 31)
        self.assertEqual(result["exact_matches"], 1)
        self.assertEqual(result["tracked_changes"], {"chest": -31, "player": 0, "purse": None})
        self.assertEqual((result["actors"], result["references"], result["known_net"]), (2, 2, 0))
        for private in ("PrivateHero", "HiddenHut", "Toy.esm", "12345", "xyz", "entries"):
            self.assertNotIn(private, json.dumps(result))

    def test_no_invented_gain_from_missing_unsupported_or_generated_records(self):
        broken = change(0x412340, 0x20, 1, bytes(2))
        absent = change(0x412341, 0, 0, b"")
        other = holding(0x412342, entry(15, 0), entry(15, 31))
        roll = sequence(bytes([46]) + bytes(5))
        before = snapshot(1, broken, absent, other, holding(0x412343), holding(0x800001),
                          holding(0x412344), holding(0x478C0B, entry(15, 31)))
        after = snapshot(2, holding(0x412340, entry(15, 31), actor=True), absent, other,
                         holding(0x412343, entry(15, 31, roll)), holding(0x800001, entry(15, 31)),
                         holding(0x412345, entry(15, 31)), holding(0x478C0B))
        result = compare(before, after, ORDER)
        self.assertEqual(result["before"]["missing"], 1)
        self.assertEqual(result["after"]["missing"], 1)
        self.assertEqual(result["before"]["unsupported"], 1)
        self.assertEqual(result["after"]["duplicate_items"], 1)
        self.assertEqual(result["excluded"], dict(missing_record=2, both_without_inventory=1,
                                                 neither_decoded=1, decoded_only_before=0,
                                                 decoded_only_after=1, generated=1, changed_stack_type=1))
        self.assertEqual(result["compared"] + sum(result["excluded"].values()), result["records_in_union"])
        self.assertEqual((result["exact_matches"], result["increases"], result["known_net"]), (0, 0, -31))

    def test_unavailable_chest_has_no_search_target(self):
        result = compare(snapshot(1, holding(0x478C0B)), snapshot(2), ORDER)
        for key in ("sought_increase", "exact_matches"):
            self.assertIsNone(result[key])

    def test_reject_duplicate_references_wrong_order_cell_or_clock(self):
        site = holding(0x412345)
        for end in (snapshot(2, site, site), snapshot(1), snapshot(2, cell=0x3C)):
            with self.assertRaises(ValueError):
                compare(snapshot(1), end, ORDER)
        with self.assertRaises(ValueError):
            compare(snapshot(1), snapshot(2), ORDER[:-1])

    def test_slot_groups_stay_private_and_must_match_even_when_both_orders_pass(self):
        self.assertNotIn("plugin_groups", inspect_save(snapshot(1), ORDER))
        with patch("tests.test_c2_save.FULL", FULL[:-1]), patch("tests.test_c2_save.LIGHT", FULL[-1:] + LIGHT):
            regrouped = snapshot(2)
        self.assertTrue(inspect_save(regrouped, ORDER)["same_order"])
        regrouped.seek(0)
        with self.assertRaises(ValueError):
            compare(snapshot(1), regrouped, ORDER)
