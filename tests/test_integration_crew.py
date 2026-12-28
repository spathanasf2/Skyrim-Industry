"""The eight people of the mod: what each of them does at every hour, and the script that tells and places them.

PlanTests builds from people.json and an invented pickaxe, so it runs anywhere. StoryTests plays the finished mod in the
simulated game. It needs Skyrim and its Creation Kit, and is skipped without them.
"""

import copy
from fractions import Fraction
import functools
from itertools import combinations, product
import json
import math
from pathlib import Path
import random
import struct
import unittest
from unittest.mock import patch

from integration import crew, esp, journal, people
from integration.branch_plugin import NAME, Builder
from integration.fake_people import REACH, Actor
from integration.vm import Call, Thread
from tests.test_integration_branch_plugin import SITE, invented, record
from tests.test_integration_compile import creation_kit
from tests.whole_mod import world


PLAN = json.loads(Path(people.__file__).with_name("people.json").read_text(encoding="utf-8"))
MARKS = {row["name"]: int(row["id"], 16) for row in (*PLAN["markers"], *PLAN["things"])}
CREW = ("Brokk", "Asgrim", "Flavian", "Hallbera")
WORKS, WAITS, HUNGRY, LEFT, KEEPS = range(5)  # What Variable06 says of somebody
# What everybody does from each hour on, by Variable06. Whoever goes to the inn does that from 18 to 23 instead
DAYS = {
    "Brokk": {WORKS: "5 Camp 7 Foreman 18 Camp 23 Bed", WAITS: "5 Camp 7 Wait 8 Ask 11 Foreman 18 Camp 23 Bed"},
    "Asgrim": {WORKS: "5 Camp 8 Dig 18 Camp 23 Bed", WAITS: "5 Camp 8 Strike 18 Camp 23 Bed",
               HUNGRY: "5 Camp 6 Hunt 18 Camp 23 Bed", LEFT: "0 Away"},
    "Flavian": {WORKS: "5 Camp 8 Dig 18 Camp 23 Bed", WAITS: "5 Camp 8 Strike 18 Camp 23 Bed",
                HUNGRY: "5 Camp 7 Field 18 Camp 23 Bed", LEFT: "0 Away"},
    "Hallbera": {WORKS: "5 Camp 8 Dig 18 Camp 23 Bed", WAITS: "5 Camp 8 Strike 18 Camp 23 Bed",
                 HUNGRY: "5 Camp 8 Sell 12 Beg 19 Camp 23 Bed", LEFT: "0 Away",
                 KEEPS: "5 Camp 9 Beg 19 Camp 23 Bed"},
    "Ketil": {WORKS: "6 Load 10 Iron 12 Smithy 18 Coin 20 Inn"},
    "Solveig": {WORKS: "0 Sleep 8 Counter 20 Evening"},
    "Sigga": {WORKS: "8 Bench 19 Inn"},
    "Skarde": {WORKS: "0 Round"}}
# What the crew does by day after somebody has emptied the strongbox on the eve, from each day on
ROBBERY = {1: (WAITS, WORKS, WORKS, WORKS), 4: (WAITS, WAITS, WAITS, WAITS), 5: (WAITS, HUNGRY, HUNGRY, HUNGRY),
           7: (WAITS, HUNGRY, LEFT, HUNGRY), 10: (WAITS, LEFT, LEFT, HUNGRY), 13: (WAITS, LEFT, LEFT, LEFT),
           14: (WORKS, LEFT, LEFT, WORKS), 15: (WORKS, WORKS, LEFT, WORKS), 16: (WORKS, WORKS, WORKS, WORKS)}
# Where a visitor can meet these people. The last three are the Bannered Mare, Belethor's shop and Riverwood's inn
HAUNTS = ("MineMark", "SmithyMark", "VisitorSpot", "BankDoorMark", "BegSeat", "FieldSpot", "HuntLook2",
          "10C076", "01F891", "08AFC4")
INN, BELETHOR, BOW, IRON = 0x01605E, 0x01A672, 0x013985, 0x05ACE4
MOMENT = Fraction(20 * 20, 3600)  # Twenty seconds of the player, in hours of the game


