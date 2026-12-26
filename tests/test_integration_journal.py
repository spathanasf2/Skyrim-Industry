"""Journals written by the model itself, first unchanged and then with one fault each."""

from collections import Counter
import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from branch import FLAVIAN, HALLBERA, OPENING, Branch
from integration.journal import (BOOKS, BOXES, FIGURES, LOSSES, MISSING, join, lives, main, outside, repeat, replay,
                                 rows)

STAMP = "[12/24/2026 - 01:02:03PM] "


class Game:
    """Several branches on one clock, writing the lines that the real scripts write."""

    def __init__(self, *names):
        self.branches, self.missing, self.lines = {name: Branch(people=False) for name in names}, Counter(), []
        self.purse, self.hours = [3000, 60, 12], 0
        self.say("begin", *self.purse, 18.5)

    def say(self, name, *values):
        self.lines.append(",".join(["battery", name, *map(str, values)]))

    def do(self, name, what, amount=1):
        branch = self.branches[name]
        before = branch.coin_in, branch.iron_in, branch.sword_in
        if what in BOXES:
            done = branch.outside(what, amount) or amount
            loss = name, MISSING[what]
            self.missing[loss] -= amount
        else:
            done = branch.buy_sword() if what == "buy_sword" else getattr(branch, what)(amount)
            done = done[0] if isinstance(done, tuple) else done
        after = branch.coin_in, branch.iron_in, branch.sword_in
        self.purse = [held + a - b for held, a, b in zip(self.purse, before, after)]
        if done:
            self.lines.append(f"{name},{branch.hour},{what},{done}")
        self.say("did", name, what, done)
        return done

    def forward(self, hours):
        self.hours += hours
        for name, branch in self.branches.items():
            for hour in range(branch.hour + 1, branch.hour + hours + 1):
                branch.advance_to(hour)
                if hour % 24 == 0:
                    for loss in LOSSES:
                        self.missing[name, loss] = max(0, self.missing[name, loss])
                if hour % 24 == 7 and branch.sword_at == 100 and not branch.out:
                    self.missing[name, "missing_goods"] = self.missing[name, "missing_pit"] = 0
                if hour % 24 == 8 and branch.sword_at == 100 and branch.paid_day == branch.hour // 24 + 1:
                    if not branch.rescue:
                        self.missing[name, "missing_takings"] = 0
                if hour % 24 == 20:
                    page = [int(branch._row[key] if key in branch._row else getattr(branch, key)) for key in FIGURES]
                    page += [getattr(branch, key) for key in OPENING] + [self.missing[name, loss] for loss in LOSSES]
                    self.lines.append(",".join([name, str(hour), "books", *map(str, page)]))

    def boxes(self):
        for name, b in self.branches.items():
            held = [max(0, getattr(b, box)) for box in BOXES for _ in "ab"]
            self.say("boxes", name, 1, *held, 0)


def battery():
    """The course of SIBattery in small. Returns the text of the first log and of the second."""
    game = Game("quiet", "robbed", "trader", "crowd")
    game.do("robbed", "vault", -800)
    game.do("robbed", "deposit", 200)
    game.do("trader", "vault", -1000)  # The smith buys from strangers only while wages are late
    game.forward(60)
    game.do("trader", "forge_iron", -25)
    game.do("trader", "sell_iron", 5)
    game.do("trader", "deposit", 500)
    game.do("trader", "vault", -300)
    game.forward(20)
    game.do("trader", "buy_sword")
    game.do("trader", "withdraw", 300)
    game.forward(6)
    for goods in ("forge_iron", "forge_sword"):  # The captain takes swords only when some are late
        game.do("trader", goods, -getattr(game.branches["trader"], goods))
    game.forward(14)
    game.do("trader", "deliver_swords", 12)
    before = game.purse[0]
    paid = sum(game.do("crowd", "deposit", 7) for _ in range(4))
    taken = sum(game.do("crowd", "withdraw", 5) for _ in range(4))
    game.say("crowd", before, game.purse[0], paid, taken, 0)
    game.forward(44)
    game.boxes()
    game.say("save", game.hours, game.purse[0])
    cut = len(game.lines)
    game.say("after", game.hours, game.purse[0])
    game.forward(48)
    game.boxes()
    game.say("done", *game.purse, 0, 1.25)
    text = [STAMP + line for line in game.lines]
    return "\n".join(text), "\n".join(text[cut:])


