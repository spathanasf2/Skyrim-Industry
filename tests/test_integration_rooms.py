"""Rooms that are lived in or boarded up: their plan, their records, and what SIRooms.psc does with them.

The last ones play in the simulated game, also with saves of all earlier releases. Those need the packages that are kept
outside the repository."""

from fractions import Fraction
import functools
from pathlib import Path
import re
import struct
import sys
import unittest
from unittest.mock import patch

from integration import assembly, branch_plugin, esp, land, rehearse, rooms
from integration.branch_plugin import NAME, SCRIPTS
from integration.fake_forms import GlobalVariable
from integration.session_rooms import FEW, FULL, PLAN, TOWNS, at_most, boarded
from tests import test_integration_house as earlier
from tests.test_integration_compile import creation_kit
from tests.whole_mod import rewritten


FABRIC = Path(__file__).resolve().parents[1] / "fabric"
USUAL = [land.USUAL_HOMES[town] for town in TOWNS]
RUINED = 23, 36  # The middle of twelve lands in three years each, if somebody robs ten tills of each town every week
NUMBERS = range(0x1C00, 0x1D00)
HOMES = [land.SIGN(land.TOWNS[town], land.HOMES) for town in TOWNS]
MARKET = "stock 01A270", (24849.0, -6100.0, -3138.0)  # Seen from the top of the stairs, where it lies to the south
SOUTH, NORTH = 180.0, 0.0


def with_rooms(data, assemble=assembly.assemble):
    """The mod with its rooms. Until assembly.py knows them they join it here, with two numbers in place of the land."""
    builder = assemble(data)
    if "SIRoomsQuest" not in builder.plan:
        found = branch_plugin.stock(data, assembly.plan("site.json"), rooms.WANTED)
        builder.stock.update({name: found[name] for name in rooms.WANTED})
        builder.learn([{"name": name, "cell": f"{number:06X}"} for name, (number, _) in rooms.WANTED.items()])
        rooms.Rooms(builder, assembly.plan("rooms.json")).add()
    for town, number, usual in zip(TOWNS, HOMES, USUAL):
        if builder.plugin.own(number) not in builder.plugin.records:
            builder.figure(land.NAMED(town, "Homes"), f"{number:X}", usual, "l")
    return builder


@functools.lru_cache(maxsize=1)
def whole():
    with patch.object(assembly, "assemble", with_rooms):
        return assembly.build(creation_kit() / "Data", rehearse.compiled(tuple({*SCRIPTS, *rooms.SCRIPTS})))


def world(**options):
    """The finished mod in a simulated game, before the first script has run."""
    return rehearse.world(whole(), rehearse.compiled(tuple({*SCRIPTS, *rooms.SCRIPTS})),
                          creation_kit() / "Data" / "Skyrim.esm", **{"clamp": True, **options})


