"""Rooms at the two inns: their records, where people lie, their nights in the simulated game, and how an older save
gets them.

In most tests the test says what the land has reckoned for tonight. The stock answers of the keepers and RentRoomScript
are played by fake_inns.py."""

from fractions import Fraction
import functools
import itertools
import math
import random
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from integration import assembly, esp, fake_inns, guests, land, lodging, rehearse, session_lodging, takeover
from integration.branch_plugin import NAME
from integration.fake_people import Actor
from integration.fake_talk import speak_to
from integration.people import borrows_face
from integration.talk import RECORDING
from records import archived, iter_records
from tests import silence, whole_mod
from tests.test_integration_compile import creation_kit
from tests.test_integration_guests import DOORS, Floor, idle, rooms
from tests.test_integration_house import package


NUMBERS, INNS = lodging.names(), assembly.plan("inns.json")["inns"]
MARE, BEE = 0, 1
TOWNS = [land.TOWNS[inn.town] for inn in lodging.INNS]
VISITOR, SOMEBODY = 510, 230  # In the books of the land
RIVERWOOD = "stock 0133C6"  # The room of the Sleeping Giant Inn
INSIDE = (-128, -1060, 74), (-205, -590, 70)
# Where people also go all the time: behind the counter, and through a door into a back room
CENTRES = ((336, -416), (-128, 360)), ((658, -215), (-150, 64))
BODY = 12  # Half of the width that somebody takes up who lies there. The bedroll itself is low
RENT, BED, LIES_THERE = "I'd like to rent a room. ({})", "Would you give me your bed? ({} gold)", 3


def world(**options):
    return whole_mod.world(**options)


def play(*changes, **options):
    """The live session with the simulated game in place of Skyrim."""
    return whole_mod.play("lodging", *changes, **options)


class Evening:
    """A game in which the land has reckoned its first evening, or an older save. What it says of rooms comes from the
    test."""

    def __init__(self, game=None, hour=19.5):
        self.game = game or first(hour).save()
        if game:
            game.move(game.gold, 1000, None, game.player)

    # Everything by name, because a load makes a new game of it

    def script(self, quest, name):
        return self.game.instance(self.game.find(quest), name)

    @property
    def lodging(self):
        return self.script("SILodgingQuest", "SILodging")

    @property
    def books(self):
        return self.script("SIFabricBooks", "SIFabric")

    def stock(self, digits):
        return self.game.find(f"stock {digits}")

    def bed(self, inn):
        return self.stock(lodging.INNS[inn].bed)

    def keeper(self, inn):
        return self.stock(lodging.INNS[inn].placed)

    def thing(self, name, inn):
        return self.game.find(f"REFR {NUMBERS[name + lodging.INNS[inn].name]:06X}")

    def people(self, inn):
        return [self.game.find(f"ACHR {NUMBERS[f'Stranger{i}{lodging.INNS[inn].name}']:06X}") for i in range(3)]

    def number(self, name, inn=None):
        return int(self.game.find(name if inn is None else name + lodging.INNS[inn].name).value)

    # What happens

    def at(self, hour):
        """The next time that the clock shows this hour."""
        now = self.game.clocks["game"]
        self.game.play((Fraction(hour) - now) % 24)

    def wait(self, seconds):
        self.game.play(Fraction(seconds, 180))  # Hours, of which twenty go by in one

    def tell(self, inn, beds, slept, price, outside=0, sleeper=SOMEBODY):
        """What the land has reckoned for tonight."""
        for name, value in (("mBeds", beds), ("mSlept", slept), ("mBed", price), ("mOutside", outside),
                            ("mSleeper", sleeper)):
            self.books[name][TOWNS[inn]] = value
        self.game.call(self.game.find("SILodgingQuest"), "News")
        self.wait(3)

    def row(self, name, inn=MARE):
        return self.books[name][TOWNS[inn]]

    def go(self, cell, position):
        self.game.player.arrive(self.game, self.game.find(cell), tuple(map(float, position)))
        self.game.settle()

    def enter(self, inn):
        self.go(f"stock {lodging.INNS[inn].room}", INSIDE[inn])
        self.wait(1)

    def leave(self):
        self.go("SIBackOffice", (0, 0, 0))
        self.wait(1)

    def offers(self, who):
        """What the player can say about a bed, and how it sounds."""
        talk = speak_to(self.game, who)
        found = [sentence for sentence in talk.offers if "room" in sentence or "bed" in sentence]
        talk.leave()
        return found

    def say(self, who, sentence):
        talk = speak_to(self.game, who)
        talk.say(sentence)
        talk.leave()
        self.wait(3)

    def purse(self, who=None):
        return (who or self.game.player).items.get(self.game.gold, 0)

    def land(self):
        """All coin in the books."""
        return sum(self.books["mCoin"]) + sum(self.books["mPot"])

    def owner(self, inn):
        owner = self.bed(inn).owner
        return {self.game.player.base: "player", self.keeper(inn).base: "keeper",
                self.game.find("SILodgers"): "lodgers"}.get(owner, owner)

    def kits(self, inn):
        """Whether each bedroll lies there. Seat and sack have to agree."""
        shown = []
        for i in range(3):
            things = {self.thing(name, inn).disabled for name in ("Roll0",) if i == 0} or {
                self.thing(f"{name}{i}", inn).disabled for name in ("Roll", "Seat", "Sack")}
            if len(things) > 1:
                raise AssertionError(f"part of bedroll {i} is there")
            shown.append(not things.pop())
        return shown

    def asleep(self, inn):
        return [who.cell is self.bed(inn).cell and who.GetSleepState(self.game) == LIES_THERE for who in
                self.people(inn)]


    def does(self, who):
        """The package that somebody has chosen, whether they sit and whether they sleep."""
        return who.current.name, who.GetSitState(self.game), who.GetSleepState(self.game)

    def lose(self, who, times=1):
        """They are on their way through the room of the player and lose it, so many times in a row. In the Mare on 27
        December 2026 a lodger stood there like that."""
        if who.cell is not self.game.player.cell or not who.way:
            raise AssertionError(f"{who} is not on the way: {self.does(who)}")
        who.jams, who.told = times, True
        self.wait(1)


