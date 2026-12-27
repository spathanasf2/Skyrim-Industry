"""The guests of the two inns: their records, their evenings in the simulated game, and how they join an older save.

In most tests the land keeps silent, and the test says how many sit at the inns."""

from fractions import Fraction
import functools
import heapq
import math
import random
import struct
import unittest
from unittest.mock import patch

from integration import (assembly, branch_plugin, esp, guests, land, live, navmesh, people, rehearse, session_guests,
                         takeover)
from integration.branch_plugin import NAME, SCRIPTS
from integration.fake_people import Actor
from records import iter_records
from tests import whole_mod
from tests.test_integration_compile import creation_kit
from tests.test_integration_house import package


PLAN = assembly.plan("inns.json")
INNS, RANKS, EACH = PLAN["inns"], PLAN["ranks"], len(PLAN["ranks"])
OURS = tuple(dict.fromkeys((*SCRIPTS, *land.SCRIPTS, *guests.SCRIPTS)))
WHITERUN, WILDS, MARKET, STABLES = 0x01A270, 0x000D74, (25097, -7875, -3380), (19000, -7600, -3400)
KNOWN = {"worldspace": (b"WRLD",)}  # Until branch_plugin.py has it
# Where people of stock scenes in the Bee and Barb stand or go: Maramal, who preaches there when the player first comes
# in, the two whom he scolds, and Brynjolf in the evening
SCENES = 0x05CE28, 0x05CE2D, 0x05CE2C, 0x020F18
# Where one comes in: from the street, and by the back door
DOORS = ((-128, -1075), (-1152, -576)), ((125, 330), (-205, -590))
# How many of the stock game may sit in the evening on what our guests can reach there. Talen-Jei goes everywhere in the
# Bee, and Marcurio stays at the second bench. In the Mare Sigurd, Sinmir, Olfrid, Brenuin, Ulfberth, Carlotta, Mikael
# and Ysolda can take any seat between eight and midnight, Brill from ten on, and on their payday four miners eat there
OTHERS = {0x0BEB0B: 1, 0x0BEB0C: 2, 0x0BEB0F: 1, 0x0BEC2E: 0}
SITS = 0x40  # The highest byte of MNAM: people sit there, and do not lean or sleep


def assembled(data, real=assembly.assemble):
    """The Builder with the land and the guests. Until assembly.py knows them, they come last."""
    if "guests" in vars(assembly):
        return real(data)
    stock = assembly.stock
    with patch.object(assembly, "stock", lambda data, site, more: stock(data, site, {**more, **guests.wanted(PLAN)})):
        builder = real(data)
    country = [] if "SIFabricBooks" in builder.plan else [land.Land(builder, land.start_land())]
    for part in (*country, guests.Guests(builder, PLAN)):
        part.add()
    return builder


@functools.lru_cache(maxsize=1)
def living():
    """The finished mod without its scripts."""
    with patch.object(assembly, "assemble", assembled), patch.dict(branch_plugin.HOLDS, KNOWN):
        return assembly.build(creation_kit() / "Data", rehearse.compiled(OURS))


@functools.lru_cache(maxsize=1)
def finished():
    """The same with a land that never works off a day, so that a test can say how many sit at the inns."""
    contents = esp.load(living()[NAME])
    for row in contents.records:
        if row.name == "SIFabricClock":
            row.fields = [(tag, data) for tag, data in row.fields if tag != b"VMAD"]
    return {**living(), NAME: esp.dump(contents)}


def play(*changes, **options):
    """The live session with the simulated game in place of Skyrim, as in whole_mod.py, and with the real land."""
    scripts = tuple(dict.fromkeys((*session_guests.TEST.scripts, *land.SCRIPTS)))
    with patch.object(whole_mod, "finished", living), patch.dict(branch_plugin.HOLDS, KNOWN), \
            patch.object(session_guests.TEST, "scripts", scripts):
        return whole_mod.play("guests", *changes, **options)


def world(files=None, **options):
    return rehearse.world(files or finished(), rehearse.compiled(OURS), creation_kit() / "Data" / "Skyrim.esm",
                          clamp=True, **options)


@functools.lru_cache(maxsize=1)
def rooms():
    """What the stock game has in the two inns: {number of the room: (seats, walk map)}. seats has {number: (east,
    north, how many can sit there, whether it belongs to somebody)}."""
    skyrim, wanted = creation_kit() / "Data" / "Skyrim.esm", {int(inn["room"], 16) for inn in INNS}
    sits = {}
    for row in iter_records([skyrim], {b"FURN"}):
        marks = int.from_bytes(row.fields.get(b"MNAM", [b""])[0], "little")
        if marks >> 24 == SITS:
            sits[int(row.key[-8:], 16)] = bin(marks & 0xFFFFFF).count("1")
    found, here = {}, None
    for row in iter_records([skyrim], {b"CELL", b"REFR", b"NAVM"}):
        number = int(row.key[-8:], 16)
        if row.kind == b"CELL":
            if len(found) == len(wanted) and number not in wanted:
                return found
            here = found.setdefault(number, [{}, None]) if number in wanted else None
        elif here and row.kind == b"NAVM":
            here[1] = navmesh.decode(row.fields[b"NVNM"][0])
        elif here and int.from_bytes(row.fields[b"NAME"][0], "little") in sits:
            east, north, up = struct.unpack_from("<3f", row.fields[b"DATA"][0])
            many = sits[int.from_bytes(row.fields[b"NAME"][0], "little")]
            if up < 130:  # Downstairs
                here[0][number] = east, north, many, b"XOWN" in row.fields


