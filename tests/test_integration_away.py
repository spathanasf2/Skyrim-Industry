"""The bank after days on which nobody was there, with Skyrim's own order of turns: how long it works on them while
others ask it, and that its books are right to the last coin.

In the live sessions of 27 December 2026 it was at work for minutes. fake_turns.py and Free() in SIBranch.psc say why.
"""

from contextlib import redirect_stdout
import copy
from fractions import Fraction
from io import StringIO
import random
import re
import unittest
from unittest.mock import patch

from integration import live, pex, rehearse, takeover
from integration.fake_game import FakeGame, Quest
from integration.fake_turns import LOCKED_OUT, Turns
from integration.pex import Property, Variable
from integration.session import PRIVATE
from integration.vm import single
from tests.small_town import Town
from tests.test_integration_compile import creation_kit
from tests.test_integration_vm import function, script


PICTURE = Fraction(16, 1000)  # Seconds. So long takes one in every live session
SOON = 24 * 5 + 3  # Hours after the first evening at eight. It is eleven in the morning, and the porter is on his way
CROWD = 12  # Callers. After three days away nine to twelve waited in the simulated session "land"
MOST = 3 * CROWD
INSTALLED = PRIVATE.parent / "releases" / "town-4b"
ALL = 10 ** 6
# A caller has to be a script of its own. It enters the bank while the bank's own thread is outside to count a box
VISITOR = script("SIVisitor", function("Bool Function Ask()", """
    callmethod Refresh ::Bank_var ::temp0
    return ::temp0""", "Bool ::temp0"), fields=[Variable("::Bank_var", "SIBranch")],
                 properties=[Property("Bank", "SIBranch", "::Bank_var")])


class Watched(Turns):
    """Counts the pictures in which whoever has the books was locked out of the script."""

    owner, stood, shown = None, 0, None

    def step(self, thread):
        super().step(thread)
        if not self.instance(self.find("SIBranchQuest"), "SIBranch")["busy"]:
            self.owner = None
        elif not self.owner:
            self.owner = thread

    def turn(self, favourite=None):
        if self.frame and self.clocks["real"] != self.shown:
            self.shown = self.clocks["real"]
            self.stood += bool(self.owner and self.owner.wake and self.owner.rank == LOCKED_OUT)
        return super().turn(favourite)


class Visitors:
    """So many callers who want the bank to look at its boxes, half a second after each answer once more."""

    def __init__(self, town, count, seed=0):
        self.town, self.dice = town, random.Random(seed)
        self.asked, self.waits, self.refused = [None] * count, [], 0
        self.again = [self.now + Fraction(self.dice.randrange(1000), 1000) for _ in range(count)]

    @property
    def now(self):
        return self.town.game.clocks["real"]

    def call(self):
        for i, thread in enumerate(self.asked):
            if thread and thread.done:
                self.waits.append(self.now - self.again[i])
                self.refused += not thread.result
                self.asked[i], self.again[i] = None, self.now + Fraction(1, 2)
            elif not thread and self.now >= self.again[i]:
                self.asked[i], self.again[i] = self.town.game.start(self.town.game.find(f"visitor {i}"), "Ask"), self.now


def let(town, seconds, visitors=None, until=lambda: False):
    """Real seconds go by, or fewer if something is so before. Returns how many."""
    game = town.game
    began, end = game.clocks["real"], game.clocks["real"] + Fraction(seconds)
    while game.clocks["real"] < end and not until():
        if visitors:
            visitors.call()
        if not game.turn():
            game.pass_time(("real", end))
    return float(game.clocks["real"] - began)


def up_to_date(town):
    """Whether the bank has worked off every hour and nobody has the books."""
    game, row = town.game, town.branch
    return not row["busy"] and row["hour"] >= int(game.clocks["game"]) - row["epoch"]


def away(town, days, visitors=None):
    """That many days go by, each in a tenth of a second, as in the live sessions. The clock rings once for each."""
    town.game.frame = PICTURE
    for _ in range(days):
        town.jump(24)
        let(town, Fraction(1, 10), visitors)


def before(scripts):
    """The same, but whoever waits looks ten times a second, and so does Wake(), as until 27 December 2026."""
    scripts = {**scripts, "SIBranch": copy.deepcopy(scripts["SIBranch"])}
    for name, op, old, new in ("Free", "fadd", single(0.1), 0.0), ("Wake", "callmethod", 0.0, 5.0):
        code = scripts["SIBranch"].function(name).code
        row, = (i for i, (kind, args) in enumerate(code) if kind == op and args[-1] == old)
        code[row] = op, [*code[row][1][:-1], new]
    return scripts