def losing(name, near, far):
    """A patch: whoever has this package loses the way once, between so many units from the end of it."""
    choose, lost = Actor._choose, set()

    def loses(who, game):
        if who.name not in lost and who.way and who.current.name == name and near < math.dist(
                who.position, who.way[-1][1]) < far:
            lost.add(who.name)
            who.jams = 1
        choose(who, game)

    return patch.object(Actor, "_choose", loses)


@functools.lru_cache(maxsize=4)
def first(hour):
    """The first time that the clock of a new game shows this hour. Take a copy."""
    made = world()
    fake_inns.open_inns(made)
    made.game.settle()
    now = Evening(made.game)
    now.go("SIBackOffice", (0, 0, 0))
    now.at(hour)
    return now.game


# --- The records

@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {row.id: row for row in esp.load(whole_mod.finished()[NAME]).records}
        cls.ours = {number & 0xFFFFFF: row for number, row in cls.rows.items() if number >> 24}
        wanted = {int(inn.keeper, 16) for inn in lodging.INNS} | {
            int(face, 16) for person in lodging.PEOPLE for face in person.faces}
        cls.people = {int(row.key[-6:], 16): row for row in iter_records(
            [creation_kit() / "Data" / "Skyrim.esm"], {b"NPC_"}) if int(row.key[-6:], 16) in wanted}

    def test_every_number_is_ours_and_used_once(self):
        self.assertEqual(len(set(NUMBERS.values())), len(NUMBERS))
        self.assertTrue(all(0x1F00 <= number < 0x2000 for number in NUMBERS.values()))
        self.assertTrue(set(NUMBERS.values()) <= self.ours.keys())

    def test_the_stock_game_changes_in_two_records(self):
        """The price is no constant any more but still ten, and the topic has one more answer behind the first."""
        self.assertEqual([row.id for row in self.rows.values() if not row.id >> 24 and row.kind in (b"GLOB", b"DIAL",
                         b"INFO", b"NPC_", b"QUST", b"FACT")], [lodging.ROOM_COST, lodging.TOPIC])
        cost, topic = self.rows[lodging.ROOM_COST], self.rows[lodging.TOPIC]
        self.assertEqual((cost.flags & lodging.CONSTANT, cost.first(b"FLTV"), cost.first(b"FNAM")), (
            0, esp.numbers("f", 10), b"s"))
        self.assertEqual(topic.number(b"TIFC"), lodging.STOCK_ANSWERS + 1)
        none = self.ours[lodging.IDS["LodgingNone"]]
        self.assertEqual((none.number(b"PNAM"), none.groups[-1][1]), (lodging.RENTED, lodging.TOPIC))

    def test_these_are_the_beds_that_the_keepers_let(self):
        for inn, row in zip(lodging.INNS, INNS):
            self.assertEqual([inn.name, inn.town, inn.room, inn.door, inn.gate, inn.crime, inn.citizens], [
                row[key] for key in ("name", "town", "room", "door", "gate", "crime", "citizens")])
            keeper = self.people[int(inn.keeper, 16)]
            script = next(script for script in esp.read_scripts(b"NPC_", keeper.fields[b"VMAD"][0]).scripts
                          if script.name.lower() == "rentroomscript")
            self.assertEqual(script.properties["Bed"], int(inn.bed, 16))

    def test_every_life_has_a_face_and_a_voice_that_has_the_lines(self):
        data = creation_kit() / "Data"
        files = [path for archive in data.glob("Skyrim - Voices*.bsa") for path in archived(archive)]
        heard = {(found[2], int(found[3], 16)) for found in map(RECORDING.fullmatch, files) if found}
        voices = {int(row.key[-6:], 16): row.edid.lower() for row in iter_records(
            [data / "Skyrim.esm"], {b"VTYP"})}
        for i, person in enumerate(lodging.PEOPLE):
            inn = i // lodging.EACH
            theirs = {face for row in INNS[inn]["guests"] for face in row["faces"]}
            others = [face for k, other in enumerate(lodging.PEOPLE) if k != i and k // lodging.EACH == inn
                      for face in other.faces]
            for face in person.faces:
                donor = self.people[int(face, 16)]
                self.assertFalse(face in theirs or face in others or borrows_face(donor.fields), face)
                voice = voices[int.from_bytes(donor.fields[b"VTCK"][0], "little")]
                self.assertLessEqual({(voice, lodging.SURE), (voice, lodging.NO)}, heard, face)

    def test_nothing_lies_in_the_hall_until_it_is_needed(self):
        for inn in lodging.INNS:
            for i in range(lodging.EACH):
                roll = self.ours[NUMBERS[f"Roll{i}{inn.name}"]]
                self.assertTrue(roll.flags & esp.DISABLED_FLAG)
                self.assertEqual(roll.number(b"XOWN") & 0xFFFFFF, lodging.IDS["SILodgers"])
                for name in ("Seat", "Sack") if i else ():
                    self.assertEqual(self.ours[NUMBERS[f"{name}{i}{inn.name}"]].first(b"XESP"),
                                     esp.numbers("II", roll.id, 0))


# --- Where they lie. The simulated game knows neither walls nor furniture