FIRST, SECOND = battery()


def altered(old, new, count=1):
    if FIRST.count(old) < count:
        raise AssertionError(f"{old} is not in the log")
    return rows(FIRST.replace(old, new, count))


class JournalTests(unittest.TestCase):
    def test_true_journal_has_no_differences(self):
        found = replay(rows(FIRST))
        self.assertEqual(set(found), {"quiet", "robbed", "trader", "crowd"})
        self.assertEqual([line for lines in found.values() for line in lines], [])

    def test_gift_counts_against_thefts_of_the_same_day_only(self):
        game = Game("town")
        game.do("town", "vault", 300)
        game.do("town", "vault", -100)
        game.forward(20)
        game.do("town", "vault", 50)
        game.forward(30)
        game.do("town", "vault", -70)
        game.forward(20)
        text = "\n".join(game.lines)
        self.assertEqual(replay(rows(text)), {"town": []})
        found = [line.split(",")[-len(LOSSES)] for line in game.lines if ",books," in line]
        self.assertEqual(found, ["-200", "0", "70"])
        # The real script marks what happened before the first midnight
        early = text.replace("town,0,", "town,-1,").replace(",-200,0,0,0", ",0,0,0,0")
        self.assertEqual(replay(rows(early)), {"town": []})

    def test_a_theft_that_has_done_no_harm_is_forgotten(self):
        """An ingot from the pit with the first morning on which a sword costs what it should, a few coins from the cash
        box with the payday that goes well in spite of it, and what is missing from the strongbox never."""
        game = Game("town")
        game.forward(33)
        game.do("town", "mine", -5)
        game.do("town", "mine_iron", -1)
        game.do("town", "vault", -20)
        game.forward(24 * 4)
        self.assertEqual(replay(rows("\n".join(game.lines))), {"town": []})
        found = [line.split(",")[-len(LOSSES):] for line in game.lines if ",books," in line]
        self.assertEqual(found[1:], [["20", "5", "0", "1"]] * 2 + [["20", "5", "0", "0"], ["20", "0", "0", "0"]])

    def test_a_theft_is_remembered_as_long_as_swords_are_dear(self):
        """At whatever hour between two paydays somebody robs a box, once or on four days. Else nobody could tell him
        who asks at noon why a sword costs so much."""
        for box, clocks in (("mine_iron", range(24)), ("forge_iron", range(24)), ("forge_sword", range(24)),
                            ("mine", range(12, 19, 2)), ("pack", (10, 11))):
            for first in range(8, 12):
                for clock in clocks:
                    for times in (1, 4):
                        self.rob(box, first, clock, times)

    def rob(self, box, first, clock, times):
        game, dear = Game("town"), 0
        branch = game.branches["town"] = Branch()
        for day in range(first, first + 30):
            for hour in sorted((24 * day + clock, 24 * day + 11)):
                game.forward(hour - game.hours)
                if hour % 24 == clock and day < first + times and getattr(branch, box) > 0:
                    if box == "pack":
                        branch.take(branch.pack, box)
                    else:
                        game.do("town", box, -getattr(branch, box))
                if hour % 24 == 11 and branch.sword_at > 100:
                    dear += 1
                    known = branch.load_gone if box == "pack" else game.missing["town", MISSING[box]]
                    self.assertGreater(known, 0, (box, first, clock, times, day))
        self.assertTrue(dear or box == "mine", (box, first, clock, times))  # The strongbox has some coin to spare

    def test_letter_case_does_not_matter(self):
        self.assertFalse(any(replay(rows(FIRST.upper())).values()))

    def test_every_altered_figure_is_named(self):
        page = next(line for line in FIRST.splitlines() if "robbed,44,books" in line)
        fields = page.split(",")
        for i, key in enumerate(BOOKS):
            for error in (-1, 1):
                with self.subTest(key, error=error):
                    true = int(fields[3 + i])
                    changed = fields[:3 + i] + [str(true + error)] + fields[4 + i:]
                    found = replay(altered(page, ",".join(changed)))
                    self.assertEqual(found["robbed"], [
                        f"hour 44: {key} is {true + error} in the game, {true} in the model"])
                    self.assertFalse(found["quiet"] or found["trader"])

    def test_lost_repeated_and_shuffled_lines(self):
        lines = FIRST.splitlines()
        page = next(i for i, line in enumerate(lines) if "quiet,44,books" in line)
        theft = next(i for i, line in enumerate(lines) if "robbed,0,vault" in line)
        cases = {"lost page": (lines[:page] + lines[page + 1:], "quiet"),
                 "repeated page": (lines[:page + 1] + lines[page:], "quiet"),
                 "lost theft": (lines[:theft] + lines[theft + 1:], "robbed"),
                 "repeated theft": (lines[:theft + 1] + lines[theft:], "robbed"),
                 "late theft": (lines[:theft] + lines[theft + 1:page + 5] + [lines[theft]] + lines[page + 5:],
                                "robbed")}
        for name, (text, branch) in cases.items():
            with self.subTest(name):
                self.assertTrue(replay(rows("\n".join(text)))[branch])

    def test_unreadable_lines_are_reported(self):
        page = next(line for line in FIRST.splitlines() if "quiet,188,books" in line)
        for line, expected in {
                "quiet,x,books": "unreadable line", "quiet,212": "unreadable line",
                "quiet,212,vault,much": "unreadable line",
                "quiet,212,vault": "unreadable change", "quiet,212,vault,0": "unreadable change",
                "quiet,212,vault,1,2": "unreadable change", "quiet,212,dance,3": "unknown change dance",
                "quiet,212,deposit,-3": "deposit of -3", "quiet,3,vault,-3": "the journal went back",
                "quiet,212,withdraw,3": "withdraw was 3 in the game, 0 in the model",
                "quiet,212,sell_iron,99": "sell_iron was 99 in the game"}.items():
            with self.subTest(line):
                found = replay(rows(f"{FIRST}\n{STAMP}{line}"))["quiet"]
                self.assertEqual(len(found), 1)
                self.assertIn(expected, found[0])
        for line in (page.rsplit(",", 1)[0], page + ",0"):
            with self.subTest(line):
                self.assertIn(f"expected {len(BOOKS)}", replay(altered(page, line))["quiet"][0])

    def test_second_life_continues_from_the_save(self):
        self.assertEqual(lives(rows(f"{FIRST}\n{SECOND}")), (rows(FIRST), rows(SECOND)))
        self.assertEqual(lives(rows(FIRST)), (rows(FIRST), None))
        joined = join(rows(FIRST), rows(SECOND))
        self.assertEqual(joined, rows(FIRST))
        # Whatever the first life did after saving is not part of the loaded game
        astray = FIRST.replace("quiet,164,books", "quiet,164,books,1")
        self.assertFalse(any(replay(join(rows(astray), rows(SECOND))).values()))
        with self.assertRaises(ValueError):
            join(rows(SECOND), rows(SECOND))


