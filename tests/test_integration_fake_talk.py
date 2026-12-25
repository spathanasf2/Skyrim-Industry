"""Conversations in the simulated game, with invented words, so that the tests run anywhere."""

from fractions import Fraction
import unittest

from integration.esp import BEGIN, COMPARE, END
from integration.fake_forms import Cell, GlobalVariable, Message, ObjectReference, Quest, ReferenceAlias
from integration.fake_game import READING, FakeGame
from integration.fake_people import CLASSES, Actor, ActorBase, Package
from integration.fake_talk import SPOKEN, Ask, Talk, Topic, TopicInfo, offers, speak_to
from integration.pex import Property, Variable
from integration.vm import Fault
from tests.test_integration_vm import function, script


def note(text):
    return f'callstatic Debug Notification ::NoneVar "{text}"'


# Functions that answers call. The one for business opens a page and renews the figure in the sentences
ANSWER = script(
    "Answer",
    function("Function Fragment_0(ObjectReference who)", note("begins")),
    function("Function Fragment_1(ObjectReference who)", note("ends")),
    function("Function Fragment_2(ObjectReference who)", f"""
        callmethod Show ::Page_var button 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0
        callmethod SetValue ::Debt_var ::NoneVar 5.0
        callmethod GetOwningQuest self quest
        callmethod UpdateCurrentInstanceGlobal quest done ::Debt_var
        {note("business is done")}""", "Int button, Quest quest, Bool done"),
    parent="TopicInfo", fields=[Variable("::Page_var", "Message"), Variable("::Debt_var", "GlobalVariable")],
    properties=[Property("Page", "Message", "::Page_var"), Property("Debt", "GlobalVariable", "::Debt_var")])
# Starts a conversation by itself, and lets a person say something without one
STARTER = script(
    "Starter",
    function("Bool Function Begin(Actor who, Actor player)", """
        callmethod Activate who done player false
        callmethod IsInDialogueWithPlayer who talks
        return talks""", "Bool done, Bool talks"),
    function("Function Remark(Actor who, Topic about)", "callmethod Say who ::NoneVar about none false"),
    function("Bool Function Update(GlobalVariable figure)", """
        callmethod UpdateCurrentInstanceGlobal self done figure
        return done""", "Bool done"))
BELL = script("Bell", function("Function OnActivate(ObjectReference who)", note("somebody came")), parent="Actor")
# On the alias of a speaker
KEEPER = script("Keeper", function("Function OnLoad()", note("near")), function("Function OnUnload()", note("far")),
                parent="ReferenceAlias")


class Counter(unittest.TestCase):
    """A clerk behind a counter. She has a greeting, two subjects with something behind them, and a secret."""

    def setUp(self):
        self.build()

    def build(self):
        self.game = game = FakeGame([ANSWER, STARTER, KEEPER, BELL], classes=CLASSES)
        self.room, self.debt = game.add(Cell("Room")), game.add(GlobalVariable("Debt", 40))
        self.quest = game.add(Quest("Clerk's words"))
        self.quest.figures, self.quest.priority = {self.debt: 0.0}, 30
        self.page = game.add(Message("Page", "Your account", ("Pay", "Leave")))
        self.clerk = game.add(Actor("Clerk", game.add(ActorBase("Clerk's record")), self.room))
        self.hello = self.topic("Hello", kind="greeting")
        self.greets = self.answer(self.hello, 0x111)
        self.account = self.topic("Account", "About my account.", offer="list", priority=70)
        self.opens = self.answer(self.account, 0x222, end=2)
        self.debts = self.topic("Debts", "I owe you <Global=debt> gold.", offer="list", priority=50)
        self.replies = self.answer(self.debts, 0x333)
        self.promise, self.refuse = self.topic("Promise", "Tomorrow!"), self.topic("Refuse", "You get nothing.")
        self.believes, self.sighs = self.answer(self.promise, 0x444), self.answer(self.refuse, 0x555)
        self.replies.then = [self.refuse, self.promise]
        self.secret = self.topic("Secret", "I know.", offer="never")
        self.whispers = self.answer(self.secret, 0x666)
        game.player.arrive(game, self.room, (0.0, 0.0, 0.0))
        game.new_game()

    def topic(self, name, says=None, quest=None, **more):
        made = self.game.add(Topic(name))
        vars(made).update(quest=quest or self.quest, says=says, **more)
        return made

    def answer(self, topic, line=None, begin=None, end=None, **more):
        """begin and end are the numbers of functions in ANSWER."""
        made = self.game.add(TopicInfo(f"Answer {len(self.game.names)}"))
        calls = {moment: ("Answer", f"Fragment_{number}") for moment, number in ((BEGIN, begin), (END, end))
                 if number is not None}
        vars(made).update(topic=topic, line=line, calls=calls, **more)
        if calls:
            self.game.attach(made, "Answer", Page=self.page, Debt=self.debt)
        topic.answers.append(made)
        return made

    def porter(self):
        """Somebody else in the room."""
        return self.game.add(Actor("Porter", self.game.add(ActorBase("Porter's record")), self.room))

    def when(self, function, sign, value, what=None, **more):
        return Ask(function, what, COMPARE[sign], value, None, more.get("of"), False)

    def seconds(self, count):
        self.game.play(Fraction(count) / 180)

    def talk(self):
        """A new talk with the clerk, up to the moment at which the player can choose."""
        if self.game.talk:
            self.game.talk.leave()
        return speak_to(self.game, self.clerk)


