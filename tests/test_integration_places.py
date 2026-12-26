"""Where everything stands: the bank's house and the way there, the smithy's shelf and the mine.

How it looks, only pictures can tell. What can be measured is kept here. The ground comes from the terrain and the walk
maps of an installed Skyrim, and the shelf needs its Creation Kit. Without them those tests are skipped.
"""

from hashlib import sha256
from itertools import accumulate, combinations
import json
import math
from operator import sub
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from counter_plugin import _field as field
from integration import assembly, esp, house, law, mine, navmesh, rehearse, session_house, signpaint
from integration.branch_plugin import BOARD, IDS, NO_RESPAWN, PLANKS, SITE, STRONGBOX, TEXTS, Builder, build
from integration.build_counter import installed_game
from records import iter_records
from tests.test_integration_branch_plugin import SITE as TOWN, invented, record, row
from tests.test_integration_compile import creation_kit
from tests.test_integration_esp import official_file
from tests.test_integration_test_plugins import Contents
from tests.test_map_sources import group, plugin as plugin_file, record as raw_record
from tests.whole_mod import cellar, floor


SITE_PLAN, HOME, PIT, PEOPLE = (json.loads(SITE.with_name(name).read_text(encoding="utf-8"))
                                for name in ("site.json", "house.json", "mine.json", "people.json"))
PLANNED = *SITE_PLAN["inside"], *SITE_PLAN["outside"], *HOME["inside"], *HOME["street"], *HOME["farm"], *PIT["scenery"]
ROWS = {item["name"]: item for item in PLANNED}
STREET = [item for item in (*SITE_PLAN["outside"], *HOME["street"]) if "until" not in item]  # What is there today
FRONT = HOME["street door"]
STOPS = {stop["title"]: stop["at"] for stop in (*HOME["stops"], *SITE_PLAN["stops"], *PIT["stops"])}
SHEETS = {  # Each paper: the board behind it, and where its reader stands. The first is for whoever finds the door shut
    "HoursPage": ("HoursSheet", STOPS["opening hours"]), "HallNoticePage": ("HallNotice", STOPS["notice"]),
    "MovedPage": ("MovedSheet", (24790, -5590, -3005.5)), "StreetNoticePage": ("MineNotice", STOPS["notice 2 reading"]),
    "MineSheetPage": ("MineSheet", STOPS["mine 2 the sheet"])}
# The side from which people get onto a bench or into a bed, seen from the thing itself. Its mesh and its record say so,
# and in the rooms of the game people can walk on this side and hardly ever on the other one
WAYS_IN = {"02E6CF": (0, -1), "03B41E": (-1, 0)}
TABLE = 89.9  # The top of the round table behind the bank's door, measured in its mesh
EYE, REACH = 120, 150  # Of somebody who stands there: how high above the floor, and how far he can use something


class Thing:
    """Something of a plan in its place, with the low and the high corner of its mesh before any turn."""

    def __init__(self, item, low=(0, 0, 0), high=(0, 0, 0)):
        self.name, self.at, self.scale, self.low, self.high = item["name"], item["at"], item.get("scale", 1), low, high
        # The game turns clockwise, around z first, then around y, then around x
        (cx, sx), (cy, sy), (cz, sz) = ((math.cos(angle), math.sin(angle)) for angle in item["turn"])
        self.x, self.y, self.z = zip(  # Where the three axes of the mesh point
            (cy * cz, cy * sz, -sy), (sx * sy * cz - cx * sz, sx * sy * sz + cx * cz, sx * cy),
            (cx * sy * cz + sx * sz, cx * sy * sz - sx * cz, cx * cy))

    def out(self, point):
        """The place in the world of a point of the mesh."""
        return [at + self.scale * dot(axes, point) for at, axes in zip(self.at, zip(self.x, self.y, self.z))]

    def into(self, place):
        """The point of the mesh at a place in the world."""
        away = [a - b for a, b in zip(place, self.at)]
        return [dot(axis, away) / self.scale for axis in (self.x, self.y, self.z)]

    def corners(self):
        """In the world, those at the foot of the mesh first."""
        return [self.out((x, y, z)) for z in (self.low[2], self.high[2]) for x in (self.low[0], self.high[0])
                for y in (self.low[1], self.high[1])]

    def middle(self):
        return self.out([(low + high) / 2 for low, high in zip(self.low, self.high)])

    def holds(self, place, more=0):
        """Is this place inside the box around the mesh, or not more than so many units beside it?"""
        more /= self.scale
        return all(low - more <= at <= high + more for low, at, high in zip(self.low, self.into(place), self.high))


def dot(one, other):
    return sum(a * b for a, b in zip(one, other))


