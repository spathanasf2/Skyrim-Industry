"""A small simulated Skyrim, so that compiled scripts can be tested without starting the game.

It has forms, inventories, menus, clocks, timers, logs and saves, but only the engine
functions that our scripts use and a few more that such scripts often need. Any other call
is a Fault, never a guess. A function also refuses what we do not know the game's answer to,
such as starting a stopped quest again.

    game = FakeGame([teller, branch])                       # pex.Script objects
    box = game.add(ObjectReference("Vault", game.add(Container("Strongbox"))))
    quest = game.add(Quest("Branch"))
    game.attach(quest, "SIBranch", VaultBox=box, Gold=game.gold)
    game.play(24)                                           # hours

Classes are named like Papyrus types and their @native methods like Papyrus functions. A
test may call these too, giving the game first: box.AddItem(game, game.gold, 100).

fake_forms.py has the things in this game. fake_people.py adds people who have something to do all
day, and fake_talk.py what they say.
"""

from collections import Counter, namedtuple
import copy
from fractions import Fraction
import functools
import math
import random
import re

from .fake_forms import (Activator, Actor, ActorBase, Alias, Cell, Container, Door, Flora, Form, FormList, Furniture,
                         GlobalVariable, Item, Keyword, Message, MiscObject, ObjectReference, Perk, Quest,
                         ReferenceAlias, Static, Weapon, WICourierScript, WorldSpace, listed, milliseconds)
from .vm import Machine, Pause, Program, Thing, native, single


Move = namedtuple("Move", "source item count target")  # None as source or target: created or destroyed
Shown = namedtuple("Shown", "message numbers text choice")
READING = 1  # Real seconds until a player answers a message box
DYING = 8  # Real seconds from the player's death until the last save has been loaded
UNIT = Fraction(24, 1000)  # Hours. Timers in game time go by whole thousandths of a day
SOONEST = Fraction(1, 1800)  # Hours until a timer that is due at once. A tenth of a second at TimeScale 20
SQUARE = 4096  # The outdoor map is cut into squares of this width. Two around the player's own are loaded
# The other functions make a script wait for the next frame. Read in SkyrimSE.exe, where 74 of 668 are registered as
# needing no such wait. It agrees with every log of 25 December 2026, with 16 milliseconds for each of the others.
# AddItem, Enable and Disable are among the 74, but they wait for a queue that the next frame works off
AT_ONCE = frozenset("""
    Debug.CloseUserLog Debug.OpenUserLog Debug.Trace Debug.TraceUser Game.GetForm Game.GetFormFromFile
    GlobalVariable.GetValue GlobalVariable.GetValueInt GlobalVariable.Mod GlobalVariable.SetValue
    GlobalVariable.SetValueInt GlobalVariable.get_Value GlobalVariable.set_Value
    Math.Ceiling Math.Floor Math.abs Math.cos Math.sin Math.sqrt
    ObjectReference.AddInventoryEventFilter ObjectReference.DisableNoWait ObjectReference.EnableNoWait
    Alias.GetOwningQuest Alias.RegisterForSingleUpdate Alias.RegisterForSingleUpdateGameTime
    Alias.UnregisterForUpdate Alias.UnregisterForUpdateGameTime ReferenceAlias.AddInventoryEventFilter
    ReferenceAlias.ForceRefTo ReferenceAlias.GetActorReference ReferenceAlias.GetReference""".split())


class Pocket:
    """What the game puts into somebody's pocket by itself: one of each row, where None is nothing and (gold, 7) is seven
    coins. own is what it still knows as its own."""

    def __init__(self, rows, away):
        self.rows, self.away, self.own = rows, away, Counter()


class Shared(list):
    """A list that a game has in common with its saves."""

    def __deepcopy__(self, memo):
        return self


@functools.lru_cache(maxsize=None)
def _waits(cls, name):
    return not any(f"{kind.__name__}.{name}" in AT_ONCE for kind in cls.__mro__)


# Static functions