class OfferTests(Counter):
    """What the player can say, and what he hears."""

    def test_a_talk_begins_with_a_greeting_and_the_subjects_in_their_order(self):
        talk = self.talk()
        self.assertEqual(([answer.line for answer in talk.said], list(talk.offers)),
                         ([0x111], ["About my account.", "I owe you 40 gold."]))
        self.assertEqual(self.game.clocks["play"], SPOKEN)
        self.debts.priority = 71
        self.assertEqual(list(self.talk().offers), ["I owe you 40 gold.", "About my account."])

    def test_the_first_answer_counts_whose_conditions_hold(self):
        rich = self.answer(self.debts, 0x777, says="Here are <Global=Debt> for you.")
        self.replies.asks = [self.when("GetItemCount", "<", 40, self.game.gold, of=self.game.player)]
        talk = self.talk()
        self.assertIs(talk.offers["I owe you 40 gold."], self.replies)
        self.game.player.AddItem(self.game, self.game.gold, 40)
        talk = self.talk()
        self.assertEqual(list(talk.offers), ["About my account.", "Here are 40 for you."])
        self.assertEqual(talk.say("Here are 40 for you."), [rich])

    def test_what_is_on_offer_can_be_asked_without_a_talk(self):
        self.assertEqual(offers(self.game, self.clerk), {"About my account.": self.opens,
                                                         "I owe you 40 gold.": self.replies})
        self.assertEqual(offers(self.game, self.clerk, [self.promise]), {"Tomorrow!": self.believes})
        self.assertEqual((self.game.talk, self.game.clocks["real"], self.opens.given), (None, 0, None))
        self.account.says = None  # A mistake that the game shows as an empty line
        self.assertIn("", offers(self.game, self.clerk))

    def test_a_subject_without_an_answer_is_not_offered(self):
        for answer, left in ((self.opens, "I owe you 40 gold."), (self.replies, "About my account.")):
            answer.asks = [self.when("GetDead", "==", 1)]
            self.assertEqual(list(self.talk().offers), [left])
            answer.asks = []

    def test_conditions_of_the_quest_apply_to_everything_in_it(self):
        self.quest.asks = [self.when("GetIsID", "==", 1, self.clerk.base)]
        talk = speak_to(self.game, self.porter())
        self.assertEqual((talk.said, talk.offers), ([None], {}))  # A greeting of the stock game, and nothing to say
        self.assertEqual(len(self.talk().offers), 2)
        self.quest.Stop(self.game)
        self.assertEqual((self.talk().said, self.game.talk.offers), ([None], {}))

    def test_the_most_important_quest_speaks_first(self):
        other = self.game.add(Quest("Other words"))
        self.answer(self.topic("Other hello", quest=other, kind="greeting"), 0x888)
        for priority, line in ((29, 0x111), (31, 0x888)):
            other.priority = priority
            self.assertEqual(self.talk().said[0].line, line)

    def test_figures_are_the_copies_of_the_quest(self):
        """As read in the program: a changed global shows only after the script has asked for it."""
        self.game.attach(self.quest, "Starter")
        self.debt.value = 7.0
        talk = self.talk()
        self.assertIn("I owe you 40 gold.", talk.offers)
        self.assertTrue(self.game.call(self.quest, "Update", self.debt))
        self.assertIn("I owe you 7 gold.", self.talk().offers)
        rain = self.game.add(GlobalVariable("Rain"))
        self.assertFalse(self.game.call(self.quest, "Update", rain))  # The quest does not list it
        self.debts.says = "It is <Global=Rain>."
        self.assertIn("It is [...].", self.talk().offers)

    def test_a_quest_that_starts_later_takes_its_figures_then(self):
        later = self.game.add(Quest("Later", running=False))
        later.figures = {self.debt: 0.0}
        self.debt.value = 9.0
        later.Start(self.game)
        self.assertEqual(later.figures, {self.debt: 9.0})

    def test_an_answer_can_lead_to_others_and_then_everything_is_on_offer_again(self):
        talk = Talk(self.game, self.clerk)
        self.assertEqual(talk.offers, {})  # She still greets him, and he waits for the end of it
        self.assertEqual(talk.say("I owe you 40 gold."), [self.replies])
        self.assertEqual(list(talk.offers), ["You get nothing.", "Tomorrow!"])
        self.promise.priority = 1
        self.assertEqual(talk.say("Tomorrow!"), [self.believes])
        self.assertEqual(list(talk.offers), ["About my account.", "I owe you 40 gold."])
        talk.say("I owe you 40 gold.")
        self.assertEqual(list(talk.offers), ["Tomorrow!", "You get nothing."])  # In the order of their priority

    def test_if_no_answer_waits_where_it_leads_everything_is_on_offer(self):
        for answer in (self.believes, self.sighs):
            answer.asks = [self.when("GetDead", "==", 1)]
        talk = self.talk()
        talk.say("I owe you 40 gold.")
        self.assertEqual(list(talk.offers), ["About my account.", "I owe you 40 gold."])

    def test_an_answer_can_go_on_by_itself(self):
        self.greets.flags, self.greets.then = {"goes on"}, [self.promise]
        self.believes.flags, self.believes.then = {"goes on"}, [self.refuse]
        talk = self.talk()
        self.assertEqual(talk.said, [self.greets, self.believes, self.sighs])
        self.assertEqual((self.game.clocks["play"], len(talk.offers)), (3 * SPOKEN, 2))
        self.sighs.asks = [self.when("GetDead", "==", 1)]  # Then it cannot
        self.assertEqual(self.talk().said, [self.greets, self.believes])
        self.assertEqual(len(self.game.talk.offers), 2)

    def test_goodbye_ends_the_talk(self):
        self.replies.flags = {"goodbye"}
        talk = self.talk()
        self.assertEqual(talk.say("I owe you 40 gold."), [self.replies])
        self.assertEqual((self.game.talk, talk.offers, self.game.living), (None, {}, [self.clerk]))
        with self.assertRaisesRegex(ValueError, "'Tomorrow!' is not on offer, only nothing"):
            talk.say("Tomorrow!")

    def test_only_what_is_on_offer_can_be_said(self):
        with self.assertRaisesRegex(ValueError, "'I know.' is not on offer, only About my account., I owe you 40"):
            self.talk().say("I know.")

    def test_a_subject_that_opens_at_once_goes_before_the_greeting(self):
        self.account.offer = "at once"
        self.quest.priority = 1
        other = self.game.add(Quest("Other words"))
        other.priority = 99
        self.answer(self.topic("Other hello", quest=other, kind="greeting"), 0x888)
        self.game.choices.append(1)
        self.assertEqual(self.talk().said, [self.opens])

    def test_an_answer_can_be_given_once_or_after_a_rest(self):
        self.greets.flags = {"once"}
        self.replies.hours, spare = 2, self.answer(self.debts, 0x999)
        self.replies.then = []
        talk = self.talk()
        self.assertEqual(talk.say("I owe you 40 gold.") + talk.say("I owe you 40 gold."), [self.replies, spare])
        self.assertEqual(self.talk().said, [None])
        self.game.play(1.9)
        self.assertEqual(self.talk().offers["I owe you 40 gold."], spare)
        self.game.play(0.2)
        self.assertEqual(self.talk().offers["I owe you 40 gold."], self.replies)
        self.game.play(24 * 30)
        self.assertEqual(self.talk().said, [None])

    def test_random_answers_stand_in_a_row(self):
        self.replies.then, self.replies.flags = [], {"random"}
        row = [self.replies, *(self.answer(self.debts, line, flags={"random"}) for line in (1, 2))]
        row[-1].flags = {"random", "last"}
        after = self.answer(self.debts, 3, flags={"random"})
        talk, heard = self.talk(), set()
        for _ in range(60):
            heard.update(talk.say("I owe you 40 gold."))
        self.assertEqual(heard, set(row))
        for answer in row[:2]:
            answer.asks = [self.when("GetDead", "==", 1)]
        self.assertEqual({talk.say("I owe you 40 gold.")[0] for _ in range(9)} - {row[0]}, {row[2]})
        row[2].asks = row[0].asks
        talk = self.talk()
        self.assertEqual({talk.say("I owe you 40 gold.")[0] for _ in range(9)}, {after})

    def test_ordinary_answers_end_a_row_of_random_ones(self):
        self.replies.then, self.replies.flags = [], {"random"}
        plain = self.answer(self.debts, 1)
        self.answer(self.debts, 2, flags={"random"})
        talk = self.talk()
        self.assertEqual({talk.say("I owe you 40 gold.")[0] for _ in range(20)}, {self.replies})
        self.replies.asks = [self.when("GetDead", "==", 1)]
        self.assertEqual(self.talk().say("I owe you 40 gold."), [plain])


