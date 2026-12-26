"""The errand with the simulated game in place of Skyrim, and the two windows that work by themselves. The windows are
tried without the game. The rest needs it, and the Creation Kit too."""

import functools
from fractions import Fraction
import struct
import unittest
from unittest.mock import patch

from integration import (assembly, branch_plugin, esp, fake_forms, fake_game, live, rehearse, robot, session_days,
                         session_errand)
from integration.session_errand import (CLOSES, NAME, TALKS, TEST, WAYS, Stranger, chooses, expected, met, presses,
                                        script)
from integration.vm import native
from tests.test_integration_compile import creation_kit
from tests.whole_mod import finished, other_words, play, rewritten, without


# --- The windows

class Movie:
    """Plays an added script. It knows the actions that robot.py writes, and no others."""

    TWO = {0x47: lambda a, b: a + b, 0x0B: lambda a, b: a - b, 0x48: lambda a, b: a < b, 0x49: lambda a, b: a == b,
           0x67: lambda a, b: a > b}

    def __init__(self, code, **names):
        self.names, self.now = {"this": {}, **names}, 0
        self.run(code)

    def play(self, seconds):
        """Thirty pictures a second."""
        for self.now in range(self.now + 33, self.now + int(1000 * seconds), 33):
            self.names["this"]["onEnterFrame"]()

    def ask(self, thing, name):
        return len(thing) if name == "length" else thing[name]

    def call(self, thing, name, given):
        return thing.find(*given) if (type(thing), name) == (str, "indexOf") else thing[name](*given)

    def run(self, code):
        at, stack = 0, []
        while code[at]:
            action, data, at = code[at], b"", at + 1
            if action >= 0x80:
                size, = struct.unpack_from("<H", code, at)
                data, at = code[at + 2:at + 2 + size], at + 2 + size
            if action == 0x96:  # A text or a number
                stack.append(data[1:-1].decode() if data[0] == 0 else struct.unpack("<i", data[1:])[0])
            elif action == 0x17:  # Forget it
                stack.pop()
            elif action == 0x1C:  # A variable
                stack.append(self.names[stack.pop()])
            elif action == 0x1D:
                value, name = stack.pop(), stack.pop()
                self.names[name] = value
            elif action == 0x34:  # The time
                stack.append(self.now)
            elif action == 0x12:  # Not
                stack.append(not stack.pop())
            elif action == 0x4E:  # A part of a thing
                name, thing = stack.pop(), stack.pop()
                stack.append(self.ask(thing, name))
            elif action == 0x4F:
                value, name, thing = stack.pop(), stack.pop(), stack.pop()
                thing[name] = value
            elif action == 0x52:  # A call
                name, thing, count = stack.pop(), stack.pop(), stack.pop()
                stack.append(self.call(thing, name, [stack.pop() for _ in range(count)]))
            elif action == 0x43:  # A new thing with one part
                _, value, name = stack.pop(), stack.pop(), stack.pop()
                stack.append({name: value})
            elif action == 0x9B:  # A function
                size, = struct.unpack("<H", data[-2:])
                stack.append(functools.partial(self.run, code[at:at + size] + b"\0"))
                at += size
            elif action in (0x99, 0x9D):  # Go on elsewhere, always or if
                at += struct.unpack("<h", data)[0] if action == 0x99 or stack.pop() else 0
            else:
                second, first = stack.pop(), stack.pop()
                stack.append(self.TWO[action](first, second))
        if stack:
            raise ValueError(f"left behind: {stack}")


class Dialogue:
    """What the dialogue window shows, and what has been done there."""

    def __init__(self, *sentences):
        self.done, self.topics = [], {"EntriesA": []}
        self.menu = {"TopicList": self.topics, "eMenuState": 0, "onSelectionClick": self.choose,
                     "StartHideMenu": lambda: self.done.append((self.movie.now, "leaves"))}
        self.movie = Movie(script(chooses()), DialogueMenu_mc=self.menu)
        self.show(*sentences)

    def show(self, *sentences):
        self.topics["EntriesA"][:] = [{"text": words} for words in sentences]
        self.menu["eMenuState"] = 1

    def choose(self):
        row = self.topics["iSelectedIndex"]
        if row != self.topics["iScrollPosition"]:  # Then the window would first look where the mouse points
            raise ValueError("the list is not where the choice is")
        self.done.append((self.movie.now, self.topics["EntriesA"][row]["text"]))
        self.menu["eMenuState"] = 2