class PeopleTests(unittest.TestCase):
    """Every word that the script has for people, for wages and for the shop's window, with the model as the script."""

    def life(self):
        """Six weeks of a town, and its branch at the end."""
        game = Game("town")
        branch = game.branches["town"] = Branch()

        def tell(*words):
            """The script writes the last hour that has run, and -1 before the first midnight."""
            game.lines.extend(f"town,{branch.hour or -1},{word}" for word in words)

        def at(day, clock):
            game.forward(24 * (day - 1) + clock - branch.hour)

        tell("people,1", "picks1,1", "picks2,1", "picks3,1", "trader,1")
        tell(f"first_visit,{branch.first_visit()}", f"entrust,{branch.entrust()}",
             f"hand_over,{branch.hand_over(300)}")
        at(1, 21)
        branch.outside("crew", -90), branch.outside("meals", 6), branch.outside("town", -20)
        tell("pocket1,-60", "pocket3,-30", "meals,6", "till,-20")
        at(2, 11)
        branch.outside("pack", -4), branch.outside("pouch", 7)
        tell("pack,-4", "pocket0,7")
        game.do("town", "vault", -branch.vault)
        at(9, 11)
        self.assertEqual((branch.shelf, branch.out), (1, True))
        branch.buy_tool(), branch.tool(HALLBERA, 1)
        tell("shelf,-1", "picks3,1", "gift,1")
        branch.trader = False
        tell("trader,-1")
        at(10, 21)
        branch.kill(FLAVIAN)
        tell("dies,3")
        branch.buy_sword(155), branch.buy_sword(155)
        tell("window_swords,2", "window_coin,310")
        at(25, 11)
        branch.kill_porter()
        tell("porter_dies,1")
        at(42, 21)
        return game.lines, branch

    def test_every_word_is_repeated(self):
        lines, branch = self.life()
        branches, problems = repeat(rows("\n".join(lines)))
        self.assertEqual(problems, {"town": []})
        for key in (*OPENING, "tools", "dead", "gift", "trader", "heard", "porter_back", "out", "inn"):
            self.assertEqual(getattr(branches["town"], key), getattr(branch, key), key)
        self.assertEqual((branch.dead, branch.gift, branch.hired), ([False, False, True, False], True, 1))

    def test_every_lost_or_wrong_word_is_noticed(self):
        lines, _ = self.life()
        for i, line in enumerate(lines):
            if ",books," in line or line.startswith("battery"):
                continue
            if line.split(",")[2] not in ("trader", "gift"):  # In this story they come too late to change anything
                with self.subTest("lost", line=line):
                    self.assertTrue(replay(rows("\n".join(lines[:i] + lines[i + 1:])))["town"])
        for word, wrong in (("first_visit,250", "first_visit,249"), ("entrust,600", "entrust,500"),
                            ("dies,3", "dies,5"), ("window_coin,310", "window_coin,311"), ("picks3,1", "picks4,1"),
                            ("till,", "tell,")):
            with self.subTest(wrong):
                text = "\n".join(lines)
                self.assertIn(word, text)
                self.assertTrue(replay(rows(text.replace(word, wrong)))["town"])

    def test_a_town_that_was_under_way_goes_on(self):
        """What had happened on that day before, and what was missing from the boxes, the model cannot know."""
        lines, end = self.life()
        for day, clock in ((3, 12), (3, 20), (3, 21), (4, 0)):
            hour, branch = 24 * (day - 1) + clock, Branch(people=False)
            begun = [line for line in lines if not line.startswith("battery") and int(line.split(",")[1]) <= hour]
            branch = repeat(rows("\n".join(begun)))[0]["town"]
            branch.advance_to(hour)
            branch._row = {}
            rest = [line for line in lines if not line.startswith("battery") and int(line.split(",")[1]) > hour]
            self.assertEqual(repeat(rows("\n".join(rest)), {"town": branch})[1], {"town": []}, (day, clock))
            for key in OPENING:
                self.assertEqual(getattr(branch, key), getattr(end, key), key)