def business(name, hour, does, inn, pickaxe):
    """The package that DAYS wants somebody to have, who goes to the inn or not and has a pickaxe or not."""
    if inn and does != LEFT and 18 <= hour < 23:
        return "SIPackSupper"
    if name == "Hallbera" and does == HUNGRY and not pickaxe:
        does = KEEPS  # Without anything to sell she begs from the morning on
    words = DAYS[name][does].split()
    starts = dict(zip(map(int, words[::2]), words[1::2]))
    what = starts[max([start for start in starts if start <= hour] or starts)]  # The night begins the evening before
    return "stock 01A733" if what == "Round" else f"SIPack{what}"


def built(plan):
    """A builder with the crew's records from a plan. The people are in it by name only."""
    fields = {b"EDID": [b"Pickaxe\0"], b"OBND": [bytes(12)], b"FULL": [b"\1\2\3\0"], b"KWDA": [bytes(4), bytes(8)],
              b"DESC": [b"\4\5\6\0"], b"DATA": [struct.pack("<IfH", 5, 10, 5)]}
    builder = Builder(SITE, dict(invented(), PickaxeOfTheGame=record(0x0E3C16, b"WEAP", fields)))
    people.People(builder, plan)
    crew.Crew(builder, plan).add()
    return builder


class PlanTests(unittest.TestCase):
    """What the script, its quest and the lists get out of people.json."""

    @classmethod
    def setUpClass(cls):
        cls.builder = built(PLAN)

    def made(self, name):
        return self.builder.plugin.records[self.builder.raw(name)]

    def test_script_knows_everybody_and_where_each_package_leads(self):
        quest, raw = self.made("SICrewQuest"), self.builder.raw
        given = esp.read_scripts(quest.kind, quest.first(b"VMAD")).scripts[0].properties
        self.assertEqual(given["People"], [raw(name) for name in (*CREW, "Ketil", "Solveig", "Sigga", "Skarde")])
        self.assertEqual(given["Berths"], [raw(f"Berth{name}") for name in CREW])
        rows = list(zip(*(given[name] for name in ("Owners", "Plans", "Places", "Reaches")), strict=True))
        packages = {row["placed"]["name"]: row["packages"] for row in PLAN["people"]}
        self.assertEqual([row[:2] for row in rows], [
            (i, raw(package)) for i, name in (*enumerate((*CREW, "Ketil")), (6, "Sigga"))
            for package in packages[name]])
        for who, package, mark, reach in (
                (0, "SIPackBed", "BerthBrokk", 700), (1, "SIPackDig", "PitSpotA", 700),
                (1, "SIPackHunt", "HuntLook2", 2300), (2, "SIPackDig", "PitSpotB", 700),
                (3, "SIPackBeg", "BegSeat", 700), (4, "SIPackInn", "0DDDC9", 1500), (6, "SIPackInn", "0DDDC9", 1500),
                (6, "SIPackBench", "BenchSpot", 700)):
            self.assertIn((who, raw(package), raw(mark), reach), rows)

    def test_quest_holds_whoever_carries_coin_or_iron(self):
        fields = self.made("SICrewQuest").fields
        held = [struct.unpack("<I", data)[0] for tag, data in fields if tag == b"ALFR"]
        self.assertEqual(held, [self.builder.raw(name) for name in (*CREW, "Ketil")])
        flags = [data for tag, data in fields if tag == b"FNAM"]
        self.assertEqual(flags, [struct.pack("<I", 0x292)] * 5)  # Even dead, disabled, missing or in another quest

    def test_pickaxe_differs_from_the_stock_one_in_its_name_only(self):
        stock = self.builder.stock["PickaxeOfTheGame"].fields
        self.assertEqual(self.made("SIHallberasPickaxe").fields, [
            (b"EDID", b"SIHallberasPickaxe\0"), (b"OBND", stock[b"OBND"][0]), (b"FULL", b"Hallbera's Pickaxe\0"),
            (b"KWDA", bytes(4)), (b"KWDA", bytes(8)), (b"DESC", b"\0"), (b"DATA", stock[b"DATA"][0])])

    def test_lists_of_food_and_pickaxes(self):
        for name, items in (("SICrewFood", PLAN["food"]), ("SICrewTools", ["0E3C16", "SIHallberasPickaxe"])):
            self.assertEqual([data for tag, data in self.made(name).fields if tag == b"LNAM"],
                             [struct.pack("<I", self.builder.raw(item)) for item in items])

    def test_people_of_the_bank_go_by_marks(self):
        """So they could move with it into another house. A script can take marks along, but nobody's first place."""
        values = {row["name"]: row["values"] for row in PLAN["packages"]}
        for row in PLAN["people"]:
            if row["placed"]["cell"] == "Room":
                ways = [value[0] for name in row["packages"] if name in values for value in values[name].values()
                        if isinstance(value, list)]
                self.assertNotIn("near_start", ways, row["name"])

    def test_each_bedroll_follows_the_mark_of_its_owner(self):
        placed = {row["name"]: row["placed"]["name"] for row in PLAN["people"]}
        self.assertEqual({row["follows"]: placed[row["owner"]] for row in PLAN["things"]},
                         {f"Berth{name}": name for name in CREW})

    def test_mistakes_that_the_game_would_not_mention_are_refused(self):
        def row(plan, name):
            return next(row for key in ("markers", "packages", "people") for row in plan[key] if row["name"] == name)

        where = lambda plan: plan["where"]
        for change, message in (
                (lambda plan: where(plan).pop("SIPackDig"), "where SIAsgrim is with SIPackDig"),
                (lambda plan: where(plan).update(SIPackNap=["berth", 700]), "has SIPackNap, which nobody needs"),
                (lambda plan: where(plan).update(SIPackStrike=["MineMark", 1500]), "not lead SIAsgrim to MineMark"),
                (lambda plan: where(plan).update(SIPackSupper=["0DDDC9", 1500]), "not lead SIBrokk to 0DDDC9"),
                (lambda plan: where(plan).update(SIPackHunt=["HuntLook2", 1900]), "not lead SIAsgrim to HuntLook2"),
                (lambda plan: row(plan, "HuntLook4").update(at=[14600, -7700, -4659]), "to HuntLook2"),
                (lambda plan: row(plan, "SIPackBeg")["values"].update(seat=["the", "FireSit"]), "to BegSeat"),
                (lambda plan: row(plan, "BerthFlavian").update(at=[11650, -6185, -4698]), "SIFlavian to BerthFlavian"),
                (lambda plan: row(plan, "SIHallbera")["placed"].update(links=[]), "not lead SIHallbera to link"),
                (lambda plan: row(plan, "SIKetil").update(name="SIKettle"), "nobody is called SIKetil"),
                (lambda plan: plan["food"].append(plan["food"][3]), "SICrewFood has something twice")):
            plan = copy.deepcopy(PLAN)
            change(plan)
            with self.assertRaisesRegex(ValueError, message):
                built(plan)


