"""The story of a robbery in the simulated game, and a judge that notices whatever is wrong with it.

Most of these tests need Skyrim and its Creation Kit, because the whole mod is built and played."""

from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
from io import StringIO
import math
import struct
import unittest
from unittest.mock import patch

from integration import esp, rehearse, session_days as days, shops
from integration.branch_plugin import IDS, NAME
from integration.build_counter import installed_game
from integration.fake_forms import ObjectReference
from integration.vm import native
from tests import silence
from tests.test_integration_compile import creation_kit


def judged(log):
    """The number of claims that fail, and what the judge has said about them."""
    with redirect_stdout(StringIO()) as told:
        failed = days.judge(log)
    return failed, [line[6:] for line in told.getvalue().splitlines() if line.startswith("FAILS")]


def replace(row, start):
    """Give a record's DATA another beginning: the value of a thing, or how far east something stands."""
    row.fields = [(tag, start + data[len(start):] if tag == b"DATA" else data) for tag, data in row.fields]


class PriceTests(unittest.TestCase):
    def test_the_window_asks_what_the_story_says(self):
        for percent, asks in ((100, 76), (125, 100), (320, 228), (507, 380)):
            self.assertEqual(days.price(days.SWORD, percent, 20.0), asks)
        for percent, asks in ((100, 78), (125, 102), (190, 155), (320, 233), (507, 388)):  # At speech 15
            self.assertEqual(days.price(days.SWORD, percent, 15.0), asks)
        self.assertEqual([days.price(days.PICKAXE, 100, speech) for speech in (15.0, 20.0)], [16, 15])

    def test_the_copy_is_the_one_that_the_script_picks(self):
        def script(percent):  # SIShops.Step
            i = len(shops.STEPS) - 1
            while i > 0 and 2 * percent < shops.STEPS[i] + shops.STEPS[i - 1]:
                i -= 1
            return shops.STEPS[i]
        self.assertEqual([days.step(n) for n in range(100, 601)], [script(n) for n in range(100, 601)])


class PlanTests(unittest.TestCase):
    """The judge reads people.json as Skyrim reads the packages."""

    def test_everybody_has_the_business_of_his_state_and_hour(self):
        plan = days.Days()
        for who, hour, state, package in (
                ("Brokk", 7.8, (1, 0), "SIPackWait"), ("Brokk", 9.2, (1, 0), "SIPackAsk"),
                ("Brokk", 9.2, (0, 1), "SIPackForeman"), ("Asgrim", 19.6, (0, 1), "SIPackSupper"),
                ("Asgrim", 19.6, (0, 0), "SIPackCamp"), ("Flavian", 2, (2, 0), "SIPackBed"),
                ("Flavian", 12.2, (2, 0), "SIPackField"), ("Asgrim", 12.2, (2, 0), "SIPackHunt"),
                ("Hallbera", 10.2, (2, 0, 1), "SIPackSell"), ("Hallbera", 10.2, (2, 0, 0), "SIPackBeg"),
                ("Hallbera", 10.2, (4, 0, 1), "SIPackBeg"), ("Hallbera", 3, (3, 0), "SIPackAway"),
                ("Ketil", 19.7, (), "SIPackCoin"), ("Solveig", 4, (), "SIPackSleep"), ("Skarde", 4, (), "01A733")):
            with self.subTest(who, hour=hour, state=state):
                self.assertEqual(plan.package(who, hour, *state), package)

    def test_a_place_is_a_room_or_the_ground_around_a_mark(self):
        plan = days.Days()
        for who, package, at, there in (
                ("Asgrim", "SIPackSupper", (0x01605E, 9999, 0), True),
                ("Asgrim", "SIPackSupper", (0, 124, -722), False),
                ("Brokk", "SIPackAsk", (plan.BANK, 100, 500), True), ("Brokk", "SIPackAsk", (0, 24762, -5585), False),
                ("Hallbera", "SIPackBeg", (0, 25290, -7790), True), ("Hallbera", "SIPackBeg", (0, 25290, -7000), False),
                ("Flavian", "SIPackDig", (0, 12890, -5642), True), ("Flavian", "SIPackBed", (0, 12700, -6100), True),
                ("Flavian", "SIPackBed", (0, 13665, -5788), False)):
            with self.subTest(who, package=package, at=at):
                self.assertEqual(plan.there(who, package, *at), there)


