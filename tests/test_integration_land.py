"""The land in the finished mod: its records, a new game, saves of all earlier releases, and its session.

The rules themselves are tested in test_fabric.py, and there the clock with the engine's own speed limit as well. Here
everything runs in the simulated game beside the bank, the smithy and the shops. The older saves need the packages of
the releases, which are kept outside the repository."""

from contextlib import contextmanager
import functools
import re
import struct
import unittest
from unittest.mock import patch

from integration import assembly, branch_plugin, esp, land, rehearse, session_land, takeover
from integration.branch_plugin import NAME
from integration.compile import SOURCES
from integration.fake_game import FakeGame
from integration.session_land import checksum, rules
from tests import whole_mod
from tests.test_integration_compile import creation_kit
from tests.test_integration_house import package
from tests.whole_mod import altered, rewritten


SCRIPTS = tuple(dict.fromkeys((*branch_plugin.SCRIPTS, *land.SCRIPTS)))
OURS = range(0x1700, 0x1B00)
MOMENT = 0.05  # Hours


@functools.lru_cache(maxsize=1)
def finished():
    """The finished mod. As long as the assembly does not know the land, it is added here."""
    plain = assembly.assemble

    def assemble(data):
        builder = plain(data)
        if "SIFabricBooks" not in builder.plan:
            land.Land(builder, land.start_land()).add()
        return builder

    with patch.object(assembly, "assemble", assemble):
        return assembly.build(creation_kit() / "Data", rehearse.compiled(SCRIPTS))


def world(files=None, **options):
    return rehearse.world(files or finished(), rehearse.compiled(SCRIPTS), creation_kit() / "Data" / "Skyrim.esm",
                          clamp=True, **options)


@functools.lru_cache(maxsize=1)
def begins():
    """The land of the first day by the rules."""
    return rules().start()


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
        """The rows and globals that are not those of the rules. A row of the script has an m before its name."""
        made, script = self.by_the_rules(), rehearse.compiled(("SIFabric",))["SIFabric"]
        rows = [name[1:] for name in script.properties if name.startswith("m")]
        found = [name for name in rows if list(self.books["m" + name]) != list(getattr(made, name))]
        shown = {land.NAMED(town, what): made.sign[len(land.WHAT) * t + i]
                 for town, t in land.TOWNS.items() for i, what in enumerate(land.WHAT)}
        return found + [name for name, value in shown.items() if self.game.find(name).value != value]


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [row for row in esp.load(finished()[NAME]).records if row.id >> 24 == 1]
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
        first word of a talk and the open window everybody reads globals. Only SIWares asks for the day, in the timer
        that follows its News(). Conditions could ask a script as well."""
        asking = set()
        for name in set(SCRIPTS) - set(land.SCRIPTS):
            text = (SOURCES / f"{name}.psc").read_text(encoding="ascii")
            books = re.findall(r"(?im)^(?:SIFabric|SIFabricClock)\s+Property\s+(\w+)", text)
            inside = None
            for row in text.splitlines():
                inside = (re.match(r"(?i)(?:\w+(?:\[\])?\s+)?(?:Function|Event)\s+(\w+)", row) or [None, inside])[1]
                if inside and any(re.search(rf"(?i)\b{book}\.", row.split(";")[0]) for book in books):
                    asking.add((name, inside))
        self.assertLessEqual(asking, {("SIWares", "OnUpdate")})
        asked = {esp.read_condition(data)[0] for row in self.rows for tag, data in row.fields if tag == b"CTDA"}
        self.assertTrue(asked)
        self.assertFalse(asked & {"GetVMQuestVariable", "GetVMScriptVariable", 629, 630})

    def test_whoever_has_news_to_hear_is_told(self):
        """SIStreet does not say itself when a part is forgotten, because its properties are Hidden."""
        scripts, told, waiting = rehearse.compiled(SCRIPTS), set(), set()
        for row in self.rows:
            if row.kind == b"QUST" and row.first(b"VMAD"):
                for item in esp.read_scripts(row.kind, row.first(b"VMAD")).scripts:
                    if item.name == "SIStreet":
                        told = {int(form) for form in item.properties.values()}
                    elif scripts[item.name].function("news"):
                        waiting.add(row.id)
        self.assertEqual(told, waiting)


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
        for files in (finished(), asleep()):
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


def asleep():
    """The finished mod with a clock that never begins, so the land stands still."""
    contents = esp.load(finished()[NAME])
    altered("SIFabricClock", b"DNAM", lambda data: bytes([data[0] & ~esp.START]) + data[1:])(
        {row.name: row for row in contents.records})
    return {**finished(), NAME: esp.dump(contents)}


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
                for files in (finished(), asleep()):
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


@contextmanager
def with_the_land():
    """whole_mod.play() with the mod above."""
    scripts = tuple(dict.fromkeys((*session_land.TEST.scripts, *land.SCRIPTS)))
    with patch.object(whole_mod, "finished", finished), patch.object(session_land.TEST, "scripts", scripts):
        yield


@unittest.skipUnless(creation_kit() and session_land.RELEASE.is_dir(), "needs the Creation Kit and the first package")
class SessionTests(unittest.TestCase):
    def test_the_session_holds(self):
        with with_the_land():
            failed, log, _ = whole_mod.play("land")
        self.assertEqual(failed, [])
        self.assertEqual(log.lower().count("land,day,"), len(session_land.STEPS))
        self.assertEqual(log.lower().count("|picture|"), len(session_land.SHOWS))

    def test_a_smith_without_his_rest_is_slow_whatever_the_land_does(self):
        """As in the first two live sessions, where Skyrim's five seconds after a talk looked like the work of the land.
        Now the same talk with the land asleep is just as slow, so only the missing rest is reported."""
        finished()  # The change is only for the session's own script
        with with_the_land(), rewritten(lambda scripts: scripts["SILandTest"].function("Depart"), 8.0, 1.0):
            failed, log, _ = whole_mod.play("land")
        self.assertEqual(failed, ["He had his rest before each talk but one"])
        said = dict(re.findall(r"land,talk,(\w+),([\d.]+)", log.lower()))
        self.assertGreater(min(float(said[name]) for name in ("reckoning", "alone", "away")), 1.5)

    def test_a_land_that_joins_on_a_wrong_day_is_noticed(self):
        """Its people would remember other days than those of the calendar, and paydays would fall on another weekday."""
        with with_the_land(), rewritten(lambda scripts: scripts["SIFabricClock"].function("Join"), 7, 5):
            failed, *_ = whole_mod.play("land")
        self.assertTrue(any("last Sundas" in claim for claim in failed), failed)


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
