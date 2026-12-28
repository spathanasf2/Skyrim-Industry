"""The land in the finished mod: its records, a new game, saves of all earlier releases, and its session. And the clock
with the street alone: what happens to deeds before an evening.

The rules themselves are tested in test_fabric.py, and there the clock with the engine's own speed limit as well. Here
everything runs in the simulated game beside the bank, the smithy and the shops. The older saves need the packages of
the releases, which are kept outside the repository."""

from contextlib import contextmanager
import copy
from fractions import Fraction
import functools
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from integration import assembly, esp, land, pex, rehearse, session_eve, session_land, session_renew, takeover
from integration.branch_plugin import NAME, SCRIPTS
from integration.compile import SOURCES
from integration.fake_game import FakeGame, GlobalVariable, Quest
from integration.fake_people import Actor
from integration.session_land import checksum, rules
from tests import whole_mod
from tests.test_integration_compile import creation_kit
from tests.test_integration_house import package
from tests.whole_mod import rewritten


OURS = range(0x1700, 0x1B00)
MOMENT = 0.05  # Hours


def world(files=None, **options):
    return rehearse.world(files or whole_mod.finished(), rehearse.compiled(SCRIPTS), creation_kit() / "Data" / "Skyrim.esm",
                          clamp=True, **options)


@functools.lru_cache(maxsize=1)
def begins():
    """The land of the first day by the rules."""
    return rules().start()


def fields(books):
    """{name in the rules: name in the script} of everything that the books remember. A row of the script has an m before
    its name, a number an s."""
    names = {name for owner in books.program.chains[books.key] for name in books.program.scripts[owner].properties}
    return {name: key for name in vars(begins()) for key in (f"m{name}", f"s{name}") if key in names}


def different(books, world):
    """What is not the same in the books of a game and in a land by the rules."""
    def plain(value):
        return list(value) if isinstance(value, list) else value

    return [name for name, key in fields(books).items() if plain(books[key]) != plain(getattr(world, name))]


class Life:
    """The land in a simulated game, and the same one by the rules."""

    def __init__(self, game):
        self.game = game
        self.clock = game.instance(game.find("SIFabricClock"), "SIFabricClock")
        self.books = game.instance(game.find("SIFabricBooks"), "SIFabric")

    def by_the_rules(self):
        """The land that this game has to have: moved to the day on which it has joined, and lived from there."""
        made = rules().moved(begins(), self.clock["Joined"], self.books["sSeed"])
        while made.days < self.books["sDays"]:
            made.day()
        return made

    def wrong(self):
        """The rows and globals that are not those of the rules."""
        made = self.by_the_rules()
        found = different(self.books, made)
        shown = {land.NAMED(town, what): made.sign[len(land.WHAT) * t + i]
                 for town, t in land.TOWNS.items() for i, what in enumerate(land.WHAT)}
        return found + [name for name, value in shown.items() if self.game.find(name).value != value]


# --- The clock and the street alone

PLAYER, MARKET = 510, 0  # The number of the player in the books, and that of the market of Whiterun
PARTS = "Heap", "Payday", "Pockets", "Lodging"  # In the order in which they are asked. The counters stay out of it here
NONE, ONCE = [0] * len(PARTS), [1] * len(PARTS)
QUESTS = {"Books": "SIFabric", "Clock": "SIFabricClock", "Street": "SIStreet"}


def broken(name, old, new):
    """A script with a mistake in it, compiled beside all others of the mod, once for each state of them."""
    text = (SOURCES / f"{name}.psc").read_text(encoding="ascii")
    if old not in text:
        raise ValueError(f"{name}.psc has no longer: {old}")
    text = text.replace(old, new)
    needed = text + "".join((SOURCES / f"{one}.psc").read_text(encoding="ascii") for one in land.SCRIPTS)
    output = rehearse.BUILD / f"{name}-broken-{hashlib.sha256(needed.encode()).hexdigest()[:12]}"
    if not (output / f"{name}.pex").is_file():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for path in SOURCES.glob("*.psc"):
                shutil.copyfile(path, Path(folder) / path.name)
            (Path(folder) / f"{name}.psc").write_text(text, encoding="ascii")
            rehearse.build_scripts([name], output, sources=folder)
    return pex.read((output / f"{name}.pex").read_bytes())


@functools.lru_cache(maxsize=2)
def earlier(name):
    """The scripts of an earlier release, and the land with which its games begin."""
    files, scripts = takeover.release(package(name), heavy=False)
    books = next(row for row in esp.load(files[NAME]).records if row.name == "SIFabricBooks")
    start = esp.read_scripts(books.kind, books.first(b"VMAD")).scripts[0].properties
    return {key: pex.read(scripts[key]) for key in ("SIFabric", "SIFabricClock", "SIFabricPlayer", "SIStreet")}, start