@unittest.skipUnless(creation_kit(), "needs Skyrim and the Creation Kit's compiler")
class StoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripts, name_it = rehearse.compiled(days.TEST.scripts), days.with_journal

        def keep(data):
            cls.package = data
            return name_it(data)

        with patch.object(days, "with_journal", keep):
            cls.files = days.files(cls.scripts, pictures=False)
        cls.log = cls.play()

    @classmethod
    def play(cls, files=None, scripts=None, **options):
        """What the script writes in the simulated game."""
        made = rehearse.world(files or cls.files, scripts or cls.scripts, installed_game() / "Data" / "Skyrim.esm",
                              **{**days.TEST.simulated, **options})
        days.prepare(made)
        lines = rehearse.finish(made.game, 5000)["skyrimindustry"]
        made.game.audit()
        return "\n".join(lines)

    def changed(self, change):
        """The files with a change to the mod's plugin: change(records by number)."""
        found = esp.load(self.files[NAME])
        change({row.id & 0xFFFFFF: row for row in found.records})
        return {**self.files, NAME: esp.dump(found)}

    def test_every_claim_holds(self):
        self.assertEqual(judged(self.log), (0, []))
        self.assertEqual(len(days.PICTURES), 20)

    def test_the_command_says_so_too(self):
        with patch.object(days.TEST, "files", lambda scripts: self.files):
            with redirect_stdout(StringIO()) as told:
                code, log = rehearse.play("days")
        self.assertEqual((code, log), (0, self.log), told.getvalue())

    def test_neither_chance_nor_speed_changes_the_story(self):
        """People whom nobody sees stand still, are there at once or walk. A PC may draw ten pictures in a second, and
        most calls of the engine wait for the next one."""
        for options in (dict(seed=1), dict(unseen=0, frame=Fraction(1, 10)), dict(unseen=math.inf, hour=13)):
            with self.subTest(**options):
                self.assertEqual(judged(self.play(**options)), (0, []))

    def test_the_mod_differs_from_the_package_only_by_the_name_of_its_town(self):
        found = {row.id: row for row in esp.load(self.files[NAME]).records}
        quest = found[0x01000000 | IDS["SIBranchQuest"]]
        attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
        self.assertEqual(attached.scripts[0].properties.pop("Tag"), days.TOWN)
        for row in esp.load(self.package).records:
            if row.id == quest.id:
                self.assertEqual(esp.read_scripts(row.kind, row.first(b"VMAD")), attached)
                row.fields = [field for field in row.fields if field[0] != b"VMAD"]
                quest.fields = [field for field in quest.fields if field[0] != b"VMAD"]
            self.assertEqual(vars(row), vars(found[row.id]))

    def test_a_view_needs_something_that_a_script_can_name(self):
        """Skyrim leaves a property empty that names a temporary object, and only its log says so."""
        for name, reason in (("ClerkLedger", "ClerkLedger is not persistent"), ("013989", "needs a objectreference"),
                             ("103CC2", "has to be persistent"), ("Nowhere", "invalid literal")):
            with self.subTest(name), patch.dict(days.VIEWS, {"hall": (name, 0, 0, 0, 0)}), patch(
                    "integration.assembly.build", lambda *_: {NAME: self.package}):
                with self.assertRaisesRegex(ValueError, reason):
                    days.files(self.scripts, pictures=False)

    # Broken builds

    def test_a_copy_with_a_wrong_value_is_noticed(self):
        def dearer(rows):
            replace(next(row for row in rows.values() if row.name == "SIIronSword130"), struct.pack("<I", 34))
        failed, told = judged(self.play(self.changed(dearer)))
        self.assertEqual((failed, told[0]), (1, "Day 5, Iron Sword at 125%: one costs 100  [1 for 103, worth 34]"))

    def test_somebody_in_the_wrong_place_is_noticed(self):
        def aside(rows):  # Hallbera's seat at the foot of the stairs
            replace(rows[days.plans()["BegSeat"]], struct.pack("<f", 23290))
        failed, told = judged(self.play(self.changed(aside)))
        self.assertEqual([line.split(" at")[0] for line in told], ["Day 5", "Day 6", "Day 7", "Day 10"])
        self.assertIn("Hallbera is not where SIPackBeg leads", told[0])

    def test_one_coin_too_many_is_noticed(self):
        scripts = deepcopy(self.scripts)
        scripts["SIBranch"].properties["wage"].getter.code[0][1][0] = 151
        failed, told = judged(self.play(scripts=scripts))
        self.assertGreater(failed, 10)
        self.assertIn("owed is 751 in the game, 750 in the model", told[0])
        self.assertRegex(told[1], r"^Day 1 at 9:.., nobody has been paid: the books  \[wages 751 instead of 750\]$")

    # Altered logs

    def rows(self):
        return [line.split(",") for line in self.log.splitlines()]

    def test_every_figure_counts(self):
        """Much more of anything, in the last line of each sort. What a merchant wore before the talk and how often
        somebody tried the door is only told, and in a room nobody asks for the place."""
        told, rows = {("window", 5), ("person", 5), ("person", 6), ("door", 4), ("caught_up", 3)}, self.rows()
        last = {row[1].lower(): i for i, row in enumerate(rows)
                if row[0] == "days" and row[1].lower() not in ("glance", "wears", "purse")}
        self.assertEqual(set(last), {"window", "stop", "pockets", "boxes", "books", "person", "door", "gift", "travel",
                                     "caught_up", "done"})
        for kind, at in last.items():
            for column in range(4 if kind == "person" else 3, len(rows[at])):  # Behind the names
                line = [*rows[at][:column], "1000" + rows[at][column].lstrip("-"), *rows[at][column + 1:]]
                failed, _ = judged("\n".join(map(",".join, [*rows[:at], line, *rows[at + 1:]])))
                with self.subTest(kind, column=column, line=",".join(line)):
                    self.assertEqual(bool(failed), (kind, column) not in told)

    def test_the_bank_has_a_minute_for_38_days_and_ten_seconds_for_a_week(self):
        """The last line of the kind is about an hour of the same day, and that is not counted."""
        rows = self.rows()
        times = {int(row[2]): i for i, row in enumerate(rows) if row[1:2] == ["caught_up"]}
        self.assertEqual(sorted(times), [0, 1, 3, 38])
        for days, seconds, fails in ((38, 60.5, 1), (38, 59.5, 0), (3, 10.5, 1), (3, 9.5, 0), (0, 99, 0)):
            changed = [*rows[:times[days]], [*rows[times[days]][:3], str(seconds)], *rows[times[days] + 1:]]
            with self.subTest(days=days, seconds=seconds):
                self.assertEqual(judged("\n".join(map(",".join, changed)))[0], fails)
        self.assertEqual(judged(self.log.replace("caught_up,38", "caught_up,37"))[0], 1)

    def test_the_purse_begins_with_what_a_new_player_owns(self):
        self.assertIn("days,purse,2140", self.log)
        for line in ("days,purse,2000", "days,gift,1"):  # Another sum, and none
            failed, told = judged(self.log.replace("days,purse,2140", line))
            self.assertEqual((failed, told[0][:27]), (1, "The customer has paid what "))

    def test_guests_may_listen_to_a_bard(self):
        """While he sings, the stock game gives them a package of its own and takes them out of their chairs."""
        rows = self.rows()
        crew = [row for row in rows if row[1:3] == ["person", "again"] and int(row[3]) < 4]
        for number, row in zip(range(0x108EDC, 0x108EE0), crew):
            self.assertEqual(int(row[4]), 0x01605E)
            row[7] = str(number)
        self.assertEqual(judged("\n".join(map(",".join, rows))), (0, []))
        crew[1][4] = str(0x0133C6)  # But only in the inn to which they wanted to go
        failed, told = judged("\n".join(map(",".join, rows)))
        self.assertEqual(failed, 1)
        self.assertIn("Asgrim follows 108EDD instead of SIPackSupper", told[0])

    def test_a_door_that_somebody_else_is_using_is_tried_again(self):
        """Skyrim ignored the player once, a moment after Brokk had gone through."""
        ignored, use = [], ObjectReference.Activate

        def activate(door, game, who: "ObjectReference", default_only: "Bool" = False) -> "Bool":
            if who is game.player and door.leads_to and len(ignored) < 2:
                ignored.append(door)
                return False
            return use(door, game, who, default_only)

        with patch.object(ObjectReference, "Activate", native(activate)):
            log = self.play()
        self.assertEqual((len(ignored), judged(log)), (2, (0, [])))
        self.assertIn("days,door,in,1,3", log)

    def test_the_door_is_watched_by_the_clock(self):
        for name in ("morning", "evening"):
            seen = [row for row in self.rows() if row[1:3] == ["Glance", name]]
            self.assertGreater(len(seen), 20)
            for lock in "10":  # It is never opened, or never closed
                rows = [[*row[:4], lock, *row[5:]] if row in seen else row for row in self.rows()]
                self.assertTrue(judged("\n".join(map(",".join, rows)))[0], (name, lock))

    def test_a_log_that_ends_early_or_lacks_a_line_fails_without_a_crash(self):
        lines = self.log.splitlines()
        for end in range(0, len(lines), 7):
            failed, told = judged("\n".join(lines[:end]))
            self.assertTrue(failed and all(told), end)
        for at in range(len(lines)):
            failed, _ = judged("\n".join([*lines[:at], *lines[at + 1:]]))
            if lines[at].startswith(("days,stop", "days,window", "days,person", "days,pockets", "days,done")):
                self.assertTrue(failed, lines[at])

    def test_the_story_never_keeps_silent_for_long(self):
        """session.py closes Skyrim after two minutes without a line."""
        with patch.object(days.TEST, "files", lambda scripts: self.files), silence.measured() as longest:
            with redirect_stdout(StringIO()):
                rehearse.play("days")
        self.assertLess(longest[0][0], silence.MOST)

    def test_every_bedroll_has_to_follow_its_mark(self):
        rows = [row if row[1:2] != ["person"] or int(row[3]) > 3 else [*row[:-1], "0"] for row in self.rows()]
        failed, told = judged("\n".join(map(",".join, rows)))  # None of them ever goes
        self.assertEqual((failed, len(told)), (4, 4))
        self.assertIn("Flavian's bedroll is there, its mark away", told[0])


if __name__ == "__main__":
    unittest.main()
