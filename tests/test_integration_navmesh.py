"""Walk maps, tried on invented rooms. No game data."""

import copy
import dataclasses
import json
import math
import struct
import unittest

from integration import branch_plugin, esp, navmesh
from integration.navmesh import DOORWAY, FOUND, PREFERRED, Mesh, decode, encode, faults, geometry, info
from records import COMPRESSED
from tests.test_integration_branch_plugin import COMPILED, SITE, invented, number, record
from tests.test_integration_test_plugins import Contents


ROOM, DOOR = 0x01000830, 0x01000901
# Two rooms, 100 wide, and a passage of 20 between them
CORNERS = [(0, 0, 0), (100, 0, 0), (100, 40, 0), (100, 60, 0), (100, 100, 0), (0, 100, 0),
           (120, 40, 8), (120, 60, 8), (120, 0, 8), (220, 0, 8), (220, 100, 8), (120, 100, 8)]
TRIANGLES = [(0, 1, 2), (0, 2, 3), (0, 3, 5), (3, 4, 5), (2, 6, 7), (2, 7, 3), (6, 8, 9), (6, 9, 7), (7, 9, 10),
             (7, 10, 11)]


def rooms(**more):
    return geometry(CORNERS, TRIANGLES, ROOM, **more)


def sheet(n, size=10.0):
    """A square floor of n by n tiles, two triangles each."""
    corners = [(x * size, y * size, 0.0) for y in range(n + 1) for x in range(n + 1)]
    triangles = []
    for first in (y * (n + 1) + x for y in range(n) for x in range(n)):
        triangles += [(first, first + 1, first + n + 2), (first, first + n + 2, first + n + 1)]
    return corners, triangles


class GeometryTests(unittest.TestCase):
    def test_two_rooms_hang_together(self):
        walk = rooms(doors=[(50, 10, 5, DOOR)])
        self.assertEqual(faults(walk), [])
        self.assertEqual(len(navmesh.pieces(walk)), 1)
        self.assertEqual(walk.tris[1][3:6], [0, 5, 2])  # Neighbours over the edges 0-1, 1-2 and 2-0
        self.assertEqual(walk.tris[0][3:6], [-1, -1, 1])
        self.assertEqual(walk.doors, [(0, DOOR)])
        self.assertEqual([tri[6] for tri in walk.tris], [FOUND | DOORWAY] + [FOUND] * 9)

    def test_bytes_survive_a_round_trip(self):
        walk = rooms(doors=[(50, 10, 5, DOOR)])
        data = encode(walk)
        self.assertEqual(decode(data), walk)
        self.assertEqual(encode(decode(data)), data)
        self.assertEqual(data[:20], struct.pack("<5I", 12, 0xA5E9A03C, 0, ROOM, len(CORNERS)))
        for broken in (data[:-1], data + b"\0", b"\x0b" + data[1:], data[:4] + bytes(4) + data[8:]):
            with self.assertRaises(ValueError):
                decode(broken)

    def test_grid_names_every_triangle_that_touches_a_square(self):
        for n, size in ((2, 1), (3, 2), (5, 3), (7, 3), (20, 12)):
            corners, triangles = sheet(n)
            walk = geometry(corners, triangles, ROOM)
            self.assertEqual((walk.size, walk.step), (size, tuple([navmesh._single(10 * n / size)] * 2)))
            self.assertEqual(faults(walk), [])
            for x, y in ((1, 2), (10 * n - 1, 3), (5 * n + .5, 5 * n + .7), (10 * n, 10 * n)):
                square = min(int(y / walk.step[1]), size - 1) * size + min(int(x / walk.step[0]), size - 1)
                self.assertIn(navmesh.under(walk, x, y, 0), walk.grid[square])

    def test_entry_follows_from_the_map(self):
        walk = rooms(doors=[(50, 10, 5, DOOR)], flags=[PREFERRED] * 5 + [0] * 5)
        entry = info(walk, 0x01000833)
        self.assertEqual(entry.share, .5)
        self.assertEqual(entry.doors, [DOOR])
        self.assertEqual(entry.at, tuple(navmesh._single(math.fsum(axis) / 12) for axis in zip(*CORNERS)))
        self.assertEqual((entry.flags, entry.island, entry.world, entry.cell), (0, (), 0, ROOM))
        self.assertEqual(navmesh.decode_info(navmesh.encode_info(entry)), entry)
        lost = info(walk, 0x01000834, main=False)
        self.assertEqual((lost.flags, lost.island[2]), (0x20, TRIANGLES))
        self.assertEqual(navmesh.decode_info(navmesh.encode_info(lost)), lost)

    def test_links_to_other_maps_are_listed_by_preference(self):
        walk = rooms()
        walk.links = [(0, 0x111, 5), (0, 0x222, 6), (0, 0x222, 7)]
        for link, (t, e) in enumerate(((0, 0), (3, 1), (8, 1))):
            walk.tris[t][3 + e], walk.tris[t][6] = link, walk.tris[t][6] | 1 << e
        walk.tris[0][6] |= PREFERRED
        self.assertEqual(faults(walk), [])
        self.assertEqual((info(walk, 1).wanted, info(walk, 1).merged), ([0x111], [0x222]))

    def test_one_more_door_changes_nothing_else(self):
        walk, more = (rooms(doors=[(50, 10, 5, DOOR)]) for _ in range(2))
        self.assertEqual(navmesh.add_door(more, 200, 50, 0, DOOR + 1), 8)
        self.assertEqual((more.doors, faults(more)), ([(0, DOOR), (8, DOOR + 1)], []))
        more.doors.pop()
        more.tris[8][6] ^= DOORWAY
        self.assertEqual(more, walk)

    def test_a_door_needs_ground_in_front_of_it(self):
        for place in ((110, 20, 0), (50, 10, 200)):
            with self.assertRaisesRegex(ValueError, "nobody can walk"):
                rooms(doors=[(*place, DOOR)])

    def test_mistakes_are_found(self):
        def spoil(change, words):
            walk = rooms(doors=[(50, 10, 5, DOOR)])
            change(walk)
            self.assertIn(words, faults(walk))

        spoil(lambda w: w.tris[0].__setitem__(slice(0, 3), (1, 0, 2)), "a triangle runs clockwise")
        spoil(lambda w: w.tris[0].__setitem__(5, -1), "two triangles share an edge and do not know it")
        spoil(lambda w: w.tris[0].__setitem__(5, 4), "neighbours disagree about their edge")
        spoil(lambda w: w.tris[0].__setitem__(6, FOUND), "door triangles and door flags disagree")
        spoil(lambda w: w.tris[0].__setitem__(6, FOUND | DOORWAY | 0x8000), "an unknown triangle flag")
        spoil(lambda w: w.verts.append((5.0, 5.0, 0.0)), "a corner that nobody uses")
        spoil(lambda w: w.grid.__setitem__(0, w.grid[0][1:]),
              "a triangle in no square, or a square with one that does not exist")
        spoil(lambda w: setattr(w, "size", 2), "a wrong number of squares")
        spoil(lambda w: setattr(w, "low", (0.0, 0.0, 1.0)), "wrong bounds")
        self.assertEqual(faults(Mesh()), ["no ground"])
        with self.assertRaisesRegex(ValueError, "same side of an edge"):
            geometry(CORNERS, [*TRIANGLES, (0, 1, 3)], ROOM)