def cuts(plan=PIT):
    """The boxes at the mine, or before the bank, that people walk around."""
    return [Thing(dict(box, turn=(0, 0, box["turn"])), [-side for side in box["half"]], box["half"])
            for box in plan["cuts"]]


class PlanTests(unittest.TestCase):
    """What the plans say, without the game."""

    def test_every_name_and_every_number_stands_for_one_thing(self):
        rows = [*SITE_PLAN["models"], *HOME["models"], *HOME["switches"], *PLANNED, *HOME["cuts"], *PIT["cuts"]]
        rows += [dict(name=f"PlaceOf{item['name']}", id=item["kept"]) for item in (*PLANNED, *PEOPLE["markers"])
                 if "kept" in item]
        names = [*IDS, *mine.IDS, *(item["name"] for item in rows)]
        numbers = [*IDS.values(), *(int(number, 16) for number in mine.IDS.values()),
                   *(int(item["id"], 16) for item in rows)]
        self.assertEqual([name for name in names if names.count(name) > 1], [])
        self.assertEqual([f"{number:X}" for number in numbers if numbers.count(number) > 1], [])

    def test_clerk_and_visitor_reach_the_account_book(self):
        marks, book = {mark["name"]: mark["at"] for mark in PEOPLE["markers"]}, ROWS["AccountBook"]["at"]
        for spot in ("ClerkSpot", "VisitorSpot"):
            self.assertLess(math.dist(marks[spot][:2], book[:2]), 110, spot)
            self.assertTrue(50 < book[2] - marks[spot][2] < 110, spot)  # On the counter, not on the floor

    def test_the_gate_closes_the_strongroom(self):
        """It hangs in the frame that the front of the bars leaves for it, with the lock of the door to the street. The
        way down has the same lock, and the bars go from wall to wall."""
        gate, front, end = (ROWS[name] for name in ("CageGate", "CageFront", "CageEnd"))
        for key in ("at", "turn"):
            self.assertEqual(gate[key], front[key])
        for name in ("CageGate", "WayDown", "HouseDoor"):
            self.assertEqual((ROWS[name]["lock"], ROWS[name]["owner"]), (50, "SIBankers"), name)
        self.assertEqual([ROWS[name]["key"] for name in ("CageGate", "WayDown")], ["SIStrongroomKey"] * 2)
        x, y, z = front["at"]
        self.assertEqual((end["at"], end["turn"]), ([x + 260, y, z], front["turn"]))  # The front is 260 wide
        level = [cellar(x, y - 1), cellar(x + 260 + 132, y - 1)]  # And its end 132
        self.assertEqual((level, cellar(192, y)), ([None, None], z))

    def test_nobody_reaches_the_strongbox_through_the_bars(self):
        """The crosshair goes through them, but only so far."""
        (x, y, z), (_, bars, _) = ROWS["VaultBox"]["at"], ROWS["CageFront"]["at"]
        front = y + 1.7 * STRONGBOX[2][1]
        self.assertGreater(bars - front, session_house.REACH + 40)
        self.assertGreater(ROWS["WayUp"]["arrive"][0][1], bars)  # And whoever comes down stands before them
        self.assertEqual(cellar(x, y), ROWS["CageTable"]["at"][2])

    def test_nothing_in_the_hall_tells_where_the_coin_is(self):
        """No bars, no box, and no trapdoor before the eyes of a customer: from all the floor before the counters the
        wall of the office hides it, even while the door in that wall stands open."""
        above = {item["form"] for item in HOME["inside"] if item["at"][2] > -1000}
        self.assertFalse(above & {"SIStrongbox", "SICageGate", "SISack", "040BB0", "040BB1", "08F614"})
        x, y, _ = ROWS["WayDown"]["at"]
        wall, doorway = 64, (496 - 66, 496 + 66)  # The stock door 0C8397, whose wings are 66 wide
        customers = [(east, north) for east in range(-440, 60, 8) for north in range(-380, 200, 8)
                     if floor(east, north) is not None]
        self.assertGreater(len(customers), 1000)
        for east, north in customers:
            for corner in ((x + i, y + j) for i in (-38, 38) for j in (-38, 38)):
                crosses = north + (corner[1] - north) * (wall - east) / (corner[0] - east)
                self.assertFalse(doorway[0] < crosses < doorway[1], (east, north))

    def test_nobody_above_hears_or_sees_what_goes_on_below(self):
        """The game lets people notice each other over 2,500 units at most (fSneakMaxDistance in Skyrim.esm)."""
        self.assertGreater(min(mark["at"][2] for mark in PEOPLE["markers"] if mark["cell"] == "Room")
                           - ROWS["CageFront"]["at"][2] - 236, 2500)  # From the ceiling of the cellar

    def test_a_room_in_which_the_bank_began_keeps_nothing_that_belongs_to_the_town(self):
        """Its boxes and books are in the house. Its doors lead there, so nobody is locked in."""
        old = {item["name"]: item for item in SITE_PLAN["inside"]}
        self.assertFalse({"VaultBox", "AccountBook"} & old.keys())
        self.assertEqual(old["ExitDoor"]["leads_to"], "FrontDoor")
        self.assertFalse({"lock", "key", "owner"} & old["ExitDoor"].keys())

    def test_miners_face_what_they_dig(self):
        veins = [row["at"] for name, row in ROWS.items() if name.startswith("MineVein")]
        for mark in (mark for mark in PEOPLE["markers"] if mark["name"].startswith("PitSpot")):
            x, y, _ = mark["at"]
            east, north = min(((at[0] - x, at[1] - y) for at in veins), key=lambda way: math.hypot(*way))
            ahead = math.radians(mark["heading"])
            self.assertGreater((math.sin(ahead) * east + math.cos(ahead) * north) / math.hypot(east, north), 0.7)

    def test_every_sheet_is_nailed_flat_and_can_be_read_where_people_stand(self):
        """A wrong turn shows the back of a paper, which nobody can see, or a board that sticks out like a flag."""
        shapes = {item["name"]: (item["low"], item["high"]) for item in SITE_PLAN["models"] if "low" in item}
        shapes.update(SINoticeSheet=PLANKS[1:], SIHoursSheet=PLANKS[1:], SIMovedSheet=PLANKS[1:])
        for name, (behind, reader) in SHEETS.items():
            with self.subTest(name):
                paper, board = Thing(ROWS[name]), Thing(ROWS[behind], *shapes[ROWS[behind]["form"]])
                sight = [b - a for a, b in zip(paper.at, (*reader[:2], reader[2] + EYE))]
                self.assertLess(math.hypot(*sight), REACH)
                self.assertGreater(dot(paper.z, sight) / math.hypot(*sight), 0.75)  # He does not see it from the side
                self.assertGreater(paper.y[2], 0.99)  # The writing is upright
                _, axis = min(zip(map(sub, board.high, board.low), (board.x, board.y, board.z)))  # The thin side
                self.assertGreater(abs(dot(paper.z, axis)), 0.999)
                front = max(dot(paper.z, corner) for corner in board.corners())
                self.assertTrue(-2 < dot(paper.z, paper.at) - front < 1)
                self.assertTrue(board.holds(paper.at, 1))

    def test_sheets_in_the_dark_have_a_light_before_them(self):
        """In the hall, and in the arch, where whoever knew the old door looks for it. Else both are nearly black."""
        for page, light in (("HallNoticePage", "HallNoticeLight"), ("MovedPage", "MovedLight")):
            at, lamp, reader = ROWS[page]["at"], ROWS[light]["at"], SHEETS[page][1]
            self.assertLess(math.dist(at, lamp), 130, page)
            self.assertGreater(dot([a - b for a, b in zip(lamp, at)], [a - b for a, b in zip(reader[:2], at)]), 0, page)
            self.assertEqual(ROWS[light].get("follows"), ROWS[page].get("follows"), page)

    def test_the_signs_on_the_way_have_a_light_straight_before_their_boards(self):
        """On the side from which people come. At night both were nearly black: one light shone past its board, and the
        other sign had none."""
        for sign, light, viewer in (("RoadSign", "RoadLight", "bank 1 from the street"),
                                    ("MarketSign", "MarketLight", "bank 2 from the market")):
            with self.subTest(sign):
                board = Thing(ROWS[sign])
                middle = board.out((0, 49, -50))  # It hangs beside the post, below the beam
                ways = [[a - b for a, b in zip(there, middle)] for there in (ROWS[light]["at"], STOPS[viewer])]
                lamp, eye = (dot(board.x, way) / math.hypot(*way) for way in ways)
                self.assertGreater(lamp * math.copysign(1, eye), 0.6)
                self.assertLess(math.hypot(*ways[0]), 100)  # Half of its reach
                self.assertLess(math.dist(ROWS[light]["at"], ROWS[light.replace("Light", "Lantern")]["at"]), 110)

    def test_sign_compass_and_sheet_give_the_bank_one_name(self):
        words, small = signpaint.front.__defaults__
        name = f"{small} {words}".title()
        self.assertEqual(ROWS["BankPlace"]["marker"]["title"], name)
        self.assertTrue(TEXTS["SIHoursText"][0].startswith(name))

    def test_nobody_gets_stuck_between_two_boxes_at_the_mine(self):
        """The walk map leads people through any gap, but they are 36 wide. Boxes are a little larger than things."""
        def beside(box, thing):
            """How far a thing is from a box, seen from above."""
            return min(math.hypot(*(max(low - at, 0, at - high) for low, at, high in zip(
                box.low[:2], box.into(corner), box.high))) for corner in thing.corners())

        for one, other in combinations(cuts(), 2):
            gap = min(beside(one, other), beside(other, one))
            with self.subTest(one.name, other=other.name):
                self.assertTrue(gap == 0 or gap > 25, gap)

    def test_market_keeps_a_free_place_for_a_later_stall(self):
        self.assertEqual([item["name"] for item in STREET
                          if 24200 <= item["at"][0] <= 24630 and -7980 <= item["at"][1] <= -7550], [])