class OutsideTests(unittest.TestCase):
    def test_true_battery_has_no_differences(self):
        self.assertEqual(outside(rows(FIRST)), [])
        self.assertEqual(outside(join(rows(FIRST), rows(SECOND))), [])

    def test_each_fault_is_found(self):
        purse = next(line for line in FIRST.splitlines() if "battery,done" in line)
        gold, iron, sword = purse.split(",")[2:5]
        held = next(line for line in FIRST.splitlines() if "battery,boxes,quiet" in line).split(",")[4]
        cases = {
            "coin lost in a transfer": ("battery,did,robbed,vault,-800", "battery,did,robbed,vault,-801",
                                        "vault differs"),
            "deposit not written down": ("robbed,0,deposit,200", "robbed,0,deposit,199", "deposit differs"),
            "box and books differ": (f"boxes,quiet,1,{held},", f"boxes,quiet,1,1{held},", f"holds 1{held}"),
            "books in use": ("battery,boxes,quiet,1,", "battery,boxes,quiet,0,", "in use"),
            "purse gained a coin": (f"done,{gold},", f"done,{int(gold) + 1},", "coin_in"),
            "purse lost iron": (f"{gold},{iron},", f"{gold},{int(iron) - 1},", "iron_in"),
            "purse lost a sword": (f"{iron},{sword},0", f"{iron},{int(sword) - 1},0", "sword_in"),
            "crowd lost coin": ("battery,crowd,", "battery,crowd,1", "crowd's purse"),
            "timers too slow": (STAMP + "battery,save", STAMP + "battery,late,quiet,99\n" + STAMP + "battery,save",
                                "keep up with the clock 1 times, first at hour 99"),
            "business without effect": ("battery,did,trader,sell_iron,5", "battery,did,trader,sell_iron,0",
                                        "not tested"),
            "no crowd at all": ("battery,crowd", "battery,cloud", "stopped"),
            "crowd still busy": (STAMP + "battery,save", STAMP + "battery,unfinished,240.4\n" + STAMP + "battery,save",
                                 "still busy after 240 seconds"),
            "stopped halfway": ("battery,done", "battery,dine", "stopped"),
            "save lost an hour": ("battery,after,", "battery,after,1", "loading it gave")}
        for name, (old, new, expected) in cases.items():
            with self.subTest(name):
                found = outside(altered(old, new))
                self.assertTrue(any(expected in line for line in found), found)

    def test_a_busy_branch_may_turn_some_customers_away_but_not_all(self):
        line = next(line for line in FIRST.splitlines() if "battery,crowd" in line)
        self.assertEqual(outside(altered(line, line[:-1] + "3")), [])
        purse = line.split(",")[2]
        self.assertIn("refused 24 times", " ".join(outside(altered(line, f"battery,crowd,{purse},{purse},0,0,24"))))

    def test_every_branch_keeps_books_to_the_end(self):
        short = "\n".join(line for line in FIRST.splitlines() if "quiet,188,books" not in line)
        self.assertEqual(outside(rows(short)), ["quiet: books of 7 days, others have 8"])

    def test_coins_left_on_the_desk_and_uncounted_boxes(self):
        line = next(line for line in FIRST.splitlines() if "battery,boxes,trader" in line)
        self.assertIn("5 coins were left", " ".join(outside(altered(line, line[:-1] + "5"))))
        uncounted = "\n".join(line for line in FIRST.splitlines() if "boxes,trader" not in line)
        self.assertEqual(outside(rows(uncounted)), ["trader: no count of the boxes"])