class Game:
    @native
    def GetPlayer(game) -> "Actor":
        return game.player

    @native
    def GetForm(game, number: "Int") -> "Form":
        return game.forms.get(number % 2**32)

    @native
    def GetFormFromFile(game, number: "Int", file: "String") -> "Form":
        if file.lower() not in game.files:
            raise ValueError(f"there is no file {file}")
        return game.forms.get(game.files.index(file.lower()) << 24 | number % 2**24)

    @native
    def FindClosestReferenceOfTypeFromRef(game, base: "Form", center: "ObjectReference",
                                          radius: "Float") -> "ObjectReference":
        """The game looks only at what is loaded, which here is the player's cell."""
        if center is None or center.cell is not game.player.cell:
            raise ValueError(f"{center} is not where the player is")
        near = [row for row in game.names.values() if isinstance(row, ObjectReference) and row.base is base
                and row.cell is center.cell and math.dist(row.position, center.position) <= radius]
        if any(row.disabled or row.gone for row in near):
            raise ValueError(f"whether the game finds a disabled or deleted {base} is not known")
        return min(near, key=lambda row: math.dist(row.position, center.position), default=None)

    @native
    def ForceFirstPerson(game):
        """Has no effect here."""

    @native
    def EnableFastTravel(game, on: "Bool" = True):
        """Nothing forbids it here."""

    @native
    def FastTravel(game, place: "ObjectReference"):
        """The player is there, or at the mark that belongs to a place on the map. The clock has moved on by the time
        that a runner needs for the straight way, at 370 units a second."""
        there = place.links.get(None, place) if place.marker else place
        seconds = math.dist(game.player.position, there.position) / 370
        game.player.arrive(game, there.cell, there.position)
        game.jump(Fraction(round(seconds * game.time_scale.value), 3600))

    @native
    def RequestSave(game):
        game.save_asked = True

    @native
    def RequestAutoSave(game):
        game.save_asked = True


class Debug:
    @native
    def SetGodMode(game, on: "Bool"):
        """Nothing here can hurt the player anyway. The mark is for Actor.Kill."""
        game.safe = on

    @native
    def Notification(game, text: "String"):
        game.notices.append(text)

    @native
    def MessageBox(game, text: "String"):
        """The script does not wait for this box, but the game stands still until it is closed."""
        game.boxes.append(text)
        game.open_box()

    @native
    def Trace(game, text: "String", severity: "Int" = 0):
        if not 0 <= severity <= 2:
            raise ValueError(f"there is no severity {severity}")
        game.traces.append(text)

    @native
    def OpenUserLog(game, name: "String") -> "Bool":
        if name.lower() in game.logs or not re.fullmatch(r"[A-Za-z0-9_ ]+", name):
            return False
        game.logs[name.lower()] = []
        return True

    @native
    def TraceUser(game, name: "String", text: "String", severity: "Int" = 0) -> "Bool":
        if not 0 <= severity <= 2:
            raise ValueError(f"there is no severity {severity}")
        if name.lower() not in game.logs:
            return False
        game.logs[name.lower()].append(text)
        return True

    @native
    def CloseUserLog(game, name: "String"):
        if name.lower() in game.logs:
            game.closed_logs.append((name.lower(), game.logs.pop(name.lower())))

    @native
    def QuitGame(game):
        for thread in list(game.threads):
            game.end(thread)
        game.timers.clear()
        game.over = True


class Utility:
    @native
    def Wait(game, seconds: "Float"):
        return game.sleep("play", seconds)

    @native
    def WaitMenuMode(game, seconds: "Float"):
        return game.sleep("real", seconds)

    @native
    def WaitGameTime(game, hours: "Float"):
        """This too ends early, by up to a thousandth of a day."""
        if hours > 0:
            day = single(game.days_passed.value + single(hours * single(1 / 24)))
            return Pause("game", game.when(int(single(day * 1000))))

    @native
    def SetINIBool(game, setting: "String", value: "Bool"):
        """No setting changes anything here."""

    @native
    def IsInMenuMode(game) -> "Bool":
        return game.in_menu()

    @native
    def GetCurrentGameTime(game) -> "Float":
        return game.days_passed.value

    @native
    def GetCurrentRealTime(game) -> "Float":
        return float(game.clocks["real"])

    @native
    def RandomInt(game, low: "Int" = 0, high: "Int" = 100) -> "Int":
        """Both numbers can come up, and their order does not matter."""
        return game.dice.randint(min(low, high), max(low, high))

    @native
    def RandomFloat(game, low: "Float" = 0.0, high: "Float" = 1.0) -> "Float":
        return game.dice.uniform(low, high)