class PainterTests(unittest.TestCase):
    def test_signs_come_out_with_the_same_bytes_each_time(self):
        """These are the signs that have been looked at. Whoever changes them has to look again."""
        self.assertEqual({name: sha256(picture).hexdigest()[:16] for name, picture in signpaint.pictures().items()}, {
            "SignBank.dds": "5125c4d0243d2c08", "SignBankStairs.dds": "19c27cb28222c038",
            "SignBankBack.dds": "7c3ca406b8dc56eb"})

    def test_a_picture_is_one_that_the_game_reads(self):
        """With a smaller one for every distance, down to a single point. Each square of 4 x 4 points takes 8 bytes."""
        with patch.object(signpaint, "SIZE", 8):
            made = signpaint.dds([(255, 0, 0)] * 64)
        self.assertEqual((made[:4], made[84:88], struct.unpack_from("<2I", made, 12)), (b"DDS ", b"DXT1", (8, 8)))
        self.assertEqual((struct.unpack_from("<I", made, 28), len(made)), ((4,), 128 + 8 * (4 + 1 + 1 + 1)))
        self.assertEqual(made[128:136], struct.pack("<HHI", 0xF800, 0xF800, 0))


class MineTests(unittest.TestCase):
    """The records of the mine, out of an invented game."""

    PLAN = {"cells": [dict(name="wilds", cell="000D74", world="00003C", called="Skyrim")],
            "scenery": [row("MineDoor", "E01", "SIShaftDoor", (1, 2, 3)),
                        row("PitBox", "E03", "SIPitStore", (4, 5, 6), owner="SIBankers")],
            "cuts": [dict(name="Cut", id="E10", at=[7, 8, 9], half=[10, 20, 30], turn=1.5)]}
    LAND = {b"EDID": [b"Tamriel\0"], b"FULL": [b"\5\0\0\0"], b"DATA": [b"\0"]}

    def build(self, plan=PLAN, land=(), data=None):
        """The finished plugin. land is what the record of the open land has beside the usual."""
        name, *rest = {**self.LAND, **dict(land)}.items()
        stock = invented() | {
            "PickaxeWallOfTheGame": record(0x0E2BC7, b"FURN", {
                b"EDID": [b"Wall\0"], b"VMAD": [b"gives ore"], b"OBND": [bytes(12)], b"FULL": [b"\1\0\0\0"],
                b"MODL": [b"Wall.nif\0"], b"PNAM": [bytes(4)], b"FNAM": [bytes(2)], b"MNAM": [bytes(4)],
                b"WBDT": [b"\0\xff"]}),
            "ShaftDoorOfTheGame": record(0x037CFE, b"DOOR", {
                b"EDID": [b"Shaft\0"], b"OBND": [b"\3\0" * 6], b"MODL": [b"Shaft.nif\0"], b"FNAM": [b"\0"]}),
            "00003C": record(0x3C, b"WRLD", dict([name, *rest])),
            "000D74": record(0xD74, b"CELL", {b"DATA": [b"\2\0"], b"XCLC": [bytes(12)]}, esp.PERSISTENT_FLAG, 0x3C)}
        builder = Builder(TOWN, stock)
        part = mine.Mine(builder, plan, data)
        builder.build()
        part.add()
        return Contents(builder.plugin.files())

    def test_only_a_miner_finds_ore_at_the_place_to_dig(self):
        wall = self.build(land={b"MHDT": [b"high"]}).names["SIPickaxeWall"]
        self.assertEqual((wall.kind, [tag for tag, _ in wall.fields]), (
            b"FURN", [b"EDID", b"OBND", b"MODL", b"PNAM", b"FNAM", b"MNAM", b"WBDT"]))

    def test_the_crate_belongs_to_the_mine_and_never_refills(self):
        found = self.build(land={b"MHDT": [b"high"]})
        crate, placed = found.names["SIPitStore"], found.rows[0x01000E03]
        self.assertEqual((crate.kind, crate.first(b"DATA"), crate.first(b"CNTO")), (b"CONT", b"\1" + bytes(4), None))
        self.assertEqual(placed.first(b"XOWN"), struct.pack("<I", 0x01000000 | IDS["SIBankers"]))
        self.assertEqual(placed.flags, NO_RESPAWN | esp.PERSISTENT_FLAG)

    def test_the_door_stays_shut_and_can_be_read(self):
        found = self.build(land={b"MHDT": [b"high"]})
        door = found.names["SIShaftDoor"]
        self.assertEqual((door.kind, door.first(b"MODL"), door.first(b"RNAM")), (b"ACTI", b"Shaft.nif\0", b"Look at\0"))
        self.assertEqual(found.script("SIShaftDoor").properties, {"Page": found.names["SIShaftText"].id})

    def test_people_walk_around_what_a_box_covers(self):
        box = self.build(land={b"MHDT": [b"high"]}).rows[0x01000E10]
        self.assertEqual((box.first(b"NAME"), box.first(b"XTRI")), (struct.pack("<I", 0x21), struct.pack("<I", 49)))
        self.assertEqual(struct.unpack("<3f3ffI", box.first(b"XPRM")), (10, 20, 30, 1, 1, 0, struct.unpack(
            "<f", struct.pack("<f", 0.15))[0], 1))
        self.assertEqual(struct.unpack("<6f", box.first(b"DATA")), (7, 8, 9, 0, 0, 1.5))
        with self.assertRaisesRegex(ValueError, "Cut: got an unexpected keyword argument 'hafl'"):
            self.build(dict(self.PLAN, cuts=[dict(self.PLAN["cuts"][0], hafl=[1, 1, 1])]), {b"MHDT": [b"high"]})

    def test_the_copy_of_the_land_holds_what_a_later_file_has_added(self):
        """Ours comes after all official files, so it would hide what one of them brought."""
        def file(more=b"", masters=()):
            land = raw_record(b"WRLD", 0x3C, field(b"EDID", b"Tamriel\0") + more)
            return plugin_file(group(b"WRLD", land), masters=masters)

        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "Skyrim.esm").write_bytes(file())
            (Path(folder) / "Update.esm").write_bytes(file(field(b"MHDT", b"high"), ["Skyrim.esm"]))
            found = self.build(data=Path(folder))
        land, cell = found.rows[0x3C], found.rows[0xD74]
        self.assertEqual(land.fields, [(b"EDID", b"Tamriel\0"), (b"MHDT", b"high"), (b"FULL", b"Skyrim\0"),
                                       (b"DATA", b"\0")])
        self.assertFalse((land.flags | cell.flags) & esp.PARTIAL)


