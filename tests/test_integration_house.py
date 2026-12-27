"""The bank in Severio Pelagia's house: what changes in the game for it, and how an older save moves in.

The first tests read the finished plugin. The others play saves of both earlier releases with today's files, in the
simulated game. They need the packages of those releases, which are kept outside the repository."""

import functools
import json
import math
import random
import struct
import unittest
from unittest.mock import patch

from integration import assembly, esp, house, law, rehearse, releases, takeover
from integration.branch_plugin import NAME, TEXTS
from integration.fake_game import ObjectReference
from integration.fake_people import Actor
from integration.fake_talk import speak_to
from integration.session_heist import BEDROOM
from integration.vm import Array, Thing, native
from tests.test_integration_compile import creation_kit
from tests.whole_mod import finished, floor, world


PLAN = assembly.plan("house.json")
FOLK = {row["name"]: row["at"] for row in assembly.plan("people.json")["markers"]}
ROWS = {row["name"]: row for name in ("switches", "inside", "street", "farm") for row in PLAN[name]}
ROOM, OLD_ROOM, FARM, STREETS, OFFICE = ("stock 036ED5", "SIWhiterunBranch", "stock 0161EE", "stock 01A270",
                                         "SIBackOffice")
STAFF = {"Solveig": 0xB0A, "Sigga": 0xC82, "Skarde": 0xC81, "Brokk": 0xC83, "Ketil": 0xC87, "Deputy": 0xD13}
SEVERIO, SHELL, RUIN, FRONT_DOOR = "stock 02C927", "stock 028E18", "stock 0FC8A8", "stock 01A6F6"
FARM_DOOR = 0x0164EC  # Inside the farmhouse
KEY = f"stock {house.FARM_KEY}"
MOMENT = 0.05  # Hours, which are three minutes. Everybody has settled by then


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RecordTests(unittest.TestCase):
    """What of the stock game changes. test_integration_assembly has the whole list."""

    @classmethod
    def setUpClass(cls):
        cls.rows = {row.id: row for row in esp.load(finished()[NAME]).records}
        cls.names = {row.name: row for row in cls.rows.values() if row.name}

    def own(self, name):
        return 0x01000000 | int(ROWS[name]["id"], 16)

    def follows(self, digits):
        return struct.unpack("<II", self.rows[int(digits, 16)].first(b"XESP"))

    def test_the_room_belongs_to_the_bank_and_is_open(self):
        room = self.rows[0x036ED5]
        self.assertEqual((room.first(b"FULL"), room.first(b"DATA")), (b"Gildergate Bank\0", b"\xa1\0"))
        self.assertEqual(room.number(b"XOWN"), self.names["SIBankers"].id)
        self.assertIsNone(room.first(b"XILL"))  # Severio's friends had a right to be there
        self.assertEqual(room.number(b"XEZN"), 0x0F90B1)  # Never empties itself, so a picked lock has to be shut again
        place = self.rows[0x08B5EB]
        self.assertEqual((place.first(b"FULL"), place.first(b"KWDA")), (b"Gildergate Bank\0", None))

    def test_old_furniture_is_gone_and_its_boxes_can_be_emptied(self):
        gone = self.own("MovedIn"), 1  # The second number turns it round
        for digits in (*PLAN["gone"], *PLAN["left behind"], "036EEF"):
            self.assertEqual(self.follows(digits), gone, digits)
        self.assertIn("0C8396", PLAN["gone"])  # The door of Solveig's room. She got stuck behind its open wings
        for digits in PLAN["left behind"]:  # Else no script could name them
            self.assertTrue(self.rows[int(digits, 16)].flags & esp.PERSISTENT_FLAG, digits)
        self.assertEqual(self.rows[0x036EF0].number(b"XOWN"), self.names["SIBankers"].id)  # Solveig's bed

    def test_no_battle_burns_the_house(self):
        """The stock quest of the battle switches two marks. House, door and ruin have one of their own now."""
        for digits in PLAN["stands"]:
            self.assertEqual(self.follows(digits), (self.own("Stands"), 0), digits)
        for digits in PLAN["ruin"]:
            self.assertEqual(self.follows(digits), (self.own("Stands"), 1), digits)
        for name in ("MovedIn", "Stands"):
            self.assertFalse(self.rows[self.own(name)].flags & esp.DISABLED_FLAG)

    def test_the_door_has_a_lock_of_its_own(self):
        """A save remembers the lock of the old one, with a key that nobody of the bank has."""
        inner, front = self.rows[self.own("HouseDoor")], self.rows[0x01A6F6]
        self.assertEqual((inner.first(b"XTEL")[:4], front.first(b"XTEL")[:4]), (
            struct.pack("<I", front.id), struct.pack("<I", inner.id)))
        self.assertEqual(struct.unpack("<B3xI", inner.first(b"XLOC")[:8]), (50, self.names["SIBranchKey"].id))
        old = self.rows[0x01000904]  # Whoever is left in the first rooms comes out before the house
        self.assertEqual((old.first(b"XTEL")[:4], old.first(b"XLOC")), (struct.pack("<I", front.id), None))

    def test_severio_has_a_day_at_his_farm_and_brings_nothing_but_a_chest(self):
        """With a bed of his own there the running game ended twice, as soon as somebody saw him lie in it."""
        quest = self.names["SIHouseQuest"]
        self.assertEqual([data for tag, data in quest.fields if tag == b"ALFR"], [struct.pack("<I", 0x02C927)])
        days = [int.from_bytes(data, "little") for tag, data in quest.fields if tag == b"ALPC"]
        self.assertEqual(days, [0x0FE2A9, 0x02C92D, 0x02C92A])  # The game's own packages
        there = {row.id for row in self.rows.values() if (6, 0x0161EE) in row.groups}
        self.assertEqual(there, {0x02C927, self.own("FarmSpot"), self.own("FarmChest")})
        self.assertEqual((self.rows[self.own("FarmChest")].number(b"XOWN")), 0x02C925)

    def test_severio_gets_the_key_that_fits_his_new_door(self):
        """The farmhouse is always locked, and in the stock game only Nimriel can open it."""
        stock, _, _ = rehearse.stock(creation_kit() / "Data" / "Skyrim.esm", {FARM_DOOR})
        door, = (row for row in stock.records if row.id == FARM_DOOR)
        self.assertEqual(f"{int.from_bytes(door.first(b'XLOC')[4:8], 'little'):06X}", house.FARM_KEY)

    def test_solveig_sleeps_within_reach_of_a_bed_that_is_hers(self):
        """In the experiment she stood still at the door of her room. The place to sleep reached through the wall."""
        package = next(row for row in assembly.plan("people.json")["packages"] if row["name"] == "SIPackSleep")
        _, mark, reach = package["values"]["place"]
        bed = struct.unpack_from("<3f", self.rows[0x036EF0].first(b"DATA"))
        self.assertLess(math.dist(FOLK[mark], bed), reach)
        self.assertGreater(math.dist(FOLK[mark], FOLK["ClerkSpot"]), reach)

    def test_her_place_at_the_counter_is_only_behind_it(self):
        """With a part of her own room in it she would be at work already when she gets up."""
        package = next(row for row in assembly.plan("people.json")["packages"] if row["name"] == "SIPackCounter")
        _, mark, reach = package["values"]["place"]
        east, north, _ = FOLK[mark]
        place = [(x, y) for x in range(-680, 0, 6) for y in range(180, 620, 6)
                 if floor(x, y) is not None and math.dist((x, y), (east, north)) < reach]
        self.assertGreater(len(place), 100)
        self.assertEqual([at for at in place if at[0] < BEDROOM or at[1] < ROWS["CounterW1"]["at"][1]], [])

    def test_everything_that_a_save_keeps_has_a_mark(self):
        quest = next(iter(esp.read_scripts(b"QUST", self.names["SIHouseQuest"].first(b"VMAD")).scripts))
        marks = quest.properties["Kept"]
        things = [next(iter(esp.read_scripts(b"REFR", self.rows[mark].first(b"VMAD")).scripts)).properties["Thing"]
                  for mark in marks]
        self.assertEqual({f"{thing & 0xFFFFFF:X}" for thing in things},
                         {"908", "909", "C67", "C6C", "E37", "F55", "F56"})
        for mark, thing in zip(marks, things):
            self.assertEqual(self.rows[mark].first(b"DATA"), self.rows[thing].first(b"DATA"))
            self.assertEqual(self.rows[mark].groups[-2:], self.rows[thing].groups[-2:])