def off(x, y, middle, turn, wide, long):
    """How far a place is from a turned box on the floor, given by half its size. Nought within it."""
    east, north, turn = x - middle[0], y - middle[1], math.radians(turn)
    east, north = east * math.cos(turn) - north * math.sin(turn), east * math.sin(turn) + north * math.cos(turn)
    return math.hypot(max(abs(east) - wide, 0), max(abs(north) - long, 0))


def spot(kit, east, north):
    """A place in the room, seen from the middle of a bedroll whose head lies to the north."""
    (x, y, _), turn = kit.at, math.radians(kit.heading)
    return x + east * math.cos(turn) + north * math.sin(turn), y - east * math.sin(turn) + north * math.cos(turn)


def covers(kit, x, y, more=0):
    """Whether a place lies in a bedroll or in the sack beside it, or no farther than more from them."""
    return off(x, y, kit.at, kit.heading, lodging.WIDE, lodging.LONG) <= more or bool(
        kit.sack and off(x, y, *sack(kit)) <= more)


def sack(kit):
    """The sack beside a bedroll, as off() wants it."""
    *middle, turn, size = kit.sack
    return middle, turn, *(size * half for half in lodging.SACK[:2])


def known(floor, place):
    """The square where one stands to reach this place, or None. Some stock chairs stand beside the walk map."""
    try:
        return floor.near(place)
    except AssertionError:
        return None


def stairs(walk):
    """Where the stairs of an inn meet its ground floor."""
    high = [sum(walk.verts[i][2] for i in tri[:3]) / 3 for tri in walk.tris]
    return [[(walk.verts[tri[k]][i] + walk.verts[tri[(k + 1) % 3]][i]) / 2 for i in (0, 1)]
            for tri, up in zip(walk.tris, high) if 30 < up < 100 for k in range(3)
            if 0 <= tri[3 + k] < len(high) and not 30 < high[tri[3 + k]] < 100]


def kits(inn):
    """The bedrolls of an inn."""
    return lodging.KITS[lodging.EACH * inn:lodging.EACH * (inn + 1)]


class PlaceTests(unittest.TestCase):
    def test_no_bedroll_lies_where_somebody_sits_stands_or_lies(self):
        for inn, row in enumerate(INNS):
            for kit in kits(inn):
                for guest in row["guests"]:
                    self.assertFalse(covers(kit, *guest["at"][:2], 12), (kit, guest))
                for piece in row["furniture"]:
                    x, y = piece["at"][:2]
                    within = itertools.product((-42, -21, 0, 21, 42), range(-88, 89, 22))
                    corners = [spot(kit, *at) for at in within]
                    self.assertFalse(any(guests.within(piece, *corner) for corner in corners), (kit, piece))
                    self.assertFalse(covers(kit, x, y), (kit, piece))
                for other in kits(inn):
                    self.assertTrue(other is kit or not covers(other, *kit.at[:2], 50), (kit, other))

    @unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
    def test_every_door_stair_seat_and_counter_can_still_be_reached(self):
        """With everybody's furniture and all bedrolls of a full house in place. People need 24 units on each side of
        their middle. The first bench of the guests stood at the foot of the stairs, and only the running game told."""
        for inn, row in enumerate(INNS):
            seats, walk = rooms()[int(row["room"], 16)]

            def furniture(x, y, row=row):
                return any(guests.within(piece, x, y, 24) for piece in row["furniture"])

            def taken(x, y, inn=inn):
                return furniture(x, y) or any(covers(kit, x, y, 24) for kit in kits(inn))

            def barred(x, y, inn=inn):
                """A bedroll is low, so only whoever lies there and the sacks are in the way."""
                return furniture(x, y) or any(
                    off(x, y, kit.at, kit.heading, BODY, 75) <= 24 or kit.sack and off(x, y, *sack(kit)) <= 24
                    for kit in kits(inn))

            before, now, open_ = Floor(walk, furniture), Floor(walk, taken), Floor(walk, barred)
            goals = [*stairs(walk), *DOORS[inn], *(place[:2] for place in seats.values()), *(
                guest["at"][:2] for guest in row["guests"])]
            for door in DOORS[inn]:
                was, ways = before.ways(door), now.ways(door)
                for goal in goals:
                    if known(before, goal) in was:
                        there = now.near(goal)
                        self.assertTrue(there in ways, (row["name"], door, goal))
                        self.assertLess(math.dist([part * Floor.STEP for part in there], goal), 24 + math.dist(
                            [part * Floor.STEP for part in before.near(goal)], goal) + Floor.STEP, (row["name"], goal))
                lost = set(was) & open_.free - set(open_.ways(door))
                self.assertLess(len(lost), 8, (row["name"], door, lost))

    @unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
    def test_no_way_that_everybody_goes_leads_over_somebody_or_into_a_sack(self):
        """The walk map knows nothing of what lies there, so people walk as if the floor were free. At first somebody
        slept across the threshold of the Bee and Barb, and a sack stood in the way from the street to the stairs."""
        for inn, row in enumerate(INNS):
            _, walk = rooms()[int(row["room"], 16)]
            floor = Floor(walk, lambda x, y, row=row: any(
                guests.within(piece, x, y, 20) for piece in row["furniture"] if guests.cuts(piece)))
            goals = [*DOORS[inn], *stairs(walk), *CENTRES[inn]]
            for start, goal in itertools.combinations(goals, 2):
                for place in floor.steps(floor.ways(start), goal):
                    for kit in kits(inn):
                        what = row["name"], start, goal, [round(part) for part in place], kit
                        self.assertGreater(off(*place, kit.at, kit.heading, BODY, 75), 20, what)
                        if kit.sack:
                            self.assertGreater(off(*place, *sack(kit)), 20, what)

    @unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
    def test_everybody_can_walk_to_their_own_bedroll(self):
        for inn, row in enumerate(INNS):
            _, walk = rooms()[int(row["room"], 16)]
            floor = Floor(walk, lambda x, y, inn=inn, row=row: any(
                guests.within(piece, x, y, 24) for piece in row["furniture"]) or any(
                kit.sack and off(x, y, *sack(kit)) <= 24 for kit in kits(inn)))
            ways = floor.ways(DOORS[inn][0])
            for kit in kits(inn):
                feet = spot(kit, 0, -lodging.LONG)  # Only from there it is open on all sides
                self.assertTrue({floor.near(kit.at[:2]), known(floor, feet)} & set(ways), (row["name"], kit))

    def test_every_sack_is_cut_out_of_the_walk_map_while_it_stands_there(self):
        rows = {row.id & 0xFFFFFF: row for row in esp.load(whole_mod.finished()[NAME]).records if row.id >> 24}
        for t, i in itertools.product(range(len(INNS)), range(1, lodging.EACH)):
            bundle, cut = (rows[NUMBERS[f"{name}{i}{lodging.INNS[t].name}"]] for name in ("Sack", "Cut"))
            middle, turn, *half = sack(kits(t)[i])
            self.assertEqual((cut.number(b"NAME"), cut.number(b"XTRI")), (int(guests.BOX, 16), guests.CUTS))
            for found, wanted in zip(struct.unpack_from("<2f", cut.first(b"XPRM")), half):
                self.assertAlmostEqual(found, wanted, 3)
            self.assertEqual(cut.first(b"XESP"), bundle.first(b"XESP"))  # Both come and go with the bedroll
            for piece in (bundle, cut):
                east, north, _, *turned = struct.unpack("<6f", piece.first(b"DATA"))
                self.assertEqual(([east, north], round(math.degrees(turned[2]))), (middle, turn))

    @unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
    def test_a_way_leads_from_the_street_to_the_bed_for_rent(self):
        for inn, row in zip(lodging.INNS, INNS):
            _, walk = rooms()[int(inn.room, 16)]
            middles = [[sum(walk.verts[i][k] for i in tri[:3]) / 3 for k in range(3)] for tri in walk.tris]

            def nearest(place, middles=middles):
                return min(range(len(middles)), key=lambda i: math.dist(middles[i], place))

            start, goal = nearest(INSIDE[lodging.INNS.index(inn)]), nearest(inn.beside)
            self.assertLess(math.dist(middles[goal], inn.beside), 90, inn)
            seen, todo = {start}, [start]
            while todo:
                more = {there for there in walk.tris[todo.pop()][3:6] if 0 <= there < len(middles)} - seen
                seen |= more
                todo += more
            self.assertIn(goal, seen, row["name"])