@unittest.skipUnless(creation_kit(), "needs the Creation Kit's compiler and script sources")
class ShelfTests(unittest.TestCase):
    def test_a_blade_hangs_on_the_wall_for_every_five_swords(self):
        """So the wall is bare before the rack is empty, and somebody who passes by can notice."""
        names = "SIBranch", "SIPlayer", "SITeller", "SINotice", "SIForgeBook", "SIShelf", "SIGate", "SISheet"
        scripts = rehearse.compiled(names)
        second = row("Blade2", "9A1", "00BEEF", (5420, 6000, 0), disabled=True)
        town = dict(TOWN, outside=[*TOWN["outside"], second])
        game = rehearse.world(build(town, invented(town), scripts), scripts).game
        crate, *blades = (game.find(f"REFR {number}") for number in ("000983", "0009A0", "0009A1"))
        sword, player = game.find("stock 012EB7"), game.player
        game.settle()
        player.MoveTo(game, crate)
        for swords, hanging in ((9, [1, 0]), (5, [1, 0]), (4, [0, 0]), (0, [0, 0]), (5, [1, 0]), (10, [1, 1])):
            there = crate.items.get(sword, 0)
            giver, taker = (player, crate) if swords > there else (crate, player)
            giver.RemoveItem(game, sword, abs(swords - there), True, taker)
            game.play(0.05)  # Three minutes, in which nobody opens a book
            with self.subTest(swords):
                self.assertEqual([int(not blade.disabled) for blade in blades], hanging)