class PlanTests(unittest.TestCase):
    def test_each_town_has_twelve_rooms_and_every_thing_a_number_of_its_own(self):
        numbers = [*rooms.IDS.values(), *(int(row["id"], 16) for row in assembly.plan("rooms.json")["models"])]
        for town in TOWNS:
            self.assertEqual(len(PLAN[town]), 12)
            numbers += [int(row["id"], 16) for _, rows in PLAN[town] for row in rows]
        self.assertEqual(len(set(numbers)), len(numbers))
        self.assertEqual([f"{number:X}" for number in numbers if number not in NUMBERS], [])

    def test_a_town_as_usual_has_one_or_two_empty_rooms_and_only_a_ruined_one_has_twelve(self):
        for few, usual, ruined in zip(FEW, USUAL, RUINED):
            self.assertIn(sum(usual <= limit for limit in few), (1, 2))
            self.assertLessEqual({before - after for before, after in zip(few, few[1:])}, {2, 3})
            self.assertGreaterEqual(sum(ruined <= limit for limit in few), 10)
            self.assertLess(few[-1], usual * 2 // 3)

    def test_ground_floors_stay_out(self):
        """In the running game pale boards under a street lamp looked like lit windows there."""
        riften = [row for few, rows in PLAN["Riften"] for row in rows if "Boards" in row["name"]]
        self.assertGreater(min(row["at"][2] for row in riften), 11500)  # The street lies at 11136

    def test_a_room_that_lacks_something_is_refused(self):
        row = assembly.plan("rooms.json")["Riften"][0]
        for change in ({"boards": None}, {"lamp": None}, {"few": None}, {"curtain": []}):
            broken = {key: value for key, value in {**row, **change}.items() if value is not None}
            with self.subTest(change), self.assertRaisesRegex(ValueError, "BolliUpper needs"):
                rooms.Rooms.room(broken)

    def test_the_street_changes_within_three_months(self):
        """Twenty games begin with the same land, each with a luck of its own. In at least half of them the number of
        boarded rooms changes within ninety days, in both towns."""
        sys.path.insert(0, str(FABRIC))
        self.addCleanup(sys.path.remove, str(FABRIC))
        import model  # noqa: PLC0415
        import start_values  # noqa: PLC0415

        self.assertEqual([model.BEDS[land.TOWNS[town]] for town in TOWNS], FULL)
        start, moved = start_values.start(), [0, 0]
        for luck in range(1, 21):
            life, seen = start_values.moved(start, 42, 7919 * luck), [set(), set()]
            shut = [[False] * len(few) for few in FEW]
            for _ in range(90):
                life.day()
                for i, town in enumerate(TOWNS):
                    homes = life.sign[model.SIGNS * land.TOWNS[town] + land.HOMES]
                    shut[i] = [homes <= few + (was and homes < FULL[i]) for was, few in zip(shut[i], FEW[i])]
                    seen[i].add(sum(shut[i]))
            moved = [count + (len(numbers) > 1) for count, numbers in zip(moved, seen)]
        self.assertGreaterEqual(min(moved), 10, moved)


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {row.id: row for row in esp.load(whole()[NAME]).records}
        cls.ours = {number & 0xFFFFFF: row for number, row in cls.rows.items() if number >> 24}

    def test_everything_follows_the_mark_of_its_room(self):
        for _, rows in (room for town in TOWNS for room in PLAN[town]):
            mark, *things = (self.ours[int(row["id"], 16)] for row in rows)
            self.assertEqual(mark.number(b"NAME"), 0x3B)
            self.assertFalse(mark.flags & esp.DISABLED_FLAG)  # So all rooms are lived in at first
            for row, thing in zip(rows[1:], things):
                with self.subTest(row["name"]):
                    self.assertEqual(struct.unpack("<II", thing.first(b"XESP")), (
                        mark.id, int("Boards" in row["name"])))
                    self.assertTrue(thing.flags & esp.PERSISTENT_FLAG)
                    self.assertEqual(thing.first(b"XEMI"), struct.pack("<I", 0x08277B) if re.search(
                        "Glow|Lamp", row["name"]) else None)

    def test_each_town_has_its_things_in_its_own_streets(self):
        for town, cell in zip(TOWNS, (0x01A270, 0x016BE0)):
            for _, rows in PLAN[town]:
                self.assertEqual({dict(self.ours[int(row["id"], 16)].groups)[esp.CELL] for row in rows}, {cell})

    def test_no_stock_house_is_changed(self):
        """Riften's world and the cell of its lasting things only hold what is ours."""
        for number in (0x016BB4, 0x016BE0):
            self.assertTrue(self.rows[number].flags & esp.PARTIAL)
        self.assertEqual([row for row in self.rows.values() if not row.id >> 24 and row.kind in esp.PLACED
                          and dict(row.groups)[esp.CELL] == 0x016BE0], [])

    def test_the_script_reads_the_numbers_of_the_land(self):
        quest = self.ours[rooms.IDS["SIRoomsQuest"]]
        given = esp.read_scripts(quest.kind, quest.first(b"VMAD")).scripts[0].properties
        self.assertEqual([number & 0xFFFFFF for number in given["Homes"]], HOMES)
        self.assertEqual((given["First"], given["Few"]), ([0, 12, 24], sum(FEW, [])))


class Street:
    """A game in which a test counts the homes in place of the land."""

    def __init__(self, game):
        self.game = game
        self.quest = game.find("SIRoomsQuest")
        self.homes = [game.add(GlobalVariable(f"TestHomes{town}", 0.0), file=None) for town in TOWNS]
        game.fill(self.quest, "SIRooms", Homes=self.homes)

    def stand(self, cell, place, heading=SOUTH):
        self.game.player.arrive(self.game, self.game.find(cell), place)
        self.game.player.heading = heading

    def tell(self, *homes, seconds=1):
        """What the land does in the evening."""
        for number, value in zip(self.homes, homes):
            number.value = float(value)
        self.game.call(self.quest, "News")
        self.wait(seconds)

    def wait(self, seconds):
        self.game.play(Fraction(seconds, 180))  # Hours, of which twenty go by in one

    def rooms(self, town):
        """For each room whether it is boarded up. Its things have to agree about that."""
        found = []
        for _, rows in PLAN[TOWNS[town]]:
            mark, *things = (self.game.find(f"REFR {int(row['id'], 16):06X}") for row in rows)
            seen = {thing.disabled != ("Boards" in row["name"]) for row, thing in zip(rows[1:], things)}
            if seen != {mark.disabled}:
                raise AssertionError(f"{rows[0]['name']} is boarded up and lived in")
            found.append(mark.disabled)
        return found

    def shut(self):
        return [sum(self.rooms(town)) for town in range(len(TOWNS))]


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class ScriptTests(unittest.TestCase):
    def setUp(self):
        self.street = Street(world().game)
        self.street.stand("SIBackOffice", (0.0, 0.0, 0.0))

    def test_all_rooms_are_lived_in_until_the_land_tells_something(self):
        self.assertEqual(self.street.shut(), [0, 0])
        self.street.tell(0, 0)
        self.assertEqual(self.street.shut(), [0, 0])

    def test_rooms_empty_one_after_the_other_and_fill_two_homes_later(self):
        for homes in (*range(68, 10, -1), *range(10, 69)):
            before = self.street.shut()
            self.street.tell(homes, homes)
            now = self.street.shut()
            for town in (0, 1):
                least, most = boarded(town, homes), at_most(town, homes)
                self.assertEqual(now[town], min(max(before[town], least), most), homes)
                self.assertEqual(self.street.rooms(town), sorted(self.street.rooms(town), reverse=True))
        self.assertEqual(self.street.shut(), [0, 0])

    def test_one_family_that_comes_and_goes_moves_no_board(self):
        limit = FEW[0][3]
        self.street.tell(limit, 66)
        shut = self.street.shut()
        self.street.tell(limit + 1, 66)
        self.assertEqual(self.street.shut(), shut)
        self.street.tell(limit + 2, 66)
        self.assertEqual(self.street.shut(), [shut[0] - 1, 0])

    def test_nothing_changes_before_the_eyes_of_the_player(self):
        self.street.stand(*MARKET)
        self.street.tell(FEW[0][-1], FEW[1][-1])
        shut = self.street.shut()
        self.assertTrue(0 < shut[0] < 12 and shut[1] == 12, shut)  # Behind him, and in the town where nobody is
        self.street.wait(20)
        self.assertEqual(self.street.shut(), shut)
        self.street.game.player.heading = NORTH
        self.street.wait(16)  # Nobody tells them to look again
        self.assertEqual(self.street.shut(), [12, 12])
        self.street.tell(50, 66)  # The other way it is the same
        self.assertTrue(0 < self.street.shut()[0] < 12 and self.street.shut()[1] == 0)
        self.street.game.player.heading = SOUTH
        self.street.wait(16)
        self.assertEqual(self.street.shut(), [0, 0])

    def test_a_script_that_looks_nowhere_is_noticed(self):
        """The planted fault. Everything counts as behind the player, so the boards appear before their eyes."""
        with rewritten(lambda scripts: scripts["SIRooms"].states[""]["behind"], -0.17, 9.0):
            street = Street(world().game)
        street.stand(*MARKET)
        street.tell(FEW[0][-1], FEW[1][-1])
        self.assertEqual(street.shut(), [12, 12])

    def test_only_what_is_loaded_can_be_in_sight(self):
        """From before the palace one looks at the whole town, but the houses at the gate are too far away."""
        self.street.stand("stock 01A270", (22500.0, 1500.0, -2000.0))
        self.street.tell(FEW[0][-1], 66)
        self.assertEqual(self.street.rooms(0), [rows[0]["at"][1] < -8192 for _, rows in PLAN["Whiterun"]])

    def test_it_costs_the_clock_nothing(self):
        """News() is over at once, whatever has to be done."""
        before = self.street.game.clocks["real"]
        self.street.homes[0].value = 1.0
        self.street.game.call(self.street.quest, "News")
        self.assertLess(self.street.game.clocks["real"] - before, 0.01)
        self.assertEqual(self.street.shut(), [0, 0])

    def test_somebody_with_another_town_can_take_the_boards_away(self):
        self.street.tell(FEW[0][-1], FEW[1][-1])
        self.street.game.find("SIRoomsBoards").value = 0.0
        self.street.tell(FEW[0][-1], FEW[1][-1])
        self.assertEqual(self.street.shut(), [0, 0])

    def test_boards_outlive_save_and_load(self):
        self.street.tell(FEW[0][5], FEW[1][5])
        self.street.game = self.street.game.load()
        self.street.game.settle()
        self.assertEqual(self.street.shut(), [6, 6])


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class EarlierSaveTests(unittest.TestCase):
    def test_saves_of_all_releases_get_the_rooms_and_lose_nothing(self):
        """The same save goes on with the rooms and without them. The books of the town agree to the last figure."""
        packages = [name for name in ("town-1", "town-2", "town-3") if earlier.package(name)]
        if not packages:
            self.skipTest("no earlier release is kept in .local/releases")
        for release in packages:
            books = []
            for new in (world, earlier.world):
                with patch.object(earlier, "world", new):
                    save = earlier.Save(release, hours=26)
                if new is world:
                    street = Street(save.game)
                    street.stand("SIBackOffice", (0.0, 0.0, 0.0))
                    street.tell(FEW[0][5], FEW[1][-1])
                books.append((save.books(), save.held(save.thing("VaultBox")), save.held(save.game.player)))
                if new is world:
                    with self.subTest(release):
                        self.assertEqual(street.shut(), [6, 12])
            with self.subTest(release, what="books"):
                self.assertEqual(books[0], books[1])


if __name__ == "__main__":
    unittest.main()
