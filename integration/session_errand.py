"""The wages of the miners, carried in the running game with nobody at the keyboard.

    python -B -m integration.live errand         about eight minutes
    python -B -m integration.rehearse errand     the same in the simulated game

The courier brings the letter. Before three paydays a stranger takes the wages from the clerk and hands over all of
them, then half, then nothing. In the end six pieces of food lie over night in the pocket of a miner whose wages are
late. SIPaydayTest does all that, and expected() lives through the same days in branch.py.

No key reaches the game while the PC is locked. So the session brings test copies of two of the game's own windows,
made anew each time: the dialogue window chooses the sentences in WAYS, and the message box presses its last button
after some seconds. If the first one does nothing, the script calls what the answers call, and only that claim fails.
Then somebody at the keyboard has to show that the answers do their work, which takes a minute.

If the letter needs a second sheet, size 14 helps. If food is gone before eight, "eat": 0 in SIPackCamp does.
"""

from fractions import Fraction
import math
import textwrap

from branch import CUSHION, PAID, Branch
from integration import (branch_plugin, esp, fake_forms, fake_game, fake_people, journal, live, robot, session_days,
                         talk, texts)
from integration.test_plugins import CLOCK, KINDS
from integration.vm import native


NAME = "SIErrandTest.esp"
# What the script needs, by its name in the mod or by its number in the stock game
OURS = {"Branch": "SIBranchQuest", "Journal": "SIStoryQuest", "Letter": "SILetter", "Talk": "SITalk",
        "Meals": "SICrewFood", "Solveig": "Solveig", "Brokk": "Brokk", "Hallbera": "Hallbera",
        "StreetDoor": "StreetDoor", "Counter": "VisitorSpot"}
STOCK = {"Courier": (0x039F82, b"QUST"), "Smithy": (0x01DB52, b"REFR"), "Gold": (0x00000F, b"MISC")}
FOOD = 0x065C97, 0x064B2E, 0x064B31  # Bread, a red apple and a wedge of cheese, in the order in which the crew eats
OF_COURSE = 0x0DBA22  # A recorded line for an answer that nobody ever hears

# What the dialogue window chooses, by the number that the script gives it: seconds before that, and the beginning of
# the sentence. A page needs its time before the next one. A sentence that is not on offer ends the talk, so LEAVE does
LEAVE = "\n"
WAYS = (
    ((3, "You wrote that you pay"), (8, "I'll carry the wages"), (3, LEAVE)),
    ((3, "The bank sends me"), (3, "Here are"), (4, LEAVE)),
    ((3, "I'll carry the wages"), (3, "I still have the miners' wages"), (8, LEAVE)),
    ((3, "The bank sends me"), (3, "Three hundred"), (8, LEAVE)),
    ((3, "Why is there so little coin"), (8, "Here are the"), (4, "The miners' wages are"), (4, LEAVE)),
    ((3, "Has your crew been paid"), (8, LEAVE)),
    ((3, "Why is there so little coin"), (8, LEAVE)))
# The talks in their order: the way, SIWagesAt before it, and the page that has to come, with its figures
TALKS = (
    (1, 0, "SIClerkOfferText", (600, 1)), (2, 1, None, ()), (3, 0, "SIClerkRoadText", (600, 1)),
    (4, 1, "SIForemanPartText", (300, 300)), (6, 3, "SIForemanLostText", (1, 750, 300)),
    (5, 3, "SIClerkOwedText", (270,)), (3, 0, "SIClerkRoadText", (600, 1)), (7, 3, "SIClerkOwedText", (520,)))
CLOSES = 3  # Seconds that a page stays open
LISTED = 1  # The state of the dialogue window in which the player can choose

# The lines 5 and 10 of the player's journal at each moment that the script names: 0 not there, 1 shown, 2 completed,
# 3 failed
GOALS = {"begin": (0, 0), "read": (1, 0), "inside": (2, 0), "carries all": (2, 1), "brings all": (2, 2),
         "paid": (2, 2), "carries half": (2, 1), "brings half": (2, 1), "late": (2, 3), "makes good": (2, 3),
         "paid late": (2, 3), "keeps all": (2, 1), "lost": (2, 3), "fed": (2, 3)}
EVENING, MORNING = ("seven", "later", "after bed"), ("half past seven", "half past eight")
PICTURES = {
    "the letter": "all of it on one sheet",
    "the mark at the door of the bank": "an arrow at the door, and the mark on the compass",
    "the mark over Solveig": "the arrow over her head",
    "the mark over Brokk": "the arrow over his head",
    "talk 1": "she says: Maybe you can help me. The last sentence is the number 1",
    "talk 6": "she says: You could have just asked",
    "Hallbera in the camp": "she is at the fire"}