@functools.lru_cache(maxsize=None)
def opening():
    """The finished mod at half past seven on the evening before the first payday. No script has run yet."""
    game = world(hour=19.5, clamp=False).game
    game.move(game.gold, 40, None, game.forms[BELETHOR])  # Nobody here knows what stock people carry
    game.instance(game.find("SIBranchQuest"), "SIBranch")["Tag"] = "town"  # It writes a journal
    return game


@functools.lru_cache(maxsize=None)
def robbed():
    """Five in the morning of the first payday. Somebody has emptied the strongbox at eight on the evening before."""
    story = Story(opening().save())
    story.go_to(0, 20)
    story.game.rob(story.own(0x908))
    story.go_to(1, 5)
    return story


class Story:
    """The finished mod in a simulated game, and what its people do."""

    def __init__(self, game):
        self.game, self.was = game, {}  # What everybody was doing and had to sell at the last look
        self.people = {name: game.person(name) for name in DAYS}
        self.crew = game.instance(game.find("SICrewQuest"), "SICrew")
        self.branch = game.instance(game.find("SIBranchQuest"), "SIBranch")
        self.pickaxe, self.tools = self.own(0x1103), self.own(0x1106).forms  # Hallbera's, and all pickaxes

    def copy(self, unseen=1, days=0):
        """The same once more, or as it is after so many days of waiting. unseen is how fast people go whom nobody
        sees. In Skyrim some of them walked, and some stood still."""
        twin = Story(self.game.save())
        twin.game.unseen = unseen
        if days:
            twin.game.wait(24 * days)
            twin.game.play(MOMENT)
        return twin

    def own(self, number):
        return self.game.forms[self.game.files.index(NAME.lower()) << 24 | number]

    def mark(self, name):
        """A mark or a bedroll of people.json, or a thing of the stock game by its six digits."""
        return self.own(MARKS[name]) if name in MARKS else self.game.forms[int(name, 16)]

    def visit(self, mark):
        """The player stands beside a mark or a person."""
        self.game.player.arrive(self.game, mark.cell, mark.position)

    def go_to(self, day, hour):
        self.game.play(24 * day + Fraction(hour) - self.game.clocks["game"])

    def looks(self, hours):
        """Go on to ten minutes past each of the next full hours, when the script has just looked."""
        for _ in range(hours):
            self.game.play((Fraction(1, 6) - self.game.clocks["game"]) % 1 or 1)
            yield self.game.day, int(self.game.game_hour.value)

    def told(self, name):
        """What the script has told somebody: what he does by day, and whether he goes to the inn."""
        return tuple(int(self.people[name].values[f"variable{number:02}"]) for number in (6, 7))

    def does(self, name):
        return self.people[name].current.name

    def there(self, *names):
        """Whether these people are where their packages lead, or no farther from it than the script allows."""
        def reached(person):
            cell, position, radius, _ = person.current.goal(person)
            reach = PLAN["where"].get(person.current.name, (None, max(radius, REACH) + 1))[1]
            return person.cell is cell and math.dist(person.position[:2], position[:2]) <= reach

        return all(reached(self.people[name]) for name in names)

    def bedrolls(self):
        """Whose bedroll lies in the camp."""
        return {name for name in CREW if not self.mark(f"Bed{name}").disabled}

    def guests(self):
        """Who of the crew is in the Bannered Mare."""
        return {name for name in CREW if self.people[name].cell.id == INN}

    def differences(self):
        """What the books and branch.py disagree about, by the journal that the town has written since the eve."""
        return journal.replay(journal.rows("\n".join(self.game.logs["skyrimindustry"])))["town"]

    def faults(self, names):
        """Who does something else than DAYS wants, and who is not there after an hour. For looks()."""
        hour, found = int(self.game.game_hour.value), []
        for name in names:
            pickaxe = any(item in self.tools for item in self.people[name].items)
            did, had = self.was.get(name, (None, pickaxe))  # Whoever sells it at ten has chosen before
            wanted = business(name, hour, *self.told(name), had)
            if self.does(name) != wanted:
                found.append(f"day {self.game.day} at {hour}: {name} has {self.does(name)}, not {wanted}")
            elif did == wanted and not self.there(name):
                found.append(f"day {self.game.day} at {hour}: {name} is not there for {wanted}")
            self.was[name] = self.does(name), pickaxe
        return found


