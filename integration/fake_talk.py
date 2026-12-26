"""Conversations for the simulated game: who offers which subjects, what is said, and what follows.

    list(offers(game, game.person("Orla")))          # What the player could say to her now, from the top
    talk = speak_to(game, game.person("Orla"))       # She has greeted him. talk.offers is his list
    talk.said[0].line                                # The recorded line that she greeted him with
    talk.say("I'd like to see my account.", 0, 7)    # He presses two buttons in the boxes that follow

What was read in SkyrimSE.exe: subjects stand in the order of their priority, the first answer counts whose
conditions hold, and a sentence shows the quest's own copy of a figure. What has run in Skyrim: a greeting, a
list with a figure, answers that go on by themselves, and a box that an answer opens over the conversation.
Everything else is assumed, above all what happens to a talk that is cut short.

The same conditions decide what people do all day, see fake_people.py.
"""

from collections import namedtuple
from fractions import Fraction

from .esp import BEGIN, END, blocks
from .fake_forms import Form, GlobalVariable, listed
from .talk import FIGURE
from .vm import native


# One condition. what is a thing, a number or None. compare is a function of two numbers, and value a number or a
# global. of is who is asked, or None for the person who speaks or acts. either joins it with the next one by "or".
Ask = namedtuple("Ask", "function what compare value second of either")
SPOKEN = Fraction(2)  # Real seconds of a recorded line. Three that were heard in Skyrim took 1.6 to 2


# Conditions

def _actor_value(who, number):
    """Only the ten that the game leaves to scripts have a number here."""
    if not 68 <= number <= 77:
        raise ValueError(f"the actor value {number} has no name here")
    return who.values[f"variable{number - 67:02}"]


def _voice(who):
    if who.base.voice is None:
        raise ValueError(f"the voice of {who} is not known here")
    return who.base.voice


# What can be asked here, each as a function of the game, of who is asked and of the condition. A yes counts as 1
QUESTIONS = {
    "GetCurrentTime": lambda game, who, ask: game.game_hour.value,
    "GetRandomPercent": lambda game, who, ask: game.dice.randrange(100),
    "GetGlobalValue": lambda game, who, ask: ask.what.value,
    "GetItemCount": lambda game, who, ask: who.GetItemCount(game, ask.what),
    "GetIsID": lambda game, who, ask: who.base is ask.what,
    "GetIsVoiceType": lambda game, who, ask: _voice(who) in listed(ask.what),
    "GetIsAliasRef": lambda game, who, ask: ask.what.reference is who,
    "GetDead": lambda game, who, ask: who.dead,
    "GetDeadCount": lambda game, who, ask: ask.what.deaths,
    "GetActorValue": lambda game, who, ask: _actor_value(who, ask.what),
    "GetRelationshipRank": lambda game, who, ask: who.GetRelationshipRank(game, ask.what),
    "HasLinkedRef": lambda game, who, ask: ask.what in who.links,
    "GetInFaction": lambda game, who, ask: ask.what in who.factions,
    "GetFactionRank": lambda game, who, ask: who.factions.get(ask.what, -2),
    "GetCrimeGold": lambda game, who, ask: sum((ask.what or who.base.crime).bounty.values()),
    "GetCrimeGoldViolent": lambda game, who, ask: (ask.what or who.base.crime).bounty[True],
    "GetCrimeGoldNonviolent": lambda game, who, ask: (ask.what or who.base.crime).bounty[False],
    "GetInCell": lambda game, who, ask: who.cell is ask.what,
    "GetInWorldspace": lambda game, who, ask: who.cell is not None and who.cell.world in listed(ask.what),
    "GetQuestRunning": lambda game, who, ask: ask.what.known().running,
    "GetStage": lambda game, who, ask: ask.what.GetStage(game),
    "GetStageDone": lambda game, who, ask: ask.second in ask.what.known().done}


def holds(game, asks, who):
    """Whether conditions hold for somebody."""
    def answer(ask):
        if ask.function not in QUESTIONS:
            raise ValueError(f"nobody here can answer {ask.function}")
        value = ask.value.value if isinstance(ask.value, GlobalVariable) else ask.value
        return ask.compare(float(QUESTIONS[ask.function](game, ask.of or who, ask)), value)

    return all(any([answer(ask) for ask in block]) for block in blocks(asks))


# What can be said

class Topic(Form):
    """A sentence of the player or another occasion to speak. kind has the names of KINDS in talk.py, and offer
    those of OFFERS there for the topic that opens a branch. answers are in the order of the file."""

    quest = says = kind = offer = None
    priority = 0

    def __init__(self, name):
        super().__init__(name)
        self.answers = []


class TopicInfo(Form):
    """An answer. It shares a recorded line, given as a number in Skyrim.esm, or has words of its own.

    says replaces the topic's sentence, then are the topics that follow, flags the names of FLAGS in talk.py and
    "goes on", hours the time until it can be given again, and calls the functions to call: {moment: (script,
    function)}. recorded has the seconds of recordings of our own by the number of the text, from 1. given is the
    hour at which it was given last."""

    topic = says = line = given = None
    hours, words, asks, then, flags, calls = 0, (), (), (), (), {}

    def __init__(self, name):
        super().__init__(name)
        self.recorded = {}

    @native
    def GetOwningQuest(self, game) -> "Quest":
        return self.topic.quest

    def rests(self, game):
        """Whether it has been given too recently, or once and for all."""
        return self.given is not None and ("once" in self.flags or game.clocks["game"] - self.given < self.hours)

    def lasts(self):
        """Real seconds: half a second more than the recording or, without one, than 0.15 for each letter. In Skyrim
        59 letters took 9.1 seconds, and a silent recording of 3 seconds 3.5."""
        return sum(self.recorded.get(number, Fraction(15 * len(word), 100)) + Fraction(1, 2)
                   for number, word in enumerate(self.words, 1)) or SPOKEN