# --- The two windows. robot.py explains the lines of these scripts

def _name(what):
    return "name", what


def _do(*call):
    return "do", ("call", *call)


def _waited(milliseconds):
    return ">", ("-", ("time",), _name("robotSince")), milliseconds


BEGINS_TO_WAIT = "if", ("==", _name("robotSince"), 0), [("set", "robotSince", ("time",))]


def presses():
    """What the message box does with every picture of the screen: it presses its last button after a while."""
    menu = _name("MessageMenu")
    buttons = "get", menu, "MessageButtons"
    last = "-", ("get", buttons, "length"), 1
    return [("if", ("<", last, 0), [("set", "robotSince", 0)], [BEGINS_TO_WAIT, ("if", _waited(1000 * CLOSES), [
        ("set", "robotSince", 0), _do(menu, "ClickCallback", ("object", "target", ("get", buttons, last)))])])]


def chooses(ways=WAYS):
    """What the dialogue window does. The number of the way is the last sentence in the player's list."""
    menu = _name("DialogueMenu_mc")
    topics = "get", menu, "TopicList"
    rows = "get", topics, "EntriesA"
    sentence = "get", ("get", rows, _name("robotRow")), "text"

    def each(*lines):
        return [("set", "robotRow", 0), ("while", ("<", _name("robotRow"), ("get", rows, "length")), [
            *lines, ("set", "robotRow", ("+", _name("robotRow"), 1))])]

    begin = each(*(("if", ("==", sentence, str(number)), [("set", "robotStep", 100 * number)])
                   for number in range(1, len(ways) + 1)))
    plan = [("if", ("==", _name("robotStep"), 100 * number + i), [
        ("set", "robotWait", 1000 * seconds), ("set", "robotWords", words)])
        for number, way in enumerate(ways, 1) for i, (seconds, words) in enumerate(way)]
    choose = [("set", "robotStep", ("+", _name("robotStep"), 1)), ("put", topics, "iSelectedIndex", _name("robotAt")),
              ("put", topics, "iScrollPosition", _name("robotAt")), _do(menu, "onSelectionClick")]
    act = [("set", "robotSince", 0), ("set", "robotAt", -1),
           *each(("if", ("==", ("call", sentence, "indexOf", _name("robotWords")), 0), [
               ("set", "robotAt", _name("robotRow"))])),
           ("if", ("<", _name("robotAt"), 0), [("set", "robotStep", -1), _do(menu, "StartHideMenu")], choose)]
    return [("if", ("==", ("get", menu, "eMenuState"), LISTED), [
        BEGINS_TO_WAIT, ("if", ("==", _name("robotStep"), 0), begin), *plan,
        ("if", (">", _name("robotStep"), 0), [("if", _waited(_name("robotWait")), act)])], [("set", "robotSince", 0)])]


def script(rows):
    """The actions that let a window do this with every picture of the screen."""
    return robot._rows([("set", "robotSince", 0), ("set", "robotStep", 0),
                        ("put", _name("this"), "onEnterFrame", ("function", rows))]) + b"\0"


def window(name, rows):
    """A window of the installed game that works by itself."""
    return robot.with_script(robot.stock(name), script(rows))


# --- The plugin

def files(scripts):
    """The finished mod, the plugin that works for its bank, and the two windows."""
    mod, contents, shop, form = session_days.beside(
        NAME, "Works for the bank by itself. Not part of the mod.", scripts)
    _, away = shop.room("SIErrandRoom", 2)
    way = shop.plugin.add(b"GLOB", shop.number(), "SIErrandWay", [(b"FNAM", b"s"), (b"FLTV", bytes(4))])
    quest = shop.plugin.quest(
        shop.number(), "SIErrandTest", start=True, once=True, priority=1, shows=[way],
        conditions=[esp.condition("GetIsID", form("SIClerk"), either=True), esp.condition("GetIsID", form("SIBrokk"))],
        scripts=[esp.Script("SIPaydayTest", {
            **{name: form(what) for name, what in OURS.items()},
            **{name: form(number) for name, (number, _) in STOCK.items()}, "Food": list(map(form, FOOD)),
            "GameHour": form(CLOCK["GameHour"]), "Away": away, "Way": way})])
    subject, topic = shop.number(), shop.number()
    shop.plugin.add(b"DLBR", subject, "SIErrandSubject", talk.branch_fields(quest, shop.plugin.own(topic)))
    said = shop.plugin.topic(topic, "SIErrandNumber", talk.topic_fields(
        quest, shop.plugin.own(subject), "<Global=SIErrandWay>", priority=0))
    shop.plugin.answer(said, shop.number(), talk.answer_fields(form(OF_COURSE)))
    kinds = {**KINDS, **dict(STOCK.values()), **dict.fromkeys(FOOD, b"ALCH")}
    return {**mod, **shop.finish(scripts, kinds=kinds, master=contents),
            "Interface/messagebox.swf": window("messagebox", presses()),
            "Interface/dialoguemenu.swf": window("dialoguemenu", chooses())}