@unittest.skipUnless(official_file(), "Skyrim SE is not installed")
class GroundTests(unittest.TestCase):
    """The plans on the ground of the installed game."""

    CITY, LAND, BANK, FARM = 0x01A26F, 0x00003C, 0x036ED5, 0x0161EE
    NIMRIEL = 0x0D593E  # Her bed at the farm
    STEP = 32  # Between the spots where the tests try to stand
    # What stands on or hangs from something else of ours. All else in the city was looked at in the running game
    HELD = {"MarketSign": ["MarketPost"], "RoadSign": ["RoadPost"], "Stack5": ["ForgeBox"], "Stack6": ["ForgeBox"],
            "MineSheet": ["MineNoticePost"]}
    ROCKS = {"MinePortal", "MineDoor", "MineVeinW", "MineVeinW2", "MineVeinE"}  # Sunk into the ground and each other

    @classmethod
    def setUpClass(cls):
        """Reads the size of every mesh, the terrain around the mine, and where people walk there and in the city."""
        data = installed_game() / "Data"
        cls.builder = assembly.assemble(data)
        cls.sizes, cls.heights, cls.walks, square = {}, {}, {cls.CITY: [], cls.LAND: [], cls.FARM: []}, None
        near = {(x, y) for x in (2, 3) for y in (-3, -2, -1)}
        for item in iter_records([data / "Skyrim.esm"], {
                b"STAT", b"MSTT", b"FURN", b"CONT", b"DOOR", b"WRLD", b"CELL", b"LAND", b"NAVM"}):
            if item.kind == b"CELL":  # Its terrain and its walk maps follow
                square = struct.unpack_from("<2i", item.fields[b"XCLC"][0]) if b"XCLC" in item.fields else None
            elif item.kind == b"NAVM":
                for payload in item.fields.get(b"NVNM", ()):
                    world, y, x = struct.unpack_from("<Ihh", payload, 8)
                    if world == cls.CITY or world == cls.LAND and (x, y) in near:
                        cls.walks[world].append(navmesh.decode(payload))
                    elif struct.unpack_from("<II", payload, 8) == (0, cls.FARM):
                        cls.walks[cls.FARM].append(navmesh.decode(payload))
            elif item.kind == b"LAND" and item.world_id == cls.LAND and square in near:
                level, *steps = struct.unpack_from("<f1089b", item.fields[b"VHGT"][0])
                for line in range(33):  # A point every 128 units. Each tells how far it is above the one before it
                    level += steps[33 * line]
                    for column, height in enumerate(accumulate(steps[33 * line + 1:33 * line + 33], initial=level)):
                        cls.heights[32 * square[0] + column, 32 * square[1] + line] = 8 * height
            elif b"OBND" in item.fields:
                cls.sizes[int(item.key[-6:], 16)] = item.fields[b"OBND"][0]
        inside = cls.builder.plugin.records[cls.builder.raw(house.WALK_MAP)]  # That of the bank is our own
        cls.walks[cls.BANK] = [navmesh.decode(inside.first(b"NVNM"))]
        cls.things = {name: cls.thing(item) for name, item in ROWS.items()}
        cls.cuts = {cls.LAND: cuts(), cls.CITY: cuts(HOME)}

    @classmethod
    def thing(cls, item):
        """Something of a plan, with the size of its mesh from our own record or from that of the game."""
        base = cls.builder.raw(item["form"])
        own = cls.builder.plugin.records.get(base)
        box = struct.unpack("<6h", own.first(b"OBND") if own else cls.sizes.get(base, bytes(12)))
        return Thing(item, box[:3], box[3:])

    def solids(self, rows):
        """What somebody could bump into: everything but rocks, lamps, marks, and what comes and goes."""
        return [thing for item in rows for thing in [self.things[item["name"]]]
                if any((*thing.low, *thing.high)) and not thing.name.endswith("Light") and thing.name not in self.ROCKS
                and not {"marker", "disabled", "follows"} & item.keys()]

    def ground(self, x, y):
        """The height of the terrain."""
        (i, u), (j, v) = (divmod(place / 128, 1) for place in (x, y))
        south, north = (self.heights[i, line] * (1 - u) + self.heights[i + 1, line] * u for line in (j, j + 1))
        return south * (1 - v) + north * v

    def level(self, world, x, y, z, slack=40):
        """The height at which people walk at a place, or None."""
        found = []
        for walk in self.walks[world]:
            if walk.low[0] <= x <= walk.high[0] and walk.low[1] <= y <= walk.high[1]:
                column, line = (min(int((at - low) / step), walk.size - 1)
                                for at, low, step in zip((x, y), walk.low, walk.step))
                found += [navmesh.height(*navmesh.corners_of(walk, tri), x, y)
                          for tri in walk.grid[line * walk.size + column]]
        return min((level for level in found if level is not None and abs(level - z) <= slack),
                   key=lambda level: abs(level - z), default=None)

    def spots(self, world, start, far, obstacles):
        """Every spot that somebody can walk to from a start, up to so many units away."""
        found, todo = {(0, 0): self.level(world, *start)}, [(0, 0)]
        for i, j in todo:
            for step in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                x, y = (at + self.STEP * count for at, count in zip(start, step))
                if step in found or math.dist((x, y), start[:2]) > far:
                    continue
                z = self.level(world, x, y, found[i, j])
                if z is not None and not any(thing.holds((x, y, z + up), 18) for thing in obstacles
                                             for up in (20, 60, 100)):  # A person is 36 wide
                    found[step] = z
                    todo.append(step)
        return [(start[0] + self.STEP * i, start[1] + self.STEP * j, z) for (i, j), z in found.items()]

    def test_things_stand_on_the_ground_or_hang_on_each_other(self):
        for thing in self.solids(PIT["scenery"]):
            if thing.name not in self.HELD and thing.name not in SHEETS:
                with self.subTest(thing.name):
                    above = [z - self.ground(x, y) for x, y, z in thing.corners()]
                    self.assertLess(max(above[:4]), 5)  # No foot in the air
                    self.assertGreater(max(above[4:]), 10)  # And not buried
        for name, holders in self.HELD.items():
            for holder in holders:
                with self.subTest(name, holder=holder):
                    sides = zip(zip(*self.things[name].corners()), zip(*self.things[holder].corners()))
                    self.assertLess(max(max(min(a) - max(b), min(b) - max(a)) for a, b in sides), 3)

    def test_people_and_visitors_get_where_they_want_to(self):
        """People keep to their walk map, where each box at the mine is a hole. Visitors go around what they see."""
        marks = {**{mark["name"]: mark["at"] for mark in PEOPLE["markers"]}, "DeputyPost": law.POST[0],
                 "BankMark": ROWS["BankMark"]["at"], "beside the trapdoor": ROWS["WayDown"]["arrive"][0]}
        street, door = self.solids(STREET), FRONT["arrive"][0]
        yard = [thing for thing in self.solids(PIT["scenery"]) if thing.name != "MineFire"]  # Its ground counts as mesh
        staff = [mark["name"] for mark in PEOPLE["markers"] if mark["cell"] == "Room"]
        for title, world, start, far, obstacles, goals, used in (
                ("bank", self.CITY, door, 1500, street, ("BankDoorMark", "BankMark"), ("HoursSheet",)),
                # Clerk, runner, guard and watchman, and the foreman and the porter at the counter. They work at the
                # counters, in the office and on the bench, the guard walks round, and she sleeps in her room
                ("house", self.BANK, ROWS["HouseDoor"]["arrive"][0], 1500, (),
                 (*staff, "DeputyPost", "beside the trapdoor"), ("WayDown", "AccountBook", "HallNotice")),
                ("smithy", self.CITY, marks["SmithyMark"], 400, street, ("StrikeSpot", "StrikeArms1", "StrikeArms2"),
                 ("MineNotice", "OrderBook", "ForgeBox", "MineBox")),
                ("crew", self.LAND, marks["MineMark"], 1300, self.cuts[self.LAND],
                 [name for name in marks if name.startswith(("Pit", "Mine", "Berth", "Fire"))], ()),
                ("visitor", self.LAND, marks["MineMark"], 600, yard, (), ("MineSheet", "PitBox", "MineDoor"))):
            spots = self.spots(world, start, far, obstacles)
            for name in goals:
                with self.subTest(title, goal=name):
                    self.assertLess(min(math.dist(marks[name][:2], spot[:2]) for spot in spots), 1.5 * self.STEP)
            for name in used:
                with self.subTest(title, used=name):
                    middle = self.things[name].middle()
                    self.assertLess(min(math.dist(middle, (x, y, z + EYE)) for x, y, z in spots), REACH)

    def test_people_get_into_every_bed_and_onto_every_bench(self):
        """From the side that is open. Sigga would once have sat with her face to a wall, and a chest stood on the only
        floor from which Nimriel gets into her bed."""
        stock, _, _ = rehearse.stock(installed_game() / "Data" / "Skyrim.esm", {self.NIMRIEL})
        beds = {name: self.builder.stock[name].fields for name in ("HouseBed",)}
        beds["Nimriel's bed"] = {tag: [data] for row in stock.records if row.id == self.NIMRIEL
                                 for tag, data in row.fields}
        beds = {name: {"name": name, "form": f"{int.from_bytes(fields[b'NAME'][0], 'little'):06X}",
                       "at": struct.unpack_from("<3f", fields[b"DATA"][0]),
                       "turn": struct.unpack_from("<3f", fields[b"DATA"][0], 12)} for name, fields in beds.items()}
        farm = [self.things[item["name"]] for item in HOME["farm"]]
        for room, start, obstacles, rows in (
                (self.BANK, ROWS["HouseDoor"]["arrive"][0], [], [*HOME["inside"], beds["HouseBed"]]),
                (self.FARM, ROWS["FarmSpot"]["at"], farm, [*HOME["farm"], beds["Nimriel's bed"]])):
            for item in (item for item in rows if item["form"] in WAYS_IN):
                with self.subTest(item["name"]):
                    thing, (east, north) = self.thing(item), WAYS_IN[item["form"]]
                    places = [thing.into(spot) for spot in self.spots(
                        room, start, 1500, [other for other in obstacles if other.name != item["name"]])]
                    self.assertTrue(any(40 < x * east + y * north < 85 and abs(x * north) + abs(y * east) < 50
                                        for x, y, _ in places))

    def test_book_and_candle_lie_beside_each_other_on_the_round_table(self):
        """They once hovered above it, with the plate inside the book."""
        book, candle = self.things["GuestBook"], self.things["GuestCandle"]
        for thing in (book, candle):
            self.assertLess(abs(thing.at[2] - TABLE), 0.5, thing.name)
        x, y, z = candle.at
        edge = max(map(abs, (*candle.low[:2], *candle.high[:2])))
        self.assertFalse([part for part in range(24) if book.holds(
            (x + edge * math.cos(math.tau * part / 24), y + edge * math.sin(math.tau * part / 24), z + 1))])

    def test_whoever_comes_through_the_door_looks_away_from_it(self):
        for name, there, arrive in (("street", (23552, -6992), FRONT["arrive"]),
                                    ("house", ROWS["HouseDoor"]["at"], ROWS["HouseDoor"]["arrive"])):
            (x, y, _), (_, _, heading) = arrive
            east, north = x - there[0], y - there[1]
            self.assertGreater((math.sin(heading) * east + math.cos(heading) * north) / math.hypot(east, north), 0.3,
                               name)

    def test_whoever_comes_in_stands_on_even_ground(self):
        """On the slope of the steps behind the door the running game once let him slide down 55 units."""
        x, y, z = ROWS["HouseDoor"]["arrive"][0]
        levels = [self.level(self.BANK, x + east, y + north, z) for east in (-16, 0, 16) for north in (-16, 0, 16)]
        self.assertNotIn(None, levels)
        self.assertLess(max(levels) - min(levels), 8)  # On the steps it is twelve

    def test_nobody_walks_into_things(self):
        """People do not look where they go. What stands in the middle of their walk map needs a box around it."""
        loose = []
        for world, rows in ((self.CITY, STREET), (self.LAND, PIT["scenery"])):
            for thing in self.solids(rows):
                (x, y, _), bottom = thing.at, min(corner[2] for corner in thing.corners())
                around = [self.level(world, x + 50 * math.sin(angle), y + 50 * math.cos(angle), bottom, 70)
                          for angle in (math.tau * part / 8 for part in range(8))]
                if None not in around and bottom < min(around) + EYE and not any(
                        box.holds((x, y, min(around) + 60)) for box in self.cuts[world]):
                    loose.append(thing.name)
        self.assertEqual(loose, [])

    def test_travellers_arrive_where_people_walk(self):
        """And from there they get to the door of the bank, or into the middle of the mine."""
        for world, rows, goal in ((self.CITY, STREET, FRONT["arrive"][0]),
                                  (self.LAND, PIT["scenery"], STOPS["mine 2 the sheet"])):
            for place in (item for item in rows if "marker" in item):
                with self.subTest(place["name"]):
                    arrival = ROWS[place["marker"]["arrive"]]["at"]
                    self.assertIsNotNone(self.level(world, *place["at"], 120))
                    self.assertIsNotNone(self.level(world, *arrival, 10))
                    self.assertLess(math.dist(place["at"], arrival), place["marker"]["radius"])
                    spots = self.spots(world, arrival, 1300, self.solids(rows))
                    self.assertLess(min(math.dist(goal[:2], spot[:2]) for spot in spots), 1.5 * self.STEP)

    def test_who_knows_the_places_on_the_map(self):
        """A save keeps the position of everything that a script or an alias names. Nothing names those of the mine. The
        bank's have moved once, so each has a mark to which SIKept fetches it, and the move ends before the door."""
        for place, users, others in (("MinePlace", [], ["MinePlace"]),
                                     ("BankPlace", ["PlaceOfBankPlace"],
                                      ["BankPlace", "PlaceOfBankMark", "SIHouseQuest"])):
            for name, known in ((place, users), (ROWS[place]["marker"]["arrive"], others)):
                number = struct.pack("<I", self.builder.raw(name))
                self.assertEqual({form for form, item in self.builder.plugin.records.items()
                                  if any(number in payload for _, payload in item.fields)},
                                 {self.builder.raw(user) for user in known}, name)


if __name__ == "__main__":
    unittest.main()