class FunctionTests(Counter):
    """The functions that answers call, and the time that everything takes."""

    def test_functions_run_when_an_answer_begins_and_when_it_has_been_spoken(self):
        self.answer(self.topic("News", "Any news?", offer="list"), 0x777, begin=0, end=1)
        self.talk().pick("Any news?")
        self.game.settle()
        self.assertEqual(self.game.notices, ["begins"])
        self.seconds(SPOKEN - Fraction(1, 10))
        self.assertEqual((self.game.notices, self.game.talk.offers), (["begins"], {}))
        self.seconds(Fraction(1, 5))
        self.assertEqual((self.game.notices, len(self.game.talk.offers)), (["begins", "ends"], 3))

    def test_words_without_a_recording_stay_as_long_as_the_game_shows_them(self):
        words = self.answer(self.topic("News", "Any news?", offer="list"), words=("a" * 59, "b" * 10))
        talk, before = self.talk(), self.game.clocks["play"]
        self.assertEqual(talk.say("Any news?"), [words])
        self.assertEqual(self.game.clocks["play"] - before, Fraction(935 + 200, 100))

    def test_a_recording_of_our_own_decides_how_long_words_stay(self):
        """Skyrim adds half a second to each."""
        words = self.answer(self.topic("News", "Any news?", offer="list"), words=("a" * 59, "b" * 10))
        for recorded, seconds in ({1: 3, 2: 1}, 5), ({2: 1}, Fraction(935 + 150, 100)):
            words.recorded = recorded
            self.assertEqual(words.lasts(), seconds)

    def test_an_answer_opens_a_box_over_the_talk(self):
        talk = self.talk()
        before = self.game.clocks["real"], self.game.clocks["play"]
        self.assertEqual(talk.say("About my account.", 1), [self.opens])
        self.assertEqual([row.text for row in self.game.shown], ["Your account"])
        self.assertEqual((self.game.clocks["real"] - before[0], self.game.clocks["play"] - before[1]),
                         (SPOKEN + READING, SPOKEN))
        self.assertIs(self.game.talk, talk)

    def test_what_a_function_changes_shows_only_in_the_list_after_the_next_answer(self):
        talk = self.talk()
        talk.say("About my account.", 1)
        self.assertEqual(self.game.notices, ["business is done"])
        self.assertIn("I owe you 40 gold.", talk.offers)
        talk.say("About my account.", 1)
        self.assertIn("I owe you 5 gold.", talk.offers)

    def test_every_planned_button_has_to_be_pressed(self):
        with self.assertRaisesRegex(ValueError, "2 buttons were never pressed"):
            self.talk().say("About my account.", 1, 0, 0)

    def test_functions_of_an_answer_get_their_quest_and_the_speaker(self):
        self.assertIs(self.opens.GetOwningQuest(self.game), self.quest)
        thread = self.talk() and self.game.start(self.opens, "Fragment_2", self.clerk)
        self.assertEqual(thread.call.args, [self.clerk])

    def test_a_script_can_begin_a_talk_and_let_somebody_say_something(self):
        self.game.attach(self.quest, "Starter")
        self.assertTrue(self.game.call(self.quest, "Begin", self.clerk, self.game.player))
        with self.assertRaisesRegex(Fault, "nobody can talk to Clerk .* now"):
            self.game.call(self.quest, "Begin", self.clerk, self.game.player)
        self.game.talk.leave()
        self.answer(self.secret, 0x777, begin=0, end=1)
        self.whispers.asks = [self.when("GetDead", "==", 1)]
        self.game.call(self.quest, "Remark", self.clerk, self.secret)
        self.game.settle()
        self.assertEqual((self.game.notices, self.game.talk), (["begins", "ends"], None))
        self.assertIsNotNone(self.secret.answers[1].given)
        self.secret.answers[1].flags = {"once"}
        self.game.call(self.quest, "Remark", self.clerk, self.secret)
        self.assertEqual(self.game.notices, ["begins", "ends"])