# --- What has come of it

def expected():
    """The same errands by the rules of branch.py. Returns {moment: the figures that the script writes down, and how
    much more coin he has than in the beginning}, and how many of the six pieces of food are left."""
    town, seen, purse = Branch(), {}, 0

    def note(*moments):
        out = 2 if town.out else int(town.notice != PAID)
        for moment in moments:
            seen[moment] = [town.vault, town.pouch, town.wages_sent, town.lacking, town.player_claim, town.notice,
                            town.strike_lost, out, purse]

    def until(day, hour):
        town.advance_to(24 * (day - 1) + hour)

    note("begin", "read")
    town.first_visit()
    note("inside")
    purse += town.entrust()
    note("carries all")
    purse -= town.hand_over(purse)
    note("brings all")
    until(1, 8)
    note("paid")
    until(4, 11)
    purse += town.entrust()
    note("carries half")
    purse -= town.hand_over(300)
    note("brings half")
    until(5, 9)
    note("late")
    purse -= town.deposit(-town.player_claim) + town.deposit(town.owed - town.pouch + CUSHION - town.vault)
    note("makes good")
    until(6, 8)
    note("paid late")
    until(9, 11)
    purse += town.entrust()
    note("keeps all")
    until(10, 9)
    note("lost")
    until(10, 19)
    town.outside("meals", 2 * len(FOOD))
    until(11, 8)
    note("fed")
    return seen, town.meals


def told(log, who):
    """What a session's own script has written, {first word: [the words after it, line by line]}, in lower case."""
    found = {}
    for row in journal.rows(log):
        if row[0] == who and len(row) > 1:
            found.setdefault(row[1], []).append(row[2:])
    return found


def town(log):
    """The rows of the journal that the town keeps for itself."""
    return [row for row in journal.rows(log) if row[0] == session_days.TOWN.lower()]


def books(log):
    """Claims about that journal."""
    rows = town(log)
    problems = "; ".join(line for found in journal.replay(rows).values() for line in found[:4])
    days = sum(row[2:3] == ["books"] for row in rows)
    yield f"The books of {days} days agree with branch.py", bool(days) and not problems, problems
    late = [f"day {row[1]}" for row in journal.rows(log) if row[0] == "late"]
    yield "No hour came late", not late, " ".join(late)


def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    found = told(log, "errand")

    def words(name):
        return next(iter(found.get(name, [])), [])

    yield from books(log)
    yield "The mod has posted its letter by itself", words("posted") == ["1"], ""
    seconds, *letters = words("courier") or [""]
    yield "The courier brings it", letters == ["1", "0"], f"after {seconds} seconds outdoors"
    yield "The door leads into the bank", words("inside") == ["1"], ""
    seen, meals = expected()
    states = {moment: list(map(int, row)) for moment, *row in found.get("state", ())}
    purse = states.get("begin", [0])[-1]
    for moment, wanted in seen.items():
        ready, *figures, visit, errand, coin = states.get(moment, [0] * 12)
        yield (f"{moment}: books and purse are as in branch.py", ready == 1 and [*figures, coin - purse] == wanted,
               f"{figures} {coin - purse}, expected {wanted}")
        yield f"{moment}: so is his journal", ready == 1 and (visit, errand) == GOALS[moment], f"{visit} {errand}"
    talks = [list(map(int, row)) for row in found.get("talk", ())]
    chosen = sum(row[1] for row in talks)
    yield "The window chose every sentence, and the answers did their work", chosen == len(TALKS), f"{chosen} talks"
    talks += [[0] * 4] * len(TALKS)
    for i, ((way, figure, page, _), (number, _, count, before)) in enumerate(zip(TALKS, talks), 1):
        yield f"talk {i}: {'one page' if page else 'no page'} comes", (number, count) == (way, bool(page)), count
        yield f"talk {i}: what he can say is up to date without help", (number, before) == (way, figure), before
    food = {moment: list(map(int, row)) for moment, *row in found.get("pocket", ())}
    for moment in (*EVENING, MORNING[0]):
        yield f"{moment}: all six pieces are in her pocket", food.get(moment, [])[:-1] == [2, 2, 2, 6], food.get(moment)
    left, gone = [], 2 * len(FOOD) - meals
    for _ in FOOD:
        left.append(max(0, 2 - gone))
        gone -= 2 - left[-1]
    yield (f"{MORNING[1]}: what {2 * len(FOOD) - meals} miners eat is gone, and in the order of their list",
           food.get(MORNING[1], [])[:-1] == [*left, meals], food.get(MORNING[1]))
    camp = {number for number, name in session_days.Days().names.items() if name == "SIPackCamp"}
    yield "She was in the camp all that time", {food.get(moment, [0])[-1] for moment in EVENING} == camp, ""
    yield "The session reached its end", words("done") == ["11"], " ".join(words("done"))
    pages = {f"talk {i} page 1": texts.PAGES[page][1] % figures
             for i, (_, _, page, figures) in enumerate(TALKS, 1) if page}
    for title, shows in {**PICTURES, **pages}.items():
        yield f"LOOK at {title}: {textwrap.shorten(shows, 140)}", None, ""