class Floor:
    """The ground floor of an inn as squares on which one can walk, and the shortest ways over them. taken says of a
    place whether something stands there."""

    STEP = 16

    def __init__(self, walk, taken=lambda *_: False):
        self.free = set()
        for a, b, c, *_ in walk.tris:
            a, b, c = corners = [walk.verts[i] for i in (a, b, c)]
            if not 30 < sum(corner[2] for corner in corners) / 3 < 100:
                continue
            low, high = ([side(corner[k] for corner in corners) for k in (0, 1)] for side in (min, max))
            for i in range(math.floor(low[0] / self.STEP), math.ceil(high[0] / self.STEP) + 1):
                for j in range(math.floor(low[1] / self.STEP), math.ceil(high[1] / self.STEP) + 1):
                    x, y = i * self.STEP, j * self.STEP
                    turns = [(q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])
                             for p, q in ((a, b), (b, c), (c, a))]
                    if (min(turns) >= 0 or max(turns) <= 0) and not taken(x, y):
                        self.free.add((i, j))

    def near(self, place):
        """The free square next to a place, which has to be close by."""
        spot = tuple(part / self.STEP for part in place)
        found = min(self.free, key=lambda square: math.dist(square, spot))
        if math.dist(found, spot) * self.STEP > 30:
            raise AssertionError(f"nobody can stand at {place}")
        return found

    def clear(self, one, other):
        many = max(abs(a - b) for a, b in zip(one, other)) * 2 or 1
        return all((round(one[0] + (other[0] - one[0]) * k / many), round(one[1] + (other[1] - one[1]) * k / many))
                   in self.free for k in range(many + 1))

    def ways(self, door):
        """From a door to everywhere, as {square: the corner before it}. Each corner sees the next one."""
        start = self.near(door)
        before, long, todo, done = {start: start}, {start: 0}, [(0, start)], set()
        while todo:
            _, here = heapq.heappop(todo)
            if here in done:
                continue
            done.add(here)
            for i, j in ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)):
                there = here[0] + i, here[1] + j
                if there not in self.free or there in done:
                    continue
                corner = before[here] if self.clear(before[here], there) else here
                far = long[corner] + math.dist(corner, there)
                if far < long.get(there, math.inf):
                    before[there], long[there] = corner, far
                    heapq.heappush(todo, (far, there))
        return before

    def steps(self, ways, goal):
        """The places on the way to a goal, every four units."""
        here = self.near(goal)
        if here not in ways:
            raise AssertionError(f"no way leads to {goal}")
        while ways[here] != here:
            there, far = ways[here], math.dist(here, ways[here]) * self.STEP
            for k in range(int(far / 4) + 1):
                yield tuple((a + (b - a) * 4 * k / far) * self.STEP for a, b in zip(here, there))
            here = there


def reach(inn, guest):
    """The places in the plan of the furniture on which a guest looks for a seat."""
    return {k for k, row in enumerate(inn["furniture"]) if math.dist(row["at"][:2], guest["at"][:2]) <= guests.SEARCH}


def behind(row):
    """Where people stand before they sit down: at a table behind its benches, otherwise in front."""
    many, _, front, back, table = guests.FURNITURE[row["form"]]
    x, y, turn = *row["at"][:2], math.radians(row["heading"])
    sides = ([back + 30] if table else []) + ([front - 30] if not table or many == 6 else [])
    return [(x + u * math.cos(turn) + v * math.sin(turn), y - u * math.sin(turn) + v * math.cos(turn))
            for v in sides for u in (-55, 0, 55)]


def slow(late, seconds):
    """A patch: these people take so many seconds to choose something new while nobody sees them."""
    choose, since = Actor._choose, {}

    def later(who, game):
        play = game.clocks["play"]
        if who in late and not game.near(who) and play - since.setdefault(who, play) < seconds:
            who.told = True  # And looks again at the next picture
            return
        since.pop(who, None)
        choose(who, game)
    return patch.object(Actor, "_choose", later)


def come(number):
    """How many guests of an inn come when the land says that so many homes are there."""
    return sum(rank <= number for rank in RANKS)