class Street:
    """The land with four parts of the street, in a game that has nothing else. A new game stands at eight in the
    morning of day 0. Nobody calls the clock but its own timers."""

    changed = {}  # Scripts with a mistake, by name

    def __init__(self, day=0, release=None):
        """With a release only its land is there, and not a single thread has run yet."""
        if release:
            scripts, start = earlier(release)
        else:
            scripts = {**rehearse.compiled((*land.SCRIPTS, "SILandPart")), **self.changed}
            start = land.start_land()
        self.game = game = FakeGame(list(scripts.values()), frame=Fraction(1, 60), hour=8)
        game.jump(24 * day)
        add = lambda name, number: game.add(Quest(name, True, True), number, NAME)  # noqa: E731
        for i, name in enumerate(QUESTS):
            setattr(self, name.lower(), add(name, 0x1700 + i))
        self.parts = [add(name, 0x9000 + i) for i, name in enumerate(PARTS)]
        game.attach(self.books, "SIFabric", **start)
        if not release:
            for part in self.parts:
                game.attach(part, "SILandPart", Books=self.books)
        game.attach(self.street, "SIStreet", **({} if release else dict(zip(PARTS, self.parts))))
        bread = game.add(GlobalVariable("Bread", 0.0), 0x180A, NAME)
        game.attach(self.clock, "SIFabricClock", Books=self.books, Crier=self.street, Street=[bread], Shown=[land.BREAD],
                    Roads=[], Ways=[], **({} if release else dict(Purse=sum(start["mCoin"]))))
        self.first = game.start(self.clock, "OnInit")
        if not release:
            self.settle()

    def loaded(self):
        """A save made at this moment, after its load."""
        return self.on(self.game.save().load())

    def on(self, game):
        """The same land in a copy of its game."""
        other, other.game = object.__new__(type(self)), game
        for name in QUESTS:
            setattr(other, name.lower(), game.names[name])
        other.parts = [game.names[name] for name in PARTS]
        other.first = game.start(other.clock, "Wake")  # SIFabricPlayer does it after every load
        return other

    def updated(self):
        """A save of an earlier release made at this moment, after its load with the scripts and the plugin of today. Every
        call from script to script takes a picture's time, because in Skyrim nobody moves a land in no time at all."""
        fresh, game = Street(), self.game.save()
        game.pace = Fraction(1, 60)
        known = {name: set(game.names[name].scripts[script.lower()].values) for name, script in QUESTS.items()}
        game.upgrade(list(fresh.game.program.scripts.values()))
        for part in PARTS:
            game.attach(game.names[part], "SILandPart", Books=game.names["Books"])
        plugin = Street.plugin(fresh)
        for name, script in QUESTS.items():
            values = game.names[name].scripts[script.lower()].values
            for slot, value in plugin[name].items():
                if slot not in known[name]:  # Whatever the save does not know comes from the plugin
                    values[slot] = game.names[value.name] if isinstance(value, Quest) else value
        return self.on(game.load())

    def plugin(self):
        """What the plugin of today gives the three scripts."""
        start = {f"::{name.lower()}_var": value for name, value in land.start_land().items()}
        given = {"Books": start, "Clock": {"::purse_var": sum(land.start_land()["mCoin"])},
                 "Street": {f"::{name.lower()}_var": self.game.names[name] for name in PARTS}}
        found = {}
        for name, script in QUESTS.items():
            row = self.game.names[name].scripts[script.lower()]
            found[name] = {slot: self.game.shape(given[name][slot[1]], row.program.fields[slot[0]][slot[1]][1])
                           for slot in row.values if slot[1] in given[name]}
        return found

    def settle(self):
        """Until nobody has anything left to do but whoever sleeps for minutes."""
        game = self.game
        game.turn()
        while any(not thread.wake or thread.wake[1] < game.clocks[thread.wake[0]] + 60 for thread in game.threads):
            if not game.turn():
                game.pass_time()

    def jump(self, days=1):
        """The calendar jumps, as after a night or a year in jail. Whatever comes due has not begun yet."""
        self.game.jump(24 * days)

    def evening(self, days=1):
        self.jump(days)
        self.settle()

    def of(self, thing):
        """The script of a quest. A part can be given by its number."""
        (row,) = (self.parts[thing] if isinstance(thing, int) else thing).scripts.values()
        return row

    def rows(self, name):
        return [self.of(i)[name] for i in range(len(PARTS))]

    def drop(self, *coins):
        for i, n in enumerate(coins):
            self.of(i)["Fresh"] += n

    def model(self):
        """The land as it stands now, for the rules to go on with."""
        world, books = begins().copy(), self.of(self.books)
        for name, key in fields(books).items():
            old = getattr(world, name)
            setattr(world, name, type(old)(books[key]))
        return world

    def wrong(self, world):
        return different(self.of(self.books), world)


def dropped(world, *coins):
    """The deeds of the test's parts by the rules."""
    for n in coins:
        world.coin[PLAYER] += n
        world.coin[PLAYER] -= n - world.drop(MARKET, n)
    return world