def judge(log):
    return journal.report(met(log))


# --- What the simulated game needs for this

class Stranger:
    """Does there what the dialogue window does in Skyrim, and what the stock courier does."""

    name = "Stranger"

    def __init__(self, game):
        self.talk, self.way, self.step, self.at = None, 0, 0, None
        self.courier = next(thing for thing in game.names.values() if isinstance(thing, fake_forms.WICourierScript))

    def stops(self, game):
        return [("play", game.clocks["play"] + Fraction(1, 2))]

    def live(self, game):
        now, outdoors = game.clocks["play"], game.player.cell and game.player.cell.world
        if game.talk is not self.talk:
            self.talk, self.way, self.step, self.at = game.talk, 0, 0, None
        if self.talk:
            self.choose(now)
        elif self.courier.waiting and outdoors:
            self.at = self.at or now + 10
            if now >= self.at:
                self.courier.GiveItemsToPlayer(game)

    def choose(self, now):
        offers = list(self.talk.offers)
        self.way = self.way or next((int(words) for words in offers if words.isdigit()), 0)
        if not offers or not self.way:
            self.at = None
            return
        seconds, words = WAYS[self.way - 1][self.step]
        self.at = self.at or now + seconds
        if now >= self.at:
            sentence = next((said for said in offers if said.startswith(words)), None)
            self.step, self.at = self.step + 1, None
            self.talk.pick(sentence) if sentence else self.talk.leave()


class Sheet(fake_forms.ObjectReference):
    """A letter on the ground."""

    @native
    def Activate(self, game, who: "ObjectReference", default_only: "Bool" = False) -> "Bool":
        game.tell(self, "OnRead")
        game.open_box()
        return True


class Visitor(fake_people.Actor):
    """The player."""

    @native
    def DropObject(self, game, item: "Form", count: "Int" = 1) -> "ObjectReference":
        """Only something to read. rehearse.py gives a letter its script in the hand of the reader."""
        game.move(item, count, self, None)
        name = f"{item.name} in hand"
        sheet = game.names.get(name) or game.add(Sheet(name, item), file=None)
        sheet.__class__ = Sheet
        return sheet

    @native
    def GetHeadingAngle(self, game, other: "ObjectReference") -> "Float":
        east, north, _ = (there - here for there, here in zip(other.position, self.position))
        return (math.degrees(math.atan2(east, north)) - self.heading + 180) % 360 - 180


class Game(fake_game.Game):
    @native
    def DisablePlayerControls(game, move: "Bool", fight: "Bool", switch: "Bool", look: "Bool", sneak: "Bool",
                              menu: "Bool", activate: "Bool", journal: "Bool", view: "Int"):
        """Closes an open letter in Skyrim. Here every page closes by itself."""

    @native
    def EnablePlayerControls(game, move: "Bool", fight: "Bool", switch: "Bool", look: "Bool", sneak: "Bool",
                             menu: "Bool", activate: "Bool", journal: "Bool", view: "Int"):
        """Nothing here has taken them away."""


def prepare(made):
    made.game.player.__class__ = Visitor
    made.game.living.append(Stranger(made.game))


TEST = live.Test(files, ("SIPaydayTest", "SIAlone", *branch_plugin.SCRIPTS), (branch_plugin.NAME, NAME),
                 "SkyrimIndustry", "errand,done", judge, 900,
                 simulated=dict(clamp=True, classes=(*fake_people.CLASSES, Game)), prepare=prepare, answers=(0,) * 20)
