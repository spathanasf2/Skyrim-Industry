"""Synthetic world group labels and distances. No installed assets required."""

from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
import unittest

from records import DELETED
from roadside import scan
from tests.test_compare_merchants import field
from tests.test_map_sources import chest, group, plugin, record


def named(kind, number, label):
    return record(kind, number, field(b"EDID", label.encode() + b"\0"))


def world(number, *children):
    # The intermediate groups intentionally carry unrelated labels.
    cell = group(pack("<I", 77), group(pack("<I", 77), b"".join(children), 9), 6)
    return group(pack("<I", number), group(bytes(4), cell, 4), 1)


def ref(key, base=21, x=0, y=0, z=0, flags=0, extra=b""):
    data = field(b"DATA", pack("<6f", x, y, z, 0, 0, 0)) if x is not None else b""
    return record(b"REFR", key, field(b"NAME", pack("<I", base)) + data + extra, flags)


class RoadsideTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.order = self.root / "order.txt"
        self.order.write_text("Skyrim.esm\nPatch.esp\n", encoding="utf-8")
        self.master = self.root / "Skyrim.esm"
        self.patch = self.root / "Patch.esp"
        self.patch.write_bytes(plugin(masters=["Skyrim.esm"]))

    def build(self, *urns, other=b"", road=None, names=b""):
        if road is None:
            road = ref(40, 30)
        self.master.write_bytes(plugin(
            group(b"MISC", named(b"MISC", 15, "Gold001")), chest(10),
            group(b"STAT", named(b"STAT", 30, "RoadCurveTurn") + named(b"STAT", 31, "RoadSignPost")
                  + named(b"STAT", 32, "MapMarker")),
            group(b"WRLD", named(b"WRLD", 10, "Tamriel") + named(b"WRLD", 11, "Other") + names
                  + world(10, road, *urns)), other))

    def test_cumulative_three_dimensional_distance_without_rounding(self):
        self.build(ref(50, x=512), ref(51, y=-1024), ref(52, z=2048), ref(53, z=2048.125),
                   ref(54, 31, z=2048), ref(55, 32, x=1, extra=field(b"EDID", b"Place\0")),
                   ref(56, 32, x=512))
        result = scan(self.root, self.order)
        self.assertEqual([r["fixed_entry"] for r in result["bands"]], [1, 2, 3])
        self.assertEqual(result["road_pieces"], 1)
        self.assertEqual(result["counts"]["marker_unnamed"], 1)
        self.assertEqual(result["counts"]["compared"], 4)
        closest = result["candidates"][0]
        self.assertEqual(closest["nearest_named_marker"]["editor_id"], "Place")
        self.assertEqual(closest["road"]["distance"], 512)

    def test_exclude_interiors_other_worlds_and_missing_world_ids(self):
        self.build(ref(50), other=group(b"CELL", ref(60))
                   + group(b"WRLD", world(11, ref(61)) + world(90, ref(62)) + ref(63)))
        result = scan(self.root, self.order)
        self.assertEqual(result["placements"], 5)
        self.assertEqual([result["counts"][k] for k in ("cell", "other_world", "unknown_world",
                                                        "compared")], [1, 1, 2, 1])
        self.assertIsNone(result["candidates"][0]["nearest_named_marker"])

    def test_exclude_restricted_and_invalid_positions(self):
        self.build(ref(50, flags=0x800), ref(51, extra=field(b"XESP", bytes(8))),
                   ref(52, x=None), ref(53, z=float("nan")), ref(54, extra=field(b"DATA", bytes(24))),
                   ref(55, 30, flags=0x800), ref(56, 30, z=float("inf")))
        result = scan(self.root, self.order)
        self.assertEqual(result["counts"]["gated"], 2)
        self.assertEqual(result["counts"]["invalid_position"], 3)
        self.assertEqual(result["counts"]["road_excluded"], 2)
        self.assertEqual(result["candidates"], [])

    def test_last_placement_wins_across_worlds_and_masters(self):
        self.build(ref(50), ref(51), ref(52), ref(53))
        self.patch.write_bytes(plugin(
            group(b"WRLD", world(10, ref(50, flags=DELETED), ref(51, 31), ref(52, z=777),
                                 ref(0x01000001, x=15)) + world(11, ref(53))),
            masters=["Skyrim.esm"]))
        before = [p.read_bytes() for p in (self.master, self.patch)]
        first = scan(self.root, self.order)
        self.assertEqual(first, scan(self.root, self.order))
        self.assertEqual(before, [p.read_bytes() for p in (self.master, self.patch)])
        self.assertEqual(first["placements"], 3)
        self.assertEqual(first["counts"]["other_world"], 1)
        self.assertEqual([(x["key"], x["road"]["distance"]) for x in first["candidates"]],
                         [("Patch.esp:00000001", 15), ("Skyrim.esm:00000034", 777)])

    def test_missing_road_and_ambiguous_world_are_unknown(self):
        self.build(ref(50), road=b"")
        with self.assertRaisesRegex(ValueError, "no usable"):
            scan(self.root, self.order)
        self.build(ref(50), names=named(b"WRLD", 12, "Tamriel"))
        with self.assertRaisesRegex(ValueError, "one winning"):
            scan(self.root, self.order)
