"""The guests of the two inns: their records, their evenings in the simulated game, and how they join an older save.

In most tests the land keeps silent, and the test says how many sit at the inns."""

from fractions import Fraction
import functools
import math
import random
import struct
import unittest
from unittest.mock import patch

from integration import assembly, branch_plugin, esp, guests, land, live, people, rehearse, session_guests, takeover
from integration.branch_plugin import NAME, SCRIPTS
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
            *range(0x1D00, 0x1D0E), *range(0x1D10, 0x1D19), *range(0x1D20, 0x1D23), *range(0x1D28, 0x1D2B),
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
        bee, half = INNS[1], (62, 92)
        table = bee["furniture"][0]["at"]
        for mark in marks:
            for guest in bee["guests"]:
                self.assertGreater(math.dist(mark, guest["at"][:2]), 70, guest)
            self.assertTrue(any(abs(a - b) > size + 25 for a, b, size in zip(mark, table, half)), mark)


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
                    "SIToTheHouseBee", b"PSDT", ends_at_noon), {
                    "On the first evening as many are at both inns as the land says",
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