class Math:
    @native
    def abs(game, value: "Float") -> "Float":
        return abs(value)

    @native
    def Ceiling(game, value: "Float") -> "Int":
        return math.ceil(value)

    @native
    def Floor(game, value: "Float") -> "Int":
        return math.floor(value)

    @native
    def sin(game, value: "Float") -> "Float":
        """Of an angle in degrees."""
        return math.sin(math.radians(value))

    @native
    def cos(game, value: "Float") -> "Float":
        return math.cos(math.radians(value))

    @native
    def sqrt(game, value: "Float") -> "Float":
        return math.sqrt(value)


CLASSES = (Form, Quest, GlobalVariable, Message, WorldSpace, Cell, ActorBase, Container, Activator, Door, Static,
           Furniture, Flora, MiscObject, Weapon, Keyword, Perk, FormList, ObjectReference, Actor, Alias,
           ReferenceAlias, WICourierScript, Game, Debug, Utility, Math)


class FakeGame(Machine):
    """The world, its clocks and what the scripts did in it. A save copies all of it, but no functions: what one of
    them holds would still belong to the old game. So nothing in here is kept in a lambda.

    journal   every Move of items
    choices   planned answers to message boxes: button numbers, or (number, action) to run something
              while that box is open
    shown     every Shown message
    notices, boxes and traces hold the lines of Debug's functions
    logs      the lines of each open user log by lower-case name. closed_logs has (name, lines)
    saves     what RequestSave wrote, also of games loaded from these saves
    living    whatever does something by itself: people, and the conversation in talk

    Time has three clocks. real runs always, play stops in menus, and game holds the hours since the
    calendar began and runs TimeScale times as fast as play. All stand still while a script can run.
    """

    def __init__(self, scripts, day=0, hour=8, clamp=False, unseen=1, classes=CLASSES, **options):
        """clamp cuts impossible item counts down, as the game may do, instead of raising. unseen is how fast
        people go whom nobody sees, compared with others. classes are the engine types, for example those of
        fake_people. options are seed, limit, careless, pace and frame of the Machine."""
        super().__init__(Program(scripts), classes, **options)
        self.clamp, self.over, self.dead = clamp, False, False
        self.safe = False  # The player is in god mode
        self.unseen, self.living, self.talk = unseen, [], None
        self.doors = None  # A fake_people.Doors
        self.pockets = {}  # Of whom the game fills them: a Pocket. See stock_pocket
        self.lived = None  # The clocks when everybody in living was asked last
        self.names, self.forms, self.files = {}, {}, []
        self.journal, self.choices, self.shown = [], [], []
        self.notices, self.boxes, self.traces, self.logs, self.closed_logs = [], [], [], {}, []
        self.saves, self.save_asked = Shared(), False
        self.dice = random.Random(0)
        self.timers = {}  # (object, event): (clock, moment)
        self.asked = None  # The clocks when the timers were looked at last
        self.menu_until = 0  # Real time at which the last open box closes
        self.gold = self.add(MiscObject("Gold001", weight=0), 0xF, "Skyrim.esm")
        base = self.add(self.kinds["actorbase"]("PlayerBase"), 0x7, "Skyrim.esm")
        self.player = self.add(self.kinds["actor"]("Player", base, values={"CarryWeight": 300}), 0x14, "Skyrim.esm")
        self.living.clear()  # He does nothing by himself
        self.game_hour = self.add(GlobalVariable("GameHour", hour), 0x38, "Skyrim.esm")
        self.days_passed = self.add(GlobalVariable("GameDaysPassed", 1), 0x39, "Skyrim.esm")
        self.time_scale = self.add(GlobalVariable("TimeScale", 20), 0x3A, "Skyrim.esm")
        self.day = day  # Midnights passed. A new game starts at 0
        self.clocks.update(play=0, game=0)
        self._pass_hours(0)  # Sets the game clock to this day and hour

    # The world

    def objects(self):
        return self.names.values()

    def waits(self, cls, name):
        return _waits(cls, name)

    def known(self, thing):
        """Refuse an object that was never added, is of another copy of this game or has been deleted."""
        if self.names.get(thing.name) is not thing:
            raise ValueError(f"{thing} is not in this game. Add it, or use find after loading a save")
        if thing.gone:
            raise ValueError(f"{thing} has been deleted")
        return thing

    def attach(self, thing, script, **properties):
        return super().attach(self.known(thing), script, **properties)

    def shape(self, value, kind):
        value = super().shape(value, kind)
        return self.known(value) if isinstance(value, Thing) else value

    def add(self, thing, number=None, file="Test.esp"):
        """Register a form or alias under its name and return it. number is its ID within the file."""
        if thing.name in self.names:
            raise ValueError(f"there is already something called {thing.name}")
        if isinstance(thing, Form):
            if file and file.lower() not in self.files:
                self.files.append(file.lower())
            top = self.files.index(file.lower()) if file else 0xFF
            if number is None:
                number = next(n for n in range(0x800, 2**24) if top << 24 | n not in self.forms)
            thing.id = top << 24 | number
            if thing.id in self.forms:
                raise ValueError(f"{self.forms[thing.id]} already has the ID of {thing.name}")
            self.forms[thing.id] = thing
        self.names[thing.name] = thing
        if hasattr(thing, "live"):
            self.living.append(thing)
            if thing.base:
                thing.begin(self)
        return thing

    def find(self, name):
        """The object of this name in this copy of the game."""
        return self.names[name]

    def person(self, name):
        """The one person of this name or short name, or of the editor ID of the record or of the place."""
        found = [thing for thing in self.living if name in (thing.name, *getattr(thing, "called", ()))]
        if len(found) != 1:
            raise ValueError(f"{len(found)} people are called {name}")
        return found[0]

    def near(self, thing):
        """Whether a thing is loaded, disabled or not: it is in the player's room or, outdoors, at most two
        squares of the map away from him."""
        here = self.player.cell
        return thing.cell is here is not None and (here.world is None or all(
            abs(a // SQUARE - b // SQUARE) <= 2 for a, b in zip(thing.position[:2], self.player.position)))

    def around(self):
        """Things that would hear when the player comes or goes, because they or an alias that holds them have
        a script. People find out by themselves."""
        rows = (thing.reference if isinstance(thing, ReferenceAlias) else thing for thing in self.things)
        return [thing for thing in dict.fromkeys(rows) if isinstance(thing, ObjectReference) and thing.cell
                and thing is not self.player and not hasattr(thing, "live")]

    def quest_of(self, thing):
        return thing.quest if isinstance(thing, Alias) else thing if isinstance(thing, Quest) else None

    def tell(self, reference, event, *args):
        """Send an event of a reference to its scripts and to the aliases that hold it. Use this for events
        that nothing here causes by itself, such as OnLoad."""
        self.known(reference)
        hearers = [reference, *(thing for thing in self.things if isinstance(thing, ReferenceAlias)
                                and thing.reference is reference and thing.quest.running)]
        if event in ("OnItemAdded", "OnItemRemoved"):
            hearers = [thing for thing in hearers if not thing.filters
                       or any(args[0] in listed(item) for item in thing.filters)]
        return [thread for thing in hearers for thread in self.send(thing, event, *args)]

    def activate(self, reference, who=None):
        """Someone uses an object, by default the player. Returns the threads that this starts."""
        before = len(self.threads)
        reference.Activate(self, who or self.player)
        return self.threads[before:]

    def new_game(self):
        """Initialise the scripts of running quests, once or twice as Skyrim does, and all others once."""
        for thing in self.names.values():
            if isinstance(thing, Quest) and thing.running:
                thing.copy_figures()
        for thing in self.things:
            quest = self.quest_of(thing)
            if quest is None or quest.running:
                for _ in range(2 if quest and not quest.run_once else 1):
                    self.send(thing, "OnInit")

    # Items

    def move(self, item, count, source, target):
        """Move items and write it down. None as source creates them, None as target destroys them."""
        if not isinstance(item, Item) or type(count) is not int or source is target:
            raise ValueError(f"cannot move {count} of {item} from {source} to {target}")
        for thing in filter(None, (item, source, target)):
            self.known(thing)
            if not isinstance(thing, (Item, Actor)) and not isinstance(thing.base, Container):
                raise ValueError(f"{thing} is not a container, so the game would do nothing")
        held = source.items.get(item, 0) if source else count
        if self.clamp and source:  # Below zero takes everything from an actor and nothing from a box
            count = held if count < 0 and isinstance(source, Actor) else max(0, min(count, held))
        if self.clamp and not count:
            return
        if not 0 < count <= held:
            raise ValueError(f"cannot move {count} of {item}" + (f", {source} has {held}" if source else ""))
        if target and target.items.get(item, 0) + count >= 2**31:
            raise ValueError(f"{target} cannot hold that much of {item}")
        if source:
            source.items[item] -= count
            if not source.items[item]:
                del source.items[item]
            if source in self.pockets:  # The program takes its own first, and its mark does not go with them
                self.pockets[source].own[item] = max(0, self.pockets[source].own[item] - count)
            self.tell(source, "OnItemRemoved", item, count, None, target)
        if target:
            target.items[item] = target.items.get(item, 0) + count
            self.tell(target, "OnItemAdded", item, count, None, source)
        self.journal.append(Move(source, item, count, target))

    def stock_pocket(self, person, *rows):
        """From now on the game fills this pocket, one thing of each row. rows are those of the leveled lists."""
        self.pockets[person] = Pocket(rows, person.disabled)
        self.fill_pocket(person)

    def fill_pocket(self, person):
        """What the program does when somebody is shown again, when the player rises a level and when a room has long
        been empty (SkyrimSE.exe 2F2840, 785A00, 2CF9D0): it takes out what it still knows as its own and rolls again.
        Whether scripts hear of that is not known. Here they do, and nobody is named as the giver."""
        pocket = self.pockets[person]
        for item, count in list(pocket.own.items()):
            if count:
                self.move(item, count, person, None)
        pocket.own.clear()
        for row in pocket.rows:
            if item := self.dice.choice(row):
                item, count = item if isinstance(item, tuple) else (item, 1)
                self.move(item, count, None, person)
                pocket.own[item] += count

    def rob(self, holder, item=None, count=None):
        """The player takes things out of a pocket or a box, gold unless told otherwise. Returns how many
        he got, which is no more than there were. Of a body that the game has taken away he gets nothing."""
        item = item or self.gold
        there = 0 if getattr(holder, "gone_from_sight", False) else holder.items.get(item, 0)
        count = there if count is None else min(count, there)
        if count:
            self.move(item, count, holder, self.player)
        return count

    def audit(self):
        """Replay the journal and compare it with every inventory. Returns how many of each item were
        created less how many were destroyed, which stays the same while scripts only move items."""
        held, made = Counter(), Counter()
        for source, item, count, target in self.journal:
            held[source, item] -= count
            held[target, item] += count
            made[item] += count * ((source is None) - (target is None))
        for thing in self.names.values():
            for item, count in getattr(thing, "items", {}).items():
                held[thing, item] -= count
        wrong = [key for key, count in held.items() if count and key[0]]
        if wrong:
            raise ValueError(f"the journal and the inventories differ for {wrong}")
        return made

    # Menus

    def in_menu(self):
        return self.clocks["real"] < self.menu_until

    def open_box(self):
        """Open a box, after those already open. Returns the real time at which it closes."""
        self.menu_until = max(self.menu_until, self.clocks["real"]) + READING
        return self.menu_until

    def show(self, message, numbers):
        """What Message.Show does: check the numbers, take the next planned choice and wait for it."""
        thread = self.running
        if not thread:
            raise ValueError(f"only a script can show {message}")
        # The compiler fills up with 0.0, so the last other operand is the last number that was meant
        _, args = thread.frames[-1].routine.code[thread.frames[-1].pc]
        meant = max((n for n, arg in enumerate(args[3:], 1) if arg != 0.0), default=0)
        if meant != message.count:
            raise ValueError(f"{message} has places for {message.count} numbers, but the script gives"
                             f" {meant}")
        numbers = numbers[:message.count]
        choice, action = -1, None
        if message.box:
            if not self.choices:
                raise ValueError(f"no choice is planned for {message}")
            choice = self.choices.pop(0)
            if isinstance(choice, tuple):
                choice, action = choice
            if not -1 <= choice < max(1, len(message.buttons)):
                raise ValueError(f"{message} has no button {choice}")
        self.shown.append(Shown(message, numbers, message.text % numbers, choice))
        if not message.box:
            return choice
        if action:  # The thread's next switching point is the moment at which the box opens, before anybody can save
            planned = thread.interrupts.get(thread.points + 1, lambda game: None)
            thread.interrupts[thread.points + 1] = lambda game: (planned(game), action(game))
        return Pause("real", self.open_box(), choice)

    # Time

    def thousandths(self, hours=None):
        """Thousandths of a day since the calendar began, as the game counts them for scripts. They come
        from the 32-bit days of GetCurrentGameTime. hours asks about another moment than now."""
        day, hour = divmod(self.clocks["game"] if hours is None else hours, 24)
        return int(single(single(day + single(hour / 24)) * 1000))

    def when(self, count):
        """The hour at which that count of thousandths is reached, or very soon if it has been already."""
        hours = max(count * UNIT, self.clocks["game"] + SOONEST)
        while self.thousandths(hours) < count:
            hours += SOONEST
        return hours

    def register(self, thing, event, clock, moment):
        """Set the one timer of its kind that an object can have."""
        quest = self.quest_of(thing)
        if quest and not quest.running:
            raise ValueError(f"{thing} cannot set a timer while the quest is not running")
        self.timers[thing, event] = clock, moment

    def sleep(self, clock, seconds):
        """What a waiting function returns. A wait of zero or less is over at once."""
        if seconds > 0:
            return Pause(clock, self.clocks[clock] + Fraction(max(1, milliseconds(seconds)), 1000))

    def play(self, hours):
        """Let the game run for some hours of game time. Timers fire in order, each at its moment."""
        self._rest()
        end = self.clocks["game"] + Fraction(hours)
        while self.clocks["game"] < end and not self.over:
            self.pass_time(("game", end))
            self.settle()

    def play_until(self, test, hours=24):
        """Let the game run until test() holds, asked once in every game minute. Returns whether it came about."""
        end = self.clocks["game"] + hours
        while not test() and self.clocks["game"] < end and not self.over:
            self.play(Fraction(1, 60))
        return bool(test())

    def leave(self):
        """The player goes far away, into a room where nobody ever comes."""
        away = self.names.get("Far away") or self.add(Cell("Far away"))
        self.player.arrive(self, away, (0.0, 0.0, 0.0))

    def wait(self, hours):
        """Wait or sleep. The clock jumps, and then every timer that came due fires once."""
        self._rest()
        self.jump(hours)
        self.settle()

    def jump(self, hours):
        """Move the clock at once, even in the middle of a function. What comes due starts with the next
        turn, so a seed can put it between any two calls of that function."""
        self._pass_hours(Fraction(hours))

    def _rest(self):
        """Go on until no box is open and nothing is left to do at this moment."""
        self.settle()
        self._tick()
        while self.in_menu() or any(self.due(*stop) for stop in self.stops()):
            self.pass_time()
            self.settle()
            self._tick()

    def _tick(self):
        """What comes with every frame outside menus: a save that was asked for, then the clock."""
        if not self.in_menu():
            if self.save_asked:
                self.save_asked = False
                self.saves.append(self.save())
            self._pass_hours(0)

    def _pass_hours(self, hours):
        """Update the clock. This is when a GameHour that a script has written takes effect. It adds one
        day at most, however far past midnight it is. A written GameDaysPassed is lost."""
        hour = self.clocks["game"] - 24 * self.day
        if self.game_hour.value != single(hour):
            hour = Fraction(self.game_hour.value)
            self.day += hour > 24
            while hour > 24:
                hour -= 24
        hour += hours
        while hour > 24:
            hour -= 24
            self.day += 1
        self.clocks["game"] = 24 * self.day + hour
        self.game_hour.value = single(hour)
        self.days_passed.value = single(self.day + single(self.game_hour.value / 24))

    def stops(self):
        stops = [*super().stops(), *self.timers.values()]
        if self.in_menu():
            stops.append(("real", self.menu_until))
        for one in self.living:
            stops += one.stops(self)
        return stops

    def due(self, clock, moment):
        return super().due(clock, moment) and (clock == "real" or not self.in_menu())

    def delay(self, clock, moment):
        if clock != "real" and self.in_menu():
            return None
        seconds = super().delay(clock, moment)
        if clock != "game" or not seconds:
            return seconds
        scale = Fraction(self.time_scale.value)
        return seconds * 3600 / scale if scale > 0 else None

    def advance(self, seconds):
        if not self.in_menu():
            self.clocks["play"] += seconds
            self._pass_hours(seconds * Fraction(self.time_scale.value) / 3600)
        super().advance(seconds)

    def wake(self):
        """Rouse sleeping functions, then fire the timers that are due, those in game time last. Before that
        everybody does what the time since the last turn was good for."""
        if self.living and self.lived != (self.clocks["play"], self.clocks["game"]):
            self.lived = self.clocks["play"], self.clocks["game"]
            for one in list(self.living):
                one.live(self)
        for person, pocket in self.pockets.items():
            if pocket.away and not person.disabled:
                self.fill_pocket(person)
            pocket.away = person.disabled
        super().wake()
        now = *self.clocks.values(), self.menu_until
        if now == self.asked:  # A timer is always set for later, and at one moment there can be very many turns
            return
        self.asked = now
        due = [(*stop, *key) for key, stop in self.timers.items() if self.due(*stop)]
        for _, _, thing, event in sorted(due, key=lambda row: (row[0] == "game", row[1])):
            del self.timers[thing, event]
            self.send(thing, event)

    def pass_time(self, *extra):
        self._tick()
        super().pass_time(*extra)

    # Saves

    def save(self):
        """A copy of everything at this moment. Load it as often as you like."""
        return copy.deepcopy(self)

    def load(self, scripts=None, running=0):
        """Go on from this save and return that game, with newer scripts if given.

        Threads go on where they were. The clock of the application shows running, which is 0 for a new
        session. No log is open, and OnPlayerLoadGame goes to the scripts on the player and on aliases
        that hold the player.
        """
        game = self.save()
        if scripts is not None:
            game.upgrade(scripts)
        past = game.clocks["real"]
        game.clocks["real"], game.menu_until = running, game.menu_until - past + running
        for thread in game.threads:
            if thread.wake and thread.wake[0] == "real":
                thread.wake = "real", thread.wake[1] - past + running
        game.logs, game.closed_logs, game.over, game.dead = {}, [], False, False
        game.tell(game.player, "OnPlayerLoadGame")
        return game

    def revive(self):
        """What follows the player's death after some seconds: the save that this session made last."""
        return self.saves[-1].load(running=self.clocks["real"] + DYING)