def package(name):
    """The package of an earlier release, or None if nobody has kept it."""
    path = releases.packages().get(name)
    return path and path.parent


@functools.lru_cache(maxsize=4)
def lived(name, hours):
    """An older release after so many hours, which begin at eight in the morning. Take a copy of the game."""
    old = takeover.world_of(*takeover.release(package(name), heavy=False),
                            skyrim=creation_kit() / "Data" / "Skyrim.esm", clamp=True)
    old.game.settle()
    old.game.play(hours)
    return old


class Save:
    """A save of an older release on its way into the house. before changes the old game, and between what the save
    remembers of the stock game before any script of today has run."""

    def __init__(self, release="town-2", hours=2, before=lambda save: None, between=lambda save: None):
        self.old, self.release = lived(release, hours), release
        self.game = self.old.game.save()
        before(self)
        self.kept = self.game.save()
        self.game = takeover.take_over(self.old, self.kept, world())
        between(self)
        self.game = self.game.load()
        self.game.settle()
        self.game.play(MOMENT)

    def thing(self, name):
        number = f"{int(ROWS[name]['id'], 16):06X}" if name in ROWS else name
        return next(thing for key, thing in self.game.names.items() if key == number or key.endswith(f" {number}"))

    def person(self, name):
        return self.game.find(f"ACHR {STAFF[name]:06X}")

    def script(self, quest, name):
        return self.game.instance(self.game.find(quest), name)

    @property
    def repairs(self):
        return self.script("SIHouseQuest", "SIHouse")["Repairs"]

    def go(self, thing):
        """The player goes there, on whatever way."""
        self.game.player.arrive(self.game, thing.cell, thing.position)
        self.game.settle()

    def held(self, thing):
        return thing.items.get(self.game.gold, 0)

    def books(self):
        """Every figure of the town, after a count of all its boxes."""
        self.game.call(takeover.branch_of(self.game), "Refresh")
        self.game.audit()
        no_figures = "::people_var", "turn"  # Four people, and how many have asked so far
        return {name: value for name, value in takeover.books(self.game).items() if name not in no_figures}

    def differences(self):
        """Whatever is not as in a new game: where things are and which way they look, whether one can see them and use
        them without asking a script, and what a script property names. People have ways of their own."""
        new, found = world().game, []
        new.settle()

        def words(value):
            if isinstance(value, Array):
                return found if any(found := list(map(words, value))) else None
            return value.name if isinstance(value, Thing) else None  # Figures may differ, and whole rows of them

        for name, wanted in new.names.items():
            there = self.game.names.get(name)
            if isinstance(wanted, ObjectReference) and not hasattr(wanted, "live") and wanted is not new.player:
                if there.cell is None or wanted.cell is None:
                    continue
                turned = abs(math.sin(math.radians(there.heading - wanted.heading) / 2)) > 0.01
                states = [(one.cell.name, one.disabled, one.blocked) for one in (there, wanted)]
                if states[0] != states[1] or turned or math.dist(there.position, wanted.position) > 1:
                    found.append(name)
            for script, row in wanted.scripts.items():
                for key, value in row.values.items():
                    if key[1].startswith("::") and words(value) != words(there.scripts[script].values[key]):
                        found.append(f"{name}: {key[1]}")
        return found