def town(change=lambda scripts: scripts):
    """The small town with its people on the fifth day, after some deals. Up to here no call takes time."""
    compiled = rehearse.compiled
    with patch.object(rehearse, "FakeGame", Watched), \
            patch.object(rehearse, "compiled", lambda names: change({**compiled(names), "SIVisitor": VISITOR})):
        found = Town(SOON, people=True, clamp=True)
    for i in range(MOST):
        found.game.attach(found.game.add(Quest(f"visitor {i}", running=True)), "SIVisitor", Bank=found.quest)
    found.ask("Deposit", "me", 700)
    return found


class TurnTests(unittest.TestCase):
    """The rules of fake_turns.py on a script with one room. They need nothing that belongs to Skyrim."""

    ROOM = script(
        "Room", function("Function Come()", """
            callstatic Utility WaitMenuMode ::NoneVar 0.1
            callstatic Debug Trace ::NoneVar "in" 0"""),
        function("Function Count(Int to)", """
            top:
            cmp_lt more n to
            jmpf more done
            iadd n n 1
            jmp top
            done:
            callstatic Debug Trace ::NoneVar "counted" 0""", "Int n, Bool more"))

    def pictures(self, kind, calls, limit=60):
        """How many lines are written in each picture, up to the last one."""
        game = kind([self.ROOM], frame=PICTURE)
        room = game.add(Quest("room", running=True))
        game.attach(room, "Room")
        for name, *args in calls:
            game.start(room, name, *args)
        rows = []
        for picture in range(limit):
            while game.clocks["real"] < (picture + 1) * PICTURE:
                if not game.turn():
                    game.pass_time(("real", (picture + 1) * PICTURE))
            rows.append(len(game.traces) - sum(rows))
        self.assertEqual(game.threads, [])
        return rows[:max(i for i, row in enumerate(rows) if row) + 1]

    def test_one_gets_in_with_each_picture(self):
        come = [("Come",)] * 5
        self.assertEqual(self.pictures(FakeGame, come), [0] * 8 + [5])
        self.assertEqual(self.pictures(Turns, come[:1]), [0] * 8 + [1])
        self.assertEqual(sum(self.pictures(Turns, come)), 5)
        self.assertEqual(max(self.pictures(Turns, come)), 1)

    def test_whoever_counts_keeps_the_others_out(self):
        """Two hundred instructions in each picture. Those who come back meanwhile are let in after that, one by one."""
        self.assertEqual(len(self.pictures(Turns, [("Count", 500)])), 11)  # Four in each round of the loop
        rows = self.pictures(Turns, [("Come",), ("Come",), ("Count", 1000)])  # It is the third who gets in
        self.assertEqual((rows[:22], rows[22]), ([0] * 22, 1))
        self.assertEqual((sum(rows), max(rows)), (3, 1))


class AwayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs the Creation Kit's compiler and script sources")
        cls.start = town()

    def test_a_week_takes_seconds_however_many_ask(self):
        """And whoever asks gets an answer. The bank hardly ever stands before its own door."""
        for days, limit in (3, 5), (7, 10), (38, 60):
            for count, seed in (0, 0), (1, 0), (8, 0), (8, 1), (CROWD, 2), (CROWD, 3), (MOST, 4):
                with self.subTest(days=days, count=count, seed=seed):
                    here = self.start.copy()
                    visitors = Visitors(here, count, seed)
                    away(here, days, visitors)
                    took = let(here, 2 * limit, visitors, lambda: up_to_date(here))
                    self.assertLess(took, limit)
                    self.assertLess(here.game.stood * PICTURE, limit / 2)
                    let(here, 10, visitors)
                    self.assertGreaterEqual(len(visitors.waits), count)
                    self.assertEqual(visitors.refused, 0)
                    here.game.frame = 0
                    self.assertEqual(here.faults(), [])

    def test_ten_looks_a_second_kept_the_bank_outside(self):
        """What Skyrim has shown. Whoever looks comes back with the eighth picture, so eight callers have one each, and the
        bank has none until they give up."""
        old = town(before)
        for seed in range(4):
            here = old.copy()
            visitors = Visitors(here, 8, seed)
            away(here, 7, visitors)
            took = let(here, 60, visitors, lambda: up_to_date(here))
            with self.subTest(seed=seed):
                self.assertGreater(took, 10)
                self.assertGreater(here.game.stood * PICTURE, 0.8 * took)

    def test_a_save_in_the_middle_goes_on(self):
        here = self.start.copy()
        here.carry("gold", -ALL, "VaultBox")
        visitors = Visitors(here, 8)
        away(here, 7, visitors)
        for moment in range(24):
            let(here, Fraction(1, 9), visitors)
            again = here.loaded()
            with self.subTest(moment=moment, hour=again.branch["hour"], busy=again.branch["busy"]):
                let(again, 20, Visitors(again, 4, seed=moment))
                self.assertTrue(up_to_date(again))
                again.game.frame = 0
                self.assertEqual(again.faults(), [])

    def test_a_robbery_while_it_works(self):
        """Out of the strongbox, the crate and a pocket, at any moment. The bank finds it at its next look."""
        hours = set()
        for moment in range(24):
            here = self.start.copy()
            visitors = Visitors(here, 8, seed=moment)
            away(here, 7, visitors)
            let(here, Fraction(moment, 9), visitors)
            hours.add(here.branch["hour"])
            for what, box in ("gold", "VaultBox"), ("iron", "ForgeBox"), ("gold", "Asgrim"), ("gold", "Brokk"):
                here.carry(what, -ALL, box)
            with self.subTest(moment=moment, hour=here.branch["hour"]):
                let(here, 15)
                here.game.frame = 0  # From here on no call takes time
                here.game.play(1)
                self.assertEqual(here.faults(), [])
                here.game.play(24 * 3)
                self.assertEqual(here.faults(), [])
        self.assertGreater(len(hours), 3)

    @unittest.skipUnless(INSTALLED.is_dir(), "needs the package of town-4b")
    def test_a_save_of_the_installed_release_goes_on(self):
        """Made while its bank was at work, by a thread that goes on with its old lines."""
        with_old = {"SIBranch": pex.read(takeover.release(INSTALLED, heavy=False)[1]["SIBranch"])}
        old, new = town(lambda scripts: {**scripts, **with_old}), list(self.start.game.program.scripts.values())
        self.assertNotIn("taken", [name for _, name in old.branch.values])
        visitors = Visitors(old, 8, seed=3)
        away(old, 7, visitors)
        for moment in range(12):
            let(old, Fraction(1, 5), visitors)
            again = old.copy(old.game.load(new))
            again.past, again.game.logs["skyrimindustry"] = old.journal(), []
            with self.subTest(moment=moment, hour=again.branch["hour"], busy=again.branch["busy"]):
                let(again, 40, Visitors(again, 4, seed=moment))
                self.assertTrue(up_to_date(again))
                again.game.frame = 0
                self.assertEqual(again.faults(), [])


class SessionTests(unittest.TestCase):
    """The live session "days" with the whole mod and the land in it."""

    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs the installed game and its Creation Kit")

    def test_it_goes_on_talking_while_the_bank_lets_nobody_in(self):
        """The runner takes two minutes without a line for a hang."""
        test = live.find("days")
        scripts = rehearse.compiled(test.scripts)
        with patch.object(rehearse, "FakeGame", Turns):
            game = rehearse.prepared(test, test.files(scripts, pictures=False), scripts, frame=PICTURE).game
        lines, times = game.logs.setdefault("skyrimindustry", []), []
        game.settle()
        somebody = game.start(game.find("SIBranchQuest"), "HourNow")
        game.instance(game.find("SIBranchQuest"), "SIBranch").holder = somebody  # And never comes out again
        somebody.wake = "real", ALL
        days = game.find("SIDaysQuest")
        for name, *args in ("GotoState", "Playing"), ("CatchUp", 38):
            game.start(days, name, *args)
        while game.clocks["real"] < 90:
            if not game.turn():
                game.pass_time(("real", 90))
            times += [float(game.clocks["real"])] * (len(lines) - len(times))
        self.assertEqual(lines, [f"days,waiting,{left}" for left in (14, 13, 12, 11)])
        self.assertLess(max(b - a for a, b in zip([0, *times], times)), 21)

    def test_the_story_holds_with_skyrims_order_of_turns(self):
        """After the 38 days before its end the bank once needed two minutes."""
        with patch.object(rehearse, "FakeGame", Turns), redirect_stdout(StringIO()) as screen:
            code, log = rehearse.play("days", frame=PICTURE)
        self.assertEqual(code, 0, [line for line in screen.getvalue().splitlines() if line.startswith("FAILS")])
        self.assertLess(float(re.search(r"days,caught_up,38,([\d.]+)", log)[1]), 30)


if __name__ == "__main__":
    unittest.main()
