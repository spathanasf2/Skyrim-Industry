"""The guests of the two inns: their records, their evenings in the simulated game, and how they join an older save.

In most tests the land keeps silent. The test writes into its books which homes leave coin at the Mare tonight, and says
how many sit at the Bee."""

from fractions import Fraction
import functools
import heapq
import math
from pathlib import Path
import random
import re
import shutil
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from integration import assembly, esp, guests, land, live, navmesh, people, pex, rehearse, session_guests, takeover
from integration.branch_plugin import NAME, SCRIPTS
from integration.fake_people import Actor
from records import iter_records
from tests import silence, whole_mod
from tests.test_integration_compile import creation_kit
from tests.test_integration_house import package


PLAN = assembly.plan("inns.json")
INNS, RANKS, EACH = PLAN["inns"], PLAN["ranks"], len(PLAN["ranks"])
HANDS = [i for i, guest in enumerate(INNS[0]["guests"]) if guest["called"] == guests.HAND]
HOME0 = 224  # The first home in the books
WAGE, MUGS = 20, 60  # Coins
WHITERUN, WILDS, MARKET, STABLES = 0x01A270, 0x000D74, (25097, -7875, -3380), (19000, -7600, -3400)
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


def play(*changes, **options):
    """The live session with the simulated game in place of Skyrim."""
    return whole_mod.play("guests", *changes, **options)