class WindowTests(unittest.TestCase):
    def test_a_page_closes_with_its_last_button_and_stays_long_enough_for_a_picture(self):
        pressed, buttons = [], []

        def click(event):
            pressed.append((movie.now, event["target"]))
            buttons.clear()

        movie = Movie(script(presses()), MessageMenu={"MessageButtons": buttons, "ClickCallback": click})
        movie.play(5)
        for page in (["OK"], ["Yesterday's page", "Back"]):
            buttons += page
            opened, before = movie.now, len(pressed)
            movie.play(CLOSES - 0.5)
            self.assertEqual(len(pressed), before)
            movie.play(2)
            (when, button), = pressed[before:]
            self.assertEqual(button, page[-1])
            self.assertAlmostEqual((when - opened) / 1000, CLOSES, delta=0.1)

    def test_the_dialogue_window_says_what_the_number_asks_for_and_leaves(self):
        letter, carry = "You wrote that you pay whoever carries.", "I'll carry the wages to Brokk."
        talk = Dialogue(letter, carry, "I'd like to see my account.", "1")
        for sentences in ((carry, "1"), ("I still have the miners' wages.", "1")):
            talk.movie.play(10)
            talk.show(*sentences)
        talk.movie.play(10)
        times, said = zip(*talk.done)
        self.assertEqual(said, (letter, carry, "leaves"))
        self.assertGreater(times[1] - times[0], 1000 * WAYS[0][1][0])  # The first one opens a page
        talk.movie.play(60)
        self.assertEqual(len(talk.done), 3)

    def test_it_leaves_if_a_sentence_is_not_on_offer(self):
        talk = Dialogue("When does your crew get paid?", "2")
        talk.movie.play(10)
        self.assertEqual([what for _, what in talk.done], ["leaves"])

    def test_it_leaves_people_alone_who_have_no_number_for_it(self):
        talk = Dialogue("Got something for me?", "Never mind.")
        talk.movie.play(60)
        self.assertEqual(talk.done, [])

    @unittest.skipUnless(creation_kit(), "needs the installed game")
    def test_the_copies_are_the_stock_windows_with_one_more_script(self):
        for name, rows in (("messagebox", presses()), ("dialoguemenu", chooses())):
            movie, code = session_errand.window(name, rows), script(rows)
            self.assertEqual(movie.count(code), 1)
            self.assertEqual(struct.unpack_from("<I", movie, 4)[0], len(movie))
            sorts = [sort for _, sort in robot._parts(movie)]
            first = sorts[:sorts.index(robot.SHOW_FRAME)]
            self.assertEqual((first.count(robot.SCRIPT), first[-1], sorts[-1]), (2, robot.SCRIPT, 0))


# --- The whole session