class PluginTests(unittest.TestCase):
    """The branch with a walk map."""

    @classmethod
    def setUpClass(cls):
        corners = [(x, y, 0) for x, y in ((-90, -590), (90, -590), (90, 90), (-90, 90))]
        entries = [navmesh.encode_info(entry) for entry in (navmesh.Info(5, cell=6), navmesh.Info(7, doors=[8]))]
        cls.stock = invented() | {
            "walk": {"corners": corners, "triangles": [[0, 1, 2], [0, 2, 3]]}, "maps": record(navmesh.NAVI, b"NAVI", {
                b"NVER": [b"\x0c\0\0\0"], b"NVMI": entries, b"NVPP": [b"roads"]})}
        cls.files = branch_plugin.build(SITE, cls.stock, COMPILED)
        cls.found = Contents(cls.files)

    def test_map_door_and_list_name_each_other(self):
        record = self.found.rows[0x01000833]
        walk = decode(record.first(b"NVNM"))
        self.assertEqual((record.kind, record.flags, record.groups[-1]), (b"NAVM", COMPRESSED, (esp.TEMPORARY, ROOM)))
        self.assertEqual((walk.cell, faults(walk)), (ROOM, []))
        (triangle, door), = walk.doors
        self.assertEqual(door, 0x01000000 | number("ExitDoor"))
        names = [tag for tag, _ in self.found.rows[door].fields]
        self.assertEqual(names[names.index(b"XTEL") + 1], b"XNDP")
        self.assertEqual(self.found.rows[door].first(b"XNDP"), struct.pack("<IHH", 0x01000833, triangle, 0))
        listing = self.found.rows[navmesh.NAVI]
        # Only ours. The game adds up what all files say, so the streets keep what they have
        self.assertEqual([tag for tag, _ in listing.fields], [b"NVER", b"NVMI", b"NVPP"])
        self.assertEqual(listing.first(b"NVPP"), b"roads")
        self.assertEqual(navmesh.decode_info(listing.first(b"NVMI")), info(walk, 0x01000833))

    def test_a_second_room_with_a_walk_map_joins_the_same_list(self):
        """The bank's house is a room of the game, whose own map we replace under its number."""
        builder = branch_plugin.Builder(SITE, self.stock)
        builder.build()
        cell, number = builder.plugin.interior(0xEEE, "House"), builder.raw("0C8399")
        door = dict(name="Door", id="EEF", arrive=[(0, 0, 0), (0, 0, 0)])
        builder.learn([door])
        walk = builder.walk_map(self.stock["walk"], cell, [door], number)
        self.assertEqual(builder.portals["Door"], (number, walk.doors[0][0]))
        builder.join(cell, number, walk)
        rows = [navmesh.decode_info(data) for tag, data in builder.plugin.records[navmesh.NAVI].fields
                if tag == b"NVMI"]
        self.assertEqual([(row.mesh, row.cell) for row in rows], [(0x01000833, ROOM), (0x0C8399, cell)])
        self.assertEqual(rows[1].doors, [builder.raw("Door")])
        self.assertEqual(builder.plugin.records[number].kind, b"NAVM")

    def test_a_map_on_which_people_would_be_stuck_is_refused(self):
        def upside_down(walk):
            for triangle in walk["triangles"]:
                triangle.reverse()

        def apart(walk):  # A second room without a way to it
            walk["corners"] += [(500, 0, 0), (600, 0, 0), (500, 90, 0)]
            walk["triangles"].append([4, 5, 6])

        def too_small(walk):  # Nothing is left where the door leads
            walk["triangles"].pop(0)
            walk["corners"].pop(1)
            walk["triangles"][0] = [0, 1, 2]

        for change, reason in ((upside_down, "runs clockwise"), (apart, "nobody can reach"),
                               (too_small, "nobody can walk at")):
            stock = dict(self.stock, walk=copy.deepcopy(self.stock["walk"]))
            change(stock["walk"])
            with self.subTest(reason), self.assertRaisesRegex(ValueError, reason):
                branch_plugin.build(SITE, stock, COMPILED)

    def test_a_list_that_names_a_missing_map_or_door_is_refused(self):
        """Then people outside could not plan a way in, and nobody would hear of it."""
        for change in (dict(mesh=0x010008FF), dict(doors=[0x010008FF]), dict(cell=0x010008FF)):
            contents = esp.load(self.files[branch_plugin.NAME])
            listing = next(row for row in contents.records if row.kind == b"NAVI")
            entry = navmesh.decode_info(listing.fields[1][1])
            listing.fields[1] = b"NVMI", navmesh.encode_info(dataclasses.replace(entry, **change))
            with self.subTest(change), self.assertRaisesRegex(ValueError, "missing form 010008FF in b'NVMI'"):
                esp.check(esp.dump(contents))