def sees(game, cell, position):
    """Whether the player would notice somebody there: in his own room, or outside within 6,000 units. The streets of
    the city have the coordinates of the land around it, but nobody looks into them from there."""
    here = game.player.cell
    if here is None or cell is None or not here.world or not cell.world:
        return here is cell is not None
    return here.world == cell.world and math.dist(position[:2], game.player.position[:2]) < 6000


class StoryTests(unittest.TestCase):
    """Days in the simulated game.

    steps has everybody whom a script has put somewhere, as [who, when, seen before, seen after]. Seen means that the
    player could see him there. back has the moments at which the game itself has put a guest back whom it had never loaded,
    see fake_pockets.py. After that they come in by a door.
    """

    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs Skyrim and its Creation Kit")
        opening()

    def setUp(self):
        self.steps, self.back, arrive = [], [], Actor.arrive

        def noted(person, game, cell, position):
            who, now, last = person.called[-1], game.clocks["play"], self.steps[-1] if self.steps else [None, 0]
            if person is not game.player and not game.running:
                self.back.append(now)
            elif person is not game.player and (cell, position) != (person.cell, person.position):
                if who == last[0] and 0 <= now - last[1] < 1:  # The same step, but a little aside
                    last[3] = sees(game, cell, position)
                else:
                    self.steps.append([who, now, sees(game, person.cell, person.position), sees(game, cell, position)])
            arrive(person, game, cell, position)

        watch = patch.object(Actor, "arrive", noted)
        watch.start()
        self.addCleanup(watch.stop)

    def begin(self, hour=19.5, unseen=1, visitor=None):
        """The mod joins a game at some hour of the day before the first payday. A moment later."""
        story = Story(opening().save())
        story.game.unseen, story.game.game_hour.value = unseen, float(hour)
        story.game.jump(0)  # Takes the new hour before any script looks at the clock
        if visitor:
            story.visit(story.mark(visitor))
        story.game.play(MOMENT)
        return story

    def test_every_hour_of_every_state(self):
        story = self.begin()
        for name, states in DAYS.items():
            person, evenings = story.people[name], (0, 1) if name in CREW else (0,)
            for does, inn, pickaxe, hour in product(states, evenings, (0, 1), range(24)):
                person.values.update(variable06=float(does), variable07=float(inn))
                person.items = {story.pickaxe: 1} if pickaxe else {}
                story.game.game_hour.value = float(hour)
                package = next(row for row in person.base.packages if row.fits(story.game, person))
                self.assertEqual(package.name, business(name, hour, does, inn, pickaxe), (name, does, inn, hour))

    def test_first_look_finds_a_place_for_everybody(self):
        """At any hour, although no midnight has passed. In the evening all four sit in the inn, also before the eyes of
        somebody who has saved there, and their bedrolls lie in the camp."""
        for hour, visitor in ((19.5, None), (19.5, "10C076"), (3, None), (11, "10C076"), (15, "BegSeat")):
            with self.subTest(hour=hour, visitor=visitor):
                story = self.begin(hour, 0, visitor)
                self.assertEqual(story.crew["People"][:4], story.branch["People"])  # Both know them by number
                self.assertEqual([story.told(name) for name in CREW], [(WORKS, 1)] * 4)
                self.assertTrue(story.there(*CREW, "Ketil"))
                self.assertEqual(story.guests(), set(CREW) if hour == 19.5 else set())
                self.assertEqual(story.bedrolls(), set(CREW))
                self.assertEqual(story.faults(DAYS), [])
        self.assertFalse(any(before for *_, before, _ in self.steps))

    def test_robbery_hour_by_hour(self):
        """Everybody does what DAYS wants and is there an hour later, even if nobody walks a step while no one looks."""
        story, found = robbed().copy(unseen=0), []
        for day, hour in story.looks(24 * 16):
            found += story.faults((*CREW, "Ketil", "Sigga"))
            states = ROBBERY[max(first for first in ROBBERY if first <= day)]
            if hour == 12:
                self.assertEqual(tuple(story.told(name)[0] for name in CREW), states, f"day {day}")
                self.assertEqual(story.bedrolls(), {name for name, does in zip(CREW, states) if does != LEFT})
            elif hour == 20:
                paid = {name for name, does in zip(CREW, states) if does == WORKS and day > 13}
                self.assertEqual(story.guests(), paid, f"day {day}")
        self.assertEqual((found, day, story.differences()), ([], 17, []))

    def test_guests_walk_to_the_inn_for_an_hour(self):
        """Somebody can meet them on the road. Nobody is put anywhere before he has had that hour."""
        story = self.begin(16.5)
        story.go_to(0, 18.5)
        self.assertEqual(story.guests(), set())
        self.assertTrue(all(story.people[name].way for name in CREW))
        story.go_to(0, 19.5)
        self.assertEqual(story.guests(), set(CREW))

    def test_bedroll_stays_while_somebody_stands_beside_it(self):
        """Flavian leaves the town on the seventh day and is back on the sixteenth."""
        for day, before, after in ((7, set(CREW), set(CREW) - {"Flavian"}), (16, set(CREW) - {"Flavian"}, set(CREW))):
            story = robbed().copy(days=day - 1)
            story.visit(story.mark("FireStand"))
            story.go_to(day, 11.5)
            self.assertEqual(story.told("Flavian")[0], LEFT if day == 7 else WORKS)
            self.assertEqual(story.bedrolls(), before)
            waiting = story.copy()
            waiting.game.wait(2)  # He has closed his eyes for a while
            waiting.game.play(MOMENT)
            story.game.leave()
            story.game.play(1)
            self.assertEqual((waiting.bedrolls(), story.bedrolls()), (after, after))

    def test_people_of_the_bank_find_their_ways_themselves(self):
        """No script puts them anywhere. The clerk sleeps in her room, and the runner has her supper in the inn."""
        story, found = robbed().copy(), []
        for _, hour in story.looks(26):
            found += story.faults(("Solveig", "Sigga", "Skarde"))
            if hour == 2:
                self.assertLess(math.dist(story.people["Solveig"].position, story.mark("BedSpot").position), 160)
                self.assertEqual(story.people["Sigga"].cell.id, INN)
        self.assertEqual(found, [])

    def test_nobody_comes_or_goes_before_the_eyes_of_a_visitor(self):
        """He is somewhere else whenever the script looks, and sometimes waits there for hours. Only after that may
        somebody be put where he can see it, because he has just opened his eyes."""
        rng, steps, story = random.Random(1), 0, robbed().copy()
        game = story.game
        while game.day < 17:
            game.play((Fraction(1, 20) - game.clocks["game"]) % 1 or 1)  # Three minutes past a full hour
            game.unseen = game.day % 2
            self.steps.clear()
            self.back.clear()
            story.visit(story.mark(rng.choice(HAUNTS)))
            came, beds, waits = game.clocks["play"], story.bedrolls(), rng.random() < 0.1
            if waits:
                game.wait(rng.randint(2, 9))
            game.play(Fraction(1, 8))
            self.assertEqual([step for step in self.steps if step[2] or step[3] and not waits], [], game.day)
            self.assertTrue(all(now - came < 1 for now in self.back), game.day)  # In Skyrim before the first look at the room
            if not waits:
                berths = [story.mark(f"Berth{name}") for name in beds ^ story.bedrolls()]
                self.assertFalse(any(sees(game, berth.cell, berth.position) for berth in berths), game.day)
            steps += len(self.steps)
            game.leave()
        self.assertGreater(steps, 50)
        self.assertEqual(story.differences(), [])

    def test_after_a_wait_or_a_journey_everybody_is_there_in_a_moment(self):
        story = self.begin(16.5, 0, "10C076")  # Somebody waits for three hours in the empty inn
        self.assertEqual(story.guests(), set())
        story.game.wait(3)
        story.game.play(MOMENT)
        self.assertEqual(story.guests(), set(CREW))
        spots = [story.people[name].position for name in CREW]
        self.assertGreater(min(math.dist(a, b) for a, b in combinations(spots, 2)), 50)  # Nobody inside another
        story = robbed().copy(0, days=5)
        story.go_to(6, 16.5)
        story.visit(story.mark("BankDoorMark"))  # Somebody arrives after three hours on the road
        story.game.wait(3)
        story.game.play(MOMENT)
        self.assertTrue(story.there("Brokk", "Asgrim", "Flavian"))  # Home from the plain and the field
        self.assertFalse(story.there("Hallbera"))  # He can see her on the stairs, so she has to walk
        story.game.leave()
        story.game.wait(24 * 30 + 5)
        story.game.play(MOMENT)
        self.assertTrue(story.there(*CREW, "Ketil"))
        self.assertEqual(story.bedrolls(), set(CREW))

    def test_books_in_use_for_a_moment_are_no_jump_of_the_clock(self):
        """Somebody sits in the inn in the evening, and the guests are late. If the script took the gap after a look
        that failed for a jump, they would appear before his eyes."""
        story = self.begin(16.5, 0)
        story.go_to(0, 17.5)
        story.visit(story.mark("10C076"))
        story.go_to(0, 18 + Fraction(1, 20))
        story.branch["busy"] = True
        story.go_to(0, 18 + Fraction(8, 60))
        self.assertLess(story.crew["lookedAt"] % 24, 17.2)  # It has asked for five seconds and got no answer
        story.branch["busy"] = False
        story.go_to(0, 18 + Fraction(12, 60))
        self.assertGreater(story.crew["lookedAt"] % 24, 18.1)
        story.go_to(0, 19.5)
        self.assertEqual(story.guests(), set())
        story.game.leave()
        story.go_to(0, 20.5)
        self.assertEqual(story.guests(), set(CREW))

    def test_look_goes_on_after_a_save_in_its_middle(self):
        """On the morning on which Flavian leaves the town."""
        story, saves = robbed().copy(0, days=6), []
        story.go_to(7, 8 + Fraction(1, 20))
        look = story.game.start(story.crew.thing, "Look")
        look.interrupts = {point: lambda game: saves.append(game.save()) for point in range(1, 200, 20)}
        story.game.finish(look)
        self.assertGreater(len(saves), 5)
        for save in saves:
            for thread in save.threads:
                thread.interrupts = {}  # Or it would go on saving
            loaded = Story(save.load())
            loaded.go_to(7, 10 + Fraction(1, 6))
            self.assertEqual([loaded.told(name)[0] for name in CREW], [WAITS, HUNGRY, LEFT, HUNGRY])
            self.assertTrue(loaded.there(*CREW))
            self.assertEqual(loaded.bedrolls(), set(CREW) - {"Flavian"})

    def test_porter_has_the_iron_on_him_from_ten_to_noon(self):
        story, loads = robbed().copy(days=1), {}
        for _, hour in story.looks(24):
            loads[hour] = story.people["Ketil"].items.get(story.game.forms[IRON], 0)
            self.assertTrue(story.there("Ketil") or hour not in (9, 11, 19))  # Pit, smithy and the clerk's counter
        self.assertEqual({hour for hour, load in loads.items() if load}, {10, 11})
        self.assertEqual(loads[10], loads[11])
        self.assertIn(loads[10], range(1, 15))

    def test_hunter_never_gets_a_bow_that_he_does_not_have(self):
        """The game would make one, so a thief could come back for another every day."""
        for day, thief, does, bows, worn in (
                (4, False, "SIPackStrike", 1, False), (5, False, "SIPackHunt", 1, True),
                (5, True, "SIPackHunt", 0, False), (10, False, "SIPackAway", 1, False)):
            story = robbed().copy(days=day - 1)
            asgrim, bow = story.people["Asgrim"], story.game.forms[BOW]
            if thief:
                story.game.rob(asgrim, bow)
            story.go_to(day, 9)
            self.assertEqual((story.does("Asgrim"), asgrim.items.get(bow, 0), bow in asgrim.worn), (does, bows, worn))

    def test_pickaxe_that_was_brought_back_is_never_sold_again(self):
        story, found = robbed().copy(days=5), []
        game, hallbera, merchant = story.game, story.people["Hallbera"], story.game.forms[BELETHOR]
        self.assertEqual((hallbera.items.get(story.pickaxe), merchant.items.get(story.pickaxe)), (None, 1))
        story.go_to(6, 11.5)
        self.assertEqual((story.told("Hallbera")[0], story.does("Hallbera")), (HUNGRY, "SIPackBeg"))
        game.move(story.pickaxe, 1, merchant, game.player)
        game.move(story.pickaxe, 1, game.player, hallbera)
        for day, hour in story.looks(24):
            found += story.faults(("Hallbera",))
            self.assertEqual(story.told("Hallbera")[0], KEEPS)
        self.assertEqual(found, [])
        for day, state, does in ((12, KEEPS, "SIPackBeg"), (13, LEFT, "SIPackAway"), (14, WORKS, "SIPackDig")):
            game.wait(24 * day + 10.5 - float(game.clocks["game"]))
            game.play(MOMENT)
            self.assertEqual((story.told("Hallbera")[0], story.does("Hallbera")), (state, does), day)
            self.assertEqual((hallbera.items.get(story.pickaxe), merchant.items.get(story.pickaxe)), (1, None))
        self.assertEqual(story.differences(), [])

    def test_body_lies_there_for_a_day_and_goes_when_nobody_looks(self):
        """Each of the eight, and then all at once."""
        morning = robbed().copy()
        morning.go_to(1, 9.5)
        for dead in (*((name,) for name in DAYS), tuple(DAYS)):
            with self.subTest(dead):
                story = morning.copy()
                game, bodies = story.game, [story.people[name] for name in dead]
                story.visit(bodies[0])
                for person in bodies:
                    self.assertTrue(person.base.unique and person.base.protected)  # Nobody else can kill him
                    person.Kill(game, game.player)
                game.play(1)
                alone = len(dead) > 1  # Nobody stays with them
                if alone:
                    game.leave()
                for hours, gone in ((20, False), (6, alone)):
                    game.wait(hours)
                    game.play(MOMENT)
                    self.assertEqual([person.disabled for person in bodies], [gone] * len(dead))
                game.leave()
                game.play(1)
                self.assertTrue(all(person.disabled for person in bodies))
                self.assertEqual(sum(person.items.get(game.gold, 0) for person in bodies), 0)  # The others have it now
                self.assertEqual(story.bedrolls(), set(CREW) - set(dead))
                rest = [name for name in DAYS if name not in dead]
                self.assertEqual([fault for _ in story.looks(3) for fault in story.faults(rest)], [])
                self.assertEqual(story.differences(), [])

    def test_who_has_left_town_takes_the_place_of_a_dead_one(self):
        """Hallbera is killed while she begs. Flavian comes back from Riverwood, as hungry as the others."""
        story = robbed().copy(days=7)
        story.go_to(8, 13.5)
        self.assertEqual((story.told("Flavian")[0], story.there("Flavian")), (LEFT, True))
        self.assertEqual(story.bedrolls(), set(CREW) - {"Flavian"})
        hallbera = story.people["Hallbera"]
        story.visit(hallbera)
        hallbera.Kill(story.game, story.game.player)
        for _ in story.looks(2):
            self.assertEqual((story.told("Flavian")[0], story.does("Flavian")), (HUNGRY, "SIPackField"))
        self.assertTrue(story.there("Flavian"))
        self.assertEqual((story.bedrolls(), story.branch["hands"]), (set(CREW) - {"Hallbera"}, 3))
        self.assertEqual(story.differences(), [])
        self.assertFalse(any(before or after for *_, before, after in self.steps))

    def test_near(self):
        """Rooms have coordinates of their own, and the city those of the land around it. Out there something that is
        not loaded has neither a cell nor a world, so its coordinates decide."""
        story = self.begin()
        game = story.game
        thing, goal = story.mark("FireCrouch"), story.mark("FireStand")
        inn, bank, pit, stairs, plain = (story.mark(name) for name in (
            "10C076", "VisitorSpot", "MineMark", "BegSeat", "HuntLook2"))
        beside = lambda mark, x=0, y=0: (mark.cell, (mark.position[0] + x, mark.position[1] + y, 0.0))
        for title, one, other, visitor, near in (
                ("far apart in one room", beside(inn, 9000), beside(inn), None, True),
                ("in two rooms with alike coordinates", beside(inn), (bank.cell, inn.position), None, False),
                ("inside and outside", (inn.cell, pit.position), beside(pit), pit, False),
                ("beside each other, not loaded", beside(pit, 5900, 5900), beside(pit), None, True),
                ("too far to the east", beside(pit, 6100), beside(pit), None, False),
                ("too far to the north", beside(pit, 0, 6100), beside(pit), None, False),
                ("one in the city, one below its wall", beside(stairs), (pit.cell, stairs.position), stairs, True),
                ("both on the plain before the visitor", beside(plain, 300), beside(plain), plain, True)):
            with self.subTest(title):
                (thing.cell, thing.position), (goal.cell, goal.position) = one, other
                story.visit(visitor) if visitor else game.leave()
                ask = Thread(game, "Near", Call("Near", "siplace", [thing, goal, 6000.0]))  # It belongs to no object
                game.threads.append(ask)
                self.assertEqual(game.finish(ask), near)


if __name__ == "__main__":
    unittest.main()