@contextmanager
def listening(names):
    """Collects (function, quest) of every call to one of these functions."""
    heard, enter = [], FakeGame._enter

    def listen(game, thread, call, *more):
        if call.name.lower() in names and not isinstance(call.target, str):
            heard.append((call.name, getattr(call.target, "thing", call.target).name))
        return enter(game, thread, call, *more)

    with patch.object(FakeGame, "_enter", listen):
        yield heard


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class StreetTests(unittest.TestCase):
    """What has happened in the street goes into the books before the evening, once."""

    def test_the_parts_are_asked_in_their_order_before_the_evening_and_told_after_it(self):
        street = Street()
        street.drop(5000, 20, 3)
        world = dropped(street.model(), 5000, 20, 3)
        with listening({"before", "begin", "news"}) as heard:
            street.evening()
        self.assertEqual(heard, [("Before", "Street"), *(("Before", name) for name in PARTS), ("Begin", "Books"),
                                 ("News", "Street"), *(("News", name) for name in PARTS if name != "Pockets")])
        world.day()
        self.assertEqual(street.wrong(world), [])
        self.assertEqual((street.rows("Fresh"), street.of(street.street)["Moved"]), (NONE, 5023))
        self.assertLess(world.lies[MARKET], 5023)  # Somebody has found some of it that very evening

    def test_only_the_first_of_many_missing_evenings_asks_and_a_load_never_does(self):
        street = Street()
        street.drop(900)
        world = dropped(street.model(), 900)
        street.evening(9)
        for _ in range(9):
            world.day()
        self.assertEqual((street.rows("Asked"), street.rows("Day"), street.wrong(world)), (ONCE, NONE, []))
        after = street.loaded()
        after.settle()
        self.assertEqual(after.rows("Asked"), ONCE)
        self.assertEqual([told + (name != "Pockets") for told, name in zip(street.rows("Told"), PARTS)], after.rows("Told"))

    def test_after_a_very_long_absence_they_are_asked_before_whole_weeks_are_left_out(self):
        """Their notes belong to days of the calendar as it was. The land that has moved on would know other dates."""
        street = Street()
        with listening({"before", "later"}) as heard:
            street.jump(140)
            while not any(name == "Later" for name, _ in heard):
                street.game.turn() or street.game.pass_time()
        self.assertEqual((street.rows("Asked"), street.rows("Day")), (ONCE, NONE))

    def test_a_part_that_does_not_answer_is_left_behind_and_asked_again(self):
        street = Street()
        street.of(0)["Slow"] = 5000.0
        street.drop(700, 70, 7)
        world, took = dropped(street.model(), 70, 7), self.took(street)
        self.assertLess(took, 1.7)
        world.day()
        self.assertEqual((street.wrong(world), street.rows("Fresh"), street.rows("Answers")), ([], [700, 0, 0, 0], [0, 1, 1, 1]))
        self.assertEqual(street.of(street.street)["Late"], 1)
        street.of(0)["Slow"] = 0.0
        dropped(world, 700)
        self.assertLess(self.took(street), 0.5)
        world.day()
        self.assertEqual((street.wrong(world), street.rows("Fresh")), ([], NONE))
        # The one who was left behind comes back from its long wait. There is nothing left for it
        street.game.play(30)
        street.settle()
        self.assertEqual((street.rows("Answers"), street.of(street.street)["Moved"]), ([3, 3, 3, 3], 777))

    def took(self, street):
        """Lets an evening come. Returns the seconds between its first question and its first deed."""
        game, moments = street.game, {}
        with listening({"before", "begin"}) as heard:
            street.jump()
            while "Begin" not in moments:
                game.turn() or game.pass_time()
                for name, _ in heard:
                    moments.setdefault(name, game.clocks["real"])
        street.settle()
        return float(moments["Begin"] - moments["Before"])

    def test_nobody_holds_the_clock_for_more_than_two_seconds(self):
        street = Street()
        for i in range(len(PARTS)):
            street.of(i)["Slow"] = 5000.0
        self.assertLess(self.took(street), 2.0)
        for i in range(len(PARTS)):
            street.of(i)["Slow"] = 0.3  # Slow, but all of them are heard
        self.assertLess(self.took(street), 1.7)
        self.assertEqual(street.of(street.street)["Late"], len(PARTS))

    def test_a_save_at_any_moment_of_it_loses_and_doubles_nothing(self):
        street = Street()
        street.drop(5000, 20, 3)
        world, tried = dropped(street.model(), 5000, 20, 3), 0
        world.day()
        with listening({"begin"}) as heard:
            street.jump()
            for turn in range(10_000):
                if turn % 7 == 0:
                    after, tried = street.loaded(), tried + 1
                    after.settle()
                    self.assertEqual((after.wrong(world), after.rows("Fresh")), ([], NONE), turn)
                    heard.clear()
                street.game.turn() or street.game.pass_time()
                if heard:
                    break
        self.assertGreater(tried, 5)

    def test_a_menu_in_the_middle_of_it_and_a_second_caller(self):
        """Behind an open menu nobody answers and nobody waits. After five seconds the second caller takes the first one
        for dead and asks anew. When the menu shuts, both go on at the same moment."""
        street = Street()
        street.drop(5000, 20, 3)
        world = dropped(street.model(), 5000, 20, 3)
        world.day()
        with listening({"before", "begin"}) as heard:
            street.jump()
            while len(heard) < 2:
                street.game.turn() or street.game.pass_time()
            street.game.menu_until = street.game.clocks["real"] + 9
            street.game.start(street.clock, "Wake")
            street.settle()
        self.assertEqual((heard.count(("Before", "Street")), heard.count(("Begin", "Books"))), (2, 1))
        self.assertEqual((street.wrong(world), street.rows("Fresh")), ([], NONE))

    def test_somebody_else_finishes_a_day_wherever_the_first_one_stops(self):
        """A day has five phases. If the clock took one of them for its end, the land would stand still in it."""
        street = Street()
        world, seen = street.model(), {}
        world.day()
        street.jump()
        while len(seen) < 5:
            phase = street.of(street.books)["sPhase"]
            if phase != 4 and phase not in seen and (first := next((
                    thread for thread in street.game.threads if thread.wake and thread.wake[0] == "play"), None)):
                seen[phase] = after = street.on(street.game.save())
                for thread in list(after.game.threads):
                    if thread is not after.first:
                        after.game.end(thread)
                self.assertTrue(first)
            street.game.turn() or street.game.pass_time()
        for phase, after in seen.items():
            after.settle()
            self.assertEqual(after.wrong(world), [], phase)


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class OldLandTests(unittest.TestCase):
    """A save that already has a land, with the rules of the step before. It knows neither the new rows nor their meaning,
    and gets those of a new game's land from the plugin. SIFabric.Renew() has to put that right, once, before anything
    else is done with the books."""

    def check(self, old, *evenings):
        """The save as old stands now goes on with the scripts of today, and lives as the rules want it from the renewal
        on. Returns the phase of the day in which its rows were renewed."""
        renewed, enter = [], FakeGame._enter

        def listen(game, thread, call, *more):
            if call.name == "Renew":
                here = old.on(game)
                game.end(here.first)
                renewed.append((here.model(), here.of(here.clock)["Known"]))
            return enter(game, thread, call, *more)

        with patch.object(FakeGame, "_enter", listen):
            new = old.updated()
            new.settle()
            for days in (*evenings, 1):
                new.evening(days)
            again = new.loaded()  # A save of today is not old any more
            again.settle()
        books, clock = new.of(new.books), new.of(new.clock)
        self.assertEqual((len(renewed), clock["Renewed"], again.of(again.clock)["Renewed"], clock["Version"]), (1, 1, 1, 2))
        world, known = renewed[0]
        phase, coin = world.phase, sum(world.coin) + sum(world.pot) - world.sea
        world.renew()
        while world.phase != 4:
            world.part()
        if not known:
            world = rules().moved(world, clock["Joined"] - world.days, books["sSeed"])
        while world.days < books["sDays"]:
            world.day()
        self.assertEqual(new.wrong(world), [])
        self.assertEqual(sum(world.coin) + sum(world.pot) - world.sea, coin)
        self.assertTrue(all(0 <= laid <= held for laid, held in zip(world.laid, world.coin)))
        return phase

    def grown(self, release="town-4b", day=0):
        if not package(release):
            self.skipTest(f"needs the package of {release}")
        return Street(day, release)

    def test_between_two_evenings(self):
        for release in ("town-4", "town-4b"):
            with self.subTest(release):
                old = self.grown(release, 9)
                old.settle()
                old.evening(4)
                self.assertEqual(self.check(old, 1, 3), 4)

    def test_in_every_part_of_a_day_and_of_an_absence(self):
        old, seen = self.grown(day=9), set()
        old.settle()
        for days in (1, 5):
            old.jump(days)
            old.game.turn()
            for phase in range(4):
                while old.of(old.books)["sPhase"] != phase:
                    old.game.turn() or old.game.pass_time()
                for _ in range(9):
                    old.game.turn() or old.game.pass_time()
                with self.subTest(days=days, phase=phase):
                    seen.add(self.check(old))
            old.settle()
        self.assertGreaterEqual(len(seen), 3)

    def test_from_the_first_moment_until_it_has_joined(self):
        """The first release of the land needs a tenth of a second until it knows its version, and some seconds until it
        has taken all of its people to the calendar. Nobody else may move them again."""
        old, tried = self.grown(day=17), 0
        while not old.of(old.clock)["Known"]:
            version = old.of(old.clock)["Version"]
            with self.subTest(version=version, tried=tried):
                self.check(old)
            for _ in range(2 if not version else 5):
                old.game.turn() or old.game.pass_time()
            tried += 1
        self.assertGreater(tried, 5)

    def test_while_everybody_is_taken_to_another_day(self):
        """After the calendar was turned back, or after months away. The old script moves one row after the other. If the rows were
        renewed among them, whole towns kept a payday that never comes."""
        old, tried = self.grown(day=30), 0
        old.settle()
        old.evening()
        with listening({"later"}) as heard:
            old.game.day -= 9
            old.game.clocks["game"] -= 9 * 24
            old.game.start(old.clock, "Wake")
            while len(heard) < 12:
                old.game.turn() or old.game.pass_time()
                if len(heard) == (1, 5, 12)[tried]:
                    rows, tried = len(heard), tried + 1
                    with self.subTest(rows=rows):
                        self.check(old)
                    del heard[rows:]  # What the save has done after its load
        self.assertEqual(tried, 3)