class BankTests(unittest.TestCase):
    """The two maps that the mod ships with: that of the house, and that of the rooms in which the bank began."""

    def test_each_is_one_sound_piece_and_that_of_the_house_reaches_every_place(self):
        """Every place of the camera, every mark of the staff and everybody's first place in there lies on it, but for
        the cellar, which has none."""
        site, home, folk = (json.loads(branch_plugin.SITE.with_name(name).read_text(encoding="utf-8"))
                            for name in ("site.json", "house.json", "people.json"))
        for plan, exit in ((site, "ExitDoor"), (home, "HouseDoor")):
            walk = json.loads(branch_plugin.SITE.with_name(plan["walk"]).read_text(encoding="utf-8"))
            door = next(row for row in plan["inside"] if row["name"] == exit)
            bank = geometry(walk["corners"], walk["triangles"], ROOM, [(*door["arrive"][0], DOOR)])
            with self.subTest(exit):
                self.assertEqual(faults(decode(encode(bank))), [])
                self.assertEqual(len(navmesh.pieces(bank)), 1)
        inside = {row["name"] for row in home["inside"]} | {row["name"] for row in folk["markers"]
                                                            if row["cell"] == "Room"}
        places = {stop["title"]: stop["at"] for stop in home["stops"] if stop["near"] in inside
                  and stop["title"] not in ("cellar", "strongroom")}
        places.update((row["name"], row["at"]) for row in (*folk["markers"], *(row["placed"] for row in folk["people"]))
                      if row["cell"] == "Room")
        self.assertGreater(len(places), 19)
        self.assertEqual([title for title, at in places.items() if navmesh.under(bank, *at) is None], [])


if __name__ == "__main__":
    unittest.main()
