"""People in the simulated game, from an invented hamlet, so that the tests run anywhere."""

from fractions import Fraction
import math
import unittest

from integration.esp import BEGIN, CHANGE, COMPARE, END
from integration.fake_forms import (FAR, Cell, Container, FormList, GlobalVariable, Keyword, MiscObject,
                                    ObjectReference, Perk, Quest, ReferenceAlias, WorldSpace)
from integration.fake_game import FakeGame
from integration.fake_people import (AGAIN, CLASSES, DECAY, DISTURBANCES, REACH, SPEEDS, WINDING, Actor, ActorBase,
                                     Doors, Faction, Package)
from integration.fake_talk import QUESTIONS, Ask, holds, speak_to
from integration.pex import Property, Variable
from integration.vm import Fault
from tests.test_integration_fake_game import caller, check_signatures, defaults
from tests.test_integration_vm import function, script


PACE = SPEEDS[0] / WINDING  # Units along the straight line that somebody walks in a second
MINUTE = Fraction(1, 60)  # Hours


def ask(function, compare="==", value=1, what=None, **more):
    return Ask(function, what, COMPARE[compare], value, more.get("second"), more.get("of"), more.get("either", False))


def told(name, parent, *events):
    """A script that notes every one of these events, given as {name: parameters}, with the name of a package."""
    return script(name, *(function(f"Function {event}({params})", f"""
        cast text {params.split()[-1] if params else '"nothing"'}
        strcat text "{event} " text
        callstatic Debug Notification ::NoneVar text""", "String text") for event, params in events), parent=parent)


WALKER = told("Walker", "Actor", ("OnPackageStart", "Package new"), ("OnPackageEnd", "Package old"),
              ("OnPackageChange", "Package old"), ("OnLoad", ""), ("OnUnload", ""), ("OnDying", "Actor killer"),
              ("OnDeath", "Actor killer"))
ROUTINE = told("Routine", "Package", ("Fragment_0", "Actor who"), ("Fragment_1", "Actor who"),
               ("Fragment_2", "Actor who"))
CALLER = caller(CLASSES)


class Hamlet(unittest.TestCase):
    """A walled town in the hills. The bakery is in the town and the mill outside. Berta lives in the bakery, and
    everybody can be sent anywhere by a package. The player stands in a room of his own unless a test moves him."""

    def setUp(self):
        self.build()

    def build(self, **options):
        self.game = game = FakeGame([CALLER, WALKER, ROUTINE], **{"classes": CLASSES, **options})
        self.gold, self.player = game.gold, game.player
        hills, walls = game.add(WorldSpace("Hills")), game.add(WorldSpace("Walls"))
        walls.parent = hills
        self.hills, self.town = game.add(Cell("Open land", hills)), game.add(Cell("Streets", walls))
        self.mill, self.bakery, self.away = (game.add(Cell(name)) for name in ("Mill", "Bakery", "Away"))
        game.doors = Doors([
            (self.town.id, (0.0, 0.0, 0.0), self.bakery.id, (50.0, -150.0, 0.0)),
            (self.bakery.id, (50.0, -200.0, 0.0), self.town.id, (0.0, -60.0, 0.0)),
            (self.town.id, (2000.0, 0.0, 0.0), self.hills.id, (2300.0, 0.0, 0.0)),
            (self.hills.id, (2200.0, 0.0, 0.0), self.town.id, (1900.0, 0.0, 0.0)),
            (self.hills.id, (5300.0, 4000.0, 0.0), self.mill.id, (0.0, 0.0, 0.0)),
            (self.mill.id, (-20.0, 0.0, 0.0), self.hills.id, (5300.0, 3900.0, 0.0))])
        self.oven = self.mark("Oven", self.bakery, (50.0, 1000.0, 0.0))
        self.sack = self.mark("Sack", self.mill, (300.0, 0.0, 0.0))
        self.tree = self.mark("Tree", self.hills, (2300.0, 4000.0, 0.0))
        self.player.arrive(game, self.away, (0.0, 0.0, 0.0))
        self.quest = game.add(Quest("Clerk"))
        game.attach(self.quest, "Caller")
        self.berta = self.person("Berta")

    def mark(self, name, cell, position):
        return self.game.add(ObjectReference(name, cell=cell, position=position))

    def person(self, name, cell=None, position=(50.0, 0.0, 0.0), **traits):
        base = self.game.add(ActorBase(f"{name}'s record"))
        vars(base).update({"called": (name,), **traits})
        person = Actor(name, base, cell or self.bakery)
        person.position = position
        return self.game.add(person)

    def package(self, name, *place, start=None, hours=0, **more):
        """place is (way, form, radius) as in PLACES of people.py."""
        made = self.game.add(Package(name))
        vars(made).update(place=(*place, *(None, 0)[len(place) - 1:]), start=start and start * 60, minutes=hours * 60,
                          **more)
        return made

    def ask(self, target, name, *args):
        """Call an engine function from compiled code. Arguments left out get their default."""
        cls = type(target)
        args = [*args, *defaults(getattr(cls, name))[len(args):]]
        return self.game.call(self.quest, f"{cls.__name__}_{name}", target, *args)

    def send(self, person, *place, **more):
        """Give somebody nothing to do but this, and let him begin."""
        person.base.packages = [self.package(f"Package {len(self.game.names)}", *place, **more)]
        person.EvaluatePackage(self.game)
        self.game.play(MINUTE / 60)
        return person.current

    def seconds(self, count):
        self.game.play(Fraction(count) / 180)

    def noted(self):
        self.game.settle()
        found, self.game.notices[:] = list(self.game.notices), []
        return found