@unittest.skipUnless(creation_kit(), "needs the installed game and the Creation Kit")
class ErrandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, cls.log, cls.game = play("errand")

    def test_every_claim_holds_whatever_the_scripts_have_to_wait_for(self):
        self.assertEqual(self.failed, [])
        for options in (dict(frame=Fraction(16, 1000)), dict(pace=Fraction(1, 60), seed=1)):
            with self.subTest(**options):
                self.assertEqual(play("errand", **options)[0], [])

    def test_the_page_of_each_talk_is_the_one_that_somebody_has_to_look_for(self):
        shown = [(row.message.name, row.numbers) for row in self.game.shown]
        self.assertEqual(shown[0][0], "SIClerkHouseText")  # Before anything else, to see whether a page closes
        self.assertEqual(shown[1:], [(page, figures) for _, _, page, figures in TALKS if page])
        self.assertEqual(self.log.count("|picture|"), len(TALKS) + len(shown) + 6)

    def test_a_window_that_chooses_nothing_costs_one_claim(self):
        with patch.object(Stranger, "choose", lambda *_: None):
            failed, _, game = play("errand")
        self.assertEqual(failed, ["The window chose every sentence, and the answers did their work"])
        self.assertEqual(*([(row.message.name, row.numbers) for row in one.shown] for one in (game, self.game)))

    def test_a_courier_who_does_not_come_costs_one_claim(self):
        def lost(self, game):
            """He keeps what he has."""

        with patch.object(fake_forms.WICourierScript, "GiveItemsToPlayer", native(lost)):
            self.assertEqual(play("errand")[0], ["The courier brings it"])

    def test_a_page_that_nobody_closes_ends_the_session_at_once(self):
        with patch.object(fake_game, "READING", 1000):
            failed, log, game = play("errand")
        self.assertIn("The session reached its end", failed)
        self.assertIn("nobody closes the page", log)
        self.assertLess(game.clocks["real"], 60)

    def test_a_broken_mod_is_noticed(self):
        cheese = b"LNAM", esp.numbers("I", 0x064B31)
        for title, change, complaints in (
                ("the letter tells nobody that it was read", without("SILetter", b"VMAD"),
                 ["read: so is his journal", "inside: so is his journal"]),
                ("an answer calls nothing", without(0xB67, b"VMAD"), ["The window chose every sentence"]),
                ("the crew does not eat cheese", lambda rows: rows["SICrewFood"].fields.remove(cheese),
                 ["seven: all", "later: all", "after bed: all", "half past seven: all", "half past eight: what"])):
            with self.subTest(title):
                failed, *_ = play("errand", change)
                self.assertEqual([claim[:len(complaint)] for claim, complaint in zip(failed, complaints)], complaints)
                self.assertEqual(len(failed), len(complaints), failed)

    def test_one_coin_too_few_is_noticed(self):
        with rewritten(lambda scripts: scripts["SITalk"].function("GiveHalf"), 300, 299):
            failed, *_ = play("errand")
        self.assertEqual(failed[0], "brings half: books and purse are as in branch.py")

    def test_somebody_who_eats_at_night_is_noticed(self):
        class Mouse:
            """Takes a loaf at five in the morning."""

            def __init__(self, game):
                self.who, self.bread = game.person("Hallbera"), game.names["stock 065C97"]

            def stops(self, game):
                return []

            def live(self, game):
                if game.day == 11 and game.game_hour.value < 6 and self.who.items.get(self.bread) == 2:
                    game.move(self.bread, 1, self.who, None)

        def prepare(made):
            session_errand.prepare(made)
            made.game.living.append(Mouse(made.game))

        with patch.object(TEST, "prepare", prepare):
            failed, *_ = play("errand")
        self.assertEqual(failed[:2], ["after bed: all six pieces are in her pocket",
                                      "half past seven: all six pieces are in her pocket"])

    def test_every_claim_can_fail(self):
        for old, new, complaint in (
                ("whiterun,20,books,", "whiterun,20,books,1", "The books of 10 days"),
                ("errand,posted,", "late,3,1\nerrand,posted,", "No hour"),
                ("errand,posted,1", "errand,posted,0", "The mod has posted"),
                (",1,0\n0|picture|the letter", ",0,1\n0|picture|the letter", "The courier brings it"),
                ("errand,inside,1", "errand,inside,0", "The door leads"),
                ("state,paid late,1,670", "state,paid late,1,671", "paid late: books"),
                ("state,late,1", "state,late,0", "late: books"),
                ("errand,talk,2,1,0", "errand,talk,2,1,1", "talk 2: no page"),
                ("errand,talk,4,1", "errand,talk,4,0", "The window chose"),
                ("errand,talk,6,1,1,3", "errand,talk,6,1,1,0", "talk 5: what he can say"),
                ("pocket,later,2,2,2,6", "pocket,later,2,2,1,5", "later: all six"),
                ("pocket,half past eight,0,0,2,2", "pocket,half past eight,2,0,0,2", "half past eight: what 4"),
                ("pocket,seven,2,2,2,6,4459", "pocket,seven,2,2,2,6,4449", "She was in the camp"),
                ("errand,done,11", "errand,done,nobody", "The session reached")):
            with self.subTest(complaint):
                failed = [title for title, held, _ in met(other_words(self.log, old, new)) if held is False]
                self.assertTrue(any(title.startswith(complaint) for title in failed), failed)

    def test_an_empty_log_fails_everything(self):
        self.assertEqual({title for title, held, _ in met("") if held}, {"No hour came late"})

    def test_the_marks_in_the_journal_stand_on_solveig_and_on_brokk(self):
        quest = next(row for row in esp.load(finished()[branch_plugin.NAME]).records if row.name == "SIStoryQuest")
        goals, held, number, alias = {}, {}, None, None
        for tag, data in quest.fields:
            if tag == b"QOBJ":
                number, = struct.unpack("<H", data)
            elif tag == b"QSTA":
                goals[number] = struct.unpack_from("<i", data)[0]
            elif tag == b"ALST":
                alias, = struct.unpack("<I", data)
            elif tag == b"ALFR":
                held[alias] = int.from_bytes(data, "little") & 0xFFFFFF
        places = session_days.plans()
        self.assertEqual({number: held[alias] for number, alias in goals.items()},
                         {5: places["Solveig"], 10: places["Brokk"]})

    def test_the_session_brings_the_mod_its_own_plugin_and_two_windows(self):
        with patch.object(assembly, "build", lambda *_, **__: dict(finished())):
            made = live.find("errand").files(rehearse.compiled(TEST.scripts))
        self.assertEqual(made.keys() - finished().keys(), {
            NAME, f"SEQ/{NAME[:-4]}.seq", "Interface/messagebox.swf", "Interface/dialoguemenu.swf"})
        self.assertEqual(esp.load(made[NAME]).masters, ("Skyrim.esm", branch_plugin.NAME))


class StoryTests(unittest.TestCase):
    def test_the_wages_are_late_whenever_he_has_not_brought_them(self):
        seen, left = expected()
        self.assertEqual({moment: figures[5] for moment, figures in seen.items() if figures[5]},
                         {"late": 3, "makes good": 3, "lost": 3, "fed": 2})
        self.assertEqual(left, 2)


if __name__ == "__main__":
    unittest.main()