# What could go wrong in the scripts, and which test says so
BROKEN = {
    "every missing evening asks the street": (
        "SIFabricClock", "            asked = True\n", "", StreetTests,
        "test_only_the_first_of_many_missing_evenings_asks_and_a_load_never_does"),
    "weeks are left out before the street is heard": (
        "SIFabricClock", "        If !asked && Books.sPhase == 4 && Behind() > 0 && Crier\n",
        "        If Books.sPhase == 4\n            Skip()\n        EndIf\n"
        "        If !asked && Books.sPhase == 4 && Behind() > 0 && Crier\n", StreetTests,
        "test_after_a_very_long_absence_they_are_asked_before_whole_weeks_are_left_out"),
    "the clock waits for whoever does not answer": (
        "SIStreet", "Longest = 1.8", "Longest = 18.0", StreetTests, "test_nobody_holds_the_clock_for_more_than_two_seconds"),
    "a second caller begins the same day": (
        "SIFabricClock", "        If Books.sPhase == 4 && Behind() > 0 && holder == me ;",
        "        If near || Books.sPhase == 4 && Behind() > 0 ;", StreetTests,
        "test_a_menu_in_the_middle_of_it_and_a_second_caller"),
    "an evening counts as over": (
        "SIFabricClock", "Books.sPhase != 4", "Books.sPhase < 4", StreetTests,
        "test_somebody_else_finishes_a_day_wherever_the_first_one_stops"),
    "an old land keeps the rows of another one": (
        "SIFabricClock", "        Books.Renew()\n", "", OldLandTests, "test_between_two_evenings"),
    "a land from its first moment keeps them": (
        "SIFabricClock", "Version == 1 || Purse > 0 && Old()", "Version == 1", OldLandTests,
        "test_from_the_first_moment_until_it_has_joined"),
    "rows are renewed while the old script moves them": (
        "SIFabricClock", "While other && Version", "While False && Version", OldLandTests,
        "test_while_everybody_is_taken_to_another_day"),
    "somebody moves a land that is on its way": (
        "SIFabricClock", "While other && Version", "While False && Version", OldLandTests,
        "test_from_the_first_moment_until_it_has_joined")}


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class BrokenTests(unittest.TestCase):
    def test_every_mistake_is_noticed(self):
        for title, (script, old, new, tests, name) in BROKEN.items():
            with self.subTest(title), patch.object(Street, "changed", {script: broken(script, old, new)}):
                result = unittest.TestResult()
                result.failfast = True
                tests(name).run(result)
                self.assertTrue(result.failures or result.errors, f"{name} has not noticed it")


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [row for row in esp.load(whole_mod.finished()[NAME]).records if row.id >> 24 == 1]
        cls.names = {row.name: row for row in cls.rows if row.name}

    def test_it_keeps_to_its_own_numbers(self):
        ours = {row.id & 0xFFFFFF: row for row in self.rows if row.id & 0xFFFFFF in OURS}
        self.assertEqual(len(ours), 3 + 2 * 20 + 1)
        for town, digits in (("Whiterun", ("1805", "180A", "180B", "180C", "1810")),
                             ("Riften", ("1855", "185A", "185B", "185C", "1860"))):
            for what, number in zip(("Inn", "Bread", "Ale", "Iron", "Homes"), digits):
                self.assertEqual(self.names[f"SILand{town}{what}"].id, 0x01000000 | int(number, 16))
        self.assertEqual(self.names["SILandRoadRiftenWhiterun"].id, 0x01001940)

    def test_the_street_is_right_before_the_clock_has_looked(self):
        for town, t in land.TOWNS.items():
            for i, what in enumerate(land.WHAT):
                value, = struct.unpack("<f", self.names[land.NAMED(town, what)].first(b"FLTV"))
                self.assertEqual(value, begins().sign[20 * t + i], (town, what))

    def test_nobody_asks_the_books_while_somebody_waits_for_an_answer(self):
        """A script is locked while another one is inside, and one part of a day can take half a second. So between the
        first word of a talk and the open window everybody reads globals. Whoever has deeds for the books, and so a
        Before(), may ask them at other moments. The counters do it with the news and before an evening. Conditions could
        ask a script as well."""
        asking = set()
        for name in set(SCRIPTS) - set(land.SCRIPTS):
            text = (SOURCES / f"{name}.psc").read_text(encoding="ascii")
            books = re.findall(r"(?im)^(?:SIFabric|SIFabricClock)\s+Property\s+(\w+)", text)
            inside = None
            for row in text.splitlines():
                inside = (re.match(r"(?i)(?:\w+(?:\[\])?\s+)?(?:Function|Event)\s+(\w+)", row) or [None, inside])[1]
                if inside and any(re.search(rf"(?i)\b{book}\.", row.split(";")[0]) for book in books):
                    asking.add((name, inside))
        deeds = {name for name in SCRIPTS if name != "SIWares" and rehearse.compiled((name,))[name].function("before")}
        self.assertLessEqual({(name, inside) for name, inside in asking if name not in deeds},
                             {("SIWares", inside) for inside in ("OnUpdate", "Ask", "Need", "Before", "Hand")})
        asked = {esp.read_condition(data)[0] for row in self.rows for tag, data in row.fields if tag == b"CTDA"}
        self.assertTrue(asked)
        self.assertFalse(asked & {"GetVMQuestVariable", "GetVMScriptVariable", 629, 630})

    def test_the_clock_moves_every_date_that_the_books_remember(self):
        text = (SOURCES / "SIFabricClock.psc").read_text(encoding="ascii")
        self.assertEqual({name.lower() for name in re.findall(r"Later\(Books\.m(\w+), days, False\)", text)},
                         set(rules().STAMPS))

    def test_whoever_has_news_to_hear_is_told(self):
        """SIStreet does not say itself when a part is forgotten, because its properties are Hidden. Nor when one has
        deeds that it never asks for. A part may tell others of its own, as the lodgers their usher and the paydays each farm."""
        scripts, told, waiting, known = rehearse.compiled(SCRIPTS), set(), set(), {}
        for row in self.rows:
            if row.kind == b"QUST" and row.first(b"VMAD"):
                for item in esp.read_scripts(row.kind, row.first(b"VMAD")).scripts:
                    forms = {int(form) for value in item.properties.values()
                             for form in (value if isinstance(value, list) else [value]) if isinstance(form, esp.Form)}
                    if item.name == "SIStreet":
                        told = forms
                    elif item.name != "SIFabricClock" and any(map(scripts[item.name].function, ("news", "before"))):
                        waiting.add(row.id)
                        known[row.id] = forms
        self.assertEqual(told, {self.names[name].id for name in land.NEWS.values() if name in self.names})
        self.assertLessEqual(told, waiting)
        while more := waiting & set().union(*(known[quest] for quest in told)) - told:
            told |= more
        self.assertEqual(waiting - told, set())


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class NewGameTests(unittest.TestCase):
    def setUp(self):
        """self.told counts how often SIStreet has been told that there are new numbers."""
        self.told, enter = 0, FakeGame._enter

        def listen(game, thread, call, *more):
            self.told += call.name.lower() == "news" and call.target.key == "sistreet"
            return enter(game, thread, call, *more)

        listening = patch.object(FakeGame, "_enter", listen)
        listening.start()
        self.addCleanup(listening.stop)

    def test_a_new_game_begins_with_the_land_of_the_first_day_and_a_luck_of_its_own(self):
        lucks = set()
        for seed in (1, 2):
            life = Life(world().game)
            life.game.dice.seed(seed)
            life.game.settle()
            self.assertEqual((life.clock["Joined"], life.books["sDays"], life.wrong()), (0, 0, []))
            lucks.add(life.books["sSeed"])
        self.assertEqual(len(lucks), 2)

    def test_every_evening_is_a_day_and_is_told_once(self):
        life = Life(world().game)
        life.game.settle()
        for day in range(1, 5):
            self.assertEqual(self.told, day)
            life.game.play(24)
            self.assertEqual((life.books["sDays"], life.wrong()), (day, []))

    def test_a_wait_an_absence_and_a_load(self):
        life = Life(world().game)
        life.game.settle()
        life.game.wait(9 * 24)
        life.game.play(MOMENT)
        self.assertEqual((life.books["sDays"], life.wrong(), life.clock["Skipped"]), (9, [], 0))
        self.assertEqual(self.told, 2)  # Not a film of the days between
        loaded = Life(life.game.save().load())
        loaded.game.play(MOMENT)
        self.assertEqual((loaded.books["sDays"], loaded.wrong(), self.told), (9, [], 3))  # After every load

    def test_nobody_lives_a_day_twice_after_the_hour_was_set_back_over_the_evening(self):
        """With the console or by another mod. A load follows, and then it is seven once more."""
        life = Life(world().game)
        life.game.settle()
        life.game.play(24 * 4 + 12)  # Eight in the evening
        self.assertEqual((life.books["sDays"], life.wrong()), (5, []))
        life.game.game_hour.value = 17.0
        life.game.play(MOMENT)
        loaded = Life(life.game.save().load())
        for hours, day in ((MOMENT, 5), (3, 5), (24, 6)):
            loaded.game.play(hours)
            self.assertEqual((loaded.books["sDays"], loaded.wrong()), (day, []))

    def test_the_bank_does_not_notice_it(self):
        """Not one coin of the town is different from a game in which the land sleeps."""
        towns = []
        for files in (whole_mod.finished(), whole_mod.asleep()):
            game = world(files).game
            game.settle()
            for _ in range(8):
                game.play(24)
            game.audit()
            towns.append(figures(game))
        self.assertEqual(*towns)