class Evenings:
    """The two inns in a simulated game."""

    def __init__(self, game=None, news=(0, 0)):
        self.game = game or world().game
        self.game.settle()
        if news:
            self.news(*news)

    @property
    def usher(self):
        return self.game.find("SIUsherQuest")

    @property
    def people(self):
        return [self.game.find(f"ACHR {guests.number('guest', t, i):06X}") for t in range(2) for i in range(EACH)]

    def news(self, mare, bee):
        """The land has worked off a day, and says how many sit at each inn."""
        for inn, number in zip(INNS, (mare, bee)):
            self.game.find(land.NAMED(inn["town"], "Inn")).value = float(number)
        self.game.call(self.usher, "News")

    def at(self, hour):
        """Let the game run until this hour comes, on the next day if it is that hour now."""
        self.game.play((hour - float(self.game.game_hour.value)) % 24 or 24)

    def go(self, cell, position):
        self.game.player.arrive(self.game, self.game.forms[cell], tuple(map(float, position)))
        self.game.settle()

    def enter(self, t):
        self.go(int(INNS[t]["room"], 16), INNS[t]["guests"][0]["at"])

    def inside(self):
        """How many living guests are in their inn, for both inns."""
        rooms = [int(inn["room"], 16) for inn in INNS]
        return tuple(sum(who.cell.id == rooms[t] and not who.dead and not who.disabled
                         for who in self.people[EACH * t:EACH * (t + 1)]) for t in range(2))

    def home(self):
        lodge = self.game.find("SIGuestLodge")
        return sum(who.cell is lodge for who in self.people)

    def seated(self):
        """How many have arrived where their packages lead."""
        return tuple(sum(who.arrived and who.current.name.startswith(guests.WAYS[:2])
                         for who in self.people[EACH * t:EACH * (t + 1)]) for t in range(2))


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {row.id: row for row in esp.load(finished()[NAME]).records}
        cls.names = {row.name: row for row in cls.rows.values() if row.name}
        cls.mine = {form: row for form, row in cls.rows.items() if form >> 24 and 0x1D00 <= form & 0xFFFFFF < 0x1E00}
        cls.skyrim = creation_kit() / "Data" / "Skyrim.esm"

    def own(self, sort, t, i=0):
        return self.rows[0x01000000 | guests.number(sort, t, i)]

    def test_the_numbers_stay_where_they_are(self):
        """A save knows people and places by these. The last ones are free for more guests."""
        self.assertEqual({form & 0xFFFFFF for form in self.mine}, {
            *range(0x1D00, 0x1D0E), *range(0x1D10, 0x1D19), *range(0x1D20, 0x1D25), *range(0x1D28, 0x1D2B), 0x1D30,
            0x1D38,
            *(first + i for first in range(0x1D40, 0x1DE0, 20) for i in range(EACH))})
        self.assertEqual([self.own(sort, 1, 18).id & 0xFFFFFF for sort in guests.SORTS],
                         [0x1DA2, 0x1DB6, 0x1DCA, 0x1DDE])

    def test_nothing_of_the_stock_game_changes(self):
        rooms = {int(inn[key], 16) for inn in INNS for key in ("room", "house")}
        for room in rooms:
            self.assertTrue(self.rows[room].flags & esp.PARTIAL)
        held = {dict(row.groups).get(esp.CELL) for row in self.mine.values() if row.kind in esp.PLACED}
        self.assertEqual(held, rooms | {self.names["SIGuestLodge"].id})

    def test_the_number_of_the_evening_says_who_comes(self):
        self.assertEqual([come(number) for number in (0, 5, 17, 27, 34, 60)], [0, 5, 11, 16, 19, 19])
        for t, inn in enumerate(INNS):
            tonight = self.names[land.NAMED(inn["town"], "Inn")].id
            for i, rank in enumerate(RANKS):
                person = self.own("person", t, i)
                members = dict(struct.unpack("<Ib3x", data) for tag, data in person.fields if tag == b"SNAM")
                self.assertEqual(members[self.names["SIGuests"].id], rank)
                evening, home = (self.rows[int.from_bytes(data, "little")]
                                 for tag, data in person.fields if tag == b"PKID")
                asks = [esp.read_condition(data) for tag, data in evening.fields if tag == b"CTDA"]
                self.assertEqual([(ask[0], ask[1], ask[2], ask[3]) for ask in asks],
                                 [("GetFactionRank", self.names["SIGuests"].id, "<=", tonight)])
                self.assertEqual(struct.unpack("<bbBbb3xi", evening.first(b"PSDT")), (-1, -1, 0, 20, -1, 240))
                self.assertIsNone(home.first(b"CTDA"))
                there, = struct.unpack("<4xI", self.own("guest", t, i).first(b"XLKR"))
                self.assertEqual(there, self.own("place", t, i).id)

    def test_they_are_strangers_whom_one_can_kill(self):
        for t in range(2):
            for i in range(EACH):
                person = self.own("person", t, i)
                flags, = struct.unpack_from("<I", person.first(b"ACBS"))
                self.assertFalse(flags & (rehearse.PROTECTED | rehearse.UNIQUE | rehearse.ESSENTIAL))
                self.assertIsNone(person.first(b"COCT"))  # Coin in a pocket would come from nowhere
                self.assertEqual(person.number(b"CRIF"), int(INNS[t]["crime"], 16))

    def test_every_life_has_a_face_and_nobody_at_an_inn_has_that_of_another(self):
        files = {file for path in self.skyrim.parent.glob("Skyrim - Meshes*.bsa") for file in assembly.archived(path)}
        for t, inn in enumerate(INNS):
            faces = [face for guest in inn["guests"] for face in guest["faces"]]
            self.assertEqual(len(set(faces)), 2 * EACH)
            for i, guest in enumerate(inn["guests"]):
                rolled = [data[4:8] for tag, data in self.own("faces", t, i).fields if tag == b"LVLO"]
                self.assertEqual([int.from_bytes(face, "little") for face in rolled],
                                 [int(face, 16) for face in guest["faces"]])
                self.assertEqual(self.own("person", t, i).number(b"TPLT"), self.own("faces", t, i).id)
            for face in faces:
                self.assertIn(people.FACE_FILE.format(int(face, 16)), files)

    def test_a_face_that_the_game_would_not_show_is_refused(self):
        plan, real = assembly.plan("inns.json"), assembly.plan
        plan["inns"][0]["guests"][3]["faces"][1] = "0EA0A2"  # A guard, whose own face is borrowed
        with patch.dict(globals(), PLAN=plan), patch.object(
                assembly, "plan", lambda name: plan if name == "inns.json" else real(name)):
            with self.assertRaisesRegex(ValueError, "Mare04 cannot have the face 0EA0A2"):
                assembled(creation_kit() / "Data")

    def test_the_script_asks_the_street_door_of_each_inn(self):
        """The two of the Mare are those that the stock game locks while the city is under attack."""
        numbers = [int(inn["door"], 16) for inn in INNS]
        found = {row.key: row for row in iter_records([self.skyrim], {b"REFR"})
                 if int(row.key[-8:], 16) in numbers}
        doors = [found[f"Skyrim.esm:{number:08X}"] for number in numbers]
        self.assertIn(b"CWLockDuringSiegeScript", doors[0].fields[b"VMAD"][0])
        _, ways, _ = rehearse.stock(self.skyrim, {*numbers})
        for inn, door in zip(INNS, doors):
            at = struct.unpack_from("<3f", door.fields[b"DATA"][0])
            self.assertEqual([there for _, here, there, _ in ways if here == at], [int(inn["room"], 16)])
        usher = self.names["SIUsherQuest"]
        given = esp.read_scripts(usher.kind, usher.first(b"VMAD")).scripts[0].properties
        self.assertEqual(given["Inns"], numbers)
        self.assertEqual(len(given["People"]), EACH * len(numbers))

    def test_no_table_and_no_guest_stands_where_a_stock_scene_plays(self):
        stock, _, _ = rehearse.stock(self.skyrim, {*SCENES})
        marks = [struct.unpack_from("<2f", row.first(b"DATA")) for row in stock.records if row.id in SCENES]
        self.assertEqual(len(marks), len(SCENES))
        for mark in marks:
            for guest in INNS[1]["guests"]:
                self.assertGreater(math.dist(mark, guest["at"][:2]), 70, guest)
            for row in INNS[1]["furniture"]:
                self.assertFalse(guests.within(row, *mark, 25), (mark, row))


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RoomTests(unittest.TestCase):
    """Seats and ways in the two inns, by what Skyrim.esm says of their rooms. The simulated game knows neither."""

    def test_everybody_who_sits_has_a_seat_even_if_all_others_come_first(self):
        for inn in INNS:
            stock, _ = rooms()[int(inn["room"], 16)]
            sitting = {i: reach(inn, guest) for i, guest in enumerate(inn["guests"]) if guest["does"] == "sits"}
            self.assertEqual((len(sitting), EACH - len(sitting)), (14, 5))  # More would look overfull
            for i, mine in sitting.items():
                at = inn["guests"][i]["at"][:2]
                near = {number for number, (*place, _, owned) in stock.items()
                        if not owned and math.dist(place, at) <= guests.SEARCH}
                if inn["name"] == "Mare":
                    self.assertEqual(near, set(), (i, "the people of the stock game need these"))
                seats = sum(guests.FURNITURE[inn["furniture"][k]["form"]][0] for k in mine)
                seats += sum(stock[number][2] for number in near)
                rivals = sum(OTHERS[number] for number in near)
                for j, others in sitting.items():
                    there = inn["guests"][j]["at"][:2]
                    rivals += j != i and bool(others & mine or any(
                        math.dist(stock[number][:2], there) <= guests.SEARCH for number in near))
                self.assertGreater(seats, rivals, f"guest {i} of the {inn['name']} at {at}")

    def test_with_four_guests_the_long_table_is_empty(self):
        for inn in INNS:  # In the Mare a bench is in its place
            self.assertEqual(guests.FURNITURE[inn["furniture"][0]["form"]][-1], inn["name"] == "Bee")
            for guest in inn["guests"][:4]:
                self.assertNotIn(0, reach(inn, guest))

    def test_no_way_from_a_door_leads_across_a_table(self):
        """Without the boxes some would climb over a table. In the running game a box takes away what lies in it and no
        more: guests of the Bee stroll up to 30 units from the table there, in the middle of the largest triangles."""
        for inn, doors in zip(INNS, DOORS):
            _, walk = rooms()[int(inn["room"], 16)]
            tables = [row for row in inn["furniture"] if guests.FURNITURE[row["form"]][-1]]

            def taken(x, y):
                return any(guests.within(row, x, y, 4) for row in tables)

            floor, corner = Floor(walk, taken), -8  # Half a square
            for door in doors:
                ways = floor.ways(door)
                goals = [(i, guest["at"][:2]) for i, guest in enumerate(inn["guests"])]
                goals += [(f"seat {k}", place) for k, row in enumerate(inn["furniture"]) for place in behind(row)]
                for who, goal in goals:
                    for place in floor.steps(ways, goal):
                        for row in inn["furniture"]:  # A bench is lower. Nobody minds its edge
                            more = corner if row in tables else -12
                            self.assertFalse(guests.within(row, *place, more), (inn["name"], door, who, place, row))
            for guest in inn["guests"]:  # And from there to every seat that they may choose
                if guest["does"] == "sits":
                    ways = floor.ways(guest["at"][:2])
                    for k in reach(inn, guest):
                        for goal in behind(inn["furniture"][k]):
                            for place in floor.steps(ways, goal):
                                self.assertFalse(any(guests.within(row, *place, corner) for row in tables), guest)

    def test_our_furniture_leaves_the_stairs_and_every_part_of_the_ground_floor_open(self):
        """At first a table of the Mare stood at the foot of the stairs, and nobody could go up to the room for
        rent. People need 24 units on each side of their middle."""
        for inn in INNS:
            _, walk = rooms()[int(inn["room"], 16)]
            high = [sum(walk.verts[i][2] for i in tri[:3]) / 3 for tri in walk.tris]
            stairs = [[(walk.verts[tri[k]][i] + walk.verts[tri[(k + 1) % 3]][i]) / 2 for i in (0, 1)]
                      for tri, up in zip(walk.tris, high) if 30 < up < 100 for k in range(3)
                      if 0 <= tri[3 + k] < len(high) and not 30 < high[tri[3 + k]] < 100]  # The middle of their foot
            self.assertTrue(stairs)
            whole = Floor(walk)
            left = Floor(walk, lambda x, y: any(guests.within(row, x, y, 24) for row in inn["furniture"]))
            door = DOORS[INNS.index(inn)][0]
            ways = left.ways(door)
            for place in stairs:
                self.assertFalse(any(guests.within(row, *place, 40) for row in inn["furniture"]), (inn["name"], place))
                self.assertTrue(left.near(place) in ways, (inn["name"], place))
            lost = set(whole.ways(door)) & left.free - set(ways)
            self.assertLess(len(lost), 8, (inn["name"], [[part * Floor.STEP for part in square] for square in lost]))

    def test_whoever_strolls_with_a_mug_does_not_come_to_a_table_or_a_bench(self):
        for inn in INNS:
            for guest in inn["guests"]:
                if guest["does"] == "stands":
                    for row in inn["furniture"]:
                        self.assertFalse(guests.within(row, *guest["at"][:2], guests.STROLL * 0.9), (guest, row))

    def test_nobody_is_put_into_somebody_or_into_furniture(self):
        for inn in INNS:
            for i, guest in enumerate(inn["guests"]):
                for other in inn["guests"][:i]:
                    self.assertGreater(math.dist(guest["at"], other["at"]), 36, (guest, other))
                self.assertFalse(any(guests.within(row, *guest["at"][:2]) for row in inn["furniture"]), guest)

    def test_only_the_guests_sit_on_their_furniture_and_people_walk_around_what_is_cut_out_of_the_walk_map(self):
        rows = {row.id & 0xFFFFFF: row for row in esp.load(finished()[NAME]).records if row.id >> 24}
        for t, inn in enumerate(INNS):
            for i, row in enumerate(inn["furniture"]):
                piece = rows[guests.number("furniture", t, i)]
                self.assertEqual(piece.number(b"XOWN") & 0xFFFFFF, guests.IDS["SIGuests"])
                cut = rows.get(guests.number("cut", t, i))
                self.assertEqual(cut is not None, i == 0)  # The table of the Bee, and a bench in the open
                if cut:
                    self.assertEqual((cut.number(b"NAME"), cut.number(b"XTRI")), (0x21, 49))
                    x, y, z, *turn = struct.unpack("<6f", cut.first(b"DATA"))
                    half, deep, tall, *_ = struct.unpack("<3f3ffI", cut.first(b"XPRM"))
                    box = {"form": row["form"], "at": [x, y], "heading": math.degrees(turn[2])}
                    self.assertEqual(guests.FURNITURE[row["form"]][1], half)
                    for edge in guests.FURNITURE[row["form"]][2:4]:  # Both ends are on the edge of the box
                        turned = math.radians(row["heading"])
                        end = [a + edge * way for a, way in zip(row["at"], (math.sin(turned), math.cos(turned)))]
                        self.assertAlmostEqual(math.dist(end, box["at"]), deep, 3)
                    self.assertTrue(z - tall < row["at"][2] and z + tall > row["at"][2] + 63)


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class EveningTests(unittest.TestCase):
    def test_nobody_goes_out_before_the_land_has_spoken(self):
        inns = Evenings(news=None)
        for name in ("Whiterun", "Riften"):
            inns.game.find(land.NAMED(name, "Inn")).value = 34.0
        inns.at(21.5)
        self.assertEqual((inns.inside(), inns.home()), ((0, 0), 2 * EACH))

    def test_as_many_come_as_the_land_says_and_all_go_home(self):
        inns = Evenings()
        for mare, bee in ((5, 34), (17, 2), (33, 21), (0, 60)):
            inns.at(19.3)
            inns.news(mare, bee)
            inns.at(21.5)
            with self.subTest(mare=mare, bee=bee):
                self.assertEqual(inns.inside(), (come(mare), come(bee)))
                self.assertEqual(inns.seated(), (come(mare), come(bee)))
                self.assertEqual(inns.home(), 2 * EACH - come(mare) - come(bee))
                inns.at(3)
                self.assertEqual(inns.home(), 2 * EACH)

    def test_the_real_land_fills_the_inns(self):
        """Eight evenings in a game in which it works off its days. Each town has its own payday."""
        inns, seen = Evenings(world(living()).game, news=None), []
        for _ in range(8):
            inns.at(21.5)
            signs = [int(inns.game.find(land.NAMED(inn["town"], "Inn")).value) for inn in INNS]
            self.assertEqual(inns.inside(), tuple(map(come, signs)), signs)
            seen.append(signs)
        for town in zip(*seen):
            self.assertGreater(max(town), 2 * sorted(town)[len(town) // 2], town)

    def test_they_walk_through_the_streets(self):
        """Half of them from the gate, although the player stands less than 6000 units from it, and half from the
        temple."""
        inns = Evenings()
        inns.go(WHITERUN, MARKET)
        inns.at(19.3)
        inns.news(34, 0)
        inns.at(20.1)
        begun = [who.cell.id for who in inns.people[:EACH]]
        self.assertEqual(begun.count(int(INNS[0]["house"], 16)) + begun.count(WHITERUN) + begun.count(WILDS), EACH)
        self.assertEqual(inns.inside(), (0, 0))
        inns.at(21)
        self.assertEqual(inns.inside(), (EACH, 0))

    def test_whoever_stands_before_the_gate_sees_nobody_appear(self):
        """The guests from the gate are at the inn then, and the others walk."""
        inns = Evenings()
        inns.go(WILDS, STABLES)
        inns.at(19.3)
        inns.news(34, 0)
        inns.at(20.06)
        self.assertEqual({who.cell.id for who in inns.people[:EACH:2]}, {int(INNS[0]["room"], 16)})
        inns.at(21)
        self.assertEqual(inns.inside(), (EACH, 0))

    def test_a_payday_reached_by_waiting_is_full_at_once(self):
        """The land needs some seconds for the day. Until then its number is that of the evening before."""
        inns = Evenings()
        inns.at(19.3)
        inns.news(3, 3)
        inns.at(12)
        inns.game.wait(9)
        inns.game.play(0.05)
        self.assertEqual(inns.inside(), (3, 3))
        inns.news(34, 22)
        inns.game.play(0.05)
        self.assertEqual(inns.inside(), (EACH, come(22)))

    def test_those_who_choose_late_come_as_well(self):
        """People whom nobody sees take their time. Whoever looked at them once left them in the closed room for an
        hour, and after midnight at the inn."""
        for seconds in (3, 9):
            inns = Evenings()
            late = {inns.people[i] for i in (0, 9, 11, 12, EACH, EACH + 7)}
            with slow(late, seconds), self.subTest(seconds=seconds):
                inns.at(12)
                inns.game.wait(9)
                inns.news(34, 34)
                inns.game.play(0.15)  # 27 seconds
                self.assertEqual(inns.inside(), (EACH, EACH))
                inns.game.wait(5)
                inns.game.play(0.15)
                self.assertEqual(inns.home(), 2 * EACH)

    def test_whoever_is_back_in_the_closed_room_is_carried_again(self):
        """That happened on 27 December 2026, some seconds after they had come to the Mare. The cause is not known."""
        inns = Evenings()
        inns.at(12)
        inns.game.wait(9)
        inns.news(34, 34)
        inns.game.play(0.02)
        self.assertEqual(inns.inside(), (EACH, EACH))
        for i in (9, 11, 12):
            inns.people[i].MoveToMyEditorLocation(inns.game)
        inns.game.play(0.13)
        self.assertEqual(inns.inside(), (EACH, EACH))

    def test_one_wrong_answer_takes_nobody_home(self):
        """Somebody who has just come to the inn may still say for a moment that they are on their way home."""
        inns, answered = Evenings(), []
        inns.at(12)
        inns.game.wait(9)
        inns.news(34, 34)
        inns.game.play(0.02)
        ask, who, lodge = Actor.GetCurrentPackage, inns.people[11], inns.game.find("SIGuestLodge")

        @functools.wraps(ask)
        def once(one, game):
            if one is who and not answered:
                answered.append(one)
                return game.find("SIToTheHouseMare")
            return ask(one, game)

        with patch.object(Actor, "GetCurrentPackage", once):
            for _ in range(24):
                inns.game.play(Fraction(1, 180))
                self.assertIsNot(who.cell, lodge)
        self.assertEqual(answered, [who])

    def test_in_an_ordinary_hour_everybody_is_asked_once(self):
        """And after news never more often than Most says, also if somebody never gets to where they want to be."""
        inns, asked = Evenings(), []
        ask, people = Actor.GetCurrentPackage, inns.people

        @functools.wraps(ask)
        def counted(one, game):
            if one in people:  # The crew of the mine is asked as well
                asked.append(one)
            return ask(one, game)

        with patch.object(Actor, "GetCurrentPackage", counted):
            for hour in (9, 15, 22):
                inns.at(hour)
                if hour == 15:
                    inns.at(19.3)
                    inns.news(34, 34)
                    inns.at(22)
                asked.clear()
                inns.game.play(1)
                with self.subTest(hour=hour):
                    self.assertEqual(len(asked), 2 * EACH)
            inns.at(12)
            inns.game.wait(9)
            home = Actor.MoveTo

            @functools.wraps(home)
            def never(one, game, *more):
                if one is not people[5]:
                    home(one, game, *more)

            with patch.object(Actor, "MoveTo", never):
                asked.clear()
                inns.news(34, 34)
                inns.game.play(0.5)
            self.assertEqual(asked.count(people[5]), 8)

    def test_whoever_waits_at_the_inn_sees_them_come_through_the_door(self):
        inns = Evenings()
        inns.at(12)
        inns.enter(0)
        inns.game.wait(9)
        inns.news(34, 34)
        inns.game.play(0.05)
        self.assertEqual(inns.inside(), (0, EACH))
        inns.game.play(1)
        self.assertEqual(inns.inside(), (EACH, EACH))

    def test_nobody_vanishes_before_the_player(self):
        """At midnight in the full inn. They get up and leave, and they are at home while the player is still there."""
        inns, moved = Evenings(), []
        arrive = type(inns.people[0]).arrive

        def seen(who, game, cell, position):
            if who in inns.people and game.player.cell in (who.cell, cell):
                moved.append(who)
            arrive(who, game, cell, position)

        inns.at(19.3)
        inns.news(34, 34)
        inns.at(22)
        inns.enter(1)
        with patch.object(type(inns.people[0]), "arrive", seen):
            for _ in range(14):
                inns.game.play(0.5)
        self.assertEqual((moved, inns.home()), ([], 2 * EACH))

    def test_a_dead_guest_is_missed_for_seven_days(self):
        inns = Evenings()
        inns.at(19.3)
        inns.news(34, 34)
        inns.at(21)
        victim = inns.people[3]
        victim.Kill(inns.game, inns.game.player)
        inns.at(23)
        self.assertEqual((inns.inside(), victim.disabled), ((EACH - 1, EACH), False))
        for day in range(1, 9):  # Seen dead at five past nine, so after seven days another one comes at five past ten
            inns.at(21)
            with self.subTest(day=day):
                self.assertEqual((inns.inside(), victim.dead), ((EACH - (day < 8), EACH), day < 8))
                self.assertEqual(victim.disabled, 1 < day < 8)

    def test_a_body_does_not_vanish_before_the_player(self):
        inns = Evenings()
        inns.at(19.3)
        inns.news(34, 34)
        inns.at(21)
        inns.enter(0)
        inns.people[3].Kill(inns.game, inns.game.player)
        inns.game.play(0.2)
        for days in (2, 6):
            inns.game.wait(24 * days)
            inns.game.play(0.2)
        self.assertEqual((inns.people[3].dead, inns.people[3].disabled), (True, False))
        inns.game.leave()
        inns.game.play(2)
        self.assertEqual((inns.people[3].dead, inns.people[3].disabled), (False, False))

    def test_nobody_blocks_the_door_of_the_bunkhouse_after_midnight(self):
        """Whoever comes in from the street arrives at the spot to which nine of the Bee's guests go home."""
        inns = Evenings()
        inns.at(19.3)
        inns.news(34, 34)
        inns.at(0.6)
        for _ in range(24):
            inns.game.play(Fraction(1, 12))
            self.assertEqual([who for who in inns.people if who.cell.id == int(INNS[1]["house"], 16)], [])
        self.assertEqual(inns.home(), 2 * EACH)

    def test_nobody_walks_through_the_battle_for_whiterun(self):
        """The stock game hides the citizens then, and CWLockDuringSiegeScript locks the inn when the player comes. Who
        sat there is at home, nobody sets out, and the Bee has its guests. Later the door is open, and they come."""
        inns = Evenings()
        inns.at(19.3)
        inns.news(34, 34)
        inns.at(21.5)
        door = inns.game.find("stock 01A6F4")
        door.locked = True
        inns.go(WHITERUN, MARKET)
        inns.at(22.2)
        self.assertEqual((inns.inside(), inns.home()), ((0, EACH), EACH))
        for hour in (0.3, 19.3, 20.2, 20.6):
            inns.at(hour)
            self.assertEqual({who.cell.name for who in inns.people[:EACH]}, {"SIGuestLodge"}, hour)
        door.locked = False
        inns.at(21.9)
        self.assertEqual(inns.inside(), (EACH, EACH))

    def test_a_calendar_that_is_turned_back_does_not_empty_the_inns(self):
        """The timer of the script would wait for the old day. The land goes on, so the guests have to as well."""
        inns = Evenings()
        inns.game.play(20 * 24)
        inns.at(19.3)
        inns.news(34, 34)
        inns.at(21)
        inns.people[3].Kill(inns.game, inns.game.player)
        inns.at(12)
        inns.game.day -= 15
        inns.game.clocks["game"] -= 15 * 24
        for day in range(8):  # From now on it is seven days until somebody else has the place of the dead one
            inns.at(19.3)
            inns.news(34, 34)
            inns.at(21.5)
            with self.subTest(day=day):
                self.assertEqual(inns.inside(), (EACH - (day < 7), EACH))

    def test_whoever_was_about_to_come_back_is_not_lost(self):
        """An update of the script can end what runs in the middle. The new guest is switched off just then."""
        inns = Evenings()
        who = inns.people[3]
        who.Kill(inns.game, inns.game.player)
        inns.game.play(1.2)
        reset, ended = type(who).Reset, []

        @functools.wraps(reset)
        def last(one, game, *more):
            reset(one, game, *more)
            if not ended:
                ended.append(one)
                game.threads.clear()

        with patch.object(type(who), "Reset", last):
            inns.game.wait(8 * 24)
            inns.game.play(3)
        self.assertEqual(ended, [who])
        self.assertEqual((who.dead, who.disabled), (False, False))

    def test_days_with_everything_that_players_do(self):
        """Waits, journeys, loaded games and news at any moment. Each evening ends with the right number, and once the
        player is gone, all are at home."""
        for seed, days, options in ((0, 7, {}), (1, 2, dict(seed=1, pace=Fraction(1, 60)))):
            dice, inns = random.Random(seed), Evenings(world(**options).game)
            for day in range(days):
                mare, bee = dice.randrange(40), dice.randrange(40)
                inns.at(dice.choice((9, 12, 17)))
                if dice.random() < 0.5:
                    inns.game.wait(dice.randint(1, 10))
                else:
                    inns.at(19.3)
                for act in dice.sample((
                        lambda: inns.enter(0), lambda: inns.go(WHITERUN, MARKET), lambda: inns.game.leave(),
                        lambda: inns.go(WILDS, STABLES)), 2):
                    act()
                    inns.news(mare, bee)
                    inns.game.play(0.1)
                if dice.random() < 0.3:
                    inns = Evenings(inns.game.load(), news=(mare, bee))
                inns.at(23)
                with self.subTest(seed=seed, day=day):
                    self.assertEqual(inns.inside(), (come(mare), come(bee)))
                    inns.game.leave()
                    inns.at(4.5)
                    self.assertEqual(inns.home(), 2 * EACH)

    def test_an_usher_who_forgets_the_way_home_is_noticed(self):
        """A planted fault: the packages that lead home are taken for others."""
        inns = Evenings()
        values = inns.usher.scripts["siusher"].values
        homes = next(key for key in values if key[1] == "::homes_var")
        values[homes] = values[next(key for key in values if key[1] == "::evenings_var")]
        with self.assertRaises(AssertionError):
            inns.at(19.3)
            inns.news(5, 5)
            inns.at(3)
            self.assertEqual(inns.home(), 2 * EACH)


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class SessionTests(unittest.TestCase):
    def test_every_claim_holds_whatever_the_scripts_have_to_wait_for(self):
        self.assertIn("guests", live.STORIES)
        for options in ({}, dict(frame=Fraction(16, 1000)), dict(pace=Fraction(1, 60), seed=1)):
            with self.subTest(**options):
                failed, log, _ = play(**options)
                self.assertEqual(failed, [])
                self.assertEqual(log.count("|picture|"), session_guests.PICTURES)

    def test_broken_inns_are_noticed(self):
        def ends_at_noon(data):
            return data[:3] + b"\0\0" + data[5:8] + struct.pack("<i", 720)

        for title, change, complaints in (
                ("the Mare is full whatever the land says", whole_mod.without("SIGuestSitsMare", b"CTDA"), {
                    "On the first evening as many are at both inns as the land says",
                    "Mare, 17 in the land: the first 11 want to be there",
                    "Mare, 17 in the land: all of them are there when the player comes in",
                    "Mare, 4 in the land: the first 4 want to be there",
                    "Mare, 4 in the land: all of them are there when the player comes in",
                    "Mare: the more come, the more sit"}),
                ("half of the Bee's guests have no home in the evening", whole_mod.altered(
                    "SIToTheHouseBee", b"PSDT", ends_at_noon), {  # On the first evening nobody was there before
                    "Bee, 17 in the land: all of them are there when the player comes in",
                    "Bee, 4 in the land: all of them are there when the player comes in"})):
            with self.subTest(title):
                self.assertEqual(set(play(change)[0]), complaints)

    def test_every_claim_about_an_inn_can_fail(self):
        _, log, _ = play()
        guest = next(line for line in log.lower().splitlines() if line.startswith("guests,guest,1,34,2,3,"))
        words = guest.split(",")
        for old, new, complaint in (
                (guest, ",".join((*words[:8], "0,30.0,-90.0", words[11])), "Bee, 34 in the land: nobody is stuck"),
                (guest, ",".join((*words[:9], "2000.0", *words[10:])), "Bee, 34 in the land: nobody is stuck"),
                (guest, ",".join((*words[:8], "0,75.0,-260.0", words[11])) + "\nguests,scene,34,2,0,0,75.0,-273.0,64.0",
                 "No guest stands in the way"),
                ("guests,silent,0", "guests,silent,1", "The land has sent word"),
                ("guests,frame,1,34,0.0", "guests,frame,1,34,0.9", "Bee: nineteen guests cost less"),
                (guest, guest + "\nguests,scene,17,0,0,0,75.0,-273.0,64.0", "And at the next visit he has"),
                ("guests,home,37", "guests,home,36", "All but the dead one"),
                ("guests,first,1,0,", "guests,first,1,3,", "Whoever waits at the Mare"),
                ("guests,first,1,0,", "guests,first,1,0,-345.0,-430.0,64.0,", "Whoever waits at the Mare"),
                ("guests,first,1,0,", "guests,first,0,0,", "And everybody comes in"),
                ("guests,life,a day later,1,1", "guests,life,a day later,1,0", "The dead one lies there"),
                ("guests,done,20", "guests,done,19", "The session reached its end")):
            with self.subTest(complaint):
                claims = session_guests.met(whole_mod.other_words(log, old, new))
                failed = [claim for claim, held, _ in claims if held is False]
                self.assertTrue(any(claim.startswith(complaint) for claim in failed), failed)


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class OldSaveTests(unittest.TestCase):
    def test_every_earlier_release_gets_its_guests(self):
        """And none of the people whom the save knows is lost for it."""
        played = 0
        for release in ("town-1", "town-2", "town-3"):
            if not package(release):
                continue
            with self.subTest(release=release):
                old = takeover.world_of(*takeover.release(package(release), heavy=False),
                                        skyrim=creation_kit() / "Data" / "Skyrim.esm", clamp=True)
                old.game.settle()
                old.game.play(5 * 24)
                held = {thing.name: dict(thing.items) for thing in old.game.living}
                game = takeover.take_over(old, old.game.save(), world()).load()
                inns = Evenings(game)
                inns.at(19.3)
                inns.news(17, 34)
                inns.at(21.5)
                self.assertEqual(inns.inside(), (11, EACH))
                inns.at(3)
                self.assertEqual(inns.home(), 2 * EACH)
                self.assertTrue(held.keys() <= {thing.name for thing in inns.game.living})
                played += 1
        if not played:
            self.skipTest("nobody has kept the package of an earlier release")


if __name__ == "__main__":
    unittest.main()