# --- Their nights

@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RoomTests(unittest.TestCase):
    def setUp(self):
        self.now = Evening()

    def test_every_other_inn_is_as_in_the_stock_game(self):
        self.now.tell(MARE, 3, 3, 9, 5)
        self.now.go(RIVERWOOD, (0, 0, 0))
        self.now.wait(1)
        self.assertEqual([self.now.number(name) for name in ("RoomCost", "SIRoomsLeft", "SILodgerHere")], [10, 1, 0])

    def test_the_sentence_names_the_price_of_the_next_room(self):
        for beds, slept, price, asked in ((3, 0, 4, "4 gold"), (3, 2, 9, "18 gold"), (4, 3, 28, "70 gold"),
                                          (3, 3, 9, "none left tonight"), (0, 0, 0, "10 gold")):
            self.now.tell(MARE, beds, slept, price)
            self.now.enter(MARE)
            self.assertEqual(self.now.offers(self.now.keeper(MARE)), [RENT.format(asked)])
            self.now.leave()
            self.assertEqual(self.now.number("RoomCost"), 10)

    def test_whoever_comes_by_day_pays_the_price_of_the_day(self):
        self.now.tell(MARE, 3, 3, 9)
        self.now.enter(MARE)
        for hour, asked in ((11.9, "none left tonight"), (12.2, "9 gold"), (18.9, "9 gold")):
            self.now.at(hour)
            self.assertEqual(self.now.offers(self.now.keeper(MARE)), [RENT.format(asked)], hour)

    def test_the_rent_goes_to_the_inn_and_the_player_counts_as_a_guest(self):
        self.now.tell(MARE, 3, 1, 8)
        self.now.enter(MARE)
        before, purse, inn = self.now.land(), self.now.purse(), self.now.row("mHost")
        had = self.now.books["mCoin"][inn]
        self.now.say(self.now.keeper(MARE), RENT.format("10 gold"))  # 8 x 4 / 3
        self.assertEqual((self.now.purse(), self.now.owner(MARE)), (purse - 10, "player"))
        self.assertEqual(self.now.land(), before + 10)
        self.assertEqual(self.now.books["mCoin"][inn], had + 10)
        self.assertEqual((self.now.row("mSlept"), self.now.row("mSleeper")), (2, VISITOR))
        self.assertEqual(self.now.books["mCoin"][VISITOR], 0)
        self.assertEqual(self.now.number("RoomCost"), 16)  # And the next guest hears another price
        self.now.wait(60)
        self.assertEqual(self.now.land(), before + 10)

    def test_a_room_taken_by_day_is_one_less_in_the_evening(self):
        """Whether tonight's price is lower or higher than what was paid, and also if nobody has a room left."""
        for slept, price, left, outside in ((1, 4, 2, 0), (1, 90, 2, 0), (3, 90, 3, 1)):
            now = Evening(hour=12.2)
            now.tell(MARE, 3, 0, 20)
            now.enter(MARE)
            now.say(now.keeper(MARE), RENT.format("20 gold"))
            now.at(18.5)
            self.assertEqual((now.lodging["Owed"][MARE], now.row("mSlept")), (20, 0))
            books, purse = now.books, now.land()
            for name, value in (("mBeds", 3), ("mSlept", slept), ("mBed", price), ("mOutside", 0), ("sDays", 1)):
                if name == "sDays":
                    books[name] += value  # The evening is over, without everything else that it brings
                else:
                    books[name][TOWNS[MARE]] = value
            now.game.clocks["game"] += Fraction(8, 10)
            now.game.call(now.game.find("SILodgingQuest"), "News")
            now.wait(3)
            self.assertEqual((now.lodging["Owed"][MARE], now.land()), (0, purse + 20))
            self.assertEqual((now.row("mSlept"), now.row("mOutside")), (left, outside), (slept, price))
            self.assertEqual((now.owner(MARE), now.number("SIRoomTaken", MARE)), ("player", 0))

    def test_none_left_means_none(self):
        self.now.tell(MARE, 3, 3, 9)
        self.now.enter(MARE)
        purse = self.now.purse()
        self.now.say(self.now.keeper(MARE), RENT.format("none left tonight"))
        self.assertEqual((self.now.purse(), self.now.lodging["Refused"], self.now.owner(MARE)), (purse, 1, "lodgers"))
        self.now.at(21)
        self.assertEqual(self.now.asleep(MARE), [True, False, False])
        self.assertTrue(self.now.bed(MARE).IsFurnitureInUse(self.now.game))
        self.assertFalse(self.now.bed(MARE).Activate(self.now.game, self.now.game.player))
        self.assertEqual(self.now.owner(BEE), "keeper")

    def outside(self, beds, slept, parties):
        self.now.tell(MARE, beds, slept, 9, parties)
        return self.now.number("SIWithoutRoom", MARE)

    def test_people_without_a_bed_are_there_only_when_the_house_is_full(self):
        """Many find a bed too dear. The land counts them as well, but nobody would understand them in the hall."""
        self.assertEqual([self.outside(3, slept, 9) for slept in range(4)], [0, 0, 0, 2])
        self.assertEqual([self.outside(3, 3, parties) for parties in range(6)], [0, 1, 1, 2, 2, 2])

    def test_a_script_that_forgets_that_is_noticed(self):
        """The planted fault: a house counts as full while three rooms are left."""
        real = rehearse.compiled

        def careless(names):
            scripts = real(names)
            code = scripts["SILodging"].states[""]["settle"].code
            at = next(i for i, (op, args) in enumerate(code) if i > 0 and op == "cmp_lt" and args[-1] == 1)
            code[at] = code[at][0], [*code[at][1][:-1], 4]
            return scripts

        with patch.object(rehearse, "compiled", careless):
            self.now = Evening(first.__wrapped__(19.5))
        with self.assertRaises(AssertionError):
            self.test_people_without_a_bed_are_there_only_when_the_house_is_full()

    def test_they_sit_until_eleven_and_then_lie_down(self):
        self.now.tell(MARE, 3, 3, 9, 4)
        self.now.tell(BEE, 4, 4, 5, 1)
        self.now.at(22)
        for inn, many in ((MARE, 2), (BEE, 1)):
            people = self.now.people(inn)
            for i, who in enumerate(people[1:], 1):
                self.assertEqual(who.cell is self.now.bed(inn).cell, i <= many)
                if i <= many:
                    self.assertEqual((who.GetSitState(self.now.game), who.seat), (3, self.now.thing(f"Seat{i}", inn)))
            self.assertEqual(self.now.kits(inn), [False, True, many > 1])
        self.now.at(23.5)
        self.assertEqual((self.now.asleep(MARE), self.now.asleep(BEE)), ([True] * 3, [True, True, False]))
        self.now.at(8.5)
        for inn in (MARE, BEE):
            rest = self.now.game.find("SILodgersRest")
            self.assertTrue(all(who.cell is rest for who in self.now.people(inn)))
            self.assertEqual(self.now.kits(inn), [False] * 3)
            self.assertEqual(self.now.owner(inn), "lodgers")  # Rooms are empty at noon
        self.now.at(12.2)
        self.assertEqual([self.now.owner(inn) for inn in (MARE, BEE)], ["keeper"] * 2)

    def sold(self):
        """The player has bought the bed of a lodger at one in the morning. Returns what the lodger got."""
        self.now.tell(MARE, 3, 3, 9, 4)
        self.now.at(1)
        self.now.enter(MARE)
        before, purse = self.now.land(), self.now.purse()
        lodger = self.now.people(MARE)[0]
        self.assertEqual(self.now.offers(lodger), [BED.format(36)])
        self.now.say(lodger, BED.format(36))
        self.assertEqual((self.now.purse(), self.now.purse(lodger), self.now.land()), (purse - 36, 36, before + 36))
        return lodger

    def test_a_lodger_sells_the_bed_and_lies_down_in_the_hall(self):
        lodger, coin = self.sold(), self.now.books["mCoin"][SOMEBODY]
        self.assertGreaterEqual(coin, 36)
        self.assertEqual(self.now.owner(MARE), "player")
        self.assertEqual((self.now.row("mSleeper"), self.now.row("mSlept")), (VISITOR, 3))
        self.now.at(2)
        self.assertEqual((self.now.asleep(MARE), lodger.seat), ([True] * 3, self.now.thing("Roll0", MARE)))
        self.assertTrue(self.now.bed(MARE).Activate(self.now.game, self.now.game.player))
        self.assertEqual(self.now.offers(lodger), [])  # There is nothing to sell any more
        self.assertEqual(self.now.offers(self.now.keeper(MARE)), [RENT.format("none left tonight")])
        self.assertEqual(self.now.lodging["Owed"][MARE], 0)  # It is no rent
        self.now.at(11.5)
        self.assertEqual(self.now.owner(MARE), "player")
        self.now.leave()
        self.now.at(12.2)
        self.assertEqual((self.now.owner(MARE), self.now.kits(MARE)), ("keeper", [False] * 3))
        self.assertEqual((self.now.purse(lodger), self.now.books["mCoin"][VISITOR]), (0, 0))

    # On 27 December 2026 the lodger of the Mare had sold the bed, came down the stairs and stood in the hall for more
    # than a minute, halfway to the bedroll

    def ways(self):
        """Everybody who has to walk to a bed or a seat of theirs before the eyes of the player: (who, the package, where
        they lie or sit in the end), with each of them on the way."""
        for inn, hour in itertools.product((MARE, BEE), (21, 1)):
            name = lodging.INNS[inn].name
            self.now = Evening()
            self.now.tell(inn, 4, 4, 9, 4)
            self.now.at(hour)
            self.now.enter(inn)
            lodger, *others = self.now.people(inn)
            self.now.wait(5)
            for i, who in enumerate((lodger, *others)):  # Once more from the street door
                who.arrive(self.now.game, who.cell, tuple(map(float, INSIDE[inn])))
                who.told = True
                self.now.wait(2)
                sleeps = i == 0 or hour == 1
                way = "SILodgerSleeps" if i == 0 else f"SIStranger{'Lies' if sleeps else 'Sits'}{i}"
                goal = self.now.bed(inn) if i == 0 else self.now.thing(f"{'Roll' if sleeps else 'Seat'}{i}", inn)
                yield who, (way + name, 0 if sleeps else LIES_THERE, LIES_THERE if sleeps else 0), goal
            self.now.wait(30)
            self.now.say(lodger, BED.format(self.now.number("SIBedCost")))
            self.now.wait(4)
            yield lodger, (f"SILodgerLies{name}", 0, LIES_THERE), self.now.thing("Roll0", inn)

    def test_whoever_loses_the_way_to_a_bed_or_a_seat_begins_anew_and_gets_there_on_foot(self):
        many = 0
        for who, there, goal in self.ways():
            with self.subTest(there=there, hour=float(self.now.game.clocks["game"]) % 24):
                self.now.lose(who)
                spot, places = who.position, [who.position]
                self.assertEqual(self.now.does(who), (there[0], 0, 0))
                for _ in range(60):
                    self.now.wait(1)
                    places.append(who.position)
                self.assertIn(spot, places[5:])  # They did stand there
                self.assertEqual((self.now.does(who), who.seat), (there, goal))
                self.assertLess(max(map(math.dist, places, places[1:])), 130)  # Nobody jumps
                many += 1
        self.assertEqual(many, 16)

    def test_without_that_they_stand_there_until_the_morning(self):
        """The planted fault: SIUsher does not look for them."""
        with idle("SIUsher", "Help"):
            made = first.__wrapped__(19.5)
        with patch(f"{__name__}.first", lambda _: made):
            for who, there, _ in self.ways():
                if there[0].startswith("SILodgerLies"):
                    self.now.lose(who)
                    spot = who.position
                    for hour in (2, 4, 6.5):
                        self.now.at(hour)
                        self.assertEqual((self.now.does(who), who.position), ((there[0], 0, 0), spot))

    def test_whoever_loses_the_way_again_and_again_lies_down_in_the_end(self):
        lodger = self.sold()
        self.now.lose(lodger, 4)
        self.now.wait(75)
        self.assertEqual(self.now.asleep(MARE)[0], True)

    def test_whoever_talks_to_the_player_is_dead_or_has_another_errand_is_left_alone(self):
        for what in ("talks", "is dead", "walks home"):
            self.now = Evening()
            lodger = self.sold()
            self.now.lose(lodger)
            if what == "talks":
                self.now.game.talk = SimpleNamespace(person=lodger)
            elif what == "is dead":
                lodger.Kill(self.now.game)
            else:
                self.now.at(7.5)
            spot, helped = lodger.position, self.now.script("SIPorterQuest", "SIUsher")["Helped"]
            self.now.wait(30)
            self.assertEqual(self.now.script("SIPorterQuest", "SIUsher")["Helped"], helped, what)
            self.assertTrue(what == "walks home" or lodger.position == spot, what)

    def test_nobody_begins_anew_who_walks_sits_or_lies_there(self):
        for inn in (MARE, BEE):
            self.now.tell(inn, 4, 4, 9, 4)
        self.now.enter(MARE)
        for hour in (20.2, 21, 22.9, 23.2, 1, 5):
            self.now.at(hour)
        self.now.say(self.now.people(MARE)[0], BED.format(self.now.number("SIBedCost")))
        self.now.at(6.9)
        self.assertEqual(self.now.asleep(MARE), [True] * 3)
        self.assertEqual(self.now.script("SIPorterQuest", "SIUsher")["Helped"], 0)

    def test_whoever_cannot_pay_gets_no_bed(self):
        self.now.tell(MARE, 3, 3, 90)
        self.now.game.move(self.now.game.gold, 700, self.now.game.player, None)
        self.now.at(21)
        self.now.enter(MARE)
        purse = self.now.purse()
        self.now.say(self.now.people(MARE)[0], BED.format(360))
        self.assertEqual((self.now.purse(), self.now.owner(MARE), self.now.asleep(MARE)[0]), (purse, "lodgers", True))

    def test_what_the_player_takes_back_is_a_theft(self):
        lodger = self.sold()
        coin, everything = self.now.books["mCoin"][SOMEBODY], self.now.land()
        self.now.game.move(self.now.game.gold, 20, lodger, self.now.game.player)
        self.now.at(9)
        self.assertEqual(self.now.purse(lodger), 0)
        self.assertEqual((self.now.books["mCoin"][SOMEBODY], self.now.land()), (coin - 20, everything - 20))
        self.assertEqual(self.now.books["mCoin"][VISITOR], 0)

    def test_what_a_dear_bed_has_cost_is_one_theft(self):
        """A robber's sack holds 250. After a fortune has come into the town, a bed can cost more."""
        self.now.tell(MARE, 3, 3, 90)
        self.now.at(21)
        self.now.enter(MARE)
        lodger = self.now.people(MARE)[0]
        self.now.say(lodger, BED.format(360))
        self.now.at(23.5)
        self.assertEqual(self.now.purse(lodger), 360)
        coin, everything = self.now.books["mCoin"][SOMEBODY], self.now.land()
        self.now.game.move(self.now.game.gold, 360, lodger, self.now.game.player)
        self.now.leave()
        self.now.at(9)
        self.assertEqual((self.now.books["mCoin"][SOMEBODY], self.now.land()), (coin - 360, everything - 360))

    def test_the_coin_of_a_dead_lodger_stays_on_the_body_while_somebody_can_see_it(self):
        lodger = self.sold()
        coin, everything = self.now.books["mCoin"][SOMEBODY], self.now.land()
        lodger.Kill(self.now.game)
        self.now.at(9)
        self.assertEqual((self.now.purse(lodger), self.now.land()), (36, everything))
        self.now.game.move(self.now.game.gold, 36, lodger, self.now.game.player)
        self.now.leave()
        self.now.at(18)
        self.now.at(6)  # SIUsher takes a body away after a day
        self.assertEqual(self.now.books["mCoin"][VISITOR], 0)
        self.assertLess(self.now.books["mCoin"][SOMEBODY], coin)

    def test_a_full_house_takes_nothing_from_whoever_has_paid(self):
        now = Evening(hour=13)
        now.tell(MARE, 3, 0, 9)
        now.enter(MARE)
        now.say(now.keeper(MARE), RENT.format("9 gold"))
        now.at(19.5)
        now.tell(MARE, 3, 3, 9, 4)
        for hour in (20.5, 23.5, 6, 12.2):
            now.at(hour)
            self.assertEqual((now.owner(MARE), now.number("SIRoomTaken", MARE)), ("player", 0), hour)
            self.assertFalse(now.asleep(MARE)[0])
        now.at(13.5)  # The stock script takes it back after 24 hours
        self.assertEqual((now.owner(MARE), now.lodging["Holder"][MARE]), ("keeper", 0))
        now.at(19.5)
        now.tell(MARE, 3, 3, 9, 4)
        self.assertEqual((now.owner(MARE), now.number("SIRoomTaken", MARE)), ("lodgers", 1))

    def test_whoever_rents_again_at_once_pays_again(self):
        self.now.tell(MARE, 3, 0, 9)
        self.now.enter(MARE)
        for _ in range(2):
            books = self.now.land() + self.now.lodging["Owed"][MARE]
            self.now.say(self.now.keeper(MARE), RENT.format("9 gold"))
            self.assertEqual(self.now.land() + self.now.lodging["Owed"][MARE], books + 9)
            self.now.game.play(Fraction(2399, 100))
            self.now.tell(MARE, 3, 0, 9)
            self.now.wait(5)

    def test_a_bed_that_goes_back_a_moment_late_is_not_paid_twice(self):
        """RentRoomScript and ours look at the same hour, and nobody knows which one comes first."""
        self.now.tell(MARE, 3, 0, 9)
        self.now.enter(MARE)
        self.now.say(self.now.keeper(MARE), RENT.format("9 gold"))
        books = self.now.land() + self.now.lodging["Owed"][MARE]
        self.now.game.living[:] = [one for one in self.now.game.living if not isinstance(one, fake_inns.Rent)]
        self.now.game.play(Fraction(2401, 100))
        self.now.tell(MARE, 3, 0, 9)
        self.now.wait(5)
        self.assertIs(self.now.bed(MARE).owner, self.now.game.player.base)
        self.assertEqual(self.now.land() + self.now.lodging["Owed"][MARE], books)

    def test_a_story_that_needs_these_beds_has_them(self):
        self.now.tell(MARE, 3, 3, 9, 4)
        self.assertEqual(self.now.owner(MARE), "lodgers")
        self.now.game.find(fake_inns.WISH).running = True
        self.now.at(20.5)
        self.now.enter(MARE)
        self.assertEqual(self.now.offers(self.now.keeper(MARE)), [RENT.format("10 gold")])
        self.now.at(23.5)
        self.assertEqual((self.now.owner(MARE), self.now.asleep(MARE), self.now.number("SIWithoutRoom", MARE)), (
            "keeper", [False] * 3, 0))

    def test_no_bedroll_appears_or_goes_before_the_eyes_of_the_player(self):
        self.now.tell(MARE, 3, 0, 9)
        self.now.enter(MARE)
        kit = lodging.KITS[1]
        east, north = (b - a for a, b in zip(INSIDE[MARE], kit.at[:2]))
        self.now.game.player.heading = math.degrees(math.atan2(east, north))
        self.now.tell(MARE, 3, 3, 9, 4)
        self.assertFalse(self.now.kits(MARE)[1])
        self.now.wait(20)
        self.assertFalse(self.now.kits(MARE)[1])
        self.now.game.player.heading += 180
        self.now.wait(6)
        self.assertTrue(self.now.kits(MARE)[1])
        self.now.game.player.heading += 180
        self.now.wait(6)
        self.assertTrue(self.now.kits(MARE)[1])

    def test_it_costs_the_clock_nothing(self):
        before = self.now.game.clocks["real"]
        self.now.game.call(self.now.game.find("SILodgingQuest"), "News")
        self.assertLess(self.now.game.clocks["real"] - before, 0.01)

    def test_ten_days_with_everything_that_players_do_lose_no_coin(self):
        """Each evening the real land says how things stand. Whatever leaves the player's bag arrives in the books, in a
        pocket or is still a note."""
        dice, now, spent = random.Random(5), Evening(), 0
        for _ in range(10):
            inn = dice.randrange(2)
            now.at(dice.choice((13, 18.9, 19.6, 22.5, 2)))
            if dice.random() < 0.4:
                now.tell(inn, 3, 3, dice.randrange(4, 30), dice.randrange(6))
            now.enter(inn)
            purse, books = now.purse(), now.land() + now.lodging["Owed"][inn]
            who = dice.choice((now.keeper(inn), now.people(inn)[0]))
            if who.cell is now.bed(inn).cell:
                for sentence in now.offers(who)[:1]:
                    now.say(who, sentence)
            paid = purse - now.purse()
            self.assertEqual(now.land() + now.lodging["Owed"][inn], books + paid, (inn, float(now.game.clocks["game"])))
            spent += paid
            now.leave()
        self.assertGreater(spent, 0)
        now.at(19.5)
        self.assertEqual((list(now.lodging["Owed"])[:2], now.books["mCoin"][VISITOR]), ([0, 0], 0))

    def test_a_rented_room_outlives_save_and_load(self):
        self.now.tell(MARE, 3, 1, 8, 2)
        self.now.enter(MARE)
        self.now.say(self.now.keeper(MARE), RENT.format("10 gold"))
        everything = self.now.land()
        self.now.game = self.now.game.load()
        self.now.game.settle()
        self.now.wait(5)
        self.assertEqual((self.now.owner(MARE), self.now.number("RoomCost")), ("player", 16))
        self.assertEqual(self.now.land(), everything)


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class SessionTests(unittest.TestCase):
    def test_it_never_looks_like_a_frozen_game(self):
        with silence.measured() as longest:
            _, log, _ = play()
        self.assertLess(longest[0][0], silence.MOST, longest[0][1])
        lines = log.splitlines()
        for many in range(0, len(lines), 5):  # And the judge says what is missing if it ends anywhere
            list(session_lodging.met("\n".join(lines[:many])))

    def test_every_claim_holds_whatever_the_scripts_have_to_wait_for(self):
        for options in ({}, {"pace": Fraction(1, 60)}, {"seed": 3, "frame": Fraction(1, 60)}):
            with self.subTest(options):
                failed, log, _ = play(**options)
                self.assertEqual(failed, [], log)

    def test_a_lodger_who_loses_the_way_after_the_sale_lies_down_all_the_same(self):
        """The evening of 27 December 2026 once more, and the same with an usher that does not look for them."""
        words = "They get up and lie down on the bedroll in the hall"
        with losing("SILodgerLiesMare", 100, 900):
            failed, log, _ = play()
        self.assertEqual(failed, [], log)
        self.assertRegex(log.lower(), r"lodging,goes,.*,1,0,1\n")  # They began anew, and had not slept before
        with losing("SILodgerLiesMare", 100, 900), idle("SIUsher", "Help"):
            failed, log, _ = play()
        self.assertEqual(failed, [words], log)

    def test_broken_rooms_are_noticed(self):
        def constant(rows):
            rows["RoomCost"].flags |= lodging.CONSTANT

        def at_noon(hours):  # They lie down at twelve in place of eleven in the evening
            return hours[:3] + bytes([12]) + hours[4:]

        for change, words in ((constant, "price and rooms are those of this inn"),
                              (whole_mod.without("SILodgerSleepsMare", b"CTDA"), "lie down on the bedroll in the hall"),
                              (whole_mod.altered("SIStrangerLies2Mare", b"PSDT", at_noon), "From eleven on")):
            failed, _, _ = play(change)
            self.assertTrue(any(words in claim for claim in failed), (words, failed))


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class OldSaveTests(unittest.TestCase):
    def test_every_earlier_release_gets_its_rooms_and_loses_nothing(self):
        played = 0
        for release in ("town-1", "town-2", "town-3", "town-4", "town-4b"):
            if not package(release):
                continue
            with self.subTest(release=release):
                old = takeover.world_of(*takeover.release(package(release), heavy=False),
                                        skyrim=creation_kit() / "Data" / "Skyrim.esm", clamp=True)
                old.game.settle()
                old.game.play(30)
                held = {thing.name: dict(thing.items) for thing in old.game.living}
                made = world()
                fake_inns.open_inns(made)
                now = Evening(takeover.take_over(old, old.game.save(), made).load())
                now.go("SIBackOffice", (0, 0, 0))
                now.at(19.5)
                now.tell(MARE, 3, 3, 9, 4)
                now.at(23.5)
                self.assertEqual(now.asleep(MARE), [True] * 3)
                now.enter(MARE)
                self.assertEqual(now.number("SIRoomsLeft"), 0)
                lodger = now.people(MARE)[0]
                now.say(lodger, BED.format(now.number("SIBedCost")))
                now.wait(4)
                now.lose(lodger)
                now.wait(40)
                self.assertEqual((now.asleep(MARE)[0], lodger.seat), (True, now.thing("Roll0", MARE)))
                self.assertTrue(held.keys() <= {thing.name for thing in now.game.living})
                played += 1
        if not played:
            self.skipTest("nobody has kept the package of an earlier release")


if __name__ == "__main__":
    unittest.main()