class EndTests(Counter):
    """A conversation can be cut short at any moment."""

    def test_nobody_talks_to_the_absent_the_dead_and_himself(self):
        self.clerk.Disable(self.game)
        for change in (lambda: self.clerk.Enable(self.game) or self.game.leave(),
                       lambda: self.game.player.arrive(self.game, self.room, (0.0,) * 3) or self.clerk.Kill(self.game)):
            with self.assertRaisesRegex(ValueError, "nobody can talk to Clerk .* now"):
                self.talk()
            change()
        with self.assertRaisesRegex(ValueError, "nobody can talk to Clerk .* now"):
            self.talk()
        with self.assertRaisesRegex(ValueError, "nobody can talk to Player .* now"):
            speak_to(self.game, self.game.player)
        for who in (self.game.player, self.porter()):  # Nobody searches a body or is spoken to by others here
            with self.assertRaisesRegex(ValueError, f"what {who.name} .* does with Clerk .* is not simulated"):
                self.clerk.Activate(self.game, who)
            self.clerk.dead = False

    def test_a_blocked_person_only_hears_that_somebody_came(self):
        self.game.attach(self.clerk, "Bell")
        self.clerk.BlockActivation(self.game)
        self.assertFalse(self.clerk.Activate(self.game, self.game.player))
        self.game.settle()
        self.assertEqual((self.game.talk, self.game.notices), (None, ["somebody came"]))
        self.assertTrue(self.clerk.Activate(self.game, self.game.player, True))
        self.game.settle()
        self.assertEqual((self.game.talk.person, self.game.notices), (self.clerk, ["somebody came"]))

    def test_a_talk_ends_when_somebody_is_no_longer_there(self):
        for end in (lambda: self.game.leave(), lambda: self.clerk.Kill(self.game),
                    lambda: self.clerk.Disable(self.game), lambda: self.game.talk.leave()):
            self.build()
            self.opens.calls[END] = ("Answer", "Fragment_1")
            talk = self.talk()
            talk.pick("About my account.")
            end()
            self.seconds(5)
            self.assertEqual((self.game.talk, talk.offers, self.game.notices), (None, {}, []))

    def test_whoever_talks_stands_still_and_goes_on_afterwards(self):
        window = self.game.add(ObjectReference("Window", cell=self.room, position=(0.0, 900.0, 0.0)))
        walk = self.game.add(Package("Walk"))
        walk.place, self.clerk.base.packages = ("near", window, 0), [walk]
        self.seconds(3)
        place = self.clerk.position
        self.assertGreater(place[1], 0)
        talk = self.talk()
        self.seconds(30)
        self.assertEqual(self.clerk.position, place)
        talk.leave()
        self.seconds(5)
        self.assertGreater(self.clerk.position[1], place[1])
        self.game.play(1)
        self.assertEqual(self.clerk.way, [])

    def test_a_save_in_the_middle_of_an_answer_goes_on(self):
        talk = self.talk()
        talk.pick("About my account.")
        self.seconds(1)
        twin = self.game.load()
        self.assertIsNot(twin.talk, talk)
        twin.choices.append(1)
        twin.talk.listen()
        self.assertEqual(([row.text for row in twin.shown], len(twin.talk.offers)), (["Your account"], 2))
        self.assertEqual((self.game.shown, self.game.talk.offers), ([], {}))
        twin.choices.append(1)
        self.assertIs(twin.talk.say("About my account.")[0], twin.find(self.opens.name))

    def test_the_alias_of_a_speaker_hears_that_the_player_comes(self):
        self.game.attach(self.game.add(ReferenceAlias("Clerk's alias", self.quest, self.clerk)), "Keeper")
        self.seconds(1)
        self.game.leave()
        self.seconds(1)
        self.assertEqual(self.game.notices, ["near", "far"])


if __name__ == "__main__":
    unittest.main()