# The sheet in the arch and its torch are only there for those who have known the bank there. SIShelf and SICrew show
# and hide the rest
MAY_DIFFER = (*(f"REFR 00{ROWS[name]['id']}" for name in ("MovedSheet", "MovedPage", "MovedTorch", "MovedLight")),
              "REFR 00099", "REFR 0009A", "REFR 0009B", "REFR 0009C", "REFR 00113",
              # What is seen of the land. Every game has a luck of its own
              "REFR 001C", "SIShopsQuest: ::landiron_var")


def unexpected(differences):
    return [name for name in differences if not name.startswith(MAY_DIFFER)]


@unittest.skipUnless(creation_kit() and package("town-2"), "needs the Creation Kit and the package of release 2")
class MoveTests(unittest.TestCase):
    """Saves of the second release."""

    def test_everything_is_where_a_new_game_has_it(self):
        save = Save(hours=26)
        self.assertEqual(save.repairs, 1 + 32)
        # The game turns a thing only where somebody is. So strongbox, book and three marks wait until he comes near
        self.assertEqual(unexpected(save.differences()), [
            "REFR 000908", "REFR 000909", "REFR 000C67", "REFR 000C6C", "REFR 000E37"])
        for place in (save.game.find(FRONT_DOOR), save.thing("HouseDoor")):
            save.go(place)
            save.game.play(MOMENT)
        self.assertEqual(unexpected(save.differences()), [])
        for name in ("MovedSheet", "MovedPage", "MovedTorch", "MovedLight"):  # Only for those who knew the old door
            self.assertFalse(save.thing(name).disabled, name)
            self.assertTrue(world().game.find(f"REFR 00{ROWS[name]['id']}").disabled, name)

    def test_nothing_happens_twice(self):
        save = Save()
        save.game = save.game.load()
        save.game.play(1)
        self.assertEqual(save.repairs, 1 + 32)

    def test_a_new_game_has_nothing_to_repair_but_where_severio_is(self):
        game = world().game
        game.play(1)
        self.assertEqual(game.instance(game.find("SIHouseQuest"), "SIHouse")["Repairs"], 32)

    def test_people_who_were_in_the_old_rooms_go_to_their_places(self):
        for hours, there in ((2, {"Solveig", "Sigga", "Skarde"}), (11, {"Solveig", "Sigga", "Skarde", "Ketil"}),
                             (18, {"Solveig", "Skarde"})):  # At ten, at seven in the evening, at two at night
            save = Save(hours=hours)
            with self.subTest(hours):
                known = {name for name in STAFF if name != "Deputy"
                         and save.kept.find(f"ACHR {STAFF[name]:06X}").cell.name == OLD_ROOM}
                self.assertEqual(known, there)
                self.assertEqual({name for name in STAFF if save.person(name).cell.name == ROOM}, there | {"Deputy"})
                self.assertFalse([name for name in STAFF if save.person(name).cell.name == OLD_ROOM])
        save.game.play(1)
        self.assertLess(math.dist(save.person("Solveig").position, FOLK["BedSpot"]), 160)
        self.assertEqual(save.person("Solveig").GetSleepState(save.game), 3)

    def test_whoever_saved_in_the_old_rooms_stands_before_the_house(self):
        """Whatever he was doing there. He keeps his loot and his bounty, and the bank misses what it has missed."""
        def robs(save):
            save.go(save.game.find("REFR 000D20"))
            save.game.find("REFR 000D20").locked = False
            save.game.rob(save.game.find("REFR 000908"))
            save.game.play(MOMENT / 10)

        for hours in (2, 17):  # Before the eyes of three people, and at one at night
            save = Save(hours=hours, before=robs)
            with self.subTest(hours):
                player = save.game.player
                self.assertEqual(save.repairs, 1 + 2 + 32)
                self.assertEqual((player.cell.name, save.held(save.thing("VaultBox"))), (STREETS, 0))
                self.assertLess(math.dist(player.position, ROWS["BankMark"]["at"]), 1)
                watch = save.script("SIWatchQuest", "SIWatch")
                self.assertEqual(watch["lost"][0], save.held(player))
                self.assertGreater(save.held(player), 1000)
                self.assertEqual((watch["Bank"].name, watch["BankDoor"], watch["Gate"]), (
                    ROOM, save.thing("HouseDoor"), save.thing("CageGate")))
                self.assertEqual([save.thing(name).locked for name in ("CageGate", "WayDown", "WayUp")], [True] * 3)

    def test_the_strongbox_of_an_older_save_is_a_plain_box_in_the_cellar(self):
        """Nothing stands between it and somebody who is down there. Its coin is what it was."""
        for hours in (2, 17):
            save = Save(hours=hours)
            box = save.thing("VaultBox")
            with self.subTest(hours):
                self.assertEqual((box.cell.name, box.position, box.blocked), (ROOM, (126.0, -72.0, -2943.0), False))
                self.assertEqual(save.held(box), save.kept.find("REFR 000908").items[save.kept.gold])
                save.go(save.thing("CageTable"))
                box.Activate(save.game, save.game.player)
                self.assertTrue(save.game.in_menu())

    def test_whoever_saved_where_something_new_stands_is_led_away(self):
        """By day he stands at the counter, and by night in the street, because the bank is closed. He was where the
        trapdoor is now, inside a counter, or in the middle of the hall."""
        for hours, cell, spot in ((2, ROOM, FOLK["VisitorSpot"]), (17, STREETS, ROWS["BankMark"]["at"])):
            for place in (ROWS["WayDown"]["at"], ROWS["CounterW1"]["at"], (0, 0, 68)):
                def between(save):
                    save.game.player.cell, save.game.player.position = save.game.find(ROOM), tuple(map(float, place))

                save = Save(hours=hours, between=between)
                with self.subTest(hours, place=place):
                    self.assertEqual(save.repairs, 1 + 4 + 32)
                    self.assertEqual(save.game.player.cell.name, cell)
                    self.assertLess(math.dist(save.game.player.position, spot), 1)
                    self.assertEqual([save.thing(name).locked for name in ("CageGate", "WayDown", "WayUp")], [True] * 3)

    def test_a_customer_from_the_old_rooms_does_not_stand_inside_the_player(self):
        """Ketil has brought the coin when the player saves in Severio's house."""
        def between(save):
            save.game.player.cell, save.game.player.position = save.game.find(ROOM), (0.0, 0.0, 68.0)

        save = Save(hours=11, between=between)
        self.assertEqual((save.kept.find("ACHR 000C87").cell.name, save.repairs), (OLD_ROOM, 1 + 4 + 32))
        ketil, player = save.person("Ketil"), save.game.player
        self.assertEqual((ketil.cell.name, player.cell.name), (ROOM, ROOM))
        self.assertGreater(math.dist(ketil.position, player.position), 40)

    def test_severio_does_not_stay_behind_in_the_bank(self):
        """Both are in his house when the player saves. A room stays loaded for a while after the player has left it, as
        the game has shown. At night the bank is locked, and by day Severio walks out through the door."""
        def between(save):
            save.game.player.cell, save.game.player.position = save.game.find(ROOM), (-100.0, 0.0, 34.0)
            him = save.game.find(SEVERIO)
            him.cell, him.position = save.game.find(ROOM), (-573.0, 204.0, 68.0)

        def stays_loaded(self, game) -> "Bool":
            return True

        with patch.object(Actor, "Is3DLoaded", native(stays_loaded)):
            for hours, repairs in ((17, 1 + 4 + 32), (2, 1 + 4)):
                save = Save(hours=hours, between=between)
                with self.subTest(hours):
                    self.assertEqual(save.repairs, repairs)
                    save.game.play(1)
                    him = save.game.find(SEVERIO)
                    self.assertNotEqual(him.cell.name, ROOM)
                    self.assertEqual({key.name: count for key, count in him.items.items()}, {KEY: 1})

    def test_a_visitor_somewhere_else_stays_there(self):
        save = Save(before=lambda save: save.go(save.game.find("REFR 000983")))
        self.assertEqual(save.repairs, 1 + 32)
        self.assertEqual(save.game.player.position, save.kept.player.position)

    def test_the_dead_stay_behind_and_their_successor_comes_along(self):
        def kills(save):
            for name in ("Skarde", "Solveig"):
                save.person(name).Kill(save.game, save.game.player)

        save = Save(hours=2, before=kills)
        self.assertEqual({save.person(name).cell.name for name in ("Skarde", "Solveig")}, {OLD_ROOM})
        for _ in range(3):  # One watchman after the other, each at his place in the house
            save.game.wait(12)
            save.game.play(MOMENT)
            deputy = save.person("Deputy")
            self.assertEqual((deputy.dead, deputy.disabled, deputy.cell.name), (False, False, ROOM))
            self.assertLess(math.dist(deputy.position, law.POST[0]), 6)
            deputy.Kill(save.game, save.game.player)

    def test_the_bank_keeps_its_hours_in_the_house(self):
        save = Save(hours=2)
        for clock, closed in ((13, False), (21, True), (7.5, True), (8.2, False)):
            save.game.wait((clock - float(save.game.clocks["game"])) % 24)
            save.game.play(MOMENT)
            door, street = save.thing("HouseDoor"), save.game.find(FRONT_DOOR)
            self.assertEqual((door.locked, street.locked, door.cell.public), (closed, closed, not closed), clock)

    def test_what_lay_in_severios_cupboard_is_at_his_farm(self):
        bones = 7

        def between(save):
            save.game.move(save.game.gold, bones, None, save.game.find(f"stock {PLAN['left behind'][0]}"))

        save = Save(between=between)
        self.assertEqual(save.held(save.thing("FarmChest")), bones)
        self.assertEqual(save.game.find(SEVERIO).cell.name, FARM)

    def test_a_town_after_the_battle_gets_its_bank_all_the_same(self):
        """The save remembers a ruin, and Severio dead in his house."""
        def between(save):
            save.game.find(SHELL).disabled, save.game.find(RUIN).disabled = True, False
            body = save.game.find(SEVERIO)
            body.dead, body.cell = True, save.game.find(ROOM)

        save = Save(between=between)
        self.assertEqual(save.repairs, 1 + 8 + 16)
        self.assertEqual([save.game.find(name).disabled for name in (SHELL, FRONT_DOOR, RUIN)], [False, False, True])
        body = save.game.find(SEVERIO)
        self.assertEqual((body.cell.name, body.disabled), (OFFICE, True))

    def test_a_battle_after_the_move_leaves_no_body_in_the_bank(self):
        save = Save()
        body = save.game.find(SEVERIO)
        save.go(save.thing("HouseDoor"))
        body.cell, body.position = save.game.find(ROOM), (0.0, 0.0, 68.0)  # As the stock quest does with the dead
        body.Kill(save.game, None)
        save.game.play(MOMENT * 2)
        self.assertEqual(body.cell.name, ROOM)  # Nobody vanishes before the eyes of a visitor
        save.go(save.game.find(FRONT_DOOR))
        save.game.play(MOMENT * 2)
        self.assertEqual((body.cell.name, body.disabled), (OFFICE, True))

    def test_a_battle_long_after_his_death_leaves_no_body_either(self):
        """The stock quest kills him without asking and sends him home, out of his grave too. The game tells a script of
        somebody's death only once."""
        def killed_before(save):
            him = save.game.find(SEVERIO)
            him.cell, him.position, him.dead, him.died = save.game.find(STREETS), (20000.0, -7000.0, -3000.0), True, 0

        def killed_in(room, place):
            def kill(save):
                him = save.game.find(SEVERIO)
                him.arrive(save.game, save.game.find(room), place)
                him.Kill(save.game, save.game.player)
            return kill

        def nothing(save):
            """He is dead already."""

        for title, between, after in (
                ("in the street, before the move", killed_before, nothing),
                ("in the street", nothing, killed_in(STREETS, (23000.0, -7300.0, -3300.0))),
                ("in the bank, and buried", nothing, killed_in(ROOM, (0.0, 0.0, 34.0)))):
            for home in (FARM, ROOM):  # As a new game and as an older save know it
                with self.subTest(title, home=home):
                    save = Save(between=between)
                    after(save)
                    save.game.leave()
                    save.game.play(2)
                    him = save.game.find(SEVERIO)
                    him.home = save.game.find(home), (-60.0, 60.0, 68.0)
                    him.Kill(save.game, None)
                    him.MoveToMyEditorLocation(save.game)
                    him.Enable(save.game)  # A script of the stock game does so whenever somebody enters his room
                    self.assertEqual((him.cell.name, him.disabled), (home, False))
                    save.game.play(2)
                    self.assertEqual((him.cell.name, him.disabled), (OFFICE, True))

    def test_the_town_never_notices(self):
        """The same saves go on with the old files and with the new ones. A week later every figure is the same."""
        dice = random.Random(5)
        for number in range(5):
            hours = dice.choice((2, 11, 17, 26))

            def acts(save, choice=dice.randrange(5)):
                """Some business is under way while he saves."""
                game, town = save.game, takeover.branch_of(save.game)
                game.move(game.gold, 2000, None, game.player)
                if choice == 1:
                    game.rob(game.find("REFR 000908"))
                elif choice == 2:
                    game.call(town, "Entrust", game.player)
                elif choice > 2:
                    thread = game.start(town, "Deposit" if choice == 3 else "Withdraw", game.player, 300)
                    thread.interrupts[dice.randrange(1, 30)] = lambda game: setattr(save, "game", game.save())
                    game.settle()

            save = Save(hours=hours, before=acts)
            plugins, scripts = takeover.release(package("town-2"), heavy=False)
            same = takeover.world_of(plugins, scripts, skyrim=creation_kit() / "Data" / "Skyrim.esm", clamp=True)
            stayed = takeover.take_over(save.old, save.kept, same).load()
            stayed.settle()
            stayed.play(MOMENT)
            other = Save.__new__(Save)
            other.game = stayed
            for _ in range(3):
                for one in (save, other):
                    one.game.play(50)
                with self.subTest(number=number, hours=hours):
                    mine, theirs = save.books(), other.books()
                    self.assertEqual({key: (mine[key], value) for key, value in theirs.items()
                                      if mine[key] != value}, {})
                    self.assertEqual(save.held(save.thing("VaultBox")), save.books()["vault"])


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class NewGameTests(unittest.TestCase):
    def test_severio_works_drinks_and_comes_home(self):
        """To his farm, behind a door to which he has the key."""
        game = world().game
        game.play(3)
        him, seen = game.find(SEVERIO), {}
        self.assertEqual({key.name: count for key, count in him.items.items()}, {KEY: 1})
        for clock in (11, 22.5, 3, 11):
            game.play((clock - float(game.clocks["game"])) % 24)
            seen[clock] = him.cell.name
        self.assertEqual(seen, {11: "stock 000D74", 22.5: "stock 0165B3", 3: FARM})
        self.assertLess(math.dist(him.home[1], ROWS["FarmSpot"]["at"]), 1)

    def test_solveig_knows_whose_house_it_was(self):
        """And the sheet in the arch says nothing that a robbery or her death could make untrue."""
        game = world().game
        game.play(3)
        game.player.arrive(game, game.find(ROOM), FOLK["VisitorSpot"])
        game.settle()
        speak_to(game, game.find(f"ACHR {STAFF['Solveig']:06X}")).say("Didn't Severio Pelagia live here?", 0)
        self.assertEqual(game.shown[-1].message.name, "SIClerkOwnerText")
        self.assertIn("Pelagia Farm", game.shown[-1].text)
        for word in ("Solveig", "coin", "counted"):
            self.assertNotIn(word, TEXTS["SIMovedText"][0])


@unittest.skipUnless(creation_kit() and package("town-1"), "needs the Creation Kit and the package of release 1")
class FirstReleaseTests(unittest.TestCase):
    """A save of the first release skips the second one."""

    def test_it_moves_too_and_gets_everybody_at_once(self):
        def there(save):
            save.go(save.game.find("REFR 000906"))

        save = Save("town-1", 26, before=there)
        self.assertEqual(save.repairs, 1 + 2 + 32)
        self.assertEqual({name: save.person(name).cell.name for name in ("Solveig", "Skarde", "Sigga")},
                         dict.fromkeys(("Solveig", "Skarde", "Sigga"), ROOM))
        for place in (save.game.find(FRONT_DOOR), save.thing("HouseDoor")):
            save.go(place)
            save.game.play(MOMENT)
        self.assertEqual(unexpected(save.differences()), [])


if __name__ == "__main__":
    unittest.main()