def figures(game):
    """Every figure in the books of the town."""
    return {name: value for name, value in takeover.books(game).items() if name != "::people_var"}


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class OldSaveTests(unittest.TestCase):
    """Saves of all three releases."""

    def grown(self, release, days):
        if not package(release):
            self.skipTest(f"needs the package of {release}")
        old = takeover.world_of(*takeover.release(package(release), heavy=False),
                                skyrim=creation_kit() / "Data" / "Skyrim.esm", clamp=True)
        old.game.settle()
        for _ in range(days):
            old.game.play(24)
        return old

    def test_each_of_them_gets_the_land_and_keeps_everything(self):
        for release, days in (("town-1", 6), ("town-2", 11), ("town-3", 16)):
            with self.subTest(release):
                old, towns = self.grown(release, days), []
                for files in (whole_mod.finished(), whole_mod.asleep()):
                    game = takeover.take_over(old, old.game.save(), world(files)).load()
                    game.settle()
                    game.play(MOMENT)
                    if not towns:
                        life = Life(game)
                        self.assertEqual((life.clock["Joined"], life.books["sDays"]), (days // 7 * 7, days))
                        self.assertEqual(life.wrong(), [])
                    game.play(48)
                    game.audit()
                    towns.append(figures(game))
                self.assertEqual((life.books["sDays"], life.wrong()), (days + 2, []))
                self.assertEqual(*towns)

    def test_a_land_of_the_step_before_goes_on_with_its_own_people(self):
        """Its rows as the rules want them are in OldLandTests. Here the whole mod is around them."""
        def coin(books):
            return sum(books["mCoin"]) + sum(books["mPot"]) - books["sSea"]

        for release in ("town-4", "town-4b"):
            with self.subTest(release):
                old = self.grown(release, 9)
                before, game = Life(old.game), takeover.take_over(old, old.game.save(), world()).load()
                game.settle()
                game.play(MOMENT)
                life = Life(game)
                self.assertEqual([life.clock[name] for name in ("Renewed", "Version", "Joined")], [1, 2, before.clock["Joined"]])
                self.assertEqual((life.books["sDays"], coin(life.books)), (9, coin(before.books)))
                game.play(24 * 8)
                again = Life(game.save().load())
                again.game.play(MOMENT)
                self.assertEqual((again.books["sDays"], again.clock["Renewed"]), (17, 1))
                self.assertEqual(coin(again.books), coin(before.books))
                game.audit()


@unittest.skipUnless(creation_kit() and session_land.RELEASE.is_dir(), "needs the Creation Kit and the first package")
class SessionTests(unittest.TestCase):
    def test_the_session_holds(self):
        failed, log, _ = whole_mod.play("land")
        self.assertEqual(failed, [])
        self.assertEqual(log.lower().count("land,day,"), len(session_land.STEPS))
        self.assertEqual(log.lower().count("|picture|"), len(session_land.SHOWS))

    def test_a_smith_without_his_rest_is_slow_whatever_the_land_does(self):
        """As in the first two live sessions, where Skyrim's five seconds after a talk looked like the work of the land.
        Now the same talk with the land asleep is just as slow, so only the missing rest is reported."""
        whole_mod.finished()  # The change is only for the session's own script
        with rewritten(lambda scripts: scripts["SILandTest"].function("Depart"), 8.0, 1.0):
            failed, log, _ = whole_mod.play("land")
        self.assertEqual(failed, ["He had his rest before each talk but one"])
        said = dict(re.findall(r"land,talk,(\w+),([\d.]+)", log.lower()))
        self.assertGreater(min(float(said[name]) for name in ("reckoning", "alone", "away")), 1.5)

    def test_a_land_that_joins_on_a_wrong_day_is_noticed(self):
        """Its people would remember other days than those of the calendar, and paydays would fall on another weekday."""
        with rewritten(lambda scripts: scripts["SIFabricClock"].function("Join"), 7, 5):
            failed, *_ = whole_mod.play("land")
        self.assertTrue(any("last Sundas" in claim for claim in failed), failed)


@unittest.skipUnless(creation_kit() and package("town-4b"), "needs the Creation Kit and the package of town-4b")
class RenewSessionTests(unittest.TestCase):
    """A save of the release before, made by the session "eve", goes on in the session "renew"."""

    def test_both_sessions_hold(self):
        """And nobody who has come into the Mare on that payday is taken out of the hall again before the player's eyes."""
        taken, arrive = [], Actor.arrive

        def noted(who, game, cell, position):
            if game.running and who is not game.player and who.cell is game.player.cell is not cell:
                taken.append((who.name, float(game.clocks["real"])))
            arrive(who, game, cell, position)

        for name in ("eve", "renew"):
            with self.subTest(name), patch.object(Actor, "arrive", noted):
                failed, *_ = whole_mod.play(name)
                self.assertEqual((failed, taken), ([], []))

    def test_a_payday_without_the_guests_whom_the_game_puts_back_is_noticed(self):
        """A planted fault: the usher does not look for them when the player has come in. No save of an older release has
        loaded all of them, so on the first payday after the update nobody would sit there for up to an hour."""
        failed = self.spoiled(lambda code: code.clear(), "SIUsher", "Enter")[0]
        self.assertEqual(failed, ["On that payday the Mare is full of those who have coin for a mug"])

    def test_rows_of_another_land_are_noticed(self):
        """Without the step in Migrate() the masters would pay on the days of other people, and most of them never."""
        failed = self.spoiled(lambda code: code.clear())[0]
        self.assertIn("Every master has a payday before them, none behind them", failed)

    def test_a_pay_that_nobody_has_counted_out_is_noticed(self):
        """As in f6e3083, before the review. On the first evening nobody got a coin, and most of them ran away."""
        def without(code):
            self.assertIn("Ready", [args[0] for op, args in code if op == "callmethod"])
            code[:] = [("nop", []) if op == "callmethod" else (op, args) for op, args in code]

        failed = self.spoiled(without)[0]
        for claim in ("Their masters have counted out the pay, although the older rules never asked for it",
                      "They pay it that evening", "Nobody leaves unpaid"):
            self.assertIn(claim, failed)

    def test_a_land_that_stands_still_holds_nobody_for_long(self):
        failed, log, _ = self.spoiled(lambda code: code.clear(), "SIFabricClock", "CatchUp")
        self.assertIn("renew,done", log)
        self.assertEqual(log.count("renew,day,"), 2)  # As the save has it, and one evening that never comes
        self.assertIn("Its rows were brought up to date once, and the clock knows it", failed)
        self.assertNotIn("The session reached its end", failed)

    def spoiled(self, change, name="SIFabric", function="Renew"):
        """What the session says, its log and its game, with a change in the instructions of a function."""
        real = rehearse.compiled

        def compiled(names):
            scripts = real(names)
            if name in scripts:
                scripts[name] = copy.deepcopy(scripts[name])
                change(scripts[name].function(function).code)
            return scripts

        session_eve.pretended()  # With whole scripts
        with patch.object(rehearse, "compiled", compiled):
            return whole_mod.play("renew")

    def test_skyrim_asks_about_a_save_with_another_plugin_and_nobody_answers(self):
        """As it did with the save that was kept with town-4. A rehearsal has to stop there as well."""
        saved, now = ("SkyrimIndustry.esp", "SIWeeksTest.esp"), ("skyrimindustry.esp", "sirenew.esp")
        self.assertTrue(session_eve.asks(saved, now))
        self.assertTrue(session_eve.asks(saved, (*now, "one more.esp")))
        self.assertFalse(session_eve.asks((*saved, "SISpare.esp"), now))  # Something is missing. That can be kept quiet
        self.assertFalse(session_eve.asks(("SkyrimIndustry.esp",), now))
        self.assertFalse(session_eve.asks(("SkyrimIndustry.esp", "SIRenew.esp"), now))
        other = SimpleNamespace(files=dict.fromkeys(("skyrim.esm", "skyrimindustry.esp", "siweekstest.esp")))
        with patch.object(session_eve, "pretended", lambda: (other, "")), self.whole():
            with self.assertRaisesRegex(ValueError, "asks"):
                session_renew.simulated()

    def whole(self):
        return patch.object(assembly, "build", lambda *_, **__: dict(whole_mod.finished()))

    def test_the_save_knows_no_plugin_and_no_number_that_means_something_else(self):
        self.assertEqual(session_eve.TEST.plugins, session_renew.TEST.plugins)
        with self.whole():
            files = [test.files(rehearse.compiled(test.scripts)) for test in (session_eve.TEST, session_renew.TEST)]
        before, after = ({row.id & 0xFFFFFF for row in esp.load(one[session_eve.PLUGIN]).records if row.id >> 24 == 2}
                         for one in files)
        self.assertTrue(before and after)
        self.assertEqual(before & after, set())
        self.assertIn("Scripts/SIUsher.pex", files[0])  # The scripts of that release, and not those of today
        self.assertNotIn("Scripts/SIPockets.pex", files[0])


class RenewJudgeTests(unittest.TestCase):
    KEPT = "eve,kept,8,4,1,0,62056,219,5,9,16,7.875,1"

    def test_whatever_is_missing_is_wrong_and_breaks_nothing(self):
        for log in ("", "renew,begin,0.33,-1,0,4", "renew,begin", "renew,evening,8", "renew,renewed,none",
                    "renew,due,9,,", "renew,guests,update,1,1,0,1", "renew,paid,9,1,0,0,2", "renew,day,later"):
            for before in ("", self.KEPT, "eve,kept,8"):
                with self.subTest(log=log, before=before):
                    held = [title for title, held, _ in session_renew.met(log, before) if held]
                    self.assertEqual(held, [])
        self.assertFalse(any(held for _, held, _ in session_eve.met("")))

    def test_only_a_session_with_its_save_and_the_right_day_counts(self):
        rows = ("eve,begin,0.33,1,0", "eve,day,joined,0,4,0,0.1", "eve,day,week,7,4,7,41.5",
                "eve,day,evening,8,4,8,6.2", self.KEPT, "eve,done")
        never = functools.lru_cache(lambda: None)  # As if no rehearsal had made a save
        with tempfile.TemporaryDirectory() as folder, patch.object(session_eve.session, "PRIVATE", Path(folder)), \
                patch.object(session_eve, "pretended", never):
            self.assertIn("integration.live eve", session_eve.missing())
            self.assertEqual(session_eve.log(), "")
            for name, lines, save in (("1-eve", rows, True), ("2-eve", rows, False), ("3-eve", rows[:3], True),
                                      ("4-eve", [row.replace("kept,8", "kept,7") for row in rows], True)):
                (Path(folder) / name / "saves").mkdir(parents=True)
                (Path(folder) / name / "result.json").write_text(json.dumps({"lines": list(lines)}), encoding="utf-8")
                if save:
                    (Path(folder) / name / "saves" / "Save1_x.ess").write_bytes(name.encode())
            self.assertIsNone(session_eve.missing())
            self.assertEqual((session_eve.save().read_bytes(), session_eve.log()), (b"1-eve", "\n".join(rows)))
        self.assertEqual(session_eve.kept("[12/27/2026 - 03:00:00PM] Eve,Kept" + self.KEPT[8:])["coins"], 62056)


class RuleTests(unittest.TestCase):
    """What the other parts of the mod take for the usual, and the first day."""

    def test_the_first_day_is_an_ordinary_one(self):
        self.assertEqual(rules().complaints(begins()), [])
        begins().check()

    def test_no_town_is_dear_or_cheap_for_the_whole_first_year(self):
        """Twenty games with a luck of their own. The land before this one had an ordinary first day, and then bread in
        Riften stood at half as dear again on half of all days. A steady difference of a fifth between the towns is
        welcome. If this fails after a change of the rules: python -B fabric/start_values.py search 1 60"""
        for (town, name), rows in rules().first_years(20).items():
            middle, usual = rules().part(rows, 0.5), 100 if name in land.USUAL else land.USUAL_HOMES[town]
            with self.subTest(town=town, name=name, middle=middle):
                self.assertLessEqual(abs(middle - usual), usual * (0.25 if name in land.USUAL else 0.1))

    def test_a_land_in_trouble_would_be_noticed(self):
        poor = begins().copy()
        for i in range(0, 200, 4):
            poor.hunger[len(poor.hunger) - 40 - i] = 5
        poor.sign[land.BREAD] = 3 * land.USUAL["bread"]
        self.assertEqual(len(rules().complaints(poor)), 2)

    def test_the_usual_is_still_what_the_rules_make_of_it(self):
        """If this fails after a change of the rules: python -B fabric/start_values.py usual 150"""
        goods, homes = rules().usual(20)
        for good, value in zip(("bread", "ale", "iron"), goods):
            self.assertLess(abs(value - land.USUAL[good]) / land.USUAL[good], 0.2, good)
        for town, value in homes.items():
            self.assertLess(abs(value - land.USUAL_HOMES[town]), 5, town)

    def test_the_checksum_counts_as_papyrus_does(self):
        self.assertEqual([checksum(row) for row in ((), (0,), (5, -1), (-1000004,))], [7, 217, 6881, 216])


if __name__ == "__main__":
    unittest.main()