class ChoiceTests(Hamlet):
    """Which package runs."""

    def setUp(self):
        super().setUp()
        self.rain = self.game.add(GlobalVariable("Rain"))
        self.bake = self.package("Bake", "near", self.oven, start=4, hours=10, asks=[ask(
            "GetGlobalValue", what=self.rain, value=0)])
        self.nap = self.package("Nap", "near_start", None, 100, start=20, hours=8)
        self.idle = self.package("Idle", "near_start", None, 100)
        self.berta.base.packages = [self.bake, self.nap, self.idle]

    def day(self):
        """What she does in each of the next 24 hours."""
        found = []
        for _ in range(24):
            self.game.play(1)
            found.append((int(self.game.game_hour.value) % 24, self.berta.current.name))
        return dict(found)

    def test_the_first_package_counts_that_fits_the_hour(self):
        self.assertEqual(self.day(), {hour: "Bake" if 4 <= hour < 14 else "Nap" if hour >= 20 or hour < 4 else "Idle"
                                      for hour in range(24)})

    def test_a_package_fits_from_its_first_minute_to_its_last(self):
        for start, minutes, fitting, others in (
                (22 * 60, 480, ("22:00", "23:59", "0:00", "5:59"), ("21:59", "6:00", "12:00")),
                (9 * 60 + 30, 45, ("9:30", "10:14"), ("9:29", "10:15", "21:40")),
                (0, 60, ("0:00", "0:59"), ("23:59", "1:00")), (None, 0, ("0:00", "13:37"), ())):
            self.nap.start, self.nap.minutes = start, minutes
            for times, expected in (fitting, True), (others, False):
                for time in times:
                    hour, minute = map(int, time.split(":"))
                    self.game.game_hour.value = hour + minute / 60
                    self.assertEqual(self.nap.fits(self.game, self.berta), expected, (start, minutes, time))

    def test_minutes_of_the_beginning_count_near_the_player(self):
        self.bake.start = 9 * 60 + 30
        for place, expected in ((self.away, "Idle"), (self.bakery, "Bake")):  # Nobody sees her and she looks at ten
            game = self.game.load()
            game.player.arrive(game, game.find(place.name), (0.0, 0.0, 0.0))
            game.play(Fraction(5, 3))
            self.assertEqual(game.person("Berta").current.name, expected)
            game.play(Fraction(1, 2))
            self.assertEqual(game.person("Berta").current.name, "Bake")

    def test_people_whom_nobody_sees_choose_again_at_the_full_hour(self):
        self.game.play(MINUTE * 7)
        self.assertEqual(self.berta.current, self.bake)
        self.rain.value = 1.0
        self.game.play(MINUTE * 52)
        self.assertEqual(self.berta.current, self.bake)
        self.game.play(MINUTE)
        self.assertEqual((self.game.game_hour.value, self.berta.current), (9.0, self.idle))

    def test_near_the_player_it_takes_fifteen_seconds(self):
        self.player.arrive(self.game, self.bakery, (0.0, 0.0, 0.0))
        self.seconds(7)
        self.rain.value = 1.0
        self.seconds(AGAIN - 7 - Fraction(1, 10))
        self.assertEqual(self.berta.current, self.bake)
        self.seconds(Fraction(1, 5))
        self.assertEqual(self.berta.current, self.idle)
        self.rain.value = 0.0
        self.seconds(AGAIN - 1)
        self.assertEqual(self.berta.current, self.idle)
        self.seconds(1)
        self.assertEqual(self.berta.current, self.bake)

    def test_whoever_is_told_chooses_a_moment_later(self):
        """A script that asks at once still hears of the old package."""
        self.game.play(MINUTE)
        self.rain.value = 1.0
        self.ask(self.berta, "EvaluatePackage")
        self.assertEqual(self.ask(self.berta, "GetCurrentPackage"), self.bake)
        self.seconds(Fraction(1, 50))
        self.assertEqual(self.ask(self.berta, "GetCurrentPackage"), self.idle)

    def test_the_deleted_choose_nothing(self):
        self.game.play(MINUTE)
        self.rain.value = 1.0
        self.berta.Delete(self.game)
        self.game.play(2)
        self.assertEqual(self.berta.current, self.bake)

    def test_the_disabled_and_the_dead_choose_nothing(self):
        self.game.play(MINUTE)
        self.berta.Disable(self.game)
        self.rain.value = 1.0
        self.berta.EvaluatePackage(self.game)
        self.game.play(3)
        self.assertEqual(self.berta.current, self.bake)
        self.berta.Enable(self.game)
        self.game.play(MINUTE)
        self.assertEqual(self.berta.current, self.idle)
        self.rain.value = 0.0
        self.berta.Kill(self.game)
        self.game.play(3)
        self.assertEqual(self.berta.current, self.idle)

    def test_after_a_jump_of_the_clock_there_is_one_choice_for_the_new_hour(self):
        self.game.attach(self.berta, "Walker")
        self.game.play(MINUTE)
        self.noted()
        self.game.wait(24 * 3 + 13)
        self.assertEqual([line.split()[0] for line in self.noted()], ["OnPackageChange", "OnPackageStart"])
        self.assertEqual(self.berta.current, self.nap)

    def test_a_written_hour_reaches_people_too(self):
        self.game.play(MINUTE)
        self.game.game_hour.SetValue(self.game, 21.0)
        self.seconds(1)
        self.assertEqual(self.berta.current, self.nap)

    def test_others_go_on_while_the_player_talks_to_somebody(self):
        otto = self.person("Otto")
        self.player.arrive(self.game, self.bakery, (0.0, 0.0, 0.0))
        self.game.play(MINUTE)
        speak_to(self.game, otto)
        self.rain.value = 1.0
        self.seconds(AGAIN + 1)
        self.assertEqual((self.berta.current, otto.position), (self.idle, (50.0, 0.0, 0.0)))

    def test_a_choice_does_not_depend_on_how_often_anybody_asks(self):
        """One long stretch of play does the same as many short ones, and at the same moments."""
        def log(near, steps):
            game = self.game.load()
            berta, chosen = game.person("Berta"), []
            if near:
                game.player.arrive(game, game.find("Bakery"), (0.0, 0.0, 0.0))
            tell = game.tell

            def note(thing, event, *args):
                if thing is berta and event.startswith("OnPackage"):
                    chosen.append((event, str(args[0]), berta.position, float(game.clocks["play"])))
                return tell(thing, event, *args)
            game.tell = note
            for n in range(steps):
                if n in (0, steps // 2):
                    game.find("Rain").value = float(n > 0)
                    berta.EvaluatePackage(game)
                game.play(Fraction(3, steps))
            return [row[:3] for row in chosen], [row[3] for row in chosen]

        self.bake.trip = True
        for near, start in (False, 9 * 60), (True, 9 * 60 + 5):
            self.bake.start = start
            (rows, times), (others, moments) = log(near, 2), log(near, 700)
            self.assertEqual(rows, others)
            self.assertEqual([event for event, *_ in rows], [
                "OnPackageStart", "OnPackageChange", "OnPackageStart", "OnPackageEnd", "OnPackageChange",
                "OnPackageStart"])
            for time, moment in zip(times, moments):
                self.assertAlmostEqual(time, moment, delta=0.02)  # About a frame

    def test_fallback_packages_come_after_all_others(self):
        self.berta.base.packages, self.berta.base.fallback = [self.bake], [self.nap, self.idle]
        self.assertEqual(set(self.day().values()), {"Bake", "Nap", "Idle"})
        self.berta.base.fallback = []
        self.game.play(12)
        self.assertEqual((self.game.game_hour.value, self.berta.current), (20.0, None))  # Then she just stands there

    def test_a_package_that_nobody_can_follow_here_is_an_error(self):
        self.nap.unknown = "runs on Sundays"
        with self.assertRaisesRegex(ValueError, "Nap .* runs on Sundays"):
            self.game.play(12)

    def test_packages_call_functions_and_events_when_they_begin_end_and_change(self):
        trip = self.package("Trip", "near", self.oven, trip=True, start=9, hours=3)
        trip.calls = {BEGIN: ("Routine", "Fragment_0"), END: ("Routine", "Fragment_1"),
                      CHANGE: ("Routine", "Fragment_2")}
        self.game.attach(trip, "Routine")
        self.game.attach(self.berta, "Walker")
        self.berta.base.packages = [trip, self.idle]
        self.game.play(MINUTE)
        self.assertEqual([line.split(" <")[0] for line in self.noted()], ["OnPackageStart [Package"])
        self.game.play(1)
        lines = [line.replace("[Package <", "").replace("[Actor <", "").split(" (")[0] for line in self.noted()]
        self.assertEqual(lines, ["OnPackageChange Idle", "OnPackageStart Trip", "Fragment_0 Berta"])
        self.game.play(1)
        lines = [line.replace("[Package <", "").replace("[Actor <", "").split(" (")[0] for line in self.noted()]
        self.assertEqual(lines, ["OnPackageEnd Trip", "Fragment_1 Berta"])  # She has arrived
        self.game.play(2)
        lines = [line.replace("[Package <", "").replace("[Actor <", "").split(" (")[0] for line in self.noted()]
        self.assertEqual(lines, ["OnPackageChange Trip", "Fragment_2 Berta", "OnPackageStart Idle"])


class WayTests(Hamlet):
    """How people get to where a package leads."""

    def test_a_walk_takes_its_time_and_has_a_place_at_every_moment(self):
        self.send(self.berta, "near", self.oven)
        start = self.berta.position[1]
        for seconds in (5, 7):
            self.seconds(seconds)
            self.assertAlmostEqual(self.berta.position[1] - start, PACE * seconds, 3)
            start = self.berta.position[1]
        self.assertTrue(self.berta.way)
        self.assertIs(self.berta.cell, self.bakery)
        self.assertAlmostEqual(self.ask(self.berta, "GetPositionY"), start, 3)
        self.seconds(30)
        self.assertEqual((self.berta.position, self.berta.way), ((50.0, 1000.0 - REACH, 0.0), []))
        self.assertEqual(self.game.find("Oven").IsFurnitureInUse(self.game), True)
        self.assertFalse(self.sack.IsFurnitureInUse(self.game))

    def test_speed_belongs_to_the_package(self):
        for speed in SPEEDS:
            self.build()
            self.send(self.berta, "near", self.oven, speed=speed)
            before = self.berta.position[1]
            self.seconds(2)
            self.assertAlmostEqual(self.berta.position[1] - before, 2 * speed / WINDING, 3)

    def test_whoever_is_near_enough_stays(self):
        for radius, moves in ((1000, False), (999, True), (500, True)):
            self.build()
            self.berta.position = (50.0, -1.0, 0.0)
            self.send(self.berta, "near", self.oven, radius)
            self.assertEqual(bool(self.berta.way), moves, radius)
        self.berta.arrive(self.game, self.bakery, (50.0, 1000.0 + REACH, 0.0))
        self.send(self.berta, "near", self.oven)
        self.assertFalse(self.berta.way)

    def test_whoever_is_there_already_has_arrived(self):
        self.berta.arrive(self.game, self.bakery, self.oven.position)
        self.game.attach(self.berta, "Walker")
        self.send(self.berta, "near", self.oven, trip=True, posture=(3, 0))
        self.assertEqual([line.split()[0] for line in self.noted()], ["OnPackageStart", "OnPackageEnd"])
        self.assertTrue(self.ask(self.oven, "IsFurnitureInUse"))
        self.game.play(3)
        self.assertEqual((self.noted(), self.ask(self.berta, "GetSitState")), ([], 3))  # She arrives only once
        self.send(self.berta, "near_start")
        self.game.play(1)
        self.assertEqual([self.ask(self.berta, name) for name in ("GetSitState", "GetSleepState")], [0, 0])

    def test_every_way_to_name_a_place(self):
        hoe, here = self.game.add(Keyword("Hoe")), self.berta.position
        self.berta.links = {None: self.oven, hoe: self.sack}
        for place, expected in (
                (("near", self.oven, 0), (self.bakery, (50.0, 930.0, 0.0))),
                (("the", self.oven, 0), (self.bakery, (50.0, 930.0, 0.0))),
                (("near_link", None, 0), (self.bakery, (50.0, 930.0, 0.0))),
                (("the_link", hoe, 0), (self.mill, (230.0, 0.0, 0.0))),
                (("in_cell", self.mill), (self.mill, (0.0, 0.0, 0.0))),  # Just behind the door
                (("in_cell", self.bakery), (self.bakery, here)), (("near_start", None, 9), (self.bakery, here)),
                (("near_link", self.game.add(Keyword("Rake")), 0), (self.bakery, here))):  # Linked to nothing
            self.berta.MoveToMyEditorLocation(self.game)
            self.send(self.berta, *place)
            self.game.play(2)
            self.assertEqual((self.berta.cell, self.berta.position), expected, place)

    def test_a_way_leads_through_the_doors(self):
        self.send(self.berta, "near", self.sack)
        cells = []
        for _ in range(120):
            self.seconds(2)
            if not cells or cells[-1] is not self.berta.cell:
                cells.append(self.berta.cell)
        self.assertEqual(cells, [self.bakery, self.town, self.hills, self.mill])
        self.assertEqual(self.berta.position, (300.0 - REACH, 0.0, 0.0))

    def test_the_time_of_a_long_way(self):
        self.send(self.berta, "near", self.sack)
        way = 200 + math.dist((0, -60), (2000, 0)) + math.dist((2300, 0), (5300, 4000)) + 300 - REACH
        self.seconds(math.floor(way / PACE) - 1)
        self.assertTrue(self.berta.way)
        self.seconds(3)
        self.assertFalse(self.berta.way)

    def test_the_nearest_door_and_the_fewest_rooms(self):
        doors = Doors([(1, (0, 0, 0), 2, (0, 0, 0)), (1, (50, 0, 0), 2, (1, 0, 0)), (2, (0, 0, 0), 3, (0, 0, 0)),
                       (3, (0, 0, 0), 4, (0, 0, 0)), (1, (900, 0, 0), 4, (7, 0, 0)), (5, (0, 0, 0), 1, (0, 0, 0))])
        self.assertEqual([doors.rooms(1, goal) for goal in (1, 2, 4, 5)], [[1], [1, 2], [1, 4], None])
        rooms = {number: Cell(f"Room {number}") for number in (1, 2)}
        for number, room in rooms.items():
            room.id = number
        self.game.forms.update(rooms)
        for x, door in ((10, (0, 0, 0)), (40, (50, 0, 0))):
            self.assertEqual(doors.way(self.game, rooms[1], (x, 0, 0), rooms[2], None)[0], (rooms[1], door))

    def test_without_a_door_that_people_know_nobody_sets_out(self):
        """The package is right all the same, as in Skyrim."""
        self.game.doors = Doors()
        trip = self.send(self.berta, "near", self.sack)
        self.game.play(5)
        self.assertEqual((self.berta.current, self.berta.cell, self.berta.position),
                         (trip, self.bakery, (50.0, 0.0, 0.0)))
        self.send(self.berta, "near", self.oven)  # In the same room nobody needs a door
        self.assertTrue(self.berta.way)

    def test_people_know_ways_through_rooms_that_nothing_else_names(self):
        for doors in (Doors([(self.bakery.id, (50.0, -200.0, 0.0), 0x777, (0.0, 0.0, 0.0)),
                             (0x777, (0.0, 100.0, 0.0), self.mill.id, (0.0, 0.0, 0.0))]), None):
            self.game.doors = doors  # A game without any doors has none at first
            self.berta.MoveToMyEditorLocation(self.game)
            self.send(self.berta, "near", self.sack)
            rooms = {cell.id for cell, _ in self.berta.way}
            self.assertEqual(rooms, {self.bakery.id, 0x777, self.mill.id} if doors else set())
            self.game.play(1)
            self.assertIs(self.berta.cell, self.mill if doors else self.bakery)

    def test_without_a_walk_map_nobody_moves_in_a_room_or_gets_into_it(self):
        self.bakery.mapped = False
        for person, mark in ((self.berta, self.oven), (self.berta, self.sack),
                             (self.person("Miller", self.mill), self.oven)):
            home = person.cell, person.position
            person.arrive(self.game, *home)
            self.send(person, "near", mark)
            self.game.play(5)
            self.assertEqual((person.cell, person.position), home)
            self.ask(person, "MoveToPackageLocation")  # Only a script gets them there
            self.assertEqual((person.cell, person.position), (mark.cell, mark.position))

    def test_a_script_moves_people_to_where_their_package_leads(self):
        self.ask(self.berta, "MoveToPackageLocation")  # None yet, so she stays
        self.assertEqual((self.berta.cell, self.berta.position), (self.bakery, (50.0, 0.0, 0.0)))
        self.send(self.berta, "in_cell", self.mill)
        self.ask(self.berta, "MoveToPackageLocation")
        self.assertEqual((self.berta.cell, self.berta.position, self.berta.way), (self.mill, (0.0,) * 3, []))

    def test_nobody_knows_where_a_thing_is_that_stands_nowhere(self):
        with self.assertRaisesRegex(ValueError, "nobody here knows where Lost .* Skyrim.esm knows it"):
            self.send(self.berta, "near", self.mark("Lost", None, (0.0, 0.0, 0.0)))

    def test_people_whom_nobody_sees_go_as_fast_as_the_test_says(self):
        """In Skyrim some walked, some stood still for a while and some were at the goal at once."""
        for unseen, moved in ((1, PACE * 10), (0.5, PACE * 5), (0, 0), (math.inf, 1000 - REACH)):
            for seen in (False, True):
                self.build(unseen=unseen)
                if seen:
                    self.player.arrive(self.game, self.bakery, (0.0, 0.0, 0.0))
                self.send(self.berta, "near", self.oven)
                before = 0 if unseen == math.inf and not seen else self.berta.position[1]
                self.seconds(10)
                self.assertAlmostEqual(self.berta.position[1] - before, PACE * 10 if seen else moved, 3)

    def test_whoever_is_left_alone_on_the_way_goes_on_like_that(self):
        for unseen, place in ((0, None), (math.inf, 1000 - REACH)):
            self.build(unseen=unseen)
            self.player.arrive(self.game, self.bakery, (0.0, 0.0, 0.0))
            self.send(self.berta, "near", self.oven)
            self.seconds(5)
            before = self.berta.position[1]
            self.game.leave()
            self.seconds(5)
            self.assertAlmostEqual(self.berta.position[1], before if place is None else place, 3)

    def test_a_jump_of_the_clock_moves_everybody_on(self):
        self.send(self.berta, "near", self.sack)
        gone = -self.berta.position[1]
        self.game.jump(MINUTE * 3)
        self.game.settle()
        self.assertIs(self.berta.cell, self.town)
        self.assertAlmostEqual(math.dist(self.berta.position, (0.0, -60.0, 0.0)), PACE * 9 + gone - 200, 3)
        self.game.wait(1)
        self.assertEqual((self.berta.cell, self.berta.way), (self.mill, []))

    def test_people_walk_by_the_clock_of_the_game_at_any_time_scale(self):
        for scale in (1, 20, 40):
            self.build()
            self.game.time_scale.SetValue(self.game, float(scale))
            self.send(self.berta, "near", self.oven)
            before, real = self.berta.position[1], self.game.clocks["real"]
            self.game.play(Fraction(scale, 1800))
            self.assertEqual(self.game.clocks["real"] - real, 2)
            self.assertAlmostEqual(self.berta.position[1] - before, 2 * PACE, 3)
        self.game.time_scale.SetValue(self.game, 0.0)
        self.game.wait(MINUTE)  # Time that a script moves while the clock stands still
        self.assertAlmostEqual(self.berta.position[1] - before, 2 * PACE, 3)
        self.game.time_scale.SetValue(self.game, 20.0)
        self.game.game_hour.SetValue(self.game, 8.0)  # Nobody walks backwards when a script sets it back
        self.game.wait(0)
        self.assertAlmostEqual(self.berta.position[1] - before, 2 * PACE, 3)
        self.assertEqual(self.game.clocks["game"], 8)

    def test_whoever_was_put_elsewhere_walks_back_after_the_next_look(self):
        self.send(self.berta, "near", self.oven)
        self.game.play(MINUTE * 30)
        self.assertEqual(self.ask(self.oven, "IsFurnitureInUse"), True)
        self.ask(self.berta, "MoveTo", self.tree)
        self.assertEqual((self.berta.cell, self.ask(self.oven, "IsFurnitureInUse")), (self.hills, False))
        self.game.play(MINUTE * 20)
        self.assertEqual((self.berta.cell, self.berta.position), (self.hills, self.tree.position))
        self.game.play(2)
        self.assertEqual((self.berta.cell, self.berta.position), (self.bakery, (50.0, 1000.0 - REACH, 0.0)))
        self.ask(self.berta, "SetPosition", 50.0, 0.0, 0.0)
        self.assertEqual(self.berta.position, (50.0, 0.0, 0.0))
        self.game.play(2)
        self.assertEqual(self.berta.position, (50.0, 1000.0 - REACH, 0.0))

    def test_a_person_can_be_told_to_stand_still(self):
        self.send(self.berta, "near", self.oven)
        self.ask(self.berta, "SetDontMove")
        before = self.berta.position
        self.game.play(2)
        self.assertEqual(self.berta.position, before)
        self.ask(self.berta, "SetDontMove", False)
        self.game.play(2)
        self.assertEqual(self.berta.position[1], 1000.0 - REACH)

    def test_sitting_and_sleeping_come_with_the_package_once_somebody_is_there(self):
        self.send(self.berta, "near", self.oven, posture=(3, 0))
        states = [self.ask(self.berta, name) for name in ("GetSitState", "GetSleepState")]
        self.game.play(1)
        self.assertEqual((states, self.ask(self.berta, "GetSitState")), ([0, 0], 3))
        self.send(self.berta, "near_start", posture=(0, 3))
        self.assertEqual(self.ask(self.berta, "GetSleepState"), 0)
        self.game.play(1)
        self.assertEqual([self.ask(self.berta, name) for name in ("GetSitState", "GetSleepState")], [0, 3])
        for change in (lambda who: who.SetPosition(self.game, 0.0, 0.0, 0.0), lambda who: who.Kill(self.game)):
            game = self.game  # Whoever is moved or dies does not lie in bed any more
            self.game = game.load()
            self.quest = self.game.find("Clerk")
            change(self.game.person("Berta"))
            self.assertEqual(self.ask(self.game.person("Berta"), "GetSleepState"), 0)
            self.game, self.quest = game, game.find("Clerk")
        self.berta.base.packages = []
        self.game.play(1)
        self.assertEqual(self.ask(self.berta, "GetSleepState"), 0)

    def test_a_script_on_a_person_hears_when_he_comes_into_sight(self):
        self.game.attach(self.berta, "Walker")
        self.player.arrive(self.game, self.mill, (0.0, 0.0, 0.0))
        self.send(self.berta, "in_cell", self.mill)
        self.game.play_until(lambda: self.berta.cell is self.mill)
        self.berta.Disable(self.game)
        self.seconds(1)
        self.assertEqual([line for line in self.noted() if "Load" in line or "load" in line],
                         ["OnLoad nothing", "OnUnload nothing"])


class OutdoorTests(Hamlet):
    """The land is large. Only what is around the player is loaded."""

    def test_two_squares_of_the_map_are_loaded_around_the_player(self):
        self.player.arrive(self.game, self.hills, (4096.0 * 5 + 1, -1.0, 0.0))
        for x, y, loaded in ((5, -1, True), (3, -3, True), (7, 1, True), (8, 0, False), (2, 0, False), (5, 2, False),
                             (5, -4, False)):
            for corner in (1, 4095):
                self.tree.position = (4096.0 * x + corner, 4096.0 * y + corner, 0.0)
                self.assertEqual(self.ask(self.tree, "Is3DLoaded"), loaded, (x, y, corner))
        self.tree.Disable(self.game)
        self.assertFalse(self.ask(self.tree, "Is3DLoaded"))

    def test_what_is_not_loaded_outdoors_has_no_cell_and_no_world(self):
        world = self.hills.world
        self.assertEqual([self.ask(self.tree, name) for name in ("GetParentCell", "GetWorldSpace")], [None, None])
        self.player.arrive(self.game, self.hills, self.tree.position)
        self.assertEqual([self.ask(self.tree, name) for name in ("GetParentCell", "GetWorldSpace")],
                         [self.hills, world])
        self.assertEqual([self.ask(self.oven, name) for name in ("GetParentCell", "GetWorldSpace")],
                         [self.bakery, None])  # A room has its cell always
        self.assertEqual([self.ask(cell, "IsInterior") for cell in (self.bakery, self.hills)], [True, False])

    def test_a_town_and_the_land_around_it_are_one_space(self):
        """Read in SkyrimSE.exe: between two rooms the distance is the largest number there is."""
        gate = self.mark("Gate", self.town, (2300.0, 3000.0, 0.0))
        self.assertEqual(self.ask(gate, "GetDistance", self.tree), 1000.0)
        for other in (self.oven, self.sack):
            self.assertEqual(self.ask(gate, "GetDistance", other), FAR)
        self.assertEqual(self.ask(self.oven, "GetDistance", self.sack), FAR)

    def test_the_player_who_walks_on_leaves_things_behind(self):
        """Their scripts hear it, and those of an alias that holds a thing without a script of its own."""
        news = told("News", "ReferenceAlias", ("OnCellAttach", ""), ("OnCellDetach", ""), ("OnLoad", ""))
        self.game = game = FakeGame([news], classes=CLASSES)
        land, quest = game.add(Cell("Land", game.add(WorldSpace("World")))), game.add(Quest("Watch"))
        tree = game.add(ObjectReference("Tree", cell=land))
        game.attach(game.add(ReferenceAlias("Watched", quest, tree)), "News")
        game.attach(game.add(ReferenceAlias("Player alias", quest, game.player)), "News")
        for x, expected in ((0, ["OnCellAttach", "OnLoad"]), (4096 * 2, []), (4096 * 3, ["OnCellDetach"]),
                            (4096, ["OnCellAttach", "OnLoad"])):
            game.player.arrive(game, land, (float(x), 0.0, 0.0))
            self.assertEqual([line.split()[0] for line in self.noted()], expected, x)


class LifeTests(Hamlet):
    """Purses, theft and death."""

    def setUp(self):
        super().setUp()
        self.bread = self.game.add(MiscObject("Bread"))
        self.game.move(self.gold, 40, None, self.berta)
        self.game.move(self.bread, 2, None, self.berta)

    def test_a_purse_can_be_robbed_as_far_as_there_is_something(self):
        for count, item, got in ((15, None, 15), (3, self.bread, 2), (None, None, 25), (None, None, 0)):
            self.assertEqual(self.game.rob(self.berta, item, count), got)
        self.assertEqual((self.berta.items, self.player.items), ({}, {self.gold: 40, self.bread: 2}))
        self.assertEqual(self.game.audit()[self.gold], 40)

    def test_a_dead_body_stays_and_keeps_what_it_carried(self):
        self.game.attach(self.berta, "Walker")
        self.send(self.berta, "near", self.oven)
        self.seconds(5)
        self.noted()
        self.ask(self.berta, "Kill", self.player)
        self.assertEqual([line.split(" <")[0] for line in self.noted()], ["OnDying [Actor", "OnDeath [Actor"])
        place = self.berta.position
        self.game.play(3)
        self.assertEqual((self.berta.position, self.ask(self.berta, "IsDead"), self.berta.items[self.gold]),
                         (place, True, 40))
        self.berta.RemoveItem(self.game, self.gold, 10, True, self.player)  # A script can take a part of it
        self.berta.Kill(self.game)  # Nobody dies twice
        self.assertEqual((self.game.rob(self.berta), self.berta.base.deaths), (30, 1))

    def test_only_the_player_can_kill_the_protected(self):
        self.ask(self.berta.base, "SetProtected")
        for killer in (None, self.person("Wolf")):
            with self.assertRaisesRegex(Fault, "what killing Berta .* does is not known"):
                self.ask(self.berta, "Kill", killer)
        self.ask(self.berta, "Kill", self.player)
        self.assertTrue(self.berta.dead)
        king = self.person("King", essential=True)
        with self.assertRaisesRegex(Fault, "what killing King .* does is not known"):
            self.ask(king, "Kill", self.player)
        self.assertEqual([self.ask(king.base, name) for name in ("IsProtected", "IsUnique")], [False, False])

    def test_the_players_own_death_ends_the_game(self):
        self.ask(self.player, "Kill")
        self.assertTrue(self.game.over and self.game.dead)

    def test_an_old_body_disappears_from_sight_unless_an_alias_holds_it(self):
        """In Skyrim a script could still count and take what lay on it."""
        kept = self.person("Kept")
        self.game.add(ReferenceAlias("Keeper", self.quest, kept))
        self.game.move(self.gold, 7, None, kept)
        for person in (self.berta, kept):
            person.Kill(self.game)
        for hours, seen in ((DECAY - 1, True), (2, False)):
            self.game.play(hours)
            self.player.arrive(self.game, self.bakery, (0.0, 0.0, 0.0))
            self.game.play(MINUTE)
            self.assertEqual([self.ask(person, "Is3DLoaded") for person in (self.berta, kept)], [seen, True])
            self.game.leave()
            self.assertFalse(self.ask(kept, "Is3DLoaded"))
        self.assertEqual((self.game.rob(self.berta), self.game.rob(kept)), (0, 7))
        self.assertEqual(self.ask(self.berta, "GetItemCount", self.gold), 40)
        self.berta.Resurrect(self.game)
        self.player.arrive(self.game, self.bakery, (0.0, 0.0, 0.0))
        self.assertTrue(self.ask(self.berta, "Is3DLoaded"))

    def test_a_body_does_not_disappear_before_the_players_eyes(self):
        self.player.arrive(self.game, self.bakery, (0.0, 0.0, 0.0))
        self.game.play(MINUTE)
        self.berta.Kill(self.game)
        self.game.play(DECAY * 2)
        self.assertTrue(self.ask(self.berta, "Is3DLoaded"))

    def test_resurrection_empties_the_pockets_and_a_reset_begins_anew(self):
        self.berta.base.carries = [(self.bread, 1)]
        self.send(self.berta, "near", self.oven)
        self.seconds(5)
        self.berta.Kill(self.game)
        self.seconds(5)
        self.ask(self.berta, "Resurrect")
        self.assertEqual((self.berta.dead, self.berta.items), (False, {}))
        self.assertLess(self.berta.position[1], 500)
        self.game.play(MINUTE * 10)  # She goes on at once
        self.assertEqual(self.berta.position[1], 1000.0 - REACH)
        self.game.play(1)
        self.berta.Kill(self.game)
        self.ask(self.berta, "Reset")
        self.assertEqual((self.berta.dead, self.berta.items, self.berta.position),
                         (False, {self.bread: 1}, (50.0, 0.0, 0.0)))
        self.ask(self.berta, "Reset", self.tree)
        self.assertEqual((self.berta.cell, self.berta.position), (self.hills, self.tree.position))
        self.game.audit()

    def test_a_placed_copy_has_the_things_and_the_days_of_its_record(self):
        idle = self.package("Idle", "near_start", None, 100)
        self.berta.base.carries, self.berta.base.packages = [(self.bread, 3)], [idle]
        self.berta.base.factions = {self.game.add(Faction("Bakers")): 2}
        copy = self.ask(self.oven, "PlaceAtMe", self.berta.base)
        self.game.play(MINUTE)
        self.assertEqual((copy.items, copy.current, copy.home, copy.factions),
                         ({self.bread: 3}, idle, (self.bakery, self.oven.position), self.berta.base.factions))
        self.assertIsNot(copy.factions, self.berta.base.factions)

    def test_gifts_have_to_be_planned_and_fit_the_list(self):
        self.player.AddItem(self.game, self.bread, 5)
        food = self.game.add(FormList("Food", [self.bread]))
        self.game.choices = [{self.bread: 3}, {self.bread: 1}]
        before = self.game.clocks["real"]
        self.ask(self.berta, "ShowGiftMenu", True, food)
        self.ask(self.berta, "ShowGiftMenu", False)
        self.assertEqual((self.berta.items[self.bread], self.player.items[self.bread]), (4, 3))
        self.assertEqual(self.game.clocks["real"] - before, 2)  # It is a menu like any other
        for choices in ([], [1], [{self.gold: 1}]):
            self.game.choices = choices
            with self.assertRaisesRegex(Fault, "no gift that fits is planned"):
                self.ask(self.berta, "ShowGiftMenu", True, food)

    def test_one_wears_only_what_one_has(self):
        self.ask(self.berta, "EquipItem", self.bread)
        self.ask(self.berta, "EquipItem", self.bread)
        self.assertTrue(self.ask(self.berta, "IsEquipped", self.bread))
        self.ask(self.berta, "UnequipItem", self.bread)
        self.assertFalse(self.ask(self.berta, "IsEquipped", self.bread))
        self.ask(self.berta, "EquipItem", self.bread)
        self.game.rob(self.berta, self.bread)
        self.assertFalse(self.ask(self.berta, "IsEquipped", self.bread))
        with self.assertRaisesRegex(Fault, "has no Bread .* to wear"):
            self.ask(self.berta, "EquipItem", self.bread)

    def test_persons_are_found_by_name(self):
        self.berta.base.called = "Berta Crust", "Bertie"
        for name in ("Berta", "Berta Crust", "Bertie", "Berta's record"):
            self.assertIs(self.game.person(name), self.berta)
        self.assertEqual(self.ask(self.berta, "GetActorBase"), self.ask(self.berta, "GetLeveledActorBase"))
        self.assertEqual([self.ask(who, "GetLevel") for who in (self.berta, self.person("Elder", level=9))], [1, 9])
        self.berta.level = None  # As that of stock people, which can depend on the player's
        with self.assertRaisesRegex(Fault, "the level of Berta .* is not known here"):
            self.ask(self.berta, "GetLevel")
        self.person("Bert", called=("Bertie",))
        for name, count in (("Bertie", 2), ("Player", 0)):
            with self.assertRaisesRegex(ValueError, f"{count} people are called {name}"):
                self.game.person(name)

    def test_ranks_factions_and_values(self):
        guild, council = (self.game.add(Faction(name)) for name in ("Guild", "Council"))
        other = self.person("Otto")
        self.berta.factions[council] = 3
        for name, joined in (("RemoveFromFaction", False), ("AddToFaction", True), ("AddToFaction", True),
                             ("RemoveFromFaction", False)):
            self.ask(self.berta, name, guild)
            self.assertEqual(self.ask(self.berta, "IsInFaction", guild), joined)
        self.ask(self.berta, "AddToFaction", council)
        self.assertEqual(self.berta.factions, {council: 3})  # Whoever is in it keeps his rank
        self.assertEqual(self.ask(self.berta, "GetRelationshipRank", other), 0)
        self.ask(self.berta, "SetRelationshipRank", other, 3)
        self.assertEqual(self.ask(other, "GetRelationshipRank", self.berta), 3)
        self.assertEqual(self.ask(self.berta, "GetActorValue", "variable06"), 0.0)
        self.ask(self.berta, "SetActorValue", "Variable06", 2)
        self.assertEqual(self.ask(self.berta, "GetActorValue", "VARIABLE06"), 2.0)
        self.berta.follower = True
        self.assertEqual([self.ask(self.berta, name) for name in ("IsPlayerTeammate", "IsInCombat")], [True, False])

    def test_a_perk_is_given_once_and_stays_in_a_save(self):
        prices, other = (self.game.add(Perk(name)) for name in ("Prices", "Other"))
        for _ in range(2):
            self.ask(self.player, "AddPerk", prices)
        self.assertEqual([self.ask(who, "HasPerk", perk) for who, perk in (
            (self.player, prices), (self.player, other), (self.berta, prices))], [True, False, False])
        saved = self.game.save()
        self.ask(self.player, "RemovePerk", prices)
        self.assertFalse(self.ask(self.player, "HasPerk", prices))
        self.assertEqual((saved.player.perks, self.player.perks), ({saved.find("Prices")}, set()))


class CrimeTests(Hamlet):
    """Who hears of a theft. All of this has run in Skyrim, except for the witness who looks away."""

    def setUp(self):
        super().setUp()
        self.hold, self.guild = self.game.add(Faction("Hold")), self.game.add(Faction("Guild"))
        thing = self.game.add(MiscObject("Token"))
        thing.price = 9
        self.token = self.game.add(ObjectReference("Token there", thing, self.away))
        self.token.owner = self.guild
        self.owner = self.person("Owner", self.away, unique=True, crime=self.hold)
        self.owner.factions[self.guild] = 0
        self.guard = self.person("Guard", crime=self.hold)
        self.player.arrive(self.game, self.bakery, (0.0, 0.0, 0.0))

    def alarm(self):
        """What one more alarm adds to the bounty."""
        before = self.ask(self.hold, "GetCrimeGold")
        self.ask(self.token, "SendStealAlarm", self.player)
        return self.ask(self.hold, "GetCrimeGold") - before

    def test_a_witness_reports_half_the_price(self):
        self.assertEqual(self.alarm(), 4)
        self.token.base.price = 1
        self.assertEqual(self.alarm(), 1)

    def test_nobody_reports_what_nobody_minds_or_sees(self):
        for reason, change in {
                "the guard looks away": lambda: setattr(self.guard, "watches", False),
                "the guard is dead": lambda: self.guard.Kill(self.game),
                "the guard is not there": lambda: self.guard.Disable(self.game),
                "the guard is in another room": lambda: self.guard.arrive(self.game, self.mill, (0.0, 0.0, 0.0)),
                "the guard serves another hold": lambda: setattr(self.guard.base, "crime", self.guild),
                "the owners have no member": lambda: self.owner.RemoveFromFaction(self.game, self.guild),
                "the only member is one of many": lambda: setattr(self.owner.base, "unique", False),
                "the member tells nobody": lambda: setattr(self.owner.base, "crime", None),
                "it belongs to nobody": lambda: setattr(self.token, "owner", None)}.items():
            with self.subTest(reason):
                self.setUp()
                change()
                self.assertEqual(self.alarm(), 0)

    def test_a_member_who_is_there_need_not_be_unique(self):
        self.owner.base.unique = False
        self.owner.arrive(self.game, self.bakery, (0.0, 0.0, 0.0))
        self.assertEqual(self.alarm(), 4)
        self.owner.Kill(self.game)
        self.assertEqual(self.alarm(), 0)
        self.owner.base.unique = True  # Dead or not
        self.assertEqual(self.alarm(), 4)

    def test_what_belongs_to_one_person_is_an_error(self):
        self.token.owner = self.owner.base
        with self.assertRaisesRegex(Fault, "what Owner's record .* does about a theft is not known"):
            self.alarm()

    def test_a_thing_without_a_known_price_is_an_error(self):
        self.token.base.price = None
        with self.assertRaisesRegex(Fault, "the price of Token .* is not known here"):
            self.alarm()

    def test_bounties_for_violence_are_kept_apart(self):
        for name, args, violent, other in (("ModCrimeGold", (40, True), 40, 0), ("ModCrimeGold", (5,), 40, 5),
                                           ("SetCrimeGold", (7,), 40, 7), ("ModCrimeGold", (-9,), 40, 0)):
            self.ask(self.hold, name, *args)
            self.assertEqual(self.hold.bounty, {True: violent, False: other})
            self.assertEqual(self.ask(self.hold, "GetCrimeGold"), violent + other)

    def test_a_visitor_trespasses_in_a_closed_room_of_others(self):
        self.bakery.owner = self.guild
        self.assertFalse(self.ask(self.player, "IsTrespassing"))
        self.ask(self.bakery, "SetPublic", False)
        self.bakery.owner = None
        self.assertFalse(self.ask(self.player, "IsTrespassing"))
        self.bakery.owner = self.guild
        self.assertEqual([self.ask(who, "IsTrespassing") for who in (self.player, self.guard)], [True, False])
        self.player.AddToFaction(self.game, self.guild)
        self.assertFalse(self.ask(self.player, "IsTrespassing"))
        self.player.RemoveFromFaction(self.game, self.guild)
        self.player.arrive(self.game, None, (0.0, 0.0, 0.0))
        self.assertFalse(self.ask(self.player, "IsTrespassing"))


class QuestionTests(Hamlet):
    """Conditions of packages, answers and quests."""

    def holds(self, *asks):
        return holds(self.game, asks, self.berta)

    def test_what_can_be_asked(self):
        game, berta = self.game, self.berta
        rain, hold, tool = game.add(GlobalVariable("Rain", 2)), game.add(Faction("Hold")), game.add(Keyword("Tool"))
        berta.base.voice, berta.base.crime = game.add(Keyword("Soft voice")), hold
        voices = game.add(FormList("Voices", [berta.base.voice]))
        alias = game.add(ReferenceAlias("Baker", self.quest, berta))
        otto = self.person("Otto")
        berta.SetRelationshipRank(game, otto, 2)
        berta.factions, berta.links = {hold: 1}, {None: self.oven}
        berta.values["variable03"] = 5.0
        other = game.add(Faction("Other hold"))
        hold.bounty, other.bounty = {True: 30, False: 12}, {True: 1, False: 2}
        otto.Kill(game)
        self.quest.done = {10, 20}
        game.move(self.gold, 3, None, berta)
        seen = set()
        for function, what, answer, more in (
                ("GetCurrentTime", None, 8, {}), ("GetGlobalValue", rain, 2, {}), ("GetItemCount", self.gold, 3, {}),
                ("GetItemCount", game.add(FormList("Coins", [self.gold])), 3, {}),
                ("GetIsID", berta.base, 1, {}), ("GetIsID", otto.base, 0, {}), ("GetIsID", otto.base, 1, dict(of=otto)),
                ("GetIsVoiceType", berta.base.voice, 1, {}), ("GetIsVoiceType", voices, 1, {}),
                ("GetIsVoiceType", tool, 0, {}), ("GetIsAliasRef", alias, 1, {}),
                ("GetIsAliasRef", alias, 0, dict(of=otto)),
                ("GetDead", None, 0, {}), ("GetDead", None, 1, dict(of=otto)),
                ("GetDeadCount", otto.base, 1, {}), ("GetActorValue", 70, 5, {}), ("GetRelationshipRank", otto, 2, {}),
                ("HasLinkedRef", None, 1, {}), ("HasLinkedRef", tool, 0, {}), ("GetInFaction", hold, 1, {}),
                ("GetFactionRank", hold, 1, {}), ("GetCrimeGold", None, 42, {}), ("GetCrimeGold", other, 3, {}),
                ("GetCrimeGoldViolent", None, 30, {}), ("GetCrimeGoldViolent", other, 1, {}),
                ("GetCrimeGoldNonviolent", None, 12, {}), ("GetCrimeGoldNonviolent", other, 2, {}),
                ("GetInCell", self.bakery, 1, {}), ("GetInCell", self.mill, 0, {}),
                ("GetInWorldspace", self.town.world, 0, {}), ("GetQuestRunning", self.quest, 1, {}),
                ("GetStage", self.quest, 20, {}), ("GetStageDone", self.quest, 1, dict(second=10)),
                ("GetStageDone", self.quest, 0, dict(second=15))):
            with self.subTest(function, what=what):
                self.assertTrue(self.holds(ask(function, value=answer, what=what, **more)))
                self.assertFalse(self.holds(ask(function, value=answer + 1, what=what, **more)))
                seen.add(function)
        self.assertEqual(set(QUESTIONS) - seen, {"GetRandomPercent"})
        for cell, result in ((self.town, True), (None, False)):
            berta.arrive(game, cell, (0.0, 0.0, 0.0))
            self.assertEqual(self.holds(ask("GetInWorldspace", what=self.town.world)), result)
        for number in 68, 77:  # The first and the last value that scripts can use
            berta.values[f"variable{number - 67:02}"] = 4.0
            self.assertTrue(self.holds(ask("GetActorValue", value=4, what=number)))

    def test_chance_runs_from_0_to_99(self):
        self.assertTrue(all(self.holds(ask("GetRandomPercent", ">=", 0), ask("GetRandomPercent", "<", 100))
                            for _ in range(500)))
        self.assertEqual({self.holds(ask("GetRandomPercent", "<", 50)) for _ in range(50)}, {True, False})

    def test_what_nobody_here_can_answer(self):
        for question, reason in ((ask("GetSunshine"), "nobody here can answer GetSunshine"),
                                 (ask("GetActorValue", what=67), "the actor value 67 has no name here"),
                                 (ask("GetActorValue", what=78), "the actor value 78 has no name here"),
                                 (ask("GetIsVoiceType", what=self.gold), "the voice of Berta .* is not known here")):
            with self.assertRaisesRegex(ValueError, reason):
                self.holds(question)

    def test_values_compare_in_every_way(self):
        for sign, results in (("==", "010"), ("!=", "101"), (">", "001"), (">=", "011"), ("<", "100"), ("<=", "110")):
            answers = [self.holds(ask("GetCurrentTime", sign, 16 - hour)) for hour in (7, 8, 9)]
            self.assertEqual("".join(str(int(answer)) for answer in answers), results, sign)

    def test_a_global_can_be_the_value(self):
        limit = self.game.add(GlobalVariable("Limit", 8))
        self.assertTrue(self.holds(ask("GetCurrentTime", value=limit)))
        limit.value = 9.0
        self.assertFalse(self.holds(ask("GetCurrentTime", value=limit)))

    def test_one_of_those_joined_by_or_is_enough(self):
        yes, no = ask("GetDead", value=0), ask("GetDead", value=1)
        yes_or, no_or = ask("GetDead", value=0, either=True), ask("GetDead", value=1, either=True)
        for asks, result in (((), True), ((yes, no), False), ((no, yes), False), ((no_or, yes), True),
                             ((yes_or, no), True), ((no_or, no), False), ((no_or, no_or, yes), True),
                             ((yes_or, no, no), False), ((no_or, yes, yes), True), ((yes, no_or, no), False),
                             ((yes, yes_or), True), ((yes, no_or), False)):  # The last ones lack a neighbour
            self.assertEqual(self.holds(*asks), result, asks)


# A porter's round. The box pays him at the start, and what he still has at the goal goes into the other box. The
# careless version books what it once gave him.
def errand(careless):
    return script(
        "Errand",
        function("Function OnPackageStart(Package new)", """
            callmethod GetItemCount ::From_var given ::Gold_var
            cmp_gt some given 0
            jmpf some end
            callmethod RemoveItem ::From_var ::NoneVar ::Gold_var given true self
            end:""", "Bool some"),
        function("Function OnPackageEnd(Package old)", f"""
            {'assign count given' if careless else 'callmethod GetItemCount self count ::Gold_var'}
            cmp_gt some count 0
            jmpf some end
            {'callmethod AddItem ::To_var ::NoneVar ::Gold_var count true' if careless
             else 'callmethod RemoveItem self ::NoneVar ::Gold_var count true ::To_var'}
            assign given 0
            end:""", "Int count, Bool some"),
        parent="Actor", fields=[Variable("given", "Int"), *(Variable(f"::{name}_var", kind) for name, kind in (
            ("From", "ObjectReference"), ("To", "ObjectReference"), ("Gold", "MiscObject")))],
        properties=[Property(name, kind, f"::{name}_var") for name, kind in (
            ("From", "ObjectReference"), ("To", "ObjectReference"), ("Gold", "MiscObject"))])


class DisturbanceTests(Hamlet):
    """Whatever happens to a porter, and whenever, coin is only where somebody has put it."""

    def errand(self, careless=False, **options):
        self.game = game = FakeGame([errand(careless)], classes=CLASSES, **options)
        town, chest = game.add(Cell("Streets", game.add(WorldSpace("Walls")))), game.add(Container("Chest"))
        game.player.arrive(game, town, (0.0, 0.0, 0.0))
        source, target = (game.add(ObjectReference(name, chest, town, at)) for name, at in (
            ("From", (0.0, 0.0, 0.0)), ("To", (6000.0, 0.0, 0.0))))
        game.move(game.gold, 170, None, source)
        base = game.add(ActorBase("Porter's record"))
        porter = game.add(Actor("Porter", base, town))
        trip = game.add(Package("Trip"))
        trip.place, trip.start, trip.minutes, trip.trip = ("near", target, 0), 540, 600, True
        base.packages = [trip]
        game.attach(porter, "Errand", From=source, To=target, Gold=game.gold)
        game.play(1)
        return game

    def end(self, game):
        """Where the coin is on the next morning. Every coin has to come from somewhere."""
        game.play(24)
        game.audit()
        return {name: game.find(name).items.get(game.gold, 0) for name in ("From", "Porter", "To", "Player")}

    def test_a_quiet_round(self):
        self.assertEqual(self.end(self.errand()), {"From": 0, "Porter": 0, "To": 170, "Player": 0})

    def test_every_disturbance_at_every_minute_of_the_way(self):
        for unseen in (0, 1, math.inf):
            game, minutes, ends = self.errand(unseen=unseen), 0, {}
            while game.person("Porter").way:
                for title, act in DISTURBANCES.items():
                    twin = game.load()  # Saved and loaded in the middle of the way
                    act(twin, "Porter")
                    end = self.end(twin)
                    self.assertEqual(sum(end.values()), 170, (unseen, minutes, title))
                    ends.setdefault(title, set()).add(tuple(end.values()))
                game.play(MINUTE * 5)
                minutes += 5
            self.assertGreater(minutes, 40)
            on_the_way = (0, 170, 0, 0) if unseen == 0 else (0, 0, 170, 0)  # Nobody sees him after the player has left
            self.assertEqual(ends, {"is robbed": {(0, 0, 0, 170)}, "dies": {(0, 170, 0, 0)},
                                    "is left alone by the player": {on_the_way},
                                    "is not seen for a month": {(0, 0, 170, 0)}})

    def test_a_porter_who_books_what_he_was_given_makes_coin_out_of_nothing(self):
        """The same loop finds the mistake."""
        game = self.errand(careless=True)
        game.play(MINUTE * 9)
        DISTURBANCES["is robbed"](game, "Porter")
        self.assertEqual(sum(self.end(game).values()), 340)

    def test_somebody_dies_with_the_load_and_a_script_finds_it_a_month_later(self):
        game = self.errand()
        game.play(MINUTE * 20)
        porter = game.person("Porter")
        place = porter.position
        DISTURBANCES["dies"](game, "Porter")
        DISTURBANCES["is left alone by the player"](game, "Porter")
        game = game.load()
        DISTURBANCES["is not seen for a month"](game, "Porter")
        porter = game.person("Porter")
        self.assertEqual((porter.position, porter.dead, porter.items), (place, True, {game.gold: 170}))
        self.assertTrue(0 < place[0] < 6000 - REACH)


class SignatureTests(unittest.TestCase):
    def test_every_signature_and_default_matches_the_stock_script(self):
        self.assertGreater(check_signatures(self, CLASSES), 180)


if __name__ == "__main__":
    unittest.main()