def fitting(game, topic, person):
    """The answer that somebody would give to a topic now, or None. Of a row of random ones, any that fits."""
    if not topic.quest.running or not holds(game, topic.quest.asks, person):
        return None
    row = []
    for answer in topic.answers:
        if not answer.rests(game) and holds(game, answer.asks, person):
            if "random" not in answer.flags:
                return game.dice.choice(row) if row else answer
            row.append(answer)
        if row and "last" in answer.flags:
            break
    return game.dice.choice(row) if row else None


def _topics(game, *wanted):
    """The topics of these kinds or offers, those of the most important quest first."""
    found = [thing for thing in game.names.values() if isinstance(thing, Topic) and (
        thing.kind in wanted or thing.offer in wanted)]
    return sorted(found, key=lambda topic: -topic.quest.priority)


def offers(game, person, topics=()):
    """What the player can say to somebody at this moment, as {sentence: answer} from the top of his list. topics
    are those to which an answer has led, otherwise every subject counts."""
    rows = [(topic, fitting(game, topic, person)) for topic in topics or _topics(game, "list")]
    rows.sort(key=lambda row: -row[0].priority)
    return {_sentence(topic, answer): answer for topic, answer in rows if answer}


def _sentence(topic, answer):
    """The game shows dots in place of a figure that the quest does not list."""
    figures = {figure.name.lower(): f"{value:.0f}" for figure, value in topic.quest.figures.items()}
    return FIGURE.sub(lambda found: figures.get(found[1].lower(), "[...]"), answer.says or topic.says or "")


def run(game, form, moment, who):
    """Start the function that the game calls at this moment, if an answer or a package has one."""
    script, function = form.calls.get(moment, (None, None))
    return [game.start(form, function, who, script=script.lower())] if script else []


class Talk:
    """One conversation. said holds the answers so far, and None for a greeting of the stock game. offers has the
    player's list as {sentence: answer}, which is empty while the person speaks.

    The person stands still for as long as it lasts. It ends with an answer that says goodbye, when the player
    leaves, or when the person is no longer there.
    """

    def __init__(self, game, person):
        if game.talk or person.dead or person.disabled or person is game.player or not game.near(person):
            raise ValueError(f"nobody can talk to {person} now")
        self.game, self.person, self.said, self.offers, self.threads = game, person, [], {}, []
        self.answer = self.until = None  # What is being said, and the moment of play at which it ends
        game.talk = self
        game.living.append(self)
        first = next(filter(None, (fitting(game, topic, person) for topic in (
            *_topics(game, "at once"), *_topics(game, "greeting")))), None)
        if first:
            self._give(first)
        else:
            self.said.append(None)
            self.offers = offers(game, person)

    def _give(self, answer):
        self.answer, self.until, self.offers = answer, self.game.clocks["play"] + answer.lasts(), {}
        answer.given = self.game.clocks["game"]
        self.said.append(answer)
        self.threads += run(self.game, answer, BEGIN, self.person)

    def stops(self, game):
        """The moment at which the answer ends, for FakeGame."""
        return [("play", self.until)] if self.answer else []

    def live(self, game):
        """Go on once an answer has been spoken. The list is made before the function at its end has run, so what
        that changes shows only in the list after the next answer."""
        if self.person.dead or self.person.disabled or not game.near(self.person):
            return self.leave()
        if not self.answer or game.clocks["play"] < self.until:
            return
        answer, self.answer = self.answer, None
        follows = fitting(game, answer.then[0], self.person) if "goes on" in answer.flags else None
        if "goodbye" in answer.flags:
            self.leave()
        elif not follows:  # If nothing fits where the answer leads, every subject is on offer
            leads = () if "goes on" in answer.flags else answer.then
            self.offers = offers(game, self.person, leads) or offers(game, self.person)
        self.threads += run(game, answer, END, self.person)
        if follows:
            self._give(follows)

    def leave(self):
        """End it. Functions that have begun go on, but the one at the end of an unfinished answer never runs."""
        if self.game.talk is self:
            self.game.talk = None
            self.game.living.remove(self)
        self.answer, self.offers = None, {}

    def listen(self):
        """Let time pass until the player can choose again or the talk is over, and until every function that it
        started has ended."""
        self.game.settle()  # What an answer does begins at once, so the next list knows of it
        while self.answer or self.threads:
            if self.answer:
                self.game.pass_time()
                self.game.settle()
            else:
                self.game.finish(self.threads.pop(0))

    def pick(self, sentence):
        """The player says something that is on offer. The answer begins, and no time has passed yet."""
        if sentence not in self.offers:
            raise ValueError(f"{sentence!r} is not on offer, only {', '.join(self.offers) or 'nothing'}")
        self._give(self.offers[sentence])

    def say(self, sentence, *buttons):
        """The player says something, hears it out and presses these buttons in the boxes that follow. Returns the
        answers. The boxes are in game.shown."""
        self.listen()
        before = len(self.said)
        self.pick(sentence)
        self.game.choices.extend(buttons)
        self.listen()
        if self.game.choices:
            raise ValueError(f"{len(self.game.choices)} buttons were never pressed")
        return self.said[before:]


def speak_to(game, person):
    """The player speaks to somebody and hears the greeting. Returns the Talk."""
    talk = Talk(game, person)
    talk.listen()
    return talk
