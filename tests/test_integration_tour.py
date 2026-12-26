"""The camera tour: its route through the plans, its judge, and the walk in the simulated game."""

import json
from math import dist
import struct
import unittest

from integration import tour
from integration.branch_plugin import NAME, SITE
from integration.tour import CLEAR, STORM, Route, gone, met
from tests.test_integration_compile import creation_kit
from tests.whole_mod import altered, play, without, world


def perfect():
    """The log of a tour on which everything is as the plans say."""
    route = Route()
    lines = ["tour,branch,1,1370,30,10", "tour,coin,10", "tour,gate,1,3"]
    for way, door, inside in (("in", route.rows["HouseDoor"], 1), ("out", route.street, 0)):
        lines.append(f"tour,{way},{inside}," + ",".join(map(str, door["arrive"][0])))
    for i, stop in enumerate(route.stops):
        lines.append(f"tour,stop,{i}," + ",".join(map(str, stop.at)))
        lines.append(f"tour,door,{i},{int(stop.hour > 20)}")
        lines.append(f"tour,known,{i}," + ",".join("1,1" if i >= route.found(mark) else "0,0" for mark in route.marks))
        lines += [f"tour,thing,{number},{int(not gone(row))},{int(gone(row))},"
                  + ",".join(map(str, row["at"])) for number, (row, at) in enumerate(route.things) if at == i]
        lines.append(f"{i}|picture|{stop.title}")
    return "\n".join([*lines, f"tour,done,{len(route.stops)}"])


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = Route()

    def test_it_begins_where_nobody_knows_of_the_two_places(self):
        """Otherwise a picture could not show the hollow marks that a newcomer sees on his compass."""
        for mark in self.route.marks:
            first, room = self.route.found(mark), self.route.room[mark["name"]]
            before = [stop for stop in self.route.stops[:first] if stop.room == room]
            self.assertTrue(before)
            for stop in before:  # Nor does the thing beside which he appears give it away
                self.assertGreater(dist(self.route.rows[stop.near]["at"], mark["at"]), mark["marker"]["radius"])

    def test_it_looks_once_for_everything_that_has_a_body(self):
        """Pieces that follow another are only in the pictures, and marks have nothing to be seen."""
        site, home, land = (json.loads(SITE.with_name(name).read_text(encoding="utf-8"))
                            for name in ("site.json", "house.json", "mine.json"))
        lasting = [row for row in home["inside"] if row.get("persistent")]
        lasting += [*home["street"], *site["outside"], *land["scenery"]]
        self.assertEqual(sorted(row["name"] for row, _ in self.route.things), sorted(
            row["name"] for row in lasting if "follows" not in row and row["form"] not in ("000010", "000034")))

    def test_both_places_are_seen_by_day_in_the_rain_and_at_night_in_about_thirty_pictures(self):
        self.assertIn(len(self.route.stops), range(25, 36))
        for room in (tour.CITY, tour.LAND):
            lights = {(stop.sky, 6 < stop.hour < 20) for stop in self.route.stops if stop.room == room}
            self.assertEqual(lights, {(CLEAR, True), (STORM, True), (CLEAR, False)})
        self.assertEqual([stop.journey for stop in self.route.stops if stop.journey],
                         [mark["name"] for mark in self.route.marks])


class JudgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route, cls.log = Route(), perfect()

    def failed(self, log):
        return [title for title, held, _ in met(log) if not held]

    def test_everything_in_its_place(self):
        self.assertEqual(self.failed(self.log), [])

    def test_a_tour_that_never_began_fails(self):
        self.assertEqual(len(self.failed("")), len(list(met(""))))

    def test_each_fault_is_named(self):
        def line(kind, number=None):
            start = f"tour,{kind}," + ("" if number is None else f"{number},")
            return next(row for row in self.log.splitlines() if row.startswith(start))

        def thing(name):
            return line("thing", next(i for i, (row, _) in enumerate(self.route.things) if row["name"] == name))

        def changed(row, place, value):
            parts = row.split(",")
            parts[place] = str(value)
            return ",".join(parts)

        first, last = self.route.found(self.route.marks[0]), len(self.route.stops) - 1
        for old, new, complaint in (
                (line("branch"), "tour,branch,1,0,30,10", "The branch opened"),
                (line("coin"), "tour,coin,0", "The optional plugin gives coin its weight"),
                (line("in"), changed(line("in"), 2, 0), "The door leads in"),
                (line("in"), "", "The door leads in"),
                (line("out"), changed(line("out"), 3, 24600), "The door leads out"),
                (line("gate"), "tour,gate,0,3", "The strongroom shuts and locks itself"),
                (line("gate"), "tour,gate,1,1", "The strongroom shuts and locks itself"),
                (line("stop", 4), changed(line("stop", 4), 5, -4000), "The camera stood at all"),
                (line("stop", 9), "", "The camera stood at all"),
                (thing("GableSign"), changed(thing("GableSign"), 3, 0), "All "),
                (thing("GableSign"), changed(thing("GableSign"), 4, 1), "All "),
                (thing("StreetDoor"), changed(changed(thing("StreetDoor"), 3, 1), 4, 0), "All "),  # In the arch
                (thing("MineDoor"), changed(thing("MineDoor"), 5, 0), "All "),
                (thing("BankSign"), changed(changed(thing("BankSign"), 3, 1), 4, 0), "All "),  # Of the first release
                (thing("Stack1"), changed(changed(thing("Stack1"), 3, 0), 4, 0), "All "),
                (thing("PitBox"), "", "All "),
                (line("door", 0), "tour,door,0,1", "The street door is open by day"),
                (line("door", last), f"tour,door,{last},0", "The street door is open by day"),
                (line("known", 0), "tour,known,0,1,1,0,0", "Nobody knows Gildergate Bank before"),
                (line("known", first + 1), f"tour,known,{first + 1},1,0,0,0", "From there on Gildergate Bank is on"),
                (line("done"), "", "The tour reached its end")):
            with self.subTest(complaint, new=new):
                failed = self.failed(self.log.replace(old, new))
                self.assertEqual(len(failed), 1, failed)
                self.assertTrue(failed[0].startswith(complaint), failed)
        shown = self.log.replace(thing("Stack1"), changed(changed(thing("Stack1"), 3, 1), 4, 0))
        self.assertEqual(self.failed(shown), [])  # Of the stock on show, as much as there is


@unittest.skipUnless(creation_kit(), "needs the Creation Kit's compiler and script sources")
class RehearsalTests(unittest.TestCase):
    def test_the_walk_through_the_finished_mod(self):
        failed, log, game = play("tour")
        self.assertEqual(failed, [])
        self.assertEqual(log.count("|picture|"), len(Route().stops) + 1)
        # Nothing else asks for an answer on the way, because nobody would give it
        self.assertEqual([row.message.name for row in game.shown], ["SICounterText"])
        self.assertEqual(game.find("Survival_PlayerHasBeenPrompted").value, 1)

    def test_each_page_that_it_can_open_at_its_end_is_one(self):
        made, rows = world(), Route().rows
        game = made.game
        game.settle()
        for name in tour.PAGES:
            with self.subTest(name):
                seen = len(game.shown)
                game.choices.append({"AccountBook": 7, "OrderBook": 6}.get(name, 0))  # Leave
                made.forms[NAME.lower(), int(rows[name]["id"], 16)].Activate(game, game.player)
                game.settle()
                self.assertEqual(len(game.shown), seen + 1)

    def test_a_broken_build_is_noticed(self):
        def further(data):
            return struct.pack("<f", struct.unpack_from("<f", data)[0] + 500) + data[4:]

        for title, change, complaint in (
                ("the sign hangs elsewhere", altered(0x1650, b"DATA", further), "All "),
                ("the street door leads into a wall",
                 altered(0x01A6F6, b"XTEL", lambda data: data[:4] + further(data[4:])), "The door leads in"),
                ("the gate stays open", without(0x1627, b"VMAD"), "The strongroom shuts and locks"),
                ("nobody finds the mine", altered(0xE38, b"XRDS", lambda data: struct.pack("<f", 100)),
                 "From there on Stillhammer Mine is on the map")):
            with self.subTest(title):
                failed, *_ = play("tour", change)
                self.assertTrue(failed and failed[0].startswith(complaint), failed)


if __name__ == "__main__":
    unittest.main()