class CommandTests(unittest.TestCase):
    def report(self, text):
        with tempfile.TemporaryDirectory() as folder:
            log, screen = Path(folder, "battery.log"), io.StringIO()
            log.write_text(text, encoding="utf-8")
            with patch("sys.argv", ["journal", str(log)]), redirect_stdout(screen):
                with self.assertRaises(SystemExit) as end:
                    main()
        return end.exception.code, screen.getvalue()

    def test_exit_code_tells_whether_all_is_equal(self):
        code, screen = self.report(f"{FIRST}\n{SECOND}")
        self.assertEqual(code, 0, screen)
        self.assertIn("robbed: 8 days, all equal", screen)
        # What the battery saw and what the journals say are judged separately
        code, screen = self.report(FIRST.replace("battery,did,robbed,deposit,200", "battery,did,robbed,deposit,199"))
        self.assertEqual(code, 1)
        self.assertIn("battery: robbed: deposit differs", screen)
        self.assertIn("robbed: 8 days, all equal", screen)
        opening = f"quiet,20,books,{OPENING['vault']}"
        self.assertIn(opening, FIRST)
        code, screen = self.report(FIRST.replace(opening, opening + "1"))
        self.assertEqual(code, 1)
        self.assertNotIn("battery:", screen)
        self.assertIn("quiet: 8 days, 1 differences", screen)
        self.assertEqual(self.report("nothing here")[0], "no journal found")


if __name__ == "__main__":
    unittest.main()