def world(files=None, **options):
    return rehearse.world(files or whole_mod.asleep(), rehearse.compiled(SCRIPTS), creation_kit() / "Data" / "Skyrim.esm",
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


def idle(script, function):
    """A patch: this function of a script does nothing."""
    real = rehearse.compiled

    def compiled(names):
        scripts = real(names)
        scripts[script].function(function).code[:] = []
        return scripts

    return patch.object(rehearse, "compiled", compiled)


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


class Books:
    """The rows of the land in a game, by the names that Papyrus gives them, and what a script of ours remembers."""

    def __init__(self, thing, script="sifabric"):
        self.values = thing.scripts[script].values

    def _key(self, name):
        return next(key for key in self.values if key[1] in (f"::{name}_var".lower(), name.lower()))

    def __getitem__(self, name):
        return self.values[self._key(name)]

    def __setitem__(self, name, value):
        self.values[self._key(name)] = value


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

    @property
    def books(self):
        return Books(self.game.find("SIFabricBooks"))

    @property
    def pockets(self):
        return self.game.find("SIPocketsQuest")

    @property
    def known(self):
        return Books(self.pockets, "sipockets")

    def note(self, face):
        """What the pocket of a guest remembers."""
        return Books(self.pockets.aliases[face], "siguest")

    def homes(self, face):
        """The homes in the books for which a guest stands."""
        return [HOME0 + i for i, one in enumerate(self.known["Face"]) if one == face]

    def coin(self, face):
        return self.people[face].items.get(self.game.gold, 0)

    def news(self, mare, bee, coins=MUGS):
        """The land has worked off a day. It says how many homes sit at the Bee. At the Mare as many people come as came by
        the number of the land up to the last release, each with so much coin."""
        for inn, number in zip(INNS, (mare, bee)):
            self.game.find(land.NAMED(inn["town"], "Inn")).value = float(number)
        self.evening(dict.fromkeys(range(come(mare)), coins))

    def evening(self, purses):
        """The books say that these guests leave so much at the inn tonight, as {number: coins}. It is the first of their
        homes that does. The innkeeper has it already."""
        books = self.books
        books["sDays"] = math.floor(self.game.clocks["game"] / 24 + Fraction(5, 24))
        self.game.call(self.pockets, "Know")
        self.game.settle()
        tonight, host = books["mTonight"], books["mHost"][0]
        tonight[HOME0:] = [0] * (len(tonight) - HOME0)
        for face, coins in purses.items():
            tonight[self.homes(face)[0]] = coins
        books["mCoin"][host] = max(books["mCoin"][host], sum(purses.values()))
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

    def ask(self, who):
        """The way that a guest has chosen, without the name of the inn, and whether they sit."""
        name = who.current.name
        return next(way for way in guests.WAYS if name.startswith(way)), who.GetSitState(self.game)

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
        cls.rows = {row.id: row for row in esp.load(whole_mod.finished()[NAME]).records}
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
            *(first + i for first in range(0x1D40, 0x1DE0, 20) for i in range(EACH)), 0x1DE0, 0x1DE1, 0x1DE2})
        self.assertEqual([self.own(sort, 1, 18).id & 0xFFFFFF for sort in guests.SORTS],
                         [0x1DA2, 0x1DB6, 0x1DCA, 0x1DDE])

    def test_nothing_of_the_stock_game_changes(self):
        rooms = {int(inn[key], 16) for inn in INNS for key in ("room", "house")}
        for room in rooms:
            self.assertTrue(self.rows[room].flags & esp.PARTIAL)
        held = {dict(row.groups).get(esp.CELL) for row in self.mine.values() if row.kind in esp.PLACED}
        self.assertEqual(held, rooms | {self.names["SIGuestLodge"].id})

    def test_a_mug_in_the_pocket_or_the_number_of_the_evening_says_who_comes(self):
        self.assertEqual([come(number) for number in (0, 5, 17, 27, 34, 60)], [0, 5, 11, 16, 19, 19])
        for t, inn in enumerate(INNS):
            tonight = self.names[land.NAMED(inn["town"], "Inn")].id
            for i, rank in enumerate(RANKS):
                person = self.own("person", t, i)
                members = dict(struct.unpack("<Ib3x", data) for tag, data in person.fields if tag == b"SNAM")
                self.assertEqual(members[self.names["SIGuests"].id], rank)
                *evenings, home = (self.rows[int.from_bytes(data, "little")]
                                   for tag, data in person.fields if tag == b"PKID")
                sits = inn["guests"][i]["does"] == "sits"  # Whoever finds no way to a seat stands like the others
                self.assertEqual([one.name for one in evenings], [
                    f"{way}{inn['name']}" for way in guests.WAYS[0 if sits else 1:2]])
                for evening in evenings:
                    asks = [esp.read_condition(data)[:4] for tag, data in evening.fields if tag == b"CTDA"]
                    self.assertEqual(asks, [
                        ("GetFactionRank", self.names["SIGuests"].id, "<=", tonight) if t else
                        ("GetItemCount", 0xF, ">=", self.names["SIMug"].id),
                        *[tuple(guests.SEEKS)] * (evening is not evenings[-1])])
                    self.assertEqual(struct.unpack("<bbBbb3xi", evening.first(b"PSDT")), (-1, -1, 0, 20, -1, 240))
                self.assertIsNone(home.first(b"CTDA"))
                there, = struct.unpack("<4xI", self.own("guest", t, i).first(b"XLKR"))
                self.assertEqual(there, self.own("place", t, i).id)

    def test_the_script_of_the_pockets_knows_who_is_who(self):
        quest = self.names["SIPocketsQuest"]
        attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
        given = attached.scripts[0].properties
        self.assertEqual((given["Hands"], given["Lines"]), (HANDS, PLAN["lines"]))
        self.assertEqual((len(HANDS), len(given["Alone"]), len(given["Face"])), (12, EACH, guests.HOMES))
        self.assertEqual({*given["Alone"], *given["Face"]}, {-1})
        held = [int.from_bytes(data, "little") for tag, data in quest.fields if tag == b"ALFR"]
        self.assertEqual(held, [self.own("guest", 0, i).id for i in range(EACH)])
        till = self.rows[given["Till"]]
        self.assertEqual(dict(till.groups).get(esp.CELL), self.names["SIGuestLodge"].id)
        usher = self.names["SIUsherQuest"]
        given = esp.read_scripts(usher.kind, usher.first(b"VMAD")).scripts[0].properties
        self.assertEqual(given["Pockets"], quest.id)

    def test_the_usher_knows_the_number_that_the_packages_of_the_bee_ask_for(self):
        """It stands in the script, because the plugin of an earlier release gives no such property."""
        said = (rehearse.SOURCES / "SIUsher.psc").read_text(encoding="ascii")
        number = int(re.search(r"Int Property Second = (0x[0-9A-F]+)", said)[1], 16)
        self.assertEqual(self.names[land.NAMED(INNS[1]["town"], "Inn")].id & 0xFFFFFF, number)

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
        with patch.object(assembly, "plan", lambda name: plan if name == "inns.json" else real(name)):
            with self.assertRaisesRegex(ValueError, "Mare04 cannot have the face 0EA0A2"):
                assembly.assemble(creation_kit() / "Data")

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
        rows = {row.id & 0xFFFFFF: row for row in esp.load(whole_mod.finished()[NAME]).records if row.id >> 24}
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
        inns, seen = Evenings(whole_mod.world().game, news=None), []
        for _ in range(8):
            inns.at(21.5)
            sign = int(inns.game.find(land.NAMED("Riften", "Inn")).value)
            tonight, out = inns.books["mTonight"], set()
            for i, face in enumerate(inns.known["Face"]):
                self.assertEqual(face >= 0, inns.books["mTown"][HOME0 + i] == 0)
                if face >= 0 and tonight[HOME0 + i] > 0:
                    out.add(face)
            left = {face for face in out if inns.coin(face) >= inns.game.find("SIMug").value}
            self.assertEqual(inns.inside(), (len(left), come(sign)))
            seen.append((len(out), sign))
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
        """The land needs some seconds for the day. Until then its number is that of the evening before, and nobody has
        coin for the Mare."""
        inns = Evenings()
        inns.at(19.3)
        inns.news(3, 3)
        inns.at(12)
        inns.game.wait(9)
        inns.game.play(0.05)
        self.assertEqual(inns.inside(), (0, 3))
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

    def test_whoever_is_missing_when_the_player_comes_in_comes_by_a_door(self):
        """Payday evening of 27 December 2026: the game had never loaded seven of fourteen guests, and as the player came in
        they were back in the closed room. Nobody looked for them before the next hour. Once an evening they are loaded, and
        on the next one they are there at once."""
        inns, spots = Evenings(), {}
        inns.game.unseen = math.inf
        for day in range(2):
            inns.at(12)
            inns.game.wait(8.2)
            inns.news(34, 0)
            inns.game.play(0.2)
            self.assertEqual(inns.inside(), (EACH, 0))
            inns.enter(0)
            inns.game.play(Fraction(1, 1000))
            self.assertEqual(inns.inside()[0], (0, EACH)[day])
            for _ in range(60):  # Seven seconds
                inns.game.play(Fraction(1, 1500))
                for i, who in enumerate(inns.people[:EACH]):
                    if day == 0 and who.cell is inns.game.player.cell:
                        spots.setdefault(i, min(math.dist(who.position[:2], door) for door in session_guests.ENTRANCES))
            self.assertEqual(inns.inside(), (EACH, 0), day)
            self.assertEqual([inns.coin(i) for i in range(EACH)], [MUGS] * EACH, day)
            inns.game.leave()
        self.assertEqual(len(spots), EACH)
        self.assertLess(max(spots.values()), session_guests.STEPS_IN)

    def test_without_that_look_they_are_missed_for_an_hour(self):
        """A planted fault: the usher does not look when the player has come in."""
        with idle("SIUsher", "Enter"), self.assertRaises(AssertionError):
            self.test_whoever_is_missing_when_the_player_comes_in_comes_by_a_door()

    def test_whoever_is_put_back_while_the_player_sits_there_is_missed_for_seconds(self):
        inns = Evenings()
        inns.game.unseen = math.inf
        inns.at(12)
        inns.game.wait(8.2)
        inns.news(34, 34)
        inns.enter(1)
        inns.game.play(0.3)
        for i in (2, 7):
            inns.people[EACH + i].MoveToMyEditorLocation(inns.game)
        self.assertEqual(inns.inside()[1], EACH - 2)
        inns.game.play(0.06)  # Eleven seconds
        self.assertEqual(inns.inside()[1], EACH)

    def lose(self, inns, t, times=1, who=(0, 5, 13)):
        """A full inn. As the player comes in these guests lose the way to their seat so many times in a row."""
        inns.game.unseen = math.inf
        inns.at(12)
        inns.game.wait(8.2)
        inns.news(34, 34)
        inns.enter(t)
        inns.game.play(0.5)  # Now the game knows all of them, and nobody comes later by the door
        inns.game.leave()
        inns.game.play(0.01)
        lost = [inns.people[EACH * t + i] for i in who]
        for one in lost:
            one.jams, one.told = times, True
        inns.enter(t)
        inns.game.play(Fraction(3, 180))  # Three seconds
        self.assertEqual([inns.ask(one) for one in lost], [("SIGuestSits", 0)] * len(lost))
        return lost

    def test_whoever_finds_no_way_to_a_seat_stands_aside_with_a_mug_and_then_sits_down(self):
        """On 27 December 2026 three of twelve stood before free seats of the Mare for as long as somebody looked, with the
        right package and at the same spot to the sixth digit."""
        for t in range(2):
            inns, carried = Evenings(), []
            lost = self.lose(inns, t)
            with patch.object(Actor, "arrive", lambda who, *_: carried.append(who)), self.subTest(INNS[t]["name"]):
                seen = []
                for _ in range(27):
                    inns.game.play(Fraction(1, 180))
                    seen.append({inns.ask(one) for one in lost})
                self.assertIn({("SIGuestStands", 0)}, seen)
                self.assertEqual(seen[-1], {("SIGuestSits", 3)})
                self.assertEqual(carried, [])  # Nobody is moved before the player's eyes
            self.assertEqual(inns.inside(), (EACH, EACH))

    def test_without_that_they_stand_there_until_midnight(self):
        """A planted fault: the usher does not look for such people."""
        with idle("SIUsher", "Help"):
            inns = Evenings()
        lost = self.lose(inns, 0)
        for hour in (21, 22, 23):  # The game lets them choose anew every fifteen seconds
            inns.at(hour)
            self.assertEqual({inns.ask(one) for one in lost}, {("SIGuestSits", 0)})

    def test_whoever_loses_the_way_again_and_again_has_a_seat_in_the_end(self):
        inns = Evenings()
        lost = self.lose(inns, 0, times=4)
        inns.game.play(Fraction(75, 180))
        self.assertEqual({inns.ask(one) for one in lost}, {("SIGuestSits", 3)})

    def test_whoever_stands_aside_as_the_player_leaves_sits_on_the_next_evening(self):
        inns = Evenings()
        lost = self.lose(inns, 0)
        inns.game.play(Fraction(8, 180))
        self.assertEqual({inns.ask(one) for one in lost}, {("SIGuestStands", 0)})
        inns.game.leave()
        inns = Evenings(inns.game.load(), news=None)
        inns.at(3)
        self.assertEqual(inns.home(), 2 * EACH)
        inns.at(19.3)
        inns.news(34, 34)
        inns.at(21)
        self.assertEqual({inns.ask(inns.people[i]) for i in (0, 5, 13)}, {("SIGuestSits", 3)})

    def test_after_a_brawl_everybody_sits_down_again(self):
        """Whoever watches a fight gets up and hears nobody, and the game goes on naming the package for the seat (SkyrimSE.exe
        1.7.104: 140739C10). So they look like people who have lost their way, all fourteen of them."""
        inns = Evenings()
        self.lose(inns, 0, times=0, who=())
        inns.game.play(0.1)
        crowd = [who for who in inns.people[:EACH] if inns.ask(who) == ("SIGuestSits", 3)]
        self.assertEqual(len(crowd), sum(guest["does"] == "sits" for guest in INNS[0]["guests"]))
        for long in (7, 20, 26, 32, 40, 200):  # Seconds
            for who in crowd:
                who.stares, who.arrived, who.seat = True, False, None
            inns.game.play(Fraction(long, 180))
            self.assertEqual({inns.ask(who) for who in crowd}, {("SIGuestSits", 0)})
            for who in crowd:
                who.stares, who.told = False, True
            with self.subTest(long):
                inns.game.play(Fraction(14, 180))
                self.assertEqual({inns.ask(who) for who in crowd}, {("SIGuestSits", 3)})
        self.assertEqual(inns.inside(), (EACH, EACH))

    def test_whoever_talks_to_the_player_or_is_dead_is_left_alone(self):
        inns = Evenings()
        talks, dead, other = self.lose(inns, 0)
        dead.Kill(inns.game)
        inns.game.talk = SimpleNamespace(person=talks)
        inns.game.play(Fraction(9, 180))
        self.assertEqual([who.GetActorValue(inns.game, "Variable07") for who in (talks, dead, other)], [0, 0, 1])
        inns.game.talk = None
        inns.game.play(Fraction(27, 180))
        self.assertEqual({inns.ask(who) for who in (talks, other)}, {("SIGuestSits", 3)})

    def test_nobody_else_is_sent_aside(self):
        """Those who sit, those who have come to stand, and whoever still walks in from the door."""
        inns, told = Evenings(), []
        inns.at(12)
        inns.enter(0)
        inns.game.wait(8.2)
        real = Actor.SetActorValue

        @functools.wraps(real)
        def noted(who, game, name, value):
            told.append((who, name, value))
            real(who, game, name, value)

        with patch.object(Actor, "SetActorValue", noted):
            inns.news(34, 34)
            inns.game.play(1.5)
            self.assertEqual(inns.seated(), (EACH, EACH))
        self.assertEqual(told, [])

    def test_yesterdays_guests_have_gone_home_when_a_day_goes_by_at_once(self):
        """At the Bee on 27 December 2026 eight guests sat on the evening after payday where the land had four. People whom
        nobody sees go on with what they do until the next full hour, and nobody asked whether anything still spoke for it."""
        inns = Evenings()
        inns.at(12)
        inns.game.wait(8.2)
        inns.news(17, 17)
        inns.game.play(0.2)
        self.assertEqual(inns.inside(), (come(17), come(17)))
        inns.game.wait(23.7)
        inns.news(3, 4)
        inns.game.play(0.2)
        self.assertTrue(any(who.deaf for who in inns.people))  # They would not have heard it
        self.assertEqual(inns.inside(), (come(3), come(4)))
        inns.game.wait(24)
        inns.news(17, 17)
        inns.game.play(0.2)
        self.assertEqual(inns.inside(), (come(17), come(17)))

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
            inns.at(19.3)
            inns.news(34, 34)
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
            if hour == 19.3:
                inns.news(34, 34)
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
                if inns.game.game_hour.value < 19.2:  # Otherwise that evening has been reckoned
                    inns.at(19.3)
                inns.news(mare, bee)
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
class FaceTests(unittest.TestCase):
    """Who stands for whom. The homes are those of the land with which a game begins."""

    def crews(self, inns):
        """The homes whose people stand in the line of each farm. The master is not among them."""
        boss, owner = inns.books["mBoss"], inns.books["mOwner"]
        return {farm: {home for home in range(HOME0, HOME0 + guests.HOMES) if boss[home] == farm and owner[farm] != home}
                for farm in PLAN["lines"]}

    def held(self, inns):
        """{home: guest} for the homes of Whiterun, after a look at what always has to be true."""
        face, alone, town = inns.known["Face"], inns.known["Alone"], inns.books["mTown"]
        for i, one in enumerate(face):
            self.assertEqual(one >= 0, town[HOME0 + i] == 0, i)
        for one, home in enumerate(alone):
            if home >= 0:
                self.assertIn(one, HANDS)
                self.assertEqual(face[home], one)
        return {HOME0 + i: one for i, one in enumerate(face) if one >= 0}

    def move(self, inns, home, town=None, boss=None):
        if town is not None:
            inns.books["mTown"][home] = town
            inns.books["mBoss"][home] = -1
        if boss is not None:
            inns.books["mBoss"][home] = boss
        inns.game.call(inns.pockets, "Know")
        inns.game.settle()

    def small(self, many=5):
        """The inns in a land whose farms with a line have so many hands each, before anybody has a face."""
        inns = Evenings(news=None)
        books = inns.books
        free = [home for home in range(HOME0, HOME0 + guests.HOMES)
                if books["mTown"][home] == 0 and home not in books["mOwner"]]
        for home in free:
            books["mBoss"][home] = -1
        for i, farm in enumerate(PLAN["lines"]):
            for home in free[many * i:many * (i + 1)]:
                books["mBoss"][home] = farm
        inns.news(0, 0)
        inns.game.settle()
        return inns

    def test_every_hand_of_a_farm_with_a_line_has_a_face_alone(self):
        inns = self.small()
        held, crews = self.held(inns), self.crews(inns)
        hands = [home for crew in crews.values() for home in crew]
        self.assertGreater(len(hands), 5)
        self.assertEqual(len({held[home] for home in hands}), len(hands))
        self.assertEqual({len(inns.homes(held[home])) for home in hands}, {1})
        many = [len(inns.homes(one)) for one in range(EACH) if inns.known["Alone"][one] < 0]
        self.assertGreater(min(many), 0)  # Nobody is left without a home
        self.assertLessEqual(max(many) - min(many), 1)

    def test_a_face_keeps_its_homes_whatever_they_do(self):
        inns = self.small()
        before, crew = self.held(inns), sorted(self.crews(inns)[PLAN["lines"][0]])
        self.move(inns, crew[0], boss=16)  # Works elsewhere now
        self.assertEqual(self.held(inns), before)
        self.move(inns, crew[1], town=4)
        after = self.held(inns)
        self.assertEqual({home: one for home, one in before.items() if home != crew[1]}, after)
        self.move(inns, crew[1], town=0)  # Back again, but without a master there
        after = self.held(inns)
        self.assertEqual(inns.known["Alone"][after[crew[1]]], -1)
        self.move(inns, crew[1], boss=PLAN["lines"][1])
        self.assertEqual(len(inns.homes(self.held(inns)[crew[1]])), 1)

    def test_when_there_are_more_hands_than_faces_two_who_work_together_share_one(self):
        inns = self.small()
        first, second = PLAN["lines"]
        gone = sorted(self.crews(inns)[first])[0]
        self.move(inns, gone, boss=-1)
        idle = [home for home in self.held(inns) if inns.books["mBoss"][home] not in (first, second)
                and home != gone and inns.books["mOwner"][second] != home and inns.books["mOwner"][first] != home]
        for home in idle[:8]:
            self.move(inns, home, boss=second)
        held, crews = self.held(inns), self.crews(inns)
        self.assertGreater(sum(map(len, crews.values())), len(HANDS))
        self.assertGreater(len(inns.homes(held[gone])), 1)  # That face was needed
        for farm, crew in crews.items():
            for home in crew:
                self.assertIn(held[home], HANDS)
                self.assertTrue(set(inns.homes(held[home])) <= crew, farm)
                self.assertLess(len(inns.homes(held[home])), 3)
        self.move(inns, idle[0], boss=second)  # And nobody changes places on the next evening
        self.assertEqual(self.held(inns), held)

    def test_the_last_home_of_the_land_has_a_face_like_all_others(self):
        inns = self.small()
        last = HOME0 + guests.HOMES - 1
        self.move(inns, last, town=0)
        face = self.held(inns)[last]
        self.assertEqual(inns.homes(face)[-1], last)
        inns.at(19.3)
        inns.evening({})
        inns.books["mTonight"][last] = MUGS
        inns.at(20.9)
        self.assertEqual(inns.coin(face), MUGS)
        inns.game.rob(inns.people[face])
        inns.game.settle()
        self.assertEqual(inns.note(face)["Stolen"], MUGS)
        inns.game.call(inns.pockets, "Before")
        inns.game.settle()
        self.assertEqual(inns.note(face)["Stolen"], 0)

    def test_the_payday_part_gets_the_hands_and_books_what_they_got(self):
        inns = self.small()
        farm, books = PLAN["lines"][0], inns.books
        crew, day = sorted(self.crews(inns)[farm]), books["sDays"]
        books["mPayon"][farm], books["mDue"][farm] = day + 1, WAGE
        for home in crew:
            books["mSeen"][home], books["mAway"][home], books["mEarly"][home] = day - 6, 0, 0
        books["mCoin"][farm], books["mLaid"][farm] = 500, WAGE * (len(crew) - 1)
        inns.game.call(inns.pockets, "Muster", farm)
        inns.game.settle()
        people, due = inns.known["Crew"], inns.known["Due"]
        self.assertEqual([who for who in people if who], [inns.people[self.held(inns)[home]] for home in crew])
        self.assertEqual(list(due[:len(crew)]), [WAGE] * len(crew))
        coin = {home: books["mCoin"][home] for home in crew}
        for home in crew:
            inns.game.call(inns.pockets, "Handed", farm, inns.people[self.held(inns)[home]], WAGE)
        inns.game.settle()
        got = {home: books["mCoin"][home] - coin[home] for home in crew}
        self.assertEqual(sorted(got.values()), [0] + [WAGE] * (len(crew) - 1))  # The last one: nothing is laid out for them
        self.assertEqual((books["mCoin"][farm], books["mLaid"][farm]), (500 - WAGE * (len(crew) - 1), 0))


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class PocketTests(unittest.TestCase):
    """Real coin in the pockets of the guests of the Mare, and what becomes of it in the books."""

    def setUp(self):
        self.inns = Evenings()
        self.game, self.till = self.inns.game, self.inns.game.find("REFR 001DE2")

    def out(self, *purses, hour=21.0):
        """An evening on which the first guests go out with so much coin, a little before this hour."""
        self.inns.at(19.3)
        self.inns.evening(dict(enumerate(purses)))
        self.inns.at(hour)

    def here(self):
        return [i for i in range(EACH) if self.inns.people[i].cell.id == int(INNS[0]["room"], 16)]

    def books(self, *faces):
        """The coin of these guests' homes and of the innkeeper in the books."""
        books = self.inns.books
        return [sum(books["mCoin"][home] for home in self.inns.homes(face)) for face in faces] + [
            books["mCoin"][books["mHost"][0]]]

    def settle(self):
        """What SIStreet does before the next evening. Returns the coin that went in, after a look at the rest."""
        self.game.settle()
        held, player = sum(self.inns.books["mCoin"]), self.inns.books["mCoin"][510]
        self.game.call(self.inns.pockets, "Before")
        self.game.settle()
        self.assertEqual(self.inns.books["mCoin"][510], player)
        return sum(self.inns.books["mCoin"]) - held

    def test_a_mug_an_hour_goes_into_the_till_and_whoever_has_none_left_goes_home(self):
        mug = int(self.inns.books["mAsk"][self.inns.books["mHost"][0]] // 10)
        self.out(mug, 2 * mug, 3 * mug + 1, 9 * mug, hour=20.9)
        self.assertEqual(self.game.find("SIMug").value, mug)
        self.assertEqual((self.here(), self.till.items.get(self.game.gold, 0)), ([0, 1, 2, 3], 0))
        seen = []
        for hour in (21.9, 22.9, 23.9, 0.9):
            self.inns.at(hour)
            seen.append((self.here(), [self.inns.coin(i) for i in range(4)]))
        self.assertEqual([who for who, _ in seen], [[1, 2, 3], [2, 3], [3], []])
        self.assertEqual([coins[:3] for _, coins in seen], [[0, mug, 2 * mug + 1], [0, 0, mug + 1], [0, 0, 1], [0, 0, 0]])
        pockets = [coins[3] for _, coins in seen]
        self.assertEqual(pockets[-1], 0)
        self.assertEqual(max(a - b for a, b in zip([9 * mug, *pockets], pockets)), -(-9 * mug // 4))
        self.assertEqual(self.till.items[self.game.gold], 15 * mug + 1)
        self.inns.at(2)
        self.assertEqual((self.inns.home(), self.settle()), (2 * EACH, 0))

    def test_after_hours_that_nobody_saw_only_those_are_there_who_still_have_coin(self):
        mug = int(self.inns.books["mAsk"][self.inns.books["mHost"][0]] // 10)
        self.inns.at(12)
        self.game.wait(10.5)
        self.inns.evening({0: mug, 1: 2 * mug, 2: 3 * mug, 3: 9 * mug})
        self.game.play(0.2)
        self.assertEqual(self.here(), [2, 3])

    def test_coin_that_the_game_throws_away_when_it_first_loads_somebody_is_put_back(self):
        self.game.unseen = math.inf  # Whoever is back in the closed room for it comes in by the door at once
        self.out(MUGS, MUGS, MUGS, hour=20.8)
        self.inns.enter(0)
        self.game.play(0.05)
        self.assertEqual([self.inns.coin(i) for i in range(4)], [MUGS] * 3 + [0])
        self.assertTrue(all(self.inns.people[i].known for i in range(3)))
        self.game.play(0.1)
        self.assertEqual((self.here(), self.settle()), ([0, 1, 2], 0))

    def test_without_that_everybody_would_get_up_when_the_player_comes_in(self):
        """A planted fault: nobody puts the coin back."""
        with idle("SIGuest", "Mend"):
            self.setUp()
        with self.assertRaises(AssertionError):
            self.test_coin_that_the_game_throws_away_when_it_first_loads_somebody_is_put_back()

    def test_a_stolen_purse_empties_a_seat_and_the_home_has_lost_it(self):
        self.out(MUGS, MUGS, hour=20.8)
        self.inns.enter(0)
        self.game.play(0.05)
        before, coin = self.books(0, 1), self.inns.books["mTries"][:]
        self.assertEqual(self.game.rob(self.inns.people[0]), MUGS)
        self.game.play(0.5)
        self.assertNotIn(0, self.here())
        self.assertIn(1, self.here())
        self.assertEqual(self.settle(), -MUGS)  # It is the player's now, whose coin the books do not know
        after = self.books(0, 1)
        self.assertEqual([b - a for a, b in zip(before, after)], [0, 0, -MUGS])  # The innkeeper never sees it
        self.assertGreater(sum(self.inns.books["mTries"]), sum(coin))
        self.assertEqual((self.settle(), self.inns.note(0)["Stolen"]), (0, 0))  # Asked twice, booked once

    def test_a_coin_slipped_into_a_pocket_fills_a_seat(self):
        mug = int(self.inns.books["mAsk"][self.inns.books["mHost"][0]] // 10)
        self.out(MUGS, hour=20.2)
        who, home = self.inns.people[4], self.inns.homes(4)[0]
        self.game.move(self.game.gold, 500, None, self.game.player)
        self.game.move(self.game.gold, mug + 1, self.game.player, who)
        before, purse = self.books(4), self.inns.books["mCoin"][home]
        self.game.settle()
        self.game.call(self.inns.usher, "News")  # In the closed room nobody could do this, so nobody looks
        self.inns.at(20.95)
        self.assertEqual(self.here(), [0, 4])
        self.inns.at(21.9)  # One mug is drunk, the coin that is left buys none
        self.assertEqual((self.here(), self.inns.coin(4)), ([0], 1))
        self.assertEqual(self.settle(), mug + 1)
        self.assertEqual([b - a for a, b in zip(before, self.books(4))], [1, mug])
        self.assertEqual(self.inns.books["mCoin"][home], purse + 1)
        self.inns.at(19.3)
        self.inns.evening({0: MUGS})
        self.game.play(0.02)
        self.assertEqual((self.inns.coin(4), self.settle()), (0, 0))  # The rest is at home

    def test_what_a_dead_guest_had_on_them_belongs_to_the_home_until_somebody_takes_it(self):
        self.out(MUGS, MUGS, hour=20.8)
        self.inns.enter(0)
        self.game.play(0.05)
        before = self.books(0, 1)
        for i in (0, 1):
            self.inns.people[i].Kill(self.game, self.game.player)
        self.inns.at(19.3)
        self.assertEqual(self.settle(), 0)
        self.inns.evening({0: MUGS, 1: MUGS, 2: MUGS})
        self.game.play(0.1)
        self.assertEqual([self.inns.coin(i) for i in (0, 1, 2)], [MUGS] * 3)  # No second purse for a body
        rest = self.books(0)
        self.assertEqual(self.game.rob(self.inns.people[0]), MUGS)
        self.assertEqual(self.settle(), -MUGS)
        self.assertEqual([b - a for a, b in zip(rest, self.books(0))], [0, -MUGS])
        self.game.leave()
        self.game.wait(8 * 24)
        self.game.play(2)
        self.assertEqual([self.inns.people[i].dead for i in (0, 1)], [False, False])
        self.assertEqual([self.inns.coin(i) for i in (0, 1)], [0, 0])
        self.assertEqual((self.settle(), len(before)), (0, 3))

    def test_pay_in_the_pocket_can_be_stolen_and_goes_home_with_the_evening(self):
        payer, hand = self.inns.people[18], self.inns.people[0]
        home = self.inns.homes(0)[0]
        self.inns.at(18)
        self.game.move(self.game.gold, 2 * WAGE, None, payer)
        self.game.move(self.game.gold, WAGE, payer, hand)
        self.inns.books["mCoin"][home] += WAGE  # As Handed does
        purse = self.inns.books["mCoin"][home]
        self.assertEqual(self.inns.note(0)["Pay"], 0 if self.game.threads else WAGE)
        self.game.settle()
        self.game.rob(hand, count=5)
        self.game.settle()
        self.assertEqual((self.settle(), self.inns.books["mCoin"][home]), (-5, purse - 5))
        self.inns.at(19.3)
        self.inns.evening({})
        self.game.play(0.02)
        self.assertEqual((self.inns.coin(0), self.settle()), (0, 0))

    def test_what_the_books_cannot_give_today_they_give_later(self):
        self.out(MUGS)
        home, host = self.inns.homes(0), self.inns.books["mHost"][0]
        books = self.inns.books
        coin = {one: books["mCoin"][one] for one in home}
        for one in (*home, host):
            books["mCoin"][one] = 0
        self.game.rob(self.inns.people[0])
        self.game.settle()
        self.assertEqual((self.settle(), self.inns.note(0)["Stolen"]), (0, MUGS))
        for one in home:
            books["mCoin"][one] = coin[one] + MUGS
        self.assertEqual((self.settle(), self.inns.note(0)["Stolen"]), (-MUGS, 0))

    def test_a_gold_rain_in_midweek_fills_the_room(self):
        """Sixty coins for every home of Whiterun just before a thin evening. The real land, with the calendar's days."""
        inns = Evenings(whole_mod.world().game, news=None)
        seen = []
        for day in range(9):
            inns.at(21)
            seen.append(inns.inside()[0])
        thin = min(range(3, 9), key=lambda day: seen[day]) - 1
        inns = Evenings(whole_mod.world().game, news=None)
        for day in range(thin):
            inns.at(21)
        inns.at(18)
        for home in range(HOME0, HOME0 + guests.HOMES):
            if inns.books["mTown"][home] == 0:
                inns.books["mCoin"][home] += 60
        inns.at(21)
        rain = [inns.inside()[0]]
        inns.at(21)
        rain.append(inns.inside()[0])
        self.assertLess(seen[thin], 9, seen)
        self.assertGreater(max(rain), 13, (seen, rain))


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class SessionTests(unittest.TestCase):
    def test_it_never_looks_like_a_frozen_game(self):
        with silence.measured() as longest:
            _, log, _ = play()
        self.assertLess(longest[0][0], silence.MOST, longest[0][1])
        lines = log.splitlines()
        for many in range(0, len(lines), 5):  # And the judge says what is missing if it ends anywhere
            list(session_guests.met("\n".join(lines[:many])))

    def test_a_week_without_a_word_is_noticed(self):
        """That is how the session ended on 27 December 2026, and the last three claims were never seen."""
        source = (rehearse.SOURCES / "SIGuestsTest.psc").read_text(encoding="ascii")
        self.assertEqual(source.count("    Days(7)\n"), 1)
        real, made = rehearse.compiled, rehearse.compiled(session_guests.TEST.scripts)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for path in rehearse.SOURCES.glob("*.psc"):
                shutil.copyfile(path, Path(folder) / path.name)
            (Path(folder) / "SIGuestsTest.psc").write_text(
                source.replace("    Days(7)\n", "    Hour(7, 20.5)\n"), encoding="ascii")
            rehearse.build_scripts(["SIGuestsTest"], Path(folder) / "made", sources=Path(folder))
            made["SIGuestsTest"] = pex.read((Path(folder) / "made" / "SIGuestsTest.pex").read_bytes())
        with silence.measured() as longest, patch.object(
                rehearse, "compiled", lambda names: made if "SIGuestsTest" in names else real(names)):
            play()
        self.assertGreater(longest[0][0], silence.MOST)
        self.assertIn("guests,settled", longest[0][1])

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
                # The usher leaves those without coin at home, so only their wishes and those who sit there already show it
                ("everybody wants to be at the Mare whatever the land says", whole_mod.without("SIGuestSitsMare", b"CTDA"), {
                    "Mare, 17 in the land: the first 11 want to be there",
                    "Mare, 4 in the land: the first 4 want to be there",
                    "Whoever has lost their purse gets up", "Whoever had coin for one mug only gets up"}),
                ("half of the Bee's guests have no home in the evening", whole_mod.altered(
                    "SIToTheHouseBee", b"PSDT", ends_at_noon), {  # On the first evening nobody was there before
                    "Bee, 17 in the land: all of them are there when the player comes in",
                    "Bee, 4 in the land: all of them are there when the player comes in"})):
            with self.subTest(title):
                self.assertEqual(set(play(change)[0]), complaints)
        with idle("SIGuest", "OnItemRemoved"), self.subTest("nobody hears what is taken out of a pocket"):
            self.assertEqual(set(play()[0]), {
                "What the player took is gone from the books, what they gave is there, and both only once",
                "A dead guest still has their coin, and the pocket knows who took it"})

    def test_the_judge_knows_a_pause_from_somebody_who_stands_there_for_good(self):
        """The rows are made up after the evening on which three of twelve stood. about is 1 for the inn and 3 for the inn
        without a way to a seat."""
        sits, stands, aside, walks = (1, 1, 3), (1, 1, 0), (1, 3, 0), (1, 1, 0)
        rows = {i: (*sits, *INNS[0]["guests"][i]["at"]) for i in range(EACH) if INNS[0]["guests"][i]["does"] == "sits"}

        def failed(first, last, spare=0):
            looks = {0: {**rows, 0: first}, 2: {**rows, 0: last}}
            return [claim.partition(": ")[2] for claim, held, _ in session_guests.visit(0, 34, looks, spare, {*rows})
                    if not held]

        spot, other, seat = (-83.0, 185.0, 68.0), (-60.0, 150.0, 68.0), "everybody who wants a seat has one"
        self.assertEqual(failed((*stands, *spot), rows[0]), [])
        self.assertEqual(failed((*stands, *spot), (*stands, *spot)), [seat, "nobody stands still where a seat is free"])
        self.assertEqual(failed((*stands, *spot), (*stands, *spot), 1), ["nobody stands still where a seat is free"])
        self.assertEqual(failed((*walks, *spot), (*walks, *other), 1), [])
        self.assertEqual(failed((*walks, *other), (*aside, *spot), 1), [])
        self.assertEqual(failed((*stands, *spot), (*aside, *spot), 1), ["nobody stands still where a seat is free"])
        bard, listens = (380.0, -640.0, 68.0), (1, 4, 0)  # Farther from the own place than anybody else may stand
        self.assertEqual(failed((*listens, *bard), (*listens, *bard)), [])
        self.assertEqual(failed((*listens, *bard), (1, 0, 0, *bard)), [seat, "nobody is stuck"])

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
                ("guests,meant,", f"guests,meant,{'1' * 20}\nguests,meant,", "And everybody comes in"),
                ("guests,life,a day later,1,1", "guests,life,a day later,1,0", "The dead one lies there"),
                ("guests,coin,34,1140,1140", "guests,coin,34,1140,0", "Mare: every pocket holds"),
                ("guests,seats,", "guests,seats,99,99\nguests,seats,", "The land has given coin"),
                ("guests,taken,60,", "guests,taken,60,9", "Whoever has lost their purse"),
                ("guests,given,45,", "guests,given,45,9", "Whoever is given coin"),
                ("guests,mug,", "guests,mug,3,168,126,41,2.0,0,9\nguests,mug,", "When the hour is full"),
                ("guests,mug,", "guests,mug,3,168,126,42,2.0,1,9\nguests,mug,", "Whoever had coin for one mug"),
                ("guests,books,", "guests,books,9,9,114,0,0,0\nguests,books,", "What the player took is gone"),
                ("guests,body,60,60,60", "guests,body,60,60,0", "A dead guest still has"),
                ("guests,settled,0,", "guests,settled,60,", "And on the next evening the land"),
                ("guests,done,21", "guests,done,20", "The session reached its end")):
            with self.subTest(complaint):
                claims = session_guests.met(whole_mod.other_words(log, old, new))
                failed = [claim for claim, held, _ in claims if held is False]
                self.assertTrue(any(claim.startswith(complaint) for claim in failed), failed)


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class OldSaveTests(unittest.TestCase):
    def test_whoever_sits_at_the_mare_during_the_update_stays_that_evening(self):
        """Up to town-4b a number of the land sent them there. The books of that evening say nothing of coin."""
        name = next((name for name in ("town-4b", "town-4") if package(name)), None)
        if not name:
            self.skipTest("nobody has kept the package of the last release")
        old = takeover.world_of(*takeover.release(package(name), heavy=False),
                                skyrim=creation_kit() / "Data" / "Skyrim.esm", clamp=True)
        old.game.settle()
        inns, before = Evenings(old.game, news=None), 0
        for _ in range(8):
            inns.at(21)
            before = inns.inside()[0]
            if before > 9:
                break
        self.assertGreater(before, 9)
        inns = Evenings(takeover.take_over(old, old.game.save(), whole_mod.world()).load(), news=None)
        inns.game.play(0.4)
        self.assertEqual(inns.inside()[0], before)
        inns.game.unseen = math.inf  # The game has never loaded these people, so they come in by the door
        inns.enter(0)
        inns.game.play(0.4)
        self.assertEqual((inns.inside()[0], inns.coin(0) > 0), (before, True))
        lost = inns.people[0]  # The script of that save has no list of those who find no way to a seat
        lost.jams, lost.told = 1, True
        inns.game.play(0.01)
        self.assertEqual(inns.ask(lost), ("SIGuestSits", 0))
        inns.game.play(0.2)
        self.assertEqual(inns.ask(lost), ("SIGuestSits", 3))
        inns.game.leave()
        for _ in range(3):  # From the next evening on their purses count
            inns.at(19.6)
            tonight = sum(inns.books["mTonight"][home] for home in range(HOME0, HOME0 + guests.HOMES)
                          if inns.books["mTown"][home] == 0)
            self.assertEqual(sum(inns.coin(i) for i in range(EACH)), tonight)
            inns.at(3)
            self.assertEqual(inns.home(), 2 * EACH)

    def test_every_earlier_release_gets_its_guests(self):
        """And none of the people whom the save knows is lost for it."""
        played = 0
        for release in ("town-1", "town-2", "town-3", "town-4", "town-4b"):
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
                if clock := game.names.get("SIFabricClock"):  # It runs in a save that has the land. Here the test says all
                    clock.UnregisterForUpdateGameTime(game)
                inns.at(19.3)
                inns.news(17, 34)
                inns.at(21)  # Here nobody has called Renew(), so the price of a mug is any number
                self.assertEqual(inns.inside(), (11, EACH))
                inns.at(3)
                self.assertEqual(inns.home(), 2 * EACH)
                self.assertTrue(held.keys() <= {thing.name for thing in inns.game.living})
                played += 1
        if not played:
            self.skipTest("nobody has kept the package of an earlier release")


if __name__ == "__main__":
    unittest.main()
